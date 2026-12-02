"""Zelfstartende HTTP-ketenproef met een kandidaat die de bronpoort WEL haalt (fix3).

Zelfde route als proef_claude_http.py: HTTP POST /api/topics/start, takenrij, zsh, AX42-wrapper, generator, broncontrole,
selectie, kopschrijver, resultaat.json en KLAAR. Synthetisch zijn uitsluitend de procesgrenzen: de Claude-CLI (429 per account),
de Gemini-stem en de Gemini-broncontrole (gemini_zoek.py). De bronpoort, de kopschrijvertoets en de kaartfilter zijn echt.

scenario limiet: claude3 op limiet; claude4 moet engine en kopschrijver overnemen; minstens één kaart met goedgekeurde korte kop.
scenario beide:  claude3 en claude4 op limiet; de Gemini-stem en de Gemini-broncontrole werken door; de kandidaat haalt de
                 bronpoort, de taak is klaar en de kaart valt zichtbaar af op 'geen korte kop' (de kopschrijver is alleen Claude).
"""
import argparse
import contextlib
import datetime
import http.client
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
VANDAAG = datetime.date.today().isoformat()
# Synthetische bronnen (fixture, geen publicatie): twee hosts, want de eis 'artikel' vraagt minstens 2 onafhankelijke bronnen.
STUDIE = 'https://onderzoek.fixture-studie.nl/rapport'
VAKBLAD = 'https://vakblad.fixture-zorg.nl/artikel'
KOP_OPUS = 'Fixturestudie: zorginstellingen kiezen tussen eigen roosterteams en externe planning'
KOP_GEMINI = 'Fixturemeting: ziekenhuizen kiezen tussen eigen opleiding en inhuur van planners'
KORT = 'Zorginstellingen: eigen roosterteams of externe planning?'


def voorstel(kop):
    bron = {'titel': 'Vakblad fixture (synthetisch)', 'url': VAKBLAD, 'datum': VANDAAG, 'wat': 'synthetische bronzin voor de ketenproef'}
    return {'werktitel': kop, 'invalshoek': 'Uitsluitend fixture-invoer voor de ketenproef, geen publicatie',
            'waarom_nu': 'fixture', 'scores': {c: {'score': 4, 'bron': bron} for c in ('bereik', 'actualiteit', 'marktvraag', 'verrassend', 'uniek')}}


