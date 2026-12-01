"""origin_proef.py (launchagent-8812-origin): echte HTTP-POSTs tegen werkplek_server.Handler op een vrije proefpoort (nooit 8812).

Gebruik: <venv-python> -I -B origin_proef.py --server <kopie>/werkplek_server.py --sys-pad <map zustermodules> --geval <verwacht>|<origin> ...
  verwacht = toe (Origin komt door de herkomstpoort) of weg (403 'verkeerde herkomst'); origin '-' = geen Origin-kop;
  '{poort}' in de origin wordt de proefpoort. De serverkopie leest zijn eigen werkplek-code.conf (HIER = map van de kopie) bij de import.
Per geval hetzelfde verzoek, alleen de Origin verschilt: POST /token met application/json, een geldig sessietoken (GET /sessie) en
route '/geen'. Door alle poorten heen → 400 'onbekende route' (alleen in geheugen, geen betaalde aanroep, geen bestand buiten de kopie).
Uitvoer per geval GROEN/ROOD met status en antwoord; exit 0 als alles klopt, anders 1. Eigen tijdslimiet: signal.alarm(60) stopt het
proces, serve-thread is daemon, http.client met timeout 10 s, server.shutdown() aan het eind.
"""
import argparse
import http.client
import json
import runpy
import signal
import sys
import threading

ap = argparse.ArgumentParser()
ap.add_argument("--server", required=True)
ap.add_argument("--sys-pad", required=True)
ap.add_argument("--geval", action="append", default=[])
a = ap.parse_args()
signal.alarm(60)
sys.path.append(a.sys_pad)
g = runpy.run_path(a.server, run_name="origin_proef")
srv = g["ThreadingHTTPServer"](("127.0.0.1", 0), g["Handler"])
poort = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
print(f"proefpoort {poort}; EXTRA_ORIGIN in de geladen kopie: {g.get('EXTRA_ORIGIN', '(bestaat niet in deze stand)')!r}")


def vraag(methode, pad, koppen, body=None):
    c = http.client.HTTPConnection("127.0.0.1", poort, timeout=10)
    c.request(methode, pad, body=body, headers=koppen)
    r = c.getresponse()
    uit = r.status, json.loads(r.read() or b"{}")
    c.close()
    return uit


_, s = vraag("GET", "/sessie", {})
sessie = s["sessie"]
fout = 0
for geval in a.geval:
    verwacht, origin = geval.split("|", 1)
    origin = origin.replace("{poort}", str(poort))
    koppen = {"Content-Type": "application/json", "X-Werkplek-Sessie": sessie, "Host": "werkplek.voorbeeld.nl"}
    if origin != "-":
        koppen["Origin"] = origin
    status, antwoord = vraag("POST", "/token", koppen, json.dumps({"route": "/geen"}).encode())
    kreeg = "toe" if (status, antwoord.get("fout")) == (400, "onbekende route") else "weg" if (status, antwoord.get("fout")) == (403, "verkeerde herkomst") else "?"
    ok = kreeg == verwacht
    fout += not ok
    label = "geen Origin-kop" if origin == "-" else f"Origin {origin!r}"
    print(f"{'GROEN' if ok else 'ROOD '}  {label}: verwacht {verwacht}, kreeg {kreeg} (HTTP {status} {antwoord})")
srv.shutdown()
srv.server_close()
sys.exit(1 if fout else 0)
