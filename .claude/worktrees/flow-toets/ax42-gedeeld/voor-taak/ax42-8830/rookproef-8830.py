#!/usr/bin/env python3
"""rookproef-8830.py (ax42-8830): GET-rookproef op 127.0.0.1 voor de artikelstudio (8830) en de werkplek (8812). Alleen standaardbibliotheek.
Alleen GET (de studio schrijft nooit bij GET; ontwerp v3 §13.2). Wijzigt niets.

  python3 -I rookproef-8830.py --profiel 8830 [--poort 8830] [--slug <slug>]   alle pagina's 200 (+ statische bestanden en GET-API)
  python3 -I rookproef-8830.py --profiel 8830 --jwt-aan                         JWT staat aan: zonder token elke pagina 403 (de poort werkt)
  python3 -I rookproef-8830.py --profiel 8812 [--poort 8812]                    de 9 werkplekpagina's 200 (lijst uit ax42-8812, LEES-MIJ stap 8)

8830 (server.py, PAGINAS en do_GET):
  HTML      /, /import/ en per artikel /a/<slug>/, /a/<slug>/onderzoek, /a/<slug>/outline, /a/<slug>/werkplek/
  statisch  elk /static/<naam>.js|css waar die HTML-pagina's naar verwijzen (200, juiste Content-Type, niet leeg)
  GET-API   /gezond (ok=true), /api/board, /api/start, /api/topics (en /api/topics/<sessie> als die er is), /api/taaksoorten,
            /api/import/overzicht, /api/a/<slug>, /api/a/<slug>/log: 200 en geldige JSON (/api/import/overzicht mag op een verse
            staat 409 'geen importmanifest' geven; dat staat dan zichtbaar in de uitvoer)
  <slug> = --slug, anders het eerste artikel uit /api/board. Zonder artikel: ROOD (de artikelpagina's zijn dan niet gemeten), behalve met
  --zonder-artikel (staat dan zichtbaar in de uitvoer).
Scriptfouten in de browser meet dit script NIET: dat doet de browserversie van WEBSITE. De uitvoer zegt 'BROWSER: niet gemeten (WEBSITE)';
dat telt niet als 0 scriptfouten.
Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request

PAGINAS_8812 = ('/module-werkplek.html', '/module-werkplek-v1.html', '/publicatieboard.html', '/uiting-nieuwsbrief.html',
                '/uiting-social.html', '/uiting-video.html', '/uiting-ebook.html', '/nieuwsbrief-afmaken.html', '/archief')
API_8830 = ('/gezond', '/api/board', '/api/start', '/api/topics', '/api/taaksoorten', '/api/import/overzicht')
SOORT = {'.js': 'text/javascript', '.css': 'text/css'}


class GeenRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(GeenRedirect)


def haal(url):
    try:
        with OPENER.open(urllib.request.Request(url, method='GET'), timeout=20) as r:
            return r.status, r.headers.get('Content-Type', ''), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('Content-Type', '') if e.headers else '', e.read() if e.fp else b''
    except OSError as e:
        return f'fout ({type(e).__name__})', '', b''


def regel(goed, wat, pad, code, soort, body):
    print(f"{wat} {'OK  ' if goed else 'FOUT'} {pad}: {code} {soort.split(';')[0]} {len(body)} bytes")
    return goed


def html(basis, pad, fouten):
    code, soort, body = haal(basis + pad)
    if not regel(code == 200 and soort.startswith('text/html') and len(body) > 0, 'HTML', pad, code, soort, body):
        fouten.append(pad)
    return body.decode('utf-8', 'replace') if code == 200 else ''


def api(basis, pad, fouten, eis=None):
    code, soort, body = haal(basis + pad)
    try:
        d = json.loads(body) if code == 200 else None
    except ValueError:
        d = None
    goed = code == 200 and soort.startswith('application/json') and d is not None and (eis is None or eis(d))
    if not regel(goed, 'API ', pad, code, soort, body):
        fouten.append(pad)
    return d


def proef_8830(basis, slug, zonder_artikel):
    fouten, statisch = [], set()
    gezond = api(basis, '/gezond', fouten, lambda d: d.get('ok') is True)
    if gezond is not None:
        print(f"   gezond: artikelen {gezond.get('artikelen')}, taken lopend {gezond.get('taken_lopend')}, wachtrij {gezond.get('wachtrij')}")
    board = api(basis, '/api/board', fouten)
    for pad in API_8830[2:]:
        if pad == '/api/import/overzicht':
            code, soort, body = haal(basis + pad)
            if code == 409 and b'geen importmanifest' in body:      # verse staat: de 16 pagina's zijn nog niet geimporteerd
                print(f'API  OK   {pad}: 409 "geen importmanifest" (nog geen import gedaan; na import.py hoort hier 200)')
                continue
        d = api(basis, pad, fouten)
        if pad == '/api/topics' and isinstance(d, dict):
            sessies = [s.get('slug') for s in d.get('sessies', []) if isinstance(s, dict) and s.get('slug')]
            if sessies:
                api(basis, f'/api/topics/{sessies[0]}', fouten)
            print(f'   topics: {len(sessies)} sessies')
    paginas = ['/', '/import/']
    if not slug and isinstance(board, dict):
        slugs = [k.get('slug') for k in (board.get('artikelen') or []) if isinstance(k, dict) and k.get('slug')]
        slug = slugs[0] if slugs else None
    if slug:
        paginas += [f'/a/{slug}/', f'/a/{slug}/onderzoek', f'/a/{slug}/outline', f'/a/{slug}/werkplek/']
        api(basis, f'/api/a/{slug}', fouten)
        api(basis, f'/api/a/{slug}/log', fouten)
    elif zonder_artikel:
        print('LET OP: geen artikel; de artikelpagina\'s (/a/<slug>/...) zijn NIET gemeten (--zonder-artikel)')
    else:
        print('FOUT geen artikel gevonden in /api/board: de artikelpagina\'s zijn niet te meten (geef --slug, of --zonder-artikel)')
        fouten.append('/a/<slug>/')
    for p in paginas:
        tekst = html(basis, p, fouten)
        statisch |= set(re.findall(r'''(?:src|href)=["'](/static/[a-z0-9-]+\.(?:js|css))["']''', tekst))
    for s in sorted(statisch):
        code, soort, body = haal(basis + s)
        ext = s[s.rfind('.'):]
        if not regel(code == 200 and soort.startswith(SOORT[ext]) and len(body) > 0, 'STAT', s, code, soort, body):
            fouten.append(s)
    print(f'ROOKPROEF 8830: {len(paginas)} pagina\'s, {len(statisch)} statische bestanden, GET-API; {len(fouten)} fouten')
    return fouten


def proef_403(basis, slug):
    """JWT aan: zonder Cf-Access-Jwt-Assertion moet ELK pad 403 geven (ook /gezond); dat bewijst dat de poort in de studio werkt."""
    fouten = []
    for p in ('/', '/import/', '/gezond', '/api/board', '/api/topics', '/api/sessie', '/static/studio.css') + \
            ((f'/a/{slug}/', f'/api/a/{slug}') if slug else ()):
        code, soort, body = haal(basis + p)
        if not regel(code == 403, '403 ', p, code, soort, body):
            fouten.append(p)
    print(f'ROOKPROEF 8830 JWT-AAN: zonder JWT {"overal 403" if not fouten else f"{len(fouten)} paden zonder 403"}')
    return fouten


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--profiel', choices=('8830', '8812'), required=True)
    ap.add_argument('--poort', type=int)
    ap.add_argument('--slug')
    ap.add_argument('--zonder-artikel', action='store_true')
    ap.add_argument('--jwt-aan', action='store_true')
    a = ap.parse_args(argv)
    if a.slug and not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', a.slug):
        ap.error('--slug ongeldig')
    if a.jwt_aan and a.profiel != '8830':
        ap.error('--jwt-aan hoort bij --profiel 8830')
    poort = a.poort or int(a.profiel)
    basis = f'http://127.0.0.1:{poort}'
    print(f'rookproef op {basis} (profiel {a.profiel}{", JWT aan" if a.jwt_aan else ""}); alleen GET')
    if a.profiel == '8812':
        fouten = []
        for p in PAGINAS_8812:
            html(basis, p, fouten)
        print(f'ROOKPROEF 8812: {len(PAGINAS_8812)} pagina\'s; {len(fouten)} fouten')
    elif a.jwt_aan:
        fouten = proef_403(basis, a.slug)
    else:
        fouten = proef_8830(basis, a.slug, a.zonder_artikel)
    print('BROWSER: niet gemeten (WEBSITE draait de browserversie; telt niet als 0 scriptfouten)')
    print(f'ROOKPROEF {"GROEN" if not fouten else "ROOD"}')
    return 0 if not fouten else 1


if __name__ == '__main__':
    sys.exit(main())
