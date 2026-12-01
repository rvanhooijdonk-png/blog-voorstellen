#!/usr/bin/env python3
"""draai_proeven.py (ax42-8812): de proeven van het systemd-pakket op de Mac, zonder systemd, zonder ssh en zonder 8812 te raken.

  python3 -I proeven/draai_proeven.py --alle            alle proeven
  python3 -I proeven/draai_proeven.py --proef unit      één proef (herhaalbaar: --proef unit --proef migratie)

Proeven: syntaxis, droog, unit, migratie, credential, terugval. Elke proef schrijft proeven/<naam>.log; dat log noemt de proefnaam en
eindigt op 'exitcode: <n>'. Elke proef bouwt zijn eigen fixture in een tijdelijke map (TMPDIR) en leegt die na afloop (bestanden eerst
op 0 bytes, dan weg). Er blijft geen proces achter: een luisterende socket voor een negatieve proef wordt binnen de proef gesloten.
Exit 0 = alle gekozen proeven groen, 1 = minstens één rood, 2 = verkeerd gebruik.
"""
import argparse
import hashlib
import io
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

PAKKET = Path(__file__).resolve().parent.parent
PROEVEN = PAKKET / "proeven"
MAC_PY = Path("/Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python")
MAC_CODE = Path("/Users/richardvanhooijdonk/Developer/trend-pipeline/.claude/worktrees/studio2-20260928")
COMMIT = "ce5d9fc83bbaeae3f3f2277ab6609b77e16ca4a3"
SCRIPTS = ("installeer-ax42-8812.sh", "migratie-longread-nl.sh", "terugval-ax42-8812.sh")
NEPSLEUTEL = "proefsleutel-ax42-8812-NIETECHT-7f3a9c"


class Log:
    def __init__(self, naam):
        self.naam, self.regels, self.fouten = naam, [], 0
        self.regel(f"PROEF {naam} start {time.strftime('%Y-%m-%d %H:%M:%S')} pakket {PAKKET}")

    def regel(self, tekst=""):
        self.regels.append(tekst)

    def eis(self, wat, goed, extra=""):
        self.regel(f"{'OK  ' if goed else 'FOUT'} {wat}{(' | ' + extra) if extra else ''}")
        self.fouten += not goed
        return goed

    def sluit(self):
        code = 1 if self.fouten else 0
        self.regel(f"PROEF {self.naam} {'GROEN' if not code else 'ROOD'}: {self.fouten} fout(en)")
        self.regel(f"exitcode: {code}")
        (PROEVEN / f"{self.naam}.log").write_text("\n".join(self.regels) + "\n", encoding="utf-8")
        return code


def draai(log, cmd, env=None, cwd=None, toon=True):
    """Draait cmd (lijst), zet commando, uitvoer en exit in het log; geeft (exit, uitvoer)."""
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd, timeout=300)
    uit = r.stdout + r.stderr
    log.regel(f"$ {' '.join(str(c) for c in cmd)}")
    if toon:
        log.regels += [f"  | {x}" for x in uit.splitlines()]
    log.regel(f"  -> exit {r.returncode}")
    return r.returncode, uit


def tmpmap(naam):
    return Path(tempfile.mkdtemp(prefix=f"ax42-{naam}-", dir=os.environ.get("TMPDIR")))


def leeg_weg(p):
    """Tijdelijke proefdata: eerst schrijfbaar, dan elk bestand op 0 bytes (': >'), dan weg."""
    if not p.exists():
        return
    for d, mappen, bestanden in os.walk(p):
        os.chmod(d, 0o700)
        for b in bestanden:
            f = Path(d) / b
            if not f.is_symlink():
                os.chmod(f, 0o600)
                f.write_bytes(b"")
    shutil.rmtree(p)


def boom_sha(wortel):
    """Eigen, onafhankelijke telling: relatief pad -> sha256 / 'link:<doel>' / 'map' (niet via migratie_hulp.py)."""
    uit = {}
    for d, mappen, bestanden in os.walk(wortel):
        for n in mappen + bestanden:
            p = Path(d) / n
            rel = str(p.relative_to(wortel))
            if p.is_symlink():
                uit[rel] = "link:" + os.readlink(p)
            elif p.is_dir():
                uit[rel] = f"map {stat.S_IMODE(p.stat().st_mode):o}"
            else:
                uit[rel] = hashlib.sha256(p.read_bytes()).hexdigest() + f" {stat.S_IMODE(p.stat().st_mode):o}"
    return uit


def vrije_poort():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


CODEPIN = "/srv/studio/code/trend-pipeline"


def env_bestand(map_, origin="https://werkplek.voorbeeld.nl", commit=COMMIT, extra="", code=CODEPIN):
    p = map_ / "werkplek-8812.env"
    tekst = (PAKKET / "werkplek-8812.env.voorbeeld").read_text().replace("https://werkplek.<domein>", origin).replace("<commit-sha>", commit)
    assert f"WERKPLEK_CODE={CODEPIN}\n" in tekst
    tekst = tekst.replace(f"WERKPLEK_CODE={CODEPIN}\n", f"WERKPLEK_CODE={code}\n")
    p.write_text(tekst + extra)
    return p


