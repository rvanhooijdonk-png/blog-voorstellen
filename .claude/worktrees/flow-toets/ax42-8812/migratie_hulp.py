#!/usr/bin/env python3
"""migratie_hulp.py (ax42-8812): de werkplekdata verliesvrij inpakken, uitpakken en vergelijken; aangeroepen door
migratie-longread-nl.sh en terugval-ax42-8812.sh. Alleen Python-standaardbibliotheek (macOS python3 3.9 en de AX42 gelijk).

  lijst <wortel> <uit> [--delen d ...]     gesorteerde lijst; de bron wordt alleen gelezen
      F <sha256> <bytes> <modus> <pad> | L <pad> -> <doel> | D <pad> <modus> | ONTBREEKT <deel>   (paden relatief t.o.v. <wortel>)
  pak <wortel> <lijst> <archief>           tar met precies de lijst; elk bestand wordt bij het inpakken opnieuw gehasht
  uitpak <archief> <doel>                  alleen in een niet-bestaande of lege map; geen absolute paden, '..' of links naar buiten
  vergelijk <lijst-a> <lijst-b>            GELIJK (exit 0) of VERSCHIL met de afwijkende regels (exit 1)
  verwijzingen <wortel> <lijst> <uit>      kernbestanden van longread-nl en verwijzingen naar media/makeruitvoer, opgezocht in de lijst
Exit 0 = groen, 1 = rood, 2 = verkeerd gebruik.
"""
import argparse
import hashlib
import io
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

DELEN = ("trends-v2b", "social-linkedin/uit", "infographic/uit", "keynote-dias/uit", "explainer/uit", "ebook/uit", "video/uit")
# Waar longread-nl uit bestaat (werkplek_server.py: _v3_artikelmedium leest werkplek-keten.json + werkplek-stand.json + v5_writer.json;
# er is geen uitingen/longread-nl.json) plus taken, kostenregister, sessies en media (Astra-checklist 'Data en media van longread-nl').
KERN = ("werkplek-keten.json", "werkplek-stand.json", "v5_writer.json", "werkplek-taken.jsonl", "werkplek-kosten.json",
        ".werkplek-sessies", "werkplek-media", "uitingen")
# Dezelfde patronen als SRC_RE en UIT_SRC_RE in werkplek_server.py
SRC_RE = re.compile(r"(werkplek-media|topbeeld/ref|topbeeld/schetsen|a2-fotos)/[A-Za-z0-9_./-]+\.(jpe?g|png|webp)")
UIT_SRC_RE = re.compile(r"/uit/(social-linkedin|infographic|explainer|ebook|keynote-dias|video)/[A-Za-z0-9_][A-Za-z0-9_./-]*\.(mp4|png|pdf|jpg|svg|srt|epub)")


def fout(tekst, code=1):
    print(f"ROOD {tekst}", flush=True)
    sys.exit(code)


