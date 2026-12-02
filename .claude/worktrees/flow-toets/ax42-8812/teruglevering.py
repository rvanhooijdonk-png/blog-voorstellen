#!/usr/bin/env python3
"""teruglevering.py (ax42-gedeeld): één controle voor elke teruglevering (een map plus een sha256-lijst). Alleen standaardbibliotheek.

Gebruikt door ax42-8812 (indeling.py), ax42-8830 (indeling-8830.py, terugzet-ax42-8830.py) en ax42-toezicht (toezicht-plaats.py).
Elk pakket draagt een byte-gelijke kopie van dit bestand (het pakket gaat los naar de AX42); proef_teruglevering.py toetst dat.

  controleer(datamap, lijst, minimaal=1, ...) -> Uitslag(lijst, soort, fouten); GROEN alleen als fouten leeg is.

FOUT (nooit GROEN op leeg):
  - de datamap ontbreekt, is geen map of is een symlink;
  - de lijst ontbreekt, is geen gewoon bestand (ook /dev/null), is leeg, of (als dict) is None of leeg zonder slotregel;
  - de lijst heeft een ongeldige of dubbele regel, of (met slot=) geen of geen kloppende slotregel (afgekort of gewijzigd);
  - de lijst past niet bij de map: een bestand ontbreekt, is een symlink, heeft een andere sha256, of staat er extra (tenzij extra_mag);
  - een verplicht bestand staat niet in de lijst;
  - minder dan 'minimaal' bruikbare bestanden. Onbruikbaar zijn standaard verborgen paden (.DS_Store, .werkplek-sessies, .lock-*),
    __pycache__ en *.pyc. minimaal=0 mag alleen met een slotregel: dan staat '0 bestanden' expliciet in de lijst (heenweg).

Slotregel: '# slot[ <soort>]: <n> bestanden, inhoud-sha256 <sha256 van alle regels erboven>' (8812: zonder soort; 8830: DATA of
DATA-TERUG). slot=None leest het shasum-formaat ('<sha>  <pad>' of '<sha> *<pad>') zonder slotregel (toezicht: SHA256SUMS).
Een dict als lijst ({pad: sha256 of None}) slaat het lezen over; None = alleen aanwezigheid toetsen (toezicht: terugzetmanifest).
"""
import hashlib
import os
import re
from collections import namedtuple
from pathlib import Path

REGEL = re.compile(r'^([0-9a-f]{64}) ([ *])(.+)$')
SLOT = re.compile(r'^# slot(?: ([A-Z][A-Z-]*))?: (\d+) bestanden, inhoud-sha256 ([0-9a-f]{64})$')


class Uitslag(namedtuple('Uitslag', 'lijst soort fouten')):
    @property
    def groen(self):
        return not self.fouten


def sha256(p) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    return h.hexdigest()


def standaard_onbruikbaar(rel: str) -> bool:
    delen = rel.split('/')
    return any(d.startswith('.') or d in ('__pycache__', '.pytest_cache') for d in delen) or rel.endswith('.pyc')


def slot_regel(soort: str, romp: str) -> str:
    n = sum(1 for r in romp.splitlines() if r.strip())
    return f"# slot{' ' + soort if soort else ''}: {n} bestanden, inhoud-sha256 {hashlib.sha256(romp.encode()).hexdigest()}\n"


def lees_lijst(p, slot=None):
    """(lijst, soort, fouten). slot: None = geen slotregel (shasum-formaat); anders een reeks toegestane soorten ('' = zonder soort)."""
    p = Path(p)
    if not p.is_file():
        return {}, None, [f'lijst ontbreekt of is geen gewoon bestand: {p}']
    try:
        tekst = p.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as e:
        return {}, None, [f'lijst niet leesbaar: {p} ({e})']
    if not tekst.strip():
        return {}, None, [f'lijst is leeg: {p}']
    regels = tekst.splitlines(keepends=True)
    while regels and not regels[-1].strip():
        regels.pop()
    soort = None
    if slot is not None:
        m = SLOT.match(regels[-1].rstrip('\n'))
        if not m:
            return {}, None, [f'lijst zonder slotregel (leeg, afgekort of niet door het pakket gemaakt): {p}']
        soort = m.group(1) or ''
        romp = ''.join(regels[:-1])
        if soort not in slot or regels[-1].rstrip('\n') != slot_regel(soort, romp).rstrip('\n'):
            return {}, None, [f'slotregel klopt niet met de lijst (afgekort of gewijzigd): {p}']
        regels = regels[:-1]
    lijst, fouten = {}, []
    for n, regel in enumerate(regels, 1):
        regel = regel.rstrip('\n')
        if not regel.strip():
            continue
        m = REGEL.match(regel)
        naam = m.group(3) if m else ''
        if not m or (m.group(2) == '*' and slot is not None) or naam.startswith('/') or '..' in naam.split('/') or naam.startswith('#'):
            fouten.append(f'lijst {p.name} regel {n} ongeldig: {regel[:80]!r}')
        elif naam in lijst:
            fouten.append(f'lijst {p.name}: dubbel {naam}')
        else:
            lijst[naam] = m.group(1)
    return (lijst, soort, fouten) if not fouten else ({}, soort, fouten)


