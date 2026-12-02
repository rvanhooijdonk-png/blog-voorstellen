#!/usr/bin/env python3
"""indeling-8830.py (ax42-8830): de artikelstudio 8830 splitsen in CODE en DATA, met een sha256 per bestand. Alleen standaardbibliotheek.

  python3 -I indeling-8830.py splits --bron <artikelstudio-fase1> --uit <map> [--data-bron <staatmap>] [--manifest bron-<stand>/CODE.sha256] [--echt]
  python3 -I indeling-8830.py controleer [--code <map> --lijst <CODE.sha256>] [--data <map> --data-lijst <DATA.sha256>]
  python3 -I indeling-8830.py datalijst --data <map> --uit <DATA-TERUG.sha256> [--echt]

splits (Mac, leest de bron alleen):
  - CODE = de vaste lijst hieronder (CODE_REGELS): server.py, import.py, studio/*.py (zonder de proefsleutel jwt_testsleutel.py),
    web/*.html|js|css, topicgen/{topics.py,topics.zsh,gemini_zoek.py,LEESMIJ.txt} en de opgenomen runs topicgen/runs-fix1/**.
    Niet: proeven/, tests/, bewijs/, herkomst/, rapporten, diffs, topics.origineel.py, __pycache__, verborgen mappen.
  - DATA = optioneel een bestaande staatmap (--data-bron), bv. een startstaat die import.py op de Mac maakte. Zonder: geen data
    (de studio begint op de AX42 leeg). In DATA mag geen code staan (.py .js .css .html .sh .zsh): dan ROOD.
  - <uit>/code/, <uit>/data/, <uit>/CODE.sha256, <uit>/DATA.sha256 en <uit>/pakket/ (dit pakket, volgens PAKKET.sha256).
  - stand = de eerste 8 tekens van sha256(CODE.sha256). Met --manifest: de live bron moet daar precies gelijk aan zijn.
  - Elk gekopieerd bestand wordt na het kopiëren opnieuw gehasht (sha lokaal én na kopie). <uit> mag nog niet bestaan
    (nooit overschrijven); er wordt eerst in <uit>.tmp-<pid> gebouwd en dan in één keer hernoemd (tmp + mv).
controleer (Mac of AX42): de map bevat precies de bestanden van de lijst, met dezelfde sha256 (geen extra, geen ontbrekende).
  fix1 (Astra NO_GO: lege teruglevering kreeg CONTROLE GROEN): --data moet een bestaande map zijn en --data-lijst moet eindigen op
  een kloppende slotregel ('# slot DATA: …' of '# slot DATA-TERUG: <n> bestanden, inhoud-sha256 <sha van alle regels erboven>').
  Een lege lijst (/dev/null), een lijst zonder slot of een afgekorte lijst is ROOD; een DATA-TERUG-lijst moet minstens 1 bestand
  hebben. Alleen de heenweg mag 0 bestanden hebben (de studio begint op de AX42 leeg), en dan staat dat expliciet in de slotregel.
datalijst (AX42, terugzetten): een DATA-TERUG.sha256 (met slotregel) van de staat, via tmp + mv; bestaat het doel al, dan eerst
  een reserve. Een ontbrekende of lege staat is ROOD (er wordt dan niets geschreven).
Standaard DROOG; --echt schrijft, en alleen buiten 04:00-08:30 (Europe/Amsterdam). Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.
"""
import argparse
import datetime
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
CODE_REGELS = (
    ('server.py', None), ('import.py', None),
    ('studio', '*.py'), ('web', '*.html'), ('web', '*.js'), ('web', '*.css'),
    ('topicgen/topics.py', None), ('topicgen/topics.zsh', None), ('topicgen/gemini_zoek.py', None), ('topicgen/LEESMIJ.txt', None),
    ('topicgen/runs-fix1', '**'),
)
NIET_IN_CODE = {'studio/jwt_testsleutel.py'}       # proefsleutels (alleen proeven, nooit productie)
WEG = {'__pycache__', '.DS_Store', '.pytest_cache'}
CODE_EXT = {'.py', '.js', '.mjs', '.cjs', '.css', '.html', '.sh', '.zsh'}
VENSTER = ((4, 0), (8, 30))                         # --echt geweigerd van 04:00 tot 08:30 (Europe/Amsterdam)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    return h.hexdigest()


