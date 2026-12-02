#!/usr/bin/env python3
"""indeling.py (ax42-8812-498ed08d): de werkplek 8812 gesplitst in CODE en DATA, zodat op de AX42 de staat los van de code staat en B2
alleen /srv/studio/data back-upt. Alleen standaardbibliotheek; draai met python3 -I.

  splits    (Mac, bron alleen lezen) maakt twee kopieën naast elkaar: <uit>/code/ en <uit>/data/, plus <uit>/CODE.sha256,
            <uit>/DATA.sha256, <uit>/WEG.lijst en <uit>/INDELING.txt. Eist dat live trends-v2b stand 498ed08d is (73/73 tegen MANIFEST).
            VERHUIS brengt code/ naar /srv/studio/code/werkplek-498ed08d en data/ naar /srv/studio/data/werkplek/boven, via de eigen route.
  controleer (AX42 of Mac) na plaatsen: code = MANIFEST (73/73) en = CODE.sha256 (geen bestand te veel of te weinig); data = DATA.sha256
            (of met --data-bestaand: alleen de vorm, voor een draaiende werkplek); nergens code in data en geen data in code.
  lijst     sha256-lijst van een map, zonder WEG, met een slotregel (aantal + inhoud-sha) tegen een afgekorte lijst. Voor de terugweg:
            DATA-TERUG.sha256 van /srv/studio/data/werkplek/boven en SEO-TERUG.sha256 van /srv/studio/data/werkplek/seo-inbox.
  terug     (Mac) teruggekomen data in de rij-artikelen-boom zetten; huidige databestanden eerst opzij (niets gewist). Standaard droog.
            fix1 (Astra P1): eerst alles toetsen, dan pas iets verplaatsen: datamap met trends-v2b/, lijst met kloppende slotregel, de
            kernbestanden, lijst = map (geen bestand te veel of te weinig) en elke sha. Daarna de SEO-berichten van de AX42 in de
            Mac-inbox (SEO_INBOX uit werkplek-code.conf, anders ~/Developer/blog-seo-geo/berichten): alleen nieuwe berichten erbij, een
            bestaand bericht nooit overschreven (zelfde naam, andere inhoud = ROOD).

Indeling (regels in deze volgorde, pad relatief t.o.v. de rij-artikelen-wortel):
  WEG   niet verhuizen: __pycache__/, .pytest_cache/, *.pyc, .DS_Store, elke .werkplek-sessies (sessies NIET: runtime, de server
        maakt ze opnieuw; ook in artikelen/<slug>/), .lock-* en *.dood.* (sloten van een draaiende server).
  DATA  alles onder <maker>/uit/ (makeruitvoer die de server via /uit/ toont) en alles onder de staatmappen van trends-v2b: uitingen/,
        artikelen/, werkplek-media/, wp-concept/, a2-fotos/ (ongeacht de extensie: daar schrijft de server).
  CODE  trends-v2b-bestanden uit MANIFEST.sha256 (stand 498ed08d) en overige trends-v2b-bestanden met een programma-extensie
        (.py .html .js .cjs .mjs .css .sh .conf) of een reservekopie daarvan (naam.py.voor-*).
  DATA  al het overige in trends-v2b: werkplek-stand.json, werkplek-keten.json, werkplek-taken.jsonl, v5_writer.json, kosten, kanaal,
        verzoeken, akkoorden, artikelteksten (.md/.json), logs en reviews, beelden.
Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

STAND = "498ed08d"
MAKERS = ("social-linkedin", "infographic", "keynote-dias", "explainer", "ebook")  # = PROEF_TOEGESTAAN in werkplek_server.py
STAATMAPPEN = ("uitingen", "artikelen", "werkplek-media", "wp-concept", "a2-fotos")
CODE_EXT = (".py", ".html", ".js", ".cjs", ".mjs", ".css", ".sh", ".conf")
KERN = ("trends-v2b/werkplek-stand.json", "trends-v2b/werkplek-keten.json", "trends-v2b/werkplek-taken.jsonl", "trends-v2b/v5_writer.json")


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def lees_lijst(p: Path) -> dict:
    uit = {}
    for regel in p.read_text(encoding="utf-8").splitlines():
        if regel.strip() and not regel.startswith("#"):
            s, naam = regel.split("  ", 1)
            uit[naam] = s
    return uit


def schrijf_lijst(p: Path, lijst: dict, slot: bool = False):
    tmp = p.with_name(p.name + ".tmp")
    tekst = "".join(f"{s}  {n}\n" for n, s in sorted(lijst.items()))
    if slot:  # fix1: een afgekorte of lege lijst valt op bij 'terug' (aantal en sha van alle regels erboven)
        tekst += f"# slot: {len(lijst)} bestanden, inhoud-sha256 {hashlib.sha256(tekst.encode()).hexdigest()}\n"
    tmp.write_text(tekst, encoding="utf-8")
    os.replace(tmp, p)


def lees_terug(p: Path):
    """Een lijst van 'lijst' met slotregel; geeft (lijst, fouten). Zonder (kloppende) slotregel is de lijst niet bruikbaar."""
    try:
        regels = p.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError) as e:
        return {}, [f"lijst niet leesbaar: {p} ({e})"]
    if not regels or not regels[-1].startswith("# slot: "):
        return {}, [f"lijst zonder slotregel (afgekort of niet door 'indeling.py lijst' gemaakt): {p}"]
    romp = "".join(regels[:-1])
    try:
        lijst = lees_lijst_tekst(romp)
    except ValueError:
        return {}, [f"lijst heeft een regel zonder '<sha256>  <pad>': {p}"]
    verwacht = f"# slot: {len(lijst)} bestanden, inhoud-sha256 {hashlib.sha256(romp.encode()).hexdigest()}"
    if regels[-1].rstrip("\n") != verwacht or len(lijst) != len(regels) - 1:
        return {}, [f"slotregel klopt niet met de lijst (afgekort of gewijzigd): {p}"]
    return lijst, []


def lees_lijst_tekst(tekst: str) -> dict:
    uit = {}
    for regel in tekst.splitlines():
        s, naam = regel.split("  ", 1)
        if len(s) != 64:
            raise ValueError(regel)
        uit[naam] = s
    return uit


def manifest(p: Path) -> dict:
    """MANIFEST.sha256 van de livegang; paden relatief t.o.v. trends-v2b. De stand-sha8 is de sha256 van het manifestbestand zelf."""
    if sha(p)[:8] != STAND:
        raise SystemExit(f"ROOD manifest {p} heeft sha8 {sha(p)[:8]}, verwacht {STAND}")
    return {f"trends-v2b/{n}": s for n, s in lees_lijst(p).items()}


def soort(rel: str, man: dict) -> str:
    delen = rel.split("/")
    naam = delen[-1]
    if any(d in ("__pycache__", ".pytest_cache") for d in delen) or naam.endswith(".pyc") or naam == ".DS_Store":
        return "WEG"
    if delen[0] == "trends-v2b" and (naam == ".werkplek-sessies" or any(d.startswith(".lock-") or ".dood." in d for d in delen[1:])):
        return "WEG"  # ook in artikelen/<slug>/: elk artikel heeft eigen sessies en sloten
    if delen[0] in MAKERS:
        return "DATA" if len(delen) >= 3 and delen[1] == "uit" else "NIET"  # makercode hoort niet bij de werkplek
    if delen[0] != "trends-v2b":
        return "NIET"
    if len(delen) >= 3 and delen[1] in STAATMAPPEN:
        return "DATA"
    if rel in man:
        return "CODE"
    stam = naam.split(".voor-")[0] if ".voor-" in naam else naam
    if stam.endswith(CODE_EXT):
        return "CODE"
    return "DATA"


def loop(wortel: Path):
    """Alle gewone bestanden onder trends-v2b en <maker>/uit (relatief pad). Symlinks zijn ROOD: de werkplek heeft er geen (17:0x)."""
    for top in ("trends-v2b", *(f"{m}/uit" for m in MAKERS)):
        t = wortel / top
        if not t.exists():
            continue
        for d, mappen, bestanden in os.walk(t):
            mappen.sort()
            for b in sorted(bestanden + [m for m in mappen if os.path.islink(os.path.join(d, m))]):
                p = Path(d) / b
                rel = p.relative_to(wortel).as_posix()
                if p.is_symlink():
                    raise SystemExit(f"ROOD symlink in de bron: {rel}")
                if p.is_file():
                    yield rel, p


def kopieer(bron: Path, doel: Path):
    doel.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":  # APFS-kloon: geen extra ruimte, bron blijft onaangeroerd
        subprocess.run(["cp", "-c", "-p", str(bron), str(doel)], check=True)
    else:
        shutil.copy2(bron, doel)


def splits(a) -> int:
    wortel, uit = Path(a.bron).resolve(), Path(a.uit)
    man = manifest(Path(a.manifest))
    if uit.exists() and any(uit.iterdir()):
        print(f"ROOD {uit} bestaat al en is niet leeg (nooit overschrijven)")
        return 1
    voor = {rel: (p.stat().st_size, p.stat().st_mtime_ns) for rel, p in loop(wortel)}
    code, data, weg, fout = {}, {}, [], []
    for rel, p in loop(wortel):
        s = soort(rel, man)
        if s == "CODE":
            code[rel] = sha(p)
        elif s == "DATA":
            data[rel] = sha(p)
        elif s == "WEG":
            weg.append(rel)
    for rel, s in man.items():
        if rel not in code:
            fout.append(f"manifestbestand ontbreekt live: {rel}")
        elif code[rel] != s:
            fout.append(f"live wijkt af van manifest {STAND}: {rel} {code[rel][:12]} (verwacht {s[:12]})")
    for k in KERN:
        if k not in data:
            fout.append(f"kernbestand van de staat ontbreekt: {k}")
    if fout:
        for f in fout:
            print("ROOD", f)
        return 1
    print(f"MANIFEST {STAND}: 73/73 gelijk aan live" if len(man) == 73 else f"MANIFEST {STAND}: {len(man)}/{len(man)} gelijk aan live")
    if not a.echt:
        print(f"DROOG: CODE {len(code)} bestanden, DATA {len(data)} bestanden ({sum((wortel / r).stat().st_size for r in data)} bytes),"
              f" WEG {len(weg)}; niets gekopieerd (--echt om te kopiëren naar {uit}/code en {uit}/data)")
        return 0
    uit.mkdir(parents=True, exist_ok=True)
    for lijst, deel in ((code, "code"), (data, "data")):
        for rel in lijst:
            kopieer(wortel / rel, uit / deel / rel)
    na = {rel: (p.stat().st_size, p.stat().st_mtime_ns) for rel, p in loop(wortel)}
    veranderd = sorted(r for r in set(voor) | set(na) if voor.get(r) != na.get(r) and soort(r, man) != "WEG")
    if veranderd:
        print(f"ROOD de bron veranderde tijdens het kopiëren ({len(veranderd)}: {', '.join(veranderd[:5])}); stop eerst de schrijvers")
        return 1
    for lijst, deel in ((code, "code"), (data, "data")):
        for rel, s in lijst.items():
            if sha(uit / deel / rel) != s:
                print(f"ROOD kopie wijkt af: {deel}/{rel}")
                return 1
    schrijf_lijst(uit / "CODE.sha256", code)
    schrijf_lijst(uit / "DATA.sha256", data)
    (uit / "WEG.lijst").write_text("".join(f"{r}\n" for r in sorted(weg)), encoding="utf-8")
    (uit / "INDELING.txt").write_text(
        f"stand {STAND} gesplitst {time.strftime('%Y-%m-%d %H:%M:%S')} uit {wortel}\n"
        f"CODE {len(code)} bestanden -> /srv/studio/code/werkplek-{STAND}\n"
        f"DATA {len(data)} bestanden, {sum((uit / 'data' / r).stat().st_size for r in data)} bytes -> /srv/studio/data/werkplek/boven\n"
        f"WEG {len(weg)} bestanden (niet verhuisd)\n", encoding="utf-8")
    print(f"SPLITS KLAAR: CODE {len(code)} -> {uit}/code, DATA {len(data)} -> {uit}/data, WEG {len(weg)}; lijsten CODE.sha256 en DATA.sha256")
    return 0


def inhoud(map_: Path) -> dict:
    uit = {}
    for d, mappen, bestanden in os.walk(map_):
        for b in bestanden + [m for m in mappen if os.path.islink(os.path.join(d, m))]:
            p = Path(d) / b
            uit[p.relative_to(map_).as_posix()] = p
    return uit


def controleer(a) -> int:
    man = manifest(Path(a.manifest))
    code_lijst = lees_lijst(Path(a.lijsten) / "CODE.sha256")
    data_lijst = lees_lijst(Path(a.lijsten) / "DATA.sha256")
    fout = []
    # de lijsten zelf: indeling klopt met de regels en het manifest zit volledig in CODE
    for rel in code_lijst:
        if soort(rel, man) != "CODE":
            fout.append(f"CODE.sha256 bevat {rel} ({soort(rel, man)})")
    for rel in data_lijst:
        if soort(rel, man) != "DATA":
            fout.append(f"DATA.sha256 bevat {rel} ({soort(rel, man)})")
    for rel in set(code_lijst) & set(data_lijst):
        fout.append(f"in CODE en DATA: {rel}")
    code = inhoud(Path(a.code))
    for rel, p in code.items():
        if p.is_symlink() or not p.is_file():
            fout.append(f"code: geen gewoon bestand: {rel}")
    goed = 0
    for rel, s in man.items():
        if rel not in code:
            fout.append(f"code: manifestbestand ontbreekt: {rel}")
        elif sha(code[rel]) != s:
            fout.append(f"code: wijkt af van manifest {STAND}: {rel}")
        else:
            goed += 1
    for rel in sorted(set(code) - set(code_lijst)):
        fout.append(f"code: bestand te veel: {rel}")
    for rel, s in code_lijst.items():
        if rel not in code:
            fout.append(f"code: ontbreekt: {rel}")
        elif rel not in man and sha(code[rel]) != s:
            fout.append(f"code: wijkt af van CODE.sha256: {rel}")
    data = inhoud(Path(a.data))
    for rel, p in data.items():
        if p.is_symlink():
            fout.append(f"data: symlink: {rel}")
        elif p.is_file() and soort(rel, man) == "CODE":
            fout.append(f"data: code in de datamap: {rel}")
        elif p.is_file() and rel in man:
            fout.append(f"data: manifestbestand in de datamap: {rel}")
    for k in KERN:
        if k not in data:
            fout.append(f"data: kernbestand ontbreekt: {k}")
    if not a.data_bestaand:
        for rel in sorted(set(data) - set(data_lijst)):
            if soort(rel, man) != "WEG":
                fout.append(f"data: bestand te veel: {rel}")
        for rel, s in data_lijst.items():
            if rel not in data:
                fout.append(f"data: ontbreekt: {rel}")
            elif sha(data[rel]) != s:
                fout.append(f"data: wijkt af van DATA.sha256: {rel}")
    for f in fout[:40]:
        print("ROOD", f)
    if fout:
        print(f"CONTROLE ROOD: {len(fout)} afwijking(en)")
        return 1
    print(f"MANIFEST {STAND}: {goed}/{len(man)} sha256 gelijk in {a.code}")
    print(f"CODE: {len(code)} bestanden = CODE.sha256 ({len(code_lijst)}); DATA: {len(data)} bestanden"
          + (" (vorm: geen code, kern aanwezig)" if a.data_bestaand else f" = DATA.sha256 ({len(data_lijst)})"))
    print("CONTROLE GROEN")
    return 0


def map_lijst(map_: Path) -> dict:
    return {rel: sha(p) for rel, p in inhoud(map_).items()  # sessies en sloten (WEG) gaan niet mee terug
            if p.is_file() and not p.is_symlink() and soort(rel, {}) != "WEG"}


def lijst(a) -> int:
    if not Path(a.map).is_dir():
        print(f"ROOD map ontbreekt: {a.map}")
        return 1
    schrijf_lijst(Path(a.uit), map_lijst(Path(a.map)), slot=True)
    print(f"LIJST {a.uit}: {len(lees_lijst(Path(a.uit)))} bestanden")
    return 0


def mac_seo_inbox(rij: Path) -> Path:
    """De SEO-inbox van de Mac-werkplek, zoals werkplek_server.py hem bepaalt: SEO_INBOX= in trends-v2b/werkplek-code.conf, anders de
    standaard ~/Developer/blog-seo-geo/berichten."""
    conf = rij / "trends-v2b" / "werkplek-code.conf"
    waarden = [r.strip()[10:].strip() for r in conf.read_text(encoding="utf-8").splitlines() if r.strip().startswith("SEO_INBOX=")]
    return Path(waarden[0]) if waarden else Path.home() / "Developer" / "blog-seo-geo" / "berichten"


def toets_teruglevering(map_: Path, lijst_pad: Path, wat: str):
    """Volledigheid van een teruglevering: lijst met slotregel, elk bestand aanwezig met de juiste sha, geen bestand te veel."""
    if not map_.is_dir():
        return {}, [f"{wat}: teruggekomen map ontbreekt: {map_}"]
    lijst_, fout = lees_terug(lijst_pad)
    if fout:
        return {}, [f"{wat}: {f}" for f in fout]
    aanwezig = map_lijst(map_)
    fout += [f"{wat}: symlink in de teruggekomen map: {r}" for r, p in inhoud(map_).items() if p.is_symlink()]
    fout += [f"{wat}: teruggekomen bestand ontbreekt: {r}" for r in sorted(set(lijst_) - set(aanwezig))]
    fout += [f"{wat}: teruggekomen bestand staat niet in de lijst (afgekorte lijst?): {r}" for r in sorted(set(aanwezig) - set(lijst_))]
    fout += [f"{wat}: teruggekomen bestand wijkt af van de lijst: {r}" for r in sorted(set(lijst_) & set(aanwezig)) if aanwezig[r] != lijst_[r]]
    return lijst_, fout


def terug(a) -> int:
    """Teruggekomen data (DATA-TERUG.sha256 + map) terug in de rij-artikelen-boom, en de SEO-berichten (SEO-TERUG.sha256 + map) in de
    Mac-inbox. Code blijft zoals hij op de Mac staat. Eerst alle controles; bij één ROOD wordt niets verplaatst of gekopieerd."""
    man = manifest(Path(a.manifest))
    rij, data = Path(a.rij).resolve(), Path(a.data)
    fout = []
    if not (data / "trends-v2b").is_dir():
        fout.append(f"teruggekomen datamap heeft geen trends-v2b/: {data}")
    terug_lijst, f = toets_teruglevering(data, Path(a.lijst), "data")
    fout += f
    if not f and not terug_lijst:
        fout.append("teruggekomen datalijst is leeg")
    fout += [f"teruggekomen lijst bevat {r} ({soort(r, man)})" for r in terug_lijst if soort(r, man) != "DATA"]
    fout += [f"kernbestand ontbreekt in de teruglevering: {k}" for k in KERN if not f and k not in terug_lijst]
    inbox = Path(a.seo_inbox) if a.seo_inbox else mac_seo_inbox(rij)
    seo_lijst, f = toets_teruglevering(Path(a.seo_data), Path(a.seo_lijst), "seo")
    fout += f
    if not inbox.is_dir():
        fout.append(f"SEO-inbox op de Mac ontbreekt: {inbox}")
    fout += [f"seo: geen los bericht (inbox is plat): {n}" for n in seo_lijst if "/" in n or n in (".", "..")]
    seo_nieuw, seo_al = [], []
    for n, s in sorted(seo_lijst.items()):
        doel = inbox / n
        if not doel.exists():
            seo_nieuw.append(n)
        elif doel.is_file() and not doel.is_symlink() and sha(doel) == s:
            seo_al.append(n)
        else:
            fout.append(f"seo: bericht bestaat al in {inbox} met andere inhoud (nooit overschrijven): {n}")
    if fout:
        for f in fout[:40]:
            print("ROOD", f)
        print(f"TERUG ROOD: {len(fout)} afwijking(en); niets verplaatst of gekopieerd")
        return 1
    nu = {rel: p for rel, p in loop(rij) if soort(rel, man) == "DATA"}
    opzij = rij / f"opzij-terugval-{time.strftime('%Y%m%d-%H%M%S')}"
    weg_nu = sorted(set(nu) - set(terug_lijst))
    anders = sorted(r for r in terug_lijst if r not in nu or sha(nu[r]) != terug_lijst[r])
    print(f"TERUG {'ECHT' if a.echt else 'DROOG'}: {len(terug_lijst)} databestanden terug, {len(anders)} nieuw of gewijzigd,"
          f" {len(weg_nu)} alleen op de Mac (gaan opzij naar {opzij})")
    print(f"SEO {'ECHT' if a.echt else 'DROOG'}: {len(seo_lijst)} berichten van de AX42, {len(seo_nieuw)} nieuw in {inbox},"
          f" {len(seo_al)} al gelijk aanwezig; bestaande Mac-berichten blijven staan")
    if not a.echt:
        return 0
    inbox_voor = {n: sha(p) for n, p in inhoud(inbox).items() if p.is_file()}
    for r in sorted(set(anders) | set(weg_nu)):
        if r in nu:
            (opzij / r).parent.mkdir(parents=True, exist_ok=True)
            os.replace(nu[r], opzij / r)
    for r in anders:
        kopieer(data / r, rij / r)
    na = {rel: p for rel, p in loop(rij) if soort(rel, man) == "DATA"}
    verschil = sorted(r for r in set(na) | set(terug_lijst) if r not in na or r not in terug_lijst or sha(na[r]) != terug_lijst[r])
    if verschil:
        print(f"ROOD na terugzetten wijkt de Mac-data af: {', '.join(verschil[:5])}")
        return 1
    for n in seo_nieuw:
        if (inbox / n).exists():  # intussen ontstaan: niet overschrijven
            print(f"ROOD seo: bericht ontstond tijdens het terugzetten in {inbox}: {n}")
            return 1
        kopieer(Path(a.seo_data) / n, inbox / n)
    inbox_na = {n: sha(p) for n, p in inhoud(inbox).items() if p.is_file()}
    seo_fout = [n for n, s in seo_lijst.items() if inbox_na.get(n) != s] + [n for n, s in inbox_voor.items() if inbox_na.get(n) != s]
    if seo_fout:
        print(f"ROOD na terugzetten wijkt de SEO-inbox af: {', '.join(seo_fout[:5])}")
        return 1
    print(f"TERUG KLAAR: Mac-data = DATA-TERUG.sha256 ({len(na)} bestanden); vorige versies in {opzij}")
    print(f"SEO KLAAR: {len(seo_nieuw)} bericht(en) van de AX42 in {inbox}; {len(inbox_voor)} bestaande Mac-bestanden ongewijzigd")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="actie", required=True)
    s = sub.add_parser("splits")
    s.add_argument("--bron", required=True, help="rij-artikelen-wortel (bevat trends-v2b en <maker>/uit)")
    s.add_argument("--manifest", required=True)
    s.add_argument("--uit", required=True)
    s.add_argument("--echt", action="store_true")
    c = sub.add_parser("controleer")
    c.add_argument("--code", required=True, help="map met trends-v2b/ (de codelaag)")
    c.add_argument("--data", required=True, help="map met trends-v2b/ en <maker>/uit (de datalaag)")
    c.add_argument("--lijsten", required=True, help="map met CODE.sha256 en DATA.sha256")
    c.add_argument("--manifest", required=True)
    c.add_argument("--data-bestaand", action="store_true", help="data van een draaiende werkplek: alleen de vorm toetsen")
    l_ = sub.add_parser("lijst")
    l_.add_argument("--map", required=True)
    l_.add_argument("--uit", required=True)
    t = sub.add_parser("terug")
    t.add_argument("--rij", required=True, help="rij-artikelen-wortel op de Mac")
    t.add_argument("--data", required=True, help="teruggekomen datamap (inhoud van /srv/studio/data/werkplek/boven)")
    t.add_argument("--lijst", required=True, help="DATA-TERUG.sha256")
    t.add_argument("--seo-data", required=True, help="teruggekomen SEO-inbox (inhoud van /srv/studio/data/werkplek/seo-inbox)")
    t.add_argument("--seo-lijst", required=True, help="SEO-TERUG.sha256")
    t.add_argument("--seo-inbox", help="SEO-inbox op de Mac; zonder: SEO_INBOX uit werkplek-code.conf, anders ~/Developer/blog-seo-geo/berichten")
    t.add_argument("--manifest", required=True)
    t.add_argument("--echt", action="store_true")
    a = ap.parse_args(argv)
    return {"splits": splits, "controleer": controleer, "lijst": lijst, "terug": terug}[a.actie](a)


if __name__ == "__main__":
    sys.exit(main())
