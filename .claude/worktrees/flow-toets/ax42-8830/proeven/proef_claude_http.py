"""Zelfstartende HTTP-ketenproef; uitsluitend synthetische CLI-foutinvoer."""
import argparse
import contextlib
import hashlib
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

def load(p):
    s = importlib.util.spec_from_file_location('fixture_module', p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

def run(a):
    with tempfile.TemporaryDirectory(prefix='ax42-http-', dir=os.environ.get('TMPDIR')) as tmp:
        t = Path(tmp)
        print('fixture:', t, flush=True)
        home = t/'home'; home.mkdir()
        tg = t/'topicgen'; tg.mkdir()
        code = t/'code/topicgen'; code.mkdir(parents=True)
        shutil.copy2(ROOT/'proeven/route-bron/topics.py', code/'topics.py')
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
        cli.write_text('''import json, os, sys
from pathlib import Path
account=os.environ.get('ANTHROPIC_API_KEY', 'claude3')
with Path(%r).open('a') as f: f.write(json.dumps({'account':account,'pid':os.getpid()})+'\\n')
if account=='claude3':
 print(json.dumps({'is_error':True,'result':'rate limit','status':429}))
 sys.exit(1)
print(json.dumps({'result':json.dumps({'voorstellen':[{'werktitel':'Synthetische ketenproef zonder bron','invalshoek':'Uitsluitend fixture-invoer, geen publicatie','scores':{}}]})}))
''' % str(calls))
        # Alleen procesgrens: vaste oude CLI en de configureerbare nieuwe CLI gaan
        # naar dezelfde foutinjector. Geen router, taak, selectie of resultaat vervangen.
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
        launcher=t/'serve.py'
        launcher.write_text('''import sys,json
from pathlib import Path
sys.path.insert(0,%r)
import server
s,_=server.maak_server(%r,poort=0,origin='http://fixture.local',stil=True,topics={'wijze':'echt','topicgen':%r,'leer_afgekeurd':%r,'leer_meer':%r,'tijdslimiet':45})
Path(%r).write_text(str(s.server_address[1]))
s.serve_forever()
''' % (str(ROOT/'proeven/http-bron'),str(t/'data'),str(tg),str(t/'afgekeurd.jsonl'),str(t/'meer.jsonl'),str(t/'port')))
        env={'PATH':os.environ['PATH'],'HOME':str(home),'TMPDIR':str(t),'PYTHONDONTWRITEBYTECODE':'1',
             'PYTHONPATH':str(hook),'ARTIKELSTUDIO_CODE':str(code.parent),'ARTIKELSTUDIO_DATA':str(t/'data'),
             'CREDENTIALS_DIRECTORY':str(cred),'ARTIKELSTUDIO_CLAUDE_BIN':str(cli),
             'ARTIKELSTUDIO_ENGINES':'opus','ARTIKELSTUDIO_BRONCONTROLE':'uit','ARTIKELSTUDIO_TELEGRAM_API':'http://127.0.0.1:9'}
        with (t/'server.log').open('w') as log:
            p=subprocess.Popen([sys.executable,'-B',str(launcher)],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            end=time.monotonic()+10
            while not (t/'port').exists():
                assert p.poll() is None, (t/'server.log').read_text()
                assert time.monotonic()<end, 'server start timeout'
                time.sleep(.05)
            port=int((t/'port').read_text())
            def http(method,path,data=None,headers=None):
                c=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
                c.request(method,path,body=json.dumps(data) if data else None,headers=headers or {})
                r=c.getresponse(); raw=r.read(); hs=dict(r.getheaders()); c.close()
                assert r.status==200,(r.status,raw)
                return json.loads(raw),hs
            session,hs=http('GET','/api/sessie')
            headers={'Origin':'http://fixture.local','X-CSRF-Token':session['csrf'],'Cookie':hs['Set-Cookie'].split(';')[0],'Content-Type':'application/json'}
            ant,_=http('POST','/api/topics/start',{'op':'http-fallback-fixture','onderwerp':'Fixture terugval','doelgroep':'test','doel':'ketenproef'},headers)
            print('HTTP POST /api/topics/start 200',json.dumps(ant),flush=True)
            end=time.monotonic()+50
            while True:
                stand,_=http('GET','/api/topics/'+ant['sessie'])
                if stand['taken'][0]['status'] not in ('open','gestart','extern_bezig'): break
                assert time.monotonic()<end,'taak timeout'
                time.sleep(.1)
            print('HTTP eindstand',json.dumps(stand,ensure_ascii=False),flush=True)
            taskdir=t/'data/topics/sessies'/ant['sessie']/'taken'/ant['taak']
            out=taskdir/'uitvoer'
            for f in sorted(out.rglob('*')):
                if f.is_file() and (f.name in ('topics.log','opus.err','opus.json','selectie.json','resultaat.json','KLAAR','commando.json')):
                    print('ARTEFACT',f.relative_to(out),f.read_text(),flush=True)
                    dest=a.bewijs/f.relative_to(out); dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(f,dest)
            print('CLI calls',calls.read_text(),flush=True)
            shutil.copy2(calls,a.bewijs/'calls.jsonl')
            assert stand['taken'][0]['status']=='klaar','HTTP-taak niet klaar'
            assert [json.loads(x)['account'] for x in calls.read_text().splitlines()]==['claude3','claude4'],'terugval niet uitgevoerd'
            sys.path.insert(0,str(ROOT/'proeven/http-bron'))
            from studio.taken import klaar_geldig
            task=json.loads((taskdir/'taak.json').read_text())
            assert klaar_geldig(out,task)==(True,''),'KLAAR identiteit/hash ongeldig'
            result=json.loads((out/'resultaat.json').read_text())
            sel=json.loads((out/'selectie.json').read_text())
            assert sel['aantal_kandidaten']==1 and sel['selectie']==[],sel
            assert result['kaarten']==[] and result['selectie']['aantal_kandidaten']==1
            assert 'stem=claude4' in next(out.rglob('opus.err')).read_text()
            print('OK echte selectie: 1 kandidaat, bronpoort weigert; resultaat + KLAAR geldig',flush=True)
        finally:
            p.terminate(); p.wait(timeout=10)
            print('server gestopt',p.returncode,flush=True)
            for f in t.rglob('*'):
                if f.is_file() and not f.is_symlink(): f.write_bytes(b'')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pakket',type=Path,default=ROOT)
    ap.add_argument('--log',type=Path,required=True)
    ap.add_argument('--bewijs',type=Path,required=True)
    a=ap.parse_args(); a.bewijs.mkdir(parents=True,exist_ok=True)
    with a.log.open('w') as f,contextlib.redirect_stdout(f),contextlib.redirect_stderr(f):
        print('PROEF claude-http',flush=True)
        try: run(a); rc=0
        except Exception: traceback.print_exc(); rc=1
        print('exitcode:',rc,flush=True)
    print(a.log.read_text())
    return rc

if __name__=='__main__': sys.exit(main())
