#!/usr/bin/env python3
"""TOEZICHT als systemd-dienst op de AX42 (golf C). Alleen stdlib; draait als gebruiker toezicht.

Subcommando's (elk door een eigen systemd-timer gestart, behalve 'stil'):
  ronde  elke 15 min: claude -p met de rondeprompt op claude1, bij falen één keer op reserve claude4;
         na een gelukte ronde de hartslag bijwerken.
  uur    elk uur: uurmelding via Telegram (de tekst die de ronde in data/uurmelding.md zette, plus een telling).
  dag    23:50 (Europe/Amsterdam): dagsamenvatting als commit op één GitHub-tak, met geheimenfilter vóór de commit;
         pushen alleen als het akkoordbestand van Richard bestaat, nooit naar main/master.
  stil   dead-man-switch, eigen toezicht-stil.timer (elke 15 min, eigen DynamicUser, los van de keten-timer, zodat
         hij ook tijdens de PAUZE van de keten blijft tikken): hartslag ouder dan 45 min -> Telegram
         'TOEZICHT stil sinds <tijd>', hooguit 1 bericht per 3 uur.

Geheimen komen alleen uit $CREDENTIALS_DIRECTORY (systemd LoadCredential=). Ze gaan nooit naar argv, log of uitvoer:
de Telegram-token staat alleen in de URL van het HTTP-verzoek, claude-sleutels alleen in de omgeving van het kindproces.
TOEZICHT_NU (epoch) is alleen een proefhaak voor de klok; de units zetten hem niet.
"""
import argparse
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.request

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('Europe/Amsterdam')
except Exception:  # pragma: no cover - oudere python zonder tzdata: lokale tijd
    TZ = None

STIL_GRENS = 45 * 60          # hartslag ouder dan dit -> stil
STIL_HERHAAL = 3 * 3600       # hooguit 1 stil-bericht per 3 uur
TELEGRAM_MAX = 3800           # Telegram kapt bij 4096 tekens; ruimte voor de kop

GEHEIM_PATRONEN = [
    # privésleutel als heel blok (PEM, OpenSSH, PGP), ook zonder END-regel als de tekst is afgekapt
    re.compile(r'-----BEGIN ([A-Z0-9 ]*PRIVATE KEY[A-Z0-9 ]*)-----.*?(?:-----END \1-----|\Z)', re.S),
    # losse OpenSSH-sleutelregels zonder kop ('openssh-key-v1' in base64), plus de base64-regels die erop volgen
    re.compile(r'b3BlbnNzaC1rZXktdjE[A-Za-z0-9+/=]*(?:[ \t]*\r?\n[ \t]*[A-Za-z0-9+/=]{16,})*'),
    re.compile(r'\b\d{8,10}:[A-Za-z0-9_-]{35}\b'),                 # Telegram-bottoken
    re.compile(r'sk-ant-[A-Za-z0-9_-]{16,}'),                       # Anthropic
    re.compile(r'\bsk-[A-Za-z0-9_-]{20,}'),                         # OpenAI-achtig
    re.compile(r'\bgh[pousr]_[A-Za-z0-9]{30,}'),                    # GitHub-token
    re.compile(r'\bgithub_pat_[A-Za-z0-9_]{20,}'),
    re.compile(r'\bAKIA[0-9A-Z]{16}\b'),                            # AWS
    re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b'),                       # Google API
    re.compile(r'(?i)\b(?:token|secret|password|wachtwoord|api[_-]?key)\b\s*[:=]\s*["\']?[^\s"\']{8,}'),
]


# ---------- klok en paden ----------

def nu():
    v = os.environ.get('TOEZICHT_NU')
    return float(v) if v else time.time()


def lokaal(t):
    return dt.datetime.fromtimestamp(t, TZ) if TZ else dt.datetime.fromtimestamp(t)


def hhmm(t):
    return lokaal(t).strftime('%H:%M')


def pad(sleutel, standaard):
    return os.environ.get(sleutel) or standaard


def data_map():
    return pad('TOEZICHT_DATA', '/srv/toezicht/data')


def state_map():
    return pad('TOEZICHT_STATE', '/srv/toezicht/state')


def droog():
    return os.environ.get('TOEZICHT_DROOG', '') in ('1', 'ja', 'true')