def maak_fixture(wortel, ax42=False):
    """Kleine rij-artikelen-boom met de kernbestanden van longread-nl, media, makeruitvoer, een symlink, een lege map en een spatie."""
    t = wortel / "trends-v2b"
    for d in ("uitingen", "werkplek-media/schets", "a2-fotos", "topbeeld/ref", "leeg"):
        (t / d).mkdir(parents=True)
    (t / "werkplek-keten.json").write_text('{"artikel": {"sha": "abc"}, "media": {"x": {"src": "werkplek-media/schets/a.png"}},'
                                           ' "uit": "/uit/video/uit-1.mp4", "weg": "a2-fotos/bestaat-niet.jpg"}')
    (t / "werkplek-stand.json").write_text('{"stand": {"creatie": {"titel": "AI-trends 2027"}}}')
    (t / "v5_writer.json").write_text('{"article": {"blocks": []}, "metadata": {"title": "AI-trends 2027"}}')
    (t / "werkplek-taken.jsonl").write_text('{"id": "T1"}\n')
    (t / "werkplek-kosten.json").write_text('{"boekingen": []}')
    (t / ".werkplek-sessies").write_text("sessie-fixture\n")
    os.chmod(t / ".werkplek-sessies", 0o600)
    (t / "uitingen" / "social-nl.json").write_text('{"beeld": "a2-fotos/foto-2.jpg", "ref": "topbeeld/ref/r.png"}')
    (t / "werkplek-media" / "schets" / "a.png").write_bytes(bytes(range(256)) * 40)
    (t / "a2-fotos" / "foto 1.jpg").write_bytes(b"\xff\xd8" + os.urandom(3000))
    (t / "a2-fotos" / "foto-2.jpg").write_bytes(b"\xff\xd8" + os.urandom(1000))
    (t / "topbeeld" / "ref" / "r.png").write_bytes(b"\x89PNG" + os.urandom(500))
    os.symlink("schets/a.png", t / "werkplek-media" / "laatste.png")
    (t / "werkplek_server.py").write_text("# fixture: " + ("ax42-server" if ax42 else "mac-server") + "\n")
    (t / "werkplek-code.conf").write_text("CODE=" + (CODEPIN if ax42 else "/Users/x/studio2") + "\n")
    if ax42:
        (t / "werkplek_server.py.voor-ax42").write_text("# fixture: mac-server\n")
        (t / "werkplek-code.conf.voor-ax42").write_text("CODE=/Users/x/studio2\n")
        (t / "werkplek-taken.jsonl").write_text('{"id": "T1"}\n{"id": "T2-op-de-ax42"}\n')
    for maker, naam in (("video", "uit-1.mp4"), ("ebook", "boek.pdf")):
        (wortel / maker / "uit").mkdir(parents=True)
        (wortel / maker / "uit" / naam).write_bytes(os.urandom(2048))
    (wortel / "video" / "werkmap-niet-mee.txt").write_text("valt buiten <maker>/uit\n")


def alleen_lezen(p, aan=True):
    for d, mappen, bestanden in os.walk(p):
        for n in bestanden:
            f = Path(d) / n
            if not f.is_symlink():
                os.chmod(f, stat.S_IMODE(f.stat().st_mode) & ~0o222 if aan else stat.S_IMODE(f.stat().st_mode) | 0o200)
        os.chmod(d, stat.S_IMODE(os.stat(d).st_mode) & ~0o222 if aan else stat.S_IMODE(os.stat(d).st_mode) | 0o200)


# ---------------------------------------------------------------------------------------------------------------------------------- proeven

def proef_syntaxis(log):
    for s in SCRIPTS:
        rc, _ = draai(log, ["/bin/bash", "-n", str(PAKKET / s)])
        log.eis(f"bash -n {s} (macOS /bin/bash 3.2)", rc == 0)
        eerste = (PAKKET / s).read_text().splitlines()[0]
        log.eis(f"{s}: shebang #!/usr/bin/env bash", eerste == "#!/usr/bin/env bash", eerste)
    rc, uit = draai(log, ["/bin/bash", "--version"])
    log.eis("bash-versie vastgelegd", rc == 0, uit.splitlines()[0] if uit else "")
    sc = shutil.which("shellcheck")
    if sc:
        rc, _ = draai(log, [sc, "-s", "bash", *[str(PAKKET / s) for s in SCRIPTS]])
        log.eis("shellcheck", rc == 0)
    else:
        log.regel("NVT shellcheck: niet geïnstalleerd op deze Mac (which shellcheck leeg); bash -n en de gedragsproeven hieronder tellen")
    for p in ("migratie_hulp.py", "server/werkplek_server.py", "proeven/unit_toets.py", "proeven/maak_bron_sha.py", "proeven/draai_proeven.py"):
        try:
            compile((PAKKET / p).read_text(encoding="utf-8"), p, "exec")
            log.eis(f"python compileert (zonder __pycache__): {p}", True)
        except SyntaxError as e:
            log.eis(f"python compileert: {p}", False, str(e))
    rc, uit = draai(log, [sys.executable, "-I", str(PROEVEN / "maak_bron_sha.py"), "--controleer"])
    log.eis("BRON-SHA256SUMS klopt met de pakketbestanden", rc == 0, uit.strip())
    t = tmpmap("syntaxis")
    try:
        kapot = t / "kapot.sh"
        kapot.write_text((PAKKET / "installeer-ax42-8812.sh").read_text().replace("\nfi\n", "\n", 1))
        rc, _ = draai(log, ["/bin/bash", "-n", str(kapot)])
        log.eis("negatief: bash -n keurt een kopie met een weggehaalde 'fi' af", rc != 0)
    finally:
        leeg_weg(t)


