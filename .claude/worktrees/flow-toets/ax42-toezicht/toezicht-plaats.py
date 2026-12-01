#!/usr/bin/env python3
"""Plaatsen en terugzetten van TOEZICHT op de AX42 (golf C). Voor VERHUIS; standaard DROOG.

  toezicht-plaats.py installeer [--echt] [--aan]       code + units naar de AX42, optioneel timers aan
  toezicht-plaats.py keten --dienst NAAM [--echt]      dead-man-stap als drop-in in de bestaande keten-dienst
  toezicht-plaats.py terugzet [--echt] [--manifest P]  laatste installatie terugdraaien (reserves terug)

Regels (EISEN VERHUIS 02-12): --echt alleen buiten 04:00-08:30 (Europe/Amsterdam); sha256 van elk pakketbestand
tegen SHA256SUMS vóór elke stap; schrijven via tmp + mv; bij overschrijven eerst een reserve; elke root-actie via
'sudo -n' (nooit interactief); er wordt geen geheim gelezen, geprint of als argument doorgegeven (alleen stat).
Proefhaken: TOEZICHT_TEST_WORTEL (alle doelpaden onder deze map, zonder sudo en chown), TOEZICHT_TEST_SYSTEMCTL,
TOEZICHT_NU. Op de AX42 worden ze niet gezet.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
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
SUDO = ['sudo', '-n']
TIMERS = ['toezicht-ronde.timer', 'toezicht-uur.timer', 'toezicht-dag.timer']
DIENSTEN = ['toezicht-ronde.service', 'toezicht-uur.service', 'toezicht-dag.service']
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
STIL_DROPIN = 'units/keten-toezicht-stil.conf'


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
    lijst = os.path.join(PAKKET, 'SHA256SUMS')
    if not os.path.exists(lijst):
        raise Stop('SHA256SUMS ontbreekt in het pakket')
    gezien = set()
    with open(lijst, encoding='utf-8') as f:
        for r in f:
            r = r.strip()
            if not r:
                continue
            h, naam = r.split(None, 1)
            naam = naam.lstrip('*')
            p = os.path.join(PAKKET, naam)
            if not os.path.isfile(p):
                raise Stop(f'sha256: bestand ontbreekt: {naam}')
            if sha(p) != h:
                raise Stop(f'sha256 klopt niet: {naam}')
            gezien.add(naam)
    nodig = {b for b, _, _ in CODE + UNITS} | {STIL_DROPIN, os.path.basename(__file__)}
    mist = sorted(nodig - gezien)
    if mist:
        raise Stop(f'niet gedekt door SHA256SUMS: {", ".join(mist)}')
    print(f'OK sha256: {len(gezien)} bestanden kloppen met SHA256SUMS')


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


def cmd_keten(a):
    u = Uitvoer(a.echt)
    if a.echt:
        ok, tijd = venster_ok()
        if not ok:
            raise Stop(f'--echt geweigerd om {tijd}: niet tussen 04:00 en 08:30')
    controleer_shas()
    dienst = a.dienst[:-8] if a.dienst.endswith('.service') else a.dienst
    if not dienst or '/' in dienst or dienst.startswith('toezicht-'):
        raise Stop(f'ongeldige keten-dienst: {a.dienst!r}')
    if not test_wortel():
        r = subprocess.run(['systemctl', 'cat', f'{dienst}.service'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode != 0:
            raise Stop(f'keten-dienst {dienst}.service bestaat niet')
    st = stempel()
    map_ = f'/etc/systemd/system/{dienst}.service.d'
    u.doe(sudo() + ['install', '-d', '-m', '0755'] + ([] if test_wortel() else ['-o', 'root', '-g', 'root']) + [doel(map_)])
    manifest = []
    plaats_bestand(u, STIL_DROPIN, f'{map_}/toezicht-stil.conf', '0644', st, manifest)
    schrijf_manifest(u, manifest, st, f'keten-{dienst}')
    u.doe(sudo() + systemctl() + ['daemon-reload'])
    print(f'controleer het ritme van de keten-timer: systemctl list-timers --all | grep {dienst}')
    print('KLAAR keten ' + ('ECHT' if a.echt else 'DROOG (niets gewijzigd)'))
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
    print(f'terugzetten van {p_kort(mp)} ({m["soort"]}, {len(m["bestanden"])} bestanden)')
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


def main(argv=None):
    ap = argparse.ArgumentParser(description='TOEZICHT plaatsen/terugzetten op de AX42 (standaard droog)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('installeer')
    i.add_argument('--echt', action='store_true')
    i.add_argument('--aan', action='store_true')
    k = sub.add_parser('keten')
    k.add_argument('--dienst', required=True)
    k.add_argument('--echt', action='store_true')
    t = sub.add_parser('terugzet')
    t.add_argument('--echt', action='store_true')
    t.add_argument('--manifest')
    a = ap.parse_args(argv)
    try:
        return {'installeer': cmd_installeer, 'keten': cmd_keten, 'terugzet': cmd_terugzet}[a.cmd](a)
    except Stop as e:
        print(f'STOP: {e}')
        return 2


if __name__ == '__main__':
    sys.exit(main())
