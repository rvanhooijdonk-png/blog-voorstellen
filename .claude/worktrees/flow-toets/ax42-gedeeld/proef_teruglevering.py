#!/usr/bin/env python3
"""proef_teruglevering.py (ax42-gedeeld): de proef van de gedeelde terugleveringscontrole teruglevering.py. Alleen standaardbibliotheek.

  python3 -I proef_teruglevering.py --log <pad.log> [--tmp <map>]

Elk leeg, ontbrekend of niet-passend geval moet ROOD zijn (fouten niet leeg); elk gevuld geval GROEN. Daarnaast: de kopieën in
ax42-8812, ax42-8830 en ax42-toezicht zijn byte-gelijk aan deze bron. Fixture in een eigen tijdelijke map, na afloop geleegd en weg.
Het log noemt de proefnaam (teruglevering) en eindigt op 'exitcode: <n>'.
"""
import argparse
import hashlib
import importlib.util
import os
import sys
import tempfile
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
PAKKETTEN = ('ax42-8812', 'ax42-8830', 'ax42-toezicht')
FOUTEN, LOG = [], []


def zeg(t=''):
    print(t, flush=True)
    LOG.append(t)


def eis(goed, wat, detail=''):
    zeg(f"{'OK  ' if goed else 'FOUT'} {wat}" + (f' | {detail}' if detail else ''))
    if not goed:
        FOUTEN.append(wat)


