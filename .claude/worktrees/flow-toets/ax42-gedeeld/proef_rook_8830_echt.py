#!/usr/bin/env python3
"""proef_rook_8830_echt.py: rook_get_node.py --profiel 8830 tegen de ECHTE artikelstudio-code (server.py uit artikelstudio-fase1).

Start server.py op 127.0.0.1:<vrije poort> met een lege, tijdelijke datamap in $TMPDIR, wacht op GET /gezond, draait
rook_get_node.py --profiel 8830 --poort <n> --zonder-artikel en stopt de server daarna zelf (geen achtergrondproces na afloop).
De lege staat heeft geen artikel: de vier artikelpagina's en /api/a/<slug> worden hier dus niet gemeten (staat zichtbaar in de uitvoer).

  python3 -I proef_rook_8830_echt.py [--bron <map artikelstudio-fase1>]
Exit = exit van rook_get_node.py (0 = GROEN); 1 als de server niet start.
"""
import argparse
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
BRON = '/Users/richardvanhooijdonk/.claude-rvh/jobs/06b553aa/tmp/v3/artikelstudio-fase1'


def vrije_poort():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--bron', default=BRON)
    a = ap.parse_args()
    poort = vrije_poort()
    print(f'proef_rook_8830_echt: server.py uit {a.bron} op 127.0.0.1:{poort}, lege datamap in $TMPDIR')
    with tempfile.TemporaryDirectory(prefix='proef_rook_8830-') as tmp:
        srv = subprocess.Popen([sys.executable, '-I', '-B', str(Path(a.bron) / 'server.py'), '--data', str(Path(tmp) / 'data'),
                                '--poort', str(poort), '--stil', '--inbox-interval', '0'], cwd=a.bron,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            for _ in range(100):
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{poort}/gezond', timeout=2) as r:
                        if r.status == 200:
                            break
                except OSError:
                    time.sleep(0.2)
                if srv.poll() is not None:
                    break
            else:
                print('server niet gezond binnen 20 s')
            if srv.poll() is not None:
                print(f'server gestopt met exit {srv.returncode}:\n{srv.stdout.read()[-2000:]}')
                return 1
            r = subprocess.run([sys.executable, '-I', str(HIER / 'rook_get_node.py'), '--profiel', '8830', '--poort', str(poort),
                                '--zonder-artikel'], capture_output=True, text=True, timeout=300)
            print(r.stdout + r.stderr, end='')
            return r.returncode
        finally:
            srv.terminate()
            try:
                srv.wait(timeout=10)
            except subprocess.TimeoutExpired:
                srv.kill()
                srv.wait()
            print(f'server gestopt (exit {srv.returncode})')


if __name__ == '__main__':
    code = main()
    print(f'exitcode: {code}')
    sys.exit(code)