def proef_droog(log):
    t = tmpmap("droog")
    try:
        env = env_bestand(t)
        voor = {p: os.path.exists(p) for p in ("/srv/studio", "/srv/werkplek-8812", "/etc/werkplek-8812", "/etc/systemd/system/werkplek-8812.service")}
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env)])
        log.eis("installeer --droog (standaard) exit 0", rc == 0)
        log.eis("17 stappen getoond", sum(r.startswith("STAP ") for r in uit.splitlines()) == 17)
        log.eis("bron-sha: alle zeven pakketbestanden 'ok'", uit.count("\n   ok ") == 7)
        log.eis("droog voert niets uit (geen ECHT>)", "ECHT>" not in uit)
        log.eis("eindregel DROOG KLAAR ... niets gewijzigd", "DROOG KLAAR" in uit and "niets gewijzigd" in uit)
        log.eis("conf toont ORIGIN en CODE uit de env", "     | ORIGIN=https://werkplek.voorbeeld.nl" in uit
                and f"     | CODE={CODEPIN}" in uit)
        # ax42-8812-paden: elk /srv-pad in de droog-uitvoer ligt onder /srv/studio/; buiten /srv alleen de credential en de unit in /etc
        srv = sorted(set(re.findall(r"/srv/[^\s:'\")(,;]*", uit)))
        log.regel("droog: /srv-paden in de uitvoer: " + " ".join(srv))
        log.eis("droog: alle /srv-paden onder /srv/studio/ (geen /srv/bouwproef, geen /srv/werkplek-8812)",
                srv and all(x == "/srv/studio" or x.startswith("/srv/studio/") for x in srv),
                f"buiten: {[x for x in srv if x != '/srv/studio' and not x.startswith('/srv/studio/')]}")
        nodig = ("/srv/studio/code/werkplek", "/srv/studio/code/werkplek/trends-v2b", "/srv/studio/code/werkplek/trends-v2b/werkplek_server.py",
                 "/srv/studio/code/venv-werkplek/bin/python", "/srv/studio/code/trend-pipeline", "/srv/studio/tmp/werkplek",
                 "/srv/studio/data/werkplek")
        log.eis("droog: toont werkplek (code + staat), venv, codepin, tmp en de ongebruikte datamap", all(n in srv for n in nodig),
                f"ontbreekt: {[n for n in nodig if n not in srv]}")
        log.eis("droog: basis studio 750 getoond", "PAD basis       /srv/studio (eigenaar studio, 750)" in uit)
        etc = sorted(set(re.findall(r"/etc/[^\s:'\")(,;]*", uit)))
        log.eis("droog: buiten /srv alleen /etc/werkplek-8812/gemini en de unit", set(etc) <= {"/etc/werkplek-8812/gemini",
                "/etc/systemd/system/werkplek-8812.service"}, f"/etc: {etc}")
        log.eis("geen /srv/studio, /srv/werkplek-8812, /etc/werkplek-8812 of unit aangemaakt",
                voor == {p: os.path.exists(p) for p in voor} and not any(voor.values()))
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env), "--droog"])
        log.eis("installeer --droog expliciet exit 0", rc == 0 and "DROOG KLAAR" in uit)
        # negatieve gevallen
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(PAKKET / "werkplek-8812.env.voorbeeld")])
        log.eis("negatief: niet ingevulde env.voorbeeld -> exit 1 (plaatshouder)", rc == 1 and "plaatshouder" in uit)
        for origin, wat in (("https://Werkplek.voorbeeld.nl", "hoofdletters"), ("https://werkplek.voorbeeld.nl/", "slash"),
                            ("https://werkplek.voorbeeld.nl:443", "poort"), ("http://werkplek.voorbeeld.nl", "http")):
            rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env_bestand(t, origin=origin))])
            log.eis(f"negatief: ORIGIN met {wat} -> exit 1", rc == 1 and "heeft niet de vorm" in uit)
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env_bestand(t, commit="ce5d9fc"))])
        log.eis("negatief: korte commit -> exit 1", rc == 1 and "40 hex" in uit)
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env",
                              str(env_bestand(t, extra=f"GEMINI_API_KEY={NEPSLEUTEL}\n"))])
        log.eis("negatief: sleutel in de env -> exit 1 (onbekende sleutel)", rc == 1 and "onbekende sleutel in" in uit)
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env_bestand(t)), "--echt"])
        log.eis("negatief: --echt op de Mac -> exit 1 (geen systemd)", rc == 1 and "geen systemd op deze host" in uit)
        for code, wat in (("/srv/bouwproef/spiegel/trend-pipeline", "onder /srv/bouwproef"), ("/srv/werkplek-8812/code/trend-pipeline", "oud pad"),
                          ("/srv/studio/tmp/trend-pipeline", "niet onder code/"), ("/srv/studio/code/../../bouwproef/spiegel/tp", "via ..")):
            rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env_bestand(t, code=code))])
            log.eis(f"negatief: WERKPLEK_CODE {wat} -> stap 2 ROOD", rc == 1 and "AFGEBROKEN bij stap 2" in uit)
        env = env_bestand(t)  # env_bestand schrijft steeds hetzelfde bestand: terug naar de geldige env voor de proeven hieronder
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "installeer-ax42-8812.sh"), "--env", str(env), "--vals"])
        log.eis("negatief: onbekende optie -> exit 2", rc == 2)
        kopie = t / "pakket"
        kopie.mkdir()
        for f in ("BRON-SHA256SUMS", "installeer-ax42-8812.sh", "migratie-longread-nl.sh", "migratie_hulp.py", "terugval-ax42-8812.sh",
                  "werkplek-8812.service", "werkplek-8812.env.voorbeeld", "server/werkplek_server.py"):
            (kopie / f).parent.mkdir(exist_ok=True)
            shutil.copy2(PAKKET / f, kopie / f)
        srv = kopie / "server" / "werkplek_server.py"
        b = bytearray(srv.read_bytes()); b[100] ^= 1; srv.write_bytes(bytes(b))
        rc, uit = draai(log, ["/bin/bash", str(kopie / "installeer-ax42-8812.sh"), "--env", str(env)])
        log.eis("negatief: één bit anders in de serverkopie -> stap 1 ROOD (bron-sha)", rc == 1 and "AFGEBROKEN bij stap 1" in uit
                and "sha256 wijkt af voor server/werkplek_server.py" in uit)
        u = kopie / "werkplek-8812.service"
        u.write_text(u.read_text().replace("User=studio", "User=root"))
        shutil.copy2(PAKKET / "server" / "werkplek_server.py", srv)
        m = kopie / "BRON-SHA256SUMS"
        m.write_text("".join(f"{hashlib.sha256((kopie / f).read_bytes()).hexdigest()}  {f}\n"
                             for f in [r.split("  ", 1)[1] for r in m.read_text().splitlines()]))
        log.regel("kopie: User=studio -> User=root in de unit en BRON-SHA256SUMS van de kopie bijgewerkt (stap 1 blijft groen)")
        rc, uit = draai(log, ["/bin/bash", str(kopie / "installeer-ax42-8812.sh"), "--env", str(env)])
        log.eis("negatief: unit met User=root (sha's bijgewerkt) -> stap 3 ROOD (unit en script lopen uiteen)",
                rc == 1 and "AFGEBROKEN bij stap 3" in uit and "User=studio" in uit)
        u.write_text((PAKKET / "werkplek-8812.service").read_text().replace("\nUMask=0027\n", "\nUMask=0027\nBindReadOnlyPaths=/srv/bouwproef/spiegel\n"))
        m.write_text("".join(f"{hashlib.sha256((kopie / f).read_bytes()).hexdigest()}  {f}\n"
                             for f in [r.split("  ", 1)[1] for r in m.read_text().splitlines()]))
        log.regel("kopie: unit met BindReadOnlyPaths=/srv/bouwproef/spiegel en bijgewerkte BRON-SHA256SUMS")
        rc, uit = draai(log, ["/bin/bash", str(kopie / "installeer-ax42-8812.sh"), "--env", str(env)])
        log.eis("negatief: unit met een /srv-pad buiten /srv/studio -> stap 3 ROOD", rc == 1 and "AFGEBROKEN bij stap 3" in uit
                and "buiten /srv/studio: /srv/bouwproef/spiegel" in uit)
    finally:
        leeg_weg(t)