def schrijf_atomair(p, tekst, modus=0o640):
    """tmp + rename in dezelfde map, zodat een lezer nooit een half bestand ziet."""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = f'{p}.tmp-{os.getpid()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(tekst)
    os.chmod(tmp, modus)
    os.replace(tmp, p)


def voeg_toe_jsonl(p, rec):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def lees_jsonl(p):
    uit = []
    if not os.path.exists(p):
        return uit
    with open(p, encoding='utf-8', errors='replace') as f:
        for r in f:
            r = r.strip()
            if r:
                try:
                    uit.append(json.loads(r))
                except ValueError:
                    continue
    return uit


# ---------- geheimen ----------

def lees_env_bestand(p):
    uit = {}
    with open(p, encoding='utf-8', errors='replace') as f:
        for r in f:
            r = r.strip()
            if not r or r.startswith('#') or '=' not in r:
                continue
            k, v = r.split('=', 1)
            k = k.strip()
            if k.startswith('export '):
                k = k[7:].strip()
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', k):
                uit[k] = v.strip().strip('"').strip("'")
    return uit


def credential(naam):
    d = os.environ.get('CREDENTIALS_DIRECTORY')
    if not d:
        return None
    p = os.path.join(d, naam)
    return p if os.path.isfile(p) else None


def geheime_waarden():
    """Letterlijke waarden uit alle geladen credentials (>= 8 tekens), om ook onbekende tokenvormen weg te filteren.
    Een sleutelbestand (deploy key, geen KEY=VALUE) levert elke regel van het blok, zodat ook een los geplakte regel wegvalt."""
    d = os.environ.get('CREDENTIALS_DIRECTORY')
    uit = set()
    if not d or not os.path.isdir(d):
        return uit
    for naam in os.listdir(d):
        p = os.path.join(d, naam)
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                inhoud = f.read()
            if 'PRIVATE KEY' in inhoud:
                uit.update(r.strip() for r in inhoud.splitlines() if len(r.strip()) >= 16 and not r.startswith('-----'))
                continue
            for v in lees_env_bestand(p).values():
                if len(v) >= 8:
                    uit.add(v)
        except OSError:
            continue
    return uit


def filter_geheimen(tekst, extra=()):
    """Geeft (gefilterde tekst, aantal treffers). Treffers worden [GEHEIM]."""
    n = 0
    for w in sorted(set(geheime_waarden()) | set(extra), key=len, reverse=True):
        if w and w in tekst:
            n += tekst.count(w)
            tekst = tekst.replace(w, '[GEHEIM]')
    for pat in GEHEIM_PATRONEN:
        tekst, k = pat.subn('[GEHEIM]', tekst)
        n += k
    return tekst, n


# ---------- Telegram ----------

def telegram_conf():
    naam = os.environ.get('TOEZICHT_TELEGRAM_CRED', 'toezicht-telegram')
    p = credential(naam)
    if not p:
        return None, None
    e = lees_env_bestand(p)
    return e.get('TELEGRAM_BOT_TOKEN'), e.get('TELEGRAM_CHAT_ID')


def meld(soort, tekst, logpad=None):
    """Stuur een Telegram-bericht. Droog: alleen loggen. Geeft 'droog', 'ok' of 'fout:<klasse>' terug.
    Het meldlog krijgt de gefilterde tekst, nooit de token."""
    logpad = logpad or os.path.join(data_map(), 'meldingen.jsonl')
    tekst, _ = filter_geheimen(tekst)
    if len(tekst) > TELEGRAM_MAX:
        tekst = tekst[:TELEGRAM_MAX] + '\n[ingekort]'
    if droog():
        uitkomst = 'droog'
    else:
        token, chat = telegram_conf()
        if not token or not chat:
            uitkomst = 'fout:geen-telegram-credential'
        else:
            api = os.environ.get('TOEZICHT_TELEGRAM_API', 'https://api.telegram.org')
            body = urllib.parse.urlencode({'chat_id': chat, 'text': tekst, 'disable_web_page_preview': 'true'}).encode()
            req = urllib.request.Request(f'{api}/bot{token}/sendMessage', data=body, method='POST',
                                         headers={'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8'})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    antw = json.loads(r.read().decode('utf-8', 'replace') or '{}')
                uitkomst = 'ok' if antw.get('ok') else 'fout:telegram-weigert'
            except Exception as e:  # netwerk of HTTP; de foutklasse is genoeg, de tekst kan de URL bevatten
                uitkomst = f'fout:{type(e).__name__}'
    voeg_toe_jsonl(logpad, {'tijd': nu(), 'soort': soort, 'tekst': tekst, 'uitkomst': uitkomst})
    print(f'melding {soort}: {uitkomst}')
    return uitkomst