def nu_amsterdam(klok=None):
    if klok:
        u, m = klok.split(':')
        return int(u), int(m)
    try:
        from zoneinfo import ZoneInfo
        t = datetime.datetime.now(ZoneInfo('Europe/Amsterdam'))
    except Exception:  # noqa: BLE001  geen tz-database: dan de lokale klok, en dat zeggen
        print('LET OP: geen tijdzonedatabase; lokale klok gebruikt voor het tijdvenster')
        t = datetime.datetime.now()
    return t.hour, t.minute


def venster_dicht(klok=None):
    """True als --echt nu NIET mag (04:00 <= t < 08:30)."""
    t = nu_amsterdam(klok)
    return VENSTER[0] <= t < VENSTER[1]


def verborgen_of_weg(rel: Path) -> bool:
    return any(d in WEG or d.startswith('.') for d in rel.parts)


def code_bestanden(bron: Path):
    uit = set()
    for pad, patroon in CODE_REGELS:
        p = bron / pad
        if patroon is None:
            if p.is_file():
                uit.add(Path(pad))
            else:
                raise SystemExit(f'ROOD codebestand ontbreekt in de bron: {pad}')
        else:
            for q in (p.rglob('*') if patroon == '**' else p.glob(patroon)):
                rel = q.relative_to(bron)
                if q.is_file() and not q.is_symlink() and not verborgen_of_weg(rel):
                    uit.add(rel)
    return sorted(r for r in uit if r.as_posix() not in NIET_IN_CODE)


def data_bestanden(bron: Path):
    uit = []
    for q in sorted(bron.rglob('*')):
        rel = q.relative_to(bron)
        if q.is_symlink():
            raise SystemExit(f'ROOD symlink in de data: {rel} (niet toegestaan)')
        if q.is_file() and not verborgen_of_weg(rel):
            uit.append(rel)
    return uit


def lijst_tekst(map_: Path, paden, soort: str = None) -> str:
    tekst = ''.join(f'{sha256(map_ / r)}  {r.as_posix()}\n' for r in paden)
    if soort:  # fix1: slotregel (aantal + inhoud-sha) zodat een lege, afgekorte of losse lijst niet als teruglevering doorgaat
        tekst += slot_regel(soort, tekst)
    return tekst


def slot_regel(soort: str, romp: str) -> str:
    n = sum(1 for r in romp.splitlines() if r.strip())
    return f'# slot {soort}: {n} bestanden, inhoud-sha256 {hashlib.sha256(romp.encode()).hexdigest()}\n'


def lees_slotlijst(p: Path):
    """Een DATA-lijst met slotregel; geeft (soort, lijst). ROOD (SystemExit) zonder kloppende slotregel."""
    if not p.is_file():
        raise SystemExit(f'ROOD {p}: lijst bestaat niet of is geen gewoon bestand')
    tekst = p.read_text(encoding='utf-8')
    regels = tekst.splitlines(keepends=True)
    while regels and not regels[-1].strip():
        regels.pop()
    if not regels or not regels[-1].startswith('# slot '):
        raise SystemExit(f'ROOD {p}: lijst zonder slotregel (leeg, afgekort of niet door indeling-8830.py gemaakt); niet bruikbaar')
    soort = regels[-1][len('# slot '):].partition(':')[0]
    romp = ''.join(regels[:-1])
    if soort not in ('DATA', 'DATA-TERUG') or regels[-1].rstrip('\n') != slot_regel(soort, romp).rstrip('\n'):
        raise SystemExit(f'ROOD {p}: slotregel klopt niet met de lijst (afgekort of gewijzigd); niet bruikbaar')
    if any(r.startswith('#') for r in regels[:-1]):
        raise SystemExit(f'ROOD {p}: meer dan één slotregel; niet bruikbaar')
    lijst = lees_lijst_tekst(romp, p.name)
    if soort == 'DATA-TERUG' and not lijst:
        raise SystemExit(f'ROOD {p}: lege teruglevering (0 bestanden); niet bruikbaar')
    return soort, lijst