def laad():
    spec = importlib.util.spec_from_file_location('teruglevering', HIER / 'teruglevering.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def proef(t: Path):
    tl = laad()

    def schrijf(p: Path, tekst: str):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(tekst, encoding='utf-8')
        return p

    def lijst_van(map_: Path, namen, soort=None):
        romp = ''.join(f'{tl.sha256(map_ / n)}  {n}\n' for n in namen)
        return romp + (tl.slot_regel(soort, romp) if soort is not None else '')

    def rood(wat, u, woord=''):
        eis(not u.groen and (not woord or any(woord in f for f in u.fouten)), f'ROOD vereist: {wat}', '; '.join(u.fouten)[:200] or 'GROEN (fout)')

    def groen(wat, u):
        eis(u.groen, f'GROEN vereist: {wat}', '; '.join(u.fouten)[:200] or f'{len(u.lijst)} bestanden, soort {u.soort!r}')

    vol = t / 'vol'
    for n, x in (('trends-v2b/werkplek-stand.json', '{"_rev": 2}\n'), ('trends-v2b/artikelen/a1/stand.json', '{}\n'), ('leren/x.jsonl', '{}\n')):
        schrijf(vol / n, x)
    namen = sorted(p.relative_to(vol).as_posix() for p in vol.rglob('*') if p.is_file())
    l8812 = schrijf(t / 'DATA-TERUG-8812.sha256', lijst_van(vol, namen, ''))
    l8830 = schrijf(t / 'DATA-TERUG-8830.sha256', lijst_van(vol, namen, 'DATA-TERUG'))
    l_sums = schrijf(t / 'SHA256SUMS', lijst_van(vol, namen))
    leeg = t / 'leeg'
    leeg.mkdir()
    s8812, s8830 = ('',), ('DATA', 'DATA-TERUG')

    zeg('-- leeg of ontbrekend: ROOD vereist')
    rood('datamap ontbreekt', tl.controleer(t / 'bestaat-niet', l8812, slot=s8812), 'datamap')
    os.symlink(vol, t / 'link-naar-vol')
    rood('datamap is een symlink', tl.controleer(t / 'link-naar-vol', l8812, slot=s8812), 'datamap')
    rood('lijst ontbreekt', tl.controleer(vol, t / 'geen.sha256', slot=s8812), 'lijst ontbreekt')
    rood('lijst None', tl.controleer(vol, None), 'lijst ontbreekt')
    rood('lijst /dev/null (Astra-voorbeeld)', tl.controleer(vol, '/dev/null', slot=s8830), 'lijst')
    rood('lijst /dev/null zonder slot (shasum-vorm)', tl.controleer(vol, '/dev/null', extra_mag=True), 'lijst')
    rood('lijst 0 bytes', tl.controleer(vol, schrijf(t / 'nul.sha256', ''), slot=s8812), 'lijst is leeg')
    rood('lijst alleen witregels', tl.controleer(vol, schrijf(t / 'wit.sha256', '\n\n'), extra_mag=True), 'lijst is leeg')
    rood('lijst als lege dict', tl.controleer(vol, {}, extra_mag=True), 'lijst is leeg')
    rood('ontbrekende datamap + /dev/null (Astra-repro 8830)', tl.controleer(t / 'bestaat-niet', '/dev/null', {'DATA': 0, 'DATA-TERUG': 1}, slot=s8830))
    rood('lege map + slot "0 bestanden" bij minimaal 1', tl.controleer(leeg, schrijf(t / 'nul-slot.sha256', tl.slot_regel('', '')), slot=s8812),
         'lege teruglevering')
    rood('lege map + DATA-TERUG "0 bestanden" (minimaal per soort)',
         tl.controleer(leeg, schrijf(t / 'nul-terug.sha256', tl.slot_regel('DATA-TERUG', '')), {'DATA': 0, 'DATA-TERUG': 1}, slot=s8830),
         'lege teruglevering')
    rood('lege map + lege shasum-lijst met minimaal 0 (zonder slot nooit 0)', tl.controleer(leeg, {}, 0), 'lijst is leeg')
    onb = t / 'onbruikbaar'
    for n in ('.DS_Store', '__pycache__/x.cpython-312.pyc', 'trends-v2b/.werkplek-sessies', 'trends-v2b/.lock-stand'):
        schrijf(onb / n, 'x\n')
    onb_namen = sorted(p.relative_to(onb).as_posix() for p in onb.rglob('*') if p.is_file())
    rood('0 bruikbare bestanden (alleen .DS_Store, __pycache__, sessies, sloten) met kloppende lijst',
         tl.controleer(onb, schrijf(t / 'onb.sha256', lijst_van(onb, onb_namen, 'DATA-TERUG')), {'DATA-TERUG': 1}, slot=s8830), 'lege teruglevering')

    zeg('-- lijst past niet bij de map: ROOD vereist')
    regels = l8812.read_text().splitlines(keepends=True)
    rood('lijst zonder slotregel (afgekort tot de romp)', tl.controleer(vol, schrijf(t / 'zonder-slot.sha256', ''.join(regels[:-1])), slot=s8812),
         'zonder slotregel')
    rood('lijst min één regel, slotregel behouden', tl.controleer(vol, schrijf(t / 'min1.sha256', ''.join(regels[1:])), slot=s8812), 'slotregel klopt niet')
    rood('lijst halverwege een regel afgebroken', tl.controleer(vol, schrijf(t / 'kapot.sha256', ''.join(regels)[:70]), slot=s8812))
    rood('slotsoort niet toegestaan (DATA-TERUG-lijst waar 8812-vorm verwacht)', tl.controleer(vol, l8830, slot=s8812), 'slotregel klopt niet')
    rood('ongeldige regel (pad met ..)', tl.controleer(vol, schrijf(t / 'punt.sha256', '0' * 64 + '  ../buiten\n'), extra_mag=True), 'ongeldig')
    rood('dubbele regel', tl.controleer(vol, schrijf(t / 'dubbel.sha256', l_sums.read_text() + l_sums.read_text().splitlines(True)[0]), extra_mag=True),
         'dubbel')
    k = t / 'kopie'
    for n in namen:
        schrijf(k / n, (vol / n).read_text())
    (k / namen[0]).unlink()
    rood('bestand ontbreekt in de map', tl.controleer(k, l8830, slot=s8830), 'ontbreekt')
    schrijf(k / namen[0], (vol / namen[0]).read_text())
    schrijf(k / 'extra.json', '{}\n')
    rood('extra bestand in de map', tl.controleer(k, l8830, slot=s8830), 'extra bestand')
    (k / 'extra.json').unlink()
    schrijf(k / namen[1], 'anders\n')
    rood('sha256 wijkt af', tl.controleer(k, l8830, slot=s8830), 'sha256 klopt niet')
    schrijf(k / namen[1], (vol / namen[1]).read_text())
    groen('kopie hersteld (controle op de fixture zelf)', tl.controleer(k, l8830, slot=s8830))
    (k / namen[2]).unlink()
    os.symlink(vol / namen[2], k / namen[2])
    rood('symlink in plaats van een bestand', tl.controleer(k, l8830, slot=s8830), 'symlink')
    rood('verplicht bestand niet in de lijst', tl.controleer(vol, l_sums, extra_mag=True, verplicht=['toezicht.py']), 'niet gedekt')
    rood('dict: verwezen bestand ontbreekt', tl.controleer(vol, {'bestaat/niet.json': None}, extra_mag=True), 'ontbreekt')

    zeg('-- gevuld: GROEN vereist')
    groen('8812-vorm (# slot: n bestanden) gevuld', tl.controleer(vol, l8812, slot=s8812))
    groen('8830-vorm (# slot DATA-TERUG) gevuld', tl.controleer(vol, l8830, {'DATA': 0, 'DATA-TERUG': 1}, slot=s8830))
    groen('toezicht-vorm (SHA256SUMS, extra bestanden toegestaan, verplicht gedekt)',
          tl.controleer(vol, l_sums, extra_mag=True, verplicht=[namen[0]]))
    groen('dict met None (alleen aanwezigheid)', tl.controleer(vol, {namen[0]: None, namen[1]: tl.sha256(vol / namen[1])}, extra_mag=True))
    groen('heenweg 8830: DATA "0 bestanden" expliciet in de slotregel, lege map, minimaal DATA 0',
          tl.controleer(leeg, schrijf(t / 'heen-leeg.sha256', tl.slot_regel('DATA', '')), {'DATA': 0, 'DATA-TERUG': 1}, slot=s8830))
    u = tl.controleer(vol, l8830, {'DATA': 0, 'DATA-TERUG': 1}, slot=s8830)
    eis(u.soort == 'DATA-TERUG' and len(u.lijst) == 3, 'uitslag geeft soort en lijst terug', f'{u.soort} {len(u.lijst)}')

    zeg('-- kopieën in de pakketten')
    bron = hashlib.sha256((HIER / 'teruglevering.py').read_bytes()).hexdigest()
    zeg(f'  bron {HIER / "teruglevering.py"} sha256 {bron}')
    for p in PAKKETTEN:
        q = HIER.parent / p / 'teruglevering.py'
        h = hashlib.sha256(q.read_bytes()).hexdigest() if q.is_file() else 'ontbreekt'
        eis(h == bron, f'{p}/teruglevering.py byte-gelijk aan ax42-gedeeld/teruglevering.py', h)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--log', required=True)
    ap.add_argument('--tmp', default=None, help='basis voor de tijdelijke fixture (standaard TMPDIR)')
    a = ap.parse_args()
    t = Path(tempfile.mkdtemp(prefix='ax42-teruglevering-', dir=a.tmp))
    zeg(f'PROEF teruglevering (proef_teruglevering.py) {time.strftime("%Y-%m-%d %H:%M:%S")}; python {sys.version.split()[0]}; fixture {t}')
    try:
        proef(t)
    except Exception as e:  # noqa: BLE001  een crash is ROOD, nooit stil
        import traceback
        zeg(traceback.format_exc().rstrip())
        eis(False, f'proef afgebroken: {type(e).__name__}: {e}')
    finally:
        for q in sorted(t.rglob('*'), reverse=True):     # leegmaken (': >'), dan weg
            if q.is_file() and not q.is_symlink():
                q.write_bytes(b'')
            q.unlink() if (q.is_file() or q.is_symlink()) else q.rmdir()
        t.rmdir()
    zeg(f'fixture opgeruimd: {not t.exists()}')
    zeg(f'RESULTAAT teruglevering: {"GROEN" if not FOUTEN else "ROOD"} ({len(FOUTEN)} fouten)' + ''.join(f'\n  - {f}' for f in FOUTEN))
    code = 0 if not FOUTEN else 1
    zeg(f'exitcode: {code}')
    Path(a.log).parent.mkdir(parents=True, exist_ok=True)
    Path(a.log).write_text('\n'.join(LOG) + '\n', encoding='utf-8')
    sys.exit(code)


if __name__ == '__main__':
    main()
