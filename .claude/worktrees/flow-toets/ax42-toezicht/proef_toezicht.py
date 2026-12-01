#!/usr/bin/env python3
"""Droge proef van het TOEZICHT-pakket (golf C). Niets naar Telegram, GitHub of de AX42; alles in een eigen tijdelijke map.

Gebruik: proef_toezicht.py --deel {eenheden,ritme,meldpad,stil,dag,plaats} --log <pad>
Het log noemt de proefnaam (toezicht-<deel>) en eindigt op 'exitcode: <n>'. Exit 0 = alle controles groen.
"""
import argparse
import ast
import contextlib
import datetime as dt
import glob
import hashlib
import importlib.util
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
from zoneinfo import ZoneInfo

PAKKET = os.path.dirname(os.path.abspath(__file__))
TZ = ZoneInfo('Europe/Amsterdam')
PY = sys.executable
FOUTEN = []


def ok(naam, voorwaarde, detail=''):
    if voorwaarde:
        print(f'OK   {naam}' + (f' ({detail})' if detail else ''))
    else:
        print(f'FOUT {naam}' + (f': {detail}' if detail else ''))
        FOUTEN.append(naam)


def epoch(s):
    return dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=TZ).timestamp()


def lees(p):
    with open(p, encoding='utf-8', errors='replace') as f:
        return f.read()


def jsonl(p):
    return [json.loads(r) for r in lees(p).splitlines() if r.strip()] if os.path.exists(p) else []


def laad_module(naam, bestand):
    spec = importlib.util.spec_from_file_location(naam, os.path.join(PAKKET, bestand))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def unit(p):
    """Eenvoudige unitlezer: {sectie: [(sleutel, waarde)]}."""
    uit, sectie = {}, None
    for r in lees(p).splitlines():
        r = r.strip()
        if not r or r.startswith('#'):
            continue
        if r.startswith('['):
            sectie = r.strip('[]')
            uit.setdefault(sectie, [])
        elif '=' in r:
            k, v = r.split('=', 1)
            uit[sectie].append((k.strip(), v.strip()))
    return uit


def waarden(u, sectie, sleutel):
    return [v for k, v in u.get(sectie, []) if k == sleutel]