def lees_lijst(p: Path) -> dict:
    return lees_lijst_tekst(p.read_text(encoding='utf-8'), p.name)


def lees_lijst_tekst(tekst: str, naam_lijst: str) -> dict:
    uit = {}
    for n, regel in enumerate(tekst.splitlines(), 1):
        if not regel.strip():
            continue
        h, sep, naam = regel.partition('  ')
        if not sep or len(h) != 64 or any(c not in '0123456789abcdef' for c in h) or naam.startswith('/') or '..' in naam.split('/'):
            raise SystemExit(f'ROOD {naam_lijst} regel {n} ongeldig: {regel[:80]!r}')
        uit[naam] = h
    return uit


def schrijf_atomisch(doel: Path, tekst: str):
    tmp = doel.with_name(f'.{doel.name}.tmp-{os.getpid()}')
    tmp.write_text(tekst, encoding='utf-8')
    os.replace(tmp, doel)


def kopieer(bron: Path, doel: Path):
    doel.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'darwin' and subprocess.run(['cp', '-c', str(bron), str(doel)], capture_output=True).returncode == 0:
        return
    shutil.copy2(bron, doel)


def controleer_map(map_: Path, lijst: dict, wat: str) -> list:
    """Vergelijk een map met een lijst: ontbrekend, extra en afwijkend. Geeft de bevindingen terug."""
    rood = []
    echt = {q.relative_to(map_).as_posix() for q in map_.rglob('*') if q.is_file() or q.is_symlink()}
    for naam in sorted(set(lijst) - echt):
        rood.append(f'{wat}: ontbreekt {naam}')
    for naam in sorted(echt - set(lijst)):
        rood.append(f'{wat}: extra bestand {naam}')
    for naam in sorted(set(lijst) & echt):
        q = map_ / naam
        if q.is_symlink():
            rood.append(f'{wat}: {naam} is een symlink')
        elif sha256(q) != lijst[naam]:
            rood.append(f'{wat}: sha256 wijkt af: {naam}')
    return rood


def pakket_bestanden() -> list:
    lijst = lees_lijst(HIER / 'PAKKET.sha256')
    rood = [r for r in controleer_map_deel(HIER, lijst)]
    if rood:
        raise SystemExit('ROOD pakket klopt niet met PAKKET.sha256: ' + '; '.join(rood[:5]))
    return sorted(lijst)


def controleer_map_deel(map_: Path, lijst: dict):
    for naam, h in lijst.items():
        q = map_ / naam
        if not q.is_file() or q.is_symlink():
            yield f'ontbreekt {naam}'
        elif sha256(q) != h:
            yield f'sha256 wijkt af: {naam}'


