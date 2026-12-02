#!/usr/bin/env python3
"""terugzet-ax42-8830.py (ax42-8830): de artikelstudio op de AX42 terugzetten. Alleen standaardbibliotheek. Wist NIETS.

  sudo -n python3 -I terugzet-ax42-8830.py                       DROOG: laat zien wat 'uit' zou doen
  sudo -n python3 -I terugzet-ax42-8830.py --echt                uit: dienst stoppen en uitzetten, unit opzij, DATA-TERUG.sha256 maken
  sudo -n python3 -I terugzet-ax42-8830.py --vorige-stand [--echt]   alleen de code: symlink terug naar artikelstudio.vorige, herstart
--echt alleen buiten 04:00-08:30 (Europe/Amsterdam). Niet-interactief (sudo -n). Exit 0 = GROEN, 1 = ROOD, 2 = verkeerd gebruik.

uit (terug naar de Mac-route, LEES-MIJ stap 9):
  1 tijdvenster  2 root
  3 bronstaat VOOR het stoppen (fix1, Astra NO_GO): /srv/studio/data/artikelstudio bestaat, is een map, heeft minstens 1 bruikbaar
    bestand (ax42-gedeeld: verborgen bestanden, __pycache__ en *.pyc tellen niet) en geen symlinks. Anders ROOD en de dienst blijft
    gewoon draaien (er wordt niets gestopt, uitgezet of verplaatst). De controle is teruglevering.controleer (gedeeld, kopie hier).
  4 dienst stop + disable; 8830 vrij; geen studioproces meer met de code van de artikelstudio
  5 unit opzij: /etc/systemd/system/artikelstudio-8830.service -> /etc/systemd/system/opzij-artikelstudio-8830-<tijd>/ (mv) + daemon-reload
  6 DATA-TERUG.sha256 van /srv/studio/data/artikelstudio in /srv/studio/tmp/overdracht/artikelstudio-terug-<tijd>/ (tmp + mv), met
    slotregel '# slot DATA-TERUG: <n> bestanden, inhoud-sha256 <sha>' (zelfde vorm als indeling-8830.py); na het schrijven opnieuw
    gelezen en met teruglevering.controleer tegen de staat getoetst. De Mac-studio start pas als 'indeling-8830.py controleer' daarop GROEN is (LEES-MIJ 11b).
  De staat, de code (alle standen), de env en de credentials blijven staan. VERHUIS brengt de staat + lijst via de bestaande route terug.
vorige-stand (code terug, staat blijft):
  /srv/studio/code/artikelstudio -> het doel in artikelstudio.vorige (atomisch); het huidige doel komt in artikelstudio.vorige (wisselen),
  daarna restart en active binnen 30 s.
"""
import argparse
import datetime
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import teruglevering  # noqa: E402  gedeelde terugleveringscontrole (ax42-gedeeld/teruglevering.py; byte-gelijke kopie in dit pakket)

EENHEID = 'artikelstudio-8830'
UNIT = Path('/etc/systemd/system') / f'{EENHEID}.service'
CODEMAP = Path('/srv/studio/code')
LINK, VORIGE = CODEMAP / 'artikelstudio', CODEMAP / 'artikelstudio.vorige'
STAAT = Path('/srv/studio/data/artikelstudio')
OVERDRACHT = Path('/srv/studio/tmp/overdracht')
POORT = 8830


class Rood(Exception):
    pass


ECHT = [False]


def stap(n, t):
    print(f'STAP {n} {t}', flush=True)


def zou(t):
    print(f"   {'DOE' if ECHT[0] else 'ZOU'}: {t}", flush=True)


def groen(t):
    print(f'   GROEN {t}', flush=True)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    return h.hexdigest()


