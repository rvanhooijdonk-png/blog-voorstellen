#!/usr/bin/env python3
"""proef_rook_get_node.py: draait rook_get_node.py (als los proces, python3 -I) tegen een lokale nepserver op 127.0.0.1:<vrije poort>.

De nepserver draait in een thread van dit proces en stopt aan het eind (geen achtergrondproces). Gevallen:
  goed        goede pagina's (inline klassiek, module, JSON-script, extern script van dezelfde server)  -> GROEN, exit 0
  kapot       een pagina met een kapot inline script                                                 -> ROOD, exit 1
  404         een pagina die 404 geeft                                                              -> ROOD, exit 1
  omleiding   een 301 wordt niet gevolgd                                                            -> ROOD, exit 1
  kapot-ext   een extern script met een syntaxfout                                                  -> ROOD, exit 1
  json-kapot  kapotte JSON in type=application/json en ld+json gaat niet door node                  -> GROEN, exit 0
  lijst       --lijst <bestand> met een goede en een kapotte pagina                                 -> ROOD, exit 1
  p8812       --profiel 8812 --poort <n>: de 9 paden van de WEBSITE-lijst, alle goed                 -> GROEN, exit 0
  p8830       --profiel 8830 --poort <n>: slug uit /api/board                                       -> GROEN, exit 0
  p8830-leeg  --profiel 8830 zonder artikel                                                         -> ROOD, exit 1
  p8830-zonder  idem met --zonder-artikel                                                           -> GROEN, exit 0
  geen-node   PATH zonder node                                                                      -> ROOD, exit 1
Daarnaast: de nepserver heeft alleen GET-verzoeken gezien (nooit POST/PUT/DELETE).
Exit 0 = alle gevallen zoals verwacht.
"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HIER = Path(__file__).resolve().parent
SCRIPT = HIER / 'rook_get_node.py'
METHODES = []

GOED = ('<!doctype html><html><head><title>goed</title>'
        '<script type="application/ld+json">{"@context": "https://schema.org"}</script></head><body>'
        '<script>const a = [1, 2, 3]; window.som = a.reduce((x, y) => x + y, 0); if (a < "</div>") {}</script>'
        '<script type="module">import("/x.js").catch(() => {}); export const b = 1;</script>'
        '<script type="application/json" id="cfg">{"ok": true}</script>'
        '<script src="/static/goed.js"></script><script src="https://cdn.voorbeeld.invalid/x.js"></script>'
        '<script type="text/template"><div>{{ geen js }}</div></script>'
        '</body></html>')
KAPOT = '<!doctype html><html><body><script>function f( { return 1; }</script></body></html>'
KAPOT_EXT = '<!doctype html><html><body><script src="kapot.js"></script></body></html>'
JSON_KAPOT = ('<!doctype html><html><body><script type="application/json">{kapot: </script>'
              '<script type="application/ld+json">nog kapotter {</script><script>let x = 1;</script></body></html>')
PAGINAS = {
    '/goed.html': GOED, '/kapot.html': KAPOT, '/kapot-ext.html': KAPOT_EXT, '/json-kapot.html': JSON_KAPOT,
    # profiel 8812
    '/module-werkplek.html': GOED, '/module-werkplek-v2.html': GOED, '/uiting-nieuwsbrief.html': GOED,
    '/werkboard-demo.html': GOED, '/publicatieboard.html': GOED, '/archief': GOED, '/nieuwsbrief-afmaken.html': GOED,
    # profiel 8830
    '/': GOED, '/import/': GOED, '/a/proef-artikel/': GOED, '/a/proef-artikel/onderzoek': GOED,
    '/a/proef-artikel/outline': GOED, '/a/proef-artikel/werkplek/': GOED,
}
JSON_ANTW = {'/artikelen': [{'slug': 'proef-artikel'}], '/gezond': {'ok': True}, '/api/start': {}, '/api/topics': {'sessies': []},
             '/api/taaksoorten': {'taaksoorten': []}, '/api/sessie': {'csrf': 'x'}, '/api/a/proef-artikel': {'slug': 'proef-artikel'},
             '/api/a/proef-artikel/log': {'log': []}}
STATE = {'board': {'artikelen': [{'slug': 'proef-artikel'}]}}


class Nep(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _stuur(self, code, body, soort):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', soort)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        METHODES.append('GET')
        pad = self.path.split('?')[0]
        if pad == '/omleiding.html':
            self.send_response(301)
            self.send_header('Location', '/goed.html')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if pad == '/static/goed.js':
            return self._stuur(200, 'window.x = { a: 1 };\n', 'text/javascript; charset=utf-8')
        if pad == '/kapot.js':
            return self._stuur(200, 'var = ;\n', 'text/javascript; charset=utf-8')
        if pad == '/api/board':
            return self._stuur(200, json.dumps(STATE['board']), 'application/json')
        if pad in JSON_ANTW:
            return self._stuur(200, json.dumps(JSON_ANTW[pad]), 'application/json')
        if pad in PAGINAS:
            return self._stuur(200, PAGINAS[pad], 'text/html; charset=utf-8')
        return self._stuur(404, '{"fout": "niet gevonden"}', 'application/json')

    def _verboden(self):
        METHODES.append(self.command)
        self._stuur(405, '', 'text/plain')

    do_POST = do_PUT = do_DELETE = do_PATCH = _verboden


def draai(naam, args, verwacht, omgeving=None, moet=(), board=None):
    STATE['board'] = board if board is not None else {'artikelen': [{'slug': 'proef-artikel'}]}
    r = subprocess.run([sys.executable, '-I', str(SCRIPT), *args], capture_output=True, text=True, timeout=300,
                       env=omgeving or dict(os.environ))
    uit = r.stdout + r.stderr
    goed = r.returncode == verwacht and all(m in uit for m in moet)
    print(f"--- geval {naam}: rook_get_node.py {' '.join(args)}")
    print('\n'.join('    | ' + x for x in uit.rstrip().splitlines()))
    print(f"GEVAL {naam}: exit {r.returncode} (verwacht {verwacht}){'' if all(m in uit for m in moet) else ' ONTBREEKT: ' + str([m for m in moet if m not in uit])} -> {'OK' if goed else 'FOUT'}")
    return goed


def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Nep)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    poort = str(srv.server_address[1])
    print(f'proef_rook_get_node: nepserver op 127.0.0.1:{poort}; script {SCRIPT}')
    uitslag = []
    try:
        with tempfile.TemporaryDirectory(prefix='proef_rook_get_node-') as tmp:
            lijst = Path(tmp) / 'lijst.txt'
            lijst.write_text('# proeflijst\n/goed.html\n/kapot.html   # kapot inline script\n')
            geen_node = dict(os.environ, PATH='/proef-zonder-node')
            uitslag += [
                draai('goed', ['--poort', poort, '--pagina', '/goed.html'], 0,
                      moet=['ROOK GROEN', 'node: ', 'extern, niet gemeten', 'overgeslagen (JSON', 'src=/static/goed.js: OK',
                            'type=text/template: overgeslagen', 'inline (', 'module)']),
                draai('kapot', ['--poort', poort, '--pagina', '/goed.html', '--pagina', '/kapot.html'], 1,
                      moet=['ROOK ROOD', 'FOUT node --check', "1/2 pagina's"]),
                draai('404', ['--poort', poort, '--pagina', '/goed.html', '--pagina', '/bestaat-niet.html'], 1,
                      moet=['ROOK ROOD', 'PAGINA FOUT /bestaat-niet.html: 404']),
                draai('omleiding', ['--poort', poort, '--pagina', '/omleiding.html'], 1,
                      moet=['ROOK ROOD', '301', 'niet gevolgd']),
                draai('kapot-ext', ['--poort', poort, '--pagina', '/kapot-ext.html'], 1,
                      moet=['ROOK ROOD', 'src=kapot.js: FOUT']),
                draai('json-kapot', ['--poort', poort, '--pagina', '/json-kapot.html'], 0,
                      moet=['ROOK GROEN', '2 JSON overgeslagen']),
                draai('lijst', ['--poort', poort, '--lijst', str(lijst)], 1, moet=['ROOK ROOD', "1/2 pagina's"]),
                draai('p8812', ['--profiel', '8812', '--poort', poort], 0,
                      moet=['ROOK GROEN', "9/9 pagina's", '/uiting-nieuwsbrief.html?naam=nieuwsbrief-en', 'PAGINA OK   /artikelen: 200']),
                draai('p8830', ['--profiel', '8830', '--poort', poort], 0,
                      moet=['ROOK GROEN', 'artikel voor {slug}: proef-artikel', "14/14 pagina's", 'PAGINA OK   /api/topics: 200']),
                draai('p8830-leeg', ['--profiel', '8830', '--poort', poort], 1, board={'artikelen': []},
                      moet=['ROOK ROOD', 'FOUT geen artikel']),
                draai('p8830-zonder', ['--profiel', '8830', '--poort', poort, '--zonder-artikel'], 0, board={'artikelen': []},
                      moet=['ROOK GROEN', "6 artikelpagina's NIET gemeten"]),
                draai('geen-node', ['--poort', poort, '--pagina', '/goed.html'], 1, omgeving=geen_node,
                      moet=['NODE FOUT', 'ROOK ROOD']),
            ]
    finally:
        srv.shutdown()
        srv.server_close()
    andere = sorted(set(METHODES) - {'GET'})
    print(f"METHODES gezien door de nepserver: {len(METHODES)} verzoeken, {', '.join(sorted(set(METHODES)))}"
          + (f'; NIET-GET: {andere}' if andere else '; alleen GET'))
    uitslag.append(not andere)
    print(f"PROEF proef_rook_get_node: {sum(uitslag)}/{len(uitslag)} OK -> {'GROEN' if all(uitslag) else 'ROOD'}")
    return 0 if all(uitslag) else 1


if __name__ == '__main__':
    code = main()
    print(f'exitcode: {code}')
    sys.exit(code)
