"""Echte bestandssysteemproef: negeer en extra_mag mogen symlinks niet verbergen."""
import argparse
import importlib.util
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--module', required=True)
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location('teruglevering', a.module)
    tl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tl)
    regels = ['PROEF symlinks-volledige-teruglevering']
    fouten = []

    def eis(goed, naam, detail):
        regels.append(f'{"OK" if goed else "FOUT"} {naam}: {detail}')
        if not goed:
            fouten.append(naam)

    with tempfile.TemporaryDirectory(prefix='ax42-symlinks-') as tmp:
        t = Path(tmp)
        regels.append(f'fixture: eigen ({t})')
        data = t / 'data'
        data.mkdir()
        (data / 'artikel.json').write_text('{}\n')
        (t / 'doelmap').mkdir()
        (t / 'doelbestand').write_text('fixture\n')
        verborgen = data / 'trends-v2b' / '.werkplek-sessies'
        verborgen.parent.mkdir()
        negeer = lambda n: '.werkplek-sessies' in n.split('/')
        lijst = {'artikel.json': tl.sha256(data / 'artikel.json')}
        for extra in (False, True):
            verborgen.write_text('gewone genegeerde sessie\n')
            u = tl.controleer(data, lijst, negeer=negeer, extra_mag=extra)
            eis(u.groen, f'gewoon WEG-bestand extra_mag={extra}', u.fouten)
            verborgen.unlink()
            for doel in ('doelbestand', 'doelmap', 'ontbreekt'):
                verborgen.symlink_to(t / doel)
                u = tl.controleer(data, lijst, negeer=negeer, extra_mag=extra)
                eis(not u.groen and 'symlink: trends-v2b/.werkplek-sessies' in u.fouten,
                    f'WEG-symlink {doel} extra_mag={extra}', u.fouten)
                verborgen.unlink()
            verborgen.mkdir()
            (verborgen / 'diep').symlink_to(t / 'doelmap')
            u = tl.controleer(data, lijst, negeer=negeer, extra_mag=extra)
            eis(not u.groen and 'symlink: trends-v2b/.werkplek-sessies/diep' in u.fouten,
                f'symlink onder WEG-map extra_mag={extra}', u.fouten)
            (verborgen / 'diep').unlink()
            verborgen.rmdir()
        for p in (data / 'artikel.json', t / 'doelbestand'):
            p.write_bytes(b'')
    code = int(bool(fouten))
    regels.extend([f'fixture opgeruimd: {not t.exists()}', f'exitcode: {code}'])
    tekst = '\n'.join(regels) + '\n'
    Path(a.log).write_text(tekst)
    print(tekst, end='')
    raise SystemExit(code)


if __name__ == '__main__':
    main()