def inhoud(map_: Path, negeer=None) -> dict:
    """Alle bestanden en symlinks onder map_ (relatief pad -> Path), zonder wat negeer(rel) uitsluit."""
    uit = {}
    for d, mappen, bestanden in os.walk(map_):
        mappen.sort()
        for b in bestanden + [m for m in mappen if os.path.islink(os.path.join(d, m))]:
            q = Path(d) / b
            rel = q.relative_to(map_).as_posix()
            if not (negeer and negeer(rel)):
                uit[rel] = q
    return uit


def controleer(datamap, lijst, minimaal=1, *, slot=None, negeer=None, onbruikbaar=standaard_onbruikbaar, extra_mag=False,
               verplicht=()) -> Uitslag:
    """Toets een teruglevering. minimaal mag een getal zijn of een dict per slotsoort (bv. {'DATA': 0, 'DATA-TERUG': 1})."""
    datamap = Path(datamap)
    if not datamap.is_dir() or datamap.is_symlink():
        return Uitslag({}, None, [f'datamap ontbreekt of is geen map: {datamap}'])
    if isinstance(lijst, dict):
        lijst_, soort, fouten = dict(lijst), None, []
        if not lijst_:
            fouten.append('lijst is leeg (0 regels)')
    elif lijst is None:
        return Uitslag({}, None, ['lijst ontbreekt'])
    else:
        lijst_, soort, fouten = lees_lijst(lijst, slot)
    if fouten:
        return Uitslag({}, soort, fouten)
    m = minimaal.get(soort, 1) if isinstance(minimaal, dict) else minimaal
    if m < 1 and soort is None:
        m = 1                       # zonder slotregel is 0 bestanden nooit expliciet bedoeld: nooit GROEN op leeg
    fouten += [f'niet gedekt door de lijst: {n}' for n in sorted(set(verplicht) - set(lijst_))]
    # Symlinks zijn verboden in de volledige teruglevering, ook in WEG-paden.
    volledig = inhoud(datamap)
    fouten += [f'symlink: {n}' for n, q in sorted(volledig.items()) if q.is_symlink()]
    if extra_mag:
        aanwezig = {n: datamap / n for n in lijst_ if (datamap / n).is_file() or (datamap / n).is_symlink()}
    else:
        aanwezig = {n: q for n, q in volledig.items() if not (negeer and negeer(n))}
        fouten += [f'extra bestand (niet in de lijst): {n}' for n in sorted(set(aanwezig) - set(lijst_))]
    goed = []
    for n in sorted(lijst_):
        q = aanwezig.get(n)
        if q is None:
            fouten.append(f'ontbreekt: {n}')
        elif q.is_symlink():
            pass  # hierboven al afgekeurd; nooit als goed bestand meetellen
        elif not q.is_file():
            fouten.append(f'geen gewoon bestand: {n}')
        elif lijst_[n] is not None and sha256(q) != lijst_[n]:
            fouten.append(f'wijkt af van de lijst, sha256 klopt niet: {n}')
        else:
            goed.append(n)
    bruikbaar = [n for n in goed if not (onbruikbaar and onbruikbaar(n))]
    if len(bruikbaar) < m:
        fouten.append(f'lege teruglevering: {len(bruikbaar)} bruikbare bestanden (minimaal {m}) in {datamap}')
    return Uitslag(lijst_, soort, fouten)
