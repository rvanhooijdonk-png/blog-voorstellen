"""Nep-werkplekserver voor proef p1-3b-terugval. De proef kopieert dit bestand naar <fixture>/trends-v2b/werkplek_server.py (VARIANT NIEUW)
en naar werkplek_server.py.voor-launchagent (VARIANT OUD), zodat argv '<trends-v2b>/werkplek_server.py <poort>' gelijk is aan de echte.

Gedrag zoals de oude server: eerst 'GESTART' (daar starten de werkers, vóór de binding), dan binden. Bezette poort: 'BIND MISLUKT', exit 1.
NEP_LOG          bestand waarin GESTART/LUISTERT/BIND MISLUKT met variant en pid komt
NEP_PIDS         bestand waarin elke pid komt (de proef ruimt daarmee op)
NEP_NEGEER_TERM  1 = SIGTERM negeren (een stop die mislukt)
NEP_DUUR         eigen tijdslimiet in seconden (standaard 60); daarna stopt het proces zelf
"""
import os, signal, socket, sys, time

VARIANT = "SJABLOON"


def meld(tekst):
    if os.environ.get("NEP_LOG"):
        with open(os.environ["NEP_LOG"], "a") as f:
            f.write(f"{tekst} {VARIANT} pid {os.getpid()}\n")


if os.environ.get("NEP_PIDS"):
    with open(os.environ["NEP_PIDS"], "a") as f:
        f.write(f"{os.getpid()}\n")
if os.environ.get("NEP_NEGEER_TERM") == "1":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
meld("GESTART")
s = socket.socket()
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
    s.listen()
except OSError as e:
    meld(f"BIND MISLUKT ({e.strerror})")
    sys.exit(1)
meld("LUISTERT")
time.sleep(float(os.environ.get("NEP_DUUR", "60")))
