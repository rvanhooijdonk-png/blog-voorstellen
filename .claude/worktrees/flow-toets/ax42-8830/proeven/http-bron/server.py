#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Artikelstudio fase 1 (Mac-kopie): HTTP-server op alleen 127.0.0.1 (standaard poort 8830), Python-stdlib.

Gebruik: server.py --data <datamap> [--poort 8830] [--origin http://127.0.0.1:8830] [--config config.json]
                   [--nep-config <pad>] [--inbox <gedeelde inbox, standaard <data>/inbox>] [--inbox-interval 2] [--jwt --jwt-iss <iss> --jwt-aud <aud> --jwks-url <url> --jwt-email <adres>]

- GET schrijft nooit; POST/PUT/PATCH/DELETE vereisen Origin + sessie-CSRF (ontwerp v3 §13.2).
- JWT-controle (Access-stijl) alleen met --jwt; op de Mac standaard uit.
- Nep-uitvoerders: geen echte modelaanroepen (fase 1). Onderzoek via drie (nep-)engines, outline via claude3 (C10).
- Inspiratie (C12/C13): de gedeelde inbox wordt elke --inbox-interval s gelezen (geen HTTP van 8797, geen Origin-uitzondering).
- Topic-generator (OW-127017): "Ik wil schrijven over X" -> taak topic-generatie in dezelfde takenrij -> 6-10 kaarten met ster, ✕ met
  reden en naar onderzoek (studio/topics.py). --topics-wijze nep (standaard, opgenomen runs) of echt (topics.zsh, alleen op de server).
"""
import argparse
import json
import mimetypes
import re
import sys
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
from studio.keuzesimport import ImportFout, Keuzesimport  # noqa: E402
from studio.inspiratie import Inbox  # noqa: E402
from studio.logica import Fout, Studio  # noqa: E402
from studio.opslag import OpslagFout  # noqa: E402
from studio.taken import TAAKSOORTEN  # noqa: E402
from studio.topics import STANDAARD as TOPICS_STANDAARD, Topics  # noqa: E402
from studio.toegang import SESSIECOOKIE, Geweigerd, JWKSCache, Toegang  # noqa: E402
from studio.veilig import zonder_geheimen  # noqa: E402

WEB = HIER / 'web'
PAGINAS = {'': 'board.html', 'onderzoek': 'onderzoek.html', 'outline': 'outline.html', 'werkplek': 'werkplek.html'}
MAX_BODY = 5_000_000

# POST-acties: pad-achtervoegsel -> (methode op Studio, velden uit de body)
ACTIES = {
    'onderzoek/keuze': ('onderzoek_keuze', ['rev', 'id', 'gekozen', 'commentaar']),
    'onderzoek/weg': ('onderzoek_weg', ['rev', 'id', 'reden']),
    'onderzoek/terug': ('onderzoek_terug', ['rev', 'id']),
    'onderzoek/algemeen': ('onderzoek_algemeen', ['rev', 'tekst']),
    'onderzoek/nieuwe-ronde': ('onderzoek_nieuwe_ronde', ['rev', 'basis_versie', 'keuzes_rev']),
    'onderzoek/akkoord': ('onderzoek_akkoord', ['rev']),
    'onderzoek/start': ('onderzoek_start', ['rev']),
    'briefing': ('briefing_wijzig', ['rev', 'veld', 'waarde']),
    'briefing/compleet': ('briefing_compleet', ['rev']),
    'briefing/gebruik': ('briefing_gebruik', ['rev']),
    'briefing/verwerp': ('briefing_verwerp', ['rev']),
    'outline/titel': ('outline_titel', ['rev', 'id']),
    'outline/commentaar': ('outline_commentaar', ['rev', 'id', 'tekst']),
    'outline/eruit': ('outline_eruit', ['rev', 'id', 'reden']),
    'outline/terug': ('outline_terug', ['rev', 'id']),
    'outline/algemeen': ('outline_algemeen', ['rev', 'tekst']),
    'outline/opnieuw': ('outline_opnieuw', ['rev', 'basis_versie', 'keuzes_rev']),
    'outline/akkoord': ('outline_akkoord', ['rev']),
    'archief': ('archiveer', ['rev']),
}
VELDNAAM = {'id': 'iid'}
# R32: verwachte typen van de bodyvelden (None = mag ontbreken of null zijn). Een ander type wordt geweigerd vóór er iets
# gelezen, geschreven of gestart wordt; bool telt niet als getal.
TYPEN = {'op': (str,), 'rev': (int,), 'keuzes_rev': (int, None), 'basis_versie': (int, None), 'id': (str,), 'gekozen': (bool, None),
         'commentaar': (str, None), 'tekst': (str,), 'reden': (str,), 'veld': (str,), 'waarde': (str,), 'besluit': (str,),
         'soort': (str,), 'vraag': (str, None), 'doel': (str, None), 'taal': (str, None), 'bronnen': (str, None), 'titel': (str, None),
         'invalshoek': (str, None), 'doelgroep': (str, None), 'deelonderwerpen': (str, None), 'links': (str, None),
         'aanvulling': (str, None), 'uuid': (str,), 'slug': (str,), 'pad': (str,), 'profiel': (str,), 'naam': (str, None),
         'export': (dict,), 'beslissingen': (dict, None), 'vergelijking': (str, None), 'onderwerp': (str,), 'kaart': (str,), 'aan': (bool,)}


# R32 (F3-06): de routetabel. Per POST-route vooraf vastgelegd: contenttype (alleen application/json), maximale bodybytes
# (MAX_BODY, in bytes: een multibyte teken telt meer dan één), en per bodyveld het type, of het verplicht is, de lengtegrenzen in
# tekens (min/max) of het aantal sleutels, en het patroon of de toegestane waarden van een identifier. Onbekende extra velden worden
# genegeerd. Weigeren gebeurt vóór er iets gelezen, gereserveerd, geschreven of gestart wordt:
#   415 ander contenttype, 413 body > MAX_BODY of tekst > max tekens, 400 kapotte JSON, geen object, verkeerd type, ontbrekend
#   verplicht veld, te kort, ongeldige identifier of onbekende waarde, 404 onbekende route/artikel/item/taak (artikelvreemd doel).
# Het exportschema van /api/import/keuzes staat in keuzesimport.valideer_export (EXPORT_GRENZEN). proeven/F3-06 toetst elke grens.
ID_ITEM = r'[A-Za-z0-9][A-Za-z0-9_-]{0,99}'       # it-<uuid>, ook geïmporteerde id's; geen punt, slash of procentteken
SLUG_RE = r'[a-z0-9][a-z0-9-]{0,79}'
UUID_RE = r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
TAAL = ('nl', 'en', 'nl+en')
BRIEFING_MAX = {'vraag': 2000, 'invalshoek': 2000, 'doelgroep': 1000, 'deelonderwerpen': 4000, 'links': 4000, 'commentaar': 10000,
                'aanvulling': 4000}       # gelijk aan Studio.BRIEFING_VELDEN (de server controleert dat bij het starten)


def veld(typen, verplicht=False, min=None, max=None, patroon=None, waarden=None, sleutels=None):
    return {'typen': typen, 'verplicht': verplicht, 'min': min, 'max': max, 'patroon': patroon, 'waarden': waarden, 'sleutels': sleutels}


OP = veld((str,), True, min=8, max=100)
REV = veld((int,), True, min=0, max=10 ** 9)
ITEM = veld((str,), True, max=100, patroon=ID_ITEM)
VERSIE = veld((int, None), min=1, max=999999)
ROUTES = {
    '/api/artikel': {'op': OP, 'vraag': veld((str,), True, min=1, max=2000), 'doel': veld((str, None), max=2000),
                     'taal': veld((str, None), waarden=TAAL), 'bronnen': veld((str, None), max=4000), 'titel': veld((str, None), max=200)},
    '/api/briefing': dict({'op': OP}, **{k: veld((str, None), max=n) for k, n in BRIEFING_MAX.items()}),
    '/api/inbox/verwerk': {'op': veld((str, None), min=8, max=100)},
    '/api/inspiratie/start': {'op': OP, 'uuid': veld((str,), True, patroon=UUID_RE)},
    '/api/import/keuzes': {'op': OP, 'export': veld((dict,), True)},
    '/api/import/akkoord': {'op': OP, 'slug': veld((str,), True, patroon=SLUG_RE),
                            'beslissingen': veld((dict, None), sleutels={'max': 2000, 'sleutel_max': 300, 'waarde_max': 40}),
                            'vergelijking': veld((str, None), max=100, patroon=r'[0-9a-f]{1,100}')},
    '/api/import/profiel': {'op': OP, 'profiel': veld((str,), True, patroon=r'[0-9A-Za-z-]{8,64}'), 'naam': veld((str, None), max=200)},
    '/api/import/doorverwijzing': {'op': OP, 'pad': veld((str,), True, min=1, max=500, patroon=r'[A-Za-z0-9/_-]+(?:/index\.html)?')},
    '/api/a/<slug>/taak': {'op': OP, 'rev': REV, 'soort': veld((str,), True, max=40, patroon=r'[a-z][a-z-]{0,39}')},
    '/api/a/<slug>/taak/<taak>/opnieuw': {'op': OP, 'rev': REV},
    '/api/a/<slug>/taak/<taak>/beslis': {'op': OP, 'rev': REV, 'besluit': veld((str,), True, waarden=('controleer', 'mislukt'))},
    '/api/a/<slug>/onderzoek/keuze': {'op': OP, 'rev': REV, 'id': ITEM, 'gekozen': veld((bool, None)), 'commentaar': veld((str, None), max=5000)},
    '/api/a/<slug>/onderzoek/weg': {'op': OP, 'rev': REV, 'id': ITEM, 'reden': veld((str, None), max=1000)},
    '/api/a/<slug>/onderzoek/terug': {'op': OP, 'rev': REV, 'id': ITEM},
    '/api/a/<slug>/onderzoek/algemeen': {'op': OP, 'rev': REV, 'tekst': veld((str,), True, max=10000)},
    '/api/a/<slug>/onderzoek/nieuwe-ronde': {'op': OP, 'rev': REV, 'basis_versie': VERSIE, 'keuzes_rev': veld((int, None), min=0, max=10 ** 9)},
    '/api/a/<slug>/onderzoek/akkoord': {'op': OP, 'rev': REV},
    '/api/a/<slug>/onderzoek/start': {'op': OP, 'rev': REV},
    '/api/a/<slug>/briefing': {'op': OP, 'rev': REV, 'veld': veld((str,), True, waarden=tuple(BRIEFING_MAX)),
                               'waarde': veld((str,), True, max=lambda d: BRIEFING_MAX.get(d.get('veld'), 0))},
    '/api/a/<slug>/briefing/compleet': {'op': OP, 'rev': REV},
    '/api/a/<slug>/briefing/gebruik': {'op': OP, 'rev': REV},
    '/api/a/<slug>/briefing/verwerp': {'op': OP, 'rev': REV},
    '/api/a/<slug>/outline/titel': {'op': OP, 'rev': REV, 'id': ITEM},
    '/api/a/<slug>/outline/commentaar': {'op': OP, 'rev': REV, 'id': ITEM, 'tekst': veld((str, None), max=5000)},
    '/api/a/<slug>/outline/eruit': {'op': OP, 'rev': REV, 'id': ITEM, 'reden': veld((str, None), max=1000)},
    '/api/a/<slug>/outline/terug': {'op': OP, 'rev': REV, 'id': ITEM},
    '/api/a/<slug>/outline/algemeen': {'op': OP, 'rev': REV, 'tekst': veld((str,), True, max=10000)},
    '/api/a/<slug>/outline/opnieuw': {'op': OP, 'rev': REV, 'basis_versie': VERSIE, 'keuzes_rev': veld((int, None), min=0, max=10 ** 9)},
    '/api/a/<slug>/outline/akkoord': {'op': OP, 'rev': REV},
    '/api/a/<slug>/archief': {'op': OP, 'rev': REV},
}
# Topic-generator (OW-127017): eigen tabel met dezelfde opbouw en dezelfde controle (valideer_route); proeven/T01 loopt elke grens af.
KAART = veld((str,), True, max=14, patroon=r'k-[0-9a-f]{12}')
TOPIC_ROUTES = {
    '/api/topics/start': {'op': OP, 'onderwerp': veld((str,), True, min=1, max=300), 'doelgroep': veld((str, None), max=300),
                          'doel': veld((str, None), max=300)},
    '/api/topics/<sessie>/ster': {'op': OP, 'kaart': KAART, 'aan': veld((bool,), True)},
    '/api/topics/<sessie>/weg': {'op': OP, 'kaart': KAART, 'reden': veld((str,), True, min=1, max=1000)},
    '/api/topics/<sessie>/onderzoek': {'op': OP, 'kaart': KAART},
    '/api/topics/<sessie>/opnieuw': {'op': OP},
}
TOPIC_PAD = re.compile(r'/api/topics/(x-[a-z0-9][a-z0-9-]{0,70})/(ster|weg|onderzoek|opnieuw)')
_TYPENAAM = {str: 'tekst', int: 'een geheel getal', bool: 'true/false', dict: 'een object'}


def valideer_route(route, d, tabel=None):
    """R32: toets de body tegen de routetabel. Fout(status, melding) bij de eerste afwijking; er is dan nog niets gebeurd."""
    for naam, r in (tabel or ROUTES)[route].items():
        if naam not in d or d[naam] is None:
            if r['verplicht']:
                raise Fout(400, f'veld {naam} ontbreekt; niets gedaan')
            continue
        v = d[naam]
        echt = tuple(t for t in r['typen'] if t is not None)
        if isinstance(v, bool) and bool not in echt or not isinstance(v, echt):
            raise Fout(400, f'veld {naam} moet {" of ".join(_TYPENAAM[t] for t in echt)} zijn (kreeg {type(v).__name__}); niets gedaan')
        maximum = r['max'](d) if callable(r['max']) else r['max']
        if isinstance(v, str):
            if r['min'] is not None and len(v) < r['min']:
                raise Fout(400, f'veld {naam} is te kort: {len(v)} tekens, minimaal {r["min"]}; niets gedaan')
            if maximum is not None and len(v) > maximum:
                raise Fout(413, f'{naam} is te lang: {len(v)} tekens, maximaal {maximum}; niet opgeslagen, je tekst blijft staan',
                           max=maximum, lengte=len(v))
            if r['patroon'] and not re.fullmatch(r['patroon'], v):
                raise Fout(400, f'veld {naam} is geen geldige waarde ({v[:40]!r}); niets gedaan')
            if r['waarden'] and v not in r['waarden']:
                raise Fout(400, f'veld {naam} moet een van {", ".join(r["waarden"])} zijn; niets gedaan')
        elif isinstance(v, int) and not isinstance(v, bool):
            if (r['min'] is not None and v < r['min']) or (maximum is not None and v > maximum):
                raise Fout(400, f'veld {naam} buiten het bereik {r["min"]}..{maximum}; niets gedaan')
        elif isinstance(v, dict) and r['sleutels']:
            g = r['sleutels']
            if len(v) > g['max']:
                raise Fout(413, f'veld {naam} heeft te veel sleutels: {len(v)}, maximaal {g["max"]}; niets gedaan')
            for k, w in v.items():
                if len(k) > g['sleutel_max'] or not isinstance(w, str) or len(w) > g['waarde_max']:
                    raise Fout(400, f'veld {naam}: ongeldige sleutel of waarde bij {k[:40]!r}; niets gedaan')


def route_van(pad):
    """De sleutel in ROUTES voor een POST-pad, of None (dan 404)."""
    if pad in ROUTES:
        return pad
    m = re.fullmatch(r'/api/a/([a-z0-9-]+)/taak/(tk-[0-9a-f]{12})/(opnieuw|beslis)', pad)
    if m:
        return f'/api/a/<slug>/taak/<taak>/{m.group(3)}'
    m = re.fullmatch(r'/api/a/([a-z0-9-]+)/(.+)', pad)
    if m and '/api/a/<slug>/' + m.group(2) in ROUTES:
        return '/api/a/<slug>/' + m.group(2)
    return None


def controleer_typen(d):
    for k, v in d.items():
        typen = TYPEN.get(k)
        if typen is None:
            continue
        if v is None and None in typen:
            continue
        echt = tuple(t for t in typen if t is not None)
        if isinstance(v, bool) and bool not in echt or not isinstance(v, echt):
            namen = ' of '.join({str: 'tekst', int: 'een geheel getal', bool: 'true/false', dict: 'een object'}[t] for t in echt)
            raise Fout(400, f'veld {k} moet {namen} zijn (kreeg {type(v).__name__}); niets gedaan')


def maak_handler(studio, toegang, imp, inbox, topics):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'artikelstudio-fase1'
        protocol_version = 'HTTP/1.1'

        def handle(self):
            # een client die een (keep-alive) verbinding verbreekt is geen serverfout: geen traceback, verbinding sluiten
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                self.close_connection = True

        def log_message(self, fmt, *args):
            if getattr(self.server, 'stil', False):
                return
            sys.stderr.write('%s %s\n' % (self.log_date_time_string(), fmt % args))

        # -- antwoorden ----------------------------------------------------------------------------------
        def _stuur(self, status, data, soort='application/json; charset=utf-8', koppen=None):
            body = data if isinstance(data, bytes) else (json.dumps(data, ensure_ascii=False) + '\n').encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', soort)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                             "script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            for k, v in (koppen or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def _sessie(self):
            c = SimpleCookie(self.headers.get('Cookie') or '')
            m = c.get(SESSIECOOKIE)
            return m.value if m and re.fullmatch(r'[A-Za-z0-9_-]{16,64}', m.value) else None

        def _toegang(self):
            try:
                return toegang.controleer(self.command, self.headers, self._sessie()), None
            except Geweigerd as e:
                return None, str(e)
            except Exception as e:      # bij twijfel weigeren; een mislukte controle wijzigt nooit de stand
                return None, f'toegang niet vast te stellen ({type(e).__name__})'

        def _fout(self, status, melding, extra=None):
            d = {'fout': zonder_geheimen(melding)}
            for k, v in (extra or {}).items():
                d[k] = json.loads(zonder_geheimen(json.dumps(v, ensure_ascii=False)))
            return self._stuur(status, d)

        # -- GET -----------------------------------------------------------------------------------------
        def do_GET(self):
            email, weigering = self._toegang()
            if weigering:
                return self._stuur(403, {'fout': weigering})
            u = urlsplit(self.path)
            pad = u.path
            q = {k: v[-1] for k, v in parse_qs(u.query).items()}
            try:
                if pad == '/gezond':
                    return self._stuur(200, {'ok': not studio.opslag.beschadigd, 'artikelen': len(studio.opslag.slugs()),
                                             'taken_lopend': len(studio.rij.lopend), 'wachtrij': studio.rij.q.qsize(),
                                             'herstel': studio.herstel_verslag, 'meldingen': studio.opslag.meldingen})
                if pad == '/api/taaksoorten':
                    return self._stuur(200, {'taaksoorten': TAAKSOORTEN})
                if pad == '/api/import/overzicht':
                    return self._stuur(200, imp.overzicht(q.get('slug')))
                if pad == '/api/import/doorverwijzing':
                    return self._stuur(200, imp.doorverwijzing(q.get('pad', '')))
                if pad in ('/import', '/import/'):
                    if pad == '/import':
                        return self._stuur(301, b'', koppen={'Location': '/import/'})
                    return self._stuur(200, (WEB / 'import.html').read_bytes(), 'text/html; charset=utf-8')
                if pad == '/api/sessie':
                    sessie, koppen = self._sessie(), {}
                    if not sessie:
                        sessie = toegang.nieuwe_sessie()
                        koppen['Set-Cookie'] = f'{SESSIECOOKIE}={sessie}; Path=/; HttpOnly; SameSite=Strict'
                    return self._stuur(200, {'csrf': toegang.csrf_voor(sessie, email or ''), 'email': email or None}, koppen=koppen)
                if pad == '/api/board':
                    return self._stuur(200, studio.board())
                if pad == '/api/start':
                    return self._stuur(200, inbox.start_scherm())
                if pad == '/api/topics':
                    return self._stuur(200, topics.overzicht())
                m = re.fullmatch(r'/api/topics/(x-[a-z0-9][a-z0-9-]{0,70})', pad)
                if m:
                    return self._stuur(200, topics.stand(m.group(1)))
                m = re.fullmatch(r'/api/a/([a-z0-9-]+)(?:/(log|vergelijk|onderzoek/v(\d+)|outline/v(\d+)))?', pad)
                if m:
                    slug = m.group(1)
                    studio.opslag.controleer_slug(slug)
                    if not studio.opslag.bestaat(slug):
                        raise Fout(404, f'artikel {slug} bestaat niet')
                    if m.group(2) is None:
                        return self._stuur(200, studio.stand(slug))
                    if m.group(2) == 'log':
                        return self._stuur(200, studio.log(slug))
                    if m.group(2) == 'vergelijk':
                        if not re.fullmatch(r'[0-9]{1,6}', q.get('v', '1')):
                            raise Fout(400, 'v moet een versienummer zijn')
                        return self._stuur(200, studio.vergelijk(slug, q.get('soort', 'onderzoek'), q.get('v', '1')))
                    if m.group(3):
                        return self._stuur(200, studio.versie(slug, 'onderzoek', m.group(3)))
                    return self._stuur(200, studio.versie(slug, 'outline', m.group(4)))
                if pad.startswith('/static/'):
                    naam = pad[len('/static/'):]
                    if re.fullmatch(r'[a-z0-9-]+\.(css|js)', naam) and (WEB / naam).is_file():
                        soort = mimetypes.guess_type(naam)[0] or 'application/octet-stream'
                        return self._stuur(200, (WEB / naam).read_bytes(), soort + '; charset=utf-8')
                    return self._stuur(404, {'fout': 'niet gevonden'})
                if pad == '/':
                    return self._stuur(200, (WEB / 'board.html').read_bytes(), 'text/html; charset=utf-8')
                m = re.fullmatch(r'/a/([a-z0-9-]+)/(onderzoek|outline|werkplek/?)?', pad)
                if m:
                    if not studio.opslag.bestaat(m.group(1)):
                        return self._stuur(404, {'fout': 'artikel bestaat niet'})
                    pagina = 'artikel.html' if not m.group(2) else PAGINAS[m.group(2).rstrip('/')]
                    return self._stuur(200, (WEB / pagina).read_bytes(), 'text/html; charset=utf-8')
                m = re.fullmatch(r'/a/([a-z0-9-]+)', pad)
                if m:
                    return self._stuur(301, b'', koppen={'Location': pad + '/'})
                return self._stuur(404, {'fout': 'niet gevonden'})
            except (Fout, ImportFout) as e:
                return self._fout(e.status, e.melding, e.extra)
            except OpslagFout as e:
                return self._fout(400, str(e))
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True        # de client is weg (tabblad dicht): geen serverfout, niets te antwoorden
            except Exception as e:
                return self._fout(500, f'{type(e).__name__}: {e}')

        do_HEAD = do_GET

        # -- statuswijzigend ------------------------------------------------------------------------------
        def _body(self):
            try:
                n = int(self.headers.get('Content-Length') or 0)
            except ValueError:
                raise Fout(400, 'Content-Length ongeldig')
            if n < 0:
                raise Fout(400, 'Content-Length ongeldig')
            if n > MAX_BODY:
                self.close_connection = True
                raise Fout(413, 'verzoek te groot')
            ruw = self.rfile.read(n) if n else b''
            if not ruw:
                return {}
            soort = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if soort != 'application/json':      # R32: alleen JSON; een formulier of tekst wordt niet gelezen
                raise Fout(415, f'Content-Type moet application/json zijn (kreeg {soort or "niets"})')
            try:
                d = json.loads(ruw)
            except ValueError:
                raise Fout(400, 'body is geen JSON')
            if not isinstance(d, dict):
                raise Fout(400, 'body moet een JSON-object zijn')
            controleer_typen(d)
            return d

        def do_POST(self):
            email, weigering = self._toegang()
            if weigering:
                self.rfile.read(min(int(self.headers.get('Content-Length') or 0), MAX_BODY))
                return self._stuur(403, {'fout': weigering})
            try:
                d = self._body()
                pad = urlsplit(self.path).path
                if pad.startswith('/api/topics/'):
                    return self._topics_post(pad, d)
                route = route_van(pad)
                if route is None:
                    return self._stuur(404, {'fout': 'onbekende actie'})
                valideer_route(route, d)        # R32: routetabel, vóór elke lees-, reserveer-, schrijf- of startactie
                if pad == '/api/artikel':
                    return self._stuur(200, studio.nieuw_artikel(d.get('op'), d.get('vraag'), d.get('doel', ''),
                                                                 d.get('taal', 'nl'), d.get('bronnen', ''), d.get('titel', '')))
                if pad == '/api/briefing':
                    return self._stuur(200, studio.nieuw_briefing(d.get('op'), {k: d.get(k) for k in studio.BRIEFING_VELDEN}))
                if pad == '/api/inbox/verwerk':
                    return self._stuur(200, {'ok': True, 'verwerkt': inbox.verwerk()})
                if pad == '/api/inspiratie/start':
                    return self._stuur(200, inbox.start_suggestie(d.get('op'), d.get('uuid')))
                if pad == '/api/import/keuzes':
                    return self._stuur(200, imp.upload(d.get('op'), d.get('export')))
                if pad == '/api/import/akkoord':
                    return self._stuur(200, imp.akkoord(d.get('slug'), d.get('op'), d.get('beslissingen'), d.get('vergelijking')))
                if pad == '/api/import/profiel':
                    return self._stuur(200, imp.profiel_registreer(d.get('op'), d.get('profiel'), d.get('naam', '')))
                if pad == '/api/import/doorverwijzing':
                    return self._stuur(200, imp.doorverwijzing_akkoord(d.get('op'), d.get('pad', '')))
                m = re.fullmatch(r'/api/a/([a-z0-9-]+)/taak/(tk-[0-9a-f]{12})/(opnieuw|beslis)', pad)
                if m:
                    studio.opslag.controleer_slug(m.group(1))
                    studio.artikel(m.group(1))
                    if m.group(3) == 'beslis':
                        return self._stuur(200, studio.taak_beslis(m.group(1), d.get('op'), d.get('rev'), m.group(2), d.get('besluit')))
                    return self._stuur(200, studio.taak_opnieuw(m.group(1), d.get('op'), d.get('rev'), m.group(2)))
                m = re.fullmatch(r'/api/a/([a-z0-9-]+)/taak', pad)
                if m:
                    studio.opslag.controleer_slug(m.group(1))
                    studio.artikel(m.group(1))
                    return self._stuur(200, studio.taak_nieuw(m.group(1), d.get('op'), d.get('rev'), d.get('soort')))
                m = re.fullmatch(r'/api/a/([a-z0-9-]+)/(.+)', pad)
                if m and m.group(2) in ACTIES:
                    slug = m.group(1)
                    studio.opslag.controleer_slug(slug)
                    studio.artikel(slug)
                    methode, velden = ACTIES[m.group(2)]
                    kw = {VELDNAAM.get(v, v): d.get(v) for v in velden if v in d or v == 'rev'}
                    for verplicht in ('id', 'veld', 'waarde'):
                        if verplicht in velden and verplicht not in d:
                            raise Fout(400, f'{verplicht} ontbreekt')
                    return self._stuur(200, getattr(studio, methode)(slug, d.get('op'), **kw))
                return self._stuur(404, {'fout': 'onbekende actie'})
            except (Fout, ImportFout) as e:
                return self._fout(e.status, e.melding, e.extra)
            except OpslagFout as e:
                return self._fout(400, str(e))
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True        # de client is weg; wat vastgelegd is, blijft (herhaling met hetzelfde op-id)
            except OSError as e:        # schrijffout (schijf vol, alleen-lezen, fsync mislukt): nooit "opgeslagen"
                return self._fout(507, f'schrijffout ({type(e).__name__}: {e.strerror or e})')
            except Exception as e:
                return self._fout(500, f'{type(e).__name__}: {e}')

        def _topics_post(self, pad, d):
            """Topic-generator: routetabel TOPIC_ROUTES (zelfde controle als ROUTES), daarna studio/topics.py."""
            m = TOPIC_PAD.fullmatch(pad)
            if pad == '/api/topics/start':
                valideer_route('/api/topics/start', d, TOPIC_ROUTES)
                return self._stuur(200, topics.nieuw(d['op'], d['onderwerp'], d.get('doelgroep'), d.get('doel')))
            if not m:
                return self._stuur(404, {'fout': 'onbekende actie'})
            valideer_route(f'/api/topics/<sessie>/{m.group(2)}', d, TOPIC_ROUTES)
            slug, actie = m.group(1), m.group(2)
            if actie == 'ster':
                return self._stuur(200, topics.ster(slug, d['op'], d['kaart'], d['aan']))
            if actie == 'weg':
                return self._stuur(200, topics.weg(slug, d['op'], d['kaart'], d['reden']))
            if actie == 'onderzoek':
                return self._stuur(200, topics.naar_onderzoek(slug, d['op'], d['kaart']))
            return self._stuur(200, topics.opnieuw(slug, d['op']))

        def _niet_toegestaan(self):
            email, weigering = self._toegang()
            if weigering:
                return self._stuur(403, {'fout': weigering})
            return self._stuur(405, {'fout': f'{self.command} wordt niet gebruikt; gebruik POST'}, koppen={'Allow': 'GET, POST'})

        do_PUT = do_PATCH = do_DELETE = _niet_toegestaan

    return Handler


def maak_server(datamap, poort=8830, origin=None, config=None, nep_config=None, jwt=None, stil=False, rij=True, inbox=None,
                inbox_interval=2.0, topics=None):
    """Bouw studio + server (gebonden aan 127.0.0.1). Geeft (server, studio) terug; de aanroeper start serve_forever."""
    origin = origin or f'http://127.0.0.1:{poort if poort else 8830}'
    if BRIEFING_MAX != Studio.BRIEFING_VELDEN:
        raise SystemExit('routetabel: BRIEFING_MAX wijkt af van Studio.BRIEFING_VELDEN')
    studio = Studio(datamap, config=config, nep_config=nep_config)
    jwt = jwt or {}
    jwks = None
    if jwt.get('aan'):
        jwks = jwt.get('cache') or JWKSCache(url=jwt['jwks_url'])
    toegang = Toegang(origin=origin, jwt_aan=bool(jwt.get('aan')), jwt_aud=jwt.get('aud'), jwt_emails=jwt.get('emails'), jwks=jwks,
                      jwt_iss=jwt.get('iss'))
    studio.start(rij=rij)
    tp = Topics(studio, topics)
    studio.herstel_verslag['topics'] = tp.start()
    imp = Keuzesimport(studio)
    ib = Inbox(studio, inbox or Path(datamap) / 'inbox', inbox_interval)
    if rij:
        ib.start()
    srv = ThreadingHTTPServer(('127.0.0.1', poort), maak_handler(studio, toegang, imp, ib, tp))
    srv.daemon_threads = True
    srv.stil = stil
    srv.studio, srv.toegang, srv.inbox, srv.topics = studio, toegang, ib, tp
    return srv, studio


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data', required=True)
    ap.add_argument('--poort', type=int, default=8830)
    ap.add_argument('--origin', default=None, help='standaard http://127.0.0.1:<poort>')
    ap.add_argument('--config', default=None, help='JSON met max_tegelijk, dagplafond, hartslag_max, tijdslimiet')
    ap.add_argument('--nep-config', default=None, help='JSON voor de nep-uitvoerders (standaard <data>/nep-uitvoerder.json)')
    ap.add_argument('--jwt', action='store_true', help='JWT-controle aan (op de Mac uit)')
    ap.add_argument('--jwt-iss', default=None, help='vastgepinde issuer (het Access-teamdomein)')
    ap.add_argument('--jwt-aud', default=None)
    ap.add_argument('--jwks-url', default=None)
    ap.add_argument('--jwt-email', action='append')
    ap.add_argument('--stil', action='store_true')
    ap.add_argument('--inbox', default=None, help='gedeelde inbox (C12/C13): <inbox>/inspiratie/<uuid>.json en '
                    '<inbox>/inspiratie-feed.json; standaard <data>/inbox')
    ap.add_argument('--inbox-interval', type=float, default=2.0, help='seconden tussen twee inboxrondes (0 = alleen op verzoek)')
    ap.add_argument('--topics-wijze', choices=('nep', 'echt'), default='nep',
                    help='topic-generator: nep = opgenomen runs (Mac, proef; geen engines), echt = topics.zsh met claude3/codex2/Gemini')
    ap.add_argument('--topicgen', default=TOPICS_STANDAARD['topicgen'], help='map met topics.py en topics.zsh (met --poort)')
    ap.add_argument('--topics-runs', default=TOPICS_STANDAARD['runs'], type=lambda s: s.split(','),
                    help='opgenomen runs voor --topics-wijze nep (alleen gelezen); komma-gescheiden zoekpad, eerste treffer wint')
    ap.add_argument('--leer-afgekeurd', default=TOPICS_STANDAARD['leer_afgekeurd'], help='leerbestand voor ✕ (topics.py --vermijd)')
    ap.add_argument('--leer-meer', default=TOPICS_STANDAARD['leer_meer'], help='leerbestand voor ster (topics.py --meer-zoals-dit)')
    ap.add_argument('--topics-dagplafond', type=int, default=TOPICS_STANDAARD['dagplafond'])
    a = ap.parse_args()
    config = json.loads(Path(a.config).read_text()) if a.config else None
    topics = {'wijze': a.topics_wijze, 'topicgen': a.topicgen, 'runs': a.topics_runs, 'leer_afgekeurd': a.leer_afgekeurd,
              'leer_meer': a.leer_meer, 'dagplafond': a.topics_dagplafond}
    nep = a.nep_config or str(Path(a.data) / 'nep-uitvoerder.json')
    jwt = {'aan': a.jwt, 'iss': a.jwt_iss, 'aud': a.jwt_aud, 'jwks_url': a.jwks_url, 'emails': a.jwt_email} if a.jwt else None
    srv, studio = maak_server(a.data, a.poort, a.origin, config, nep, jwt, a.stil, inbox=a.inbox, inbox_interval=a.inbox_interval,
                              topics=topics)
    print(f'artikelstudio fase 1 op http://127.0.0.1:{a.poort}/ (data {a.data}; origin {srv.toegang.origin}; '
          f'jwt {"aan" if a.jwt else "uit"}; inbox {srv.inbox.inbox}; topics {a.topics_wijze} (leren: {a.leer_afgekeurd}, {a.leer_meer}); herstel {json.dumps(studio.herstel_verslag, ensure_ascii=False)})', flush=True)
    for m in studio.opslag.meldingen:
        print(f'HERSTELMELDING {json.dumps(m, ensure_ascii=False)}', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == '__main__':
    main()
