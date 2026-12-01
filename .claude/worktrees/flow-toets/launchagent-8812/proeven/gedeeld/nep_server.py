"""Nep-server voor de startlusproef: zelfde aanroep als werkplek_server.py ('--controleer' of '<poort>'), gedrag via de omgeving.

NEP_MODUS  crash   -> exit 1 (onbehandelde fout bij het starten)
           signaal -> SIGKILL op zichzelf (zoals een geheugen- of OS-kill)
           weg     -> CONFIGFOUT en exit 78 (codemap verdwijnt tussen controle en start)
           bezet   -> 'al bezet; gestopt zonder werkers', exit 0
NEP_CONTROLE_NA_START=1 -> '--controleer' faalt (78) zodra er al een start geteld is (de codemap is dan echt weg).
NEP_TELLER: bestand waarin elke echte start (geen --controleer) een regel krijgt.
"""
import os, signal, sys
from pathlib import Path

teller = Path(os.environ["NEP_TELLER"])
if sys.argv[1:] == ["--controleer"]:
    if os.environ.get("NEP_CONTROLE_NA_START") == "1" and teller.exists() and teller.read_text().strip():
        print("CONFIGFOUT codemap ontbreekt of is onvolledig: (nep)", file=sys.stderr)
        sys.exit(78)
    print("werkplek: configuratie in orde (CODE=nep)")
    sys.exit(0)
with teller.open("a") as f:
    f.write(f"start {os.getpid()}\n")
modus = os.environ.get("NEP_MODUS", "crash")
print(f"nep-server pid {os.getpid()} modus {modus}", flush=True)
if modus == "crash":
    raise RuntimeError("nep: onverwachte fout tijdens bedrijf")
if modus == "signaal":
    os.kill(os.getpid(), signal.SIGKILL)
if modus == "weg":
    print("CONFIGFOUT import uit /nep mislukt", file=sys.stderr)
    sys.exit(78)
if modus == "bezet":
    print("werkplek: 127.0.0.1:8812 is al bezet; gestopt zonder werkers")
    sys.exit(0)
sys.exit(f"onbekende NEP_MODUS {modus}")