def tijdvenster(klok):
    if klok:
        t = tuple(int(x) for x in klok.split(':'))
    else:
        try:
            from zoneinfo import ZoneInfo
            n = datetime.datetime.now(ZoneInfo('Europe/Amsterdam'))
        except Exception:  # noqa: BLE001
            n = datetime.datetime.now()
        t = (n.hour, n.minute)
    if ECHT[0] and (4, 0) <= t < (8, 30):
        raise Rood('--echt niet tussen 04:00 en 08:30 (Europe/Amsterdam)')
    groen('droog: geen tijdgrens' if not ECHT[0] else '%02d:%02d valt buiten 04:00-08:30' % t)


def staat_bestanden():
    """fix1: de bronstaat VOOR het stoppen; ROOD bij een ontbrekende, lege of onbruikbare staat (gedeelde controle)."""
    paden = sorted(q for q in STAAT.rglob('*') if q.is_file() and not q.is_symlink()) if STAAT.is_dir() and not STAAT.is_symlink() else []
    u = teruglevering.controleer(STAAT, {q.relative_to(STAAT).as_posix(): None for q in paden}, 1)
    if not u.groen:
        raise Rood(f'{STAAT}: {"; ".join(u.fouten[:5])}; een lege of onbruikbare teruglevering: de dienst is NIET gestopt')
    return paden


def lijst_tekst(paden):
    romp = ''.join(f'{sha256(q)}  {q.relative_to(STAAT).as_posix()}\n' for q in paden)
    return romp + teruglevering.slot_regel('DATA-TERUG', romp)


def uit(a):
    stap(1, 'tijdvenster')
    tijdvenster(a.klok)
    stap(2, 'root')
    if os.geteuid() != 0:
        raise Rood('niet als root (sudo -n python3 -I terugzet-ax42-8830.py ...)')
    groen('root')
    stap(3, f'bronstaat {STAAT} (voor het stoppen)')
    voor = staat_bestanden()
    groen(f'{len(voor)} bestanden, geen symlinks; de dienst mag nu stoppen')
    stap(4, f'{EENHEID} stoppen en uitzetten')
    zou(f'systemctl stop {EENHEID}; systemctl disable {EENHEID}')
    if ECHT[0]:
        for cmd in (('stop', EENHEID), ('disable', EENHEID)):
            r = run(['systemctl', *cmd])
            if r.returncode != 0 and 'not loaded' not in r.stderr and 'does not exist' not in r.stderr:
                raise Rood(f'systemctl {" ".join(cmd)}: {r.stderr.strip()[:200]}')
        for _ in range(20):
            if not run(['ss', '-Htln', f'sport = :{POORT}']).stdout.strip():
                break
            time.sleep(1)
        else:
            raise Rood(f'{POORT} is na 20 s nog bezet')
        r = run(['pgrep', '-u', 'studio', '-f', 'artikelstudio'])
        if r.stdout.strip():
            raise Rood(f'nog een studioproces met artikelstudio: pid {r.stdout.split()}')
        groen(f'gestopt en uitgezet; {POORT} vrij; geen artikelstudio-proces van studio')
    stap(5, 'unit opzij')
    if UNIT.exists():
        opzij = UNIT.parent / f'opzij-{EENHEID}-{datetime.datetime.now():%Y%m%d-%H%M%S}'
        zou(f'mv {UNIT} {opzij}/; systemctl daemon-reload')
        if ECHT[0]:
            opzij.mkdir(mode=0o700)
            os.rename(UNIT, opzij / UNIT.name)
            run(['systemctl', 'daemon-reload'])
            groen(f'unit staat in {opzij}')
    else:
        groen(f'{UNIT} bestaat niet (al opzij)')
    stap(6, f'DATA-TERUG.sha256 van {STAAT}')
    paden = staat_bestanden()          # na het stoppen opnieuw: de staat die terug gaat (de dienst schrijft niet meer)
    doelmap = OVERDRACHT / f'artikelstudio-terug-{datetime.datetime.now():%Y%m%d-%H%M%S}'
    zou(f'{doelmap}/DATA-TERUG.sha256 ({len(paden)} bestanden + slotregel; tmp + mv); de staat zelf blijft staan')
    if ECHT[0]:
        doelmap.mkdir(parents=True, mode=0o750)
        tekst = lijst_tekst(paden)
        tmp = doelmap / f'.DATA-TERUG.sha256.tmp-{os.getpid()}'
        tmp.write_text(tekst, encoding='utf-8')
        os.replace(tmp, doelmap / 'DATA-TERUG.sha256')
        u = teruglevering.controleer(STAAT, doelmap / 'DATA-TERUG.sha256', 1, slot=('DATA-TERUG',))
        if not u.groen or len(u.lijst) != len(paden):
            raise Rood(f'{doelmap}/DATA-TERUG.sha256 klopt na het schrijven niet met {STAAT} (staat veranderd?): {"; ".join(u.fouten[:3])}')
        groen(f'{doelmap}/DATA-TERUG.sha256: {len(paden)} bestanden + slotregel; opnieuw gelezen en gelijk aan de staat')
    print('TERUGZET ' + ('GROEN' if ECHT[0] else 'DROOG GROEN') + f': staat in {STAAT} blijft staan; VERHUIS brengt staat + DATA-TERUG.sha256 naar de Mac')
    return 0