# ---------- ronde ----------

def draai_claude(account, prompt):
    """Eén claude-run op een account. Geeft (exitcode, uitvoer). Sleutels alleen in env van het kind."""
    bin_ = os.environ.get('TOEZICHT_CLAUDE_BIN', 'claude')
    args = (os.environ.get('TOEZICHT_CLAUDE_ARGS') or '-p').split()
    cred = credential(account)
    if not cred:
        return 127, f'geen credential {account}'
    env = {
        'PATH': os.environ.get('PATH', '/usr/local/bin:/usr/bin:/bin'),
        'HOME': os.environ.get('HOME', os.path.join(state_map(), 'home')),
        'LANG': os.environ.get('LANG', 'C.UTF-8'),
        'CLAUDE_CONFIG_DIR': os.path.join(state_map(), account),
        'TOEZICHT_DATA': data_map(),
    }
    env.update(lees_env_bestand(cred))
    os.makedirs(env['CLAUDE_CONFIG_DIR'], exist_ok=True)
    limiet = int(os.environ.get('TOEZICHT_RONDE_TIMEOUT', '600'))
    try:
        p = subprocess.Popen([bin_] + args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env=env, start_new_session=True)
    except OSError as e:
        return 127, f'start mislukt: {type(e).__name__}'
    try:
        uit, _ = p.communicate(prompt.encode('utf-8'), timeout=limiet)
        return p.returncode, uit.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return 124, f'time-out na {limiet} s'


def samenvatting(uit):
    regels = [r.strip() for r in uit.splitlines() if r.strip()]
    return (regels[-1] if regels else '(geen uitvoer)')[:300]


def schrijf_hartslag(t):
    p = pad('TOEZICHT_HARTSLAG', '/srv/toezicht/hartslag/hartslag')
    schrijf_atomair(p, f'{int(t)} {lokaal(t).isoformat(timespec="seconds")}\n', 0o644)


def cmd_ronde(a):
    t0 = nu()
    prompt_pad = pad('TOEZICHT_PROMPT', '/srv/toezicht/code/ronde-prompt.md')
    with open(prompt_pad, encoding='utf-8') as f:
        prompt = f.read()
    pogingen = []
    gelukt = None
    for account in ('claude1', 'claude4'):
        code, uit = draai_claude(account, prompt)
        uit, _ = filter_geheimen(uit)
        stempel = lokaal(t0).strftime('%Y%m%d-%H%M')
        schrijf_atomair(os.path.join(data_map(), 'ronde-uit', f'{stempel}-{account}.txt'), uit)
        pogingen.append((account, code))
        if code == 0:
            gelukt = (account, uit)
            break
    staat_p = os.path.join(state_map(), 'account-staat')
    oud = open(staat_p).read().strip() if os.path.exists(staat_p) else 'claude1'
    nieuw = gelukt[0] if gelukt else 'beide-fout'
    rec = {'tijd': t0, 'pogingen': [{'account': a_, 'exit': c} for a_, c in pogingen],
           'account': gelukt[0] if gelukt else None, 'ok': bool(gelukt),
           'samenvatting': samenvatting(gelukt[1]) if gelukt else 'ronde mislukt'}
    voeg_toe_jsonl(os.path.join(data_map(), 'rondes.jsonl'), rec)
    if nieuw != oud:
        if nieuw == 'claude4':
            meld('account', f'TOEZICHT-ronde {hhmm(t0)} liep op reserve claude4 (claude1 gaf exit {pogingen[0][1]}).')
        elif nieuw == 'claude1':
            meld('account', f'TOEZICHT-ronde {hhmm(t0)} loopt weer op claude1.')
        else:
            meld('account', f'TOEZICHT-ronde {hhmm(t0)} mislukte op claude1 en op claude4 '
                            f'(exit {pogingen[0][1]} en {pogingen[-1][1]}). De hartslag blijft staan.')
        schrijf_atomair(staat_p, nieuw + '\n')
    if gelukt:
        schrijf_hartslag(nu())
        print(f'ronde ok op {gelukt[0]}')
        return 0
    print('ronde mislukt op beide accounts')
    return 1


