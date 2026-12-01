#!/usr/bin/env python3
"""draai_proeven.py (ax42-8812-498ed08d): de proeven van het pakket op de Mac, zonder systemd, zonder ssh en zonder 8812 te raken.

  python3 -I proeven/draai_proeven.py --alle            alle proeven
  python3 -I proeven/draai_proeven.py --proef indeling  één proef (herhaalbaar)

Proeven: syntaxis, unit, droog, indeling, start, rookproef-http, rookproef-browser, terugzet. Elke proef schrijft proeven/<naam>.log; dat
log noemt de proefnaam en eindigt op 'exitcode: <n>'. Elke proef bouwt zijn eigen fixture in TMPDIR (ax42-<naam>-*): een APFS-kloon
(cp -c) van de live rij-artikelen-boom, die alleen gelezen wordt, en leegt die na afloop (bestanden eerst op 0 bytes, dan weg).
Een proefserver draait binnen de proef op een vrije poort (nooit 8812), met een nep-credential, HOME in TMPDIR (geen echte sleutels) en
een lege takenwachtrij (de werkers pakken niets op); hij wordt in een finally gestopt. Exit 0 = alle gekozen proeven groen, 1 = rood.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

PAKKET = Path(__file__).resolve().parent.parent
PROEVEN = PAKKET / "proeven"
sys.path.insert(0, str(PAKKET))
import indeling  # noqa: E402

RIJ = Path("/Users/richardvanhooijdonk/toezicht-gereedschap/rij-artikelen")
MAC_PY = Path("/Users/richardvanhooijdonk/Developer/trend-pipeline/venv/bin/python")
MAC_CODE = Path("/Users/richardvanhooijdonk/Developer/trend-pipeline/.claude/worktrees/studio2-20260928")
MANIFEST = PAKKET / "bron-498ed08d" / "MANIFEST.sha256"
COMMIT = "ce5d9fc83bbaeae3f3f2277ab6609b77e16ca4a3"
SCRIPTS = ("installeer-ax42-8812.sh", "terugzet-ax42-8812.sh")
PYS = ("indeling.py", "werkplek_ax42_start.py", "rookproef-8812.py", "proeven/draai_proeven.py", "proeven/unit_toets.py",
       "proeven/maak_bron_sha.py")
NEPSLEUTEL = "proefsleutel-ax42-8812-NIETECHT-4b7e1d"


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


def draai(log, cmd, env=None, cwd=None, toon=True, timeout=300):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=env, cwd=cwd, timeout=timeout)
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


def vrije_poort():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def kloon_rij(doel: Path) -> Path:
    """APFS-kloon (cp -c) van trends-v2b en <maker>/uit uit de live boom: de proeven lezen de bron nooit tijdens een schrijfactie."""
    doel.mkdir(parents=True)
    for top in ("trends-v2b", *(f"{m}/uit" for m in indeling.MAKERS)):
        if (RIJ / top).exists():
            (doel / top).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["cp", "-c", "-R", "-p", str(RIJ / top), str(doel / top)], check=True)
    return doel


def splits(log, rij: Path, uit: Path):
    return draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "splits", "--bron", rij, "--manifest", MANIFEST, "--uit", uit, "--echt"])


def samenvoegen(uit: Path, samen: Path, seo: Path):
    """De overlay op de Mac nagebootst: codelaag, dan datalaag (upper) erover, dan de AX42-conf (bovenste lowerdir)."""
    samen.mkdir(parents=True)
    for deel in ("code", "data"):
        subprocess.run(["cp", "-c", "-R", "-p", f"{uit / deel}/.", str(samen)], check=True)
    (samen / "trends-v2b" / "werkplek-code.conf").unlink()
    (samen / "trends-v2b" / "werkplek-code.conf").write_text(
        f"# AX42-laag (proef)\nCODE={MAC_CODE}\nORIGIN=https://werkplek.voorbeeld.nl\nSEO_INBOX={seo}\n", encoding="utf-8")


def schone_env(tmp: Path, cred: Path | None):
    (tmp / "thuis").mkdir(exist_ok=True)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp / "thuis"), "TMPDIR": str(tmp), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
           "LANG": "nl_NL.UTF-8"}
    if cred is not None:
        env["CREDENTIALS_DIRECTORY"] = str(cred)
    return env


class Proefserver:
    """De starter + ongewijzigde server uit de nagebootste overlay op een vrije poort; altijd gestopt in __exit__."""

    def __init__(self, log, tmp: Path, samen: Path, cred: Path):
        self.log, self.tmp, self.samen, self.cred = log, tmp, samen, cred
        self.poort, self.proces = vrije_poort(), None

    def __enter__(self):
        self.uitvoer = open(self.tmp / "server.out", "w")
        cmd = [str(MAC_PY), str(PAKKET / "werkplek_ax42_start.py"), str(self.samen / "trends-v2b" / "werkplek_server.py"), str(self.poort)]
        self.log.regel(f"$ (proefserver) {' '.join(cmd)}")
        self.proces = subprocess.Popen(cmd, env=schone_env(self.tmp, self.cred), stdout=self.uitvoer, stderr=subprocess.STDOUT,
                                       cwd=self.samen / "trends-v2b", stdin=subprocess.DEVNULL)
        for _ in range(300):
            try:
                socket.create_connection(("127.0.0.1", self.poort), 0.2).close()
                return self
            except OSError:
                if self.proces.poll() is not None:
                    break
                time.sleep(0.1)
        return self

    def __exit__(self, *a):
        if self.proces and self.proces.poll() is None:
            self.proces.terminate()
            try:
                self.proces.wait(10)
            except subprocess.TimeoutExpired:
                self.proces.kill()
                self.proces.wait(5)
        self.uitvoer.close()
        self.log.regels += [f"  server| {x}" for x in (self.tmp / "server.out").read_text(errors="replace").splitlines()[-15:]]
        self.log.regel(f"  proefserver gestopt (exit {self.proces.returncode if self.proces else '?'})")


def bouw_overlay(log, tmp: Path):
    rij = kloon_rij(tmp / "rij")
    uit = tmp / "uit"
    rc, _ = splits(log, rij, uit)
    log.eis("indeling.py splits op de kloon van live: GROEN", rc == 0)
    samen = tmp / "samen"
    (tmp / "seo").mkdir()
    samenvoegen(uit, samen, tmp / "seo")
    (samen / "trends-v2b" / "werkplek-taken.jsonl").write_bytes(b"")  # proefkopie: geen werk voor de werkers (niets betaalds)
    cred = tmp / "cred"
    cred.mkdir()
    (cred / "gemini").write_text(NEPSLEUTEL + "\n")
    return uit, samen, cred


# ---------------------------------------------------------------------------------------------------------------------------- proeven

def proef_syntaxis(log):
    for s in SCRIPTS:
        rc, _ = draai(log, ["/bin/bash", "-n", PAKKET / s])
        log.eis(f"bash -n {s}", rc == 0)
        log.eis(f"{s} begint met #!/usr/bin/env bash", (PAKKET / s).read_text().startswith("#!/usr/bin/env bash\n"))
    for p in PYS:
        try:
            compile((PAKKET / p).read_text(encoding="utf-8"), p, "exec")
            log.eis(f"python compileert (in het geheugen) {p}", True)
        except SyntaxError as e:
            log.eis(f"python compileert {p}", False, str(e))
    rc, uit = draai(log, [sys.executable, "-I", PROEVEN / "maak_bron_sha.py", "--controleer"])
    log.eis("BRON-SHA256SUMS klopt", rc == 0 and "klopt" in uit)
    log.eis("bron-498ed08d/MANIFEST.sha256: sha8 = 498ed08d, 73 regels",
            indeling.sha(MANIFEST)[:8] == "498ed08d" and len(MANIFEST.read_text().splitlines()) == 73)
    tmp = tmpmap("syntaxis")
    try:
        kapot = tmp / "kapot.sh"
        kapot.write_text((PAKKET / SCRIPTS[0]).read_text().replace("\nfi\n", "\n", 1))
        rc, _ = draai(log, ["/bin/bash", "-n", kapot], toon=False)
        log.eis("negatief: kopie zonder 'fi' -> bash -n ROOD", rc != 0)
    finally:
        leeg_weg(tmp)
    log.eis("systemd-analyze: niet op deze Mac (NVT; draait in installeer stap 12)", shutil.which("systemd-analyze") is None)


def proef_unit(log):
    server = RIJ / "trends-v2b" / "werkplek_server.py"
    rc, _ = draai(log, [sys.executable, "-I", PROEVEN / "unit_toets.py", PAKKET / "werkplek-8812.service",
                        PAKKET / "srv-studio-code-werkplek.mount", server, PAKKET / "werkplek_ax42_start.py"])
    log.eis("unit_toets: alle eisen OK", rc == 0)
    svc, mnt = (PAKKET / "werkplek-8812.service").read_text(), (PAKKET / "srv-studio-code-werkplek.mount").read_text()
    mutanten = [
        ("svc", "User=studio", "User=root"),
        ("svc", "ProtectSystem=strict", "ProtectSystem=full"),
        ("svc", "RestartPreventExitStatus=78", "RestartPreventExitStatus=1"),
        ("svc", "ReadWritePaths=/srv/studio/code/werkplek /srv/studio/data/werkplek/seo-inbox /srv/studio/tmp/werkplek",
         "ReadWritePaths=/srv/studio/code/werkplek /srv/studio/code/werkplek-498ed08d /srv/studio/data/werkplek/seo-inbox /srv/studio/tmp/werkplek"),
        ("svc", "Requires=srv-studio-code-werkplek.mount\n", ""),
        ("svc", "PYTHONDONTWRITEBYTECODE=1 ", ""),
        ("svc", "LoadCredential=gemini:/etc/werkplek-8812/gemini", "Environment=GEMINI_API_KEY=x"),
        ("svc", "/srv/studio/code/werkplek-ax42/start/werkplek_ax42_start.py ", ""),
        ("mnt", "upperdir=/srv/studio/data/werkplek/boven", "upperdir=/srv/studio/code/werkplek-staat"),
        ("mnt", "workdir=/srv/studio/tmp/werkplek-overlay", "workdir=/srv/studio/data/werkplek/werk"),
        ("mnt", "lowerdir=/srv/studio/code/werkplek-ax42/laag:/srv/studio/code/werkplek-498ed08d",
         "lowerdir=/srv/studio/code/werkplek-498ed08d:/srv/studio/code/werkplek-ax42/laag"),
        ("mnt", "Type=overlay", "Type=none"),
        ("mnt", "upperdir=/srv/studio/data/werkplek/boven", "upperdir=/srv/bouwproef/spiegel/werkplek"),
    ]
    tmp = tmpmap("unit")
    try:
        for i, (welk, oud, nieuw) in enumerate(mutanten):
            bron = svc if welk == "svc" else mnt
            assert ("\n" + oud if (oud[0].isupper() and oud[1].islower()) else oud) in bron, oud
            d = tmp / f"m{i}"
            d.mkdir()
            anker = "\n" if (oud[0].isupper() and oud[1].islower()) else ""  # Sleutel=-mutanten op de regel zelf, niet in het kopcommentaar
            gemuteerd = bron.replace(anker + oud, anker + nieuw, 1)
            (d / "werkplek-8812.service").write_text(gemuteerd if welk == "svc" else svc)
            (d / "srv-studio-code-werkplek.mount").write_text(gemuteerd if welk == "mnt" else mnt)
            rc, uit = draai(log, [sys.executable, "-I", PROEVEN / "unit_toets.py", d / "werkplek-8812.service", d / "srv-studio-code-werkplek.mount"],
                            toon=False)
            log.eis(f"mutant {welk}: '{oud[:60]}' -> '{nieuw[:60]}' wordt ROOD", rc == 1,
                    "; ".join(r for r in uit.splitlines() if r.startswith("ROOD"))[:200])
    finally:
        leeg_weg(tmp)


def env_bestand(map_, origin="https://werkplek.voorbeeld.nl", commit=COMMIT, code="/srv/studio/code/trend-pipeline", extra=""):
    p = map_ / f"werkplek-8812-{len(list(map_.glob('werkplek-8812-*.env')))}.env"  # elk een eigen bestand: geen overschreven env
    tekst = (PAKKET / "werkplek-8812.env.voorbeeld").read_text().replace("https://werkplek.<domein>", origin).replace("<commit-sha>", commit)
    tekst = tekst.replace("WERKPLEK_CODE=/srv/studio/code/trend-pipeline\n", f"WERKPLEK_CODE={code}\n")
    p.write_text(tekst + extra)
    return p


def proef_droog(log):
    tmp = tmpmap("droog")
    try:
        lijsten = tmp / "lijsten"
        lijsten.mkdir()
        (lijsten / "CODE.sha256").write_text("")
        (lijsten / "DATA.sha256").write_text("")
        env = env_bestand(tmp)
        rc, uit = draai(log, ["/bin/bash", PAKKET / "installeer-ax42-8812.sh", "--env", env, "--lijsten", lijsten])
        log.eis("droog: exit 0", rc == 0)
        log.eis("droog: 20 stappen", all(f"STAP {n} " in uit for n in range(1, 21)) and "STAP 21 " not in uit)
        log.eis("droog: geen ECHT>-regel", "ECHT>" not in uit)
        log.eis("droog: DROOG KLAAR", "DROOG KLAAR" in uit)
        srv = sorted(set(re.findall(r"/srv/[^\s'\":,;]*", uit)))
        log.regel(f"  /srv-paden in de droge uitvoer: {' '.join(srv)}")
        log.eis("droog: elk /srv-pad onder /srv/studio", srv and all(p == "/srv/studio" or p.startswith("/srv/studio/") for p in srv))
        for pad in ("PAD code        /srv/studio/code/werkplek-498ed08d", "PAD data        /srv/studio/data/werkplek/boven",
                    "PAD overlay     /srv/studio/code/werkplek", "PAD ax42-laag   /srv/studio/code/werkplek-ax42/laag"):
            log.eis(f"droog toont '{pad}'", pad in uit)
        log.eis("droog: conf van de AX42-laag met SEO_INBOX in data", "SEO_INBOX=/srv/studio/data/werkplek/seo-inbox" in uit)
        log.eis("droog: overlay-schrijfproef als studio getoond", "DROOG> systemd-run" in uit and ".ax42-schrijfproef" in uit)
        log.eis("droog: rookproef in stap 19 getoond", "rookproef-8812.py --poort 8812" in uit)
        log.eis("droog: niets aangemaakt in /srv/studio", not Path("/srv/studio").exists())
        negatieven = [
            ("env met plaatshouder", ["--env", env_bestand(tmp, commit="<commit-sha>"), "--lijsten", lijsten], "stap 2"),
            ("Origin met hoofdletter", ["--env", env_bestand(tmp, origin="https://Werkplek.voorbeeld.nl"), "--lijsten", lijsten], "stap 2"),
            ("CODE buiten /srv/studio/code", ["--env", env_bestand(tmp, code="/srv/bouwproef/trend-pipeline"), "--lijsten", lijsten], "stap 2"),
            ("CODE in de codelaag", ["--env", env_bestand(tmp, code="/srv/studio/code/werkplek-498ed08d/x"), "--lijsten", lijsten], "stap 2"),
            ("onbekende env-sleutel", ["--env", env_bestand(tmp, extra="GEMINI_API_KEY=x\n"), "--lijsten", lijsten], "stap 2"),
            ("lijsten ontbreken", ["--env", env_bestand(tmp), "--lijsten", tmp / "nergens"], "stap 7"),
        ]
        for naam, args, waar in negatieven:
            rc, uit = draai(log, ["/bin/bash", PAKKET / "installeer-ax42-8812.sh", *args], toon=False)
            regel = next((r for r in uit.splitlines() if r.startswith("AFGEBROKEN")), "")
            log.eis(f"negatief: {naam} -> ROOD bij {waar}", rc == 1 and f"AFGEBROKEN bij {waar} " in regel, regel)
        rc, _ = draai(log, ["/bin/bash", PAKKET / "installeer-ax42-8812.sh", "--env", env_bestand(tmp), "--lijsten", lijsten, "--onzin"], toon=False)
        log.eis("negatief: onbekende optie -> exit 2", rc == 2)
        rc, uit = draai(log, ["/bin/bash", PAKKET / "installeer-ax42-8812.sh", "--env", env_bestand(tmp), "--lijsten", lijsten, "--echt"], toon=False)
        log.eis("negatief: --echt zonder systemd -> ROOD bij stap 0", rc == 1 and "AFGEBROKEN bij stap 0 (echt)" in uit)
        # pakketkopie met een gewijzigd bestand of een uiteenlopende unit
        for naam, bestand, oud, nieuw, waar in (
                ("bit-flip in de starter", "werkplek_ax42_start.py", "exit(78)", "exit(79)", "stap 1"),
                ("mount met upperdir in code", "srv-studio-code-werkplek.mount", "upperdir=/srv/studio/data/werkplek/boven",
                 "upperdir=/srv/studio/code/werkplek-staat", "stap 3"),
                ("unit met /srv/bouwproef", "werkplek-8812.service", "ReadWritePaths=/srv/studio/code/werkplek ",
                 "ReadWritePaths=/srv/bouwproef/spiegel /srv/studio/code/werkplek ", "stap 3")):
            kopie = tmp / f"pakket-{bestand}"
            shutil.copytree(PAKKET, kopie, ignore=shutil.ignore_patterns(".claude", "proeven", "vervallen-v1", "*.log"))
            (kopie / bestand).write_text((kopie / bestand).read_text().replace(oud, nieuw, 1))
            if waar == "stap 3":  # bewust: de bron-sha meebijwerken, zodat stap 3 (samenhang) de afwijking moet vangen
                regels = [r if not r.endswith(f"  {bestand}") else f"{indeling.sha(kopie / bestand)}  {bestand}"
                          for r in (kopie / "BRON-SHA256SUMS").read_text().splitlines()]
                (kopie / "BRON-SHA256SUMS").write_text("\n".join(regels) + "\n")
            rc, uit = draai(log, ["/bin/bash", kopie / "installeer-ax42-8812.sh", "--env", env_bestand(tmp), "--lijsten", lijsten], toon=False)
            regel = next((r for r in uit.splitlines() if r.startswith("AFGEBROKEN")), "")
            log.eis(f"negatief: {naam} -> ROOD bij {waar}", rc == 1 and f"AFGEBROKEN bij {waar} " in regel, regel)
    finally:
        leeg_weg(tmp)


def proef_indeling(log):
    tmp = tmpmap("indeling")
    try:
        rij = kloon_rij(tmp / "rij")
        uit = tmp / "uit"
        rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "splits", "--bron", rij, "--manifest", MANIFEST, "--uit", uit])
        log.eis("splits droog: exit 0 en niets gekopieerd", rc == 0 and not uit.exists())
        rc, out = splits(log, rij, uit)
        log.eis("splits --echt: MANIFEST 498ed08d 73/73 gelijk aan live", rc == 0 and "73/73 gelijk aan live" in out)
        code, data = indeling.lees_lijst(uit / "CODE.sha256"), indeling.lees_lijst(uit / "DATA.sha256")
        weg = (uit / "WEG.lijst").read_text().split()
        man = indeling.manifest(MANIFEST)
        log.regel(f"  CODE {len(code)}  DATA {len(data)}  WEG {len(weg)}  ({(uit / 'INDELING.txt').read_text().strip()})")
        log.eis("alle 73 manifestbestanden in CODE met de manifest-sha", all(code.get(r) == s for r, s in man.items()) and len(man) == 73)
        log.eis("werkplek_server.py in CODE = manifest-sha e49a313d…", code.get("trends-v2b/werkplek_server.py", "").startswith("e49a313d"))
        for k in ("trends-v2b/werkplek-stand.json", "trends-v2b/werkplek-keten.json", "trends-v2b/werkplek-taken.jsonl"):
            log.eis(f"staat in DATA: {k}", k in data)
        log.eis("uitingen/ in DATA (alle bestanden)", any(r.startswith("trends-v2b/uitingen/") for r in data)
                and not any(r.startswith("trends-v2b/uitingen/") for r in code))
        log.eis("sessies NIET: .werkplek-sessies in WEG, niet in code of data", "trends-v2b/.werkplek-sessies" in weg
                and not (uit / "data" / "trends-v2b" / ".werkplek-sessies").exists())
        log.eis("makeruitvoer <maker>/uit alleen in DATA", any(r.startswith("social-linkedin/uit/") for r in data)
                and not any(not r.startswith("trends-v2b/") for r in code))
        log.eis("geen enkel bestand in CODE én DATA", not set(code) & set(data))
        log.eis("geen code-extensie in DATA buiten staat- en makermappen",
                not [r for r in data if indeling.soort(r, man) != "DATA"])
        rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "controleer", "--code", uit / "code", "--data", uit / "data",
                              "--lijsten", uit, "--manifest", MANIFEST])
        log.eis("controleer: GROEN (sha's tegen manifest en lijsten)", rc == 0 and "CONTROLE GROEN" in out and "73/73" in out)
        # negatieven, elk op een eigen kopie (kloon) van code/ en data/
        def negatief(naam, ingreep, verwacht):
            k = tmp / f"neg-{len(log.regels)}"
            subprocess.run(["cp", "-c", "-R", str(uit), str(k)], check=True)
            ingreep(k)
            rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "controleer", "--code", k / "code", "--data", k / "data",
                                  "--lijsten", k, "--manifest", MANIFEST], toon=False)
            log.eis(f"negatief: {naam} -> ROOD ({verwacht})", rc == 1 and verwacht in out,
                    next((r for r in out.splitlines() if r.startswith("ROOD")), ""))
        negatief("bit-flip in de server (codelaag)",
                 lambda k: (k / "code/trends-v2b/werkplek_server.py").write_bytes((k / "code/trends-v2b/werkplek_server.py").read_bytes() + b"#"),
                 "wijkt af van manifest")
        negatief("code in de datamap", lambda k: (k / "data/trends-v2b/werkplek_extra.py").write_text("x = 1\n"), "code in de datamap")
        negatief("manifestbestand in de datamap", lambda k: shutil.copy2(k / "code/trends-v2b/archief.html", k / "data/trends-v2b/archief.html"),
                 "code in de datamap")
        negatief("kernbestand weg uit data", lambda k: (k / "data/trends-v2b/werkplek-stand.json").unlink(), "kernbestand ontbreekt")
        negatief("bestand te veel in code", lambda k: (k / "code/trends-v2b/notitie.json").write_text("{}"), "bestand te veel")
        negatief("databestand gewijzigd", lambda k: (k / "data/trends-v2b/werkplek-keten.json").write_text("{}"), "wijkt af van DATA.sha256")
        rc, out = splits(log, rij, uit)
        log.eis("negatief: splits naar een niet-lege map -> ROOD", rc == 1 and "niet leeg" in out)
        nep = tmp / "nepmanifest.sha256"
        nep.write_text(MANIFEST.read_text() + "\n")
        rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "splits", "--bron", rij, "--manifest", nep, "--uit", tmp / "x"])
        log.eis("negatief: manifest met andere sha8 -> ROOD", rc == 1 and "verwacht 498ed08d" in out)
        rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "controleer", "--code", uit / "code", "--data", uit / "data",
                              "--lijsten", uit, "--manifest", MANIFEST, "--data-bestaand"])
        log.eis("controleer --data-bestaand (draaiende staat): GROEN", rc == 0)
    finally:
        leeg_weg(tmp)


def proef_start(log):
    tmp = tmpmap("start")
    try:
        uit, samen, cred = bouw_overlay(log, tmp)
        server = samen / "trends-v2b" / "werkplek_server.py"
        log.eis("server in de nagebootste overlay = manifest-sha (ongewijzigd)",
                indeling.sha(server) == indeling.manifest(MANIFEST)["trends-v2b/werkplek_server.py"])
        starter = [MAC_PY, PAKKET / "werkplek_ax42_start.py", server, "--controleer"]
        rc, out = draai(log, starter, env=schone_env(tmp, cred))
        log.eis("--controleer met credential: exit 0, 'gemini-credential: aanwezig', configuratie in orde, origin",
                rc == 0 and "gemini-credential: aanwezig" in out and "configuratie in orde" in out and "https://werkplek.voorbeeld.nl" in out)
        log.eis("de sleutel staat niet in de uitvoer", NEPSLEUTEL not in out)
        rc, out = draai(log, starter, env=schone_env(tmp, None))
        log.eis("zonder CREDENTIALS_DIRECTORY (Mac): exit 0, 'gemini-credential: geen'", rc == 0 and "gemini-credential: geen" in out)
        for naam, inhoud in (("leeg", ""), ("met witruimte", "a b"), ("ontbreekt", None)):
            c = tmp / f"cred-{naam.replace(' ', '-')}"
            c.mkdir()
            if inhoud is not None:
                (c / "gemini").write_text(inhoud)
            rc, out = draai(log, starter, env=schone_env(tmp, c))
            log.eis(f"credential {naam}: exit 78 (CONFIGFOUT, geen herstart)", rc == 78 and "CONFIGFOUT" in out)
        proef = ("import importlib.util as u, pathlib, os\n"
                 f"s=u.spec_from_file_location('st', {str(PAKKET / 'werkplek_ax42_start.py')!r}); m=u.module_from_spec(s); s.loader.exec_module(m)\n"
                 f"k=m.lees_credential(); ok=m.installeer_sleutel(pathlib.Path({str(server)!r}), k)\n"
                 "from productie.fabriek import beeld\n"
                 "print('installeer', ok, 'beeld.sleutel()==credential', beeld.sleutel()==k, 'env leeg', 'GEMINI_API_KEY' not in os.environ)")
        rc, out = draai(log, [MAC_PY, "-c", proef], env=schone_env(tmp, cred))
        log.eis("beeld.sleutel() geeft de credential; niet in de omgeving",
                rc == 0 and "installeer True beeld.sleutel()==credential True env leeg True" in out)
        kapot = tmp / "kapot-conf"
        subprocess.run(["cp", "-c", "-R", str(samen / "trends-v2b"), str(kapot)], check=True)
        (kapot / "werkplek-code.conf").write_text("CODE=/bestaat/niet\n")
        rc, out = draai(log, [MAC_PY, PAKKET / "werkplek_ax42_start.py", kapot / "werkplek_server.py", "--controleer"], env=schone_env(tmp, cred))
        log.eis("conf met fout CODE-pad: exit 78 van de server zelf", rc == 78 and "CONFIGFOUT" in out)
    finally:
        leeg_weg(tmp)


def http_json(url, data=None, kop=None):
    req = urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(), headers=kop or {},
                                 method="GET" if data is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def proef_rookproef_http(log):
    tmp = tmpmap("rookproef-http")
    try:
        uit, samen, cred = bouw_overlay(log, tmp)
        voor = {r: indeling.sha(p) for r, p in indeling.inhoud(samen).items() if p.is_file()}
        with Proefserver(log, tmp, samen, cred) as srv:
            basis = f"http://127.0.0.1:{srv.poort}"
            log.eis(f"proefserver luistert op 127.0.0.1:{srv.poort} (niet 8812)", srv.proces.poll() is None and srv.poort != 8812)
            rc, out = draai(log, [sys.executable, "-I", PAKKET / "rookproef-8812.py", "--poort", srv.poort])
            log.eis("rookproef HTTP: 9/9 pagina's 200", rc == 0 and "ROOKPROEF HTTP: 9/9 pagina's 200" in out)
            # schrijven: stand (os.replace) en een nieuw artikel (artikelen/<slug>); moet in de datalaag landen
            code, s = http_json(basis + "/sessie")
            kop = {"Origin": basis, "Content-Type": "application/json", "X-Werkplek-Sessie": s.get("sessie", "")}
            stand = json.loads((samen / "trends-v2b" / "werkplek-stand.json").read_text())
            rev = int(stand.pop("_rev", 0) or 0)
            code, antw = http_json(basis + "/stand", {"stand": stand, "rev": rev}, kop)
            log.eis("POST /stand (eigen origin, sessie): 200", code == 200, f"{code} {str(antw)[:150]}")
            code, antw = http_json(basis + "/artikel/maak", {"slug": "proef-ax42", "titel": "Proef AX42", "outline": "Alinea een.\n\nAlinea twee."}, kop)
            log.eis("POST /artikel/maak: 200 (artikelen/proef-ax42)", code == 200, f"{code} {str(antw)[:150]}")
            code, _ = http_json(basis + "/stand", {"stand": stand, "rev": rev}, {**kop, "Origin": "https://evil.example"})
            log.eis("POST met vreemde Origin: 403", code == 403)
            rc, out = draai(log, [sys.executable, "-I", PAKKET / "rookproef-8812.py", "--poort", srv.poort,
                                  "--pagina", "/module-werkplek.html?artikel=proef-ax42"], toon=True)
            log.eis("pagina van het nieuwe artikel: 200", rc == 0)
            code, lijst = http_json(basis + "/artikelen")
            log.eis("GET /artikelen noemt proef-ax42", code == 200 and "proef-ax42" in json.dumps(lijst), f"{code} {str(lijst)[:150]}")
        man = indeling.manifest(MANIFEST)
        na = {r: indeling.sha(p) for r, p in indeling.inhoud(samen).items() if p.is_file()}
        veranderd = sorted(r for r in set(voor) | set(na) if voor.get(r) != na.get(r))
        for r in veranderd:
            log.regel(f"  geschreven: {indeling.soort(r, man):4} {'nieuw' if r not in voor else 'weg' if r not in na else 'anders'} {r}")
        log.eis("padproef: de server schreef iets (stand, artikel)", "trends-v2b/werkplek-stand.json" in veranderd
                and any(r.startswith("trends-v2b/artikelen/proef-ax42/") for r in veranderd))
        log.eis("padproef: alles wat de server schreef is DATA of WEG (nooit CODE)",
                not [r for r in veranderd if indeling.soort(r, man) == "CODE"],
                ", ".join(r for r in veranderd if indeling.soort(r, man) == "CODE"))
        log.eis("padproef: geen codebestand gewijzigd (sha = CODE.sha256)",
                all(na.get(r) == s for r, s in indeling.lees_lijst(uit / "CODE.sha256").items() if r != "trends-v2b/werkplek-code.conf"))
    finally:
        leeg_weg(tmp)


def proef_rookproef_browser(log):
    tmp = tmpmap("rookproef-browser")
    try:
        uit, samen, cred = bouw_overlay(log, tmp)
        with Proefserver(log, tmp, samen, cred) as srv:
            rc, out = draai(log, [sys.executable, "-I", PAKKET / "rookproef-8812.py", "--poort", srv.poort, "--chrome-proef", samen / "trends-v2b"],
                            timeout=240)
            log.eis("rookproef browser: 9/9 pagina's 200 en 0 scriptfouten",
                    rc == 0 and "ROOKPROEF HTTP: 9/9" in out and "ROOKPROEF BROWSER: 9/9 pagina's met 0 scriptfouten" in out)
        log.eis("geen __pycache__ in de codelaag door de rookproef",
                not [r for r in indeling.inhoud(samen) if "__pycache__" in r and r.startswith("trends-v2b/gedeeld/")])
    finally:
        leeg_weg(tmp)


def proef_terugzet(log):
    rc, out = draai(log, ["/bin/bash", PAKKET / "terugzet-ax42-8812.sh"])
    log.eis("terugzet droog: exit 0, 4 stappen, geen ECHT>", rc == 0 and all(f"STAP {n} " in out for n in range(1, 5)) and "ECHT>" not in out)
    log.eis("terugzet droog: stopt dienst én mount, units opzij, DATA-TERUG.sha256",
            "disable --now werkplek-8812" in out and "disable --now srv-studio-code-werkplek.mount" in out
            and "opzij-" in out and "DATA-TERUG.sha256" in out)
    log.eis("terugzet wist niets (geen rm in het script)", " rm " not in (PAKKET / "terugzet-ax42-8812.sh").read_text())
    rc, _ = draai(log, ["/bin/bash", PAKKET / "terugzet-ax42-8812.sh", "--onzin"], toon=False)
    log.eis("terugzet: onbekende optie -> exit 2", rc == 2)
    rc, out = draai(log, ["/bin/bash", PAKKET / "terugzet-ax42-8812.sh", "--echt"], toon=False)
    log.eis("terugzet --echt zonder systemd -> ROOD bij stap 0", rc == 1 and "AFGEBROKEN bij stap 0 (echt)" in out)
    # Mac-kant: teruggekomen data in een kloon van de live boom zetten
    tmp = tmpmap("terugzet")
    try:
        rij = kloon_rij(tmp / "rij")
        uit = tmp / "uit"
        rc, _ = splits(log, rij, uit)
        log.eis("splits op de kloon: GROEN", rc == 0)
        code_voor = {r: indeling.sha(rij / r) for r in indeling.lees_lijst(uit / "CODE.sha256")}
        ax42 = tmp / "ax42-data"  # zo zag /srv/studio/data/werkplek/boven eruit na een tijd draaien
        subprocess.run(["cp", "-c", "-R", str(uit / "data"), str(ax42)], check=True)
        stand = json.loads((ax42 / "trends-v2b/werkplek-stand.json").read_text())
        stand["_rev"] = int(stand.get("_rev") or 0) + 1
        (ax42 / "trends-v2b/werkplek-stand.json").write_text(json.dumps(stand, ensure_ascii=False))
        (ax42 / "trends-v2b/artikelen/proef-ax42").mkdir(parents=True)
        (ax42 / "trends-v2b/artikelen/proef-ax42/werkplek-stand.json").write_text("{}")
        (ax42 / "trends-v2b/artikelen/proef-ax42/.werkplek-sessies").write_text("sessie\n")  # sessies NIET: gaat niet mee terug
        (ax42 / "trends-v2b/.werkplek-sessies").write_text("sessie\n")
        weg = sorted((ax42 / "trends-v2b/uitingen").iterdir())[0]
        weg_rel = weg.relative_to(ax42).as_posix()
        weg.unlink()
        rc, _ = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "lijst", "--map", ax42, "--uit", tmp / "DATA-TERUG.sha256"])
        log.eis("lijst DATA-TERUG.sha256 gemaakt, zonder sessies", rc == 0 and ".werkplek-sessies" not in (tmp / "DATA-TERUG.sha256").read_text())
        args = [sys.executable, "-I", PAKKET / "indeling.py", "terug", "--rij", rij, "--data", ax42, "--lijst", tmp / "DATA-TERUG.sha256",
                "--manifest", MANIFEST]
        stand_voor = indeling.sha(rij / "trends-v2b/werkplek-stand.json")
        rc, out = draai(log, args)
        log.eis("terug droog: exit 0, Mac ongewijzigd", rc == 0 and indeling.sha(rij / "trends-v2b/werkplek-stand.json") == stand_voor)
        rc, out = draai(log, [*args, "--echt"])
        log.eis("terug --echt: TERUG KLAAR", rc == 0 and "TERUG KLAAR" in out)
        log.eis("Mac-stand = AX42-stand", indeling.sha(rij / "trends-v2b/werkplek-stand.json") == indeling.sha(ax42 / "trends-v2b/werkplek-stand.json"))
        log.eis("nieuw artikel van de AX42 staat op de Mac", (rij / "trends-v2b/artikelen/proef-ax42/werkplek-stand.json").is_file())
        opzij = next(rij.glob("opzij-terugval-*"), None)
        log.eis("op de AX42 verwijderde uiting: op de Mac opzij gezet, niet gewist",
                not (rij / weg_rel).exists() and opzij is not None and (opzij / weg_rel).is_file())
        log.eis("oude Mac-stand opzij bewaard", opzij is not None and indeling.sha(opzij / "trends-v2b/werkplek-stand.json") == stand_voor)
        log.eis("code op de Mac onaangeroerd (CODE.sha256)", all(indeling.sha(rij / r) == s for r, s in code_voor.items()))
        slecht = tmp / "slecht.sha256"
        slecht.write_text((tmp / "DATA-TERUG.sha256").read_text() + f"{'0' * 64}  trends-v2b/werkplek_server.py\n")
        rc, out = draai(log, [sys.executable, "-I", PAKKET / "indeling.py", "terug", "--rij", rij, "--data", ax42, "--lijst", slecht,
                              "--manifest", MANIFEST], toon=False)
        log.eis("negatief: teruggekomen lijst met code -> ROOD", rc == 1 and "(CODE)" in out)
        (ax42 / "trends-v2b/werkplek-keten.json").write_text("{}")
        rc, out = draai(log, args, toon=False)
        log.eis("negatief: teruggekomen data wijkt af van de lijst -> ROOD", rc == 1 and "wijkt af" in out)
    finally:
        leeg_weg(tmp)


PROEFLIJST = {"syntaxis": proef_syntaxis, "unit": proef_unit, "droog": proef_droog, "indeling": proef_indeling, "start": proef_start,
              "rookproef-http": proef_rookproef_http, "rookproef-browser": proef_rookproef_browser, "terugzet": proef_terugzet}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--alle", action="store_true")
    ap.add_argument("--proef", action="append", choices=sorted(PROEFLIJST))
    a = ap.parse_args()
    namen = list(PROEFLIJST) if a.alle else (a.proef or [])
    if not namen:
        ap.error("kies --alle of --proef <naam>")
    rood = 0
    for naam in namen:
        log = Log(naam)
        try:
            PROEFLIJST[naam](log)
        except Exception as e:  # noqa: BLE001  een onverwachte fout is ROOD, nooit stil
            log.eis(f"onverwachte fout: {type(e).__name__}: {e}"[:300], False)
        code = log.sluit()
        print(f"PROEF {naam} {PROEVEN / (naam + '.log')} exit={code}")
        rood += code
    sys.exit(1 if rood else 0)


if __name__ == "__main__":
    main()