def vorige_stand(a):
    stap(1, 'tijdvenster')
    tijdvenster(a.klok)
    stap(2, 'root')
    if os.geteuid() != 0:
        raise Rood('niet als root')
    groen('root')
    stap(3, 'symlink terug')
    if not LINK.is_symlink() or not VORIGE.is_file():
        raise Rood(f'{LINK} is geen symlink of {VORIGE} ontbreekt: er is geen vorige stand om naar terug te gaan')
    huidig, vorig = os.readlink(LINK), VORIGE.read_text(encoding='utf-8').strip()
    if '/' in vorig or not vorig.startswith('artikelstudio-') or not (CODEMAP / vorig).is_dir():
        raise Rood(f'vorige stand {vorig!r} bestaat niet in {CODEMAP}')
    zou(f'{LINK}: {huidig} -> {vorig}; {VORIGE.name} := {huidig}; systemctl restart {EENHEID}')
    if ECHT[0]:
        t = LINK.with_name(f'.artikelstudio.link-{os.getpid()}')
        os.symlink(vorig, t)
        os.replace(t, LINK)
        t = VORIGE.with_name(f'.{VORIGE.name}.tmp-{os.getpid()}')
        t.write_text(huidig + '\n', encoding='utf-8')
        os.replace(t, VORIGE)
        r = run(['systemctl', 'restart', EENHEID])
        if r.returncode != 0:
            raise Rood(f'restart: {r.stderr.strip()[:200]}')
        for _ in range(30):
            time.sleep(1)
            if run(['systemctl', 'is-active', EENHEID]).stdout.strip() == 'active':
                break
        else:
            raise Rood(f'{EENHEID} na 30 s niet active')
        groen(f'{LINK} -> {os.readlink(LINK)}; {EENHEID} active')
    print('TERUGZET VORIGE STAND ' + ('GROEN' if ECHT[0] else 'DROOG GROEN'))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--echt', action='store_true')
    ap.add_argument('--vorige-stand', action='store_true')
    ap.add_argument('--klok', help=argparse.SUPPRESS)      # alleen proeven
    a = ap.parse_args(argv)
    ECHT[0] = a.echt
    print(f"terugzet-ax42-8830 ({'ECHT' if a.echt else 'DROOG'}, {'vorige stand' if a.vorige_stand else 'uit'})", flush=True)
    try:
        return vorige_stand(a) if a.vorige_stand else uit(a)
    except Rood as e:
        print(f'   ROOD {e}')
        print('TERUGZET ROOD')
        return 1


if __name__ == '__main__':
    sys.exit(main())