def proef_unit(log):
    rc, uit = draai(log, [sys.executable, "-I", str(PROEVEN / "unit_toets.py"), str(PAKKET / "werkplek-8812.service"),
                          str(PAKKET / "server" / "werkplek_server.py")])
    log.eis("unit_toets: alle eisen OK (23)", rc == 0 and uit.count("\nOK ") + uit.startswith("OK ") == 23 and "ROOD" not in uit)
    if shutil.which("systemd-analyze"):
        rc, uit = draai(log, ["systemd-analyze", "verify", str(PAKKET / "werkplek-8812.service")])
        log.eis("systemd-analyze verify", rc == 0)
    else:
        log.regel("NVT systemd-analyze verify: geen systemd op de Mac; draait op de AX42 in installeer-ax42-8812.sh stap 11")
    t = tmpmap("unit")
    try:
        basis = (PAKKET / "werkplek-8812.service").read_text()
        for naam, oud, nieuw, verwacht in (
                ("NoNewPrivileges weg", "NoNewPrivileges=yes\n", "", "ROOD NoNewPrivileges=yes"),
                ("User=root", "User=studio", "User=root", "ROOD User= eigen niet-root"),
                ("User=werkplek (geen toegang tot /srv/studio 750)", "User=studio", "User=werkplek", "ROOD User=studio en Group=studio"),
                ("Restart=always", "\nRestart=on-failure\n", "\nRestart=always\n", "ROOD Restart=on-failure"),
                ("78 weg", "\nRestartPreventExitStatus=78\n", "\nRestartPreventExitStatus=\n", "ROOD RestartPreventExitStatus"),
                ("ReadWritePaths=/srv", "ReadWritePaths=/srv/studio/code/werkplek/trends-v2b /srv/studio/tmp/werkplek", "ReadWritePaths=/srv",
                 "ROOD ReadWritePaths= alleen trends-v2b"),
                ("staat naar /srv/bouwproef", "ReadWritePaths=/srv/studio/code/werkplek/trends-v2b /srv/studio/tmp/werkplek",
                 "ReadWritePaths=/srv/studio/code/werkplek/trends-v2b /srv/studio/tmp/werkplek /srv/bouwproef/spiegel/werkplek",
                 "ROOD alle /srv-paden in de unit onder /srv/studio/"),
                ("oude datamap /srv/werkplek-8812", "WorkingDirectory=/srv/studio/code/werkplek/trends-v2b",
                 "WorkingDirectory=/srv/werkplek-8812/rij-artikelen/trends-v2b", "ROOD alle /srv-paden in de unit onder /srv/studio/"),
                ("TMPDIR weg", " TMPDIR=/srv/studio/tmp/werkplek\n", "\n", "ROOD Environment= zet TMPDIR"),
                ("sleutel in Environment", "Environment=PYTHONDONTWRITEBYTECODE=1", f"Environment=GEMINI_API_KEY={NEPSLEUTEL} PYTHONDONTWRITEBYTECODE=1",
                 "ROOD geen geheimen in Environment="),
                ("EnvironmentFile erbij", "UMask=0027", "UMask=0027\nEnvironmentFile=/etc/werkplek-8812/env", "ROOD geen EnvironmentFile="),
                ("ProtectSystem=full", "ProtectSystem=strict", "ProtectSystem=full", "ROOD ProtectSystem=strict"),
                ("PrivateTmp=no", "PrivateTmp=yes", "PrivateTmp=no", "ROOD PrivateTmp=yes"),
                ("LoadCredential weg", "LoadCredential=gemini:/etc/werkplek-8812/gemini\n", "", "ROOD LoadCredential=")):
            assert oud in basis, naam
            f = t / "mutant.service"
            f.write_text(basis.replace(oud, nieuw, 1))
            rc, uit = draai(log, [sys.executable, "-I", str(PROEVEN / "unit_toets.py"), str(f)])
            log.eis(f"negatief: {naam} -> exit 1", rc == 1 and verwacht in uit)
    finally:
        leeg_weg(t)