# ---------- uur ----------

def cmd_uur(a):
    t = nu()
    rondes = [r for r in lees_jsonl(os.path.join(data_map(), 'rondes.jsonl')) if t - 3600 < r.get('tijd', 0) <= t]
    ok = [r for r in rondes if r.get('ok')]
    per = {}
    for r in ok:
        per[r['account']] = per.get(r['account'], 0) + 1
    verdeling = ', '.join(f'{k} {v}' for k, v in sorted(per.items())) or 'geen'
    regels = [f'TOEZICHT uurmelding {hhmm(t)}',
              f'Rondes het afgelopen uur: {len(rondes)}, gelukt {len(ok)} ({verdeling}).']
    if rondes:
        laatste = rondes[-1]
        regels.append(f'Laatste ronde {hhmm(laatste["tijd"])}: {laatste.get("samenvatting", "")}')
    else:
        regels.append('Let op: er liep het afgelopen uur geen ronde.')
    # uurmelding.md van de ronde gaat één keer mee: na verzenden gaat de GEFILTERDE tekst naar uurmelding-verstuurd/
    # en verdwijnt het origineel (een per ongeluk geplakt geheim blijft zo niet op schijf of in de back-up staan).
    um = os.path.join(data_map(), 'uurmelding.md')
    extra = None
    if os.path.exists(um):
        with open(um, encoding='utf-8', errors='replace') as f:
            extra, _ = filter_geheimen(f.read().strip())
        regels += ['', extra]
    uitkomst = meld('uur', '\n'.join(regels))
    if uitkomst in ('ok', 'droog'):
        if extra is not None:
            arch = os.path.join(data_map(), 'uurmelding-verstuurd', lokaal(t).strftime('%Y%m%d-%H%M') + '.md')
            schrijf_atomair(arch, extra + '\n')
            os.remove(um)
        return 0
    return 1


# ---------- dag ----------

# pre-push-hook in de dagrepo: git zelf weigert elke push naar een andere ref dan refs/heads/<tak> en elke verwijdering.
# GitHub-zijde: specifieke deploy key voor uitsluitend de eigen dagboekrepo.
PRE_PUSH = '''#!/bin/sh
# Geplaatst door toezicht.py dag: alleen naar refs/heads/TAK, nooit een tak of tag verwijderen.
while read lref lsha rref rsha; do
  if [ "$rref" != "refs/heads/TAK" ]; then echo "TOEZICHT pre-push: geweigerd: $rref (alleen refs/heads/TAK)" >&2; exit 1; fi
  case "$lsha" in *[!0]*) ;; *) echo "TOEZICHT pre-push: verwijderen geweigerd: $rref" >&2; exit 1;; esac
done
exit 0
'''