def sha_bestand(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def maak_lijst(wortel, delen):
    wortel = Path(wortel)
    regels = []
    for deel in delen:
        start = wortel / deel
        if not os.path.lexists(start):
            regels.append(f"ONTBREEKT {deel}")
            continue
        for d, mappen, bestanden in os.walk(start, followlinks=False):
            mappen.sort()
            rel_d = os.path.relpath(d, wortel)
            regels.append(f"D {rel_d} {stat.S_IMODE(os.lstat(d).st_mode):o}")
            for naam in sorted(mappen + bestanden):
                p = os.path.join(d, naam)
                rel = os.path.relpath(p, wortel)
                st = os.lstat(p)
                if any(c in rel for c in "\n\r") or " -> " in rel:
                    fout(f"pad met regeleinde of ' -> ' is niet eenduidig te lijsten: {rel[:120]!r}")
                if stat.S_ISLNK(st.st_mode):
                    regels.append(f"L {rel} -> {os.readlink(p)}")
                elif stat.S_ISREG(st.st_mode):
                    regels.append(f"F {sha_bestand(p)} {st.st_size} {stat.S_IMODE(st.st_mode):o} {rel}")
                elif not stat.S_ISDIR(st.st_mode):
                    fout(f"onbekend bestandstype (geen bestand, map of link): {rel}")
    return sorted(regels)


def lees_lijst(p):
    return [r for r in Path(p).read_text(encoding="utf-8").splitlines() if r]


def schrijf(p, regels):
    p = Path(p)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("".join(r + "\n" for r in regels), encoding="utf-8")
    os.replace(tmp, p)


def cmd_lijst(a):
    regels = maak_lijst(a.wortel, a.delen)
    schrijf(a.uit, regels)
    f = [r for r in regels if r.startswith("F ")]
    print(f"lijst {a.uit}: {len(f)} bestanden ({sum(int(r.split()[2]) for r in f)} bytes), "
          f"{sum(r.startswith('L ') for r in regels)} symlinks, {sum(r.startswith('D ') for r in regels)} mappen, "
          f"{sum(r.startswith('ONTBREEKT ') for r in regels)} delen ontbreken in de bron"
          + "".join(f"\n  {r}" for r in regels if r.startswith(("L ", "ONTBREEKT "))))


def cmd_pak(a):
    wortel = Path(a.wortel)
    regels = lees_lijst(a.lijst)
    oud = os.umask(0o077)  # het archief bevat sessies: alleen de eigenaar mag het lezen
    try:
        with tarfile.open(a.archief, "x", format=tarfile.PAX_FORMAT) as tar:
            for r in regels:
                soort = r.split(" ", 1)[0]
                if soort == "ONTBREEKT":
                    continue
                if soort == "D":
                    rel = r[2:].rsplit(" ", 1)[0]
                    tar.add(wortel / rel, arcname=rel, recursive=False)
                elif soort == "L":
                    rel = r[2:].split(" -> ", 1)[0]
                    tar.add(wortel / rel, arcname=rel, recursive=False)
                elif soort == "F":
                    _, sha, _grootte, _modus, rel = r.split(" ", 4)
                    p = wortel / rel
                    ti = tar.gettarinfo(str(p), arcname=rel)
                    with open(p, "rb") as f:
                        inhoud = f.read()
                    if hashlib.sha256(inhoud).hexdigest() != sha or len(inhoud) != ti.size:
                        fout(f"bron gewijzigd tijdens het inpakken: {rel} (stop eerst alle schrijvers)")
                    tar.addfile(ti, io.BytesIO(inhoud))
                else:
                    fout(f"onbekende lijstregel: {r[:120]}", 2)
    finally:
        os.umask(oud)
    print(f"pak {a.archief}: {sum(r.startswith('F ') for r in regels)} bestanden ingepakt en onderweg opnieuw gehasht; sha256 archief "
          f"{sha_bestand(a.archief)}")


def veilig(naam, doel):
    if naam.startswith("/") or ".." in Path(naam).parts or "\\" in naam or "\0" in naam:
        fout(f"onveilig pad in archief: {naam!r}")
    if not (doel / naam).resolve().is_relative_to(doel.resolve()):
        fout(f"pad buiten de doelmap: {naam!r}")


def cmd_uitpak(a):
    doel = Path(a.doel)
    if doel.exists() and any(doel.iterdir()):
        fout(f"doelmap {doel} bestaat en is niet leeg; verliesvrij betekent: nooit over bestaande data heen")
    doel.mkdir(parents=True, exist_ok=True)
    with tarfile.open(a.archief, "r") as tar:
        leden = tar.getmembers()
        for m in leden:
            veilig(m.name, doel)
            if m.issym():
                naar = os.path.normpath(os.path.join(os.path.dirname(m.name), m.linkname))
                if m.linkname.startswith("/") or naar == ".." or naar.startswith(".." + os.sep):
                    fout(f"symlink wijst buiten het archief: {m.name} -> {m.linkname}")
            elif not (m.isfile() or m.isdir()):
                fout(f"type niet toegestaan in archief: {m.name}")
        for m in leden:  # eigen uitpaklus: geen eigenaar uit het archief, modus en mtime wel
            p = doel / m.name
            if m.isdir():
                p.mkdir(parents=True, exist_ok=True)
            elif m.issym():
                os.symlink(m.linkname, p)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(m) as bron, open(p, "xb") as f:
                    for blok in iter(lambda: bron.read(1 << 20), b""):
                        f.write(blok)
                os.chmod(p, m.mode & 0o7777)
                os.utime(p, (m.mtime, m.mtime))
        for m in leden:  # mapmodi en -tijden pas na de inhoud
            if m.isdir():
                os.chmod(doel / m.name, m.mode & 0o7777)
                os.utime(doel / m.name, (m.mtime, m.mtime))
    print(f"uitpak {a.archief} -> {doel}: {len(leden)} leden")


def cmd_vergelijk(a):
    x, y = lees_lijst(a.a), lees_lijst(a.b)
    if x == y:
        print(f"GELIJK {len(x)} regels ({sum(r.startswith('F ') for r in x)} bestanden): {a.a} = {a.b}")
        return
    sx, sy = set(x), set(y)
    print(f"VERSCHIL {a.a} ({len(x)} regels) en {a.b} ({len(y)} regels)")
    for r in sorted(sx - sy)[:40]:
        print(f"  alleen in a: {r}")
    for r in sorted(sy - sx)[:40]:
        print(f"  alleen in b: {r}")
    sys.exit(1)


def cmd_verwijzingen(a):
    regels = lees_lijst(a.lijst)
    paden = {r.split(" ", 4)[4] for r in regels if r.startswith("F ")} | {r[2:].rsplit(" ", 1)[0] for r in regels if r.startswith("D ")}
    uit, rood = [], []
    for k in KERN:
        aanwezig = f"trends-v2b/{k}" in paden
        uit.append(f"kern {k}: {'aanwezig' if aanwezig else 'ONTBREEKT'}")
        if not aanwezig:
            rood.append(k)
    wortel = Path(a.wortel) / "trends-v2b"
    bronnen = sorted([p for p in ("werkplek-keten.json", "werkplek-stand.json", "v5_writer.json") if (wortel / p).is_file()]
                     + [f"uitingen/{p.name}" for p in sorted((wortel / "uitingen").glob("*.json"))])
    gevonden = {}
    for b in bronnen:
        tekst = (wortel / b).read_text(encoding="utf-8", errors="replace")
        for m in SRC_RE.finditer(tekst):
            gevonden.setdefault(f"trends-v2b/{m.group(0)}", set()).add(b)
        for m in UIT_SRC_RE.finditer(tekst):
            maker, rest = m.group(0)[len("/uit/"):].split("/", 1)
            gevonden.setdefault(f"{maker}/uit/{rest}", set()).add(b)
    ontbreekt = sorted(p for p in gevonden if p not in paden)
    uit.append(f"verwijzingen: {len(gevonden)} uniek uit {len(bronnen)} bestanden; in de lijst {len(gevonden) - len(ontbreekt)}, "
               f"niet in de lijst {len(ontbreekt)}")
    uit += [f"  niet in de lijst: {p} (genoemd in {', '.join(sorted(gevonden[p]))})" for p in ontbreekt]
    schrijf(a.uit, uit)
    print("\n".join(uit))
    if rood:
        fout(f"kernbestanden van longread-nl ontbreken: {' '.join(rood)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lijst"); p.add_argument("wortel"); p.add_argument("uit"); p.add_argument("--delen", nargs="+", default=list(DELEN))
    p = sub.add_parser("pak"); p.add_argument("wortel"); p.add_argument("lijst"); p.add_argument("archief")
    p = sub.add_parser("uitpak"); p.add_argument("archief"); p.add_argument("doel")
    p = sub.add_parser("vergelijk"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("verwijzingen"); p.add_argument("wortel"); p.add_argument("lijst"); p.add_argument("uit")
    a = ap.parse_args()
    {"lijst": cmd_lijst, "pak": cmd_pak, "uitpak": cmd_uitpak, "vergelijk": cmd_vergelijk, "verwijzingen": cmd_verwijzingen}[a.cmd](a)


if __name__ == "__main__":
    main()
