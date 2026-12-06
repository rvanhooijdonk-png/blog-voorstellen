#!/usr/bin/env python3
"""Publicatiepoort voor blog-voorstellen (PUBLICATIEREGEL OB-2328/2329; Richard 06-12 OW-136746 vraag 3A).

Niets wordt gepubliceerd zonder (1) GO van drie taalmodellen van verschillende aanbieders (Codex, Gemini, Claude), (2) een preview
voor Richard en (3) Richards expliciete ja per uiting. De poort toetst de VOLLEDIGE te publiceren commit: elk publiek bestand
staat óf in een pagina met een GO.json die exact die inhoud dekt, óf met exact dezelfde sha256 in bin/BESTAAND.json (de inhoud
van vóór de poort, main 0130b16ac). De basis (in CI: de head-commit van de laatst geslaagde run van pages.yml op main) bepaalt
alleen welke checker draait; een basis die terugvalt (runs of statussen verwijderd) laat dus geen ongekeurde inhoud door
(codex2/claude 06-12).

- Pagina = een map op het hoogste niveau (bijv. `inname-op-een-rij/`); losse bestanden in de hoofdmap vormen samen pagina `.`
  (GO.json in de hoofdmap).
- Poort = `bin/`, `.github/`, `.githooks/` en `PUBLICATIEPOORT.md`. Een wijziging daaraan vraagt `POORT-GO.json` in de hoofdmap,
  in hetzelfde formaat met "pagina": "poort". De poortbestanden worden nooit gepubliceerd (zie --bouw).
- Symlinks zijn overal in de te publiceren inhoud verboden (de hash zou de padtekst dekken, niet wat er online komt).
- Een pagina verwijderen mag altijd; (een deel van) de poort verwijderen vraagt een POORT-GO.
- bin/BESTAAND.json is een poortbestand: aanvullen of wijzigen vraagt een POORT-GO. Inhoud uit die lijst die identiek terugkomt,
  mag weer online (die stond er al vóór de regel).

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


def is_publiek(modus, soort, pad):
    return soort == 'blob' and modus != '120000' and not is_poort(pad) and not is_verborgen(pad) and pad.rsplit('/', 1)[-1] != 'GO.json'


def bestaand(kop, cwd=None):
    """bin/BESTAAND.json uit kop: {pad: sha256} van de pagina's van vóór de poort (zelf een poortbestand, dus onder POORT-GO)."""
    try:
        b = json.loads(_blob(kop, 'bin/BESTAAND.json', cwd)).get('bestanden')
    except (subprocess.CalledProcessError, ValueError, AttributeError):
        return {}
    return b if isinstance(b, dict) else {}


def toets(basis, kop, cwd=None):
    """De VOLLEDIGE boom van kop, niet alleen het verschil met de basis (codex2/claude 06-12: een basis die terugvalt, door
    statussen of runs te verwijderen, mocht geen ongekeurde inhoud meer doorlaten). De basis bepaalt alleen welke checker draait.
    - De poort: alle poortbestanden exact zoals POORT-GO.json ze dekt (altijd).
    - Elke pagina met GO.json: volledig gedekt door die GO.
    - Elke pagina zonder GO.json: elk publiek bestand staat met exact dezelfde sha256 in bin/BESTAAND.json (inhoud van vóór de
      poort). Identiek terugzetten van zulke inhoud mag; elke wijziging of nieuwe pagina vraagt een GO.json.
    - Nergens symlinks."""
    if not basis:
        return {'(basis)': ['geen basis: de laatst geslaagde run is niet te bepalen']}
    fouten = {}
    if f := toets_pagina(kop, POORT, cwd):
        fouten[POORT] = f
    rijen = boom(kop, cwd)
    oud = bestaand(kop, cwd)
    # Symlinks tellen mee voor de pagina (melding bij die pagina); is_publiek sluit ze uit voor de bouw.
    paginas = sorted({pagina_van(p) for m, s, p in rijen if is_publiek('100644', s, p)})
    met_go = {p for m, s, p in rijen if s == 'blob' and p.rsplit('/', 1)[-1] == 'GO.json' and not is_poort(p)}
    for p in paginas:
        if go_pad(p) in met_go:
            if f := toets_pagina(kop, p, cwd):
                fouten[p] = f
            continue
        for m, s, pad in rijen:
            if is_publiek('100644', s, pad) and pagina_van(pad) == p:
                if m == '120000':
                    fouten.setdefault(p, []).append(f'{pad}: symlink niet toegestaan')
                elif oud.get(pad) != hashlib.sha256(_blob(kop, pad, cwd)).hexdigest():
                    fouten.setdefault(p, []).append(f'{pad}: {go_pad(p)} ontbreekt en het bestand staat niet ongewijzigd in bin/BESTAAND.json (van vóór de poort)')
    symlinks = [p for m, s, p in rijen if m == '120000']
    if symlinks:
        fouten.setdefault('(symlinks)', []).extend(f'{p}: symlink niet toegestaan' for p in symlinks)
    return fouten


def bouw(kop, uitmap, cwd=None):
    """Alleen publieke inhoud: geen poortbestanden, geen GO-bestanden, geen verborgen bestanden, geen symlinks."""
    n = 0
    for modus, soort, pad in boom(kop, cwd):
        if not is_publiek(modus, soort, pad):
            continue  # geen poort, geen verborgen bestanden, geen symlinks, geen GO-bestanden (OW-nummers, Richards letterlijke ja)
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
