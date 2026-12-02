#!/usr/bin/env python3
"""unit_toets.py (ax42-8812-498ed08d): toetst werkplek-8812.service en srv-studio-code-werkplek.mount statisch tegen de Astra-checklist
'systemd-unit' (astra-vooraf-8812-systemd), de paden van ax42-8812 en de scheiding code/data van 498ed08d. Werkt zonder systemd (Mac); op
de AX42 komt daar systemd-analyze verify bij (installeer-ax42-8812.sh stap 12).

Gebruik: python3 -I proeven/unit_toets.py <service> <mount> [<werkplek_server.py> <werkplek_ax42_start.py>]
Drukt per eis 'OK <eis>' of 'ROOD <eis>: <reden>' af. Exit 0 = alle eisen OK, 1 = minstens één ROOD, 2 = verkeerd gebruik.
"""
import re
import sys
from pathlib import Path

BASIS = "/srv/studio"
OVERLAY = f"{BASIS}/code/werkplek"
WERK = f"{OVERLAY}/trends-v2b"
CODELAAG = f"{BASIS}/code/werkplek-498ed08d"
LAAG = f"{BASIS}/code/werkplek-ax42/laag"
START = f"{BASIS}/code/werkplek-ax42/start/werkplek_ax42_start.py"
BOVEN = f"{BASIS}/data/werkplek/boven"
SEO = f"{BASIS}/data/werkplek/seo-inbox"
PY = f"{BASIS}/code/venv-werkplek/bin/python"
TMP = f"{BASIS}/tmp/werkplek"
OVERLAYWERK = f"{BASIS}/tmp/werkplek-overlay"
SRV = re.compile(r"/srv/[^\s:,]*")
GEHEIM = re.compile(r"(?i)key|token|secret|geheim|sleutel|passw|gemini|credential")


def lees_unit(p):
    secties, sectie = {}, None
    for regel in Path(p).read_text(encoding="utf-8").splitlines():
        r = regel.strip()
        if not r or r.startswith(("#", ";")):
            continue
        if r.startswith("[") and r.endswith("]"):
            sectie = r[1:-1]
            secties.setdefault(sectie, [])
            continue
        k, _, v = r.partition("=")
        secties.setdefault(sectie, []).append((k.strip(), v.strip()))
    return secties


def waarden_van(paren):
    w = {}
    for k, v in paren:
        w.setdefault(k, []).append(v)
    return w