def load(p):
    s = importlib.util.spec_from_file_location('fixture_module', p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


CLI = '''import json, os, sys
from pathlib import Path
opslag=Path(os.environ.get('CLAUDE_SECURESTORAGE_CONFIG_DIR','')).name.removeprefix('.claude-sleutel-')
account=os.environ.get('ANTHROPIC_API_KEY') or opslag or 'onbekend'
soort='engine' if '--allowedTools' in sys.argv else 'koppen'
with Path(%(calls)r).open('a') as f: f.write(json.dumps({'account':account,'soort':soort,'pid':os.getpid()})+'\\n')
if account in %(limiet)r:
 print(json.dumps({'is_error':True,'result':'rate limit','status':429}))
 sys.exit(1)
if soort=='koppen':
 # Vraag komt via stdin (adapter) of als argument (oude directe aanroep); antwoord per voorstel met dezelfde kop_sha.
 vraag=sys.stdin.read() if len(sys.argv)<3 or sys.argv[2].startswith('--') else sys.argv[2]
 items=json.loads(vraag.split('VOORSTELLEN (JSON):',1)[1].split('UITVOER:',1)[0])
 uit=[{'id':x['id'],'kop_sha':x['kop_sha'],'kop_kort':%(kort)r,'vorm':'vraag','invalshoek':'Synthetische invalshoek voor de ketenproef, geen publicatie'} for x in items]
 print(json.dumps({'result':'```json\\n'+json.dumps({'koppen':uit})+'\\n```'}))
 sys.exit(0)
print(json.dumps({'result':json.dumps({'voorstellen':[%(opus)r]})}))
'''

GEMINI = '''import argparse, json, sys
from pathlib import Path
ap=argparse.ArgumentParser(); ap.add_argument('--vraag'); ap.add_argument('--json'); a=ap.parse_args()
vraag=Path(a.vraag).read_text()
grond={'candidates':[{'groundingMetadata':{'groundingChunks':[{'web':{'uri':%(studie)r,'title':'onderzoek.fixture-studie.nl'}},
                                                             {'web':{'uri':%(vakblad)r,'title':'vakblad.fixture-zorg.nl'}}]}}]}
Path(a.json).write_text(json.dumps(grond))
if vraag.startswith('BRONCONTROLE'):
 items=json.loads(vraag.split('VOORSTELLEN (JSON):',1)[1].split('UITVOER:',1)[0])
 c=[{'id':x['id'],'kop':x['kop'],'oordeel':'klopt','primaire_bron':{'url':%(studie)r,'titel':'Fixturestudie roosterkeuzes (synthetisch)',
     'datum':%(vandaag)r,'soort':'studie'},'getallen':[],'kop_dekt':{'meetgroep':True,'tijd':True,'status':True,'uitkomst':True},
     'effectmeting':None,'leveranciersclaim':False,'doelgroepvraag':None,'afwijking':None,'gecorrigeerde_kop':None} for x in items]
 print('```json\\n'+json.dumps({'controles':c})+'\\n```')
else:
 print(json.dumps({'voorstellen':[%(gemini)r]}))
'''


def run(a):
    with tempfile.TemporaryDirectory(prefix='ax42-kaart-', dir=os.environ.get('TMPDIR')) as tmp:
        t = Path(tmp)
        print('fixture:', t, flush=True)
        home = t/'home'; home.mkdir()
        tg = t/'topicgen'; tg.mkdir()
        code = t/'code/topicgen'; code.mkdir(parents=True)
        shutil.copy2(ROOT/'proeven/route-bron/topics.py', code/'topics.py')
        shutil.copy2(ROOT/'proeven/route-bron/topics.zsh', code/'topics.zsh')
        # Gemini-procesgrens: tweede stem (alleen bij 'beide' gestart) en de broncontrole (ARTIKELSTUDIO_BRONCONTROLE=gemini, de AX42-standaard).
        (code/'gemini_zoek.py').write_text(GEMINI % {'studie':STUDIE, 'vakblad':VAKBLAD, 'vandaag':VANDAAG, 'gemini':voorstel(KOP_GEMINI)})
        installer = load(a.pakket/'installeer-ax42-8830.py')
        shutil.copy2(a.pakket/'topics-ax42.zsh', tg/'topics.zsh')
        if 'topics-ax42.py' in installer.PAKKET_PLAATS:
            shutil.copy2(a.pakket/'topics-ax42.py', tg/'topics.py')
        else:
            (tg/'topics.py').symlink_to(code/'topics.py')
        shutil.copy2(ROOT/'artikelstudio_ax42_start.py', tg/'artikelstudio_ax42_start.py')
        cred = t/'credentials'; cred.mkdir()
        for c in ('claude3', 'claude4'):
            (cred/c).write_text('ANTHROPIC_API_KEY='+c)
        (cred/'telegram').write_text('TELEGRAM_BOT_TOKEN=synthetic\nTELEGRAM_CHAT_ID=fixture')
        calls = t/'calls.jsonl'
        cli = t/'cli.py'
        limiet = ('claude3', 'claude4') if a.scenario == 'beide' else ('claude3',)
        cli.write_text(CLI % {'calls':str(calls), 'limiet':limiet, 'kort':KORT, 'opus':voorstel(KOP_OPUS)})
        hook = t/'hook'; hook.mkdir()
        (hook/'sitecustomize.py').write_text('''import subprocess, sys, socket
P=subprocess.Popen
class FixturePopen(P):
 def __init__(self,args,*a,**kw):
  if isinstance(args,(list,tuple)) and args[0] in ('/opt/homebrew/bin/claude',%r):
   args=[sys.executable,%r]+list(args[1:])
  elif isinstance(args,(list,tuple)) and ('codex' in str(args[0]) or 'gemini' in str(args[0])):
   raise RuntimeError('Onverwachte externe motor geblokkeerd')
  super().__init__(args,*a,**kw)
subprocess.Popen=FixturePopen
connect=socket.socket.connect
def local(self,address):
 if isinstance(address,tuple) and address[0]!='127.0.0.1': raise RuntimeError('Extern netwerk geblokkeerd')
 return connect(self,address)
socket.socket.connect=local
''' % (str(cli), str(cli)))
        launcher = t/'serve.py'
        launcher.write_text('''import sys
from pathlib import Path
sys.path.insert(0,%r)
import server
s,_=server.maak_server(%r,poort=0,origin='http://fixture.local',stil=True,topics={'wijze':'echt','topicgen':%r,'leer_afgekeurd':%r,'leer_meer':%r,'tijdslimiet':45})
Path(%r).write_text(str(s.server_address[1]))
s.serve_forever()
''' % (str(ROOT/'proeven/http-bron'), str(t/'data'), str(tg), str(t/'afgekeurd.jsonl'), str(t/'meer.jsonl'), str(t/'port')))
        env = {'PATH':os.environ['PATH'], 'HOME':str(home), 'TMPDIR':str(t), 'PYTHONDONTWRITEBYTECODE':'1',
               'PYTHONPATH':str(hook), 'ARTIKELSTUDIO_CODE':str(code.parent), 'ARTIKELSTUDIO_TOPICS_ZSH':str(code/'topics.zsh'),
               'ARTIKELSTUDIO_DATA':str(t/'data'), 'CREDENTIALS_DIRECTORY':str(cred), 'ARTIKELSTUDIO_CLAUDE_BIN':str(cli),
               'ARTIKELSTUDIO_ENGINES':'opus,gemini' if a.scenario == 'beide' else 'opus', 'ARTIKELSTUDIO_BRONCONTROLE':'gemini',
               'ARTIKELSTUDIO_TELEGRAM_API':'http://127.0.0.1:9'}
        with (t/'server.log').open('w') as log:
            p = subprocess.Popen([sys.executable, '-B', str(launcher)], env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            end = time.monotonic()+10
            while not (t/'port').exists():
                assert p.poll() is None, (t/'server.log').read_text()
                assert time.monotonic() < end, 'server start timeout'
                time.sleep(.05)
            port = int((t/'port').read_text())
            def vraag(method, path, data=None, headers=None):
                c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                c.request(method, path, body=json.dumps(data) if data else None, headers=headers or {})
                r = c.getresponse(); raw = r.read(); hs = dict(r.getheaders()); c.close()
                assert r.status == 200, (r.status, raw)
                return json.loads(raw), hs
            session, hs = vraag('GET', '/api/sessie')
            headers = {'Origin':'http://fixture.local', 'X-CSRF-Token':session['csrf'], 'Cookie':hs['Set-Cookie'].split(';')[0],
                       'Content-Type':'application/json'}
            ant, _ = vraag('POST', '/api/topics/start', {'op':'kaart-fixture', 'onderwerp':'Fixture roosterkeuzes zorg', 'doelgroep':'test',
                                                         'doel':'ketenproef'}, headers)
            print('HTTP POST /api/topics/start 200', json.dumps(ant), flush=True)
            end = time.monotonic()+50
            while True:
                stand, _ = vraag('GET', '/api/topics/'+ant['sessie'])
                if stand['taken'][0]['status'] not in ('open', 'gestart', 'extern_bezig'): break
                assert time.monotonic() < end, 'taak timeout'
                time.sleep(.1)
            print('HTTP eindstand', json.dumps(stand, ensure_ascii=False), flush=True)
            taskdir = t/'data/topics/sessies'/ant['sessie']/'taken'/ant['taak']
            out = taskdir/'uitvoer'
            for f in sorted(out.rglob('*')):
                if f.is_file() and f.name in ('topics.log', 'opus.err', 'gemini.txt', 'broncontrole.json', 'koppen.json', 'kopschrijver.log',
                                              'kopschrijver-commando.json', 'selectie.json', 'resultaat.json', 'KLAAR', 'commando.json'):
                    print('ARTEFACT', f.relative_to(out), f.read_text(), flush=True)
                    dest = a.bewijs/f.relative_to(out); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, dest)
            calls.touch()
            print('CLI calls', calls.read_text(), flush=True)
            shutil.copy2(calls, a.bewijs/'calls.jsonl')
            aanroepen = [json.loads(x) for x in calls.read_text().splitlines()]
            eng = [c['account'] for c in aanroepen if c['soort'] == 'engine']
            kop = [c['account'] for c in aanroepen if c['soort'] == 'koppen']
            result = json.loads((out/'resultaat.json').read_text()) if (out/'resultaat.json').is_file() else {}
            sel = json.loads((out/'selectie.json').read_text()) if (out/'selectie.json').is_file() else {}
            bronpoort = [(x['werktitel'], x['poort']['punten']['bronpoort']['ok'], x['poort']['punten']['artikel']['ok'])
                         for x in sel.get('selectie') or []]
            kaarten = result.get('kaarten') or []
            print('taakstatus:', stand['taken'][0]['status'], flush=True)
            print('engine-aanroepen:', eng, flush=True)
            print('kopschrijver-aanroepen:', kop, flush=True)
            print('selectie (kop, bronpoort, artikel):', bronpoort, flush=True)
            print('kaarten:', [(k['kop'], k['kop_status'], k['bron']['oordeel']) for k in kaarten], flush=True)
            print('weggelaten_geen_korte_kop:', (result.get('selectie') or {}).get('weggelaten_geen_korte_kop'), flush=True)
            print('kopschrijver (studio):', (result.get('selectie') or {}).get('kopschrijver'), flush=True)
            assert stand['taken'][0]['status'] == 'klaar', 'HTTP-taak niet klaar'
            assert eng == ['claude3', 'claude4'], 'engine-terugval niet uitgevoerd'
            # De kandidaat haalt de echte bronpoort (broncontrole via de Gemini-procesgrens bevestigt een studie als primaire bron).
            assert bronpoort and all(b and ar for _, b, ar in bronpoort), 'geen kandidaat door de bronpoort'
            opus_err = next(out.rglob('opus.err')).read_text()
            if a.scenario == 'limiet':
                assert len(kaarten) >= 1, 'geen kaart: kandidaat haalt de bronpoort maar mist een goedgekeurde korte kop'
                assert all(k['kop'] == KORT and k['kop_status'].startswith('korte kop goedgekeurd') for k in kaarten), kaarten
                assert all(k['bron']['url'] == STUDIE and k['bron']['oordeel'] == 'bevestigd door broncontrole' for k in kaarten), kaarten
                assert kop == ['claude3', 'claude4'], 'kopschrijver zonder terugval'
                assert 'stem=claude4' in opus_err, opus_err
            else:
                assert 'stem=geen reden=limiet' in opus_err and 'geen Claude-stem' in opus_err, opus_err
                assert [w for w, _, _ in bronpoort] == [KOP_GEMINI], 'kandidaat niet van de doorwerkende Gemini-stem'
                assert kop and kop == ['claude3', 'claude4']*(len(kop)//2), 'kopschrijver zonder terugval'
                weg = result['selectie']['weggelaten_geen_korte_kop']
                assert kaarten == [] and [w['kop'] for w in weg] == [KOP_GEMINI], (kaarten, weg)
            for c in aanroepen:
                try: os.kill(c['pid'], 0)
                except ProcessLookupError: continue
                raise AssertionError(f"CLI-kind {c['pid']} leeft nog")
            serverlog = (t/'server.log').read_text()
            assert 'Traceback' not in serverlog, serverlog
            sys.path.insert(0, str(ROOT/'proeven/http-bron'))
            from studio.taken import klaar_geldig
            task = json.loads((taskdir/'taak.json').read_text())
            assert klaar_geldig(out, task) == (True, ''), 'KLAAR identiteit/hash ongeldig'
            print('OK scenario', a.scenario, f'{len(kaarten)} kaart(en); resultaat + KLAAR geldig', flush=True)
        finally:
            p.terminate(); p.wait(timeout=10)
            print('server gestopt', p.returncode, flush=True)
            for f in t.rglob('*'):
                if f.is_file() and not f.is_symlink(): f.write_bytes(b'')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pakket', type=Path, default=ROOT)
    ap.add_argument('--log', type=Path, required=True)
    ap.add_argument('--bewijs', type=Path, required=True)
    ap.add_argument('--scenario', choices=['limiet', 'beide'], default='limiet')
    a = ap.parse_args(); a.bewijs.mkdir(parents=True, exist_ok=True)
    with a.log.open('w') as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        print('PROEF claude-kaart scenario', a.scenario, 'pakket', a.pakket, flush=True)
        try: run(a); rc = 0
        except Exception: traceback.print_exc(); rc = 1
        print('exitcode:', rc, flush=True)
    print(a.log.read_text())
    return rc


if __name__ == '__main__': sys.exit(main())
