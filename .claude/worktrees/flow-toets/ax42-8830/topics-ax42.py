#!/usr/bin/env python3
"""AX42 topic-entrypoint: bestaande generator met Claude-terugval in de engineplanning."""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


def module(pad, naam):
    spec = importlib.util.spec_from_file_location(naam, pad)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def laad(bron=None):
    bron = bron or Path(os.environ.get('ARTIKELSTUDIO_CODE', '/srv/studio/code/artikelstudio'))/'topicgen/topics.py'
    topics = module(bron, 'ax42_topicgen')
    origineel = topics.engine_cmds
    def engine_cmds(d, vraag_pad, codex_home, claude_sleutel):
        cmds = origineel(d, vraag_pad, codex_home, claude_sleutel)
        cmds['opus'] = ([sys.executable, '-B', str(Path(__file__).resolve()), '--claude-adapter',
                         str(d/'vraag-opus.md')], dict(os.environ), d/'opus.json')
        return cmds
    topics.engine_cmds = engine_cmds
    # De kopschrijver (koppen) roept de vaste CLI rechtstreeks aan; die ene aanroep gaat ook via de adapter
    # (zonder tools), met de vraag die koppen zelf al in ruw/koppen-vraag.md schreef.
    class Subprocess:
        def __getattr__(self, naam):
            return getattr(subprocess, naam)
        def run(self, cmd, **kw):
            if isinstance(cmd, list) and cmd[:2] == ['/opt/homebrew/bin/claude', '-p'] and '--allowedTools' not in cmd:
                cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--claude-adapter',
                       str(Path(kw['cwd'])/'koppen-vraag.md'), '--zonder-tools']
                kw['env'] = dict(os.environ)
            return subprocess.run(cmd, **kw)
    topics.subprocess = Subprocess()
    return topics


def claude(vraag_pad, tools=True):
    hier = Path(__file__).resolve().parent
    starter_pad = hier.parent/'start/artikelstudio_ax42_start.py'
    if not starter_pad.is_file():
        starter_pad = hier/'artikelstudio_ax42_start.py'
    starter = module(starter_pad, 'ax42_starter')
    def engine(pad):
        sl = starter.sleutelregels(pad.read_text())
        # Alleen het gekozen account wordt aan het CLI-kind doorgegeven.
        child = {k:v for k,v in os.environ.items() if k not in
                 (*starter.SLEUTELS_CLAUDE3, 'CLAUDE_CONFIG_DIR', 'CLAUDE_SECURESTORAGE_CONFIG_DIR')}
        child.update({k:sl[k] for k in starter.SLEUTELS_CLAUDE3 if sl.get(k)})
        r = subprocess.run([os.environ.get('ARTIKELSTUDIO_CLAUDE_BIN', 'claude'), '-p', '--model', 'opus',
                            *(['--allowedTools', 'WebSearch WebFetch'] if tools else []), '--output-format', 'json'],
                           input=Path(vraag_pad).read_text(), text=True, capture_output=True, env=child, timeout=600)
        try:
            j = json.loads(r.stdout)
        except ValueError:
            j = {}
        ok = r.returncode == 0 and j.get('is_error') is not True and isinstance(j.get('result'), str)
        return {'ok':ok, 'text':j.get('result','') if ok else '',
                'error':str(j.get('result','')) + str(j.get('error','')) + r.stderr if not ok else '',
                'status':j.get('status'), 'reset_at':j.get('reset_at'), 'retry_after':j.get('retry_after')}
    try:
        with contextlib.redirect_stdout(sys.stderr):
            cred = {c: Path(os.environ.get('ARTIKELSTUDIO_'+c.upper()+'_CRED',
                                          str(Path(os.environ['CREDENTIALS_DIRECTORY'])/c))) for c in ('claude3','claude4')}
            _, inhoud = starter.credential('telegram')
            result = starter.claude_stem(engine, cred,
                      {'telegram_api':os.environ.get('ARTIKELSTUDIO_TELEGRAM_API','https://api.telegram.org')},
                      starter.sleutelregels(inhoud))
        if not result['beschikbaar']:
            print('geen Claude-stem; overige stemmen blijven beschikbaar', file=sys.stderr)
        print(json.dumps({'result':result['text'], 'account':result['account'], 'beschikbaar':result['beschikbaar']}))
        return 0
    except starter.ClaudeFout as e:
        print(str(e), file=sys.stderr)
        print(json.dumps({'result':'', 'is_error':True}))
        return 1


if __name__ == '__main__':
    if len(sys.argv) in (3, 4) and sys.argv[1] == '--claude-adapter' and sys.argv[3:] in ([], ['--zonder-tools']):
        sys.exit(claude(sys.argv[2], tools=not sys.argv[3:]))
    sys.exit(laad().main())
