#!/usr/bin/env python3
"""Plaatsen en terugzetten van TOEZICHT op de AX42 (golf C). Voor VERHUIS; standaard DROOG.

  toezicht-plaats.py installeer [--echt] [--aan]       code + units naar de AX42 (met de stil-wekker), optioneel timers aan
  toezicht-plaats.py terugzet [--echt] [--manifest P]  laatste installatie terugdraaien (reserves terug)
  toezicht-plaats.py tak-check --repo E/R --tak T      leest de GitHub-rulesets (gh api, alleen lezen): deploy key alleen op T
  toezicht-plaats.py tak-weigerproef --repo URL --tak T [--echt]
                                                       push met de deploy key naar een ANDERE tak en een tag: moet geweigerd worden

Regels (EISEN VERHUIS 02-12): --echt alleen buiten 04:00-08:30 (Europe/Amsterdam); sha256 van elk pakketbestand
tegen SHA256SUMS vóór elke stap; schrijven via tmp + mv; bij overschrijven eerst een reserve; elke root-actie via
'sudo -n' (nooit interactief); er wordt geen geheim gelezen, geprint of als argument doorgegeven (alleen stat).
De sha-controle van het pakket en de controle vóór terugzet zijn teruglevering.controleer (ax42-gedeeld, byte-gelijke kopie in dit
pakket): een leeg, ontbrekend of onbruikbaar manifest (niets terug te zetten) is STOP, en dan blijven timers en diensten zoals ze zijn.
Proefhaken: TOEZICHT_TEST_WORTEL (alle doelpaden onder deze map, zonder sudo en chown), TOEZICHT_TEST_SYSTEMCTL,
TOEZICHT_NU, TOEZICHT_TEST_GH. Op de AX42 worden ze niet gezet.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('Europe/Amsterdam')
except Exception:  # pragma: no cover
    TZ = None

PAKKET = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PAKKET)
import teruglevering  # noqa: E402  gedeelde terugleveringscontrole (ax42-gedeeld/teruglevering.py; byte-gelijke kopie in dit pakket)

SUDO = ['sudo', '-n']
TIMERS = ['toezicht-ronde.timer', 'toezicht-uur.timer', 'toezicht-dag.timer', 'toezicht-stil.timer']
DIENSTEN = ['toezicht-ronde.service', 'toezicht-uur.service', 'toezicht-dag.service', 'toezicht-stil.service']
CODE = [('toezicht.py', '/srv/toezicht/code/toezicht.py', '0644'),
        ('ronde-prompt.md', '/srv/toezicht/code/ronde-prompt.md', '0644')]
UNITS = [(f'units/{n}', f'/etc/systemd/system/{n}', '0644') for n in DIENSTEN + TIMERS]
MAPPEN = [('/srv/toezicht', '0755', 'root'), ('/srv/toezicht/code', '0755', 'root'),
          ('/srv/toezicht/data', '0750', 'toezicht'), ('/srv/toezicht/state', '0750', 'toezicht'),
          ('/srv/toezicht/state/home', '0750', 'toezicht'), ('/srv/toezicht/hartslag', '0755', 'toezicht'),
          ('/etc/toezicht', '0755', 'root'), ('/etc/toezicht/installaties', '0755', 'root')]
GEHEIMEN = ['/etc/claude/claude1.env', '/etc/claude/claude4.env', '/etc/toezicht/telegram.env', '/etc/toezicht/deploykey']
OPENBAAR = ['/etc/toezicht/toezicht.env', '/etc/toezicht/github_known_hosts']
VERPLICHT_ENV = ['TOEZICHT_CLAUDE_BIN', 'TOEZICHT_DAG_REPO', 'TOEZICHT_DAG_TAK']
RULESETS = ['github/ruleset-buiten-dagtak.json', 'github/ruleset-dagtak.json', 'github/ruleset-geen-tags.json']


class Stop(Exception):
    pass


def test_wortel():
    return os.environ.get('TOEZICHT_TEST_WORTEL', '')


def doel(p):
    w = test_wortel()
    return os.path.join(w, p.lstrip('/')) if w else p


def sudo():
    return [] if test_wortel() else SUDO


def systemctl():
    return [os.environ.get('TOEZICHT_TEST_SYSTEMCTL', 'systemctl')]


def nu():
    v = os.environ.get('TOEZICHT_NU')
    return float(v) if v else time.time()


def lokaal(t):
    return dt.datetime.fromtimestamp(t, TZ) if TZ else dt.datetime.fromtimestamp(t)


def stempel():
    return lokaal(nu()).strftime('%Y%m%d-%H%M%S')


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def venster_ok():
    t = lokaal(nu())
    m = t.hour * 60 + t.minute
    return not (4 * 60 <= m < 8 * 60 + 30), t.strftime('%H:%M')


class Uitvoer:
    def __init__(self, echt):
        self.echt = echt

    def doe(self, cmd, stdout=None):
        print(('ECHT ' if self.echt else 'DROOG zou doen: ') + ' '.join(cmd))
        if not self.echt:
            return 0
        p = subprocess.run(cmd, stdout=stdout or subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode != 0:
            uit = p.stdout.decode('utf-8', 'replace').strip()[:300] if p.stdout else ''
            raise Stop(f'{cmd[len(sudo()):][0]} gaf exit {p.returncode}: {uit}')
        return 0


def controleer_shas():
    nodig = {b for b, _, _ in CODE + UNITS} | set(RULESETS) | {os.path.basename(__file__), 'teruglevering.py'}
    u = teruglevering.controleer(PAKKET, os.path.join(PAKKET, 'SHA256SUMS'), 1, extra_mag=True, verplicht=nodig)
    if not u.groen:
        raise Stop('SHA256SUMS: ' + '; '.join(u.fouten[:5]))
    print(f'OK sha256: {len(u.lijst)} bestanden kloppen met SHA256SUMS')


def stat_eigenaar(p):
    """(eigenaar, modus) zonder de inhoud te lezen. Root-only mappen via sudo -n stat."""
    if test_wortel():
        if not os.path.exists(p):
            return None, None
        return 'root', oct(os.stat(p).st_mode & 0o777)[2:]
    r = subprocess.run(sudo() + ['stat', '-c', '%U %a', p], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if r.returncode != 0:
        return None, None
    e, m = r.stdout.decode().split()
    return e, m


def lees_env_sleutels(p):
    uit = {}
    with open(p, encoding='utf-8') as f:
        for r in f:
            r = r.strip()
            if r and not r.startswith('#') and '=' in r:
                k, v = r.split('=', 1)
                uit[k.strip()] = v.strip()
    return uit


def voorcontrole(echt):
    fouten = []
    if not test_wortel():
        if subprocess.run(SUDO + ['true'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            fouten.append('sudo -n werkt niet zonder wachtwoord voor deze gebruiker')
        for b in ('/usr/bin/python3', '/usr/bin/git'):
            if not os.path.exists(b):
                fouten.append(f'{b} ontbreekt')
    for p in GEHEIMEN:
        e, m = stat_eigenaar(doel(p))
        if e is None:
            fouten.append(f'geheim ontbreekt: {p} (Richard/VERHUIS vult in; root:root 0600)')
        elif e != 'root' or m not in ('600', '400'):
            fouten.append(f'geheim niet root-only: {p} ({e} {m}; verwacht root 600)')
    for p in OPENBAAR:
        if not os.path.exists(doel(p)):
            fouten.append(f'ontbreekt: {p}')
    envp = doel('/etc/toezicht/toezicht.env')
    if os.path.exists(envp):
        env = lees_env_sleutels(envp)
        for k in VERPLICHT_ENV:
            if not env.get(k):
                fouten.append(f'{p_kort(envp)}: {k} is leeg')
        tak = env.get('TOEZICHT_DAG_TAK', '')
        if tak.lower() in ('main', 'master', 'head'):
            fouten.append(f'TOEZICHT_DAG_TAK={tak} is niet toegestaan')
        b = env.get('TOEZICHT_CLAUDE_BIN', '')
        if b.startswith(('/home/', '/root/')):
            fouten.append(f'TOEZICHT_CLAUDE_BIN onder /home of /root werkt niet met ProtectHome=yes: {b}')
    for f in fouten:
        print('NIET KLAAR', f)
    if fouten and echt:
        raise Stop(f'{len(fouten)} voorwaarde(n) niet klaar; niets gewijzigd')
    if not fouten:
        print('OK voorwaarden: geheimen root-only aanwezig, toezicht.env gevuld')
    return fouten


def p_kort(p):
    w = test_wortel()
    return p[len(w):] if w and p.startswith(w) else p


def plaats_bestand(u, bron, doelpad, modus, st, manifest):
    """tmp + mv, met reserve als er al een ander bestand staat."""
    d = doel(doelpad)
    bron_p = os.path.join(PAKKET, bron)
    if os.path.exists(d) and sha(d) == sha(bron_p):
        print(f'gelijk, overgeslagen: {doelpad}')
        manifest.append({'doel': doelpad, 'reserve': None, 'sha256': sha(bron_p), 'nieuw': False})
        return
    reserve = None
    if os.path.exists(d):
        reserve = f'{doelpad}.reserve-{st}'
        u.doe(sudo() + ['cp', '-p', d, doel(reserve)])
    eig = [] if test_wortel() else ['-o', 'root', '-g', 'root']
    tmp = f'{d}.tmp-{st}'
    u.doe(sudo() + ['install', '-m', modus] + eig + [bron_p, tmp])
    u.doe(sudo() + ['mv', '-f', tmp, d])
    if u.echt and sha(d) != sha(bron_p):
        raise Stop(f'na plaatsen klopt sha256 niet: {doelpad}')
    manifest.append({'doel': doelpad, 'reserve': reserve, 'sha256': sha(bron_p), 'nieuw': reserve is None})


def schrijf_manifest(u, manifest, st, soort):
    naam = f'/etc/toezicht/installaties/{st}-{soort}.json'
    inhoud = json.dumps({'stempel': st, 'soort': soort, 'bestanden': manifest}, indent=1, ensure_ascii=False)
    with tempfile.NamedTemporaryFile('w', delete=False, suffix='.json', encoding='utf-8') as f:
        f.write(inhoud + '\n')
        tmp_lokaal = f.name
    eig = [] if test_wortel() else ['-o', 'root', '-g', 'root']
    u.doe(sudo() + ['install', '-m', '0644'] + eig + [tmp_lokaal, doel(naam) + '.tmp'])
    u.doe(sudo() + ['mv', '-f', doel(naam) + '.tmp', doel(naam)])
    os.unlink(tmp_lokaal)
    print(f'manifest: {naam}')


def maak_gebruiker_en_mappen(u):
    if test_wortel():
        print('test: gebruiker toezicht overgeslagen (geen useradd op deze machine)')
    else:
        bestaat = subprocess.run(['id', '-u', 'toezicht'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if bestaat:
            print('gebruiker toezicht bestaat al')
        else:
            u.doe(SUDO + ['useradd', '--system', '--home-dir', '/srv/toezicht/state/home', '--no-create-home',
                          '--shell', '/usr/sbin/nologin', 'toezicht'])
    for m, modus, eig in MAPPEN:
        extra = [] if test_wortel() else ['-o', eig, '-g', eig]
        u.doe(sudo() + ['install', '-d', '-m', modus] + extra + [doel(m)])


def cmd_installeer(a):
    u = Uitvoer(a.echt)
    if a.echt:
        ok, tijd = venster_ok()
        if not ok:
            raise Stop(f'--echt geweigerd om {tijd}: niet tussen 04:00 en 08:30')
    controleer_shas()
    fouten = voorcontrole(a.echt)
    st = stempel()
    maak_gebruiker_en_mappen(u)
    manifest = []
    for bron, d, modus in CODE + UNITS:
        plaats_bestand(u, bron, d, modus, st, manifest)
    schrijf_manifest(u, manifest, st, 'installeer')
    u.doe(sudo() + systemctl() + ['daemon-reload'])
    if not test_wortel():
        u.doe(['systemd-analyze', 'verify'] + [d for _, d, _ in UNITS])
    if a.aan:
        u.doe(sudo() + systemctl() + ['enable', '--now'] + TIMERS)
    else:
        print('timers NIET aangezet (gebruik --aan na het akkoord om de Mac-wekkers te vervangen)')
    print('KLAAR installeer ' + ('ECHT' if a.echt else 'DROOG (niets gewijzigd)'))
    if fouten:
        print(f'DROOG: {len(fouten)} voorwaarde(n) nog niet klaar; --echt zou stoppen')
        return 1
    return 0


def cmd_terugzet(a):
    u = Uitvoer(a.echt)
    if a.echt:
        ok, tijd = venster_ok()
        if not ok:
            raise Stop(f'--echt geweigerd om {tijd}: niet tussen 04:00 en 08:30')
    if a.manifest:
        mp = doel(a.manifest)
    else:
        kand = sorted(glob.glob(doel('/etc/toezicht/installaties/*.json')))
        if not kand:
            raise Stop('geen installatiemanifest gevonden in /etc/toezicht/installaties')
        mp = kand[-1]
    with open(mp, encoding='utf-8') as f:
        m = json.load(f)
    print(f'terugzetten van {p_kort(mp)} ({m.get("soort")}, {len(m.get("bestanden") or [])} bestanden)')
    # ax42-gedeeld: eerst toetsen wat er terug te zetten is (reserves en nieuw geplaatste bestanden); leeg = STOP, niets uitgezet
    terug = {}
    for b in m.get('bestanden') or []:
        if b.get('reserve'):
            terug[b['reserve'].lstrip('/')] = None
        elif b.get('nieuw') and os.path.exists(doel(b['doel'])):
            terug[b['doel'].lstrip('/')] = None
    tl = teruglevering.controleer(doel('/'), terug, 1, extra_mag=True)
    if not tl.groen:
        raise Stop(f'{p_kort(mp)}: niets bruikbaars terug te zetten ({"; ".join(tl.fouten[:3])}); timers en diensten blijven zoals ze zijn')
    st = stempel()
    if m['soort'] == 'installeer':
        u.doe(sudo() + systemctl() + ['disable', '--now'] + TIMERS)
        u.doe(sudo() + systemctl() + ['stop'] + DIENSTEN)
    opzij = f'/etc/toezicht/teruggezet-{st}'
    opzij_gemaakt = False
    for b in reversed(m['bestanden']):
        d = doel(b['doel'])
        if b['reserve']:
            u.doe(sudo() + ['mv', '-f', doel(b['reserve']), d])
        elif b['nieuw'] and os.path.exists(d):
            if not opzij_gemaakt:
                u.doe(sudo() + ['install', '-d', '-m', '0755', doel(opzij)])
                opzij_gemaakt = True
            naam = b['doel'].strip('/').replace('/', '__')
            u.doe(sudo() + ['mv', '-f', d, doel(f'{opzij}/{naam}')])
        else:
            print(f'ongewijzigd gelaten: {b["doel"]}')
    u.doe(sudo() + systemctl() + ['daemon-reload'])
    nieuw = mp[:-5] + f'.teruggezet-{st}'
    u.doe(sudo() + ['mv', '-f', mp, nieuw])
    print('data en gebruiker blijven staan: /srv/toezicht/{data,state,hartslag} en gebruiker toezicht')
    print('KLAAR terugzet ' + ('ECHT' if a.echt else 'DROOG (niets gewijzigd)'))
    return 0


def controleer_rulesets(rulesets, tak):
    """Fouten (lijst) als de actieve GitHub-rulesets de deploy key niet tot refs/heads/<tak> beperken. Rulesets tellen op:
    nodig zijn (1) alle takken behalve <tak>: creation, update, deletion, non_fast_forward; (2) <tak> zelf: deletion,
    non_fast_forward; (3) alle tags: creation, update, deletion. Een DeployKey als bypass maakt een ruleset ongeldig."""
    eigen = f'refs/heads/{tak}'
    eisen = [('alle takken behalve ' + tak, 'branch', lambda inc, exc: '~ALL' in inc and set(exc) == {eigen},
              {'creation', 'update', 'deletion', 'non_fast_forward'}),
             ('de tak ' + tak + ' zelf', 'branch', lambda inc, exc: (eigen in inc or '~ALL' in inc) and eigen not in exc,
              {'deletion', 'non_fast_forward'}),
             ('alle tags', 'tag', lambda inc, exc: '~ALL' in inc and not exc, {'creation', 'update', 'deletion'})]
    fouten = []
    for naam, doelsoort, dekt, regels in eisen:
        gedekt = set()
        for r in rulesets:
            if r.get('enforcement') != 'active' or r.get('target') != doelsoort:
                continue
            bypass = r.get('bypass_actors')
            if bypass is None or any(b.get('actor_type') == 'DeployKey' for b in bypass):
                continue
            ref = (r.get('conditions') or {}).get('ref_name') or {}
            if dekt(ref.get('include') or [], ref.get('exclude') or []):
                gedekt |= {x.get('type') for x in r.get('rules') or []}
        mist = sorted(regels - gedekt)
        if mist:
            fouten.append(f'ruleset voor {naam} mist (actief, zonder DeployKey-bypass): {", ".join(mist)}')
    return fouten


def cmd_tak_check(a):
    gh = [os.environ.get('TOEZICHT_TEST_GH', 'gh'), 'api']

    def lees_api(pad):
        p = subprocess.run(gh + [pad], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        if p.returncode != 0:
            raise Stop(f'gh api {pad} gaf exit {p.returncode}: {p.stdout.decode("utf-8", "replace").strip()[:200]}')
        return json.loads(p.stdout.decode('utf-8') or 'null')

    lijst = lees_api(f'repos/{a.repo}/rulesets') or []
    rulesets = [lees_api(f'repos/{a.repo}/rulesets/{r["id"]}') for r in lijst]
    print(f'{len(rulesets)} ruleset(s) gelezen van {a.repo}')
    fouten = controleer_rulesets(rulesets, a.tak)
    for f in fouten:
        print('NIET KLAAR', f)
    if fouten:
        print('STOP: deploy key niet tot één tak beperkt; zet geen push-akkoord')
        return 1
    print(f'KLAAR tak-check: deploy key kan alleen naar refs/heads/{a.tak} (geen andere tak, geen tag, niet wissen of forceren)')
    return 0


GITHUB_WEIGERREDEN = ('push declined due to repository rule violations', 'protected branch hook declined', 'permission denied')


def github_weigering(uit, ref):
    """Alleen een expliciete weigering van precies deze ref door de server telt: een porcelain-regel '[remote rejected]'
    voor ref met een GitHub-reden (ruleset, protected branch, permission denied), of een GH013/GH006-melding voor ref.
    Auth- en verbindingsfouten geven geen porcelain-regel en '[rejected]' is een weigering van de client."""
    afgewezen = [m.group(1).lower() for m in re.finditer(r'^!\t[^\t]*:' + re.escape(ref) + r'\t\[remote rejected\] \((.*)\)\s*$',
                                                         uit, re.M)]
    if not afgewezen:
        return False
    return (any(reden in GITHUB_WEIGERREDEN for reden in afgewezen) or
            re.search(r'^remote: .*\bGH0(13|06)\b.*' + re.escape(ref) + r'(\W|$)', uit, re.M) is not None)


def cmd_tak_weigerproef(a):
    """Push met de deploy key naar een andere tak en een tag. Beide moeten worden geweigerd; de eigen tak wordt niet aangeraakt."""
    st = stempel()
    refs = [f'refs/heads/toezicht-weigerproef-{st}', f'refs/tags/toezicht-weigerproef-{st}']
    if a.tak in ('', 'main', 'master') or any(r == f'refs/heads/{a.tak}' for r in refs):
        raise Stop(f'ongeldige tak {a.tak!r}')
    sleutel = doel('/etc/toezicht/deploykey')
    kh = doel('/etc/toezicht/github_known_hosts')
    ssh = (f'ssh -i {sleutel} -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes '
           f'-o UserKnownHostsFile={kh}')
    if not a.echt:
        for r in refs:
            print(f'DROOG zou doen: git push {a.repo} <lege proefcommit>:{r} (met de deploy key; verwacht: geweigerd)')
        print('KLAAR tak-weigerproef DROOG (niets gepusht)')
        return 0
    w = tempfile.mkdtemp(prefix='toezicht-weigerproef-')
    try:
        g = ['git', '-C', w, '-c', 'commit.gpgsign=false', '-c', 'user.name=TOEZICHT weigerproef',
             '-c', 'user.email=toezicht@ax42.invalid', '-c', 'safe.directory=*']
        subprocess.run(g + ['init', '-q'], check=True)
        subprocess.run(g + ['commit', '-q', '--allow-empty', '-m', 'TOEZICHT weigerproef (mag niet aankomen)'], check=True)
        doorgelaten, onbeslist = [], []
        for r in refs:
            p = subprocess.run(sudo() + ['env', f'GIT_SSH_COMMAND={ssh}', 'GIT_TERMINAL_PROMPT=0'] + g +
                               ['push', '--porcelain', a.repo, f'HEAD:{r}'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=120)
            ruw = p.stdout.decode('utf-8', 'replace')
            uit = ruw.strip().replace('\n', ' | ')[:300]
            if p.returncode == 0:
                doorgelaten.append(r)
                print(f'FOUT push naar {r} werd TOEGELATEN: {uit}')
            elif github_weigering(ruw, r):
                print(f'OK push naar {r} geweigerd door GitHub (exit {p.returncode}): {uit}')
            else:
                onbeslist.append(r)
                print(f'FOUT push naar {r} mislukt zonder GitHub-weigering van die ref (auth, verbinding of anders; '
                      f'exit {p.returncode}): {uit}')
        if doorgelaten:
            print('NIET KLAAR de deploy key kan buiten de dagtak schrijven; verwijder met de hand: ' +
                  ' '.join(f'git push {a.repo} :{r}' for r in doorgelaten))
            return 1
        if onbeslist:
            print('NIET KLAAR geen expliciete GitHub-weigering voor: ' + ' '.join(onbeslist) +
                  '; los de fout op (sleutel, known_hosts, netwerk, repo-URL) en draai de proef opnieuw')
            return 1
        print(f'KLAAR tak-weigerproef: andere tak en tag geweigerd; refs/heads/{a.tak} niet aangeraakt')
        return 0
    finally:
        shutil.rmtree(w, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description='TOEZICHT plaatsen/terugzetten op de AX42 (standaard droog)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('installeer')
    i.add_argument('--echt', action='store_true')
    i.add_argument('--aan', action='store_true')
    t = sub.add_parser('terugzet')
    t.add_argument('--echt', action='store_true')
    t.add_argument('--manifest')
    c = sub.add_parser('tak-check')
    c.add_argument('--repo', required=True, help='eigenaar/repo op GitHub')
    c.add_argument('--tak', required=True)
    w = sub.add_parser('tak-weigerproef')
    w.add_argument('--repo', required=True, help='git-URL van de dagrepo (git@github.com:eigenaar/repo.git)')
    w.add_argument('--tak', required=True)
    w.add_argument('--echt', action='store_true')
    a = ap.parse_args(argv)
    try:
        return {'installeer': cmd_installeer, 'terugzet': cmd_terugzet, 'tak-check': cmd_tak_check,
                'tak-weigerproef': cmd_tak_weigerproef}[a.cmd](a)
    except Stop as e:
        print(f'STOP: {e}')
        return 2


if __name__ == '__main__':
    sys.exit(main())