def splits(a) -> int:
    bron, uit = Path(a.bron).resolve(), Path(a.uit).expanduser().resolve()
    if not (bron / 'server.py').is_file():
        print(f'ROOD --bron {bron} is geen artikelstudio (server.py ontbreekt)')
        return 1
    if uit.exists():
        print(f'ROOD --uit {uit} bestaat al; kies een nieuwe map (dit script overschrijft nooit)')
        return 1
    code = code_bestanden(bron)
    code_lijst = lijst_tekst(bron, code)
    stand = hashlib.sha256(code_lijst.encode()).hexdigest()[:8]
    print(f'CODE: {len(code)} bestanden, {sum((bron / r).stat().st_size for r in code)} bytes, stand {stand}')
    if a.manifest:
        verwacht = Path(a.manifest).read_text(encoding='utf-8')
        if verwacht != code_lijst:
            vl, ll = lees_lijst(Path(a.manifest)), {r.as_posix(): sha256(bron / r) for r in code}
            versch = sorted(k for k in set(vl) | set(ll) if vl.get(k) != ll.get(k))
            print(f'ROOD live bron wijkt af van {a.manifest} ({len(versch)} bestanden): {", ".join(versch[:8])}')
            print('   nieuwe stand? Maak dan een nieuw manifest (LEES-MIJ stap 2) en laat TOEZICHT de stand vastleggen.')
            return 1
        print(f'MANIFEST {Path(a.manifest).parent.name}: {len(code)}/{len(code)} gelijk aan live')
    data, data_lijst = [], ''
    if a.data_bron:
        db = Path(a.data_bron).resolve()
        data = data_bestanden(db)
        codeachtig = [r.as_posix() for r in data if r.suffix in CODE_EXT]
        if codeachtig:
            print(f'ROOD code in de data ({len(codeachtig)}): {", ".join(codeachtig[:5])}')
            return 1
        data_lijst = lijst_tekst(db, data, 'DATA')
        print(f'DATA: {len(data)} bestanden uit {db}, {sum((db / r).stat().st_size for r in data)} bytes')
    else:
        data_lijst = lijst_tekst(None, [], 'DATA')     # fix1: ook 0 bestanden expliciet in de slotregel
        print('DATA: geen --data-bron; de studio begint op de AX42 met een lege staat')
    pakket = pakket_bestanden()
    print(f'PAKKET: {len(pakket)} bestanden (PAKKET.sha256 klopt)')
    if not a.echt:
        print(f'DROOG: zou {uit} maken met code/ ({len(code)}), data/ ({len(data)}), CODE.sha256, DATA.sha256, pakket/ ({len(pakket)})')
        print('SPLITS DROOG GROEN')
        return 0
    if venster_dicht(a.klok):
        print('ROOD tijdvenster: --echt niet tussen 04:00 en 08:30 (Europe/Amsterdam)')
        return 1
    tmp = uit.with_name(f'{uit.name}.tmp-{os.getpid()}')
    tmp.mkdir(parents=True)
    for r in code:
        kopieer(bron / r, tmp / 'code' / r)
    (tmp / 'code').mkdir(exist_ok=True)
    for r in data:
        kopieer(Path(a.data_bron).resolve() / r, tmp / 'data' / r)
    (tmp / 'data').mkdir(exist_ok=True)
    for naam in pakket + ['PAKKET.sha256']:
        kopieer(HIER / naam, tmp / 'pakket' / naam)
    schrijf_atomisch(tmp / 'CODE.sha256', code_lijst)
    schrijf_atomisch(tmp / 'DATA.sha256', data_lijst)
    # sha na kopie: de kopie moet precies de lijst zijn (zo ziet VERHUIS het ook na de overdracht)
    rood = controleer_map(tmp / 'code', lees_lijst(tmp / 'CODE.sha256'), 'CODE')
    rood += controleer_map(tmp / 'data', lees_slotlijst(tmp / 'DATA.sha256')[1], 'DATA')
    rood += [f'PAKKET: {r}' for r in controleer_map_deel(tmp / 'pakket', lees_lijst(HIER / 'PAKKET.sha256'))]
    if lijst_tekst(bron, code) != code_lijst:
        rood.append('CODE: de bron veranderde tijdens het kopiëren')
    if rood:
        for r in rood[:20]:
            print(f'ROOD {r}')
        print(f'SPLITS ROOD: {tmp} blijft staan voor onderzoek; {uit} is niet gemaakt')
        return 1
    os.rename(tmp, uit)
    print(f'SPLITS KLAAR: {uit} (stand {stand}; CODE {len(code)}, DATA {len(data)}, pakket {len(pakket)}; sha na kopie gelijk)')
    return 0


