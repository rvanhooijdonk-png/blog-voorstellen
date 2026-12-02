"""Echte topicgen-engineplanning met eigen CLI-foutinvoer; geen netwerk."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def load(p):
    s = importlib.util.spec_from_file_location('route', p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pakket', type=Path, default=ROOT)
    a = ap.parse_args()
    print('claude-route', flush=True)
    installer = load(a.pakket / 'installeer-ax42-8830.py')
    assert 'topics-ax42.py' in installer.PAKKET_PLAATS, 'P1: productie-topicroute heeft geen terugvaladapter'
    with tempfile.TemporaryDirectory(prefix='ax42-route-') as tmp:
        t = Path(tmp)
        print(f'fixture: eigen ({t})', flush=True)
        fake = t / 'claude'
        fake.write_text('#!' + sys.executable + '\nimport os,json\nfrom pathlib import Path\na=os.environ["ANTHROPIC_API_KEY"]\np=Path(os.environ["CALLS"])\nwith p.open("a") as f: f.write(a+"\\n")\nr=json.loads(Path(os.environ["RESPONSES"]).read_text())[a]\nprint(json.dumps(r))\nraise SystemExit(1 if r.get("is_error") else 0)\n')
        fake.chmod(0o700)
        for c in ('claude3', 'claude4'):
            (t/c).write_text('ANTHROPIC_API_KEY='+c)
        (t/'telegram').write_text('TELEGRAM_BOT_TOKEN=synthetic\nTELEGRAM_CHAT_ID=fixture')
        env = dict(os.environ, ARTIKELSTUDIO_TELEGRAM_API='http://127.0.0.1:9', ARTIKELSTUDIO_CODE=str(ROOT/'proeven/route-bron/..'),
                   ARTIKELSTUDIO_DATA=str(t/'data'), CREDENTIALS_DIRECTORY=str(t),
                   ARTIKELSTUDIO_CLAUDE_BIN=str(fake), CALLS=str(t/'calls'), RESPONSES=str(t/'responses'))
        # Import echte bron uit de meegeleverde, ongewijzigde momentopname.
        os.environ.update(env)
        route = load(a.pakket/'topics-ax42.py')
        topics = route.laad(ROOT/'proeven/route-bron/topics.py')
        for name, response, expected, available in [
            ('succes', {'claude3': {'result':'antwoord'}}, ['claude3'], True),
            ('terugval', {'claude3': {'is_error':True,'result':'rate limit'},'claude4':{'result':'antwoord'}}, ['claude3','claude4'], True),
            ('beide-limiet', {c:{'is_error':True,'result':'429'} for c in ('claude3','claude4')}, ['claude3','claude4'], False),
            ('auth', {'claude3':{'is_error':True,'result':'401 not logged in'}}, ['claude3'], False)]:
            (t/'calls').write_text('')
            (t/'responses').write_text(json.dumps(response))
            run=t/name; run.mkdir(); (run/'vraag.md').write_text('fixture vraag')
            original = topics.engine_cmds
            def commands(*args):
                cmds = original(*args)
                cmds['codex'] = ([sys.executable, '-c', 'print("overige stem beschikbaar")'], dict(os.environ), run/'ruw/codex.txt')
                return cmds
            topics.engine_cmds = commands
            topics.draai(run,['opus','codex'],'codex2','claude3',20)
            topics.engine_cmds = original
            assert (run/'ruw/codex.txt').read_text().strip() == 'overige stem beschikbaar'
            assert (t/'calls').read_text().splitlines()==expected, name
            assert bool((run/'ruw/opus.txt').read_text()) == available, name
            if name == 'beide-limiet':
                assert 'geen Claude-stem' in (run/'ruw/opus.err').read_text()
                assert topics.lees_engine(run/'ruw','opus') is None
            print(name+' OK', flush=True)
        assert (t/'data/ax42/claude-status.json').is_file()
    print('claude-route GROEN')

if __name__ == '__main__':
    main()