def git(repo, *args, env=None, check=True, met_treffers=False):
    p = subprocess.run(['git', '-C', repo, '-c', 'commit.gpgsign=false'] + list(args),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    uit, treffers = filter_geheimen(p.stdout.decode('utf-8', 'replace'))
    if check and p.returncode != 0:
        raise RuntimeError(f'git {args[0]} gaf exit {p.returncode}: {uit.strip()[:300]}')
    # Beslis op de telling vóór redactie; geef nooit de ruwe uitvoer terug.
    if met_treffers:
        return p.returncode, uit, treffers
    return p.returncode, uit


def git_env():
    env = dict(os.environ)
    env.update({'GIT_AUTHOR_NAME': 'TOEZICHT (AX42)', 'GIT_AUTHOR_EMAIL': 'toezicht@ax42.invalid',
                'GIT_COMMITTER_NAME': 'TOEZICHT (AX42)', 'GIT_COMMITTER_EMAIL': 'toezicht@ax42.invalid',
                'GIT_TERMINAL_PROMPT': '0'})
    sleutel = credential('deploykey')
    if not sleutel:
        raise RuntimeError('deploykey ontbreekt; geen andere SSH-identiteit toegestaan')
    if sleutel:
        kh = pad('TOEZICHT_KNOWN_HOSTS', '/etc/toezicht/github_known_hosts')
        env['GIT_SSH_COMMAND'] = (f'ssh -F /dev/null -i {sleutel} -o IdentityAgent=none -o IdentitiesOnly=yes -o BatchMode=yes '
                                  f'-o StrictHostKeyChecking=yes -o UserKnownHostsFile={kh}')
    return env


def dagtekst(t):
    dag = lokaal(t).date()
    rondes = [r for r in lees_jsonl(os.path.join(data_map(), 'rondes.jsonl')) if lokaal(r.get('tijd', 0)).date() == dag]
    # de eigen dag-meldingen tellen niet mee, anders verandert de samenvatting door haar eigen melding
    meldingen = [m for m in lees_jsonl(os.path.join(data_map(), 'meldingen.jsonl'))
                 if lokaal(m.get('tijd', 0)).date() == dag and m.get('soort') != 'dag']
    ok = [r for r in rondes if r.get('ok')]
    per = {}
    for r in ok:
        per[r['account']] = per.get(r['account'], 0) + 1
    regels = [f'# TOEZICHT dagsamenvatting {dag.isoformat()}', '',
              f'- Rondes: {len(rondes)}, gelukt {len(ok)}, mislukt {len(rondes) - len(ok)}.',
              f'- Per account: {", ".join(f"{k} {v}" for k, v in sorted(per.items())) or "geen"}.',
              f'- Meldingen via Telegram: {len(meldingen)}.']
    if ok:
        regels.append(f'- Eerste gelukte ronde {hhmm(ok[0]["tijd"])}, laatste {hhmm(ok[-1]["tijd"])}.')
    regels += ['', '## Meldingen', '']
    for m in meldingen:
        eerste = (m.get('tekst') or '').splitlines()[0] if m.get('tekst') else ''
        regels.append(f'- {hhmm(m["tijd"])} {m.get("soort", "")} ({m.get("uitkomst", "")}): {eerste}')
    mislukt = [r for r in rondes if not r.get('ok')]
    if mislukt:
        regels += ['', '## Mislukte rondes', '']
        for r in mislukt:
            regels.append(f'- {hhmm(r["tijd"])}: ' + ', '.join(f'{p["account"]} exit {p["exit"]}' for p in r.get('pogingen', [])))
    return dag.isoformat(), '\n'.join(regels) + '\n'


def cmd_dag(a):
    t = nu()
    tak = os.environ.get('TOEZICHT_DAG_TAK', '').strip()
    remote = os.environ.get('TOEZICHT_DAG_REPO', '').strip()
    if (remote, tak) != ('git@github.com:rvanhooijdonk-png/toezicht-dagboek.git', 'main'):
        print('geweigerd: alleen de eigen dagboekrepo met tak main is toegestaan')
        return 2
    datum, tekst = dagtekst(t)
    _, treffers = filter_geheimen(tekst)
    if treffers:
        meld('dag', f'Dagsamenvatting {datum} niet vastgelegd: het geheimenfilter vond {treffers} treffer(s). Controle nodig.')
        print(f'geweigerd: geheimenfilter {treffers} treffers')
        return 3
    repo = os.path.join(state_map(), 'dagrepo')
    env = git_env()
    akkoord = os.path.exists(pad('TOEZICHT_PUSH_AKKOORD', '/etc/toezicht/push-akkoord'))
    if not os.path.isdir(os.path.join(repo, '.git')):
        os.makedirs(repo, exist_ok=True)
        git(repo, 'init', '-q', env=env)
        git(repo, 'checkout', '-q', '-b', tak, env=env)
        if remote:
            git(repo, 'remote', 'add', 'origin', remote, env=env)
    _, urls = git(repo, 'config', '--get-all', 'remote.origin.url', env=env, check=False)
    _, pushurls = git(repo, 'config', '--get-all', 'remote.origin.pushurl', env=env, check=False)
    if urls.splitlines() != [remote] or (pushurls.strip() and pushurls.splitlines() != [remote]):
        raise RuntimeError('dagrepo heeft een afwijkende origin of pushurl; niets gepusht')
    hooks = os.path.join(repo, '.git', 'hooks')
    schrijf_atomair(os.path.join(hooks, 'pre-push'), PRE_PUSH.replace('TAK', tak), 0o755)
    _, huidig = git(repo, 'symbolic-ref', '--short', 'HEAD', env=env)
    if huidig.strip() != tak:
        raise RuntimeError(f'dagrepo staat op {huidig.strip()!r}, verwacht {tak!r}')
    op_remote = False
    if akkoord and remote:
        code, uit = git(repo, 'ls-remote', '--heads', 'origin', tak, env=env)
        op_remote = bool(uit.strip())
        if op_remote:
            git(repo, 'fetch', '-q', 'origin', f'refs/heads/{tak}:refs/remotes/origin/{tak}', env=env)
            code, _ = git(repo, 'rev-parse', '-q', '--verify', 'HEAD', env=env, check=False)
            if code != 0:
                git(repo, 'reset', '-q', '--hard', f'origin/{tak}', env=env)
            else:
                git(repo, 'rebase', '-q', f'origin/{tak}', env=env)
    rel = os.path.join('dag', f'{datum}.md')
    schrijf_atomair(os.path.join(repo, rel), tekst, 0o644)
    git(repo, 'add', '--', rel, env=env)
    _, _, treffers = git(repo, 'diff', '--cached', env=env, met_treffers=True)
    if treffers:
        git(repo, 'reset', '-q', '--', rel, env=env)
        meld('dag', f'Dagsamenvatting {datum} niet vastgelegd: het geheimenfilter vond {treffers} treffer(s) in de wijziging.')
        return 3
    code, _ = git(repo, 'diff', '--cached', '--quiet', env=env, check=False)
    if code == 0:
        print(f'dagsamenvatting {datum}: geen wijziging')
        return 0
    git(repo, 'commit', '-q', '-m', f'TOEZICHT dagsamenvatting {datum}', env=env)
    _, sha = git(repo, 'rev-parse', '--short', 'HEAD', env=env)
    if akkoord and remote:
        git(repo, '-c', f'core.hooksPath={hooks}', 'push', '-q', 'origin', f'HEAD:refs/heads/{tak}', env=env)
        meld('dag', f'Dagsamenvatting {datum} staat op tak {tak} ({sha.strip()}).')
    else:
        meld('dag', f'Dagsamenvatting {datum} is lokaal vastgelegd op tak {tak} ({sha.strip()}); niet gepusht, want er is geen akkoord.')
    print(f'dagsamenvatting {datum} commit {sha.strip()} push={"ja" if akkoord and remote else "nee"}')
    return 0


# ---------- stil (dead-man-switch, eigen timer toezicht-stil.timer) ----------

def lees_hartslag(p):
    try:
        with open(p, encoding='utf-8') as f:
            return float(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def cmd_stil(a):
    t = nu()
    logpad = os.path.join(os.path.dirname(a.staat), 'stil-meldingen.jsonl')
    hs = lees_hartslag(a.hartslag)
    if hs is not None and t - hs <= STIL_GRENS:
        if os.path.exists(a.staat):
            os.remove(a.staat)
            print('hartslag vers: teller terug')
        else:
            print('hartslag vers')
        return 0
    try:
        laatste = float(open(a.staat).read().strip())
    except (OSError, ValueError):
        laatste = None
    if laatste is not None and t - laatste < STIL_HERHAAL:
        print(f'stil, maar al gemeld om {hhmm(laatste)}')
        return 0
    if hs is None:
        tekst = 'TOEZICHT stil sinds onbekend (geen leesbaar hartslagbestand).'
    else:
        tekst = f'TOEZICHT stil sinds {lokaal(hs).strftime("%H:%M (%d-%m)")}.'
    uitkomst = meld('stil', tekst, logpad)
    if uitkomst in ('ok', 'droog'):
        schrijf_atomair(a.staat, f'{t}\n', 0o644)
        return 0
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--droog', action='store_true', help='niets naar Telegram sturen, alleen loggen')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('ronde')
    sub.add_parser('uur')
    sub.add_parser('dag')
    s = sub.add_parser('stil')
    s.add_argument('--hartslag', default='/srv/toezicht/hartslag/hartslag')
    s.add_argument('--staat', default='/var/lib/toezicht-stil/laatste-melding')
    a = ap.parse_args(argv)
    if a.droog:
        os.environ['TOEZICHT_DROOG'] = '1'
    return {'ronde': cmd_ronde, 'uur': cmd_uur, 'dag': cmd_dag, 'stil': cmd_stil}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
