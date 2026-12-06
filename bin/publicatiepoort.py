#!/usr/bin/env python3
"""Publicatiepoort voor blog-voorstellen (PUBLICATIEREGEL OB-2328/2329; Richard 06-12 OW-136746 vraag 3A).

Niets wordt gepubliceerd zonder (1) GO van drie taalmodellen van verschillende aanbieders (Codex, Gemini, Claude), (2) een preview
voor Richard en (3) Richards expliciete ja per uiting. De poort vergelijkt de te publiceren commit met de laatst gedeployde
commit. Elke pagina die sindsdien is toegevoegd of
gewijzigd, moet een GO.json hebben die exact die inhoud dekt. In CI is de basis de commit van de laatst GESLAAGDE Pages-deployment
(GitHub-deploymentrecords, environment github-pages): een geweigerde push schuift de basis niet op.

- Pagina = een map op het hoogste niveau (bijv. `inname-op-een-rij/`); losse bestanden in de hoofdmap vormen samen pagina `.`
  (GO.json in de hoofdmap).
- Poort = `bin/`, `.github/`, `.githooks/` en `PUBLICATIEPOORT.md`. Een wijziging daaraan vraagt `POORT-GO.json` in de hoofdmap,
  in hetzelfde formaat met "pagina": "poort". De poortbestanden worden nooit gepubliceerd (zie --bouw).
- Symlinks zijn overal in de te publiceren inhoud verboden (de hash zou de padtekst dekken, niet wat er online komt).
- Een pagina verwijderen mag altijd; (een deel van) de poort verwijderen vraagt een POORT-GO.

GO.json / POORT-GO.json:
  {"pagina": "<map>" | "." | "poort",
   "bestanden": {"<pad binnen de pagina>": "<sha256>", ...},      # alle bestanden van de pagina behalve het GO-bestand zelf
   "go": {"codex": {"verdict": "GO", "bron": "..."}, "gemini": {...}, "claude": {...}},
   "preview": "<waar Richard de preview zag>",
   "richard_ja": {"ow": "OW-<nr>", "datum": "<JJJJ-MM-DD>", "tekst": "<letterlijk>"}}

Gebruik:
  publicatiepoort.py <basis-ref> <kop-ref>        toets (exit 0 door, 1 geweigerd)
  publicatiepoort.py --bouw <kop-ref> <uitmap>    schrijf alleen de publieke inhoud (geen poortbestanden, geen verborgen bestanden)
  publicatiepoort.py --pre-push                   pre-push-hook (git geeft de refs op stdin)"""
import hashlib, json, os, re, subprocess, sys

POORT_MAPPEN = ('bin', '.github', '.githooks')
POORT_LOS = {'PUBLICATIEPOORT.md', 'POORT-GO.json'}
AANBIEDERS = ('codex', 'gemini', 'claude')
POORT = 'poort/'  # interne naam met '/': kan nooit de naam van een publieke map zijn (codex2 r2 P1: een map poort/ ontsnapte)
NUL = '0' * 40


def git(*args, cwd=None):
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def boom(kop, cwd=None):
    """[(modus, type, pad)] van alle items in kop (recursief). Zonder pathspec en met -z (claude-review P1: een mapnaam als
    ':(top)x' werd als pathspec-magie gelezen en gaf 0 leden; P3: niet-ASCII-paden kwamen gequote terug)."""
    uit = subprocess.run(['git', 'ls-tree', '-r', '-z', kop], cwd=cwd, capture_output=True, check=True).stdout.decode('utf-8', 'surrogateescape')
    rijen = []
    for regel in uit.split('\0'):
        if not regel:
            continue
        meta, p = regel.split('\t', 1)
        modus, soort, _ = meta.split()
        rijen.append((modus, soort, p))
    return rijen


