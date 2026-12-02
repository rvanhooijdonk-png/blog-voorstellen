#!/usr/bin/env python3
"""regressie_live.py (ax42-8830 fix1): een bestaande proef uit proef_pakket_8830.py draaien op een TIJDELIJKE kopie van dit pakket
waarin bron-<stand>/CODE.sha256 de huidige live bron beschrijft (in plaats van bron-cbce3cc0).

Waarom: de live bron (artikelstudio-fase1) is op 02-12 01:27 door een andere taak gewijzigd (topicgen/topics.zsh en LEESMIJ.txt,
topics-relatieve-uit-fix1). Daardoor weigert 'splits --manifest bron-cbce3cc0' terecht, en kunnen de regressieproeven niet meer op
cbce3cc0 draaien. Dit hulpje kiest GEEN stand voor het pakket: het geleverde pakket blijft bron-cbce3cc0; de kopie staat alleen
in de systeem-tmp en wordt na afloop geleegd en verwijderd.

  python3 -I proeven/regressie_live.py --proef <naam> --bron <artikelstudio-fase1> --log <pad.log>
"""
import argparse
import hashlib
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAKKET = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--proef', required=True)
    ap.add_argument('--bron', required=True)
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location('indeling', PAKKET / 'indeling-8830.py')
    ind = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ind)
    bron = Path(a.bron).resolve()
    lijst = ind.lijst_tekst(bron, ind.code_bestanden(bron))
    stand = hashlib.sha256(lijst.encode()).hexdigest()[:8]
    t = Path(tempfile.mkdtemp(prefix='ax42-8830-regressie-live-'))
    try:
        k = t / 'pakket'
        for regel in (PAKKET / 'PAKKET.sha256').read_text().splitlines():
            naam = regel.split('  ', 1)[1]
            if naam.startswith('bron-'):
                continue
            (k / naam).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PAKKET / naam, k / naam)
        (k / f'bron-{stand}').mkdir()
        (k / f'bron-{stand}' / 'CODE.sha256').write_text(lijst)
        namen = sorted(str(q.relative_to(k)) for q in k.rglob('*') if q.is_file())
        (k / 'PAKKET.sha256').write_text(''.join(f'{ind.sha256(k / n)}  {n}\n' for n in namen))
        shutil.copytree(PAKKET / 'proeven', k / 'proeven', ignore=shutil.ignore_patterns('logs', '__pycache__'))
        r = subprocess.run([sys.executable, '-I', str(k / 'proeven' / 'proef_pakket_8830.py'), '--proef', a.proef, '--bron', str(bron),
                            '--log', a.log, '--pakket', str(k)], stdin=subprocess.DEVNULL)
        code = r.returncode
    finally:
        for q in sorted(t.rglob('*'), reverse=True):
            if q.is_file() and not q.is_symlink():
                q.write_bytes(b'')
            q.unlink() if (q.is_file() or q.is_symlink()) else q.rmdir()
        t.rmdir()
    with open(a.log, 'a', encoding='utf-8') as f:   # de proef schreef 'exitcode: <n>'; hier herhaald met de context
        f.write(f'regressie_live: tijdelijke pakketkopie met bron-{stand} (live), opgeruimd: {not t.exists()}\n')
        f.write(f'PROEF {a.proef} via regressie_live.py\nexitcode: {code}\n')
    sys.exit(code)


if __name__ == '__main__':
    main()