def proef_migratie(log):
    t = tmpmap("migratie")
    s = None
    try:
        bron, uitmap = t / "mac" / "rij-artikelen", t / "overdracht"
        maak_fixture(bron)
        uitmap.mkdir()
        alleen_lezen(bron)
        voor = boom_sha(bron)
        log.regel(f"fixture: eigen ({bron}); bron alleen-lezen gezet (chmod a-w) zodat elke schrijfpoging zou falen")
        poort = vrije_poort()
        mig = ["/bin/bash", str(PAKKET / "migratie-longread-nl.sh")]
        rc, uit = draai(log, mig + ["bron", str(bron), str(uitmap), "--naam", "proef", "--poort", str(poort)])
        log.eis("bron --droog (standaard) exit 0, niets in de uitmap", rc == 0 and "DROOG KLAAR" in uit and not any(uitmap.iterdir()))
        log.eis("droog: kernbestanden en verwijzingen gemeld", "kern werkplek-keten.json: aanwezig" in uit and "kern .werkplek-sessies: aanwezig" in uit)
        rc, uit = draai(log, mig + ["bron", str(bron), str(uitmap), "--naam", "proef", "--poort", str(poort), "--echt"])
        log.eis("bron --echt exit 0 (BRON KLAAR)", rc == 0 and "BRON KLAAR" in uit)
        log.eis("sha-lijst vóór = ná (GELIJK)", "GELIJK" in uit)
        log.eis("ONTBREEKT explainer/uit en ook social-linkedin/... gemeld, geen fout", "ONTBREEKT explainer/uit" in uit)
        log.eis("verwijzingen: 5 uniek, 1 niet in de lijst (a2-fotos/bestaat-niet.jpg, al zo in de bron)",
                "verwijzingen: 5 uniek uit 4 bestanden; in de lijst 4, niet in de lijst 1" in uit and "a2-fotos/bestaat-niet.jpg" in uit)
        na = boom_sha(bron)
        log.eis(f"bron onaangeroerd: eigen sha-telling vóór = na ({len(voor)} paden)", voor == na)
        lijst = (uitmap / "proef.voor.lijst").read_text().splitlines()
        eigen = {k: v.split()[0] for k, v in voor.items() if not v.startswith(("map", "link:")) and (k.startswith("trends-v2b/") or "/uit/" in k)}
        uit_lijst = {r.split(" ", 4)[4]: r.split()[1] for r in lijst if r.startswith("F ")}
        log.eis(f"lijst = eigen telling van trends-v2b + <maker>/uit ({len(eigen)} bestanden)", eigen == uit_lijst)
        log.eis("symlink apart vastgelegd", "L trends-v2b/werkplek-media/laatste.png -> schets/a.png" in lijst)
        log.eis("lege map en bestand met spatie in de lijst", "D trends-v2b/leeg 555" in lijst and any(r.endswith("a2-fotos/foto 1.jpg") for r in lijst))
        log.eis("werkmap van een maker buiten <maker>/uit niet meegenomen", not any("werkmap-niet-mee" in r for r in lijst))
        log.eis("archief alleen voor de eigenaar leesbaar (sessies)", stat.S_IMODE((uitmap / "proef.tar").stat().st_mode) == 0o600)
        doel = t / "ax42" / "rij-artikelen"
        rc, uit = draai(log, mig + ["doel", str(uitmap / "proef"), str(doel)])
        log.eis("doel --droog exit 0, niets uitgepakt", rc == 0 and "DROOG KLAAR" in uit and not doel.exists())
        rc, uit = draai(log, mig + ["doel", str(uitmap / "proef"), str(doel), "--echt"])
        log.eis("doel --echt exit 0 (DOEL KLAAR)", rc == 0 and "DOEL KLAAR" in uit)
        d = boom_sha(doel)
        verwacht = {k: v for k, v in voor.items() if k.startswith("trends-v2b") or "/uit" in k}
        verwacht = {k: v for k, v in verwacht.items() if k not in ("video", "ebook")}
        d = {k: v for k, v in d.items() if k not in ("video", "ebook")}
        log.eis(f"eigen telling: doel = bron (sha, modus, symlink) voor {len(verwacht)} paden", d == verwacht,
                f"verschil: {sorted(set(d.items()) ^ set(verwacht.items()))[:4]}")
        log.eis(".werkplek-sessies houdt de modus van de bron (400 na chmod a-w; 600 in de echte data)",
                stat.S_IMODE((doel / "trends-v2b" / ".werkplek-sessies").stat().st_mode) == 0o400)
        # negatief
        rc, uit = draai(log, mig + ["doel", str(uitmap / "proef"), str(doel), "--echt"])
        log.eis("negatief: doel bestaat en is niet leeg -> exit 1 (nooit over bestaande data)", rc == 1 and "niet leeg" in uit)
        kapot = t / "kapot"
        kapot.mkdir()
        for e in ("tar", "tar.sha256", "na.lijst", "verwijzingen", "delen"):
            shutil.copy2(uitmap / f"proef.{e}", kapot / f"proef.{e}")
        os.chmod(kapot / "proef.tar", 0o600)
        b = bytearray((kapot / "proef.tar").read_bytes()); b[2000] ^= 1; (kapot / "proef.tar").write_bytes(bytes(b))
        rc, uit = draai(log, mig + ["doel", str(kapot / "proef"), str(t / "doel2"), "--echt"])
        log.eis("negatief: één bit anders in het archief -> stap 2 ROOD, niets uitgepakt", rc == 1 and "AFGEBROKEN bij stap 2" in uit
                and not (t / "doel2").exists())
        f = doel / "trends-v2b" / "werkplek-keten.json"
        os.chmod(f, 0o644)  # het doel kreeg de alleen-lezen-modi van de bron mee
        f.write_text(f.read_text() + " ")
        rc, uit = draai(log, [sys.executable, "-I", str(PAKKET / "migratie_hulp.py"), "lijst", str(doel), str(t / "gewijzigd.lijst"),
                              "--delen", "trends-v2b", "video/uit", "ebook/uit", "social-linkedin/uit", "infographic/uit",
                              "keynote-dias/uit", "explainer/uit"], toon=False)
        rc, uit = draai(log, mig + ["vergelijk", str(uitmap / "proef.na.lijst"), str(t / "gewijzigd.lijst")])
        log.eis("negatief: één byte erbij in het doel -> vergelijk exit 1 VERSCHIL met het pad", rc == 1 and "VERSCHIL" in uit
                and "trends-v2b/werkplek-keten.json" in uit)
        boos = t / "boos.tar"
        with tarfile.open(boos, "w") as tar:
            ti = tarfile.TarInfo("../buiten.txt"); ti.size = 3
            tar.addfile(ti, io.BytesIO(b"abc"))
        rc, uit = draai(log, [sys.executable, "-I", str(PAKKET / "migratie_hulp.py"), "uitpak", str(boos), str(t / "doel3")])
        log.eis("negatief: archief met '../' -> uitpak exit 1, niets buiten de doelmap", rc == 1 and "onveilig pad" in uit
                and not (t / "buiten.txt").exists())
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", 0)); s.listen(1)
        bezet = s.getsockname()[1]
        rc, uit = draai(log, mig + ["bron", str(bron), str(uitmap), "--naam", "proef2", "--poort", str(bezet), "--echt"])
        log.eis(f"negatief: er luistert iets op de schrijverpoort ({bezet}, eigen socket in deze proef) -> stap 1 ROOD",
                rc == 1 and "AFGEBROKEN bij stap 1" in uit and not (uitmap / "proef2.tar").exists())
    finally:
        if s:
            s.close()
        leeg_weg(t)