def gewijzigd(basis, kop, cwd=None):
    """Paden die in kop zijn toegevoegd of gewijzigd t.o.v. basis. Verwijderen telt niet, BEHALVE in de poort: ook het weghalen van
    (een deel van) de poort vraagt een POORT-GO (codex2 r2 P1: checker weghalen heropende anders de terugval)."""
    uit = subprocess.run(['git', 'diff', '--name-status', '-z', '--no-renames', basis, kop], cwd=cwd, capture_output=True,
                         check=True).stdout.decode('utf-8', 'surrogateescape')
    delen = [d for d in uit.split('\0') if d]
    paden = []
    for status, pad in zip(delen[0::2], delen[1::2]):
        if status[0] != 'D' or is_poort(pad):
            paden.append(pad)
    return paden


def is_poort(pad):
    return pad in POORT_LOS or pad.split('/', 1)[0] in POORT_MAPPEN


def is_verborgen(pad):
    return any(deel.startswith('.') for deel in pad.split('/'))


def pagina_van(pad):
    if is_poort(pad):
        return POORT
    return pad.split('/', 1)[0] if '/' in pad else '.'


def _blob(kop, pad, cwd=None):
    return subprocess.run(['git', 'show', f'{kop}:{pad}'], cwd=cwd, capture_output=True, check=True).stdout


def leden(kop, pagina, cwd=None):
    """[(modus, pad)] van de bestanden die bij een pagina horen (zonder het GO-bestand)."""
    if pagina == POORT:
        rijen = [r for r in boom(kop, cwd) if is_poort(r[2]) and r[2] != 'POORT-GO.json']
    elif pagina == '.':
        rijen = [r for r in boom(kop, cwd) if '/' not in r[2] and not is_poort(r[2]) and r[2] != 'GO.json']
    else:
        rijen = [r for r in boom(kop, cwd) if r[2].startswith(pagina + '/') and r[2] != f'{pagina}/GO.json']
    return [(m, p) for m, s, p in rijen if s == 'blob']


def go_pad(pagina):
    return {POORT: 'POORT-GO.json', '.': 'GO.json'}.get(pagina, f'{pagina}/GO.json')


def rel(pagina, pad):
    return pad if pagina in (POORT, '.') else pad[len(pagina) + 1:]


def toets_pagina(kop, pagina, cwd=None):
    """Lijst met redenen waarom de pagina in kop niet door de poort mag (leeg = door)."""
    gp = go_pad(pagina)
    try:
        go = json.loads(_blob(kop, gp, cwd))
    except (subprocess.CalledProcessError, ValueError):
        return [f'{gp} ontbreekt of is geen geldige JSON']
    if not isinstance(go, dict):
        return [f'{gp} is geen JSON-object']
    fout = []
    naam = 'poort' if pagina == POORT else pagina
    if go.get('pagina') != naam:
        fout.append(f'"pagina" is {go.get("pagina")!r}, verwacht {naam!r}')
    for a in AANBIEDERS:
        g = (go.get('go') or {}).get(a) if isinstance(go.get('go'), dict) else None
        if not isinstance(g, dict) or g.get('verdict') != 'GO' or not str(g.get('bron') or '').strip():
            fout.append(f'geen GO met bron van {a}')
    if not str(go.get('preview') or '').strip():
        fout.append('geen preview vastgelegd')
    ja = go.get('richard_ja') if isinstance(go.get('richard_ja'), dict) else {}
    if not re.fullmatch(r'OW-[0-9]+', str(ja.get('ow') or '')) or not str(ja.get('tekst') or '').strip():
        fout.append('geen ja van Richard (richard_ja.ow = OW-<nr> en richard_ja.tekst)')
    try:
        import datetime
        datetime.date.fromisoformat(str(ja.get('datum') or ''))
        geldig = re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', str(ja.get('datum'))) is not None
    except ValueError:
        geldig = False
    if not geldig:
        fout.append('richard_ja.datum ontbreekt of is geen geldige JJJJ-MM-DD')
    bestanden = go.get('bestanden') if isinstance(go.get('bestanden'), dict) else {}
    aanwezig = set()
    lid = leden(kop, pagina, cwd)
    if not lid and pagina != POORT:
        fout.append('pagina zonder bestanden (of onleesbare mapnaam): niets om te toetsen, geweigerd')
    for modus, pad in lid:
        r = rel(pagina, pad)
        aanwezig.add(r)
        if modus == '120000':
            fout.append(f'{pad}: symlink niet toegestaan')
            continue
        verwacht = bestanden.get(r)
        echt = hashlib.sha256(_blob(kop, pad, cwd)).hexdigest()
        if verwacht != echt:
            fout.append(f'{pad}: ' + ('niet gedekt door het GO-bestand' if verwacht is None else 'inhoud wijkt af van de GO'))
    for r in bestanden:
        if r not in aanwezig:
            fout.append(f'{gp} noemt {r}, maar dat bestand bestaat niet')
    return fout


