#!/usr/bin/env python3
"""artikelstudio_ax42_start.py (ax42-8830): start de ONGEWIJZIGDE artikelstudio (server.py uit de codelaag, sha in CODE.sha256) als
dienst artikelstudio-8830 op de AX42. Alleen standaardbibliotheek. Geen sleutel in argv, omgeving, log of melding.

  python3 -B -I artikelstudio_ax42_start.py                 start (systemd ExecStart); eindigt in exec van server.py
  python3 -B -I artikelstudio_ax42_start.py --controleer    alleen controles (configuratie, credentials, codex2); geen melding, geen start

Configuratie: alleen uit de omgeving (EnvironmentFile=/etc/artikelstudio-8830/artikelstudio-8830.env, sleutelnamen in het .voorbeeld).
Credentials: alleen uit $CREDENTIALS_DIRECTORY (LoadCredential=; bronbestanden root 600):
  claude3   /etc/claude/claude3.env           regels SLEUTEL=waarde; de starter toetst alleen de vorm (nooit getoond) en geeft de
                                              engines het PAD door (ARTIKELSTUDIO_CLAUDE3_CRED), niet de waarde
  gemini    /etc/artikelstudio-8830/gemini    alleen de sleutel; pad door als ARTIKELSTUDIO_GEMINI_CRED
  telegram  /etc/artikelstudio-8830/telegram  TELEGRAM_BOT_TOKEN=... en TELEGRAM_CHAT_ID=...; alleen voor de codex2-melding
codex2 (BESLUIT TOEZICHT 02-12 00:5x): CODEX_HOME = ARTIKELSTUDIO_CODEX_HOME (standaard /srv/studio/codex2). Bij de start: het pad
  bestaat (map) en `codex login status` geeft exit 0. Anders: één Telegram-melding (per nieuwe reden; de stand staat in
  <data>/ax42/codex2-status.json) en de studio werkt door ZONDER codex2-stem: ARTIKELSTUDIO_ENGINES=opus,gemini en
  ARTIKELSTUDIO_BRONCONTROLE=gemini (de AX42-topicgen topics.zsh geeft die door aan topics.py). Met codex2: opus,codex,gemini en codex.
Exitafspraak: 78 = CONFIGFOUT (env, credential); systemd herstart dan niet (RestartPreventExitStatus=78).
"""
import json
import datetime
import fcntl
import uuid
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CODE = Path(os.environ.get('ARTIKELSTUDIO_CODE', '/srv/studio/code/artikelstudio'))
AX42 = Path(os.environ.get('ARTIKELSTUDIO_AX42', '/srv/studio/code/artikelstudio-ax42'))
DATA = Path(os.environ.get('ARTIKELSTUDIO_DATA', '/srv/studio/data/artikelstudio'))
POORT = int(os.environ.get('ARTIKELSTUDIO_POORT', '8830'))   # alleen proeven wijken af; de unit en het env-bestand zetten hem niet
SLEUTELS_CLAUDE3 = ('CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY')
ORIGIN_RE = re.compile(r'https://(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
TEAM_RE = re.compile(r'(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+cloudflareaccess\.com')
EMAIL_RE = re.compile(r'[^@\s,<>]+@[^@\s,<>]+\.[a-z]{2,63}')


def zeg(tekst):
    print(f'artikelstudio_ax42_start: {tekst}', flush=True)


def configfout(reden):
    print(f'CONFIGFOUT {reden}', file=sys.stderr, flush=True)
    sys.exit(78)


def env(naam, standaard=None):
    w = os.environ.get(naam, standaard)
    return w.strip() if isinstance(w, str) else w


def lees_config():
    c = {'origin': env('ARTIKELSTUDIO_ORIGIN'), 'jwt': env('ARTIKELSTUDIO_JWT', 'nee'), 'team': env('ARTIKELSTUDIO_JWT_TEAM', ''),
         'aud': env('ARTIKELSTUDIO_JWT_AUD', ''), 'emails': [e for e in env('ARTIKELSTUDIO_JWT_EMAIL', '').split(',') if e],
         'codex_home': env('ARTIKELSTUDIO_CODEX_HOME', '/srv/studio/codex2'), 'codex_bin': env('ARTIKELSTUDIO_CODEX_BIN', 'codex'),
         'wijze': env('ARTIKELSTUDIO_TOPICS_WIJZE', 'nep'), 'telegram_api': env('ARTIKELSTUDIO_TELEGRAM_API', 'https://api.telegram.org')}
    if not c['origin'] or not ORIGIN_RE.fullmatch(c['origin']):
        configfout('ARTIKELSTUDIO_ORIGIN ontbreekt of is geen https://<host> (kleine letters, zonder poort, pad of slash)')
    if c['jwt'] not in ('ja', 'nee'):
        configfout('ARTIKELSTUDIO_JWT moet ja of nee zijn')
    if c['jwt'] == 'ja':
        if not TEAM_RE.fullmatch(c['team']):
            configfout('ARTIKELSTUDIO_JWT_TEAM moet <team>.cloudflareaccess.com zijn')
        if not re.fullmatch(r'[0-9a-f]{64}', c['aud']):
            configfout('ARTIKELSTUDIO_JWT_AUD moet de Application Audience (AUD) tag zijn: 64 hex')
        if not c['emails'] or not all(EMAIL_RE.fullmatch(e) for e in c['emails']):
            configfout('ARTIKELSTUDIO_JWT_EMAIL: een of meer e-mailadressen, komma-gescheiden')
    if not c['codex_home'].startswith('/'):
        configfout('ARTIKELSTUDIO_CODEX_HOME moet een absoluut pad zijn')
    if c['wijze'] != 'nep':
        # topics.py (topicgen) zoekt de engines nog op Mac-paden (r. 35-40, 186-199, 1119, 2076-2079); 'echt' werkt hier pas na die aanpassing
        configfout("ARTIKELSTUDIO_TOPICS_WIJZE: alleen 'nep' is in dit pakket ondersteund (echt: eerst topics.py aanpassen, zie LEES-MIJ)")
    if not c['telegram_api'].startswith(('https://', 'http://127.0.0.1:')):
        configfout('ARTIKELSTUDIO_TELEGRAM_API moet https:// zijn (of http://127.0.0.1:<poort> in een proef)')
    return c


def credential(naam):
    d = env('CREDENTIALS_DIRECTORY')
    if not d:
        configfout(f"geen $CREDENTIALS_DIRECTORY: credential '{naam}' komt alleen via LoadCredential=")
    p = Path(d) / naam
    try:
        inhoud = p.read_text(encoding='utf-8')
    except OSError as e:
        configfout(f"credential '{naam}' niet leesbaar ({e.strerror})")
    if not inhoud.strip():
        configfout(f"credential '{naam}' is leeg")
    return p, inhoud


def sleutelregels(inhoud):
    uit = {}
    for r in inhoud.splitlines():
        r = r.strip()
        if not r or r.startswith('#'):
            continue
        k, sep, v = r.partition('=')
        if sep:
            uit[k.strip().removeprefix('export ').strip()] = v.strip().strip('"\'')
    return uit


def controleer_credentials():
    pad_c, inhoud_c = credential('claude3')
    sl = sleutelregels(inhoud_c)
    if not any(sl.get(k) for k in SLEUTELS_CLAUDE3):
        configfout(f"credential 'claude3' heeft geen van {', '.join(SLEUTELS_CLAUDE3)} (waarden niet getoond)")
    pad_c4, inhoud_c4 = credential('claude4')
    if not any(sleutelregels(inhoud_c4).get(k) for k in SLEUTELS_CLAUDE3):
        configfout("credential 'claude4' mist een geldige sleutelregel (waarden niet getoond)")
    pad_g, inhoud_g = credential('gemini')
    if any(c.isspace() for c in inhoud_g.strip()):
        configfout("credential 'gemini' bevat witruimte (verwacht alleen de sleutel)")
    _, inhoud_t = credential('telegram')
    t = sleutelregels(inhoud_t)
    if not re.fullmatch(r'[0-9]{5,12}:[A-Za-z0-9_-]{20,}', t.get('TELEGRAM_BOT_TOKEN', '')) or \
            not re.fullmatch(r'-?[0-9]{3,20}', t.get('TELEGRAM_CHAT_ID', '')):
        configfout("credential 'telegram' moet TELEGRAM_BOT_TOKEN=<token> en TELEGRAM_CHAT_ID=<getal> bevatten (waarden niet getoond)")
    return {'claude3': pad_c, 'claude4': pad_c4, 'gemini': pad_g, 'telegram': t}


def codex2_status(cfg):
    """(True, 'ok') of (False, reden). Geen geheimen in de reden."""
    home = Path(cfg['codex_home'])
    if not home.is_dir():
        return False, f'CODEX_HOME {home} bestaat niet'
    try:
        r = subprocess.run([cfg['codex_bin'], 'login', 'status'], env=dict(os.environ, CODEX_HOME=str(home)), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=30)
    except FileNotFoundError:
        return False, f"codex niet gevonden ({cfg['codex_bin']})"
    except subprocess.TimeoutExpired:
        return False, '`codex login status` na 30 s gestopt'
    except OSError as e:
        return False, f'`codex login status` niet te starten ({type(e).__name__})'
    if r.returncode != 0:
        return False, f'`codex login status` gaf exit {r.returncode}'
    return True, 'ok'


def telegram(cfg, tg, tekst):
    """Eén bericht; geeft (gelukt, omschrijving). De token zit alleen in de URL van dit ene verzoek en komt nergens in uitvoer."""
    url = f"{cfg['telegram_api'].rstrip('/')}/bot{tg['TELEGRAM_BOT_TOKEN']}/sendMessage"
    body = json.dumps({'chat_id': tg['TELEGRAM_CHAT_ID'], 'text': tekst, 'disable_web_page_preview': True}).encode()
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            ok = json.loads(r.read() or b'{}').get('ok') is True
            return ok, f'HTTP {r.status}' + ('' if ok else ' zonder ok')
    except urllib.error.HTTPError as e:
        return False, f'HTTP {e.code}'
    except (OSError, ValueError) as e:
        return False, type(e).__name__


def codex2_en_melding(cfg, tg, melden=True):
    ok, reden = codex2_status(cfg)
    stand_pad = DATA / 'ax42' / 'codex2-status.json'
    try:
        vorig = json.loads(stand_pad.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        vorig = {}
    nieuw = {'ok': ok, 'reden': reden, 'tijd': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'gemeld': vorig.get('gemeld', False)}
    if ok:
        zeg('codex2: OK (`codex login status` exit 0); stemmen claude3 + codex2 + Gemini')
        nieuw['gemeld'] = False
    else:
        zeg(f'codex2: NIET BESCHIKBAAR ({reden}); de studio werkt door zonder codex2-stem (claude3 + Gemini)')
        al_gemeld = vorig.get('ok') is False and vorig.get('reden') == reden and vorig.get('gemeld') is True
        if not melden:
            zeg('codex2-melding: niet verstuurd (--controleer)')
        elif al_gemeld:
            zeg(f"codex2-melding: al verstuurd op {vorig.get('gemeld_op', '?')} voor dezelfde reden; geen tweede melding")
            nieuw['gemeld_op'] = vorig.get('gemeld_op')
        else:
            gelukt, hoe = telegram(cfg, tg, f'artikelstudio 8830 (AX42): codex2 niet beschikbaar: {reden}. '
                                            'De studio werkt door zonder codex2-stem (Claude + Gemini). Actie: TOEZICHT/VERHUIS.')
            nieuw['gemeld'] = gelukt
            nieuw['gemeld_op'] = nieuw['tijd'] if gelukt else None
            zeg(f"codex2-melding: {'verstuurd' if gelukt else 'MISLUKT'} via Telegram ({hoe})"
                + ('' if gelukt else '; volgende start probeert opnieuw'))
    if melden:
        try:
            stand_pad.parent.mkdir(parents=True, exist_ok=True)
            tmp = stand_pad.with_name(f'.{stand_pad.name}.tmp-{os.getpid()}')
            tmp.write_text(json.dumps(nieuw, ensure_ascii=False) + '\n', encoding='utf-8')
            os.replace(tmp, stand_pad)
        except OSError as e:
            zeg(f'codex2-stand niet op te slaan ({type(e).__name__}); de studio start toch')
    return ok


class ClaudeFout(RuntimeError):
    """Geschoonde enginefout: ruwe uitvoer kan geheimen bevatten."""


def claude_limietmelding(account, resultaat, cfg, tg, nu):
    """Reserveer één melding per account/venster, ook bij parallelle processen.

    reset_at: Unix-tijd of ISO-8601 met tijdzone van de engine; retry_after:
    seconden. Zonder resetinformatie: expliciet onbekend, deduplicatie 1 uur.
    Reserveren vóór verzending voorkomt dubbele berichten bij een timeout.
    """
    reset = resultaat.get('reset_at')
    try:
        if isinstance(reset, str):
            reset = datetime.datetime.fromisoformat(reset.replace('Z', '+00:00'))
            if reset.tzinfo is None:
                raise ValueError('tijdzone ontbreekt')
            reset = reset.timestamp()
        reset = float(reset)
        if not nu < reset < nu + 366 * 86400:
            raise ValueError('reset buiten bereik')
        label = datetime.datetime.fromtimestamp(reset, datetime.timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        try:
            duur = float(resultaat.get('retry_after'))
            if not 0 < duur <= 366 * 86400:
                raise ValueError('duur buiten bereik')
            reset = nu + duur
            label = datetime.datetime.fromtimestamp(reset, datetime.timezone.utc).isoformat()
        except (TypeError, ValueError, OverflowError):
            reset, label = nu + 3600, 'onbekend (reset niet aangeleverd)'
    map_ = DATA / 'ax42'
    map_.mkdir(parents=True, exist_ok=True)
    pad = map_ / 'claude-status.json'
    with (map_ / 'claude-status.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            staat = json.loads(pad.read_text())
        except FileNotFoundError:
            staat = {}
        # Beschadigde staat is een zichtbare fout, geen reden voor meldingsspam.
        vorig = staat.get(account, {})
        if vorig.get('tot', 0) > nu:
            return
        if account == 'claude4':
            eerste = staat.get('claude3', {})
            if 'onbekend' in label or 'onbekend' in eerste.get('reset', 'onbekend'):
                label = 'onbekend (reset niet aangeleverd)'
            else:
                eerst_vrij = min(reset, eerste.get('tot', reset))
                label = datetime.datetime.fromtimestamp(eerst_vrij, datetime.timezone.utc).isoformat()
        staat[account] = {'tot': reset, 'reset': label, 'gereserveerd_op': nu}
        tmp = pad.with_name(f'.claude-status-{uuid.uuid4().hex}.tmp')
        tmp.write_text(json.dumps(staat) + '\n')
        os.replace(tmp, pad)
    tekst = (f'studio: claude3 limiet tot {label}, terugval claude4' if account == 'claude3'
             else f'studio: geen Claude-stem tot {label}')
    ok, _ = telegram(cfg, tg, tekst)
    zeg(f'Claude limietmelding account={account} status={"verstuurd" if ok else "mislukt; venster gereserveerd"}')


def claude_stem(engine, credentials, cfg, tg, nu=None):
    """Engine-adapter krijgt uitsluitend Path, nooit credentialinhoud.

    Adapterresultaat: ok (bool), text, error/status en optioneel reset_at of
    retry_after. Alleen foutresultaten worden geclassificeerd; tekst in een
    succesvolle stem kan dus nooit een accountwissel veroorzaken.
    Auth heeft voorrang boven limiet. Elke aanroep begint met claude3.
    """
    verzoek = uuid.uuid4().hex
    nu = time.time() if nu is None else nu
    for account in ('claude3', 'claude4'):
        try:
            r = engine(Path(credentials[account]))
        except Exception:
            zeg(f'Claude verzoek={verzoek} stem=geen account={account} fout=engine')
            raise ClaudeFout('Claude-engine kon de aanvraag niet uitvoeren') from None
        if r.get('ok') is True:
            zeg(f'Claude verzoek={verzoek} stem={account}')
            return {'account': account, 'text': r.get('text', ''), 'beschikbaar': True}
        fout = str(r.get('error', '')).lower()
        status = str(r.get('status', ''))
        auth = re.search(r'not logged in|invalid|\b401\b', fout) or status == '401'
        limiet = re.search(r"you.ve hit your weekly limit|usage limit|rate limit|limit reached|\b429\b", fout) or status == '429'
        if auth or not limiet:
            zeg(f'Claude verzoek={verzoek} stem=geen account={account} fout={"login" if auth else "engine"}')
            raise ClaudeFout('Claude-inlogfout' if auth else 'Claude-enginefout')
        claude_limietmelding(account, r, cfg, tg, nu)
    zeg(f'Claude verzoek={verzoek} stem=geen reden=limiet')
    return {'account': None, 'text': '', 'beschikbaar': False}


def server_argv(cfg):
    leren = DATA / 'leren'
    argv = [sys.executable, '-B', '-I', str(CODE / 'server.py'), '--data', str(DATA), '--poort', str(POORT), '--origin', cfg['origin'],
            '--topics-wijze', cfg['wijze'], '--topicgen', str(AX42 / 'topicgen'), '--topics-runs', str(CODE / 'topicgen' / 'runs-fix1'),
            '--leer-afgekeurd', str(leren / 'afgekeurd-onderwerp.jsonl'), '--leer-meer', str(leren / 'meer-zoals-dit.jsonl')]
    if cfg['jwt'] == 'ja':
        argv += ['--jwt', '--jwt-iss', f"https://{cfg['team']}", '--jwt-aud', cfg['aud'],
                 '--jwks-url', f"https://{cfg['team']}/cdn-cgi/access/certs"]
        for e in cfg['emails']:
            argv += ['--jwt-email', e]
    return argv


def main():
    controleer = sys.argv[1:] == ['--controleer']
    if sys.argv[1:] and not controleer:
        print('gebruik: artikelstudio_ax42_start.py [--controleer]', file=sys.stderr)
        sys.exit(2)
    cfg = lees_config()
    if not (CODE / 'server.py').is_file():
        configfout(f'{CODE}/server.py ontbreekt')
    if not (AX42 / 'topicgen' / 'topics.zsh').is_file():
        configfout(f'{AX42}/topicgen/topics.zsh ontbreekt')
    cred = controleer_credentials()
    if not controleer:
        (DATA / 'leren').mkdir(parents=True, exist_ok=True)
    codex2 = codex2_en_melding(cfg, cred['telegram'], melden=not controleer)
    os.environ.update({
        'CODEX_HOME': cfg['codex_home'],
        'ARTIKELSTUDIO_CODEX2': 'aan' if codex2 else 'uit',
        'ARTIKELSTUDIO_ENGINES': 'opus,codex,gemini' if codex2 else 'opus,gemini',
        'ARTIKELSTUDIO_BRONCONTROLE': 'codex' if codex2 else 'gemini',
        'ARTIKELSTUDIO_CLAUDE3_CRED': str(cred['claude3']),
        'ARTIKELSTUDIO_CLAUDE4_CRED': str(cred['claude4']),
        'ARTIKELSTUDIO_GEMINI_CRED': str(cred['gemini']),
        'ARTIKELSTUDIO_TOPICS_ZSH': str(CODE / 'topicgen' / 'topics.zsh'),
    })
    argv = server_argv(cfg)
    zeg(f"configuratie in orde: origin {cfg['origin']}, jwt {cfg['jwt']}, topics {cfg['wijze']}, codex2 {'aan' if codex2 else 'uit'}, "
        f"engines {os.environ['ARTIKELSTUDIO_ENGINES']}; credentials claude3, gemini, telegram aanwezig (inhoud niet getoond)")
    if controleer:
        zeg('CONTROLE GROEN (--controleer: niet gestart)')
        return
    zeg('start ' + ' '.join(argv[1:]))
    os.execv(argv[0], argv)


if __name__ == '__main__':
    main()