def proef_credential(log):
    if not (MAC_PY.exists() and (MAC_CODE / "productie" / "fabriek").is_dir()):
        log.eis(f"Mac-venv {MAC_PY} en codemap {MAC_CODE} aanwezig (nodig voor de imports)", False)
        return
    t = tmpmap("credential")
    try:
        srv = t / "trends-v2b"
        srv.mkdir()
        live = Path("/Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen/trends-v2b")
        for m in sorted(live.glob("*.py")):  # de lokale modules die de server importeert (social_verwijzingen, vormpoort, ...); alleen gelezen
            if m.name != "werkplek_server.py":
                shutil.copy2(m, srv / m.name)
        shutil.copy2(PAKKET / "server" / "werkplek_server.py", srv / "werkplek_server.py")
        (srv / "werkplek-code.conf").write_text(f"CODE={MAC_CODE}\nORIGIN=https://werkplek.voorbeeld.nl\n")
        thuis = t / "thuis"
        thuis.mkdir()
        cred = t / "credentials"
        cred.mkdir()
        (cred / "gemini").write_text(NEPSLEUTEL + "\n")
        log.regel(f"fixture: eigen ({t}); server uit het pakket + kopie van de {len(list(srv.glob('*.py'))) - 1} lokale .py-modules uit {live}; nep-HOME zonder ~/.config/stack-secrets/.env en ~/coa/.secrets; nepsleutel, geen echte; "
                  f"geen netwerk- of Gemini-aanroep; -B: geen __pycache__ in {MAC_CODE}")
        basis = {"HOME": str(thuis), "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"}
        alles = []
        rc, uit = draai(log, [str(MAC_PY), "-B", str(srv / "werkplek_server.py"), "--controleer"], env={**basis, "CREDENTIALS_DIRECTORY": str(cred)})
        alles.append(uit)
        log.eis("--controleer met credential: exit 0, 'gemini-credential: aanwezig', origin gelezen",
                rc == 0 and "gemini-credential: aanwezig" in uit and "extra origin: https://werkplek.voorbeeld.nl" in uit)
        driver = ("import os, runpy, sys\n"
                  "sys.path.insert(0, os.path.dirname(sys.argv[1]))  # zoals bij 'python werkplek_server.py': de servermap vooraan\n"
                  "g = runpy.run_path(sys.argv[1], run_name='werkplek_proef')\n"
                  "k = g['beeld'].sleutel()\n"
                  "bestand = open(os.path.join(os.environ['CREDENTIALS_DIRECTORY'], 'gemini')).read().strip()\n"
                  "print('sleutel uit beeld.sleutel() gelijk aan het credentialbestand:', k == bestand)\n"
                  "print('GEMINI_API_KEY in de procesomgeving:', 'GEMINI_API_KEY' in os.environ)\n"
                  "print('sleutelwaarde in een omgevingswaarde:', any(k in v for v in os.environ.values()))\n"
                  "try:\n    g['beeld'].sleutel('ANDERE_SLEUTEL')\n    print('andere sleutel: gevonden')\n"
                  "except SystemExit as e:\n    print('andere sleutel valt terug op de oude route:', str(e).split(' (')[0])\n")
        (t / "driver.py").write_text(driver)
        rc, uit = draai(log, [str(MAC_PY), "-B", str(t / "driver.py"), str(srv / "werkplek_server.py")], env={**basis, "CREDENTIALS_DIRECTORY": str(cred)})
        alles.append(uit)
        log.eis("beeld.sleutel() geeft de credentialwaarde (zonder omgevingsvariabele en zonder sleutelbestand onder HOME)",
                rc == 0 and "gelijk aan het credentialbestand: True" in uit)
        log.eis("geen GEMINI_API_KEY en geen sleutelwaarde in de procesomgeving",
                "GEMINI_API_KEY in de procesomgeving: False" in uit and "sleutelwaarde in een omgevingswaarde: False" in uit)
        log.eis("andere sleutelnamen ongewijzigd via de oude route", "andere sleutel valt terug op de oude route: ANDERE_SLEUTEL niet gevonden" in uit)
        rc, uit = draai(log, [str(MAC_PY), "-B", str(srv / "werkplek_server.py"), "--controleer"], env=basis)
        alles.append(uit)
        log.eis("zonder CREDENTIALS_DIRECTORY (Mac/handmatig): exit 0, 'gemini-credential: geen' (oude route ongewijzigd)",
                rc == 0 and "gemini-credential: geen" in uit)
        leeg = t / "leeg-cred"
        leeg.mkdir()
        rc, uit = draai(log, [str(MAC_PY), "-B", str(srv / "werkplek_server.py"), "--controleer"], env={**basis, "CREDENTIALS_DIRECTORY": str(leeg)})
        alles.append(uit)
        log.eis("negatief: CREDENTIALS_DIRECTORY zonder gemini -> exit 78 CONFIGFOUT, geen traceback",
                rc == 78 and "CONFIGFOUT credential 'gemini' niet leesbaar" in uit and "Traceback" not in uit)
        (leeg / "gemini").write_text("\n")
        rc, uit = draai(log, [str(MAC_PY), "-B", str(srv / "werkplek_server.py"), "--controleer"], env={**basis, "CREDENTIALS_DIRECTORY": str(leeg)})
        alles.append(uit)
        log.eis("negatief: lege gemini -> exit 78 CONFIGFOUT", rc == 78 and "is leeg of bevat witruimte" in uit)
        log.eis("de sleutelwaarde staat in geen enkele uitvoer van deze proef", not any(NEPSLEUTEL in u for u in alles))
        log.eis(f"geen __pycache__ geschreven in {MAC_CODE}/productie/fabriek door deze proef",
                not any(p.stat().st_mtime > time.time() - 600 for p in (MAC_CODE / "productie" / "fabriek").glob("__pycache__/*")))
    finally:
        leeg_weg(t)