def toets(service, mount, server=None, starter=None):
    s, m = lees_unit(service), lees_unit(mount)
    svc, unit, mnt = waarden_van(s.get("Service", [])), waarden_van(s.get("Unit", [])), waarden_van(m.get("Mount", []))
    een = lambda w, k: w[k][-1] if k in w else None  # noqa: E731 (systemd: de laatste toewijzing telt)
    uit = []

    def eis(naam, goed, reden=""):
        uit.append((naam, bool(goed), reden))

    # dienst
    eis("User=studio en Group=studio (niet root; eigenaar van /srv/studio, 750)", een(svc, "User") == "studio" and een(svc, "Group") == "studio",
        f"User={een(svc, 'User')} Group={een(svc, 'Group')}")
    eis("WorkingDirectory= = trends-v2b in de overlay", een(svc, "WorkingDirectory") == WERK, f"WorkingDirectory={een(svc, 'WorkingDirectory')}")
    start = (een(svc, "ExecStart") or "").split()
    eis("ExecStart= vastgepinde python + starter + ongewijzigde server in de overlay + 8812",
        start == [PY, START, f"{WERK}/werkplek_server.py", "8812"], f"ExecStart={' '.join(start)}")
    eis("Type=simple (MainPID = de server zelf)", een(svc, "Type") in (None, "simple"), f"Type={een(svc, 'Type')}")
    eis("Restart=on-failure", een(svc, "Restart") == "on-failure", f"Restart={een(svc, 'Restart')}")
    eis("RestartPreventExitStatus= bevat 78", "78" in (een(svc, "RestartPreventExitStatus") or "").split(),
        f"RestartPreventExitStatus={een(svc, 'RestartPreventExitStatus')}")
    for k, v in (("NoNewPrivileges", "yes"), ("PrivateTmp", "yes"), ("ProtectSystem", "strict"), ("ProtectHome", "yes")):
        eis(f"{k}={v}", een(svc, k) == v, f"{k}={een(svc, k)}")
    rw = [p for v in svc.get("ReadWritePaths", []) for p in v.split()]
    eis("ReadWritePaths= alleen de overlay, de seo-inbox en tmp/werkplek", rw == [OVERLAY, SEO, TMP], f"ReadWritePaths={rw}")
    eis("geen schrijfrecht direct op code- of datalaag", not any(p.startswith((CODELAAG, BOVEN, LAAG)) for p in rw), f"ReadWritePaths={rw}")
    cred = svc.get("LoadCredential", [])
    eis("LoadCredential=gemini:/etc/werkplek-8812/gemini", cred == ["gemini:/etc/werkplek-8812/gemini"], f"LoadCredential={cred}")
    omgeving = " ".join(svc.get("Environment", []))
    eis("geen geheimen in Environment=", not GEHEIM.search(omgeving), f"Environment={omgeving}")
    eis("Environment= zet TMPDIR=/srv/studio/tmp/werkplek en PYTHONDONTWRITEBYTECODE=1 (geen __pycache__ in de staat)",
        f"TMPDIR={TMP}" in omgeving.split() and "PYTHONDONTWRITEBYTECODE=1" in omgeving.split(), f"Environment={omgeving}")
    eis("geen EnvironmentFile=, PassEnvironment= of SetCredential=",
        not {"EnvironmentFile", "PassEnvironment", "SetCredential", "SetCredentialEncrypted"} & set(svc), "aanwezig")
    eis("Requires= en After= de overlay-mount", "srv-studio-code-werkplek.mount" in " ".join(unit.get("Requires", []))
        and "srv-studio-code-werkplek.mount" in " ".join(unit.get("After", [])), f"Requires={unit.get('Requires')} After={unit.get('After')}")
    eis("WantedBy=multi-user.target (dienst)", ("WantedBy", "multi-user.target") in s.get("Install", []), "Install/WantedBy ontbreekt")
    # mount
    eis("mount: Where= = /srv/studio/code/werkplek en de bestandsnaam volgt uit Where=",
        een(mnt, "Where") == OVERLAY and Path(mount).name == "srv-studio-code-werkplek.mount", f"Where={een(mnt, 'Where')} naam={Path(mount).name}")
    eis("mount: Type=overlay", een(mnt, "Type") == "overlay", f"Type={een(mnt, 'Type')}")
    opties = dict(o.partition("=")[::2] for o in (een(mnt, "Options") or "").split(","))
    eis("mount: lowerdir = AX42-laag boven de codelaag 498ed08d", opties.get("lowerdir") == f"{LAAG}:{CODELAAG}", f"lowerdir={opties.get('lowerdir')}")
    eis("mount: upperdir = /srv/studio/data/werkplek/boven (staat in data, B2)", opties.get("upperdir") == BOVEN, f"upperdir={opties.get('upperdir')}")
    eis("mount: workdir in /srv/studio/tmp (niet in data, niet in B2)", opties.get("workdir") == OVERLAYWERK, f"workdir={opties.get('workdir')}")
    eis("mount: nosuid en nodev", "nosuid" in opties and "nodev" in opties, f"Options={een(mnt, 'Options')}")
    eis("mount: WantedBy=multi-user.target", ("WantedBy", "multi-user.target") in m.get("Install", []), "Install/WantedBy ontbreekt")
    # alle /srv-paden
    paden = [x for sec in (s, m) for paren in sec.values() for _, v in paren for x in SRV.findall(v)]
    buiten = [x for x in paden if not x.startswith(BASIS + "/") or x.startswith("/srv/bouwproef")]
    eis("alle /srv-paden in beide units onder /srv/studio/ (niets onder /srv/bouwproef)", paden and not buiten, f"buiten: {buiten}")
    if server:
        bron = Path(server).read_text(encoding="utf-8")
        eis("server: CONFIGFOUT = exit 78", "sys.exit(78)" in bron, "sys.exit(78) niet gevonden")
        binden = bron.find('ThreadingHTTPServer(("127.0.0.1", poort), Handler)')
        werkers = bron.find("start_verwerkers(threading.Event())")
        eis("server: luistert alleen op 127.0.0.1 en bindt vóór de werkers", 0 < binden < werkers, f"binden@{binden} werkers@{werkers}")
        eis("server: staat naast zichzelf (HIER = map van __file__), dus de overlay is nodig",
            "HIER = Path(__file__).resolve().parent" in bron, "HIER-regel niet gevonden")
    if starter:
        bron = Path(starter).read_text(encoding="utf-8")
        eis("starter: sleutel uit $CREDENTIALS_DIRECTORY/gemini, leeg of onleesbaar = exit 78",
            '(Path(d) / "gemini")' in bron and "sys.exit(78)" in bron, "credentialkoppeling ontbreekt")
        eis("starter: server via runpy als __main__ (ongewijzigd bestand)", 'runpy.run_path(str(server), run_name="__main__")' in bron,
            "runpy-aanroep ontbreekt")
    return uit


if __name__ == "__main__":
    if len(sys.argv) not in (3, 5):
        print(__doc__)
        sys.exit(2)
    rood = 0
    for naam, goed, reden in toets(*sys.argv[1:]):
        print(f"OK {naam}" if goed else f"ROOD {naam}: {reden}")
        rood += not goed
    print(f"unit_toets: {rood} rood")
    sys.exit(1 if rood else 0)
