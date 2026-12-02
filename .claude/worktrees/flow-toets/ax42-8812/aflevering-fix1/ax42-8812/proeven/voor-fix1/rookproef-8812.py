#!/usr/bin/env python3
"""rookproef-8812.py (ax42-8812-498ed08d): GET-rookproef op een draaiende werkplek, 127.0.0.1:<poort>. Alleen standaardbibliotheek.

  python3 -I rookproef-8812.py --poort 8812                                  HTTP: elke pagina 200, text/html, niet leeg
  python3 -I rookproef-8812.py --poort 8812 --chrome-proef <trends-v2b> [--chrome <chrome-headless-shell>]
                                                                            ook in de browser: 0 scriptfouten (pageerror) per pagina

De 9 pagina's (PAGINAS en /archief in werkplek_server.py, stand 498ed08d) staan in PAGINAS hieronder; --pagina vervangt de lijst.
De browser is de gedeelde CDP-starter gedeeld/chrome_proef.py uit de codelaag (--chrome-proef = de map trends-v2b waarin gedeeld/ staat).
Op de Mac is dat chrome-headless-shell 1243 (de vaste SHELL van chrome_proef); op de AX42 geef je met --chrome het pad van de daar
geïnstalleerde chrome-headless-shell. Verzoeken buiten 127.0.0.1:<poort> worden in de browser geblokkeerd (geen extern verkeer).
Wijzigt niets op de server (alleen GET). Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PAGINAS = ("/module-werkplek.html", "/module-werkplek-v1.html", "/publicatieboard.html", "/uiting-nieuwsbrief.html",
           "/uiting-social.html", "/uiting-video.html", "/uiting-ebook.html", "/nieuwsbrief-afmaken.html", "/archief")


def http(basis: str, paginas) -> list:
    fouten = []
    for p in paginas:
        try:
            with urllib.request.urlopen(basis + p, timeout=20) as r:
                code, soort, lengte = r.status, r.headers.get("Content-Type", ""), len(r.read())
        except urllib.error.HTTPError as e:
            code, soort, lengte = e.code, "", 0
        except OSError as e:
            code, soort, lengte = f"fout ({e})", "", 0
        goed = code == 200 and soort.startswith("text/html") and lengte > 0
        print(f"HTTP {'OK  ' if goed else 'FOUT'} {p}: {code} {soort} {lengte} bytes")
        if not goed:
            fouten.append(p)
    return fouten


def browser(basis: str, paginas, codemap: Path, chrome) -> list:
    sys.dont_write_bytecode = True  # geen __pycache__ in de code- of datalaag (de overlay zou hem in data zetten)
    sys.path.insert(0, str(codemap))
    from gedeeld import chrome_proef  # noqa: E402  (gedeelde starter uit de codelaag)
    if chrome:
        chrome_proef.SHELL = chrome  # AX42: eigen pad; de starter staat daarna alleen dit ene pad toe
    fouten = []
    with chrome_proef.sessie("rookproef-8812", executable=chrome_proef.SHELL) as s:
        for p in paginas:
            pagina = s.new_page(viewport={"width": 1440, "height": 1000})
            scriptfouten, consolefouten = [], []
            pagina.on("pageerror", lambda e, l=scriptfouten: l.append(str(e)[:200]))
            pagina.on("console", lambda m, l=consolefouten: l.append(m.text[:200]) if m.type == "error" else None)
            pagina.route("**/*", lambda route: route.continue_() if route.request.url.startswith(basis + "/") else route.abort())
            try:
                pagina.goto(basis + p, wait_until="load", timeout=30000)
                time.sleep(1.5)  # late fouten (timers, fetch na het laden) ook meetellen
                titel = pagina.evaluate("document.title")
            except Exception as e:  # noqa: BLE001  een pagina die niet laadt is een fout, geen stille skip
                scriptfouten.append(f"laden mislukt: {type(e).__name__}: {e}"[:200])
                titel = "?"
            print(f"BROWSER {'OK  ' if not scriptfouten else 'FOUT'} {p}: {len(scriptfouten)} scriptfouten, "
                  f"{len(consolefouten)} consolefouten (info), titel {titel!r}")
            for f in scriptfouten:
                print(f"   scriptfout: {f}")
            for f in consolefouten[:3]:
                print(f"   console (info): {f}")
            if scriptfouten:
                fouten.append(p)
            pagina.close()
    return fouten


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--poort", type=int, required=True)
    ap.add_argument("--pagina", action="append", help="vervangt de standaardlijst (herhaalbaar)")
    ap.add_argument("--chrome-proef", help="map trends-v2b met gedeeld/chrome_proef.py: ook scriptfouten meten")
    ap.add_argument("--chrome", help="pad naar chrome-headless-shell (AX42); zonder: de vaste shell 1243 van chrome_proef")
    a = ap.parse_args(argv)
    if a.chrome and not a.chrome_proef:
        ap.error("--chrome hoort bij --chrome-proef")
    basis = f"http://127.0.0.1:{a.poort}"
    paginas = tuple(a.pagina or PAGINAS)
    print(f"ROOKPROEF {basis}: {len(paginas)} pagina's")
    fout_http = http(basis, paginas)
    fout_browser = None
    if a.chrome_proef:
        try:
            fout_browser = browser(basis, paginas, Path(a.chrome_proef), a.chrome)
        except Exception as e:  # noqa: BLE001  browser niet te starten = niet gemeten = ROOD, nooit groen
            print(f"BROWSER FOUT: {type(e).__name__}: {e}"[:300])
            fout_browser = list(paginas)
    print(f"ROOKPROEF HTTP: {len(paginas) - len(fout_http)}/{len(paginas)} pagina's 200")
    if fout_browser is None:
        print("ROOKPROEF BROWSER: niet gemeten (geen --chrome-proef); scriptfouten zijn alleen met de browser te tellen")
    else:
        print(f"ROOKPROEF BROWSER: {len(paginas) - len(fout_browser)}/{len(paginas)} pagina's met 0 scriptfouten")
    groen = not fout_http and not fout_browser
    print(f"ROOKPROEF {'GROEN' if groen else 'ROOD'}")
    return 0 if groen else 1


if __name__ == "__main__":
    sys.exit(main())
