#!/usr/bin/env python3
"""werkplek_ax42_start.py (ax42-8812-498ed08d): start de ONGEWIJZIGDE werkplek_server.py (stand 498ed08d, sha in MANIFEST.sha256) met de
Gemini-sleutel uit systemd LoadCredential. Vervangt de serverpatch van het vorige pakket (server-ax42.diff): de server blijft byte-gelijk
aan het manifest.

  python werkplek_ax42_start.py <pad>/trends-v2b/werkplek_server.py 8812
  python werkplek_ax42_start.py <pad>/trends-v2b/werkplek_server.py --controleer

Werking: lees $CREDENTIALS_DIRECTORY/gemini (zonder die variabele: niets veranderen, zoals op de Mac), importeer productie.fabriek.beeld
uit het CODE-pad van werkplek-code.conf naast de server en vervang beeld.sleutel zodat GEMINI_API_KEY uit de credential komt. Daarna
draait de server via runpy als __main__ met __file__ = het opgegeven pad, dus HIER = de map van dat pad (op de AX42 de overlay
/srv/studio/code/werkplek/trends-v2b). De sleutel komt niet in de omgeving en niet in een melding.
Exitafspraak: 78 = CONFIGFOUT (credential onleesbaar, leeg of met witruimte; de server zelf geeft 78 bij een conf- of importfout).
"""
import os
import runpy
import sys
from pathlib import Path


def _configfout(reden: str):
    print(f"CONFIGFOUT {reden}", file=sys.stderr, flush=True)
    sys.exit(78)


def lees_credential() -> str | None:
    d = os.environ.get("CREDENTIALS_DIRECTORY")
    if not d:
        return None
    try:
        waarde = (Path(d) / "gemini").read_text(encoding="utf-8").strip()
    except OSError as e:
        _configfout(f"credential 'gemini' niet leesbaar in $CREDENTIALS_DIRECTORY: {e.strerror}")
    if not waarde or any(c.isspace() for c in waarde):
        _configfout("credential 'gemini' is leeg of bevat witruimte (verwacht alleen de sleutel)")
    return waarde


def code_pad(server: Path) -> Path | None:
    """CODE= uit werkplek-code.conf naast de server; bij een fout None (de server meldt dan zelf CONFIGFOUT met exit 78)."""
    try:
        regels = [r.strip() for r in (server.parent / "werkplek-code.conf").read_text(encoding="utf-8").splitlines()]
    except OSError:
        return None
    waarden = [r[5:].strip() for r in regels if r.startswith("CODE=")]
    return Path(waarden[0]) if len(waarden) == 1 and waarden[0].startswith("/") else None


def installeer_sleutel(server: Path, sleutel: str) -> bool:
    """beeld.sleutel vervangen vóór de server beeld importeert; de server krijgt via sys.modules dezelfde (gepatchte) module."""
    code = code_pad(server)
    if code is None or not (code / "productie" / "fabriek").is_dir():
        return False
    sys.path.insert(0, str(code))
    try:
        from productie.fabriek import beeld
    except ImportError:
        return False
    eigen = beeld.sleutel

    def sleutel_uit_credential(naam: str = "GEMINI_API_KEY") -> str:
        return sleutel if naam == "GEMINI_API_KEY" else eigen(naam)

    beeld.sleutel = sleutel_uit_credential
    return True


def main():
    if len(sys.argv) < 2 or not sys.argv[1].endswith("/werkplek_server.py"):
        print("gebruik: werkplek_ax42_start.py <absoluut pad>/werkplek_server.py [poort|--controleer]", file=sys.stderr)
        sys.exit(2)
    server = Path(sys.argv[1])
    if not server.is_absolute() or not server.is_file():
        print(f"werkplek_ax42_start: server niet gevonden: {server}", file=sys.stderr)
        sys.exit(2)
    sys.path[0] = str(server.parent)  # zoals bij 'python werkplek_server.py': de eigen modules (export_social, werkplek_*) naast de server
    sleutel = lees_credential()
    actief = bool(sleutel) and installeer_sleutel(server, sleutel)
    if sys.argv[2:] == ["--controleer"]:
        print(f"werkplek_ax42_start: server {server} gemini-credential: {'aanwezig' if actief else 'geen'}", flush=True)
    sys.argv = [str(server), *sys.argv[2:]]
    runpy.run_path(str(server), run_name="__main__")


if __name__ == "__main__":
    main()