def controleer(a) -> int:
    rood, n_code, n_data = [], 0, 0
    if a.code:
        rood += controleer_map(Path(a.code), lees_lijst(Path(a.lijst)), 'CODE')
        n_code = len(lees_lijst(Path(a.lijst)))
    if a.data:
        if not Path(a.data).is_dir():   # fix1: een ontbrekende datamap is nooit GROEN
            print(f'ROOD DATA: datamap {a.data} bestaat niet of is geen map')
            print('CONTROLE ROOD: 1 bevinding')
            return 1
        soort, dl = lees_slotlijst(Path(a.data_lijst))
        n_data = len(dl)
        rood += controleer_map(Path(a.data), dl, 'DATA')
        rood += [f'DATA: code in de data: {n}' for n in dl if Path(n).suffix in CODE_EXT]
    for r in rood[:30]:
        print(f'ROOD {r}')
    if rood:
        print(f'CONTROLE ROOD: {len(rood)} bevindingen')
        return 1
    if a.code:
        print(f'CODE: {n_code} bestanden = {Path(a.lijst).name} (stand {hashlib.sha256(Path(a.lijst).read_bytes()).hexdigest()[:8]})')
    if a.data:
        print(f'DATA: {n_data} bestanden = {Path(a.data_lijst).name} (slot {soort}: aantal en inhoud-sha kloppen)')
    print('CONTROLE GROEN')
    return 0


def datalijst(a) -> int:
    data, doel = Path(a.data), Path(a.uit)
    if not data.is_dir():
        print(f'ROOD datamap {data} bestaat niet of is geen map; niets geschreven')
        return 1
    paden = data_bestanden(data)
    if not paden:
        print(f'ROOD datamap {data} is leeg: een lege teruglevering is niet bruikbaar; niets geschreven')
        return 1
    tekst = lijst_tekst(data, paden, 'DATA-TERUG')
    print(f'DATA: {len(paden)} bestanden in {data}, sha256 {hashlib.sha256(tekst.encode()).hexdigest()[:8]} (lijst)')
    if not a.echt:
        print(f'DROOG: zou {doel} schrijven' + (' (bestaat al: eerst een reserve)' if doel.exists() else ''))
        print('DATALIJST DROOG GROEN')
        return 0
    if venster_dicht(a.klok):
        print('ROOD tijdvenster: --echt niet tussen 04:00 en 08:30 (Europe/Amsterdam)')
        return 1
    doel.parent.mkdir(parents=True, exist_ok=True)
    if doel.exists():
        reserve = doel.with_name(f'{doel.name}.reserve-{datetime.datetime.now():%Y%m%d-%H%M%S}')
        os.replace(doel, reserve)
        print(f'reserve: {reserve}')
    schrijf_atomisch(doel, tekst)
    print(f'DATALIJST KLAAR: {doel}')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='actie', required=True)
    s = sub.add_parser('splits')
    s.add_argument('--bron', required=True)
    s.add_argument('--uit', required=True)
    s.add_argument('--data-bron')
    s.add_argument('--manifest')
    s.add_argument('--echt', action='store_true')
    s.add_argument('--klok', help=argparse.SUPPRESS)        # alleen proeven: HH:MM in plaats van de echte klok (tijdvenster)
    c = sub.add_parser('controleer')
    c.add_argument('--code')
    c.add_argument('--lijst')
    c.add_argument('--data')
    c.add_argument('--data-lijst')
    d = sub.add_parser('datalijst')
    d.add_argument('--data', required=True)
    d.add_argument('--uit', required=True)
    d.add_argument('--echt', action='store_true')
    d.add_argument('--klok', help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.actie == 'controleer' and (bool(a.data) != bool(a.data_lijst) or bool(a.code) != bool(a.lijst) or not (a.code or a.data)):
        ap.error('controleer: --code met --lijst en/of --data met --data-lijst')
    return {'splits': splits, 'controleer': controleer, 'datalijst': datalijst}[a.actie](a)


if __name__ == '__main__':
    sys.exit(main())
