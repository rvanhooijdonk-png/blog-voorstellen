#!/usr/bin/env python3
"""installeer-ax42-8830.py (ax42-8830): zet de artikelstudio als systemd-dienst artikelstudio-8830 op de AX42. Alleen standaardbibliotheek.

Plakregel voor VERHUIS op de AX42 (LEES-MIJ stap 6), NADAT de overdrachtsmap (uit 'indeling-8830.py splits') via de bestaande route
in /srv/studio/tmp/overdracht/artikelstudio-<stand>/ staat. Niet-interactief; alles via sudo -n:
  sudo -n python3 -I installeer-ax42-8830.py --overdracht <map> --env <artikelstudio-8830.env>            DROOG (standaard)
  sudo -n python3 -I installeer-ax42-8830.py --overdracht <map> --env <artikelstudio-8830.env> --echt     uitvoeren (niet 04:00-08:30)
  python3 -I installeer-ax42-8830.py --overdracht <map> --env <bestand> --alleen-pakket                   stap 1-4, zonder root (ook op de Mac)
Dit script kopieert niets naar of van een andere machine en opent geen ssh; het werkt alleen op de host waar het draait.

Paden (alles onder /srv/studio; niets onder /srv/bouwproef; ax42-b2-sync wordt niet aangeraakt):
  /srv/studio/code/artikelstudio-<stand>   CODE: precies CODE.sha256; root:studio, mappen 750, bestanden 640
  /srv/studio/code/artikelstudio           symlink -> artikelstudio-<stand> (vorige doel in artikelstudio.vorige, voor terugzetten)
  /srv/studio/code/artikelstudio-ax42      start/artikelstudio_ax42_start.py, topicgen/topics.zsh (+ symlink topics.py); root:studio
  /srv/studio/data/artikelstudio           STAAT; studio:studio. Bestaat hij al, dan wordt hij NIET aangeraakt (de draaiende staat wint)
  /srv/studio/tmp/artikelstudio            HOME/TMPDIR van de dienst; studio:studio 750
  Buiten /srv: /etc/artikelstudio-8830/artikelstudio-8830.env (root 600) en /etc/systemd/system/artikelstudio-8830.service.
  Credentials (alleen gecontroleerd op eigenaar/modus/ACL, nooit getoond): /etc/claude/claude3.env, /etc/artikelstudio-8830/{gemini,telegram}.

Stappen (elke stap GROEN vóór de volgende; bij ROOD: 'AFGEBROKEN bij stap <n>'):
   1 pakket      PAKKET.sha256 klopt; de unit heeft de vereiste afscherming en geen geheimen
   2 tijdvenster --echt niet van 04:00 tot 08:30 (Europe/Amsterdam)
   3 env         alleen bekende sleutels, geen <...>, geen geheimen; ORIGIN https; JWT-velden compleet als JWT=ja; TOPICS_WIJZE=nep
   4 overdracht  code = CODE.sha256 (elk bestand, geen extra), data = DATA.sha256, geen code in data; stand = sha8(CODE.sha256)
   5 host        root; systemctl, systemd-analyze, systemd-run, journalctl, ss, runuser; /usr/bin/python3 >= 3.10 compileert alle code
   6 basis       gebruiker studio (systeem, geen shell); /srv/studio, code, data, tmp = studio:studio 750
   7 credentials claude3.env, claude4.env, gemini, telegram: gewoon bestand, root:root, 600, geen ACL, niet leeg
   8 poort       8830 vrij, of al van artikelstudio-8830 (herinstallatie)
   9 code        artikelstudio-<stand> plaatsen (tmp + mv), sha na plaatsing = CODE.sha256; bestaat hij al, dan moet hij gelijk zijn
  10 ax42-laag   starter en topicgen-laag (tmp + mv, reserve bij een andere inhoud)
  11 symlink     artikelstudio -> artikelstudio-<stand> (atomisch); vorige doel in artikelstudio.vorige
  12 data        nieuw: data uit de overdracht (tmp + mv, sha na plaatsing); bestaand: niet aangeraakt. leren/, ax42/, tmp/artikelstudio
  13 env+unit    plaatsen (tmp + mv, reserve) + systemd-analyze verify
  14 controle    starter --controleer als studio met dezelfde credentials (systemd-run): CONTROLE GROEN
  15 start       daemon-reload, enable, restart; active en /gezond antwoordt (200, of 403 als JWT aan staat) binnen 30 s
  16 listener    precies één listener op 127.0.0.1:8830 en die is de MainPID
  17 rookproef   rookproef-8830.py (JWT nee: alle pagina's 200; JWT ja: zonder JWT overal 403)
  18 journal     de start staat erin; geen enkele credentialwaarde staat erin (alleen tellingen getoond)
Exit 0 = GROEN (droog: alle uitvoerbare controles groen), 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import datetime
import grp
import hashlib
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
EENHEID = 'artikelstudio-8830'
GEBRUIKER = 'studio'
BASIS = Path('/srv/studio')
CODEMAP, DATAMAP, TMPMAP = BASIS / 'code', BASIS / 'data', BASIS / 'tmp'
LINK = CODEMAP / 'artikelstudio'
VORIGE = CODEMAP / 'artikelstudio.vorige'
AX42 = CODEMAP / 'artikelstudio-ax42'
STAAT = DATAMAP / 'artikelstudio'
DIENSTTMP = TMPMAP / 'artikelstudio'
ETC = Path('/etc/artikelstudio-8830')
ENVDOEL = ETC / 'artikelstudio-8830.env'
UNITDOEL = Path('/etc/systemd/system') / f'{EENHEID}.service'
CREDS = {'claude3': Path('/etc/claude/claude3.env'), 'claude4': Path('/etc/claude/claude4.env'), 'gemini': ETC / 'gemini', 'telegram': ETC / 'telegram'}
PY = '/usr/bin/python3'
POORT = 8830
SLEUTELS = {'ARTIKELSTUDIO_ORIGIN', 'ARTIKELSTUDIO_JWT', 'ARTIKELSTUDIO_JWT_TEAM', 'ARTIKELSTUDIO_JWT_AUD', 'ARTIKELSTUDIO_JWT_EMAIL',
            'ARTIKELSTUDIO_CODEX_HOME', 'ARTIKELSTUDIO_CODEX_BIN', 'ARTIKELSTUDIO_TOPICS_WIJZE', 'ARTIKELSTUDIO_TELEGRAM_API'}
ORIGIN_RE = re.compile(r'https://(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
CODE_EXT = {'.py', '.js', '.mjs', '.cjs', '.css', '.html', '.sh', '.zsh'}
UNIT_EIS = ('User=studio', 'Group=studio', 'NoNewPrivileges=yes', 'PrivateTmp=yes', 'ProtectSystem=strict', 'ProtectHome=yes',
            'ReadOnlyPaths=/srv/studio/code', 'ReadWritePaths=/srv/studio/data/artikelstudio /srv/studio/tmp/artikelstudio -/srv/studio/codex2',
            'RestartPreventExitStatus=78', 'EnvironmentFile=/etc/artikelstudio-8830/artikelstudio-8830.env',
            'ExecStart=/usr/bin/python3 -B -I /srv/studio/code/artikelstudio-ax42/start/artikelstudio_ax42_start.py')
PAKKET_PLAATS = {'artikelstudio_ax42_start.py': AX42 / 'start' / 'artikelstudio_ax42_start.py',
                 'topics-ax42.zsh': AX42 / 'topicgen' / 'topics.zsh'}


class Rood(Exception):
    pass


STAP = [0]
ECHT = [False]


def stap(n, wat):
    STAP[0] = n
    print(f'STAP {n} {wat}', flush=True)


def groen(t):
    print(f'   GROEN {t}', flush=True)


def zou(t):
    print(f"   {'DOE' if ECHT[0] else 'ZOU'}: {t}", flush=True)


def rood(t):
    raise Rood(t)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    return h.hexdigest()


def lees_lijst(p, slot=None):
    """fix1: met slot='DATA' moet de lijst eindigen op de slotregel van indeling-8830.py (aantal + inhoud-sha); anders ROOD."""
    tekst = Path(p).read_text(encoding='utf-8')
    if slot:
        regels = [r for r in tekst.splitlines(keepends=True)]
        while regels and not regels[-1].strip():
            regels.pop()
        romp = ''.join(regels[:-1])
        n = sum(1 for r in romp.splitlines() if r.strip())
        verwacht = f'# slot {slot}: {n} bestanden, inhoud-sha256 {hashlib.sha256(romp.encode()).hexdigest()}'
        if not regels or regels[-1].rstrip('\n') != verwacht:
            rood(f'{Path(p).name}: geen kloppende slotregel (leeg, afgekort of gewijzigd)')
        tekst = romp
    uit = {}
    for regel in tekst.splitlines():
        if regel.strip():
            h, sep, naam = regel.partition('  ')
            if not sep or not re.fullmatch(r'[0-9a-f]{64}', h) or naam.startswith('/') or '..' in naam.split('/'):
                rood(f'{Path(p).name}: ongeldige regel {regel[:80]!r}')
            uit[naam] = h
    return uit


def vergelijk(map_, lijst, wat):
    map_ = Path(map_)
    echt = {q.relative_to(map_).as_posix() for q in map_.rglob('*') if q.is_file() or q.is_symlink()} if map_.is_dir() else set()
    fout = [f'ontbreekt {n}' for n in sorted(set(lijst) - echt)] + [f'extra {n}' for n in sorted(echt - set(lijst))]
    fout += [f'sha256 wijkt af: {n}' for n in sorted(set(lijst) & echt) if (map_ / n).is_symlink() or sha256(map_ / n) != lijst[n]]
    if fout:
        rood(f'{wat} {map_}: {len(fout)} afwijkingen: ' + '; '.join(fout[:6]))
    return len(lijst)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL, **kw)


def nu_amsterdam(klok=None):
    if klok:
        u, m = klok.split(':')
        return int(u), int(m)
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.now(ZoneInfo('Europe/Amsterdam'))
    except Exception:  # noqa: BLE001
        print('   LET OP: geen tijdzonedatabase; lokale klok gebruikt')
        t = datetime.datetime.now()
    return t.hour, t.minute


def tijdstempel():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S')


# -- stap 1-4 (zonder root) ----------------------------------------------------------------------------------------------------
def pakket():
    lijst = lees_lijst(HIER / 'PAKKET.sha256')
    for naam, h in lijst.items():
        if not (HIER / naam).is_file() or sha256(HIER / naam) != h:
            rood(f'pakketbestand ontbreekt of wijkt af van PAKKET.sha256: {naam}')
    unit = (HIER / f'{EENHEID}.service').read_text(encoding='utf-8')
    regels = [r.strip() for r in unit.splitlines() if r.strip() and not r.startswith('#')]
    for eis in UNIT_EIS:
        if eis not in regels:
            rood(f'unit mist de regel: {eis}')
    if any(r.startswith(('User=root', 'DynamicUser=no')) for r in regels):
        rood('unit draait als root')
    for r in regels:
        if r.startswith(('Environment=', 'ExecStart=')) and re.search(r'(?i)(token|secret|passw|api_?key|auth)\w*=', r):
            rood(f'unit zet een geheim in Environment/ExecStart: {r[:60]}')
    creds = [r.split('=', 1)[1] for r in regels if r.startswith('LoadCredential=')]
    if sorted(c.split(':')[0] for c in creds) != sorted(CREDS) or any(Path(c.split(':', 1)[1]) != CREDS[c.split(':')[0]] for c in creds):
        rood(f'unit: LoadCredential moet precies {", ".join(f"{k}:{v}" for k, v in CREDS.items())} zijn')
    groen(f'{len(lijst)} pakketbestanden = PAKKET.sha256; unit: User=studio, NoNewPrivileges, ProtectSystem=strict, PrivateTmp, '
          f'ReadWritePaths alleen data/tmp/codex2, 4 LoadCredential, geen geheim in Environment of ExecStart')


def lees_env(pad):
    env = {}
    for n, r in enumerate(Path(pad).read_text(encoding='utf-8').splitlines(), 1):
        r = r.strip()
        if not r or r.startswith('#'):
            continue
        k, sep, v = r.partition('=')
        if not sep or k not in SLEUTELS:
            rood(f'env regel {n}: onbekende sleutel of geen SLEUTEL=waarde ({k[:40]!r})')
        if k in env:
            rood(f'env: {k} staat er twee keer in')
        if any(c.isspace() for c in v) or v[:1] in ('"', "'") or '<' in v or '>' in v:
            rood(f'env: {k} heeft witruimte, aanhalingstekens of een <...>-waarde')
        env[k] = v
    return env


def controleer_env(env):
    for k in ('ARTIKELSTUDIO_ORIGIN', 'ARTIKELSTUDIO_JWT', 'ARTIKELSTUDIO_CODEX_HOME', 'ARTIKELSTUDIO_CODEX_BIN', 'ARTIKELSTUDIO_TOPICS_WIJZE'):
        if not env.get(k):
            rood(f'env: {k} ontbreekt of is leeg')
    if not ORIGIN_RE.fullmatch(env['ARTIKELSTUDIO_ORIGIN']):
        rood('env: ARTIKELSTUDIO_ORIGIN moet https://<host> zijn (kleine letters, zonder poort, pad of slash)')
    if env['ARTIKELSTUDIO_JWT'] not in ('ja', 'nee'):
        rood('env: ARTIKELSTUDIO_JWT moet ja of nee zijn')
    if env['ARTIKELSTUDIO_JWT'] == 'ja':
        if not re.fullmatch(r'(?:[a-z0-9-]+\.)+cloudflareaccess\.com', env.get('ARTIKELSTUDIO_JWT_TEAM', '')):
            rood('env: ARTIKELSTUDIO_JWT_TEAM moet <team>.cloudflareaccess.com zijn')
        if not re.fullmatch(r'[0-9a-f]{64}', env.get('ARTIKELSTUDIO_JWT_AUD', '')):
            rood('env: ARTIKELSTUDIO_JWT_AUD moet de AUD-tag zijn (64 hex)')
        if not re.fullmatch(r'[^@\s,]+@[^@\s,]+\.[a-z]{2,63}(,[^@\s,]+@[^@\s,]+\.[a-z]{2,63})*', env.get('ARTIKELSTUDIO_JWT_EMAIL', '')):
            rood('env: ARTIKELSTUDIO_JWT_EMAIL moet een of meer e-mailadressen zijn (komma-gescheiden)')
    if not env['ARTIKELSTUDIO_CODEX_HOME'].startswith('/srv/studio/'):
        rood('env: ARTIKELSTUDIO_CODEX_HOME moet onder /srv/studio/ liggen (besluit: /srv/studio/codex2)')
    if not env['ARTIKELSTUDIO_CODEX_BIN'].startswith('/'):
        rood('env: ARTIKELSTUDIO_CODEX_BIN moet een absoluut pad zijn')
    if env['ARTIKELSTUDIO_TOPICS_WIJZE'] != 'nep':
        rood("env: ARTIKELSTUDIO_TOPICS_WIJZE: alleen 'nep' (echt vraagt eerst een aanpassing van topics.py; LEES-MIJ 'Grenzen')")
    for k, v in env.items():
        if k != 'ARTIKELSTUDIO_JWT_AUD' and (re.fullmatch(r'[A-Za-z0-9_\-:.]{32,}', v) and not v.startswith(('/', 'https://'))):
            rood(f'env: {k} lijkt op een geheim; geheimen alleen via LoadCredential')
    groen(f"env: {len(env)} sleutels; origin {env['ARTIKELSTUDIO_ORIGIN']}, jwt {env['ARTIKELSTUDIO_JWT']}, "
          f"codex2 {env['ARTIKELSTUDIO_CODEX_HOME']}, topics {env['ARTIKELSTUDIO_TOPICS_WIJZE']}")


def overdracht(o):
    for naam in ('code', 'CODE.sha256', 'DATA.sha256'):
        if not (o / naam).exists():
            rood(f'overdracht: {o / naam} ontbreekt')
    n_code = vergelijk(o / 'code', lees_lijst(o / 'CODE.sha256'), 'CODE')
    dl = lees_lijst(o / 'DATA.sha256', slot='DATA')
    n_data = vergelijk(o / 'data', dl, 'DATA') if (o / 'data').is_dir() else (0 if not dl else rood('overdracht: data/ ontbreekt'))
    if [n for n in dl if Path(n).suffix in CODE_EXT]:
        rood('overdracht: code in de data')
    for nodig in ('server.py', 'studio/logica.py', 'web/board.html', 'topicgen/topics.py', 'topicgen/topics.zsh'):
        if nodig not in lees_lijst(o / 'CODE.sha256'):
            rood(f'overdracht: {nodig} ontbreekt in CODE.sha256')
    stand = hashlib.sha256((o / 'CODE.sha256').read_bytes()).hexdigest()[:8]
    groen(f'stand {stand}: CODE {n_code} bestanden = CODE.sha256; DATA {n_data} bestanden = DATA.sha256; geen code in data')
    return stand, n_data


# -- hulp voor stap 5-18 (root) --------------------------------------------------------------------------------------------------
def eigenaar(p):
    s = os.lstat(p)
    return pwd.getpwuid(s.st_uid).pw_name, grp.getgrgid(s.st_gid).gr_name, stat.S_IMODE(s.st_mode)


def heeft_acl(p):
    try:
        return 'system.posix_acl_access' in os.listxattr(p, follow_symlinks=False)
    except (OSError, AttributeError):
        return False


def zet_rechten(wortel, gebruiker, groep, dmode, fmode):
    uid, gid = pwd.getpwnam(gebruiker).pw_uid, grp.getgrnam(groep).gr_gid
    for d, dirs, files in os.walk(wortel):
        os.chown(d, uid, gid)
        os.chmod(d, dmode)
        for f in files:
            q = os.path.join(d, f)
            if not os.path.islink(q):
                os.chown(q, uid, gid)
                os.chmod(q, fmode)


def kopieer_boom(bron, doel):
    for q in sorted(Path(bron).rglob('*')):
        rel = q.relative_to(bron)
        if q.is_dir():
            (doel / rel).mkdir(parents=True, exist_ok=True)
        else:
            (doel / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(q, doel / rel)
    Path(doel).mkdir(parents=True, exist_ok=True)


def plaats_bestand(bron, doel, eig, mode):
    """tmp + mv; bestaat het doel met een andere inhoud, dan eerst een reserve <doel>.reserve-<tijd>. Geeft een omschrijving."""
    doel = Path(doel)
    if doel.is_file() and sha256(doel) == sha256(bron) and eigenaar(doel) == (*eig, mode):
        return f'{doel}: al gelijk'
    if not ECHT[0]:
        return f'{doel}: zou plaatsen' + (' (reserve van de huidige)' if doel.exists() else '')
    doel.parent.mkdir(parents=True, exist_ok=True)
    reserve = ''
    if doel.exists():
        r = doel.with_name(f'{doel.name}.reserve-{tijdstempel()}')
        shutil.copy2(doel, r)
        reserve = f' (reserve {r.name})'
    tmp = doel.with_name(f'.{doel.name}.tmp-{os.getpid()}')
    shutil.copy2(bron, tmp)
    os.chown(tmp, pwd.getpwnam(eig[0]).pw_uid, grp.getgrnam(eig[1]).gr_gid)
    os.chmod(tmp, mode)
    os.replace(tmp, doel)
    if sha256(doel) != sha256(bron):
        rood(f'{doel}: sha na plaatsen wijkt af')
    return f'{doel}: geplaatst{reserve}'


def systemctl(*a):
    return run(['systemctl', *a])


def eigenschap(naam):
    return systemctl('show', '-p', naam, '--value', EENHEID).stdout.strip()


def listeners():
    r = run(['ss', '-Htlnp', f'sport = :{POORT}'])
    return [x for x in r.stdout.splitlines() if x.strip()]


def http_status(pad):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{POORT}{pad}', timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return None


# -- de stappen ------------------------------------------------------------------------------------------------------------------
def installeer(a):
    o = Path(a.overdracht).resolve()
    stap(1, 'pakket (PAKKET.sha256 en unit)')
    pakket()
    stap(2, 'tijdvenster')
    if ECHT[0] and (4, 0) <= nu_amsterdam(a.klok) < (8, 30):
        rood('--echt niet tussen 04:00 en 08:30 (Europe/Amsterdam); probeer het daarna opnieuw')
    groen('droog: geen tijdgrens' if not ECHT[0] else f'{"%02d:%02d" % nu_amsterdam(a.klok)} valt buiten 04:00-08:30')
    stap(3, f'env ({a.env})')
    env = lees_env(a.env)
    controleer_env(env)
    stap(4, f'overdracht ({o})')
    stand, n_data = overdracht(o)
    if a.alleen_pakket:
        print(f'PAKKETCONTROLE GROEN: stap 1-4, stand {stand} (stap 5-18 alleen op de AX42 als root)')
        return 0
    code_doel = CODEMAP / f'artikelstudio-{stand}'

    stap(5, 'host')
    if os.geteuid() != 0:
        rood('niet als root (gebruik: sudo -n python3 -I installeer-ax42-8830.py ...)')
    for prog in ('systemctl', 'systemd-analyze', 'systemd-run', 'journalctl', 'ss', 'runuser'):
        if not shutil.which(prog):
            rood(f'{prog} ontbreekt')
    r = run([PY, '-B', '-I', '-c', 'import sys, pathlib; assert sys.version_info >= (3, 10), sys.version; '
             'n = 0\nfor p in sorted(pathlib.Path(sys.argv[1]).rglob("*.py")):\n    compile(p.read_bytes(), str(p), "exec"); n += 1\n'
             'print(sys.version.split()[0], n)', str(o / 'code')])
    if r.returncode != 0:
        rood(f'{PY}: ouder dan 3.10 of de code compileert niet: {(r.stderr or r.stdout).strip().splitlines()[-1:]}')
    groen(f'systemd-hulpmiddelen aanwezig; {PY} {r.stdout.split()[0]} compileert {r.stdout.split()[1]} .py-bestanden')

    stap(6, f'basis {BASIS} (gebruiker {GEBRUIKER})')
    try:
        pw = pwd.getpwnam(GEBRUIKER)
        if pw.pw_shell not in ('/usr/sbin/nologin', '/sbin/nologin', '/bin/false', '/usr/bin/false') or pw.pw_uid >= 1000:
            rood(f'gebruiker {GEBRUIKER} is geen systeemgebruiker zonder shell (uid {pw.pw_uid}, shell {pw.pw_shell})')
        groen(f'gebruiker {GEBRUIKER}: uid {pw.pw_uid}, shell {pw.pw_shell}')
    except KeyError:
        zou(f'useradd --system --home-dir {BASIS} --no-create-home --shell /usr/sbin/nologin {GEBRUIKER}')
        if ECHT[0]:
            r = run(['useradd', '--system', '--home-dir', str(BASIS), '--no-create-home', '--shell', '/usr/sbin/nologin', GEBRUIKER])
            if r.returncode != 0:
                rood(f'useradd: {r.stderr.strip()}')
    for d in (BASIS, CODEMAP, DATAMAP, TMPMAP):
        if d.exists():
            if d.is_symlink() or eigenaar(d) != (GEBRUIKER, GEBRUIKER, 0o750):
                rood(f'{d} bestaat met eigenaar/modus {eigenaar(d)}; verwacht studio:studio 750 (niet stil aangepast; meld aan TOEZICHT)')
        else:
            zou(f'install -d -o {GEBRUIKER} -g {GEBRUIKER} -m 0750 {d}')
            if ECHT[0]:
                d.mkdir()
                os.chown(d, pwd.getpwnam(GEBRUIKER).pw_uid, grp.getgrnam(GEBRUIKER).gr_gid)
                os.chmod(d, 0o750)
    groen(f'{BASIS}, code, data, tmp = studio:studio 750')

    stap(7, 'credentials (alleen eigenaar, modus en ACL; inhoud niet gelezen)')
    for naam, p in CREDS.items():
        if not p.exists() or p.is_symlink() or not p.is_file():
            rood(f'{p} ontbreekt of is geen gewoon bestand (LEES-MIJ stap 4)')
        if eigenaar(p) != ('root', 'root', 0o600) or heeft_acl(p) or p.stat().st_size == 0:
            rood(f'{p}: verwacht root:root 600, geen ACL, niet leeg (gevonden {eigenaar(p)}, ACL {heeft_acl(p)})')
    groen('claude3.env, claude4.env, gemini, telegram: root:root 600, geen ACL, niet leeg')

    stap(8, f'poort {POORT}')
    ls = listeners()
    actief = systemctl('is-active', EENHEID).stdout.strip() == 'active'
    if ls and not (actief and all(f'pid={eigenschap("MainPID")},' in x for x in ls)):
        rood(f'{POORT} is bezet door iets anders dan {EENHEID}: {ls[0][:120]}')
    groen(f'{POORT} vrij' if not ls else f'{POORT} is van de draaiende {EENHEID} (herinstallatie)')

    stap(9, f'code {code_doel}')
    lijst = lees_lijst(o / 'CODE.sha256')
    if code_doel.exists():
        vergelijk(code_doel, lijst, 'CODE (bestaand)')
        groen(f'{code_doel} bestaat al en is gelijk aan CODE.sha256 ({len(lijst)}); niet opnieuw geplaatst')
    else:
        zou(f'{o}/code -> {code_doel} (tmp + mv), root:studio 750/640, sha na plaatsen')
        if ECHT[0]:
            tmp = CODEMAP / f'.artikelstudio-{stand}.tmp-{os.getpid()}'
            kopieer_boom(o / 'code', tmp)
            zet_rechten(tmp, 'root', GEBRUIKER, 0o750, 0o640)
            vergelijk(tmp, lijst, 'CODE (na plaatsen)')
            os.rename(tmp, code_doel)
            groen(f'{code_doel}: {len(lijst)} bestanden, sha na plaatsen = CODE.sha256')

    stap(10, f'ax42-laag {AX42}')
    for naam, doel in PAKKET_PLAATS.items():
        if ECHT[0]:
            for d in (AX42, doel.parent):
                d.mkdir(exist_ok=True)
                os.chown(d, 0, grp.getgrnam(GEBRUIKER).gr_gid)
                os.chmod(d, 0o750)
        print('   ' + plaats_bestand(HIER / naam, doel, ('root', GEBRUIKER), 0o640))
    tp = AX42 / 'topicgen' / 'topics.py'
    if os.path.islink(tp) and os.readlink(tp) == str(LINK / 'topicgen' / 'topics.py'):
        groen(f'{tp} -> {LINK}/topicgen/topics.py')
    elif tp.exists() and not tp.is_symlink():
        rood(f'{tp} is geen symlink')
    else:
        zou(f'ln -s {LINK}/topicgen/topics.py {tp}')
        if ECHT[0]:
            t = tp.with_name(f'.topics.py.tmp-{os.getpid()}')
            os.symlink(LINK / 'topicgen' / 'topics.py', t)
            os.replace(t, tp)

    stap(11, f'symlink {LINK} -> {code_doel.name}')
    if LINK.exists() and not LINK.is_symlink():
        rood(f'{LINK} is een echte map; verwacht een symlink (niet stil aangepast)')
    huidig = os.readlink(LINK) if LINK.is_symlink() else None
    if huidig == code_doel.name:
        groen(f'{LINK} wijst al naar {code_doel.name}')
    else:
        zou(f'{LINK} -> {code_doel.name} (atomisch)' + (f'; vorige doel {huidig} in {VORIGE.name}' if huidig else ''))
        if ECHT[0]:
            if huidig:
                t = VORIGE.with_name(f'.{VORIGE.name}.tmp-{os.getpid()}')
                t.write_text(huidig + '\n', encoding='utf-8')
                os.replace(t, VORIGE)
            t = LINK.with_name(f'.artikelstudio.link-{os.getpid()}')
            os.symlink(code_doel.name, t)
            os.replace(t, LINK)
            groen(f'{LINK} -> {os.readlink(LINK)}')

    stap(12, f'data {STAAT}')
    if STAAT.exists():
        n = sum(1 for q in STAAT.rglob('*') if q.is_file())
        if eigenaar(STAAT)[:2] != (GEBRUIKER, GEBRUIKER):
            rood(f'{STAAT} is niet van studio:studio ({eigenaar(STAAT)})')
        groen(f'{STAAT} bestaat al ({n} bestanden): niet aangeraakt' + (f'; de {n_data} databestanden uit de overdracht zijn genegeerd' if n_data else ''))
    else:
        zou(f'{o}/data ({n_data} bestanden) -> {STAAT} (tmp + mv), studio:studio 750/640, sha na plaatsen')
        if ECHT[0]:
            tmp = DATAMAP / f'.artikelstudio.tmp-{os.getpid()}'
            if (o / 'data').is_dir():
                kopieer_boom(o / 'data', tmp)
            tmp.mkdir(exist_ok=True)
            vergelijk(tmp, lees_lijst(o / 'DATA.sha256', slot='DATA'), 'DATA (na plaatsen)')
            zet_rechten(tmp, GEBRUIKER, GEBRUIKER, 0o750, 0o640)
            os.rename(tmp, STAAT)
            groen(f'{STAAT}: {n_data} bestanden, sha na plaatsen = DATA.sha256')
    for d in (STAAT / 'leren', STAAT / 'ax42', DIENSTTMP):
        if not d.exists():
            zou(f'install -d -o studio -g studio -m 0750 {d}')
            if ECHT[0]:
                d.mkdir()
                os.chown(d, pwd.getpwnam(GEBRUIKER).pw_uid, grp.getgrnam(GEBRUIKER).gr_gid)
                os.chmod(d, 0o750)

    stap(13, 'env en unit')
    if ECHT[0]:
        ETC.mkdir(mode=0o700, exist_ok=True)
    print('   ' + plaats_bestand(Path(a.env), ENVDOEL, ('root', 'root'), 0o600))
    print('   ' + plaats_bestand(HIER / f'{EENHEID}.service', UNITDOEL, ('root', 'root'), 0o644))
    verify_pad = UNITDOEL if ECHT[0] else HIER / f'{EENHEID}.service'
    r = run(['systemd-analyze', 'verify', str(verify_pad)])
    meld = [x for x in (r.stderr + r.stdout).splitlines() if EENHEID in x or 'artikelstudio' in x]
    if r.returncode != 0 or meld:
        if ECHT[0]:
            rood(f'systemd-analyze verify: {(meld or [r.stderr.strip()])[:3]}')
        print(f'   LET OP (droog; de paden bestaan pas na --echt): {(meld or [r.stderr.strip()])[:2]}')
    else:
        groen('systemd-analyze verify zonder meldingen')
    if not ECHT[0]:
        print('INSTALLATIE DROOG GROEN: stap 1-13 gecontroleerd; stap 14-18 alleen met --echt')
        return 0

    stap(14, 'controle als dienst (systemd-run, zelfde gebruiker, env en credentials)')
    props = ['-p', f'User={GEBRUIKER}', '-p', f'Group={GEBRUIKER}', '-p', f'EnvironmentFile={ENVDOEL}', '-p', 'NoNewPrivileges=yes',
             '-p', 'ProtectSystem=strict', '-p', 'PrivateTmp=yes', '-p', f'ReadOnlyPaths={CODEMAP}',
             '-p', f'Environment=HOME={DIENSTTMP} TMPDIR={DIENSTTMP}'] + \
            [x for k, p in CREDS.items() for x in ('-p', f'LoadCredential={k}:{p}')]
    r = run(['systemd-run', '--wait', '--pipe', '--quiet', '--collect', *props, PY, '-B', '-I', str(PAKKET_PLAATS['artikelstudio_ax42_start.py']),
             '--controleer'], timeout=120)
    for x in (r.stdout + r.stderr).splitlines()[-6:]:
        print(f'   | {x}')
    if r.returncode != 0 or 'CONTROLE GROEN' not in r.stdout:
        rood(f'starter --controleer als dienst: exit {r.returncode}')

    stap(15, 'start')
    for cmd in (('daemon-reload',), ('enable', EENHEID), ('restart', EENHEID)):
        r = systemctl(*cmd)
        if r.returncode != 0:
            rood(f'systemctl {" ".join(cmd)}: {r.stderr.strip()[:200]}')
    jwt = env['ARTIKELSTUDIO_JWT'] == 'ja'
    status = None
    for _ in range(30):
        time.sleep(1)
        status = http_status('/gezond')
        if systemctl('is-active', EENHEID).stdout.strip() == 'active' and status == (403 if jwt else 200):
            break
    else:
        rood(f'na 30 s: {systemctl("is-active", EENHEID).stdout.strip()}, /gezond {status} (journalctl -u {EENHEID} -n 30 -o cat)')
    groen(f'active; /gezond {status}' + (' (JWT aan: 403 zonder token is goed)' if jwt else ''))

    stap(16, 'listener = MainPID')
    pid, ls = eigenschap('MainPID'), listeners()
    if len(ls) != 1 or f'127.0.0.1:{POORT}' not in ls[0] or f'pid={pid},' not in ls[0]:
        rood(f'verwacht één listener 127.0.0.1:{POORT} met pid {pid}; gevonden: {ls}')
    groen(f'één listener 127.0.0.1:{POORT}, pid {pid} = MainPID, gebruiker {eigenaar(f"/proc/{pid}")[0]}')

    stap(17, 'rookproef')
    heeft_artikel = any((STAAT / 'artikelen').glob('*/artikel.json'))
    cmd = [PY, '-I', str(HIER / 'rookproef-8830.py'), '--profiel', '8830'] + (['--jwt-aan'] if jwt else ([] if heeft_artikel else ['--zonder-artikel']))
    r = run(cmd, timeout=180)
    for x in r.stdout.splitlines():
        print(f'   | {x}')
    if r.returncode != 0:
        rood('rookproef-8830.py ROOD')

    stap(18, 'journal')
    j = run(['journalctl', '-u', EENHEID, '-b', '-o', 'cat', '--no-pager']).stdout
    if 'artikelstudio_ax42_start: configuratie in orde' not in j:
        rood('journal noemt de start niet')
    waarden = []
    for naam, p in CREDS.items():
        tekst = p.read_text(encoding='utf-8', errors='replace')
        waarden += [v.strip().strip('"\'') for r_ in tekst.splitlines() for v in [r_.partition('=')[2] or r_]]
    treffers = sum(j.count(w) for w in waarden if len(w) >= 8)
    if treffers:
        rood(f'journal bevat {treffers} keer een credentialwaarde (niet getoond)')
    groen(f'journal: start aanwezig; 0 credentialwaarden ({sum(1 for w in waarden if len(w) >= 8)} gezocht)')
    print(f'INSTALLATIE GROEN: {EENHEID} draait als {GEBRUIKER}, pid {pid}, stand {stand}, staat in {STAAT}')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--overdracht', required=True)
    ap.add_argument('--env', required=True)
    ap.add_argument('--echt', action='store_true')
    ap.add_argument('--alleen-pakket', action='store_true')
    ap.add_argument('--klok', help=argparse.SUPPRESS)      # alleen proeven: HH:MM in plaats van de echte klok
    a = ap.parse_args(argv)
    if a.echt and a.alleen_pakket:
        ap.error('--echt en --alleen-pakket sluiten elkaar uit')
    ECHT[0] = a.echt
    print(f"installeer-ax42-8830 ({'ECHT' if a.echt else 'DROOG'}{', alleen pakket' if a.alleen_pakket else ''})", flush=True)
    try:
        return installeer(a)
    except Rood as e:
        print(f'   ROOD {e}')
        print(f'AFGEBROKEN bij stap {STAP[0]}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