def proef_terugval(log):
    t = tmpmap("terugval")
    s = None
    try:
        tv = ["/bin/bash", str(PAKKET / "terugval-ax42-8812.sh")]
        rc, uit = draai(log, tv + ["ax42", str(t / "overdracht")])
        log.eis("ax42 --droog exit 0: drie stappen getoond, niets gestopt", rc == 0 and uit.count("STAP ") == 3 and "DROOG KLAAR" in uit
                and "systemctl disable --now werkplek-8812" in uit and "--delen trends-v2b --echt" in uit
                and "bron /srv/studio/code/werkplek " in uit and "pgrep -f /srv/studio/code/werkplek/trends-v2b/werkplek_server.py" in uit
                and "/srv/werkplek-8812" not in uit)
        rc, uit = draai(log, tv + ["ax42", str(t / "overdracht"), "--echt"])
        log.eis("negatief: ax42 --echt op de Mac (geen root/systemd) -> exit 1, niets gedaan", rc == 1 and "AFGEBROKEN bij stap 0" in uit)
        ax42, mac, over = t / "ax42" / "rij-artikelen", t / "mac" / "rij-artikelen", t / "overdracht"
        maak_fixture(ax42, ax42=True)
        maak_fixture(mac)
        over.mkdir()
        log.regel(f"fixture: eigen ({t}); 'ax42' = datamap na een AX42-periode (T2 erbij, AX42-server/-conf + .voor-ax42), 'mac' = oude Mac-stand")
        poort = vrije_poort()
        rc, uit = draai(log, ["/bin/bash", str(PAKKET / "migratie-longread-nl.sh"), "bron", str(ax42), str(over), "--naam", "terug",
                              "--delen", "trends-v2b", "--poort", str(poort), "--echt"])
        log.eis("AX42-data ingepakt (zoals stap 3 van deel ax42 doet) exit 0", rc == 0 and "GELIJK" in uit)
        omg = {**os.environ, "TERUGVAL_MAC_WORTEL": str(mac), "TERUGVAL_MAC_POORT": str(poort)}
        mac_voor = boom_sha(mac)
        rc, uit = draai(log, tv + ["mac", str(over / "terug")], env=omg)
        log.eis("mac --droog exit 0, Mac-stand onaangeroerd", rc == 0 and "DROOG KLAAR" in uit and boom_sha(mac) == mac_voor)
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", 0)); s.listen(1)
        rc, uit = draai(log, tv + ["mac", str(over / "terug"), "--echt"], env={**omg, "TERUGVAL_MAC_POORT": str(s.getsockname()[1])})
        s.close(); s = None
        log.eis("negatief: er luistert iets op de Mac-poort -> stap 1 ROOD, Mac-stand onaangeroerd",
                rc == 1 and "AFGEBROKEN bij stap 1" in uit and boom_sha(mac) == mac_voor)
        ax_voor = boom_sha(ax42 / "trends-v2b")
        rc, uit = draai(log, tv + ["mac", str(over / "terug"), "--echt"], env=omg)
        log.eis("mac --echt exit 0 (TERUGVAL MAC KLAAR)", rc == 0 and "TERUGVAL MAC KLAAR" in uit)
        nu = boom_sha(mac / "trends-v2b")
        verwacht = dict(ax_voor)
        for f in ("werkplek_server.py", "werkplek-code.conf"):
            verwacht[f] = ax_voor[f + ".voor-ax42"]
        log.eis("Mac-trends-v2b = AX42-data, met alleen server en conf terug naar de Mac-versie", nu == verwacht,
                f"verschil: {sorted(set(nu.items()) ^ set(verwacht.items()))[:4]}")
        log.eis("AX42-delta aanwezig (T2-op-de-ax42 in werkplek-taken.jsonl)", "T2-op-de-ax42" in (mac / "trends-v2b" / "werkplek-taken.jsonl").read_text())
        oud = [p for p in mac.iterdir() if p.name.startswith("trends-v2b.voor-terugval-")]
        log.eis("vorige Mac-stand bewaard als trends-v2b.voor-terugval-<tijd>, ongewijzigd",
                len(oud) == 1 and boom_sha(oud[0]) == {k[len("trends-v2b/"):]: v for k, v in mac_voor.items() if k.startswith("trends-v2b/")})
        log.eis("startregels voor Richard afgedrukt (launchctl bootstrap + controle-8812.zsh launchd)",
                "launchctl bootstrap gui/$(id -u)" in uit and "controle-8812.zsh launchd" in uit)
    finally:
        if s:
            s.close()
        leeg_weg(t)


PROEFLIJST = {"syntaxis": proef_syntaxis, "droog": proef_droog, "unit": proef_unit, "migratie": proef_migratie,
              "credential": proef_credential, "terugval": proef_terugval}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alle", action="store_true")
    ap.add_argument("--proef", action="append", choices=sorted(PROEFLIJST))
    a = ap.parse_args()
    namen = list(PROEFLIJST) if a.alle else (a.proef or [])
    if not namen:
        ap.print_usage()
        sys.exit(2)
    rood = 0
    for naam in namen:
        log = Log(naam)
        try:
            PROEFLIJST[naam](log)
        except Exception as e:  # een onverwachte fout is rood, met de melding in het log
            log.eis(f"proef liep door zonder onverwachte fout ({type(e).__name__}: {e})", False)
        code = log.sluit()
        print(f"PROEF {naam} {PROEVEN / (naam + '.log')} exit={code}")
        rood += code
    sys.exit(1 if rood else 0)


if __name__ == "__main__":
    main()
