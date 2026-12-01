"""Meet één start van een werkplek_server.py van buitenaf (proef p1-2-poort): binding, werkerthreads en toegang tot de takenwachtrij.

De server draait ongewijzigd via runpy als __main__. Gemeten zonder de server aan te passen:
  - socket.bind-aanroepen (gelukt/mislukt) en threading.Thread.start-aanroepen, in volgorde;
  - elke open() van werkplek-taken.jsonl (audit-hook 'open'): de werkers lezen de wachtrij in claim_taak/taken();
  - levende threads op het meetmoment.
Een server die blijft draaien wordt na --wacht seconden gemeten en met os._exit(0) beëindigd; een server die stopt wordt gemeten bij
SystemExit/exception. --sys-pad voegt een map achteraan sys.path toe (de zustermodules van de server, alleen lezen).

Gebruik: meet_start.py --server S --poort N --wacht 8 --uit meting.json [--sys-pad DIR]
"""
import argparse, json, os, runpy, socket, sys, threading, time, traceback

ap = argparse.ArgumentParser()
ap.add_argument("--server", required=True)
ap.add_argument("--poort", required=True)
ap.add_argument("--wacht", type=float, default=8.0)
ap.add_argument("--uit", required=True)
ap.add_argument("--sys-pad", action="append", default=[])
a = ap.parse_args()

gebeurtenissen, taken_open = [], [0]
_bind, _start = socket.socket.bind, threading.Thread.start


def bind(self, adres):
    try:
        _bind(self, adres)
        gebeurtenissen.append(["bind", str(adres), "ok"])
    except OSError as e:
        gebeurtenissen.append(["bind", str(adres), f"fout errno {e.errno}"])
        raise


def start(self):
    gebeurtenissen.append(["thread", self.name])
    return _start(self)


def hook(ev, args):
    if ev == "open" and args and str(args[0]).endswith("werkplek-taken.jsonl"):
        taken_open[0] += 1


socket.socket.bind, threading.Thread.start = bind, start
sys.addaudithook(hook)


def schrijf(uitkomst, code):
    werkers = [g[1] for g in gebeurtenissen if g[0] == "thread" and g[1].startswith("verwerker-")]
    eerste_bind = next((i for i, g in enumerate(gebeurtenissen) if g[0] == "bind" and g[2] == "ok"), None)
    eerste_werker = next((i for i, g in enumerate(gebeurtenissen) if g[0] == "thread" and g[1].startswith("verwerker-")), None)
    d = {"pid": os.getpid(), "uitkomst": uitkomst, "exit": code, "werkers_gestart": len(werkers),
         "werkers_levend": sorted(t.name for t in threading.enumerate() if t.name.startswith("verwerker-")),
         "taken_open": taken_open[0], "bind_ok": eerste_bind is not None,
         "bind_voor_werkers": eerste_werker is None or (eerste_bind is not None and eerste_bind < eerste_werker),
         "gebeurtenissen": gebeurtenissen, "tijd": time.time()}
    with open(a.uit, "w") as f:
        json.dump(d, f, indent=1)


def na_wacht():
    time.sleep(a.wacht)
    schrijf("draait (gemeten na --wacht)", 0)
    os._exit(0)


threading.Thread(target=na_wacht, daemon=True, name="meet").start()
sys.path.extend(a.sys_pad)
sys.argv = [a.server, a.poort]
try:
    runpy.run_path(a.server, run_name="__main__")
    schrijf("einde zonder exit", 0)
    code = 0
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    schrijf(f"SystemExit {e.code}", code)
except BaseException as e:  # noqa: BLE001  de oude server eindigt hier met OSError (poort bezet) na het starten van zijn werkers
    traceback.print_exc()
    code = 1
    schrijf(f"{type(e).__name__}: {e}", code)
sys.stdout.flush(); sys.stderr.flush()
os._exit(code)
