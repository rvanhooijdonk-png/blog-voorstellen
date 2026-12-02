#!/usr/bin/env python3
"""rook_get_node.py (ax42-gedeeld): rookproef zonder browser op 127.0.0.1:<poort>. Alleen standaardbibliotheek plus `node` uit PATH.

Waarom: op de AX42 ontbreekt chrome-headless-shell (VERHUIS 02-12, 06:3x); WEBSITE besloot tot een rookproef zonder browser.
Per pagina:
  1. GET op http://127.0.0.1:<poort><pad>; status 200 vereist. Een omleiding (3xx) wordt niet gevolgd en telt als FOUT.
  2. Is het antwoord HTML: elk inline <script> gaat door `node --check`, behalve type=application/json en application/ld+json
     (die worden alleen geteld). Een type="module"-script wordt als ES-module gecontroleerd (.mjs), een klassiek script als .cjs.
     Andere niet-JavaScript-types (bijv. importmap, text/template) slaat de proef zichtbaar over, met het type erbij.
  3. Externe scripts van dezelfde server (src="/..." of relatief) worden ook met GET opgehaald (200 vereist) en gecontroleerd.
     Scripts van een andere host worden niet opgehaald (alleen 127.0.0.1) en staan als 'extern, niet gemeten' in de uitvoer.
`node --check` vindt syntaxfouten; fouten die pas bij het uitvoeren in de browser optreden, meet deze proef NIET.
Alleen GET, nooit POST: de proef wijzigt niets op de server. Tijdelijke scriptbestanden komen in $TMPDIR en worden opgeruimd.

  python3 -I rook_get_node.py --profiel 8812                       de 9 werkplekpagina's (lijst PROFIELEN['8812'])
  python3 -I rook_get_node.py --profiel 8830 [--slug <slug>]       startscherm, import, GET-API en de artikelpagina's
  python3 -I rook_get_node.py --poort <n> --pagina /a.html [--pagina /b]   eigen lijst (herhaalbaar)
  python3 -I rook_get_node.py --poort <n> --lijst <bestand>        eigen lijst uit een bestand: één pad per regel, '#' = commentaar

Bij --profiel 8830 vult de proef {slug} in met --slug, anders met het eerste artikel uit GET /api/board. Zonder artikel zijn de
artikelpagina's niet gemeten: dat is ROOD, behalve met --zonder-artikel (staat dan zichtbaar in de uitvoer).
Uitvoer: één regel per pagina (en per script), daarna 'ROOK GROEN' of 'ROOK ROOD'. Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

PROFIELEN = {
    # WEBSITE-lijst 02-12 (opdracht ax42-rook-get-node); routes in werkplek_server.py: PAGINAS, /archief en /artikelen (werkplek_artikelen.py)
    '8812': ('/module-werkplek.html', '/module-werkplek-v2.html', '/uiting-nieuwsbrief.html?naam=nieuwsbrief-nl',
             '/uiting-nieuwsbrief.html?naam=nieuwsbrief-en', '/werkboard-demo.html', '/publicatieboard.html', '/archief',
             '/nieuwsbrief-afmaken.html', '/artikelen'),
    # artikelstudio-fase1 server.py do_GET: startscherm (board), import, de GET-API en per artikel de vier pagina's
    '8830': ('/', '/import/', '/gezond', '/api/board', '/api/start', '/api/topics', '/api/taaksoorten', '/api/sessie',
             '/a/{slug}/', '/a/{slug}/onderzoek', '/a/{slug}/outline', '/a/{slug}/werkplek/', '/api/a/{slug}', '/api/a/{slug}/log'),
}
GEEN_JS = ('application/json', 'application/ld+json')                     # opdracht: niet door node
JS_TYPES = ('', 'text/javascript', 'application/javascript', 'application/ecmascript', 'text/ecmascript', 'module',
            'text/jscript', 'text/livescript', 'application/x-javascript', 'application/x-ecmascript', 'text/x-javascript')


class GeenOmleiding(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(GeenOmleiding)


def haal(url):
    """Alleen GET. Geeft (status, content-type, body, location)."""
    try:
        with OPENER.open(urllib.request.Request(url, method='GET'), timeout=20) as r:
            return r.status, r.headers.get('Content-Type', ''), r.read(), ''
    except urllib.error.HTTPError as e:
        kop = e.headers or {}
        return e.code, kop.get('Content-Type', ''), (e.read() if e.fp else b''), kop.get('Location', '')
    except OSError as e:
        return f'fout ({type(e).__name__}: {e})'[:120], '', b'', ''


class Scripts(html.parser.HTMLParser):
    """Verzamelt (attributen, inhoud, regelnummer) per <script>; html.parser leest scriptinhoud letterlijk (CDATA)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts, self._open = [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self._open = (dict(attrs), [], self.getpos()[0])

    def handle_data(self, data):
        if self._open is not None:
            self._open[1].append(data)

    def handle_endtag(self, tag):
        if tag == 'script' and self._open is not None:
            attrs, delen, regel = self._open
            self.scripts.append((attrs, ''.join(delen), regel))
            self._open = None


def node_versie(node):
    r = subprocess.run([node, '--version'], capture_output=True, text=True, timeout=30)
    return r.stdout.strip() or r.stderr.strip()


def node_check(node, tmp, bron, module):
    """`node --check` op een tijdelijk bestand; geeft None (goed) of de eerste regels van de fout."""
    fd, pad = tempfile.mkstemp(suffix='.mjs' if module else '.cjs', dir=tmp)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(bron)
    try:
        r = subprocess.run([node, '--check', pad], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return 'node --check: tijdslimiet (60 s) overschreden'
    finally:
        os.unlink(pad)
    if r.returncode == 0:
        return None
    tekst = (r.stderr or r.stdout).replace(os.path.realpath(pad), '<script>').replace(pad, '<script>')
    melding = [x for x in tekst.splitlines() if x.strip()]
    return ' | '.join(melding[:4])[:300] or f'node --check exit {r.returncode}'


def soort_van(attrs):
    t = (attrs.get('type') or '').split(';')[0].strip().lower()
    if t in GEEN_JS:
        return 'json'
    if t == 'module':
        return 'module'
    if t in JS_TYPES:
        return 'klassiek'
    return 'anders'


def proef_pagina(basis, pad, node, tmp, gezien):
    """Eén pagina: GET 200 en elk script door node --check. Geeft het aantal fouten op deze pagina."""
    code, ctype, body, loc = haal(basis + pad)
    goed = code == 200
    print(f"PAGINA {'OK  ' if goed else 'FOUT'} {pad}: {code} {ctype.split(';')[0] or '-'} {len(body)} bytes"
          + (f' (omleiding naar {loc}; niet gevolgd)' if loc else ''))
    if not goed:
        return 1
    if not ctype.lower().startswith('text/html'):
        return 0
    p = Scripts()
    p.feed(body.decode('utf-8', 'replace'))
    p.close()
    fouten, n_inline, n_json, n_ext = 0, 0, 0, 0
    for attrs, bron, regel in p.scripts:
        soort = soort_van(attrs)
        src = attrs.get('src')
        if soort == 'json':
            n_json += 1
            print(f"   script r.{regel} type={attrs.get('type')}: overgeslagen (JSON, geen JavaScript)")
            continue
        if soort == 'anders':
            print(f"   script r.{regel} type={attrs.get('type')}: overgeslagen (geen JavaScript-type)")
            continue
        if src:
            url = urllib.parse.urljoin(basis + pad, src)
            if not url.startswith(basis + '/'):
                print(f'   script r.{regel} src={src}: extern, niet gemeten (alleen 127.0.0.1)')
                continue
            if url in gezien:
                print(f"   script r.{regel} src={src}: {'OK  ' if gezien[url] is None else 'FOUT'} (al gecontroleerd)")
                fouten += gezien[url] is not None
                continue
            scode, sctype, sbody, _ = haal(url)
            if scode != 200:
                gezien[url] = f'GET {scode}'
                print(f'   script r.{regel} src={src}: FOUT GET {scode}')
                fouten += 1
                continue
            n_ext += 1
            fout = node_check(node, tmp, sbody.decode('utf-8', 'replace'), soort == 'module')
            gezien[url] = fout
        else:
            if not bron.strip():
                continue
            n_inline += 1
            fout = node_check(node, tmp, bron, soort == 'module')
        wat = f'src={src}' if src else f'inline ({len(bron)} tekens, {soort})'
        print(f"   script r.{regel} {wat}: {'OK  ' if fout is None else 'FOUT'} node --check" + (f': {fout}' if fout else ''))
        fouten += fout is not None
    print(f'   {pad}: {n_inline} inline en {n_ext} externe scripts door node --check, {n_json} JSON overgeslagen, {fouten} fouten')
    return fouten


def lees_lijst(bestand):
    paden = []
    with open(bestand, encoding='utf-8') as f:
        for r in f:
            r = r.split('#', 1)[0].strip()
            if r:
                paden.append(r)
    return paden


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--profiel', choices=sorted(PROFIELEN), help='vaste paginalijst (8812 of 8830); poort standaard gelijk aan het profiel')
    ap.add_argument('--poort', type=int, help='poort op 127.0.0.1 (verplicht zonder --profiel)')
    ap.add_argument('--pagina', action='append', help='pad om te meten (herhaalbaar); vervangt de profiellijst')
    ap.add_argument('--lijst', help='bestand met één pad per regel; vervangt de profiellijst')
    ap.add_argument('--slug', help='artikel voor {slug} in de 8830-lijst (anders het eerste uit /api/board)')
    ap.add_argument('--zonder-artikel', action='store_true', help='8830 zonder artikel: artikelpagina\'s overslaan (zichtbaar)')
    a = ap.parse_args(argv)
    if not a.profiel and not a.poort:
        ap.error('geef --profiel of --poort')
    if not a.profiel and not (a.pagina or a.lijst):
        ap.error('zonder --profiel is --pagina of --lijst nodig')
    if a.slug and not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', a.slug):
        ap.error('--slug ongeldig')
    paginas = list(a.pagina or []) + (lees_lijst(a.lijst) if a.lijst else [])
    paginas = paginas or list(PROFIELEN[a.profiel])
    if any(not p.startswith('/') for p in paginas):
        ap.error('elk pad begint met /')
    poort = a.poort or int(a.profiel)
    basis = f'http://127.0.0.1:{poort}'
    print(f"rook_get_node op {basis} ({'profiel ' + a.profiel if a.profiel else 'eigen lijst'}, {len(paginas)} pagina's); alleen GET")

    node = shutil.which('node')
    if not node:
        print('NODE FOUT: geen node in PATH; scripts zijn niet te controleren')
        print('ROOK ROOD')
        return 1
    print(f'node: {node} {node_versie(node)}')

    fouten = 0
    if any('{slug}' in p for p in paginas):
        slug = a.slug
        if not slug:
            code, _, body, _ = haal(basis + '/api/board')
            try:
                board = json.loads(body) if code == 200 else {}
            except ValueError:
                board = {}
            slugs = [k.get('slug') for k in (board.get('artikelen') or []) if isinstance(k, dict) and k.get('slug')]
            slug = slugs[0] if slugs else None
        if slug:
            print(f'artikel voor {{slug}}: {slug}')
            paginas = [p.replace('{slug}', slug) for p in paginas]
        else:
            weg = [p for p in paginas if '{slug}' in p]
            paginas = [p for p in paginas if '{slug}' not in p]
            if a.zonder_artikel:
                print(f"LET OP: geen artikel; {len(weg)} artikelpagina's NIET gemeten (--zonder-artikel)")
            else:
                print(f"FOUT geen artikel in /api/board: {len(weg)} artikelpagina's niet te meten (geef --slug, of --zonder-artikel)")
                fouten += 1

    gezien, per_pagina = {}, []
    with tempfile.TemporaryDirectory(prefix='rook_get_node-') as tmp:
        for p in paginas:
            n = proef_pagina(basis, p, node, tmp, gezien)
            per_pagina.append((p, n))
            fouten += n
    goed = sum(1 for _, n in per_pagina if n == 0)
    print(f"ROOK {basis}: {goed}/{len(per_pagina)} pagina's 200 zonder scriptfout (node --check); {fouten} fouten")
    print('BROWSER: niet gebruikt (node --check meet syntaxfouten, geen fouten die pas in de browser optreden)')
    print(f"ROOK {'GROEN' if fouten == 0 else 'ROOD'}")
    return 0 if fouten == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