def toets(basis, kop, cwd=None):
    if not basis:
        return {'(basis)': ['geen basis: de laatst geslaagde Pages-deployment is niet te bepalen']}
    fouten = {}
    paginas = sorted({pagina_van(p) for p in gewijzigd(basis, kop, cwd)})
    for p in paginas:
        if f := toets_pagina(kop, p, cwd):
            fouten[p] = f
    symlinks = [p for m, s, p in boom(kop, cwd) if m == '120000']
    if symlinks:  # ook in niet-gewijzigde pagina's: --bouw zou ze volgen
        fouten.setdefault('(symlinks)', []).extend(f'{p}: symlink niet toegestaan' for p in symlinks)
    return fouten


def bouw(kop, uitmap, cwd=None):
    """Alleen publieke inhoud: geen poortbestanden, geen GO-bestanden, geen verborgen bestanden, geen symlinks."""
    n = 0
    for modus, soort, pad in boom(kop, cwd):
        if soort != 'blob' or modus == '120000' or is_poort(pad) or is_verborgen(pad) or pad.rsplit('/', 1)[-1] == 'GO.json':
            continue  # claude-review P2: GO-bestanden (OW-nummers, Richards letterlijke ja) niet publiek
        doel = os.path.join(uitmap, pad)
        os.makedirs(os.path.dirname(doel) or uitmap, exist_ok=True)
        with open(doel, 'wb') as f:
            f.write(_blob(kop, pad, cwd))
        n += 1
    return n


def meld(fouten):
    if not fouten:
        print('PUBLICATIEPOORT: door')
        return 0
    print('PUBLICATIEPOORT: GEWEIGERD (OB-2328/2329: drie keer GO, preview en Richards ja per pagina)')
    for p, f in fouten.items():
        for r in f:
            print(f'  {p}: {r}')
    return 1


if __name__ == '__main__':
    if sys.argv[1:2] == ['--pre-push']:
        totaal = {}
        for regel in sys.stdin:
            delen = regel.split()
            if len(delen) == 4 and delen[1] != NUL:  # lokale ref, lokale sha, remote ref, remote sha
                # Lokaal (adviserend): t.o.v. de remote-stand, of bij een nieuwe branch t.o.v. origin/main. De echte poort draait in
                # CI tegen de laatst geslaagde Pages-deployment.
                basis = delen[3] if delen[3] != NUL else ''
                if not basis:
                    try:
                        basis = git('merge-base', delen[1], 'origin/main').strip()
                    except subprocess.CalledProcessError:
                        basis = ''
                totaal.update(toets(basis, delen[1]))
        sys.exit(meld(totaal))
    if sys.argv[1:2] == ['--bouw'] and len(sys.argv) == 4:
        print('gebouwd:', bouw(sys.argv[2], sys.argv[3]), 'bestanden')
        sys.exit(0)
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(meld(toets(sys.argv[1], sys.argv[2])))
