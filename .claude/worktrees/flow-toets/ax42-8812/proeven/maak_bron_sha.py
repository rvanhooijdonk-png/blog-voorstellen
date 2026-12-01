#!/usr/bin/env python3
"""maak_bron_sha.py (ax42-8812): schrijft BRON-SHA256SUMS (sha256 per pakketbestand) na de laatste wijziging; installeer-ax42-8812.sh
toetst er in stap 1 tegen. Gebruik: python3 -I proeven/maak_bron_sha.py [--controleer]  (--controleer: alleen vergelijken, exit 1 bij verschil)."""
import hashlib
import sys
from pathlib import Path

PAKKET = Path(__file__).resolve().parent.parent
BESTANDEN = ("server/werkplek_server.py", "werkplek-8812.service", "werkplek-8812.env.voorbeeld", "installeer-ax42-8812.sh",
             "migratie-longread-nl.sh", "migratie_hulp.py", "terugval-ax42-8812.sh")


def inhoud():
    return "".join(f"{hashlib.sha256((PAKKET / f).read_bytes()).hexdigest()}  {f}\n" for f in BESTANDEN)


if __name__ == "__main__":
    doel = PAKKET / "BRON-SHA256SUMS"
    if sys.argv[1:] == ["--controleer"]:
        gelijk = doel.is_file() and doel.read_text() == inhoud()
        print("BRON-SHA256SUMS " + ("klopt" if gelijk else "wijkt af of ontbreekt"))
        sys.exit(0 if gelijk else 1)
    doel.write_text(inhoud())
    print(doel.read_text(), end="")
