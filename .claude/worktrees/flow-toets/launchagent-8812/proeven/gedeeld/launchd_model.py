"""Model van launchd's KeepAlive-gedrag voor de proeven (launchctl is in deze opdracht verboden; dit is GEEN launchd).

Leest de echte plist en volgt launchd.plist(5): RunAtLoad start één keer; met KeepAlive {SuccessfulExit: false} start launchd opnieuw
zolang de job met een niet-nul exitcode of door een signaal eindigt, en niet na exit 0. ThrottleInterval is de minimale tijd tussen
twee starts; de proef mag die inkorten met --throttle (de plistwaarde staat in de uitvoer). Na --max-starts stopt het model en meldt
'herstartlus'. ProgramArguments[1] (het geïnstalleerde startscript) wordt vervangen door --script; EnvironmentVariables uit de plist
gelden, aangevuld met --env. Uit veiligheid weigert het model te draaien zonder WERKPLEK_LOG en WERKPLEK_STATUS in --env.

Gebruik: launchd_model.py --plist P --script S [--env K=V ...] [--throttle 0.3] [--max-starts 4] [--timeout 60] --uit resultaat.json
"""
import argparse, json, os, plistlib, signal, subprocess, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--plist", required=True)
ap.add_argument("--script", required=True)
ap.add_argument("--env", action="append", default=[])
ap.add_argument("--throttle", type=float)
ap.add_argument("--max-starts", type=int, default=4)
ap.add_argument("--timeout", type=float, default=60.0)
ap.add_argument("--uit", required=True)
a = ap.parse_args()

pl = plistlib.load(open(a.plist, "rb"))
extra = dict(e.split("=", 1) for e in a.env)
if not {"WERKPLEK_LOG", "WERKPLEK_STATUS"} <= extra.keys():
    sys.exit("launchd_model: WERKPLEK_LOG en WERKPLEK_STATUS zijn verplicht (nooit naar de echte logs schrijven)")
env = dict(pl.get("EnvironmentVariables", {}), **extra)
args = list(pl["ProgramArguments"])
args[1] = a.script
keep = pl.get("KeepAlive")
throttle_plist = pl.get("ThrottleInterval", 10)
throttle = throttle_plist if a.throttle is None else a.throttle


def herstart(rc: int) -> bool:
    """launchd.plist(5): KeepAlive true = altijd; dict met SuccessfulExit=false = alleen na een niet-succesvolle exit (niet-nul of signaal)."""
    if keep is True:
        return True
    if isinstance(keep, dict) and keep.get("SuccessfulExit") is False:
        return rc != 0
    return False


starts, eind, reden = [], time.time() + a.timeout, "gestopt"
while pl.get("RunAtLoad") or starts:
    if len(starts) >= a.max_starts:
        reden = "herstartlus"
        break
    t0 = time.time()
    p = subprocess.Popen(args, env=env, cwd=pl.get("WorkingDirectory", "/"), stdin=subprocess.DEVNULL)
    try:
        rc = p.wait(timeout=max(0.1, eind - time.time()))
    except subprocess.TimeoutExpired:
        p.kill(); p.wait()
        starts.append({"pid": p.pid, "rc": "draait nog (time-out model)"})
        reden = "draait"
        break
    starts.append({"pid": p.pid, "rc": rc, "signaal": signal.Signals(-rc).name if rc < 0 else None, "duur": round(time.time() - t0, 2)})
    print(f"launchd_model: start {len(starts)} pid {p.pid} eindigde met {'signaal ' + signal.Signals(-rc).name if rc < 0 else 'exit ' + str(rc)}", flush=True)
    if not herstart(rc):
        reden = "gestopt"
        break
    time.sleep(max(0.0, t0 + throttle - time.time()))
uit = {"starts": starts, "aantal_starts": len(starts), "einde": reden, "KeepAlive": keep, "ThrottleInterval_plist": throttle_plist,
       "throttle_gebruikt": throttle}
json.dump(uit, open(a.uit, "w"), indent=1)
print("launchd_model:", json.dumps({k: uit[k] for k in ("aantal_starts", "einde", "KeepAlive", "ThrottleInterval_plist")}), flush=True)