class Fixture:
    """Eigen map met nep-credentials (willekeurig per run), data/state/hartslag en een nep-claude."""

    def __init__(self):
        self.w = tempfile.mkdtemp(prefix='ax42-toezicht-proef-')
        self.cred = os.path.join(self.w, 'cred')
        for d in ('cred', 'data', 'state', 'hartslag', 'stil', 'bin'):
            os.makedirs(os.path.join(self.w, d))
        self.geheim = {
            'claude1': 'nep-claude1-' + secrets.token_hex(20),
            'claude4': 'nep-claude4-' + secrets.token_hex(20),
            'tg': f'{secrets.randbelow(9 * 10**8) + 10**8}:' + secrets.token_urlsafe(26)[:35].ljust(35, 'x'),
        }
        self._schrijf('cred/claude1', f'CLAUDE_CODE_OAUTH_TOKEN={self.geheim["claude1"]}\n', 0o600)
        self._schrijf('cred/claude4', f'CLAUDE_CODE_OAUTH_TOKEN={self.geheim["claude4"]}\n', 0o600)
        self._schrijf('cred/toezicht-telegram', f'TELEGRAM_BOT_TOKEN={self.geheim["tg"]}\nTELEGRAM_CHAT_ID=-1001234567\n', 0o600)
        self._schrijf('cred/deploykey', '-----BEGIN OPENSSH PRIVATE KEY-----\nNEP\n-----END OPENSSH PRIVATE KEY-----\n', 0o600)
        self._schrijf('ronde-prompt.md', lees(os.path.join(PAKKET, 'ronde-prompt.md')), 0o644)
        self._schrijf('nep-ctl.json', '{}', 0o644)
        self._schrijf('bin/claude', f'''#!{PY}
import json, os, sys
w = os.path.dirname(os.environ['TOEZICHT_DATA'])
acc = os.path.basename(os.environ['CLAUDE_CONFIG_DIR'])
prompt = sys.stdin.read()
ctl = json.load(open(os.path.join(w, 'nep-ctl.json')))
with open(os.path.join(w, 'nep-argv.jsonl'), 'a') as f:
    f.write(json.dumps({{'acc': acc, 'argv': sys.argv, 'sleutel_in_env': 'CLAUDE_CODE_OAUTH_TOKEN' in os.environ,
                        'prompt_len': len(prompt), 'env_sleutels': sorted(os.environ)}}) + '\\n')
if acc in ctl.get('faal', []):
    print('nep: account faalt'); sys.exit(1)
if ctl.get('uurmelding'):
    open(os.path.join(os.environ['TOEZICHT_DATA'], 'uurmelding.md'), 'w').write(ctl['uurmelding'])
print('nep-ronde regel 1')
print(f'Ronde op {{acc}} rustig, niets voor Richard.')
''', 0o755)
        self.uitvoer = []

    def _schrijf(self, rel, tekst, modus):
        p = os.path.join(self.w, rel)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(tekst)
        os.chmod(p, modus)

    def env(self, t, **extra):
        e = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': os.path.join(self.w, 'state'), 'LANG': 'C.UTF-8',
             'TOEZICHT_NU': str(t), 'CREDENTIALS_DIRECTORY': self.cred,
             'TOEZICHT_DATA': os.path.join(self.w, 'data'), 'TOEZICHT_STATE': os.path.join(self.w, 'state'),
             'TOEZICHT_HARTSLAG': os.path.join(self.w, 'hartslag', 'hartslag'),
             'TOEZICHT_PROMPT': os.path.join(self.w, 'ronde-prompt.md'),
             'TOEZICHT_CLAUDE_BIN': os.path.join(self.w, 'bin', 'claude'), 'TOEZICHT_DROOG': '1',
             'TOEZICHT_PUSH_AKKOORD': os.path.join(self.w, 'push-akkoord'), 'PYTHONDONTWRITEBYTECODE': '1'}
        e.update(extra)
        return e

    def toezicht(self, t, *args, **extra):
        p = subprocess.run([PY, os.path.join(PAKKET, 'toezicht.py')] + list(args), env=self.env(t, **extra),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        uit = p.stdout.decode('utf-8', 'replace')
        self.uitvoer.append(uit)
        return p.returncode, uit

    def ctl(self, **kw):
        self._schrijf('nep-ctl.json', json.dumps(kw), 0o644)

    def lekcontrole(self, naam, extra_teksten=()):
        """Geen nep-geheim in uitvoer of in een bestand buiten cred/."""
        gevonden = []
        alles = list(self.uitvoer) + list(extra_teksten)
        for d, _, fs in os.walk(self.w):
            if d.startswith(self.cred) or '/.git' in d or d.endswith('/bin'):
                continue
            for f in fs:
                alles.append(lees(os.path.join(d, f)))
        for k, v in self.geheim.items():
            if any(v in t for t in alles):
                gevonden.append(k)
        ok(naam, not gevonden, 'geen nep-geheim in uitvoer, log of databestand' if not gevonden else f'gelekt: {gevonden}')

    def opruimen(self):
        shutil.rmtree(self.w, ignore_errors=True)


# ---------------- OnCalendar-evaluatie (alleen de vormen uit dit pakket) ----------------

def veld(spec, n_max):
    if spec == '*':
        return set(range(n_max))
    if '/' in spec:
        b, s = spec.split('/')
        return set(range(int(b), n_max, int(s)))
    return {int(spec)}


def oncalendar_triggers(expr, start, eind):
    """'*-*-* H:M:S [Zone]' -> lijst epoch-tijden in [start, eind). Minuutscan; dekt alleen de vormen die het pakket gebruikt."""
    delen = expr.split()
    if delen[0] != '*-*-*':
        raise ValueError(f'datumdeel niet ondersteund: {expr}')
    h, m, s = delen[1].split(':')
    if s != '00':
        raise ValueError(f'seconden niet ondersteund: {expr}')
    zone = ZoneInfo(delen[2]) if len(delen) > 2 else TZ
    uren, minuten = veld(h, 24), veld(m, 60)
    uit, t = [], start - start % 60
    while t < eind:
        lt = dt.datetime.fromtimestamp(t, zone)
        if t >= start and lt.hour in uren and lt.minute in minuten:
            uit.append(t)
        t += 60
    return uit


# ---------------- delen ----------------

def deel_eenheden():
    units = sorted(glob.glob(os.path.join(PAKKET, 'units', '*')))
    ok('eenheden: 3 services, 3 timers, 1 keten-drop-in', len(units) == 7, ', '.join(os.path.basename(u) for u in units))
    tm = laad_module('toezicht_mod', 'toezicht.py')
    for p in units:
        n = os.path.basename(p)
        u = unit(p)
        if n.endswith('.service'):
            s = 'Service'
            ok(f'{n}: User=toezicht (niet root)', waarden(u, s, 'User') == ['toezicht'] and waarden(u, s, 'Group') == ['toezicht'])
            for k, v in (('NoNewPrivileges', 'yes'), ('ProtectSystem', 'strict'), ('PrivateTmp', 'yes'), ('ProtectHome', 'yes')):
                ok(f'{n}: {k}={v}', waarden(u, s, k) == [v])
            rw = ' '.join(waarden(u, s, 'ReadWritePaths')).split()
            ok(f'{n}: ReadWritePaths alleen eigen data/state/hartslag', rw and all(
                x in ('/srv/toezicht/data', '/srv/toezicht/state', '/srv/toezicht/hartslag') for x in rw), ' '.join(rw))
            creds = waarden(u, s, 'LoadCredential')
            ok(f'{n}: tokens alleen via LoadCredential uit /etc', creds and all(
                re.fullmatch(r'[a-z0-9-]+:/etc/(claude|toezicht)/[\w.-]+', c) for c in creds), '; '.join(creds))
            env = ' '.join(waarden(u, s, 'Environment'))
            _, tr = tm.filter_geheimen(env)
            ok(f'{n}: geen geheim in Environment=', tr == 0 and 'TOEZICHT_NU' not in lees(p))
            ok(f'{n}: Type=oneshot, ExecStart via toezicht.py', waarden(u, s, 'Type') == ['oneshot'] and
               waarden(u, s, 'ExecStart')[0].startswith('/usr/bin/python3 /srv/toezicht/code/toezicht.py '))
            to = waarden(u, s, 'TimeoutStartSec')
            ritme = {'toezicht-ronde.service': 15, 'toezicht-uur.service': 60, 'toezicht-dag.service': 1440}[n]
            minuten = int(to[0].rstrip('min')) if to and to[0].endswith('min') else None
            ok(f'{n}: TimeoutStartSec korter dan het timerritme ({ritme} min)', minuten is not None and minuten < ritme, str(to))
        elif n.endswith('.timer'):
            ok(f'{n}: Persistent=true', waarden(u, 'Timer', 'Persistent') == ['true'])
            doel = waarden(u, 'Timer', 'Unit')
            ok(f'{n}: Unit= bestaat in het pakket', doel and os.path.exists(os.path.join(PAKKET, 'units', doel[0])), str(doel))
            ok(f'{n}: WantedBy=timers.target', waarden(u, 'Install', 'WantedBy') == ['timers.target'])
    d = unit(os.path.join(PAKKET, 'units', 'keten-toezicht-stil.conf'))
    pre = waarden(d, 'Service', 'ExecStartPre')
    ok('keten-drop-in: ExecStartPre met "-" (fout laat de keten niet falen)', len(pre) == 1 and pre[0].startswith('-/usr/bin/python3 ')
       and ' stil ' in pre[0])
    ok('keten-drop-in: eigen staat via StateDirectory, telegram via LoadCredential',
       waarden(d, 'Service', 'StateDirectory') == ['toezicht-stil'] and
       waarden(d, 'Service', 'LoadCredential') == ['toezicht-telegram:/etc/toezicht/telegram.env'])
    alle = [p for p in glob.glob(os.path.join(PAKKET, '**', '*'), recursive=True)
            if os.path.isfile(p) and '/proeven/' not in p and '__pycache__' not in p and not os.path.basename(p).startswith(('RAPPORT', 'LEES-MIJ'))
            and not p.endswith('proef_toezicht.py')]
    verboden = [(os.path.basename(p), w) for p in alle for w in ('hc-ping', 'healthchecks.io', 'keten-nacht-melden', 'tmux', 'crontab')
                if w in lees(p)]
    ok('pakket: geen healthchecks, keten-nacht-melden, tmux of crontab', not verboden, str(verboden))
    for p in glob.glob(os.path.join(PAKKET, 'sjablonen', '*.sjabloon')):
        toew = [r for r in lees(p).splitlines() if r and not r.startswith('#')]
        ok(f'{os.path.basename(p)}: alleen sleutelnamen, geen waarden', all(re.fullmatch(r'[A-Z_][A-Z0-9_]*=', r) for r in toew),
           ', '.join(r[:-1] for r in toew) or 'alleen uitleg')
    for b in ('toezicht.py', 'toezicht-plaats.py'):
        try:
            ast.parse(lees(os.path.join(PAKKET, b)), feature_version=(3, 8))
            ok(f'{b}: geldige Python, ook voor 3.8', True)
        except SyntaxError as e:
            ok(f'{b}: geldige Python, ook voor 3.8', False, str(e))
    bron = lees(os.path.join(PAKKET, 'toezicht-plaats.py'))
    sudo_regels = [r.strip() for r in bron.splitlines() if "'sudo'" in r or '"sudo"' in r]
    ok("toezicht-plaats.py: sudo alleen als ['sudo', '-n']", sudo_regels == ["SUDO = ['sudo', '-n']"], str(sudo_regels))
    ok('toezicht-plaats.py: geen sudo -S/-t/-v/-i', not re.search(r"'-[Stvi]'", bron))
    lijst = os.path.join(PAKKET, 'SHA256SUMS')
    regels = [r.split(None, 1) for r in lees(lijst).splitlines() if r.strip()]
    goed = [n for h, n in regels if hashlib.sha256(open(os.path.join(PAKKET, n), 'rb').read()).hexdigest() == h]
    ok('SHA256SUMS: elk pakketbestand klopt', len(goed) == len(regels), f'{len(goed)}/{len(regels)}')


def deel_ritme():
    verwacht = {'toezicht-ronde.timer': '*-*-* *:00/15:00', 'toezicht-uur.timer': '*-*-* *:05:00',
                'toezicht-dag.timer': '*-*-* 23:50:00 Europe/Amsterdam'}
    exprs = {}
    for n, v in verwacht.items():
        oc = waarden(unit(os.path.join(PAKKET, 'units', n)), 'Timer', 'OnCalendar')
        ok(f'{n}: OnCalendar={v}', oc == [v], str(oc))
        exprs[n] = oc[0] if oc else v
    sa = shutil.which('systemd-analyze')
    if sa:
        for n, e in exprs.items():
            p = subprocess.run([sa, 'calendar', '--iterations=3', e], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            ok(f'systemd-analyze calendar {n}', p.returncode == 0, p.stdout.decode().strip().replace('\n', ' | ')[:200])
    else:
        print('INFO systemd-analyze ontbreekt hier (macOS): ritme berekend met de eigen OnCalendar-evaluator; '
              'op de AX42 toetst de plaatsing het met systemd-analyze verify')
    start, eind = epoch('2026-12-13 15:00'), epoch('2026-12-14 15:00')
    tik = {n: oncalendar_triggers(e, start, eind) for n, e in exprs.items()}
    ok('ritme C-24u: 96 rondes', len(tik['toezicht-ronde.timer']) == 96, str(len(tik['toezicht-ronde.timer'])))
    ok('ritme C-24u: 24 uurmeldingen', len(tik['toezicht-uur.timer']) == 24, str(len(tik['toezicht-uur.timer'])))
    ok('ritme C-24u: 1 dagsamenvatting om 23:50', [dt.datetime.fromtimestamp(t, TZ).strftime('%d-%m %H:%M')
                                                    for t in tik['toezicht-dag.timer']] == ['13-12 23:50'])
    eerste = [dt.datetime.fromtimestamp(t, TZ).strftime('%H:%M') for t in tik['toezicht-ronde.timer'][:5]]
    ok('ritme: rondes op :00 :15 :30 :45', eerste == ['15:00', '15:15', '15:30', '15:45', '16:00'], ' '.join(eerste))
    utc = oncalendar_triggers(exprs['toezicht-dag.timer'], epoch('2026-07-01 00:00'), epoch('2026-07-02 00:00'))
    ok('ritme: dagtimer volgt Europe/Amsterdam ook in de zomertijd',
       [dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M') for t in utc] == ['21:50'])

    # 24 uur doorlopen met de echte toezicht.py (droog), nep-claude en een keten-tik elke 15 min
    f = Fixture()
    try:
        bare = os.path.join(f.w, 'remote.git')
        subprocess.run(['git', 'init', '-q', '--bare', bare], check=True)
        extra = {'TOEZICHT_DAG_REPO': bare, 'TOEZICHT_DAG_TAK': 'toezicht-dag'}
        reserve = (epoch('2026-12-13 20:00'), epoch('2026-12-13 20:30'))
        beide = (epoch('2026-12-14 02:00'), epoch('2026-12-14 03:00'))
        plant = 'sk-ant-api03-' + secrets.token_urlsafe(30)
        f.geheim['geplant'] = plant
        gebeurtenissen = sorted([(t, 0, 'ronde') for t in tik['toezicht-ronde.timer']] +
                                [(t, 1, 'stil') for t in tik['toezicht-ronde.timer']] +
                                [(t, 2, 'uur') for t in tik['toezicht-uur.timer']] +
                                [(t, 3, 'dag') for t in tik['toezicht-dag.timer']])
        exits = {'ronde': [], 'uur': [], 'dag': [], 'stil': []}
        for t, _, soort in gebeurtenissen:
            if soort == 'ronde':
                faal = (['claude1'] if reserve[0] <= t <= reserve[1] else []) + (['claude1', 'claude4'] if beide[0] <= t <= beide[1] else [])
                um = f'Uurbericht 18:00: alles rustig. Per ongeluk geplakt: {plant}' if t == epoch('2026-12-13 18:00') else ''
                f.ctl(faal=faal, uurmelding=um)
                code, _ = f.toezicht(t, 'ronde', **extra)
            elif soort == 'stil':
                code, _ = f.toezicht(t, 'stil', '--hartslag', os.path.join(f.w, 'hartslag', 'hartslag'),
                                     '--staat', os.path.join(f.w, 'stil', 'laatste-melding'), **extra)
            else:
                code, _ = f.toezicht(t, soort, **extra)
            exits[soort].append((t, code))
        rondes = jsonl(os.path.join(f.w, 'data', 'rondes.jsonl'))
        meld = jsonl(os.path.join(f.w, 'data', 'meldingen.jsonl'))
        stil = jsonl(os.path.join(f.w, 'stil', 'stil-meldingen.jsonl'))
        ok('24u: 96 rondes gelogd', len(rondes) == 96, str(len(rondes)))
        ok('24u: 91 gelukt, 5 mislukt (02:00-03:00 beide accounts)', sum(r['ok'] for r in rondes) == 91,
           str(sum(r['ok'] for r in rondes)))
        ok('24u: 3 rondes op reserve claude4 (20:00-20:30)', sum(r['account'] == 'claude4' for r in rondes) == 3)
        acc = [m['tekst'] for m in meld if m['soort'] == 'account']
        ok('24u: 4 accountmeldingen (reserve, terug, beide fout, terug)', len(acc) == 4, ' / '.join(acc))
        uur = [m for m in meld if m['soort'] == 'uur']
        ok('24u: 24 uurmeldingen', len(uur) == 24, str(len(uur)))
        u0305 = [m['tekst'] for m in uur if m['tekst'].startswith('TOEZICHT uurmelding 03:05')]
        ok('24u: uurmelding 03:05 telt 4 rondes, 0 gelukt', u0305 and 'Rondes het afgelopen uur: 4, gelukt 0 (geen).' in u0305[0],
           u0305[0].splitlines()[1] if u0305 else 'ontbreekt')
        u1805 = [m['tekst'] for m in uur if m['tekst'].startswith('TOEZICHT uurmelding 18:05')]
        ok('24u: uurmelding 18:05 neemt uurmelding.md mee, geplant geheim als [GEHEIM]',
           u1805 and 'Uurbericht 18:00' in u1805[0] and '[GEHEIM]' in u1805[0] and plant not in u1805[0])
        u1905 = [m['tekst'] for m in uur if m['tekst'].startswith('TOEZICHT uurmelding 19:05')]
        ok('24u: uurmelding.md wordt niet twee keer verstuurd', u1905 and 'Uurbericht 18:00' not in u1905[0])
        ok('24u: precies 1 stil-melding, om 02:45, "TOEZICHT stil sinds 01:45 (14-12)."',
           [(dt.datetime.fromtimestamp(s['tijd'], TZ).strftime('%H:%M'), s['tekst']) for s in stil] ==
           [('02:45', 'TOEZICHT stil sinds 01:45 (14-12).')], str([s['tekst'] for s in stil]))
        ok('24u: stil-teller terug na de eerste verse hartslag (03:15)', not os.path.exists(os.path.join(f.w, 'stil', 'laatste-melding')))
        dag = [m['tekst'] for m in meld if m['soort'] == 'dag']
        ok('24u: 1 dagsamenvatting, lokaal vastgelegd, niet gepusht (geen akkoord)',
           len(dag) == 1 and 'niet gepusht' in dag[0] and 'toezicht-dag' in dag[0], ' / '.join(dag))
        refs = subprocess.run(['git', '--git-dir', bare, 'for-each-ref'], stdout=subprocess.PIPE).stdout.decode().strip()
        ok('24u: zonder akkoord niets op de remote', refs == '', refs)
        ok('24u: exitcodes ronde 0 behalve de 5 rondes zonder account', [c for _, c in exits['ronde']].count(1) == 5 and
           [c for _, c in exits['ronde']].count(0) == 91)
        ok('24u: uur, dag en stil altijd exit 0', all(c == 0 for s in ('uur', 'dag', 'stil') for _, c in exits[s]))
        argv = jsonl(os.path.join(f.w, 'nep-argv.jsonl'))
        ok('24u: claude kreeg de sleutel via de omgeving, nooit via argv',
           argv and all(a['sleutel_in_env'] for a in argv) and not any(v in ' '.join(a['argv']) for a in argv for v in f.geheim.values()),
           f'{len(argv)} claude-starts')
        ok('24u: claude-omgeving bevat geen telegram-token', not any('TELEGRAM_BOT_TOKEN' in a['env_sleutels'] for a in argv))
        ok('24u: rondeprompt via stdin', all(a['prompt_len'] > 100 for a in argv))
        hs = lees(os.path.join(f.w, 'hartslag', 'hartslag'))
        ok('24u: hartslagbestand 0644 met epoch en tijd', oct(os.stat(os.path.join(f.w, 'hartslag', 'hartslag')).st_mode & 0o777) == '0o644'
           and re.fullmatch(r'\d+ \S+\n', hs) is not None, hs.strip())
        f.lekcontrole('24u: geen geheim gelekt')
    finally:
        f.opruimen()


def deel_meldpad():
    f = Fixture()
    try:
        os.environ.update({k: v for k, v in f.env(epoch('2026-12-13 15:05')).items() if k != 'TOEZICHT_DROOG'})
        os.environ.pop('TOEZICHT_DROOG', None)
        tm = laad_module('toezicht_meld', 'toezicht.py')
        gevangen = []

        class Antw:
            def __init__(self, b):
                self.b = b

            def read(self):
                return self.b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def nep_ok(req, timeout=None):
            gevangen.append(req)
            return Antw(b'{"ok":true,"result":{}}')

        def nep_fout(req, timeout=None):
            gevangen.append(req)
            raise urllib.error.URLError(f'verbinding geweigerd voor {req.full_url}')

        uitv = io.StringIO()
        with contextlib.redirect_stdout(uitv):
            tm.urllib.request.urlopen = nep_ok
            r1 = tm.meld('uur', 'TOEZICHT uurmelding 15:05\nControle één: alles rustig.')
            req = gevangen[-1]
            body = urllib.parse.parse_qs(req.data.decode())
            ok('meldpad: echt verzonden -> ok', r1 == 'ok')
            ok('meldpad: POST naar api.telegram.org/bot<token>/sendMessage',
               req.get_method() == 'POST' and req.full_url == f'https://api.telegram.org/bot{f.geheim["tg"]}/sendMessage')
            ok('meldpad: chat_id en tekst (UTF-8, accenten heel) in de body',
               body.get('chat_id') == ['-1001234567'] and body.get('text', [''])[0].endswith('Controle één: alles rustig.'))
            ok('meldpad: Content-Type met charset=utf-8', 'charset=utf-8' in req.get_header('Content-type', ''))
            plant = ['sk-ant-api03-' + secrets.token_urlsafe(30), 'ghp_' + secrets.token_hex(20), f.geheim['claude1']]
            tm.meld('uur', 'Lek-proef: ' + ' en '.join(plant))
            tekst = urllib.parse.parse_qs(gevangen[-1].data.decode())['text'][0]
            ok('meldpad: geheimenfilter vervangt 3 geplante geheimen door [GEHEIM]', tekst.count('[GEHEIM]') == 3 and
               not any(p in tekst for p in plant), tekst)
            tm.meld('uur', 'x' * 5000)
            tekst = urllib.parse.parse_qs(gevangen[-1].data.decode())['text'][0]
            ok('meldpad: te lange tekst ingekort onder de Telegram-grens', len(tekst) < 4096 and tekst.endswith('[ingekort]'), str(len(tekst)))
            tm.urllib.request.urlopen = nep_fout
            r2 = tm.meld('uur', 'netwerk weg')
            ok('meldpad: netwerkfout -> fout:URLError, geen crash', r2 == 'fout:URLError')
            n = len(gevangen)
            os.environ['TOEZICHT_DROOG'] = '1'
            r3 = tm.meld('uur', 'droog')
            ok('meldpad: droog verstuurt niets', r3 == 'droog' and len(gevangen) == n)
            os.environ.pop('TOEZICHT_DROOG')
            os.environ['CREDENTIALS_DIRECTORY'] = os.path.join(f.w, 'leeg')
            r4 = tm.meld('uur', 'zonder credential')
            ok('meldpad: zonder credential -> fout:geen-telegram-credential, niets verstuurd',
               r4 == 'fout:geen-telegram-credential' and len(gevangen) == n)
            os.environ['CREDENTIALS_DIRECTORY'] = f.cred
            os.environ['TOEZICHT_DAG_TAK'] = 'x'
            env = tm.git_env()
            ok('meldpad: git gebruikt de deploy key via pad, niet via inhoud',
               os.path.join(f.cred, 'deploykey') in env.get('GIT_SSH_COMMAND', '') and 'NEP' not in env.get('GIT_SSH_COMMAND', '')
               and 'StrictHostKeyChecking=yes' in env['GIT_SSH_COMMAND'])
        f.uitvoer.append(uitv.getvalue())
        print(uitv.getvalue().strip())
        log = jsonl(os.path.join(f.w, 'data', 'meldingen.jsonl'))
        ok('meldpad: 6 meldingen gelogd met uitkomst', [m['uitkomst'] for m in log] ==
           ['ok', 'ok', 'ok', 'fout:URLError', 'droog', 'fout:geen-telegram-credential'],
           ', '.join(m['uitkomst'] for m in log))
        f.lekcontrole('meldpad: token niet in log of uitvoer (ook niet bij de URLError met de URL erin)')
    finally:
        f.opruimen()


def deel_stil():
    f = Fixture()
    try:
        hs, staat = os.path.join(f.w, 'hartslag', 'hartslag'), os.path.join(f.w, 'stil', 'laatste-melding')
        log = os.path.join(f.w, 'stil', 'stil-meldingen.jsonl')
        T = epoch('2026-12-13 10:00')

        def hartslag(t):
            with open(hs, 'w') as fh:
                fh.write(f'{int(t)} x\n')

        def stil(t, **kw):
            return f.toezicht(t, 'stil', '--hartslag', hs, '--staat', staat, **kw)

        def n():
            return len(jsonl(log))

        hartslag(T)
        stil(T + 44 * 60)
        ok('stil: hartslag 44 min -> geen bericht', n() == 0)
        stil(T + 45 * 60)
        ok('stil: hartslag precies 45 min -> geen bericht (grens is ouder dan 45)', n() == 0)
        stil(T + 46 * 60)
        ok('stil: hartslag 46 min -> één bericht', n() == 1, jsonl(log)[-1]['tekst'] if n() else '')
        ok('stil: tekst "TOEZICHT stil sinds 10:00 (13-12)."', n() and jsonl(log)[-1]['tekst'] == 'TOEZICHT stil sinds 10:00 (13-12).')
        stil(T + 46 * 60 + 3600)
        ok('stil: nog steeds oud na 1 u -> geen tweede', n() == 1)
        stil(T + 46 * 60 + 3 * 3600 - 60)
        ok('stil: na 2 u 59 -> nog geen tweede', n() == 1)
        stil(T + 46 * 60 + 3 * 3600)
        ok('stil: na 3 u -> wel een tweede', n() == 2)
        hartslag(T + 4 * 3600)
        code, uit = stil(T + 4 * 3600 + 60)
        ok('stil: hartslag vers -> teller terug (staatbestand weg), geen bericht', not os.path.exists(staat) and n() == 2
           and 'teller terug' in uit, uit.strip())
        stil(T + 4 * 3600 + 46 * 60)
        ok('stil: na de reset meldt een nieuwe stilte meteen (niet pas na 3 u)', n() == 3)
        os.remove(hs)
        os.remove(staat)
        stil(T + 6 * 3600)
        ok('stil: geen hartslagbestand -> "TOEZICHT stil sinds onbekend"', n() == 4 and 'onbekend' in jsonl(log)[-1]['tekst'])
        os.remove(staat)
        hartslag(T)
        code, uit = stil(T + 8 * 3600, TOEZICHT_DROOG='', CREDENTIALS_DIRECTORY=os.path.join(f.w, 'leeg'))
        ok('stil: verzenden mislukt -> exit 1 en geen staat (volgende tik probeert opnieuw)', code == 1 and not os.path.exists(staat),
           uit.strip())
        stil(T + 8 * 3600 + 900)
        ok('stil: volgende tik verstuurt alsnog', os.path.exists(staat) and jsonl(log)[-1]['uitkomst'] == 'droog')
        f.lekcontrole('stil: geen geheim gelekt')
    finally:
        f.opruimen()


def deel_dag():
    f = Fixture()
    try:
        bare = os.path.join(f.w, 'remote.git')
        subprocess.run(['git', 'init', '-q', '--bare', bare], check=True)
        repo = os.path.join(f.w, 'state', 'dagrepo')
        basis = {'TOEZICHT_DAG_REPO': bare, 'TOEZICHT_DAG_TAK': 'toezicht-dag'}

        def refs():
            return subprocess.run(['git', '--git-dir', bare, 'for-each-ref', '--format=%(refname)'],
                                  stdout=subprocess.PIPE).stdout.decode().split()

        def log_remote():
            return subprocess.run(['git', '--git-dir', bare, 'log', '--format=%an|%s', 'refs/heads/toezicht-dag'],
                                  stdout=subprocess.PIPE).stdout.decode().strip().splitlines()

        def voeg_ronde(t):
            with open(os.path.join(f.w, 'data', 'rondes.jsonl'), 'a') as fh:
                fh.write(json.dumps({'tijd': t, 'pogingen': [{'account': 'claude1', 'exit': 0}], 'account': 'claude1',
                                     'ok': True, 'samenvatting': 'rustig'}) + '\n')

        d1 = epoch('2026-12-13 23:50')
        voeg_ronde(epoch('2026-12-13 12:00'))
        for tak in ('main', 'master', 'refs/heads/main', '-x', 'a..b', ''):
            code, uit = f.toezicht(d1, 'dag', **dict(basis, TOEZICHT_DAG_TAK=tak))
            ok(f'dag: tak "{tak}" geweigerd (exit 2), geen repo', code == 2 and not os.path.exists(repo), uit.strip().splitlines()[-1])
        code, uit = f.toezicht(d1, 'dag', **basis)
        ok('dag: zonder akkoord lokaal vastgelegd, exit 0', code == 0 and 'push=nee' in uit, uit.strip().splitlines()[-1])
        ok('dag: zonder akkoord geen enkele ref op de remote', refs() == [], str(refs()))
        tak = subprocess.run(['git', '-C', repo, 'symbolic-ref', '--short', 'HEAD'], stdout=subprocess.PIPE).stdout.decode().strip()
        ok('dag: lokale tak is toezicht-dag', tak == 'toezicht-dag', tak)
        d2 = epoch('2026-12-14 23:50')
        voeg_ronde(epoch('2026-12-14 12:00'))
        plant = 'ghp_' + secrets.token_hex(20)
        f.geheim['geplant'] = plant
        mp = os.path.join(f.w, 'data', 'meldingen.jsonl')
        with open(mp, 'a') as fh:
            fh.write(json.dumps({'tijd': epoch('2026-12-14 13:00'), 'soort': 'uur', 'tekst': f'rauw {plant}', 'uitkomst': 'ok'}) + '\n')
        voor = subprocess.run(['git', '-C', repo, 'rev-list', '--count', 'HEAD'], stdout=subprocess.PIPE).stdout.decode().strip()
        code, uit = f.toezicht(d2, 'dag', **basis)
        na = subprocess.run(['git', '-C', repo, 'rev-list', '--count', 'HEAD'], stdout=subprocess.PIPE).stdout.decode().strip()
        ok('dag: geheimenfilter vóór de commit -> exit 3, geen commit', code == 3 and voor == na and
           not os.path.exists(os.path.join(repo, 'dag', '2026-12-14.md')), uit.strip().splitlines()[-1])
        weiger = [m['tekst'] for m in jsonl(mp) if m['soort'] == 'dag' and 'geheimenfilter' in m['tekst']]
        ok('dag: weigering gemeld zonder het geheim', weiger and plant not in weiger[-1], weiger[-1] if weiger else '')
        schoon = [r for r in lees(mp).splitlines() if plant not in r]
        with open(mp, 'w') as fh:
            fh.write('\n'.join(schoon) + '\n')
        open(os.path.join(f.w, 'push-akkoord'), 'w').close()
        code, uit = f.toezicht(d2, 'dag', **basis)
        ok('dag: met akkoord gepusht naar alleen refs/heads/toezicht-dag', code == 0 and refs() == ['refs/heads/toezicht-dag'],
           f'{uit.strip().splitlines()[-1]} | {refs()}')
        ok('dag: remote heeft 2 dagcommits van TOEZICHT (AX42)', log_remote() ==
           ['TOEZICHT (AX42)|TOEZICHT dagsamenvatting 2026-12-14', 'TOEZICHT (AX42)|TOEZICHT dagsamenvatting 2026-12-13'],
           str(log_remote()))
        ander = os.path.join(f.w, 'ander')
        subprocess.run(['git', 'clone', '-q', '-b', 'toezicht-dag', bare, ander], check=True)
        with open(os.path.join(ander, 'LEES.md'), 'w') as fh:
            fh.write('notitie van iemand anders\n')
        g = ['git', '-C', ander, '-c', 'user.name=Ander', '-c', 'user.email=a@b.invalid', '-c', 'commit.gpgsign=false']
        subprocess.run(g + ['add', 'LEES.md'], check=True)
        subprocess.run(g + ['commit', '-q', '-m', 'andere commit'], check=True)
        subprocess.run(g + ['push', '-q', 'origin', 'toezicht-dag'], check=True)
        voeg_ronde(epoch('2026-12-15 12:00'))
        code, uit = f.toezicht(epoch('2026-12-15 23:50'), 'dag', **basis)
        ok('dag: tak liep op de remote verder -> rebase en gewone push (geen force)', code == 0 and
           [r.split('|')[1] for r in log_remote()][:2] == ['TOEZICHT dagsamenvatting 2026-12-15', 'andere commit'],
           str(log_remote()[:2]))
        bestanden = subprocess.run(['git', '--git-dir', bare, 'ls-tree', '-r', '--name-only', 'refs/heads/toezicht-dag'],
                                   stdout=subprocess.PIPE).stdout.decode().split()
        ok('dag: op de tak staan alleen dag/*.md (plus de commit van de ander)',
           sorted(bestanden) == ['LEES.md', 'dag/2026-12-13.md', 'dag/2026-12-14.md', 'dag/2026-12-15.md'], str(bestanden))
        inh = lees(os.path.join(repo, 'dag', '2026-12-14.md'))
        ok('dag: samenvatting telt de ronde en noemt het account', '- Rondes: 1, gelukt 1, mislukt 0.' in inh and 'claude1 1' in inh)
        code, uit = f.toezicht(epoch('2026-12-15 23:55'), 'dag', **basis)
        ok('dag: tweede run op dezelfde dag zonder wijziging -> geen lege commit', code == 0 and 'geen wijziging' in uit, uit.strip())
        f.lekcontrole('dag: geen geheim gelekt (ook niet in de git-objecten of uitvoer)',
                      [subprocess.run(['git', '--git-dir', bare, 'log', '-p', '--all'], stdout=subprocess.PIPE).stdout.decode()])
    finally:
        f.opruimen()


def deel_plaats():
    w = tempfile.mkdtemp(prefix='ax42-toezicht-plaats-')
    try:
        stub = os.path.join(w, 'systemctl-stub')
        calls = os.path.join(w, 'systemctl-calls.txt')
        with open(stub, 'w') as fh:
            fh.write(f'#!/bin/sh\necho "$*" >> {calls}\n')
        os.chmod(stub, 0o755)
        root = os.path.join(w, 'root')
        os.makedirs(root)
        uitvoer = []

        def plaats(t, *args, pakket=PAKKET):
            env = dict(os.environ, TOEZICHT_TEST_WORTEL=root, TOEZICHT_TEST_SYSTEMCTL=stub, TOEZICHT_NU=str(t))
            p = subprocess.run([PY, os.path.join(pakket, 'toezicht-plaats.py')] + list(args), env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
            uit = p.stdout.decode('utf-8', 'replace')
            uitvoer.append(uit)
            return p.returncode, uit

        def boom():
            uit = {}
            for d, _, fs in os.walk(root):
                for f_ in fs:
                    p = os.path.join(d, f_)
                    uit[os.path.relpath(p, root)] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            return uit

        def r(p):
            return os.path.join(root, p.lstrip('/'))

        code, uit = plaats(epoch('2026-12-03 10:00'), 'installeer')
        ok('plaats: droog op lege AX42 -> exit 1, voorwaarden genoemd, niets geschreven',
           code == 1 and uit.count('NIET KLAAR') >= 6 and boom() == {}, f'exit {code}, {uit.count("NIET KLAAR")} voorwaarden')
        geheim = 'NEP-GEHEIM-' + secrets.token_hex(12)
        for p in ('/etc/claude/claude1.env', '/etc/claude/claude4.env', '/etc/toezicht/telegram.env', '/etc/toezicht/deploykey'):
            os.makedirs(os.path.dirname(r(p)), exist_ok=True)
            with open(r(p), 'w') as fh:
                fh.write(f'X={geheim}\n')
            os.chmod(r(p), 0o600)
        with open(r('/etc/toezicht/toezicht.env'), 'w') as fh:
            fh.write('TOEZICHT_CLAUDE_BIN=/usr/local/bin/claude\nTOEZICHT_DAG_REPO=git@github.com:voorbeeld/repo.git\n'
                     'TOEZICHT_DAG_TAK=toezicht-dag\n')
        open(r('/etc/toezicht/github_known_hosts'), 'w').close()
        os.makedirs(r('/etc/systemd/system'))
        os.chmod(r('/etc/toezicht/telegram.env'), 0o644)
        code, uit = plaats(epoch('2026-12-03 10:00'), 'installeer')
        ok('plaats: geheim met modus 644 -> NIET KLAAR (root-only vereist)', code == 1 and 'niet root-only: /etc/toezicht/telegram.env' in uit)
        os.chmod(r('/etc/toezicht/telegram.env'), 0o600)
        leeg = boom()
        code, uit = plaats(epoch('2026-12-03 10:00'), 'installeer')
        ok('plaats: droog met alle voorwaarden -> exit 0, niets gewijzigd', code == 0 and boom() == leeg and 'DROOG zou doen: install' in uit,
           uit.strip().splitlines()[-1])
        for tijd in ('04:00', '05:00', '08:29'):
            code, uit = plaats(epoch(f'2026-12-03 {tijd}'), 'installeer', '--echt')
            ok(f'plaats: --echt om {tijd} geweigerd (04:00-08:30)', code == 2 and 'geweigerd' in uit and boom() == leeg)
        code, uit = plaats(epoch('2026-12-03 08:30'), 'installeer', '--echt')
        b = boom()
        geplaatst = all(b.get(p.lstrip('/')) == hashlib.sha256(open(os.path.join(PAKKET, s), 'rb').read()).hexdigest()
                        for s, p in [('toezicht.py', '/srv/toezicht/code/toezicht.py'), ('ronde-prompt.md', '/srv/toezicht/code/ronde-prompt.md')] +
                        [(f'units/{n}', f'/etc/systemd/system/{n}') for n in os.listdir(os.path.join(PAKKET, 'units')) if n.startswith('toezicht-')])
        ok('plaats: --echt om 08:30 -> exit 0, 8 bestanden sha-gelijk geplaatst', code == 0 and geplaatst, uit.strip().splitlines()[-1])
        ok('plaats: geen tmp-bestanden achtergebleven', not [k for k in b if '.tmp' in k])
        ok('plaats: mappen data/state/hartslag gemaakt', all(os.path.isdir(r(p)) for p in
                                                             ('/srv/toezicht/data', '/srv/toezicht/state/home', '/srv/toezicht/hartslag')))
        ok('plaats: zonder --aan geen timers aangezet', 'enable' not in lees(calls) and 'daemon-reload' in lees(calls))
        with open(r('/srv/toezicht/code/toezicht.py'), 'w') as fh:
            fh.write('# oude versie\n')
        code, uit = plaats(epoch('2026-12-03 10:00'), 'installeer', '--echt', '--aan')
        res = glob.glob(r('/srv/toezicht/code/toezicht.py.reserve-*'))
        ok('plaats: overschrijven maakt eerst een reserve', code == 0 and len(res) == 1 and lees(res[0]) == '# oude versie\n')
        ok('plaats: ongewijzigde bestanden overgeslagen', uit.count('gelijk, overgeslagen') == 7, str(uit.count('gelijk, overgeslagen')))
        ok('plaats: --aan zet de 3 timers aan', 'enable --now toezicht-ronde.timer toezicht-uur.timer toezicht-dag.timer' in lees(calls))
        code, uit = plaats(epoch('2026-12-03 05:30'), 'terugzet', '--echt')
        ok('plaats: terugzet --echt om 05:30 geweigerd', code == 2)
        code, uit = plaats(epoch('2026-12-03 10:05'), 'terugzet', '--echt')
        ok('plaats: terugzet zet de reserve terug en zet de timers uit', code == 0 and lees(r('/srv/toezicht/code/toezicht.py')) == '# oude versie\n'
           and 'disable --now toezicht-ronde.timer' in lees(calls))
        code, uit = plaats(epoch('2026-12-03 10:06'), 'terugzet', '--echt')
        over = [n for n in os.listdir(r('/etc/systemd/system')) if n.startswith('toezicht-')]
        opzij = glob.glob(r('/etc/toezicht/teruggezet-*/*'))
        ok('plaats: tweede terugzet haalt de eerste installatie weg (opzij gezet, niet gewist)', code == 0 and over == [] and len(opzij) == 8,
           f'{len(opzij)} opzij')
        ok('plaats: data en geheimen blijven staan', os.path.isdir(r('/srv/toezicht/data')) and os.path.exists(r('/etc/toezicht/telegram.env')))
        code, uit = plaats(epoch('2026-12-03 10:10'), 'keten', '--dienst', 'keten-nacht', '--echt')
        dropin = r('/etc/systemd/system/keten-nacht.service.d/toezicht-stil.conf')
        ok('plaats: keten-stap als drop-in geplaatst (sha-gelijk)', code == 0 and os.path.exists(dropin) and lees(dropin) ==
           lees(os.path.join(PAKKET, 'units', 'keten-toezicht-stil.conf')))
        code, uit = plaats(epoch('2026-12-03 10:10'), 'keten', '--dienst', 'toezicht-ronde', '--echt')
        ok('plaats: keten-stap niet in een eigen toezicht-dienst', code == 2)
        code, uit = plaats(epoch('2026-12-03 10:11'), 'terugzet', '--echt')
        ok('plaats: terugzet van de keten-stap', code == 0 and not os.path.exists(dropin))
        kopie = os.path.join(w, 'kopie')
        shutil.copytree(PAKKET, kopie, ignore=shutil.ignore_patterns('proeven', '__pycache__', '.claude'))
        with open(os.path.join(kopie, 'units', 'toezicht-uur.timer'), 'a') as fh:
            fh.write('#\n')
        code, uit = plaats(epoch('2026-12-03 10:20'), 'installeer', pakket=kopie)
        ok('plaats: één byte anders in een kopie -> sha256 STOP (exit 2)', code == 2 and 'sha256 klopt niet: units/toezicht-uur.timer' in uit)
        with open(r('/etc/toezicht/toezicht.env'), 'a') as fh:
            fh.write('TOEZICHT_DAG_TAK=main\n')
        code, uit = plaats(epoch('2026-12-03 10:20'), 'installeer')
        ok('plaats: TOEZICHT_DAG_TAK=main -> NIET KLAAR', code == 1 and 'TOEZICHT_DAG_TAK=main is niet toegestaan' in uit)
        ok('plaats: geen geheim in de uitvoer (alleen stat, nooit lezen)', not any(geheim in u for u in uitvoer))
    finally:
        shutil.rmtree(w, ignore_errors=True)


DELEN = {'eenheden': deel_eenheden, 'ritme': deel_ritme, 'meldpad': deel_meldpad, 'stil': deel_stil, 'dag': deel_dag,
         'plaats': deel_plaats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--deel', required=True, choices=sorted(DELEN))
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    naam = f'toezicht-{a.deel}'
    buf = io.StringIO()

    class Tee:
        def write(self, s):
            sys.__stdout__.write(s)
            buf.write(s)

        def flush(self):
            sys.__stdout__.flush()

    sys.stdout = Tee()
    print(f'proef {naam} start {dt.datetime.now(TZ).isoformat(timespec="seconds")} (python {sys.version.split()[0]}, {PAKKET})')
    try:
        DELEN[a.deel]()
    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stdout)
        FOUTEN.append(f'onverwachte fout {type(e).__name__}')
    code = 1 if FOUTEN else 0
    print(f'proef {naam}: {"GROEN" if not FOUTEN else "ROOD"} ({len(FOUTEN)} fouten{": " + "; ".join(FOUTEN) if FOUTEN else ""})')
    print(f'exitcode: {code}')
    sys.stdout = sys.__stdout__
    os.makedirs(os.path.dirname(os.path.abspath(a.log)), exist_ok=True)
    with open(a.log + '.tmp', 'w', encoding='utf-8') as fh:
        fh.write(buf.getvalue())
    os.replace(a.log + '.tmp', a.log)
    sys.exit(code)


if __name__ == '__main__':
    main()
