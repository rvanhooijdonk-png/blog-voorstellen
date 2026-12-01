#!/usr/bin/env python3
"""unit_toets.py (ax42-8812): toetst werkplek-8812.service statisch tegen de Astra-checklist 'systemd-unit' (astra-vooraf-8812-systemd)
en de opdracht ax42-8812. Werkt zonder systemd (Mac); op de AX42 komt daar systemd-analyze verify bij (installeer-ax42-8812.sh stap 11).

Gebruik: python3 -I proeven/unit_toets.py <unitbestand> [<werkplek_server.py>]
Drukt per eis 'OK <eis>' of 'ROOD <eis>: <reden>' af. Exit 0 = alle eisen OK, 1 = minstens één ROOD, 2 = verkeerd gebruik.
"""
import re
import sys
from pathlib import Path

DATA = "/srv/werkplek-8812/rij-artikelen/trends-v2b"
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


def toets(unit, server=None):
    s = lees_unit(unit)
    svc = s.get("Service", [])
    waarden = {}
    for k, v in svc:
        waarden.setdefault(k, []).append(v)
    een = lambda k: waarden[k][-1] if k in waarden else None  # noqa: E731 (systemd: de laatste toewijzing telt)
    uit = []

    def eis(naam, goed, reden=""):
        uit.append((naam, bool(goed), reden))

    gebruiker = een("User")
    eis("User= eigen niet-root gebruiker", gebruiker and gebruiker not in ("root", "0"), f"User={gebruiker}")
    eis("Group= gezet", een("Group"), "Group ontbreekt")
    eis("WorkingDirectory= = datamap op de AX42", een("WorkingDirectory") == DATA, f"WorkingDirectory={een('WorkingDirectory')}")
    start = (een("ExecStart") or "").split()
    eis("ExecStart= vastgepinde python + server + poort 8812",
        len(start) == 3 and start[0] == "/srv/werkplek-8812/venv/bin/python" and start[1] == f"{DATA}/werkplek_server.py" and start[2] == "8812",
        f"ExecStart={' '.join(start)}")
    eis("Type=simple (MainPID = de server zelf)", een("Type") in (None, "simple"), f"Type={een('Type')}")
    eis("Restart=on-failure", een("Restart") == "on-failure", f"Restart={een('Restart')}")
    eis("RestartPreventExitStatus= bevat 78 (CONFIGFOUT geeft geen herstartlus)", "78" in (een("RestartPreventExitStatus") or "").split(),
        f"RestartPreventExitStatus={een('RestartPreventExitStatus')}")
    eis("NoNewPrivileges=yes", een("NoNewPrivileges") in ("yes", "true", "1"), f"NoNewPrivileges={een('NoNewPrivileges')}")
    eis("PrivateTmp=yes", een("PrivateTmp") in ("yes", "true", "1"), f"PrivateTmp={een('PrivateTmp')}")
    eis("ProtectSystem=strict", een("ProtectSystem") == "strict", f"ProtectSystem={een('ProtectSystem')}")
    eis("ProtectHome=yes (code en data staan onder /srv)", een("ProtectHome") in ("yes", "true", "1"), f"ProtectHome={een('ProtectHome')}")
    rw = [p for v in waarden.get("ReadWritePaths", []) for p in v.split()]
    eis("ReadWritePaths= alleen de datamap", rw == [DATA], f"ReadWritePaths={rw}")
    ro = [p for v in waarden.get("ReadOnlyPaths", []) for p in v.split()]
    eis("ReadOnlyPaths= server en conf in de datamap", sorted(ro) == sorted([f"{DATA}/werkplek_server.py", f"{DATA}/werkplek-code.conf"]),
        f"ReadOnlyPaths={ro}")
    cred = waarden.get("LoadCredential", [])
    eis("LoadCredential=gemini:<absoluut pad buiten de datamap>",
        len(cred) == 1 and cred[0].startswith("gemini:/") and not cred[0][7:].startswith(DATA), f"LoadCredential={cred}")
    omgeving = " ".join(waarden.get("Environment", []))
    eis("geen geheimen in Environment=", not GEHEIM.search(omgeving), f"Environment={omgeving}")
    eis("geen EnvironmentFile= of PassEnvironment=", "EnvironmentFile" not in waarden and "PassEnvironment" not in waarden,
        "EnvironmentFile/PassEnvironment aanwezig")
    eis("geen SetCredential= (sleutel niet in de unit)", "SetCredential" not in waarden and "SetCredentialEncrypted" not in waarden,
        "SetCredential aanwezig")
    eis("WantedBy=multi-user.target", ("WantedBy", "multi-user.target") in s.get("Install", []), "Install/WantedBy ontbreekt")
    if server:
        bron = Path(server).read_text(encoding="utf-8")
        eis("server: CONFIGFOUT = exit 78 (past bij RestartPreventExitStatus)", "sys.exit(78)" in bron, "sys.exit(78) niet gevonden")
        binden = bron.find('ThreadingHTTPServer(("127.0.0.1", poort), Handler)')
        werkers = bron.find("start_verwerkers(threading.Event())")
        eis("server: luistert alleen op 127.0.0.1 en bindt vóór de werkers", 0 < binden < werkers, f"binden@{binden} werkers@{werkers}")
        eis("server: leest de sleutel uit $CREDENTIALS_DIRECTORY/gemini", 'Path(d) / "gemini"' in bron and "beeld.sleutel = " in bron,
            "credentialkoppeling ontbreekt")
    return uit


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        sys.exit(2)
    rood = 0
    for naam, goed, reden in toets(*sys.argv[1:]):
        print(f"OK {naam}" if goed else f"ROOD {naam}: {reden}")
        rood += not goed
    print(f"unit_toets: {rood} rood")
    sys.exit(1 if rood else 0)
