"""Lokale server voor module-werkplek.html (Richard 23-11: "Ik wil direct beelden laten zoeken of genereren"). Alleen 127.0.0.1.

    python3 werkplek_server.py            → http://127.0.0.1:8812/module-werkplek.html (v2; de oude op /module-werkplek-v1.html)

Endpoints (POST, JSON; alleen vanaf de eigen pagina: Origin, Content-Type en sessietoken uit de pagina):
  /zoek      {mid, opdracht}                     6 rechtenvrije beelden via beeldbron.zoek (Pexels/Pixabay), lokaal bewaard.
  /token     {route, mid}                        eenmalig token (2 min) voor één betaalde klik.
  /schets    {mid, opdracht, refs?, sleutel}     3 AI-beelden (gemini-3-pro-image, ~$0,134 per stuk); refs alleen uit topbeeld/ref.
  /eindbeeld {mid, opdracht, schets, sleutel}    1 eindbeeld (gemini-3-pro-image) van een schets uit werkplek-media/schets.
  /stand     {rev, stand}                        Richards keuzes; verouderde revisie → 409.
  /verzoek   {mid, soort, opmerking, keuzes}     "Nieuwe voorstellen": alleen een verzoek in de opslag.
Betaalde aanroepen (codex1-review 23-11, 9 punten): eenmalig token per klik, idempotentiesleutel per beeld (een herhaling betaalt niet
opnieuw), één kostenregister (werkplek-kosten.json) onder een procesoverschrijdende mkdir-lock, gedeeld met genereer_schetsen.py; plafond,
regel per model en 'vrijgegeven' in hetzelfde register; CLI-akkoord alleen uit werkplek-akkoorden.json (TOEZICHT beheert die). GET serveert
alleen de pagina en beelden uit vaste mappen (realpath binnen de map); body hooguit 1 MiB (/stand) of 32 KiB. Geen persoonsnaam in de prompt.

GEACCEPTEERD RISICO (TOEZICHT 23-11, OW-104049; codex1-delta d1 punt 1): een lokaal proces op deze Mac kan de pagina ophalen, zelf een token
vragen en een betaalde aanvraag starten. De server is daar geen extra grens: zo'n proces kan de Gemini-sleutel uit de omgeving ook
rechtstreeks gebruiken. Mitigatie: het plafond ($2) geldt voor server en CLI samen en elke aanvraag staat vooraf als boeking in het register.

Reserveringen (d1 punt 2): eerst wordt de aanvraag volledig opgebouwd (beelden, prompt, sleutel), dan pas gereserveerd. Een fout vóór het
verzenden geeft de reservering meteen vrij. Een 'open' reservering ouder dan OPEN_TTL (5 min) vervalt als ze nooit verzonden is (crash vóór
de netwerkpoging: telt niet meer mee); is ze wel verzonden, dan wordt ze 'onzeker' en telt ze mee (er kan betaald zijn)."""
import base64
import copy
import contextlib
import difflib
import errno
import hashlib
import html as _html
import io
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HIER = Path(__file__).resolve().parent
CODE_CONF = HIER / "werkplek-code.conf"  # launchagent-8812 P2: de enige plek van het codepad; start-werkplek-8812.sh toetst hem via --controleer


def _configfout(reden: str):
    """launchagent-8812 P1: blijvende configuratiefout herkenbaar melden (exit 78, EX_CONFIG); het startscript maakt er een stop zonder herstart van."""
    print(f"CONFIGFOUT {reden}", file=sys.stderr, flush=True)
    sys.exit(78)


def _conf_regels(conf: Path) -> list[str]:
    try:
        return [r.strip() for r in conf.read_text(encoding="utf-8").splitlines()]
    except OSError as e:
        _configfout(f"{conf} niet leesbaar: {e.strerror}")


def _lees_code(conf: Path = CODE_CONF) -> Path:
    """Eén regel CODE=<absoluut pad> (commentaar met #); de map moet productie/fabriek bevatten."""
    waarden = [r[5:].strip() for r in _conf_regels(conf) if r.startswith("CODE=")]
    if len(waarden) != 1 or not waarden[0].startswith("/"):
        _configfout(f"{conf}: verwacht precies één regel CODE=<absoluut pad>")
    code = Path(waarden[0])
    if not (code / "productie" / "fabriek").is_dir():
        _configfout(f"codemap ontbreekt of is onvolledig: {code}")
    return code


# launchagent-8812-origin: de proxyroute werkplek.<domein> (Cloudflare Access) stuurt Origin https://werkplek.<domein>. Hooguit één extra
# origin, alleen uit dezelfde conf (geen omgevingsvariabele: één plek, ook voor een handmatige start). Canonieke vorm zoals een browser
# hem stuurt (kleine letters, geen poort, pad of slash); de vergelijking in _poort_ok is daarna exacte gelijkheid.
_ORIGIN_RE = re.compile(r"https://(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def _lees_extra_origin(conf: Path = CODE_CONF) -> str | None:
    """Geen regel ORIGIN= → None (alleen de eigen 127.0.0.1-pagina); precies één geldige regel → die origin; anders CONFIGFOUT."""
    waarden = [r[7:].strip() for r in _conf_regels(conf) if r.startswith("ORIGIN=")]
    if not waarden:
        return None
    if len(waarden) > 1 or not _ORIGIN_RE.fullmatch(waarden[0]):
        _configfout(f"{conf}: verwacht hooguit één regel ORIGIN=https://<hostnaam> (kleine letters, zonder poort, pad of slash)")
    return waarden[0]


CODE = _lees_code()
EXTRA_ORIGIN = _lees_extra_origin()
sys.path.insert(0, str(CODE))
try:
    from productie.fabriek import beeld, beeldbron, kosten  # noqa: E402
except ImportError as _e:
    _configfout(f"import uit {CODE} mislukt: {_e}")


def _gemini_credential() -> str | None:
    """ax42-8812: systemd LoadCredential=gemini:<bestand> geeft $CREDENTIALS_DIRECTORY/gemini. Zonder CREDENTIALS_DIRECTORY (Mac,
    handmatige start) None: dan blijft beeld.sleutel() ongewijzigd. Met de map moet het bestand er zijn, anders CONFIGFOUT (exit 78,
    geen herstart). De sleutel blijft in dit proces: niet in de omgeving, niet in een melding."""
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


_GEMINI = _gemini_credential()
if _GEMINI:
    _beeld_sleutel = beeld.sleutel

    def _sleutel(naam: str = "GEMINI_API_KEY") -> str:
        return _GEMINI if naam == "GEMINI_API_KEY" else _beeld_sleutel(naam)

    beeld.sleutel = _sleutel  # ook beelds eigen aanroepen van sleutel() lopen via deze modulenaam

MEDIA = HIER / "werkplek-media"
STAND = HIER / "werkplek-stand.json"        # Richards keuzes, server-side (TOEZICHT 23-11: niet in localStorage)
KOSTEN = HIER / "werkplek-kosten.json"      # eigen lokaal kostenregister (TOEZICHT 23-11: niet in de live config van studio2)
KETEN = HIER / "werkplek-keten.json"        # Board v3: keten en poorten, los van B1 en van de uitingen
KANAALPROFIELEN = HIER / "kanaalprofielen.json"
AKKOORDEN = HIER / "werkplek-akkoorden.json"  # geldige CLI-akkoorden, beheerd door TOEZICHT
REF_MAPPEN = ("topbeeld/ref",)              # referentiebeelden die naar Gemini mogen (punt 1)
SCHETS_MAP = "werkplek-media/schets"         # alleen hiervandaan een eindbeeld (punt 1)
GET_MAPPEN = ("werkplek-media", "topbeeld/ref", "topbeeld/schetsen", "a2-fotos")  # punt 8
GET_TYPEN = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MAX_STAND, MAX_BODY = 1 << 20, 32 << 10      # punt 9
MAX_UITING_BODY = 16 << 20  # nacht 25-11: een e-book met 12 hoofdstukken is groter dan 1 MiB; alleen POST /uiting, /stand blijft MAX_STAND
SLEUTEL_RE = re.compile(r"[A-Za-z0-9_-]{8,80}")
SRC_RE = re.compile(r"(werkplek-media|topbeeld/ref|topbeeld/schetsen|a2-fotos)/[A-Za-z0-9_./-]+\.(jpe?g|png|webp)")
_ITEMSCHRIJVER = None  # 143c-1: expliciete R0-activering; geen impliciete migratie
_draad = threading.Lock()
SLOT_WACHT = 15.0  # seconden wachten op een bezet register


class Geweigerd(Exception):
    """Een betaalde aanvraag die niet mag; er gaat niets naar Gemini."""


def _leeft(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@contextlib.contextmanager
def _sloten_legacy(*namen: str, wacht: float | None = None):
    """Neem een of meer procesoverschrijdende slots in vaste volgorde en betreed `_draad` maar eenmaal."""
    namen = tuple(sorted(set(namen)))
    if not namen:
        raise ValueError("minstens een slotnaam vereist")
    eind = time.time() + (SLOT_WACHT if wacht is None else wacht)
    genomen = []
    try:
        for naam in namen:
            d = HIER / f".lock-{naam}"
            while True:
                try:
                    d.mkdir()
                    (d / "pid").write_text(str(os.getpid()))
                    genomen.append(d)
                    break
                except FileExistsError:
                    if _neem_dode_lock_over(d):
                        continue
                    if time.time() > eind:
                        raise Geweigerd(f"register bezet ({naam}); probeer het zo opnieuw") from None
                    time.sleep(0.05)
        with _draad:
            yield
    finally:
        for d in reversed(genomen):
            with contextlib.suppress(FileNotFoundError, ValueError, OSError):
                if int((d / "pid").read_text() or 0) == os.getpid():  # alleen de eigen lock opheffen, nooit die van een ander
                    (d / "pid").unlink()
                    d.rmdir()


@contextlib.contextmanager
def _item_transactie():
    if _ITEMSCHRIJVER is None:
        yield
    else:
        with _ITEMSCHRIJVER.transactie():
            yield


@contextlib.contextmanager
def sloten(*namen: str, wacht: float | None = None):
    # Overkoepelt ook /stand, /uiting, claims, kanaal- en makerresultaten.
    with _item_transactie(), _sloten_legacy(*namen, wacht=wacht):
        yield


@contextlib.contextmanager
def _keten_leesslot():
    if _ITEMSCHRIJVER is None:
        with slot('keten'): yield
    else:
        from itemopslag143 import OpslagFout
        with _ITEMSCHRIJVER.opslag.slot():
            if _ITEMSCHRIJVER.opslag.manifest()['generation'] != _ITEMSCHRIJVER.generation:
                raise OpslagFout('De lezer hoort bij een oude generatie.', 409)
            yield


def activeer_itemopslag(schrijver):
    """R0 en schema 2 gebruiken dezelfde server/poorten; vóór workers/serverstart."""
    global _ITEMSCHRIJVER
    if _ITEMSCHRIJVER is not None:
        raise ValueError('Deze server is al aan een opslaggeneratie gebonden.')
    oud = HIER
    for naam, waarde in list(globals().items()):
        if isinstance(waarde, Path) and waarde.is_relative_to(oud):
            globals()[naam] = schrijver.root / waarde.relative_to(oud)
    _ITEMSCHRIJVER = schrijver


@contextlib.contextmanager
def slot(naam: str, wacht: float | None = None):
    """Procesoverschrijdend enkel slot; dezelfde semantiek als `sloten`, voor alle bestaande routes."""
    with sloten(naam, wacht=wacht):
        yield


def _pid_van(d: Path) -> int:
    try:
        return int((d / "pid").read_text() or 0)
    except (FileNotFoundError, ValueError):
        return 0


def _neem_dode_lock_over(d: Path) -> bool:
    """d2 punt 3: een oude lock van een dood proces overnemen zonder lees-dan-verwijder-race. De lockmap wordt atomisch hernoemd naar een
    unieke naam (os.rename: maar één proces slaagt); daarna wordt gecontroleerd dat het hernoemde exemplaar echt dat dode pid had. Was het
    intussen een levende lock (een ander proces nam hem net over), dan wordt hij teruggezet en wachten we verder."""
    try:
        if time.time() - d.stat().st_mtime <= 120:
            return False
    except FileNotFoundError:
        return True
    pid = _pid_van(d)
    if pid and _leeft(pid):
        return False
    weg = d.with_name(f"{d.name}.dood.{os.getpid()}.{uuid.uuid4().hex[:8]}")
    try:
        os.rename(d, weg)
    except (FileNotFoundError, OSError):
        return True  # een ander proces was eerder; opnieuw proberen
    if _pid_van(weg) != pid:  # niet de lock die we dood verklaarden: terugzetten
        with contextlib.suppress(OSError):
            os.rename(weg, d)
        return False
    with contextlib.suppress(FileNotFoundError, OSError):
        (weg / "pid").unlink()
    with contextlib.suppress(OSError):
        weg.rmdir()
    return True


def overzicht(k: dict) -> dict:
    """Samenvatting bovenin het register, zodat Richard het verschil ziet tussen echt geboekt en onzeker na een crash."""
    som = lambda f: round(sum(b["bedrag"] for b in k["boekingen"] if f(b)), 4)  # noqa: E731
    return {"geboekt": som(lambda b: b["stand"] == "geboekt"),
            "onzeker_crash_na_verzenden": som(lambda b: b["stand"] == "onzeker" and b.get("oorzaak") == "crash_na_verzenden"),
            "onzeker_overig": som(lambda b: b["stand"] == "onzeker" and b.get("oorzaak") != "crash_na_verzenden"),
            "open": som(lambda b: b["stand"] == "open"), "telt_mee": som(_telt), "plafond": k.get("plafond"),
            "vervallen_niet_verzonden": len([b for b in k["boekingen"] if b["stand"] == "vervallen"])}


def bewaar_kosten(k: dict):
    k["overzicht"] = overzicht(k)
    schrijf_atomisch(KOSTEN, json.dumps(k, ensure_ascii=False, indent=1))


def schrijf_atomisch(pad: Path, tekst: str):
    tmp = pad.with_name(f".{pad.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(tekst, encoding="utf-8")
    os.replace(tmp, pad)


def lees_kosten() -> dict:
    return json.loads(KOSTEN.read_text(encoding="utf-8"))


OPEN_TTL = 300  # seconden; daarna vervalt een nooit verzonden 'open' reservering


def _telt(b: dict) -> bool:
    return b["stand"] in ("open", "geboekt", "onzeker")


def _verlopen(k: dict) -> bool:
    """Ruimt oude 'open' reserveringen op (onder de lock aanroepen). Nooit verzonden → 'vervallen'; wel verzonden → 'onzeker'."""
    nu, veranderd = time.time(), False
    for b in k["boekingen"]:
        if b["stand"] == "open" and nu - float(b.get("t") or 0) > OPEN_TTL:
            b["stand"] = "onzeker" if b.get("verzonden") else "vervallen"
            if b.get("verzonden"):
                b["oorzaak"] = "crash_na_verzenden"  # apart zichtbaar in het overzicht (TOEZICHT 23-11)
            b["melding"] = ("verzonden zonder uitkomst; telt mee" if b.get("verzonden") else "nooit verzonden (time-out of crash); telt niet mee")
            veranderd = True
    return veranderd


AKKOORD_VERPLICHT = {"gemini-3.5-flash"}  # review codex4 (rsnel): het tekstmodel (statzoek) alleen onder een passend akkoord (OW-105675), nooit op 'vrijgegeven'


def reserveer(model: str, wat: str, sleutel: str, akkoord: str = "", module: str = "", soort: str = "") -> dict:
    """Eén regel in het gedeelde register, onder de lock; plafond, modelregel, schakelaar of akkoord, en idempotentie in één stap.
    Bestaat de sleutel al, dan volgt geen nieuwe aanvraag: {'herhaling': boeking}."""
    if not SLEUTEL_RE.fullmatch(sleutel or ""):
        raise Geweigerd("geen geldige idempotentiesleutel")
    with slot("kosten"):
        k = lees_kosten()
        if _verlopen(k):  # d2 punt 2: de opruiming meteen wegschrijven, ook als hierna een herhaling of weigering volgt
            bewaar_kosten(k)
        oud = next((b for b in k["boekingen"] if b.get("sleutel") == sleutel), None)
        if oud:
            return {"herhaling": oud}
        if model not in k["diensten"]:
            raise Geweigerd(f"geen regel voor {model} in werkplek-kosten.json; geen uitgave")
        prijs = k["diensten"][model]["prijs_per_beeld"]
        if model in AKKOORD_VERPLICHT and not akkoord:
            raise Geweigerd(f"{model} alleen met een akkoord in werkplek-akkoorden.json; geen uitgave")
        if akkoord:
            a = next((x for x in json.loads(AKKOORDEN.read_text(encoding="utf-8")).get("akkoorden", []) if x.get("code") == akkoord), None) \
                if AKKOORDEN.exists() else None
            if not a:
                raise Geweigerd(f"{akkoord} staat niet in werkplek-akkoorden.json; geen uitgave")
            if module not in a.get("modules", []) or model not in a.get("modellen", [model]) or (a.get("soort") and a["soort"] != soort and soort):
                raise Geweigerd(f"{akkoord} geldt niet voor module {module or '?'} met {model}" + (f" ({soort})" if soort else ""))
            if a.get("soort") and not soort and model in AKKOORD_VERPLICHT:
                raise Geweigerd(f"{akkoord} geldt niet zonder soort ({a['soort']})")
            eigen = [b for b in k["boekingen"] if b.get("akkoord") == akkoord and _telt(b)]
            te_veel = "max_beelden" in a and len(eigen) + 1 > a["max_beelden"]  # rsnel: een akkoord met alleen max_bedrag is geldig
            if te_veel or sum(b["bedrag"] for b in eigen) + prijs > a["max_bedrag"] + 1e-9:
                raise Geweigerd(f"{akkoord} is op: {len(eigen)} aanroepen, ${sum(b['bedrag'] for b in eigen):.3f} (max ${a['max_bedrag']:.2f})")
        elif not k.get("vrijgegeven"):
            raise Geweigerd("Betaalde beelden staan nog uit: wacht op Richards ja (TOEZICHT zet 'vrijgegeven' aan).")
        nu = round(sum(b["bedrag"] for b in k["boekingen"] if _telt(b)), 4)
        if nu + prijs > k["plafond"] + 1e-9:
            raise Geweigerd(f"plafond bereikt: ${nu:.2f} + ${prijs:.3f} > ${k['plafond']:.2f}; geen aanvraag")
        r = {"id": "WK-" + uuid.uuid4().hex[:10], "sleutel": sleutel, "model": model, "wat": wat, "bedrag": prijs, "stand": "open",
             "tijd": kosten.opslag.nu(), "t": time.time(), "akkoord": akkoord or None, "module": module or None}
        k["boekingen"].append(r)
        bewaar_kosten(k)
        return r


def zet_stand(rid: str, stand: str, melding: str = "", **extra):
    with slot("kosten"):
        k = lees_kosten()
        for b in k["boekingen"]:
            if b["id"] == rid:
                b["stand"] = stand
                b.update(extra)
                if melding:
                    b["melding"] = melding[:200]
        bewaar_kosten(k)


def binnen(rel: str, mappen) -> Path | None:
    """realpath van een relatief pad, alleen als het in een van de mappen valt (symlinks en absolute paden vallen af)."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\x00" in rel:
        return None
    p = Path(os.path.realpath(HIER / rel))
    for m in mappen:
        basis = Path(os.path.realpath(HIER / m))
        if p.is_relative_to(basis) and p.is_file():
            return p
    return None


def is_beeld(p: Path) -> bool:
    from PIL import Image
    try:
        with Image.open(p) as im:
            im.verify()
        return True
    except Exception:  # noqa: BLE001
        return False


PID = "pkg-SZfffa361d7f-6d84a18a-e0a8f5403"  # het trends-pakket: de kosten staan op dit artikel
SCHETS_MODEL, EIND_MODEL = "gemini-3-pro-image", "gemini-3-pro-image"  # Richard 24-11 (OW-105306): "Het mag meer kosten. We gaan voor kwaliteit."
# Richard 24-11 (OW-106383): "De kwaliteit van de hoofdillustratie is slecht" (man aan bureau met hologram, warmbruin, cliché). Nu echte
# art direction: redactionele fotografie van een concrete scène, Europese setting, natuurlijk licht, lens en scherptediepte, ruimte voor de kop.
STIJL = ("Style: an editorial photograph for a serious Dutch business magazine, not an illustration, not a render. A concrete, believable scene "
         "from the article with real people at work in a European setting (the Netherlands or Belgium), natural daylight or practical light, "
         "shot on a 35mm or 50mm lens, shallow depth of field, true-to-life colours, subtle film grain, documentary feel. "
         "Composition: wide 16:9, one clear subject placed off-centre, calm negative space on one side as space for the headline. "
         "No holograms, no glowing orbs, no floating screens or interface overlays, no robots with a face, no blue-orange sci-fi glow, "
         "no stock-photo handshakes, no readable text, no letters, no numbers, no logos, no brand names.")


_SLEUTELVORM = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|((?:key|api[-_]?key|x-goog-api-key)\s*[=:]\s*)[^\s&\"',]+", re.I)


def maskeer(tekst: str) -> str:
    """Review codex4 (rsnel) punt 6: nooit een sleutel in een log, ook niet uit een onverwachte fout."""
    return _SLEUTELVORM.sub(lambda m: (m.group(1) or "") + "***", tekst)


def log(regel: dict):
    MEDIA.mkdir(exist_ok=True)
    with (MEDIA / "log.jsonl").open("a", encoding="utf-8") as f:
        f.write(maskeer(json.dumps(dict(regel, tijd=kosten.opslag.nu()), ensure_ascii=False)) + "\n")


def kern(opdracht: str) -> str:
    """Het onderwerp uit de opdracht: na de eerste dubbele punt, tot 'Stijl:' of de eerste punt."""
    t = opdracht.split(":", 1)[1] if ":" in opdracht else opdracht
    t = re.split(r"\bStijl:|\.\s", t)[0]
    return re.sub(r"\s+", " ", t).strip().strip("“”\"")[:120]


MAX_PX = {"schets": 1600}  # OW-106383: schetsen blijven klein; eindbeelden en zoekfoto's houden hun resolutie (tot 2560 px)


def bewaar_beeld(data: bytes, map_: str, naam: str) -> str:
    from PIL import Image
    d = MEDIA / map_
    d.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(data)).convert("RGB")
    m = MAX_PX.get(map_, 2560)
    im.thumbnail((m, m), Image.LANCZOS)
    pad = d / f"{naam}.jpg"
    im.save(pad, quality=90 if m > 1600 else 86)
    return str(pad.relative_to(HIER))


def zoek(b: dict) -> dict:
    onderwerp = kern(b.get("opdracht") or "")
    aanw = re.sub(r"\s+", " ", str(b.get("aanwijzing") or "")).strip()[:100]  # Richard OW-105246: zijn aanwijzing gaat mee in de zoekopdracht
    if aanw:
        onderwerp = f"{onderwerp} {aanw}".strip()
    if not onderwerp:
        return {"fout": "geen opdracht om op te zoeken"}
    uitsluiten = {str(x) for x in (b.get("uitsluiten") or []) if isinstance(x, str)}  # OW-106439: afgewezen en al aanwezige bronfoto's
    u = beeldbron.zoek([onderwerp], n=max(6, min(30, 6 + len(uitsluiten))), taal="nl")  # Richard 24-11: een rij van minstens 6 NIEUWE
    gezien = set(uitsluiten)
    vs = [v for v in u["voorstellen"] if f"{v['bron']}:{v['bron_id']}" not in gezien and not gezien.add(f"{v['bron']}:{v['bron_id']}")]
    if b.get("mid") == "T":  # OW-106383: voor het topbeeld eerst foto's van minstens 1920 px breed, breedste eerst
        vs.sort(key=lambda v: (int(v.get("breedte") or 0) < 1920, -int(v.get("breedte") or 0)))
    uit = []
    for i, v in enumerate(vs[:6]):
        req = urllib.request.Request(v["url_groot"], headers={"User-Agent": "Mozilla/5.0 (werkplek Richard van Hooijdonk)"})
        data = urllib.request.urlopen(req, timeout=60).read()
        src = bewaar_beeld(data, "zoek", f"{b['mid']}-{uuid.uuid4().hex[:6]}-{i + 1}")
        foto = f"https://www.pexels.com/photo/{v['bron_id']}/" if v["bron"] == "pexels" else f"https://pixabay.com/photos/id-{v['bron_id']}/"
        uit.append({"src": src, "bron_key": f"{v['bron']}:{v['bron_id']}", "alt": f"Foto bij: {onderwerp}", "maker": v.get("maker"), "bron": v["bron"], "licentie": v.get("licentie"),
                    "licentie_url": v.get("licentie_url"), "foto_url": foto, "soort": "foto"})
    log({"soort": "zoek", "mid": b.get("mid"), "onderwerp": onderwerp, "bronnen": u["bronnen"], "aantal": len(uit)})
    return {"beelden": uit, "bronnen": u["bronnen"], "onderwerp": onderwerp}


def _gemini_body(tekst: str, beelden: list, grootte: str = "") -> dict:
    """Het verzoek aan Gemini; een eindbeeld vraagt 2K (zelfde prijs als 1K bij Pro), zodat het niet als schets wordt opgeschaald."""
    from keten import naamgrens
    delen = [{"text": naamgrens.model_tekst(tekst)}]
    for p in beelden:
        delen.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(Path(p).read_bytes()).decode()}})
    cfg = {"aspectRatio": "16:9", **({"imageSize": grootte} if grootte else {})}
    return {"contents": [{"role": "user", "parts": delen}], "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": cfg}}


def _gemini(model: str, tekst: str, beelden: list[Path], wat: str, sleutel: str, akkoord: str = "", module: str = "", grootte: str = "") -> dict:
    """Eén beeld via Gemini, met het gedeelde register. Geeft {data, reservering} of {herhaling} (dan geen aanvraag) of gooit."""
    body = _gemini_body(tekst, beelden, grootte)
    k = beeld.sleutel()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": k})
    res = reserveer(model, wat, sleutel, akkoord, module)  # pas nu: alles wat lokaal mis kan gaan, is al gebeurd
    if "herhaling" in res:
        return res
    try:
        zet_stand(res["id"], "open", verzonden=True)
    except Exception:  # noqa: BLE001  niet verzonden: reservering vrijgeven
        with contextlib.suppress(Exception):
            zet_stand(res["id"], "vrijgegeven", "niet verzonden: register niet bij te werken")
        raise
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            ruw = r.read()
    except Exception as e:  # nooit de sleutel in een melding
        melding = f"Gemini mislukt: {type(e).__name__} {str(e)[:120].replace(k, '***')}"
        if beeld._niet_verzonden(e):
            zet_stand(res["id"], "vrijgegeven", melding)
            raise RuntimeError(melding) from None
        zet_stand(res["id"], "onzeker", melding)
        raise RuntimeError(f"{melding} (uitkomst onzeker; reservering {res['id']} telt mee)") from None
    try:
        antwoord = json.loads(ruw)
        p = [x for c in antwoord.get("candidates", []) for x in c.get("content", {}).get("parts", []) if "inlineData" in x]
        if not p:
            raise ValueError("Gemini gaf geen beeld terug")
        data = base64.b64decode(p[0]["inlineData"]["data"])
    except Exception as e:  # betaald maar geen bruikbaar beeld
        zet_stand(res["id"], "geboekt", "geen bruikbaar beeld")
        raise RuntimeError(f"betaald maar niet bruikbaar: {type(e).__name__} {str(e)[:100]} (reservering {res['id']})") from None
    zet_stand(res["id"], "geboekt", "sha256 " + hashlib.sha256(data).hexdigest()[:16])
    return {"data": data, "reservering": res["id"]}


def _prompt(opdracht: str, refs: list) -> str:  # TOEZICHT 24-11 (Richard OW-105145): nooit meer Richards eigen agents in een beeld
    return " ".join(x for x in (f"Scene: {opdracht}.", STIJL) if x)


def _refs(lijst) -> list[Path]:
    uit = []
    for r in lijst or []:
        p = binnen(r, REF_MAPPEN)
        if not p or not is_beeld(p):
            raise Geweigerd(f"referentie niet toegestaan: {str(r)[:80]}")
        uit.append(p)
    return uit


# Review codex4 r4: geen losse zinslijst meer maar een woordtoets. Na normaliseren (kleine letters; koppeltekens, apostrofs en leestekens
# worden spaties) is het een verwijzing naar Richards eigen agents als (a) een bezitswoord hooguit drie woorden vóór een agent- of
# robotwoord staat, of (b) een vaste aanduiding van zijn figuren voorkomt. "er zijn veel agents" of "bedrijven zijn AI-agents" blijft vrij.
BEZIT = {"richard", "richards", "mijn", "my", "his", "eigen", "own"}
FIGUUR = re.compile(r"^(agent|agents|robot\w*)$")
VAST = [re.compile(p) for p in (r"\brobotje", r"\bwhite robot", r"\bwit(te)? robot", r"\bteam (groen|green)", r"\breference image",
                                r"\brobot\w* (\w+ ){0,6}(presentatie|presentation|referentie|reference|huisstijl)")]


def geen_agents(opdracht: str) -> str | None:
    """Review codex4 24-11: ook een oude of aangepaste omschrijving mag Richards eigen agents niet meer vragen (Richard OW-105145)."""
    tekst = " ".join(re.sub(r"[^\w]+", " ", (opdracht or "").lower().replace("’", "'").replace("'s ", "s ")).split())
    woorden = tekst.split()
    raak = any(FIGUUR.match(w) and any(x in BEZIT for x in woorden[max(0, k - 3):k]) for k, w in enumerate(woorden))
    if raak or any(p.search(tekst) for p in VAST):
        return "Deze omschrijving vraagt om Richards eigen agents; die beelden maken we niet meer. Pas de omschrijving aan."
    return None


def met_aanwijzing(b: dict) -> dict:
    """Richard OW-105246: zijn aanwijzing gaat mee in de Gemini-beschrijving (en door de agent-toets)."""
    aanw = re.sub(r"\s+", " ", str(b.get("aanwijzing") or "")).strip()[:200]
    if aanw:
        b = dict(b, opdracht=f"{b.get('opdracht') or ''} Note from the editor: {aanw}")
    return b


def schets(b: dict) -> dict:
    b = met_aanwijzing(b)
    if (f := geen_agents(b.get("opdracht"))):
        return {"fout": f}
    tijdelijk = False
    refs = []  # geen referentiebeelden met agents meer (Richard 24-11)
    uit, fouten = [], []
    for i in range(3):
        try:
            r = _gemini(SCHETS_MODEL, _prompt(b["opdracht"], refs) + f" Variation {i + 1} of 3: a clearly different composition.", refs,
                        f"schets {b['mid']} {i + 1}/3", sleutel=f"{b['sleutel']}-{i + 1}")
            if "herhaling" in r:
                h = r["herhaling"]
                if h.get("src"):
                    uit.append({"src": h["src"], "soort": "schets", "alt": f"AI-schets bij: {kern(b['opdracht'])}", "generator": SCHETS_MODEL,
                                "reservering": h["id"], "licentie": "eigen generatie via Gemini API (Google-voorwaarden)"})
                else:
                    fouten.append(f"deze klik is al verwerkt ({h['id']}, {h['stand']}); geen nieuwe aanvraag")
                continue
            src = bewaar_beeld(r["data"], "schets", f"{b['mid']}-{uuid.uuid4().hex[:6]}-{i + 1}")
            zet_stand(r["reservering"], "geboekt", src=src)
            uit.append({"src": src, "bron_key": "sha256:" + hashlib.sha256(r["data"]).hexdigest()[:16], "soort": "schets", "alt": f"AI-schets bij: {kern(b['opdracht'])}", "generator": SCHETS_MODEL,
                        "reservering": r["reservering"], "licentie": "eigen generatie via Gemini API (Google-voorwaarden)"})
        except Exception as e:  # noqa: BLE001
            fouten.append(str(e)[:200]); tijdelijk = _tijdelijk(e)  # review codex4 r12: de foutsoort gaat mee naar de wachtrij
            break  # na een fout (plafond, geen regel, onzeker) geen volgende aanvraag
    log({"soort": "schets", "mid": b.get("mid"), "aantal": len(uit), "fouten": fouten})
    return {"beelden": uit, "fouten": fouten, "tijdelijk": bool(fouten) and tijdelijk}


def eindbeeld(b: dict) -> dict:
    b = met_aanwijzing(b)
    if (f := geen_agents(b.get("opdracht"))):
        return {"fout": f}
    sch = binnen(b.get("schets", ""), (SCHETS_MAP,))
    if not sch or not is_beeld(sch):
        return {"fout": "kies eerst een schets"}
    try:
        refs = []
        r = _gemini(EIND_MODEL, "Make a polished final version of this sketch, same composition and subject. " + _prompt(b["opdracht"], refs),
                    [sch], f"eindbeeld {b['mid']}", sleutel=b["sleutel"], grootte="2K")
    except Exception as e:  # noqa: BLE001
        log({"soort": "eindbeeld", "mid": b.get("mid"), "fout": str(e)[:200]})
        return {"fout": str(e)[:200], "tijdelijk": _tijdelijk(e)}
    if "herhaling" in r:
        h = r["herhaling"]
        if not h.get("src"):
            return {"fout": f"deze klik is al verwerkt ({h['id']}, {h['stand']}); geen nieuwe aanvraag"}
        src, rid = h["src"], h["id"]
    else:
        src, rid = bewaar_beeld(r["data"], "eind", f"{b['mid']}-{uuid.uuid4().hex[:6]}"), r["reservering"]
        zet_stand(rid, "geboekt", src=src)
    log({"soort": "eindbeeld", "mid": b.get("mid"), "src": src, "reservering": rid})
    return {"beeld": {"src": src, "soort": "eind", "alt": f"AI-beeld bij: {kern(b['opdracht'])}", "generator": EIND_MODEL, "reservering": rid,
                      "licentie": "eigen generatie via Gemini API (Google-voorwaarden)"}}


def controleer_stand(s, extra_src=None) -> str | None:
    """Punt 7: alleen een object; elk 'src' een relatief mediapad; nergens javascript:/data:-URL's. Geeft een fout of None.
    extra_src: een tweede toegestane vorm (POST /uiting: de eindbestanden van makers onder /uit/, maker-api §5)."""
    if not isinstance(s, dict):
        return "stand moet een object zijn"
    def loop(x, sleutel=""):
        if isinstance(x, dict):
            for k_, v_ in x.items():
                f = loop(v_, str(k_))
                if f:
                    return f
        elif isinstance(x, list):
            for v_ in x:
                f = loop(v_, sleutel)
                if f:
                    return f
        elif isinstance(x, str):
            if sleutel in ("src", "href") and not SRC_RE.fullmatch(x) and not (extra_src is not None and extra_src.fullmatch(x) and ".." not in x):
                return f"ongeldig pad in '{sleutel}'"
            if re.search(r"(?i)\b(javascript|vbscript|data)\s*:", x) and sleutel in ("src", "href", "url"):
                return "script-URL geweigerd"
            if sleutel.endswith("_url") and x and not re.match(r"(?i)https?://", x.strip()):  # review codex4 r5: bron_url, foto_url, maker_url ...
                return f"alleen http(s) in '{sleutel}'"
        return None
    return loop(s)


def js_waarde(pad: Path, leeg) -> str:
    """JSON veilig in een <script>: opnieuw geserialiseerd, met <, > en & als \\u-escape (punt 7)."""
    try:
        w = json.loads(pad.read_text(encoding="utf-8")) if pad.exists() else leeg
    except ValueError:
        w = leeg
    return json.dumps(w, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


SESSIES: dict[str, float] = {}   # sessietoken → vervaltijd (uitgegeven bij elke paginalading)
# Richard 24-11 (OW-106377): de nieuwe werkplek (v2) is de standaard; de oude blijft op -v1, en -v2 blijft werken. Zelfde stand.
PAGINAS = {"/posttekst176.html": "posttekst176.html", "/module-werkplek.html": "module-werkplek-v2.html", "/module-werkplek-v2.html": "module-werkplek-v2.html", "/module-werkplek-v1.html": "module-werkplek.html",
           "/werkboard-demo.html": "werkboard-demo.html",  # WP0: zelfstandige demo, bestaande sessie-injectie
           "/uiting-nieuwsbrief.html": "uiting-nieuwsbrief.html", "/publicatieboard.html": "publicatieboard.html",  # board B1: los en als tab "Board"
           # mediatabs (stijl/maker-api.md §6): één generator maak_uiting_media.py, los en als tab in de creatie
           "/uiting-social.html": "uiting-social.html", "/uiting-infographic.html": "uiting-infographic.html", "/uiting-video.html": "uiting-video.html",
           "/uiting-ebook.html": "uiting-ebook.html", "/uiting-keynote.html": "uiting-keynote.html"}
# Richard 24-11 (OW-106492): een uiting (nieuwsbrief, social, video …) is een zelfstandig onderdeel met eigen opslag, revisie en goedkeuring,
# los van de werkplek-stand; later te hangen onder een "creatie" of een centraal board
UITINGEN = HIER / "uitingen"
UITING_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
# Correctiecontract stijl/correctie-api.md §2-§3 (24-11): POST /uiting controleert schema en invarianten; een schending → 400 met reden.
UITING_LIJSTEN = ("correcties", "vragen", "feedback", "log", "goedkeuringen")
UITING_VELDEN = ("soort", "taal", "titel", "blokken", *UITING_LIJSTEN, "stappen", "gewijzigd")  # §2 en §6.10: alle verplicht
CORR_STATUS = {"open", "akkoord", "nognietgoed", "vallen"}
VRAAG_STATUS = {"open", "beantwoord", "akkoord", "afgewezen"}
STAP_NAMEN = ("richting", "uitwerken", "correcties", "goedkeuren", "concept")
STAP_STATUS = {"open", "bezig", "klaar"}
OPM_STATUS = {"open", "verstuurd", "beantwoord", "verwerkt"}
SHA16_RE = re.compile(r"[0-9a-f]{16}")
# r2 §6.8 grenzen en §6.7 veiligheid
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
MAX_BLOKKEN, MAX_HTML, MAX_LOG = 2_000, 200_000, 2_000  # nacht 25-11: blokken 200 → 2000 (e-book ±800 blokken)
VRAAG_SLEUTEL_RE = re.compile(r"vraag-[a-z0-9][a-z0-9-]{0,39}-[A-Za-z0-9_-]{1,40}")
# §6.7 allowlist; hr, figure, figcaption en target, rel, data-src, data-width, data-align, colspan, rowspan staan erbij omdat de echte
# nieuwsbrief (uiting-nieuwsbrief.html) ze gebruikt of omdat ze bij de toegestane tabel horen (voorstel aan het contract, zie rapport r3)
HTML_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "b", "i", "u", "a", "ul", "ol", "li", "br", "span", "div", "img",
             "table", "thead", "tbody", "tfoot", "tr", "td", "th", "caption", "colgroup", "col", "hr", "figure", "figcaption"}
HTML_ATTR = {"href", "src", "style", "alt", "title", "class", "data-type", "data-background-color",
             "target", "rel", "data-src", "data-width", "data-align", "colspan", "rowspan"}
_URL_ATTR = {"href", "src", "data-src"}
# style: alleen deze eigenschappen; waarden zonder escapes, commentaar, url of andere functies dan kleurfuncties (Astra r3)
_CSS_EIGENSCHAP_RE = re.compile(r"background-color|color|padding(-(top|right|bottom|left))?|margin(-(top|right|bottom|left))?|text-align|"
                                r"font(-[a-z]+)?|border(-[a-z]+)*|width|max-width|display")
_CSS_FUNCTIES = {"rgb", "rgba", "hsl", "hsla"}


def stijl_fout(w: str) -> str | None:
    """Eén style-attribuut (al zonder HTML-entities): None als elke declaratie een toegestane eigenschap met een veilige waarde is."""
    if re.search(r"[\\<>{}@]|/\*|[\x00-\x08\x0b-\x1f\x7f]", w):
        return "deze stijl bevat escapes, commentaar of verboden tekens"
    for d in w.split(";"):
        if not d.strip():
            continue
        eig, dubbelepunt, waarde = d.partition(":")
        if not dubbelepunt or not _CSS_EIGENSCHAP_RE.fullmatch(eig.strip().lower()):
            return f"de stijl-eigenschap '{eig.strip()[:40]}' is niet toegestaan"
        for f in re.findall(r"([A-Za-z0-9_-]*)\s*\(", waarde):
            if f.lower() not in _CSS_FUNCTIES:
                return f"de stijlfunctie '{f[:20]}(' is niet toegestaan"
        if re.search(r"(?i)expression|javascript|vbscript|url", waarde):
            return "deze stijlwaarde is niet toegestaan"
    return None
_SCHEMA_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")
_OPEN_TAG_RE = re.compile(r"<\s*[A-Za-z!/?]")


class _HtmlToets(HTMLParser):
    """§6.7: één HTML-string tegen de allowlist; elke afwijking komt in self.fout. convert_charrefs=False: tekst blijft ruw, zodat een
    losse '<' gevolgd door een letter (half afgebroken tag, die met het volgende blok samen een tag kan vormen) zichtbaar blijft."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.fout = None

    def _zet(self, f):
        self.fout = self.fout or f

    def handle_starttag(self, tag, attrs):
        if tag not in HTML_TAGS:
            return self._zet(f"de HTML-tag <{tag}> is niet toegestaan")
        for n, w in attrs:
            w = w or ""
            if n not in HTML_ATTR:
                return self._zet(f"het attribuut '{n}' op <{tag}> is niet toegestaan")
            schoon = re.sub(r"[\x00-\x20\x7f]", "", w)
            if n in _URL_ATTR:
                m = _SCHEMA_RE.match(schoon)
                if m and m.group(1).lower() not in ("http", "https"):
                    return self._zet(f"alleen http(s)- of relatieve links zijn toegestaan ('{m.group(1)}:' niet)")
            if n == "style":
                f = stijl_fout(w)  # html.parser heeft de entities in w al omgezet
                if f:
                    return self._zet(f)
            if n in ("colspan", "rowspan") and not w.isdigit():
                return self._zet(f"'{n}' moet een getal zijn")

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag not in HTML_TAGS:
            self._zet(f"de HTML-tag </{tag}> is niet toegestaan")

    def handle_data(self, data):
        if _OPEN_TAG_RE.search(data):
            self._zet("de HTML bevat een onvolledige tag")

    def handle_comment(self, data):
        self._zet("HTML-commentaar is niet toegestaan")

    def handle_decl(self, decl):
        self._zet("HTML-declaraties zijn niet toegestaan")

    handle_pi = unknown_decl = handle_decl


def html_toets(h: str) -> str | None:
    """Eén HTML-string (blokinhoud, versie, voorstel, correctie): None als alles binnen de allowlist valt."""
    if "<" not in h and "&" not in h:
        return None
    p = _HtmlToets()
    p.feed(h)
    if _OPEN_TAG_RE.search(p.rawdata or ""):  # wat de parser nog niet kon afronden (bijv. '<scr' aan het eind) vóór close() bekijken
        p._zet("de HTML bevat een onvolledige tag")
    p.close()
    return p.fout


def html_fout(x) -> str | None:
    """Loopt door blokinhoud: een string is HTML (allowlist); in een object (beeld, video …) mag geen tekst een script, on*-attribuut of
    script-URL bevatten (die tekst wordt als tekst getoond, maar zo kan hij ook later nooit als HTML schade doen)."""
    if isinstance(x, str):
        return html_toets(x)
    for t in _teksten(x):
        if "<" in t and html_toets(t):
            return "tekst in een object bevat HTML buiten de toegestane set"
        if re.match(r"(?i)\s*(javascript|vbscript|data)\s*:", re.sub(r"[\x00-\x20]", "", _html.unescape(t))):
            return "een javascript:- of data:-link wordt niet bewaard"
    return None


def _teksten(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for y in x.values():
            yield from _teksten(y)
    elif isinstance(x, list):
        for y in x:
            yield from _teksten(y)


def _te_groot(inhoud) -> bool:
    """§6.8: 200 000 tekens per inhoud (één blok of één versie), nooit opgeteld over de versiegeschiedenis."""
    return len(inhoud if isinstance(inhoud, str) else json.dumps(inhoud, ensure_ascii=False)) > MAX_HTML


def _tijd(s):
    """ISO-tijd (met Z of offset) → datetime in UTC, anders None."""
    import datetime as _dt
    if not isinstance(s, str) or not s:
        return None
    try:
        d = _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)


def migreer_oude_uiting(oud: dict) -> dict:
    """§6.1: de oude nieuwsbriefvorm deterministisch in de nieuwe vorm: blok b<n>, soort tekst, versie 1 = ongewijzigde HTML door 'migratie',
    goedgekeurd → goedkeuringen[0]. De tijd van versie 1 telt bij de controle niet mee (de pagina zet de eigen klok)."""
    g = oud.get("goedgekeurd")
    return {"soort": oud.get("soort") or "nieuwsbrief", "taal": oud.get("taal") or "nl", "titel": "",
            "blokken": [{"id": f"b{i + 1}", "soort": "tekst", "inhoud": h, "v": 1, "opmerkingen": [],
                         "versies": [{"v": 1, "inhoud": h, "door": "migratie"}]} for i, h in enumerate(oud.get("blokken") or [])],
            "correcties": [], "vragen": [], "feedback": [], "log": [], "stappen": {},
            "goedkeuringen": [{"tijd": g.get("tijd"), "sha": str(g.get("sha") or "")[:16], "versie": 1}] if isinstance(g, dict) else [],
            "gewijzigd": bool(oud.get("gewijzigd"))}


def _is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def is_oude_uiting(u) -> bool:
    """De vorm van de eerste nieuwsbriefpagina (24-11): {soort, taal, blokken:[html], goedgekeurd, gewijzigd}, zonder correctievelden."""
    if not isinstance(u, dict) or any(k in u for k in (*UITING_LIJSTEN, "stappen")):
        return False
    bl = u.get("blokken", [])
    return isinstance(bl, list) and all(isinstance(b, str) for b in bl)


def _js_getal(x) -> str:
    """Number.prototype.toString (ECMAScript §6.1.6.1.20) voor een double: kortste cijfers, exponent vanaf 1e21 en onder 1e-6."""
    import decimal
    import math
    x = float(x)
    if math.isnan(x) or math.isinf(x):
        return "null"  # JSON.stringify(NaN/Infinity) = null
    if x == 0:
        return "0"  # ook -0
    teken = "-" if x < 0 else ""
    t = decimal.Decimal(repr(abs(x))).normalize().as_tuple()
    cijfers = "".join(map(str, t.digits))
    k, n = len(cijfers), len(cijfers) + t.exponent  # waarde = 0.cijfers × 10^n
    if k <= n <= 21:
        s = cijfers + "0" * (n - k)
    elif 0 < n <= 21:
        s = cijfers[:n] + "." + cijfers[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * (-n) + cijfers
    else:
        e = n - 1
        s = cijfers[0] + ("." + cijfers[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return teken + s


def _js_tekst(s: str) -> str:
    """JSON.stringify van een string (well-formed): ", \\ en stuurtekens geëscapet, losse surrogaten als \\udxxx, de rest letterlijk."""
    uit = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            uit.append('\\"')
        elif ch == "\\":
            uit.append("\\\\")
        elif ch in "\b\f\n\r\t":
            uit.append({"\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}[ch])
        elif o < 0x20 or 0xD800 <= o <= 0xDFFF:
            uit.append(f"\\u{o:04x}")
        else:
            uit.append(ch)
    uit.append('"')
    return "".join(uit)


_INDEX_RE = re.compile(r"0|[1-9][0-9]*")


def js_stringify(x) -> str:
    """JSON.stringify zoals V8 het doet voor JSON-data: getallen als JS-Number, objectsleutels die array-index zijn eerst en oplopend."""
    if x is None:
        return "null"
    if x is True:
        return "true"
    if x is False:
        return "false"
    if isinstance(x, int):
        return str(x) if abs(x) < 2 ** 53 else _js_getal(float(x)) if abs(x) < 1.8e308 else "null"
    if isinstance(x, float):
        return _js_getal(x)
    if isinstance(x, str):
        return _js_tekst(x)
    if isinstance(x, (list, tuple)):
        return "[" + ",".join(js_stringify(y) for y in x) + "]"
    if isinstance(x, dict):
        index = sorted((k for k in x if _INDEX_RE.fullmatch(k) and int(k) < 2 ** 32 - 1), key=int)
        rest = [k for k in x if k not in set(index)]
        return "{" + ",".join(_js_tekst(k) + ":" + js_stringify(x[k]) for k in index + rest) + "}"
    raise TypeError(type(x).__name__)


def uiting_sha(blokken: list) -> str:
    """Invariant 4: sha256 (eerste 16 hex, UTF-8; losse surrogaten zijn al geëscapet) over
    JSON.stringify(blokken.map(b => [b.id, b.v])) + JSON.stringify(blokken.map(b => b.verwijderd ? null : b.inhoud))."""
    inhoud = [None if b.get("verwijderd") else b.get("inhoud") for b in blokken]
    return hashlib.sha256((js_stringify([[b["id"], b["v"]] for b in blokken]) + js_stringify(inhoud)).encode("utf-8")).hexdigest()[:16]


def _controleer_oude_uiting(u: dict, oud) -> str | None:
    if len(u.get("blokken") or []) > MAX_BLOKKEN:
        return f"te veel blokken (meer dan {MAX_BLOKKEN})"
    if any(_te_groot(h) for h in u.get("blokken") or []):
        return f"een blok is te groot (meer dan {MAX_HTML} tekens)"
    for h in u.get("blokken") or []:
        f = html_toets(h)
        if f:
            return f
    if not isinstance(u.get("gewijzigd", False), bool):
        return "'gewijzigd' moet waar of onwaar zijn"
    g = u.get("goedgekeurd")
    if g is not None and not (isinstance(g, dict) and isinstance(g.get("tijd"), str) and isinstance(g.get("sha"), str)):
        return "'goedgekeurd' moet leeg zijn of een tijd en sha hebben"
    if isinstance(oud, dict) and not is_oude_uiting(oud):
        return "deze uiting staat al in de nieuwe vorm met versies; de oude vorm zou die geschiedenis wissen"
    if isinstance(oud, dict) and oud.get("goedgekeurd") and g != oud.get("goedgekeurd"):
        return "de bestaande goedkeuring mag niet vervangen of gewist worden; keur opnieuw goed in de nieuwe vorm"
    if isinstance(oud, dict) and g and g == oud.get("goedgekeurd") and u.get("blokken") != oud.get("blokken") and not u.get("gewijzigd"):
        return "de tekst is gewijzigd na de goedkeuring, maar staat niet als gewijzigd gemarkeerd"
    return None


def _velden(x, nodig: dict, waar: str) -> str | None:
    """Verplichte velden met hun type: {'naam': (types…)}."""
    if not isinstance(x, dict):
        return f"{waar} moet een object zijn"
    for k, t in nodig.items():
        if k not in x:
            return f"{waar} mist '{k}'"
        if t and not (isinstance(x[k], t) and not (isinstance(x[k], bool) and bool not in (t if isinstance(t, tuple) else (t,)))):
            return f"'{k}' bij {waar} heeft een verkeerd type"
    return None


def bron_sleutel(it) -> str:
    """Bron-identiteit van een voorstel (§3.5), gelijk aan bronSleutel() in stijl/correctie.js: bron_key, anders afgeleid uit een
    Pexels/Pixabay-adres of -bestandsnaam, anders src of id."""
    if not isinstance(it, dict):
        return ""
    if it.get("bron_key"):
        return str(it["bron_key"])
    i = it.get("inhoud") if isinstance(it.get("inhoud"), dict) else {}
    if i.get("bron_key"):
        return str(i["bron_key"])
    u = str(it.get("foto_url") or it.get("bron_url") or i.get("foto_url") or i.get("bron_url") or "")
    src = str(it.get("src") or i.get("src") or "")
    m = re.search(r"pexels\.com/photo/(?:[^/]*-)?(\d+)", u)
    if m:
        return "pexels:" + m.group(1)
    m = re.search(r"pixabay\.com/(?:photos|illustrations|vectors)/(?:id-)?(?:[^/]*-)?(\d+)", u)
    if m:
        return "pixabay:" + m.group(1)
    m = re.search(r"-(pexels|pixabay)-(\d+)\.(?:jpe?g|png|webp)$", src)
    if m:
        return m.group(1) + ":" + m.group(2)
    return str(src or it.get("id") or "")


# r7 (Astra r6): vragen en opmerkingen liggen vast, alleen hun status gaat vooruit
VRAAG_VOLGT = {"open": {"open", "beantwoord"}, "beantwoord": {"beantwoord", "akkoord", "afgewezen"}, "akkoord": {"akkoord"},
               "afgewezen": {"afgewezen"}}
# per soort de volgorde die correctie.js echt gebruikt: een opdracht gaat meteen als taak; een vraag pas na antwoord en akkoord (§3.6)
OPM_VOLGORDE = {"opdracht": ("open", "verstuurd", "beantwoord", "verwerkt"), "vraag": ("open", "beantwoord", "verstuurd", "verwerkt")}
OPM_VAST = ("id", "tekst", "soort", "tijd", "citaat", "tijdcode", "segment")


def _opm_stap_fout(oo: dict, no: dict, waar: str) -> str | None:
    """Eén bewaarde opmerking (oo) tegen haar nieuwe stand (no): vaste velden gelijk, status alleen vooruit."""
    if any(no.get(k) != oo.get(k) for k in OPM_VAST):
        return f"opmerking {oo.get('id')} bij {waar} ligt vast (tekst, soort, tijd, citaat, tijdcode)"
    volg = OPM_VOLGORDE.get(str(oo.get("soort")), ())
    if oo.get("status") is not None:  # Astra r7: een gezette status is verplicht en bekend; hij valt nooit stil weg
        if "status" not in no or (no["status"] not in volg if volg else no["status"] != oo["status"]):
            return f"opmerking {oo.get('id')} bij {waar} moet een geldige status houden (was {oo.get('status')})"
    if oo.get("status") in volg and no.get("status") in volg and volg.index(no["status"]) < volg.index(oo["status"]):
        return f"de status van opmerking {oo.get('id')} bij {waar} kan niet terug ({oo.get('status')} → {no.get('status')})"
    return None


def opm_lijst_fout(oud_l, nieuw_l, waar: str) -> str | None:
    """Bewaarde opmerkingen verdwijnen niet en liggen vast; nieuwe komen erbij."""
    nieuw = {o.get("id"): o for o in nieuw_l or [] if isinstance(o, dict)}
    for oo in oud_l or []:
        if not isinstance(oo, dict):
            continue
        no = nieuw.get(oo.get("id"))
        if no is None:
            return f"opmerking {oo.get('id')} bij {waar} mag niet verdwijnen"
        f = _opm_stap_fout(oo, no, waar)
        if f:
            return f
    return None


def vast_van(oud, opgeslagen=None) -> dict:
    """Per blok de versie die bij de laatste bewaarde goedkeuring hoorde (Astra r3: zonder klanttijden). De server bewaart dit zelf als
    'vast' naast de uiting; ontbreekt het, dan ligt elke versie die nu op schijf staat vast zodra er een goedkeuring is (veilige kant)."""
    if isinstance(opgeslagen, dict):
        return opgeslagen
    if is_oude_uiting(oud):
        return {f"b{i + 1}": 1 for i in range(len(oud.get("blokken") or []))} if oud.get("goedgekeurd") else {}
    if isinstance(oud, dict) and oud.get("goedkeuringen"):
        return {b.get("id"): b.get("v") for b in oud.get("blokken") or [] if isinstance(b, dict)}
    return {}


def vast_na(u, oud, vast: dict) -> dict | None:
    """Na een geaccepteerde opslag: bij een nieuwe goedkeuring liggen de huidige versies vast, anders blijft het oude 'vast'."""
    if is_oude_uiting(u):
        return None  # oude vorm: geen versies; bij migratie volgt 'vast' uit 'goedgekeurd'
    basis = migreer_oude_uiting(oud) if is_oude_uiting(oud) else oud if isinstance(oud, dict) else {}
    if len(u["goedkeuringen"]) > len(basis.get("goedkeuringen") or []):
        return {b["id"]: b["v"] for b in u["blokken"]}
    return dict(vast)


# maker-api §8.2 (24-11): voor deze soorten is de claimcheck een serverpoort bij Goedkeuren. Het claimcheck-blok (huidige versie) heeft
# ok:true en dekt exact de huidige [id, v] van alle niet-verwijderde blokken behalve zichzelf (in volgorde) en de src van de huidige
# bestand-blokken. Elke nieuwe render of inhoudswijziging geeft een nieuwe v, dus dan eerst een nieuwe claimcheck.
CLAIMCHECK_SOORTEN = ("social", "infographic", "video", "ebook", "keynote")


def claimcheck_dekking(u) -> dict:
    bl = [b for b in (u.get("blokken") or []) if isinstance(b, dict) and not b.get("verwijderd")]
    return {"blokken": [[b.get("id"), b.get("v")] for b in bl if b.get("soort") != "claimcheck"],
            "bestanden": [b["inhoud"].get("src") for b in bl if b.get("soort") == "bestand" and isinstance(b.get("inhoud"), dict)]}


import sys as _vorm_sys
_vorm_sys.path.insert(0, str(Path(__file__).resolve().parent / 'gedeeld'))

def claimcheck_fout(u) -> str | None:
    """None als goedkeuren mag; anders de reden in gewone taal (dezelfde regel rekent de mediatab lokaal na)."""
    if not isinstance(u, dict) or u.get("soort") not in CLAIMCHECK_SOORTEN:
        return None
    from vormpoort import vereis_bewijs
    try:
        vereis_bewijs(u)
    except (ValueError, OSError) as exc:
        return str(exc)
    cc = [b for b in (u.get("blokken") or []) if isinstance(b, dict) and b.get("soort") == "claimcheck" and not b.get("verwijderd")]
    if not cc:
        return "goedkeuren kan pas na een claimcheck; de maker heeft er nog geen gedaan"
    if len(cc) > 1:
        return "er staan meerdere claimchecks in deze uiting; er mag er één zijn"
    i = cc[0].get("inhoud")
    if not isinstance(i, dict) or i.get("ok") is not True:
        n = sum(1 for x in (i.get("punten") or []) if isinstance(x, dict) and str(x.get("status") or "").upper() not in ("OK", "GEKOPPELD")) if isinstance(i, dict) else 0
        return "de claimcheck is niet geslaagd" + (f" ({n} claim{'s' if n != 1 else ''} nog niet in orde)" if n else "") + "; goedkeuren kan pas na een geslaagde claimcheck"
    d = i.get("dekt")
    if not isinstance(d, dict) or d.get("blokken") != claimcheck_dekking(u)["blokken"] or d.get("bestanden") != claimcheck_dekking(u)["bestanden"]:
        return "de claimcheck hoort bij een oudere versie (er is daarna iets gewijzigd of opnieuw gemaakt); wacht tot de maker de feiten opnieuw heeft gecontroleerd; daarna kun je akkoord geven"
    return None


def controleer_uiting(u, oud, vast: dict | None = None) -> str | None:
    """Schema (§2, §6.10) en invarianten 1-4, 6, 7 (§3, §6) van het correctiecontract; `oud` = de uiting zoals ze op schijf staat (of None).
    Geeft een fout in gewone taal of None."""
    if not isinstance(u, dict):
        return "een uiting moet een object zijn"
    if is_oude_uiting(u):
        if (u.get("soort") or "nieuwsbrief") != "nieuwsbrief":  # Astra r1: de oude vorm (met 'goedgekeurd') zou de claimcheckpoort omzeilen
            return "de oude vorm (losse HTML-blokken met 'goedgekeurd') is alleen voor de nieuwsbrief; bewaar deze uiting in de nieuwe vorm met blokken en versies"
        return _controleer_oude_uiting(u, oud)
    # oude vorm op schijf → eerste opslag in de nieuwe vorm: vergelijk met de deterministische migratie (§6.1)
    van_oud = is_oude_uiting(oud)
    if isinstance(oud, dict) and oud and u.get("soort") != (oud.get("soort") or "nieuwsbrief"):  # Astra-delta: soort ligt vast (de oude vorm is nieuwsbrief),
        return "de soort van een uiting ligt vast na de eerste opslag; maak voor een ander medium een nieuwe uiting"  # anders blijft een goedkeuring zonder claimcheck staan
    if van_oud and u.get("goedkeuringen"):  # Astra r1: een media-goedkeuring uit de oude opslag gaat alleen mee met een geldige claimcheck (§8.2)
        f = claimcheck_fout(u)
        if f:
            return f
    vast = vast_van(oud, vast)
    oud = migreer_oude_uiting(oud) if van_oud else oud if isinstance(oud, dict) else {}
    for k in UITING_VELDEN:
        if k not in u:
            return f"de uiting mist het verplichte veld '{k}'"
    for k in ("soort", "taal"):
        if not isinstance(u[k], str) or not u[k]:
            return f"'{k}' moet een niet-lege tekst zijn"
    if not isinstance(u["titel"], str):
        return "'titel' moet tekst zijn"
    if not isinstance(u["blokken"], list):
        return "'blokken' moet een lijst zijn"
    for k in UITING_LIJSTEN:
        if not isinstance(u[k], list) or not all(isinstance(x, dict) for x in u[k]):
            return f"'{k}' moet een lijst van objecten zijn"
    if not isinstance(u["stappen"], dict):
        return "'stappen' moet een object zijn"
    if not isinstance(u["gewijzigd"], bool):
        return "'gewijzigd' moet waar of onwaar zijn"
    if len(u["blokken"]) > MAX_BLOKKEN:
        return f"te veel blokken (meer dan {MAX_BLOKKEN})"
    if len(u["log"]) > MAX_LOG:
        return f"het log is te lang (meer dan {MAX_LOG} regels)"
    for k, wat, nodig in (("correcties", "correctie", {"id": str, "blok": str, "v_oud": int, "v_nieuw": int, "status": str, "tijd": str, "inhoud": None}),
                          ("vragen", "vraag", {"id": str, "onderdeel": dict, "tekst": str, "status": str, "tijd": str}),
                          ("feedback", "feedback", {"id": str, "tekst": str, "tijd": str})):
        gezien = set()
        for x in u[k]:
            f = _velden(x, nodig, f"een {wat}")
            if f:
                return f
            if not ID_RE.fullmatch(x["id"]):
                return f"een {wat} heeft geen geldige id (letters, cijfers, - of _, hooguit 40)"
            if x["id"] in gezien:
                return f"{wat} {x['id']} staat er twee keer in"
            gezien.add(x["id"])
    for c in u["correcties"]:  # inhoud is verplicht (§2): de voorgestelde tekst tot Akkoord
        if _te_groot(c["inhoud"]):
            return f"correctie {c['id']} is te groot (meer dan {MAX_HTML} tekens)"
        f = html_fout(c["inhoud"])
        if f:
            return f"correctie {c['id']}: {f}"

    def opm_fout(lijst, waar) -> str | None:
        if not isinstance(lijst, list):
            return f"opmerkingen bij {waar} moeten een lijst zijn"
        for o in lijst:
            f = _velden(o, {"id": str, "tekst": str, "soort": str, "tijd": str, "status": str}, f"een opmerking bij {waar}")
            if f:
                return f
            if o["soort"] not in ("vraag", "opdracht") or o["status"] not in OPM_STATUS:
                return f"een opmerking bij {waar} heeft een onbekende soort of status"
            if not ID_RE.fullmatch(o["id"]):
                return f"een opmerking bij {waar} heeft geen geldige id"
        return None

    # blokken + invariant 1: versies 1..n opeenvolgend, blok.v = n, inhoud = inhoud van versie n
    corr = u["correcties"]
    ids, per_id = set(), {}
    for b in u["blokken"]:
        f = _velden(b, {"id": str, "soort": str, "inhoud": None, "versies": list, "v": int, "opmerkingen": list}, "een blok")
        if f:
            return f
        if not ID_RE.fullmatch(b["id"]) or not b["soort"]:
            return "een blok-id mag alleen letters, cijfers, - en _ bevatten (hooguit 40), en een blok heeft een soort"
        if b["id"] in ids:
            return f"blok {b['id']} staat er twee keer in"
        ids.add(b["id"])
        vs = b["versies"]
        if not vs:
            return f"blok {b['id']} heeft geen versies"
        for x in vs:
            f = _velden(x, {"v": int, "inhoud": None, "door": str, "tijd": str}, f"een versie van blok {b['id']}")
            if f:
                return f
        if [x["v"] for x in vs] != list(range(1, len(vs) + 1)):
            return f"de versies van blok {b['id']} moeten 1, 2, 3 … zijn, zonder sprong (een nieuwe versie is v+1)"
        if b["v"] != len(vs):
            return f"blok {b['id']} staat op versie {b['v']}, maar de hoogste versie is {len(vs)}"
        if "verwijderd" in b and not isinstance(b["verwijderd"], bool):
            return f"'verwijderd' bij blok {b['id']} moet waar of onwaar zijn"
        if any(_te_groot(x["inhoud"]) for x in [b, *vs]):
            return f"blok {b['id']} is te groot (meer dan {MAX_HTML} tekens in één versie)"
        if b["inhoud"] != vs[-1]["inhoud"]:
            return f"de inhoud van blok {b['id']} is niet die van versie {b['v']}"
        for x in vs:
            f = html_fout(x["inhoud"])
            if f:
                return f"blok {b['id']} versie {x['v']}: {f}"
        if b.get("keuze") is not None and not isinstance(b["keuze"], str):
            return f"de keuze bij blok {b['id']} moet tekst zijn"
        if "voorstellen" in b:
            if not (isinstance(b["voorstellen"], list) and all(isinstance(x, dict) for x in b["voorstellen"])):
                return f"de voorstellen bij blok {b['id']} moeten een lijst zijn"
            vid = set()
            for x in b["voorstellen"]:
                if not isinstance(x.get("id"), str) or not ID_RE.fullmatch(x["id"]) or "inhoud" not in x:
                    return f"een voorstel bij blok {b['id']} heeft een geldige id en een inhoud nodig"
                if x["id"] in vid:
                    return f"voorstel {x['id']} staat twee keer bij blok {b['id']}"
                vid.add(x["id"])
                if _te_groot(x.get("inhoud")):
                    return f"een voorstel bij blok {b['id']} is te groot"
                f = html_fout(x.get("inhoud"))
                if f:
                    return f"een voorstel bij blok {b['id']}: {f}"
        if "weg" in b and not (isinstance(b["weg"], dict) and all(x is True for x in b["weg"].values())):
            return f"'weg' bij blok {b['id']} moet per weggeklikte bron 'true' zijn"
        f = opm_fout(b["opmerkingen"], f"blok {b['id']}")
        if f:
            return f
        per_id[b["id"]] = b

    # wat op schijf staat: geen blok verdwijnt (alleen verwijderd:true), geen versie verdwijnt of verandert
    o_g = oud.get("goedkeuringen") or []
    laatste_g = _tijd(o_g[-1].get("tijd")) if o_g and isinstance(o_g[-1], dict) else None
    for ob in oud.get("blokken") or []:
        if not isinstance(ob, dict):
            continue
        nb = per_id.get(ob.get("id"))
        if nb is not None:  # §3.5 (Astra r4): weg groeit alleen; een weggeklikte bron komt nooit als nieuw voorstel terug
            weg_nu, weg_oud = nb.get("weg") or {}, ob.get("weg") if isinstance(ob.get("weg"), dict) else {}
            if any(k_ not in weg_nu for k_ in weg_oud):
                return f"een weggeklikt voorstel bij blok {ob['id']} mag niet terugkomen (weg mag alleen groeien)"
            # Astra r5: een bewaard voorstel is onveranderlijk en verdwijnt niet (✕ Weg en Verwijder gaan via 'weg'); alleen nieuwe
            # voorstellen komen erbij, en die worden op hun bron-identiteit tegen 'weg' getoetst
            oude_vs = {x.get("id"): x for x in ob.get("voorstellen") or [] if isinstance(x, dict)}
            nieuwe_vs = {x["id"]: x for x in nb.get("voorstellen") or []}
            for vid_, x in oude_vs.items():
                if vid_ not in nieuwe_vs:
                    return f"voorstel {vid_} bij blok {ob['id']} mag niet verdwijnen; klik het weg"
                if nieuwe_vs[vid_] != x:
                    return f"voorstel {vid_} bij blok {ob['id']} is al bewaard en mag niet meer veranderen (inhoud of bron)"
            for x in nb.get("voorstellen") or []:
                if x["id"] not in oude_vs and (bron_sleutel(x) in weg_nu or (x.get("src") and x["src"] in weg_nu)):
                    return f"voorstel {x['id']} bij blok {ob['id']} is eerder weggeklikt en komt niet terug"
        if nb is not None and nb["soort"] != ob.get("soort"):  # r7: de soort van een bewaard blok ligt vast
            return f"blok {ob['id']} is een '{ob.get('soort')}' en blijft dat"
        if nb is not None:
            f = opm_lijst_fout(ob.get("opmerkingen"), nb["opmerkingen"], f"blok {ob['id']}")
            if f:
                return f
        if nb is None:
            if van_oud:
                return f"de eerste opslag in de nieuwe vorm moet elk oud blok houden als {ob.get('id')} (migratie §6.1)"
            return f"blok {ob.get('id')} mag niet verdwijnen; markeer het als verwijderd"
        o_vs = [x for x in ob.get("versies") or [] if isinstance(x, dict)]
        for x in o_vs:
            if not 1 <= (x.get("v") or 0) <= len(nb["versies"]):
                return f"versie {x.get('v')} van blok {ob['id']} mag niet verdwijnen"
            y = nb["versies"][x["v"] - 1]
            if van_oud:  # migratie: de tijd van versie 1 zet de pagina zelf
                y = {k: w for k, w in y.items() if k != "tijd"}
            if y == x:
                continue
            # uitzondering: de nieuwste versie in een lopende typbeurt (door 'bewerking') wordt bijgewerkt tot er een nieuwere is, maar
            # nooit een versie die bij een bewaarde goedkeuring hoorde of ouder is ('vast', door de server bijgehouden, geen klanttijden)
            lopend = x["v"] == len(o_vs) == nb["v"] and x.get("door") == "bewerking" == y.get("door") and \
                x["v"] > (vast.get(ob["id"]) if _is_int(vast.get(ob["id"])) else 0)
            zelfde_rest = {k: w for k, w in y.items() if k not in ("inhoud", "tijd")} == {k: w for k, w in x.items() if k not in ("inhoud", "tijd")}
            if not (lopend and zelfde_rest):
                return f"versie {x['v']} van blok {ob['id']} mag achteraf niet veranderen" + \
                    ("; na een goedkeuring is een nieuwe versie nodig" if x.get("door") == "bewerking" and o_g else "")

    # correcties + invariant 2
    oud_corr = {c.get("id"): c for c in oud.get("correcties") or [] if isinstance(c, dict)}
    oud_blok = {b.get("id"): b for b in oud.get("blokken") or [] if isinstance(b, dict)}
    # Astra r5: een correctie op schijf verdwijnt niet; een besloten correctie (akkoord, vallen, nognietgoed: de pagina toont dan geen
    # knoppen meer) verandert niet, alleen haar opmerkingen; bij een open correctie liggen blok, v_oud, inhoud en tijd vast
    nieuw_corr = {c["id"]: c for c in corr}
    zonder_opm = lambda c: {k: w for k, w in c.items() if k != "opmerkingen"}  # noqa: E731
    for cid, oc in oud_corr.items():
        nc = nieuw_corr.get(cid)
        if nc is None:
            return f"correctie {cid} mag niet verdwijnen"
        if oc.get("status") != "open" and zonder_opm(nc) != zonder_opm(oc):
            return f"correctie {cid} is al besloten ({oc.get('status')}) en mag niet meer veranderen"
        if any(nc.get(k) != oc.get(k) for k in ("blok", "v_oud", "inhoud", "tijd")):
            return f"correctie {cid}: blok, oude versie, tekst en tijd liggen vast"
        if oc.get("status") == "open" and nc["status"] == "open" and nc.get("v_nieuw") != oc.get("v_nieuw"):
            return f"correctie {cid}: de nieuwe versie verandert alleen bij akkoord"
    for c in corr:
        if c["status"] not in CORR_STATUS:
            return f"correctie {c['id']} heeft een onbekende status"
        b = per_id.get(c["blok"])
        if b is None:
            return f"correctie {c['id']} hoort bij een blok dat niet bestaat"
        if c["v_nieuw"] <= c["v_oud"] or c["v_oud"] < 1:
            return f"correctie {c['id']} heeft geen geldige oude en nieuwe versie"
        if c["v_oud"] > b["v"]:
            return f"correctie {c['id']} verwijst naar een versie die niet bestaat"
        if c["status"] == "akkoord" and b["v"] < c["v_nieuw"]:
            return f"correctie {c['id']} is akkoord, dus blok {b['id']} moet op versie {c['v_nieuw']} staan"
        if c["status"] == "akkoord" and b["versies"][c["v_nieuw"] - 1]["inhoud"] != c["inhoud"]:  # altijd, niet alleen bij de overgang
            return f"correctie {c['id']} is akkoord, maar versie {c['v_nieuw']} van blok {b['id']} is niet de tekst van de correctie"
        f = opm_fout(c.get("opmerkingen", []), f"correctie {c['id']}")
        if f:
            return f
        if oud_corr.get(c["id"], {}).get("status") != c["status"]:  # net veranderd: precies wat het contract zegt
            if c["status"] == "akkoord" and b["v"] != c["v_nieuw"]:
                return f"correctie {c['id']} is net akkoord, dus blok {b['id']} moet op versie {c['v_nieuw']} staan"
            if c["status"] in ("vallen", "nognietgoed"):
                was = oud_blok.get(b["id"], {}).get("v", c["v_oud"])
                if b["v"] != was:
                    return f"correctie {c['id']} is niet aanvaard, dus blok {b['id']} blijft op versie {was}"

    # r7: opmerkingen op correcties en stappen, vragen en feedback: bewaard = vast, status alleen vooruit, feedback alleen aanvullen
    for cid, oc in oud_corr.items():
        f = opm_lijst_fout(oc.get("opmerkingen"), nieuw_corr[cid].get("opmerkingen"), f"correctie {cid}")
        if f:
            return f
    for naam_, ost in (oud.get("stappen") or {}).items():
        if isinstance(ost, dict) and isinstance(u["stappen"].get(naam_), dict):
            f = opm_lijst_fout(ost.get("opmerkingen"), u["stappen"][naam_].get("opmerkingen"), f"stap {naam_}")
            if f:
                return f
    nieuwe_vragen = {v["id"]: v for v in u["vragen"]}
    for ov in oud.get("vragen") or []:
        if not isinstance(ov, dict):
            continue
        nv = nieuwe_vragen.get(ov.get("id"))
        if nv is None:
            return f"vraag {ov.get('id')} mag niet verdwijnen"
        if any(nv.get(k) != ov.get(k) for k in ("id", "onderdeel", "tekst", "tijd")):
            return f"vraag {ov.get('id')} ligt vast (onderdeel, tekst en tijd)"
        if isinstance(ov.get("antwoord"), str) and ov["antwoord"].strip() and nv.get("antwoord") != ov["antwoord"]:
            return f"het antwoord op vraag {ov.get('id')} ligt vast"
        if nv["status"] not in VRAAG_VOLGT.get(ov.get("status"), {nv["status"]}):
            return f"de status van vraag {ov.get('id')} kan niet van {ov.get('status')} naar {nv['status']}"
    o_fb, n_fb = [x for x in oud.get("feedback") or [] if isinstance(x, dict)], u["feedback"]
    if len(n_fb) < len(o_fb):
        return "feedback mag alleen aangevuld worden"
    for of_, nf_ in zip(o_fb, n_fb):
        zonder = lambda x: {k: w for k, w in x.items() if k != "status"}  # noqa: E731
        if zonder(nf_) != zonder(of_) or ("soort" not in of_ and nf_.get("status") != of_.get("status")):
            return "feedback mag alleen aangevuld worden; eerdere regels blijven gelijk"
        f = _opm_stap_fout(of_, nf_, "de uiting") if "soort" in of_ else None  # feedback als opmerking (correctie.js): status vooruit
        if f:
            return f

    # vragen (invariant 6: Richard keurt eerst het antwoord goed), feedback, stappen
    for v in u["vragen"]:
        if v["status"] not in VRAAG_STATUS:
            return f"vraag {v['id']} heeft een onbekende status"
        if v["status"] in ("beantwoord", "akkoord") and not (isinstance(v.get("antwoord"), str) and v["antwoord"].strip()):
            return f"vraag {v['id']} kan pas {v['status']} zijn als er een antwoord is"
    akkoord_vragen = {v["id"] for v in u["vragen"] if v["status"] == "akkoord"}
    for naam_ in STAP_NAMEN:
        if naam_ not in u["stappen"]:
            return f"de stap '{naam_}' ontbreekt"
    for naam_, st in u["stappen"].items():
        if naam_ not in STAP_NAMEN or not isinstance(st, dict) or st.get("status") not in STAP_STATUS:
            return f"stap '{naam_}' is onbekend of heeft een onbekende status"
        f = opm_fout(st.get("opmerkingen"), f"stap {naam_}")
        if f:
            return f
    alle_opm = [o for b in u["blokken"] for o in b["opmerkingen"]] + [o for c in corr for o in c.get("opmerkingen", []) or []] + \
        [o for s in u["stappen"].values() for o in s["opmerkingen"]] + u["feedback"]
    for o in alle_opm:  # invariant 6: een vraag is pas als taak verstuurd nadat Richard het antwoord goedkeurde
        if o.get("soort") == "vraag" and o.get("status") == "verstuurd" and o.get("id") not in akkoord_vragen:
            return "een vraag wordt pas een taak nadat Richard het antwoord heeft goedgekeurd"

    # invariant 7: log alleen aanvullen; invariant 3/4: goedkeuringen alleen aanvullen, hoogstens één nieuwe, gewijzigd, sha
    for x in u["log"]:
        if not isinstance(x.get("wat"), str) or not isinstance(x.get("tijd"), str):
            return "een logregel heeft geen tijd of omschrijving"
    for k, wat in (("log", "het log"), ("goedkeuringen", "de goedkeuringen")):
        o, n = oud.get(k) or [], u[k]
        if n[:len(o)] != o:
            return f"{wat} mag alleen aangevuld worden; eerdere regels mogen niet verdwijnen of veranderen"
    n_g = u["goedkeuringen"]
    if len(n_g) > len(o_g) + 1:
        return "per keer bewaren kan er hoogstens één goedkeuring bij komen"
    if len(n_g) > len(o_g):  # er is net goedgekeurd
        g = n_g[-1]
        f = _velden(g, {"tijd": str, "sha": str, "versie": int}, "een goedkeuring")
        if f:
            return f
        if not SHA16_RE.fullmatch(g["sha"]):
            return "een goedkeuring heeft een sha van 16 tekens nodig"
        if g["versie"] != len(n_g):
            return f"deze goedkeuring moet volgnummer {len(n_g)} hebben"
        t_ = _tijd(g["tijd"])
        if t_ is None:
            return "de tijd van de goedkeuring is geen geldige tijd"
        if laatste_g is not None and t_ < laatste_g:
            return "een goedkeuring kan niet van vóór de vorige zijn"
        if g["sha"] != uiting_sha(u["blokken"]):
            return "de goedkeuring hoort niet bij deze inhoud (sha klopt niet)"
        f = claimcheck_fout(u)  # maker-api §8.2: social, infographic en video alleen goedkeuren na een verse, geslaagde claimcheck
        if f:
            return f
        if u["gewijzigd"]:
            return "direct na goedkeuren staat de uiting niet op gewijzigd"
    elif n_g:
        # §6.3: [id, v, inhoud, verwijderd] en keuze maken een goedkeuring ongeldig; opmerkingen, vragen, feedback, log, stappen niet
        sleutel = lambda bl: [[b.get("id"), b.get("v"), b.get("inhoud"), bool(b.get("verwijderd")), b.get("keuze")]  # noqa: E731
                              for b in bl if isinstance(b, dict)]
        if not u["gewijzigd"] and (oud.get("gewijzigd") or sleutel(u["blokken"]) != sleutel(oud.get("blokken") or [])):
            return "de inhoud is gewijzigd na de laatste goedkeuring, maar staat niet als gewijzigd gemarkeerd"
    return None


SESSIE_BESTAND = HIER / ".werkplek-sessies"  # Richard 24-11 (OW-106281): sessies overleven een herstart; geen .json, dus nooit in een momentopname


def laad_sessies() -> None:
    """Bij de start: de nog geldige sessies van de vorige serverstart terug, zodat open pagina's blijven werken."""
    try:
        nu = time.time()
        SESSIES.update({k: float(v) for k, v in json.loads(SESSIE_BESTAND.read_text(encoding="utf-8")).items() if float(v) > nu})
    except (OSError, ValueError, AttributeError):
        pass


def nieuwe_sessie() -> str:
    """Een nieuw sessietoken (12 uur), meteen bewaard (alleen leesbaar voor de eigenaar)."""
    sessie = secrets.token_urlsafe(24)
    with _draad:
        nu = time.time()
        for s_ in [s_ for s_, t_ in SESSIES.items() if t_ < nu]:
            SESSIES.pop(s_)
        SESSIES[sessie] = nu + 12 * 3600
        tmp = SESSIE_BESTAND.with_name(SESSIE_BESTAND.name + f".{os.getpid()}.tmp")
        with contextlib.suppress(OSError):
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(SESSIES))
            os.chmod(tmp, 0o600); os.replace(tmp, SESSIE_BESTAND)
    return sessie
TOKENS: dict[str, tuple] = {}    # eenmalig token → (route, mid, vervaltijd)
BETAALD = {"/schets", "/eindbeeld", "/statzoek"}


def STAT_BESTAND() -> Path:  # Richard 24-11: drie statistieken per trend (v3, na de Astra-toets), anders de eerste reeks
    v3 = HIER / "modules-richard" / "stat-voorstellen-v3.json"
    return v3 if v3.exists() else HIER / "modules-richard" / "stat-voorstellen.json"


VERZOEKEN = HIER / "werkplek-verzoeken.jsonl"


def verzoek(b: dict) -> dict:  # review codex4 r2: keuzes mogen ook een statistiek-id zijn (stat-01a)
    r = {"mid": re.sub(r"[^A-Za-z0-9_-]", "", str(b.get("mid")))[:20], "soort": str(b.get("soort"))[:10], "opmerking": str(b.get("opmerking") or "")[:1000],
         "keuzes": [x for x in (b.get("keuzes") or []) if (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", x))][:10], "tijd": kosten.opslag.nu(), "status": "open"}
    with slot("verzoeken"), VERZOEKEN.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"ok": True}


ROUTES = {"/zoek": zoek, "/schets": schets, "/eindbeeld": eindbeeld, "/verzoek": verzoek}

# ── Taakwachtrij (Richard 24-11, OW-105314/315): geen kopiëren en plakken meer. Elke actie in de werkplek wordt een taak in
# werkplek-taken.jsonl (één regel per stand van een taak; de laatste regel per id telt). Een verwerker-draad in deze server pakt de taken
# vanzelf op: gratis taken direct, betaalde via het token, de idempotentiesleutel en het kostenregister, en taken die een kanaal nodig
# hebben (tekstwerk, nieuwe video's of statistieken zoeken) naar werkplek-kanaal.jsonl, die WEBSITE elke paar minuten leest
# (werkplek_kanaal.py). Fouten in gewone taal; bij pech automatisch opnieuw (voorstel TOEZICHT), met een knop Opnieuw bij stilstand.
TAKEN = HIER / "werkplek-taken.jsonl"
KANAAL = HIER / "werkplek-kanaal.jsonl"
SOORTEN = {"zoek": "direct", "maak": "betaald", "eindbeeld": "betaald", "keuze": "vast", "opmerking": "vast", "verwijder": "vast",
           "terugzetten": "vast", "fragment": "vast", "bijschrift": "vast",
           "uitwerken": "direct", "pasaan": "kanaal", "statzoek": "betaald", "videozoek": "direct", "video": "kanaal", "claimcheck": "kanaal"}  # OW-105662: zoeken in de server zelf
BETAALD_ROUTE = {"maak": "/schets", "eindbeeld": "/eindbeeld", "statzoek": "/statzoek"}
STANDAARD_DUUR = {"direct": 45, "betaald": 75, "vast": 1, "kanaal": 600}  # seconden, tot er eigen looptijden zijn
MAX_POGING = 3
HART = {"t": 0.0}
PLEK_RE = re.compile(r"[A-Za-z0-9_-]{1,20}")
# maker-api §8.1 (24-11): elke taak voor deze plekken (social, infographic, video) is een kanaaltaak voor de maker van die plek, ook
# opmerking en uitwerken; de server handelt ze nooit zelf af. `werkplek_kanaal.py open` zonder --plek laat ze weg (WEBSITE pakt ze niet op),
# en klaar/konniet/voortgang op zo'n taak kan alleen met dezelfde plek.
MAKER_PLEKKEN = ("SO", "IG", "VI", "EB", "KD")  # nacht 24/25-11: e-book (EB) en keynote-dia's (KD)
# maker-api §12 (25-11, blok 19): plekken van uitingen zonder eigen maker; een opmerking daar (opdracht, nieuw voorstel, vraag na akkoord) is een
# kanaaltaak voor WEBSITE (`werkplek_kanaal.py open`, zonder --plek), nooit meteen "verwerkt". Opmerkingen in de werkplek-modules blijven vast.
KANAAL_PLEKKEN = ("NB",)


def _nu() -> str:
    return kosten.opslag.nu()


def taken() -> dict:
    uit = {}
    if TAKEN.exists():
        for r in TAKEN.read_text(encoding="utf-8").splitlines():
            with contextlib.suppress(ValueError):
                x = json.loads(r)
                if isinstance(x, dict) and x.get("id"):
                    uit[x["id"]] = x
    return uit


def taak_schrijf(rec: dict) -> dict:
    with slot("taken"):
        if rec.get("status") == "ontvangen" and (fout := _v3_taak_schrijffout(rec)):
            return {"fout": fout, "code": 409}
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def zet_taak(rec: dict, status: str, **v) -> dict:
    rec = dict(rec, status=status, **v)
    rec["tijden"] = dict(rec.get("tijden") or {}, **{status: _nu()})
    return taak_schrijf(rec)


from social_verwijzingen import testakkoord_klopt


def _nieuwe_taak_fout(b: dict) -> str | None:
    """Valideer een taak zonder enig register te wijzigen."""
    soort = str(b.get("soort") or "")
    if soort not in SOORTEN:
        return "onbekende soort taak"
    plek = str(b.get("plek") or "")
    if not PLEK_RE.fullmatch(plek):
        return "onbekende plek"
    data = b.get("data") if isinstance(b.get("data"), dict) else {}
    if data.get('uiting') == 'social-nl':
        import export_social
        if data.get('submedium_id') not in export_social.submedia_specs():
            return 'socialtaak vereist data.submedium_id'
        if data.get('wat') == 'eindversie':
            u, _, fout = _v3_uiting('social-nl')
            sid = data['submedium_id']
            blocks = [b for b, inferred in zip((u or {}).get('blokken', []), social_leesindeling(u or {})) if inferred == sid and not b.get('verwijderd')]
            snapshot = [{k:b.get(k) for k in ('id','v','inhoud')} for b in blocks]
            if fout or not snapshot or (u or {}).get('testakkoorden', {}).get(sid) != snapshot or not testakkoord_klopt(data, u, snapshot):
                return 'eindversie vereist een actueel testakkoord'
    if len(json.dumps(data)) > 8000:
        return "taak te groot"
    if data.get('uiting') == 'keynote-nl' and data.get('wat') == 'eindversie':
        from keynote_route import eindversie_fout
        u, _, fout = _v3_uiting('keynote-nl')
        return fout or eindversie_fout(b, u)
    if data.get('uiting') == 'ebook-nl' and data.get('wat') == 'eindversie':
        from lange_publicatie_route import eindversie_fout
        u, _, fout = _v3_uiting('ebook-nl')
        return fout or eindversie_fout(b, u)
    if data.get('uiting') == 'video-nl' and data.get('wat') == 'eindversie':
        from video_route import eindversie_fout
        u, _, fout = _v3_uiting('video-nl')
        return fout or eindversie_fout(b, u)
    if data.get('uiting') == 'infographic-nl' and data.get('wat') == 'eindversie':
        from infographic_route import eindversie_fout
        u, _, fout = _v3_uiting('infographic-nl')
        return fout or eindversie_fout(b, u)
    return None


def _bouw_taak_onder_slot(b: dict, bestaand: dict, per_sleutel: dict) -> dict:
    """Bouw één gevalideerd taakrecord in geheugen; schrijf hier nooit naar schijf."""
    soort, plek = str(b.get("soort") or ""), str(b.get("plek") or "")
    data = b.get("data") if isinstance(b.get("data"), dict) else {}
    sleutel = str(b.get("sleutel") or "")
    if not SLEUTEL_RE.fullmatch(sleutel) and not VRAAG_SLEUTEL_RE.fullmatch(sleutel):  # §6.4: vraag-<uiting>-<id> kan langer zijn
        sleutel = uuid.uuid4().hex
    if sleutel in per_sleutel:
        return per_sleutel[sleutel]
    for x in bestaand.values():
        if x.get("sleutel") == sleutel:
            return x
        if soort == "statzoek" and x.get("soort") == "statzoek" and x.get("plek") == plek and x.get("status") in ("ontvangen", "in bewerking"):
            return x  # rsnel: een tweede klik terwijl er al een betaalde zoekopdracht loopt, betaalt niet nog eens
    aard = "kanaal" if plek in MAKER_PLEKKEN or (plek in KANAAL_PLEKKEN and soort == "opmerking") else SOORTEN[soort]
    rec = {"id": "t-" + uuid.uuid4().hex[:10], "soort": soort, "aard": aard, "plek": plek, "tekst": str(b.get("tekst") or "")[:4000 if data.get("instructie_id") else 1000],
           "data": data, "sleutel": sleutel, "status": "vast" if aard == "vast" else "ontvangen", "poging": 0, "tijden": {"ontvangen": _nu()}}
    if rec["status"] == "vast":  # een keuze, opmerking of verwijdering staat al in de stand: meteen verwerkt
        rec["status"] = "verwerkt"; rec["tijden"]["verwerkt"] = rec["tijden"]["ontvangen"]; rec["uitkomst"] = "Bewaard."
    per_sleutel[sleutel] = rec
    return rec


def _nieuwe_taken_onder_slot(bodies: list[dict]) -> list[dict] | dict:
    """Valideer een hele groep en vervang daarna het takenregister eenmaal atomisch."""
    for b in bodies:
        if fout := _nieuwe_taak_fout(b):
            return {"fout": fout}
    bestaand, per_sleutel, nieuw = taken(), {}, []
    records = [_bouw_taak_onder_slot(b, bestaand, per_sleutel) for b in bodies]
    bestaande_ids = set(bestaand)
    nieuwe_ids, nieuw = set(), []
    for rec in records:
        if rec.get("id") not in bestaande_ids and rec.get("id") not in nieuwe_ids:
            nieuwe_ids.add(rec.get("id"))
            nieuw.append(rec)
    if nieuw:
        vooraf = TAKEN.read_text(encoding="utf-8") if TAKEN.exists() else ""
        if vooraf and not vooraf.endswith("\n"):
            vooraf += "\n"
        schrijf_atomisch(TAKEN, vooraf + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in nieuw))
    return records


def _nieuwe_taak_onder_slot(b: dict) -> dict:
    """Maak één taak terwijl de aanroeper het taken-slot al bezit; neem hier nooit een tweede slot."""
    uit = _nieuwe_taken_onder_slot([b])
    return uit if isinstance(uit, dict) else uit[0]


def nieuwe_taak(b: dict) -> dict:
    with slot("taken"):  # dezelfde klik (zelfde sleutel) is dezelfde taak: nooit twee keer, ook niet na een verloren antwoord
        return _nieuwe_taak_onder_slot(b)


def gewone_taal(e: Exception | str) -> str:
    t = str(e)
    if "plafond" in t:
        return "Het budget voor beelden is op (plafond in het kostenregister). Er is niets betaald."
    if "register bezet" in t:
        return "Het kostenregister was even bezet."
    if "wacht op Richards ja" in t or "vrijgegeven" in t:
        return "Betaalde beelden staan nog uit."
    if isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)) or "timed out" in t:
        return "Geen verbinding met de beeldbank of Gemini."
    return t[:160] or "onbekende fout"


class Tijdelijk(Exception):
    """Een fout die vanzelf over kan gaan (verbinding, druk, register bezet): de verwerker probeert het opnieuw."""


def _tijdelijk(e: Exception | str) -> bool:
    if isinstance(e, Tijdelijk):
        return True
    t = str(e)
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)) or "register bezet" in t or "timed out" in t or " 503" in t or " 429" in t


def schatting(soort: str) -> int:
    """Looptijd uit eerdere taken van deze soort (mediaan van de laatste 20), anders een vaste schatting."""
    def sec(x, a, b):
        try:
            from datetime import datetime
            return (datetime.fromisoformat(x["tijden"][b]) - datetime.fromisoformat(x["tijden"][a])).total_seconds()
        except Exception:  # noqa: BLE001
            return None
    d = sorted(s for s in (sec(x, "in bewerking", "verwerkt") for x in taken().values() if x.get("soort") == soort and x.get("status") == "verwerkt") if s is not None)[-20:]
    return int(d[len(d) // 2]) if d else STANDAARD_DUUR[SOORTEN.get(soort, "direct")]


def voer_uit(rec: dict) -> dict:
    """Eén taak; geeft {'uitkomst', 'resultaat'} of gooit. Betaald gaat met de sleutel van de taak, dus opnieuw proberen betaalt niet dubbel."""
    d = rec.get("data") or {}
    if rec["soort"] == "zoek":  # met termen: door tot minstens 'min' beelden (een nieuwe module begint met zes voorstellen)
        termen = [x for x in (d.get("termen") or [rec["tekst"]]) if isinstance(x, str) and x.strip()][:3] or [rec["tekst"]]
        alle, gezien, u = [], set(), {}
        for term in termen:
            u = zoek({"mid": rec["plek"], "opdracht": term, "aanwijzing": d.get("aanwijzing", ""), "uitsluiten": (d.get("uitsluiten") or [])[:150] + [b["bron_key"] for b in alle if b.get("bron_key")]})
            if u.get("fout") and not alle:
                raise ValueError(u["fout"])
            alle += [b for b in u.get("beelden") or [] if b["src"] not in gezien and not gezien.add(b["src"])]
            if len(alle) >= int(d.get("min") or 0):
                break
        u = {"beelden": alle}
        n = len(alle)
        return {"uitkomst": f"{n} gratis beelden achteraan in de rij." if n else "Niets gevonden; pas de omschrijving aan.", "resultaat": {"beelden": u.get("beelden") or []}}
    if rec["soort"] == "maak":
        u = schets({"mid": rec["plek"], "opdracht": rec["tekst"], "aanwijzing": d.get("aanwijzing", ""), "sleutel": rec["sleutel"]})
        if u.get("fout"):
            raise ValueError(u["fout"])
        n = len(u.get("beelden") or [])
        if not n and u.get("fouten"):
            raise (Tijdelijk if u.get("tijdelijk") else ValueError)(u["fouten"][0])
        return {"uitkomst": f"{n} beelden uit Gemini achteraan in de rij." + (" Gestopt: " + gewone_taal(u["fouten"][0]) if u.get("fouten") else ""),
                "resultaat": {"beelden": u.get("beelden") or []}}
    if rec["soort"] == "eindbeeld":
        u = eindbeeld({"mid": rec["plek"], "opdracht": rec["tekst"], "aanwijzing": d.get("aanwijzing", ""), "schets": d.get("schets", ""), "sleutel": rec["sleutel"]})
        if u.get("fout"):
            raise (Tijdelijk if u.get("tijdelijk") else ValueError)(u["fout"])
        return {"uitkomst": "Eindbeeld klaar.", "resultaat": {"beeld": u.get("beeld")}}
    if rec["soort"] == "uitwerken":  # Richard 24-11: kiezen = uitwerken, deterministisch uit de data (de pagina rendert Podium); nooit een stille kanaaltaak
        alle = {x.get("id"): x for x in json.loads(STAT_BESTAND().read_text(encoding="utf-8"))}
        for sid in (rec.get("data") or {}).get("keuzes") or []:
            v, mis = alle.get(sid), []
            if not v:
                raise ValueError(f"Kan niet uitwerken: voorstel {sid} bestaat niet (meer)")
            if not [w for w in v.get("waarden") or [] if str(w.get("tekst") or w.get("waarde") or "").strip()]:
                mis.append("waarden")
            if not str(v.get("bron") or "").strip() or not str(v.get("bron_url") or "").startswith("http"):
                mis.append("bron")
            if mis:
                raise ValueError("Kan niet uitwerken: " + " en ".join(mis) + " ontbreken bij dit voorstel")
        return {"uitkomst": "Uitgewerkt bij de alinea (Podium)."}
    if rec["soort"] in ("statzoek", "videozoek"):  # Richard 24-11 (OW-105662): snel, in de server zelf (werkplek_snel.py)
        import werkplek_snel
        return (werkplek_snel.statzoek if rec["soort"] == "statzoek" else werkplek_snel.videozoek)(rec)
    raise ValueError("deze taak kan de server niet zelf doen")


KANAAL_TERMIJN = 2 * 3600  # seconden: zo lang mag WEBSITE over een kanaaltaak doen; daarna staat hij onder "stil" met Opnieuw


STATZOEK_DEADLINE = 200  # rsnel6: harde totaaldeadline van één statzoektaak (seconden); de claim is altijd ruim langer


def _termijn(rec: dict) -> float:
    if rec.get("aard") == "kanaal":
        return KANAAL_TERMIJN
    t = 3 * schatting(rec["soort"]) + 60
    return max(t, STATZOEK_DEADLINE + 90) if rec.get("soort") == "statzoek" else t


def _maak_onzeker(sleutel: str) -> None:
    """rsnel6: een betaalde taak met een verlopen claim: een open boeking met die sleutel telt mee als uitgegeven ("onzeker")."""
    with slot("kosten"):
        k = lees_kosten()
        for b in k["boekingen"]:
            if b.get("sleutel") == sleutel and b.get("stand") == "open":
                b["stand"] = "onzeker"; b["melding"] = "claim verlopen; telt mee als uitgegeven"
        bewaar_kosten(k)


def claim_taak() -> dict | None:
    """Kiest en claimt onder de takenlock; een open boeking van een verlopen betaalde taak wordt daarna (buiten die lock) onzeker."""
    onzeker: list[str] = []
    rec = _claim_taak(onzeker)
    for s in onzeker:  # slot() is niet herintreedbaar (_draad): nooit de kostenlock binnen de takenlock
        _maak_onzeker(s)
    return rec


def _claim_taak(onzeker: list) -> dict | None:
    """Review codex4 r12: kiezen én claimen onder één lock. Een claim heeft een eigenaar en een termijn; een verlopen claim (crash of
    herstart midden in een taak) gaat terug naar de wachtrij. Betaalde taken houden hun sleutel, dus het register betaalt niet dubbel."""
    nu = time.time()
    with sloten("keten", "taken"):  # Fix 18: poort, claim en blokkademelding onder dezelfde slots als start_productie.
        alle = taken()
        for x in alle.values():  # herstel na een herstart: verlopen claims (geen kanaaltaken; die herstelt Richard met Opnieuw)
            if x.get("status") == "in bewerking" and x.get("aard") != "kanaal" and float(x.get("claim_tot") or 0) < nu:
                if x.get("soort") == "statzoek":  # rsnel2: betaald zoeken nooit vanzelf opnieuw; Opnieuw (~$0,05) is aan Richard
                    onzeker.append(x.get("sleutel") or "")
                    x = dict(x, status="kon niet", claim=None, reden="Onderbroken (de server viel weg). Opnieuw kost ~$0,05.", tijden=dict(x["tijden"], **{"kon niet": _nu()}))
                else:
                    if _v3_taak_schrijffout(x):
                        continue  # Fix 17: ook crashherstel mag een vervallen poort niet passeren.
                    x = dict(x, status="ontvangen", claim=None, niet_voor=0, uitkomst="Hersteld na een onderbreking; opnieuw in de wachtrij.")
                with TAKEN.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(x, ensure_ascii=False) + "\n")
                alle[x["id"]] = x
        bezet = {x.get("plek") for x in alle.values() if x.get("status") == "in bewerking" and x.get("aard") != "kanaal"}  # één taak per plek tegelijk
        open_ = sorted((x for x in alle.values() if x.get("status") == "ontvangen" and float(x.get("niet_voor") or 0) <= nu and x.get("plek") not in bezet),
                       key=lambda x: x["tijden"]["ontvangen"])
        for rec in open_:
            data = rec.get("data") or {}
            if data.get("instructie_id") and not _v3_uiting_info(str(data.get("uiting") or "")).get("bestaat"):
                _, medium = _v3_route_medium(str(data.get("uiting") or ""))
                if medium and medium.get("status") == "in productie":
                    continue  # Een instructie na de eerste claim wacht op de eerste uiting; nooit stil blokkeren.
            if not (fout := _v3_taak_schrijffout(rec, bij_claim=True)):
                break
            # Alleen bijschrijven: behoud de opdracht en alle eerdere taakregels; nooit naar de makerwachtrij.
            rec = dict(rec, status="geblokkeerd", claim=None, claim_tot=0, reden=maskeer(fout),
                       tijden=dict(rec.get("tijden") or {}, geblokkeerd=_nu()))
            with TAKEN.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            log({"soort": "taak geblokkeerd", "taak": rec["id"], "status": rec["status"], "reden": rec["reden"]})
            naam = (rec.get("data") or {}).get("uiting")
            k, medium = _v3_route_medium(naam)
            if medium:
                for opdracht in medium.get("opdrachten") or []:
                    if opdracht.get("taak") == rec["id"]:
                        opdracht.update(status=rec["status"], reden=rec["reden"])
                _v3_log(k, "Taak geblokkeerd: " + rec["reden"], naam, taak=rec["id"], status=rec["status"], reden=rec["reden"])
                _v3_bewaar(k, int(k.get("rev") or 0))
        else:
            return None
        if ((rec.get("data") or {}).get("wat") == "testuitwerking"
                and (rec.get("data") or {}).get("uiting") not in ("infographic-nl", "video-nl", "ebook-nl", "keynote-nl")):
            k, medium = _v3_route_medium(rec["data"].get("uiting"))
            if medium:
                rec = dict(rec, data=dict(rec["data"], briefing=_v3_makerbriefing(k, medium)))
        rec = dict(rec, status="in bewerking", claim=uuid.uuid4().hex, claim_tot=nu + _termijn(rec), generatie=int(rec.get("generatie") or 0) + 1,
                   wie=("maker" if rec.get("plek") in MAKER_PLEKKEN else "WEBSITE") if rec["aard"] == "kanaal" else "werkplek", tijden=dict(rec["tijden"], **{"in bewerking": _nu()}))
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def zet_als_eigenaar(rec: dict, status: str, toepassen=None, **v) -> bool:
    """Alleen de eigenaar van de claim schrijft de uitkomst; een oude generatie (na Opnieuw of herstel) wordt genegeerd. 'toepassen' (nieuwe
    voorstellen in de databestanden) loopt onder dezelfde lock, na de claimcontrole, net als bij rond_kanaal_af."""
    with slot("taken"):
        nu_ = taken().get(rec["id"]) or {}
        if nu_.get("claim") != rec.get("claim") or nu_.get("status") != "in bewerking":
            return False
        if status == "ontvangen" and _v3_taak_schrijffout(nu_):
            return False
        if toepassen:
            toepassen()
        x = dict(nu_, status=status, claim=None, **{k: (maskeer(w) if isinstance(w, str) else w) for k, w in v.items()})  # rsnel3: nooit een sleutel in reden of uitkomst
        x["tijden"] = dict(x.get("tijden") or {}, **{status: _nu()})
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
            if status == "verwerkt" and x["soort"] in BETAALD_ROUTE:  # rsnel6: een eerdere mislukte opdracht voor dezelfde plek is nu vervangen
                for y in taken().values():
                    if y["id"] != x["id"] and y.get("soort") == x["soort"] and y.get("plek") == x["plek"] and y.get("status") == "kon niet":
                        fh.write(json.dumps(dict(y, status="vervangen", tijden=dict(y.get("tijden") or {}, vervangen=_nu())), ensure_ascii=False) + "\n")
    return True


def verwerk_een() -> bool:
    rec = claim_taak()
    if not rec:
        return False
    if rec["aard"] == "kanaal":  # tekstwerk en zoeken naar video's of statistieken: naar WEBSITE (werkplek_kanaal.py)
        with slot("kanaal"), KANAAL.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({k: rec[k] for k in ("id", "soort", "plek", "tekst", "data", "claim")}, ensure_ascii=False) + "\n")
        return True
    try:
        u = voer_uit(rec)
        toep = None
        if rec["soort"] in ("statzoek", "videozoek") and u.get("resultaat"):
            import werkplek_kanaal
            werkplek_kanaal.controleer_vorm(u["resultaat"]); toep = werkplek_kanaal.toepasser(u["resultaat"])
        zet_als_eigenaar(rec, "verwerkt", toepassen=toep, **u)
    except Exception as e:  # noqa: BLE001
        if _tijdelijk(e) and rec["soort"] != "statzoek" and rec.get("poging", 0) + 1 < MAX_POGING:  # rsnel: betaald zoeken nooit vanzelf opnieuw  # voorstel TOEZICHT: bij pech vanzelf opnieuw
            p = rec.get("poging", 0) + 1
            zet_als_eigenaar(rec, "ontvangen", poging=p, niet_voor=time.time() + (10, 30, 90)[min(p, 2)], uitkomst=f"Opnieuw proberen (poging {p + 1} van {MAX_POGING}): {gewone_taal(e)}")
        else:
            zet_als_eigenaar(rec, "kon niet", reden=gewone_taal(e))
    return True


WERKERS = 3  # TOEZICHT 24-11 (meting 12:47): onafhankelijke taken tegelijk; claim_taak kiest nooit twee taken voor dezelfde plek


def start_verwerkers(stop: threading.Event, n: int = WERKERS, pauze: float = 1.0) -> list:
    d = [threading.Thread(target=verwerker, args=(stop, pauze), daemon=True, name=f"verwerker-{i + 1}") for i in range(n)]
    for x in d:
        x.start()
    return d


def verwerker(stop: threading.Event, pauze: float = 1.0):
    while not stop.is_set():
        HART["t"] = time.time()
        try:
            if verwerk_een():
                continue
        except Exception as e:  # noqa: BLE001  de verwerker mag nooit stoppen
            log({"soort": "verwerker", "fout": str(e)[:200]})
        stop.wait(pauze)


def opnieuw(b: dict) -> dict:
    """Review codex4 r13: status, claim en termijn lezen en wijzigen binnen één lock, zodat een verse claim nooit wordt teruggezet."""
    with sloten("keten", "taken"):
        rec = taken().get(str(b.get("id") or ""))
        if not rec:
            return {"fout": "onbekende taak"}
        if rec["soort"] in BETAALD_ROUTE:  # rsnel4: een betaalde taak nooit zonder eenmalig token terug; de pagina maakt een nieuwe taak via /token
            return {"fout": "betaalde taak: start een nieuwe opdracht (Opnieuw vraagt een nieuw token aan)"}
        if rec["status"] == "in bewerking" and float(rec.get("claim_tot") or 0) > time.time():
            return {"fout": "deze taak loopt nog; probeer het na " + time.strftime("%H:%M", time.localtime(float(rec["claim_tot"])))}
        if rec["status"] not in ("kon niet", "in bewerking"):
            return {"fout": "deze taak loopt nog of is klaar"}
        data = rec.get('data') or {}
        ig_test = data.get('uiting') in ('infographic-nl', 'video-nl', 'ebook-nl', 'keynote-nl') and data.get('wat') == 'testuitwerking'
        # Alleen een bestaande, nog gekoppelde infographic-taak mag opnieuw.
        # De claimpoort toetst artikelakkoord, briefing en productie; de exacte
        # verwijzingen moeten bovendien nog bij de actuele briefing horen.
        if fout := _v3_taak_schrijffout(rec, bij_claim=ig_test):
            return {"fout": fout, "code": 409}
        if ig_test:
            if data['uiting'] == 'keynote-nl':
                from keynote_route import start_data as keynote_start_data
                start_data = lambda k, m: keynote_start_data(k, m, HIER / 'v5_writer.json')
            elif data['uiting'] == 'ebook-nl':
                from lange_publicatie_route import start_data
            elif data['uiting'] == 'video-nl':
                from video_route import start_data as video_start_data
                start_data = lambda k, m: video_start_data(k, m, HIER / 'v5_writer.json')
            else:
                from infographic_route import start_data
            k, medium = _v3_route_medium(data['uiting'])
            try:
                if not medium or data != start_data(k, medium):
                    return {'fout': 'De bron of briefing is gewijzigd. Beoordeel de productieopdracht opnieuw.', 'code': 409}
            except ValueError as exc:
                return {'fout': str(exc), 'code': 409}
            u, _, fout = _v3_uiting(data['uiting'])
            if fout or u:
                return {'fout': 'Er staat al een uitwerking. Beoordeel die voordat je opnieuw begint.', 'code': 409}
        x = dict(rec, status="ontvangen", claim=None, poging=0, niet_voor=0, uitkomst="Opnieuw in de wachtrij.")
        x["tijden"] = dict(x.get("tijden") or {}, ontvangen=_nu())
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    return x


def plek_ok(rec: dict, plek: str | None) -> bool:
    """§8.1: een taak van een makerplek alleen met dezelfde plek afsluiten of bijwerken; andere kanaaltaken zoals voorheen."""
    return rec.get("plek") not in MAKER_PLEKKEN or plek == rec.get("plek")


def kanaal_voortgang(tid: str, claim: str, tekst: str, klaar_over_min: float | None = None, plek: str | None = None) -> bool:
    """Richard 24-11 (OW-105618): een kanaaltaak meldt tussenstappen in de Log en een tijd waarop hij klaar is. Alleen de eigenaar."""
    with slot("taken"):
        rec = taken().get(tid) or {}
        if rec.get("aard") != "kanaal" or rec.get("status") != "in bewerking" or rec.get("claim") != claim or not plek_ok(rec, plek):
            return False
        x = dict(rec, stappen=list(rec.get("stappen") or []) + [[_nu(), str(tekst)[:200]]])
        if klaar_over_min is not None:
            x["eta"] = time.time() + max(0.0, float(klaar_over_min)) * 60
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    return True


def rond_kanaal_af(tid: str, claim: str, status: str, toepassen=None, plek: str | None = None, **v) -> bool:
    """Review codex4 r13: een kanaaltaak afronden in één afgeschermde stap: claim controleren, het resultaat (al gevalideerd) toepassen
    op de databestanden en de taakregel schrijven, alles onder de takenlock. Alle kanaalafrondingen lopen hierlangs, dus ook de
    bestanden worden niet door twee afrondingen tegelijk geschreven. Toepassen is herhaalbaar (zelfde id met zelfde inhoud: overslaan)."""
    with sloten("keten", "taken"):
        rec = taken().get(tid) or {}
        if rec.get("aard") != "kanaal" or rec.get("status") != "in bewerking" or rec.get("claim") != claim or not plek_ok(rec, plek):
            return False
        if status == "ontvangen" and _v3_taak_schrijffout(rec):
            return False
        if toepassen:
            toepassen()
        x = dict(rec, status=status, claim=None, **{k: (maskeer(w) if isinstance(w, str) else w) for k, w in v.items()})
        x["tijden"] = dict(x.get("tijden") or {}, **{status: _nu()})
        with TAKEN.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
        data = x.get("data") or {}
        if status == "verwerkt" and data.get("wat") == "eindversie" and data.get("uiting") == "social-nl":
            k, medium = _v3_route_medium("social-nl")
            sid = data.get("submedium_id")
            state = (medium.get("submedia") or {}).get(sid) if medium and sid else None
            u, _, fout = _v3_uiting("social-nl")
            if (state and not fout and u and u.get("testuitwerking") is False
                    and u.get("submedium") == sid):
                _v3_bewaar_waarden(k, state, "eindversie verwerkt", "testuitwerking", "label")
                state.pop("testuitwerking", None)
                if str(state.get("label", "")).lower() == "testuitwerking":
                    state.pop("label", None)
                _v3_bewaar(k, int(k.get("rev") or 0))
        if status == "verwerkt" and data.get("wat") == "testuitwerking":
            naam = data.get("uiting")
            k, medium = _v3_route_medium(naam)
            if medium:
                sid = data.get("submedium_id")
                state = (medium.get("submedia") or {}).get(sid) if sid else medium
                if (state and state.get("status") == "in productie"
                        and any(o.get("taak") == tid for o in state.get("opdrachten", []))):
                    actie = {"actie": "naar_correctie", "medium": naam}
                    if sid:
                        actie["submedium"] = sid
                    code, _ = _v3_actie(k, actie)
                    if code == 200:
                        _v3_bewaar(k, int(k.get("rev") or 0))
    return True


def stand_taken() -> dict:
    alle = sorted(taken().values(), key=lambda x: x["tijden"].get("ontvangen", ""))[-300:]
    try:
        k = overzicht(lees_kosten())
    except Exception:  # noqa: BLE001
        k = {}
    return {"taken": alle, "hart": HART["t"], "nu": time.time(), "kosten": {"telt_mee": k.get("telt_mee"), "plafond": k.get("plafond")},
            "schatting": {s: schatting(s) for s in SOORTEN}}


# ── Publicatieboard B1 (contract correctieflow/publicatieboard/board-api.md, 24-11): GET /uitingen, alleen lezen. Eén rij per uiting uit drie
# bronnen: de creatie in de stand (st.creatie), elke uitingen/<naam>.json (status uit goedkeuringen, gewijzigd, open vragen en correcties;
# ook de oude vorm met `goedgekeurd`) en het register board-proeven.json (de mediaproeven, elk met map, soort en kanaal).
BOARD_PROEVEN = HIER / "board-proeven.json"
BOARD_KANAAL = {"longread": "Website", "nieuwsbrief": "Nieuwsbrief", "social": "Social", "video": "Video", "infographic": "Website",
                "keynote": "Lezing", "explainer": "Video", "ebook": "Download"}
WERKPLEK_PAGINA = "/module-werkplek.html"
# r2 (TOEZICHT 24-11): een uiting met een eigen pagina en een bekende startinhoud is zonder opslag niet leeg (status wacht, versie v1).
# Tabel uiting-id → startbron (relatief aan trends-v2b); een nieuwe zelfstandige uiting met startinhoud komt hier bij.
BOARD_STARTBRON = {"nieuwsbrief-nl": "modules-richard/nieuwsbrief-start.html"}
# r2: de proefmappen uit het register alleen lezend via GET /proef/<naam>/<pad>; alleen deze typen, nooit buiten de map
PROEF_TYPEN = {".html": "text/html; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
               ".pdf": "application/pdf", ".mp4": "video/mp4", ".md": "text/markdown; charset=utf-8", ".txt": "text/plain; charset=utf-8"}


# r3 (review r2, blokkerend): alleen deze vijf mappen, vast in de code (naast trends-v2b, bepaald uit dit bestand en niet uit HIER).
# Het register levert alleen titel, soort en kanaal; een registerpad publiceert nooit zelf iets. Vóór het serveren moet het resolve()-pad
# van de map exact gelijk zijn aan het vaste pad (dus geen symlink naar buiten); al het andere geeft 404 en krijgt geen link.
_RIJ = Path(__file__).resolve().parent.parent
PROEF_TOEGESTAAN = {n: _RIJ / n for n in ("social-linkedin", "infographic", "keynote-dias", "explainer", "ebook")}


def proef_map(naam: str) -> Path | None:
    """Het vaste pad van een toegestane proefmap, alleen als die echt een map is op precies die plek (resolve() exact gelijk)."""
    vast = PROEF_TOEGESTAAN.get(naam)
    if vast is None:
        return None
    try:
        echt = vast.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    return echt if echt == vast and echt.is_dir() else None


def proef_naam(m) -> str | None:
    """De /proef/-naam van een registermap: alleen als het opgeloste registerpad exact een van de vijf vaste mappen is."""
    if not isinstance(m, str) or not m or "\x00" in m:
        return None
    try:
        echt = (HIER / m).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    return next((n for n in PROEF_TOEGESTAAN if proef_map(n) is not None and echt == proef_map(n)), None)


def proef_bestand(rest: str):
    """rest = alles na /proef/ (al ontsleuteld). (code, inhoud, type): 404 bij onbekende naam, traversal, symlink naar buiten of ander type."""
    if "\x00" in rest or "\\" in rest:
        return 404, None, None
    naam, _, rel = rest.partition("/")
    wortel = proef_map(naam) if _ else None  # alleen de vijf vaste mappen, nooit iets uit het register
    if wortel is None:
        return 404, None, None
    if rel.startswith("/") or any(d in ("..", ".") for d in rel.split("/")):
        return 404, None, None
    doel = (wortel / rel).resolve() if rel else wortel
    if doel != wortel and not doel.is_relative_to(wortel):
        return 404, None, None
    if doel.is_dir():
        if rel and not rel.endswith("/"):
            return 404, None, None
        idx = doel / "index.html"
        if idx.is_file() and idx.resolve().is_relative_to(wortel):
            return 200, idx.read_bytes(), PROEF_TYPEN[".html"]
        regels = []
        for p_ in sorted(doel.iterdir(), key=lambda q: (not q.is_dir(), q.name.lower())):
            if p_.name.startswith("."):
                continue
            echt = p_.resolve()
            if not echt.is_relative_to(wortel):
                continue
            if echt.is_dir():
                regels.append(p_.name + "/")
            elif echt.is_file() and p_.suffix.lower() in PROEF_TYPEN:
                regels.append(p_.name)
        from urllib.parse import quote
        li = "".join(f'<li><a href="{_html.escape(quote(r_), quote=True)}">{_html.escape(r_)}</a></li>' for r_ in regels)
        kop = _html.escape(naam + "/" + rel)
        return 200, (f'<!doctype html><html lang="nl"><head><meta charset="utf-8"><title>{kop}</title><style>body{{font:14px/1.6 system-ui,sans-serif;'
                     f'margin:24px;color:#1d2420;background:#f7f5f0}}</style></head><body><h1 style="font-size:16px">{kop}</h1>'
                     f'<ul>{li or "<li>(leeg)</li>"}</ul></body></html>').encode(), PROEF_TYPEN[".html"]
    if not doel.is_file() or doel.suffix.lower() not in PROEF_TYPEN:
        return 404, None, None
    return 200, doel.read_bytes(), PROEF_TYPEN[doel.suffix.lower()]
# maker-api §5 (24-11): eindbestanden van de drie makers alleen lezend via GET /uit/<maker-map>/<pad>. Alleen deze mappen (vast in de code,
# naast trends-v2b), alleen onder <maker-map>/uit/ (dat pad zelf geen symlink), zelfde regels als /proef: ontsleuteld, geen ..//./leeg segment,
# geen absoluut pad, geen \ of NUL, geen verborgen bestanden (.render-…), resolve() binnen uit/, alleen deze typen, CSP sandbox.
UIT_MAPPEN = ("social-linkedin", "infographic", "explainer", "ebook", "keynote-dias", "video")  # nacht 24/25-11: e-book en keynote-dia's erbij
UIT_TYPEN = {".mp4": "video/mp4", ".png": "image/png", ".pdf": "application/pdf", ".jpg": "image/jpeg", ".svg": "image/svg+xml",
             ".srt": "text/plain; charset=utf-8", ".epub": "application/epub+zip"}
UIT_SRC_RE = re.compile(r"/uit/(social-linkedin|infographic|explainer|ebook|keynote-dias|video)/[A-Za-z0-9_][A-Za-z0-9_./-]*\.(mp4|png|pdf|jpg|svg|srt|epub)")


def uit_wortel(naam: str) -> Path | None:
    if naam not in UIT_MAPPEN:
        return None
    vast = _RIJ / naam / "uit"
    try:
        echt = vast.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    return echt if echt == vast and echt.is_dir() else None


def uit_bestand(rest: str) -> Path | None:
    """rest = alles na /uit/ (al ontsleuteld). Het bestand, of None (→ 404)."""
    if "\x00" in rest or "\\" in rest:
        return None
    naam, _, rel = rest.partition("/")
    wortel = uit_wortel(naam) if _ else None
    if wortel is None or not rel:
        return None
    delen = rel.split("/")
    if any(d in ("", ".", "..") or d.startswith(".") for d in delen):
        return None
    doel = (wortel / rel).resolve()
    if not doel.is_relative_to(wortel) or not doel.is_file() or doel.suffix.lower() not in UIT_TYPEN or Path(delen[-1]).suffix.lower() not in UIT_TYPEN:
        return None
    return doel


def bereik(kop: str | None, maat: int):
    """Range-kop → (begin, eind) inclusief, 'fout' (416) of None (heel bestand). Eén deel; meerdere delen → heel bestand."""
    m = re.fullmatch(r"\s*bytes=(\d*)-(\d*)\s*", kop or "")
    if not m or (not m.group(1) and not m.group(2)):
        return None
    if not m.group(1):
        n = int(m.group(2))
        return (max(0, maat - n), maat - 1) if n > 0 and maat > 0 else "fout"
    a = int(m.group(1))
    z = min(int(m.group(2)), maat - 1) if m.group(2) else maat - 1
    if a >= maat or z < a:
        return "fout"
    return a, z


def briefing(naam: str) -> dict | None:
    """GET /briefing/<uiting>.json (maker-api §6): {briefing, scenes}: het briefing-blok en de scènes (huidige versie, niet verwijderd, in volgorde).
    Alleen lezen; verder niets (geen naam, revisie of titel)."""
    if not UITING_RE.fullmatch(naam):
        return None
    env, fout = _lees_json(UITINGEN / f"{naam}.json")
    u = env.get("uiting") if isinstance(env, dict) and not fout else None
    if not isinstance(u, dict) or not isinstance(u.get("blokken"), list):
        return None
    bl = [b for b in u["blokken"] if isinstance(b, dict) and not b.get("verwijderd")]
    br = next((b for b in bl if b.get("soort") == "briefing"), None)
    if br is None:
        return None
    scenes = [dict(b["inhoud"], id=b.get("id"), v=b.get("v")) if isinstance(b.get("inhoud"), dict) else {"id": b.get("id"), "v": b.get("v"), "inhoud": b.get("inhoud")}
              for b in bl if b.get("soort") == "scène"]
    return {"briefing": br.get("inhoud"), "scenes": scenes}  # Astra r1: alleen het briefingblok en de scènes (een titel zet de maker zelf in de briefing)


BOARD_SOORTNAAM = {"longread": "Long-read", "nieuwsbrief": "Nieuwsbrief", "social": "Social", "video": "Video", "infographic": "Infographic",
                   "keynote": "Keynote", "explainer": "Explainer", "ebook": "E-book"}


def _lees_json(pad: Path):
    """(waarde, fout): None + gewone-taalreden als het bestand er is maar niet te lezen valt."""
    if not pad.exists():
        return None, None
    try:
        return json.loads(pad.read_text(encoding="utf-8")), None
    except (OSError, ValueError):
        return None, "opslag niet leesbaar"


def _moment(x) -> str | None:
    return x if isinstance(x, str) and _tijd(x) is not None else None


def _oud_punt(*tijden) -> str | None:
    t = [x for x in tijden if isinstance(x, str) and _tijd(x) is not None]
    return min(t, key=_tijd) if t else None


def uiting_stand(u) -> dict:
    """Status van één bewaarde uiting (nieuwe of oude vorm): {status, blokkade, volgende, blok, sinds}."""
    if not isinstance(u, dict):
        return {"status": "concept", "blokkade": None, "volgende": "Uitwerken", "blok": None, "sinds": None}
    oud = is_oude_uiting(u) or ("goedgekeurd" in u and "goedkeuringen" not in u)
    if oud:
        g = u.get("goedkeuringen") or ([u["goedgekeurd"]] if isinstance(u.get("goedgekeurd"), dict) else [])
        vragen, correcties = [], []
    else:
        g = [x for x in (u.get("goedkeuringen") or []) if isinstance(x, dict)]
        vragen = [v for v in (u.get("vragen") or []) if isinstance(v, dict)]
        correcties = [c for c in (u.get("correcties") or []) if isinstance(c, dict)]
    blokken = [b for b in (u.get("blokken") or []) if not (isinstance(b, dict) and b.get("verwijderd"))]
    # open voor Richard: een vraag met een antwoord-kaart (beantwoord, wacht op zijn akkoord) en elke open correctie
    open_v = [v for v in vragen if v.get("status") == "beantwoord" or (v.get("status") == "open" and str(v.get("antwoord") or "").strip())]
    open_c = [c for c in correcties if c.get("status") == "open"]
    gewijzigd = bool(g) and bool(u.get("gewijzigd"))
    blokkade = "gewijzigd na goedkeuring" if gewijzigd else ("nog niet goedgekeurd" if not g and blokken else None)
    punten = sorted([(v.get("tijd"), "v", (v.get("onderdeel") or {}).get("blok") if isinstance(v.get("onderdeel"), dict) else None) for v in open_v] +
                    [(c.get("tijd"), "c", c.get("blok")) for c in open_c], key=lambda p: (_tijd(p[0]) is None, _tijd(p[0]) or 0))
    if punten:
        eerste = punten[0]
        blok = next((p[2] for p in punten if isinstance(p[2], str) and p[2]), None)
        volgende = "Vraag beantwoorden en akkoord geven" if eerste[1] == "v" else "Correctie beoordelen"
        # gewijzigd na goedkeuring blijft de status (contract: gewijzigd = gewijzigd na goedkeuring); het open punt bepaalt actie, blok en ouderdom
        return {"status": "gewijzigd" if gewijzigd else "wacht", "blokkade": blokkade, "volgende": volgende, "blok": blok,
                "sinds": _oud_punt(*(p[0] for p in punten))}
    if gewijzigd:
        return {"status": "gewijzigd", "blokkade": blokkade, "volgende": "Opnieuw goedkeuren", "blok": None, "sinds": _oud_punt(g[-1].get("tijd"))}
    if g:
        return {"status": "goedgekeurd", "blokkade": None, "volgende": "Klaar voor concept", "blok": None, "sinds": None}
    if blokken:
        logt = [x.get("tijd") for x in (u.get("log") or []) if isinstance(x, dict)] if not oud else []
        return {"status": "wacht", "blokkade": blokkade, "volgende": "Goedkeuren", "blok": None, "sinds": _oud_punt(*logt)}
    return {"status": "concept", "blokkade": None, "volgende": "Uitwerken", "blok": None, "sinds": None}


def uiting_versie(u, rev) -> str | None:
    """Contract r1: de exacte versie van een uiting, "v<n>" = hoogste blok.v; zonder versies per blok de revisie van de opslag."""
    vs = [b.get("v") for b in ((u or {}).get("blokken") or []) if isinstance(u, dict) and isinstance(b, dict) and _is_int(b.get("v"))]
    if vs:
        return f"v{max(vs)}"
    return f"v{rev}" if _is_int(rev) and rev > 0 else None


# Mediatabs (maker-api §6; zelfde koppeling als MEDIA_TABS in maak_module_werkplek_v2.py): de plaatshouder "social"/"video" uit de stand (id = soort,
# zonder eigen pagina) is op het board de echte uiting social-nl/video-nl; een ontbrekende mediatab (infographic-nl) komt direct na de vorige,
# maar alleen als de creatie al een mediatab of plaatshouder heeft. De stand zelf blijft ongewijzigd (alleen lezen).
MEDIA_TABS = ({"id": "social-nl", "soort": "social", "taal": "nl", "titel": "Social", "pagina": "/uiting-social.html"},
              {"id": "infographic-nl", "soort": "infographic", "taal": "nl", "titel": "Infographic", "pagina": "/uiting-infographic.html"},
              {"id": "video-nl", "soort": "video", "taal": "nl", "titel": "Video", "pagina": "/uiting-video.html"},
              {"id": "ebook-nl", "soort": "ebook", "taal": "nl", "titel": "E-book", "pagina": "/uiting-ebook.html"},
              {"id": "keynote-nl", "soort": "keynote", "taal": "nl", "titel": "Keynote", "pagina": "/uiting-keynote.html"})


def met_mediatabs(uitingen: list) -> list:
    lijst = list(uitingen)
    plaatshouder = lambda y, m: isinstance(y, dict) and y.get("id") == m["soort"] and y.get("soort") == m["soort"] and not y.get("pagina") and not y.get("start")  # noqa: E731
    if not any(isinstance(y, dict) and (y.get("id") == m["id"] or plaatshouder(y, m)) for y in lijst for m in MEDIA_TABS):
        return lijst
    for k, m in enumerate(MEDIA_TABS):
        if any(isinstance(y, dict) and y.get("id") == m["id"] for y in lijst):
            continue
        i = next((n for n, y in enumerate(lijst) if plaatshouder(y, m)), -1)
        if i >= 0:
            lijst[i] = dict(m)
            continue
        vorige = next((n for n, y in enumerate(lijst) if k and isinstance(y, dict) and y.get("id") == MEDIA_TABS[k - 1]["id"]), -1)
        lijst.insert(vorige + 1, dict(m)) if vorige >= 0 else lijst.append(dict(m))
    return lijst


def board() -> dict:
    """Het antwoord van GET /uitingen: {creaties, uitingen, nu}. Leest alleen; wacht-rijen eerst, op het oudste open punt."""
    st, _ = _lees_json(STAND)
    if isinstance(st, dict) and isinstance(st.get("stand"), dict) and "creatie" not in st:  # ook de vorm {rev, stand:{…}}
        st = st["stand"]
    c = st.get("creatie") if isinstance(st, dict) else None
    c = dict(c, uitingen=met_mediatabs([{"id": x} if isinstance(x, str) else x for x in c["uitingen"]])) \
        if isinstance(c, dict) and isinstance(c.get("uitingen"), list) else None  # een uiting mag ook alleen haar naam zijn
    creaties, rijen, gezien = [], [], set()
    ctitel = str(c.get("titel") or "") if c else ""
    cid = str(c.get("id") or "") if c else ""

    def rij(x: dict, env, fout, creatie: str) -> dict:
        naam = str(x.get("id") or "")
        u = env.get("uiting") if isinstance(env, dict) else None
        if fout:
            s = {"status": "concept", "blokkade": fout, "volgende": "Opslag nakijken", "blok": None, "sinds": None}
        elif u is not None:
            s = uiting_stand(u)
        elif c and x.get("start") and x.get("start") == c.get("startpunt"):  # het startpunt (artikel): goedkeuring staat in de stand
            gk = st.get("goedkeuring") if isinstance(st, dict) else None
            s = ({"status": "goedgekeurd", "blokkade": None, "volgende": "Klaar voor concept", "blok": None, "sinds": None}
                 if isinstance(gk, dict) and gk.get("tijd") else
                 {"status": "wacht", "blokkade": "nog niet goedgekeurd", "volgende": "Goedkeuren", "blok": None, "sinds": None})
        elif x.get("pagina") and naam in BOARD_STARTBRON and (HIER / BOARD_STARTBRON[naam]).is_file() and (HIER / BOARD_STARTBRON[naam]).stat().st_size:
            s = {"status": "wacht", "blokkade": "nog niet goedgekeurd", "volgende": "Nalezen en goedkeuren", "blok": None, "sinds": None}
        else:
            s = uiting_stand(None)
        soort = str(x.get("soort") or (u or {}).get("soort") or "")
        open_ = {"pagina": WERKPLEK_PAGINA, "tab": naam}
        if s["blok"]:
            open_["blok"] = s["blok"]
        uit = {"id": naam, "creatie": creatie, "titel": str(x.get("titel") or (u or {}).get("titel") or BOARD_SOORTNAAM.get(soort) or "Uiting zonder titel"), "soort": soort,
               "kanaal": str(x.get("kanaal") or BOARD_KANAAL.get(soort) or soort.capitalize()), "status": s["status"], "blokkade": s["blokkade"],
               "volgende": s["volgende"], "moment": _moment(x.get("moment") or (u or {}).get("moment")), "open": open_, "sinds": s["sinds"],
               "pagina": x.get("pagina") if isinstance(x.get("pagina"), str) else None,
               "opslag": None if u is None else ("oud" if is_oude_uiting(u) or "goedkeuringen" not in u else "nieuw"),
               "versie": uiting_versie(u, env.get("rev") if isinstance(env, dict) else None) if u is not None else
               (uiting_versie(None, st.get("_rev")) if c and x.get("start") and x.get("start") == c.get("startpunt") and isinstance(st, dict) else
                "v1" if s["volgende"] == "Nalezen en goedkeuren" else None)}
        return uit

    if c:
        creaties.append({"id": cid or "creatie", "titel": ctitel, "fase": c.get("fase"), "startpunt": c.get("startpunt"),
                         "uitingen": [str(x.get("id")) for x in c["uitingen"] if isinstance(x, dict)]})
        for x in c["uitingen"]:
            if not isinstance(x, dict) or not UITING_RE.fullmatch(str(x.get("id") or "")) or x["id"] in gezien:
                continue
            gezien.add(x["id"])
            env, fout = _lees_json(UITINGEN / f"{x['id']}.json")
            rijen.append(rij(x, env, fout, ctitel))
    if UITINGEN.is_dir():  # bewaarde uitingen die (nog) niet onder de creatie hangen
        for p in sorted(UITINGEN.glob("*.json")):
            if p.stem in gezien or not UITING_RE.fullmatch(p.stem):
                continue
            gezien.add(p.stem)
            env, fout = _lees_json(p)
            rijen.append(rij({"id": p.stem}, env, fout, ""))
    reg, _ = _lees_json(BOARD_PROEVEN)
    for x in (reg.get("proeven") if isinstance(reg, dict) else None) or []:
        if not isinstance(x, dict) or not ID_RE.fullmatch(str(x.get("id") or "")) or x["id"] in gezien:
            continue
        gezien.add(x["id"])
        m = str(x.get("map") or "")
        cr = str(x.get("creatie") or "")  # het register verwijst naar de creatie-id; zichtbaar is altijd de titel, nooit een id
        cr = ctitel if not cr or cr == cid or re.fullmatch(r"[a-z0-9_-]+", cr) else cr
        rijen.append({"id": x["id"], "creatie": cr, "titel": str(x.get("titel") or "Proef zonder titel"), "soort": str(x.get("soort") or ""),
                      "kanaal": str(x.get("kanaal") or ""), "status": "proef", "blokkade": None, "volgende": str(x.get("volgende") or "Proef bekijken"),
                      "moment": _moment(x.get("moment")), "open": {"pagina": None, "tab": None}, "sinds": None, "opslag": None, "versie": None,
                      "map": str(proef_map(proef_naam(m))) if proef_naam(m) else None, "inhoud": str(x.get("inhoud") or ""),
                      "map_url": f"/proef/{proef_naam(m)}/" if proef_naam(m) else None})
    wacht = sorted([r for r in rijen if r["status"] in ("wacht", "gewijzigd")], key=lambda r: (_tijd(r["sinds"]) is None, _tijd(r["sinds"]) or 0))
    return {"creaties": creaties, "uitingen": wacht + [r for r in rijen if r["status"] not in ("wacht", "gewijzigd")], "nu": _nu()}


# ── Board v3: één keten met harde poorten (OW-109911, 25-11) ─────────────────────────────────────────────────────────────────────
# Dit blok is opzettelijk zelfstandig: B1 `board()` en `/uitingen`, het correctiecontract `/uiting` en de bestaande taakroute blijven intact.
BOARD_V3_STATUSSEN = ("voorgesteld", "gekozen", "briefing open", "briefing akkoord", "in productie", "in correctie",
                      "goedgekeurd", "gepland", "gepubliceerd", "afgewezen", "gepauzeerd", "mislukt")
# Eén normatieve tabel. `gepauzeerd` hervat alleen naar de in `hervat_status` bewaarde status en toetst daarna de actuele poorten opnieuw.
BOARD_V3_OVERGANGEN = {
    "voorgesteld": {"gekozen", "afgewezen", "gepauzeerd"},
    "gekozen": {"briefing open", "afgewezen", "gepauzeerd"},
    "briefing open": {"briefing akkoord", "afgewezen", "gepauzeerd"},
    "briefing akkoord": {"in productie", "gepauzeerd"},
    "in productie": {"in correctie", "mislukt", "gepauzeerd"},
    "in correctie": {"goedgekeurd", "mislukt", "gepauzeerd"},
    "goedgekeurd": {"in correctie", "gepland", "gepauzeerd"},
    "gepland": {"in correctie", "gepubliceerd", "gepauzeerd"},
    "gepubliceerd": {"in correctie"},
    "afgewezen": {"voorgesteld", "gepauzeerd"},
    "gepauzeerd": set(BOARD_V3_STATUSSEN) - {"gepauzeerd"},
    "mislukt": {"in productie", "gepauzeerd"},
}
BOARD_V3_MEDIA = {
    "nieuwsbrief-nl": ("nieuwsbrief", "NB"), "nieuwsbrief-nl-kort": ("nieuwsbrief", "NB"),
    "nieuwsbrief-nl-lang": ("nieuwsbrief", "NB"), "longread-en": ("nieuwsbrief", "NB"),
    "nieuwsbrief-en": ("nieuwsbrief", "NB"), "social-nl": ("social-linkedin", "SO"),
    "infographic-nl": ("infographic", "IG"), "video-nl": ("video", "VI"),
    "ebook-nl": ("e-book", "EB"), "keynote-nl": ("keynote", "KD"),
}


def _v3_is_nl_nieuwsbrief(naam: str) -> bool:
    return naam in ("nieuwsbrief-nl", "nieuwsbrief-nl-kort", "nieuwsbrief-nl-lang")


def _v3_nieuwsbrief_herstart(naam: str, m: dict) -> bool:
    return (_v3_is_nl_nieuwsbrief(naam) and
            m.get('status') in ('in correctie', 'goedgekeurd', 'gepland') and
            (m.get('creative') or {}).get('staat') in ('vervallen', 'nieuwe render en controle nodig'))


BOARD_V3_PROFIEL_DEFAULTS = {
    "nieuwsbrief": {"kanaal": "Nieuwsbrief", "toon": "persoonlijk, helder en feitelijk", "lengte": "±2.700 woorden (zo lang als de langste vorige editie)",
                     "vaste_blokken": ["nieuwsbriefkop", "intro", "artikel", "lezingblok", "link naar het artikel (2x)"],
                     "beeldverhouding": "breed", "hashtags": []},
    "social-linkedin": {"kanaal": "LinkedIn", "toon": "persoonlijk en zakelijk", "lengte": "120–220 woorden",
                        "vaste_blokken": ["haak", "kern", "slotvraag"], "beeldverhouding": "1:1",
                        "hashtags": ["maximaal 3 relevante hashtags"]},
    "infographic": {"kanaal": "Website en social", "toon": "feitelijk, bondig en claimgestuurd",
                    "lengte": "één titel en maximaal 10 cijfer- of stappenblokken", "vaste_blokken": ["titel", "bron per claim", "noot"],
                    "beeldverhouding": "staand of blog", "hashtags": []},
    "video": {"kanaal": "Video", "toon": "rustig en helder", "lengte": "45–75 seconden",
              "vaste_blokken": ["opening", "claimgecontroleerde scènes", "regie-slot"], "beeldverhouding": "16:9 en 9:16", "hashtags": []},
    "e-book": {"kanaal": "Download", "toon": "praktisch, feitelijk en voor leiders", "lengte": "12 hoofdstukken in 5 delen",
               "vaste_blokken": ["inhoudsopgave", "hoofdstukken", "werkboek", "bronnen"], "beeldverhouding": "A4 staand", "hashtags": []},
    "keynote": {"kanaal": "Lezing", "toon": "zakelijk met citaten uit de bron", "lengte": "8 dia’s",
                "vaste_blokken": ["grote zin", "cijfer", "beeld en kop", "drie punten", "lezingblok"], "beeldverhouding": "16:9", "hashtags": []},
}


def _v3_profielen() -> dict:
    p, fout = _lees_json(KANAALPROFIELEN)
    return {k: {**v, **(p.get(k, {}) if not fout and isinstance(p, dict) else {})} for k, v in BOARD_V3_PROFIEL_DEFAULTS.items()}


class _V3ArtikelTekst(HTMLParser):
    """Haal leesbare artikeltekst uit HTML, zonder paginachrome, code of oude doorloopversies."""

    _BLOKSCHEIDING = "\x00"
    _BLOK = {"address", "article", "blockquote", "br", "div", "figcaption", "h1", "h2", "h3", "h4", "h5", "h6",
             "li", "main", "p", "section", "td", "th", "tr"}
    _LEEG = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    _WEG_TAG = {"head", "style", "script", "nav", "header", "footer", "aside", "template", "noscript", "del"}
    _WEG_KLAS = {"kop", "opm", "gedaan", "knoppen", "opmvak", "stand", "wie", "nr", "stil"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stapel = []
        self.dieptes = {"body": 0, "main": 0, "article": 0, "v2": 0}
        self.delen = {"alles": [], "body": [], "main": [], "article": [], "v2": []}

    def _voeg(self, tekst):
        if any(x[1] for x in self.stapel):
            return
        self.delen["alles"].append(tekst)
        for naam in ("body", "main", "article", "v2"):
            if self.dieptes[naam]:
                self.delen[naam].append(tekst)

    def handle_starttag(self, tag, attrs):
        klassen = set(dict(attrs).get("class", "").split())
        weg = tag in self._WEG_TAG or bool(klassen & self._WEG_KLAS)
        contexten = []
        for naam in ("body", "main", "article"):
            if tag == naam:
                self.dieptes[naam] += 1; contexten.append(naam)
        if "v2" in klassen:
            self.dieptes["v2"] += 1; contexten.append("v2")
        if tag not in self._LEEG:
            self.stapel.append((tag, weg, contexten))
        if tag in self._BLOK:
            self._voeg(self._BLOKSCHEIDING)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self._BLOK:
            self._voeg(self._BLOKSCHEIDING)
        index = next((i for i in range(len(self.stapel) - 1, -1, -1) if self.stapel[i][0] == tag), None)
        if index is None:
            return
        for _, _, contexten in reversed(self.stapel[index:]):
            for naam in contexten:
                self.dieptes[naam] = max(0, self.dieptes[naam] - 1)
        del self.stapel[index:]

    def handle_data(self, data):
        self._voeg(data)

    def tekst(self) -> str:
        for naam in ("v2", "article", "main", "body", "alles"):
            blokken = []
            for blok in "".join(self.delen[naam]).split(self._BLOKSCHEIDING):
                # HTML-blokken krijgen één scheiding, maar regeleinden die de maker bewust in de
                # inhoud zette (zoals de effectieve opdracht) moeten letterlijk terugleesbaar blijven.
                regels = [re.sub(r"[^\S\r\n]+", " ", regel).strip() for regel in blok.splitlines()]
                schoon_blok = "\n".join(regels).strip()
                if schoon_blok:
                    blokken.append(schoon_blok)
            schoon = "\n".join(blokken)
            if schoon:
                return schoon
        return ""


def _v3_tekst(x) -> str:
    """Artikeltekst voor de deterministische advisor en bronbewaking; nooit een externe bron aanroepen."""
    if isinstance(x, str):
        parser = _V3ArtikelTekst()
        with contextlib.suppress(Exception):
            parser.feed(x); parser.close()
            return parser.tekst()
        return re.sub(r"\s+", " ", _html.unescape(x)).strip()
    if isinstance(x, dict):
        # Blokmetadata (id, soort, versienummer) is geen artikeltekst en mag dus ook geen advisorclaim worden.
        for veld in ("inhoud", "tekst", "text"):
            if veld in x:
                return _v3_tekst(x[veld])
        return "\n".join(_v3_tekst(v) for v in x.values())
    if isinstance(x, list):
        return "\n".join(_v3_tekst(v) for v in x)
    return ""


def _v3_schoon_markdown(tekst: str) -> str:
    """Maak de door de artikelwerkplek getoonde platte tekst, zonder bronmarkeringen of opmaak."""
    tekst = re.sub(r"\s*\[S-\d+\]", "", str(tekst or ""))
    tekst = re.sub(r"!\[([^]]*)\]\([^)]+\)", r"\1", tekst)
    tekst = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", tekst)
    tekst = re.sub(r"^\s{0,3}#{1,6}\s+", "", tekst, flags=re.M)
    tekst = re.sub(r"^\s*[-*+]\s+", "", tekst, flags=re.M)
    tekst = re.sub(r"^\s*>\s?", "", tekst, flags=re.M)
    tekst = re.sub(r"(?<!\\)[*_]{1,3}", "", tekst)
    tekst = _html.unescape(re.sub(r"<[^>]+>", " ", tekst))
    return "\n".join(re.sub(r"[^\S\r\n]+", " ", r).strip() for r in tekst.splitlines()).strip()


def _v3_v5_tekst(writer: dict) -> tuple[str, str, int]:
    """Zelfde artikelvolgorde als maak_module_werkplek.py: titel, subkop, intro, kernpunten, artikel."""
    metadata = writer.get("metadata") if isinstance(writer.get("metadata"), dict) else {}
    artikel = writer.get("article") if isinstance(writer.get("article"), dict) else {}
    titel = str(metadata.get("title") or "Artikel")
    delen = [titel, str(artikel.get("subkop") or ""), str(artikel.get("hook") or "")]
    delen.extend(str(x) for x in (artikel.get("tldr_bullets") or []) if isinstance(x, str))
    delen.append(str(artikel.get("body_markdown") or ""))
    tekst = "\n".join(x for x in (_v3_schoon_markdown(d) for d in delen) if x)

    # Redactioneel zijn intro, kernpunten en lopende alinea's. Koppen en de twee
    # bron-/vertaalnoten van de writer horen niet bij de lopende tekst.
    redactie = [str(artikel.get("hook") or "")]
    redactie.extend(str(x) for x in (artikel.get("tldr_bullets") or []) if isinstance(x, str))
    in_bronnen = False
    for blok in re.split(r"\n\s*\n", str(artikel.get("body_markdown") or "")):
        blok = blok.strip()
        if not blok:
            continue
        if re.match(r"^#{1,6}\s+", blok):
            kop = re.sub(r"^#{1,6}\s+", "", blok).strip().lower().rstrip(":")
            in_bronnen = kop in ("bron", "bronnen", "bronnenlijst")
            continue
        schoon = _v3_schoon_markdown(blok)
        if in_bronnen or re.match(r"(?i)^(de cijfers en voorbeelden in dit artikel komen uit|bronnen?:|citaten uit .+ bronnen)", schoon):
            continue
        redactie.append(schoon)
    redactioneel = "\n".join(x for x in (_v3_schoon_markdown(d) for d in redactie) if x)
    versie = int(writer.get("version") or metadata.get("version") or 5)
    return tekst, redactioneel, versie


def _v3_html_redactioneel(ruw: str) -> str:
    """Veilige telling voor de expliciet gemelde oude HTML-terugval."""
    zonder = re.sub(r"(?is)<(h[1-6]|head|header|nav|footer|aside)[^>]*>.*?</\1>", " ", ruw)
    zonder = re.sub(r'(?is)<[^>]+class=["\'][^"\']*\b(bronnen?|noot)\b[^"\']*["\'][^>]*>.*?</[^>]+>', " ", zonder)
    return _v3_schoon_markdown(_v3_tekst(zonder))


def _v3_artikelbron() -> dict:
    st, _ = _lees_json(STAND)
    st = st.get("stand") if isinstance(st, dict) and isinstance(st.get("stand"), dict) else (st or {})
    creatie = st.get("creatie") if isinstance(st, dict) and isinstance(st.get("creatie"), dict) else {}
    titel = str(creatie.get("titel") or "Artikel")
    tekst = redactioneel = ""
    bron, bron_versie = "geen artikelbron (terugval naar titel)", 1
    writer, writer_fout = _lees_json(HIER / "v5_writer.json")
    if not writer_fout and isinstance(writer, dict) and isinstance(writer.get("article"), dict):
        tekst, redactioneel, bron_versie = _v3_v5_tekst(writer)
        titel = str((writer.get("metadata") or {}).get("title") or titel)
        bron = "v5_writer.json"
    else:
        p = HIER / "doorloop.html"
        if p.is_file():
            with contextlib.suppress(OSError, UnicodeError):
                ruw = p.read_text(encoding="utf-8")
                tekst, redactioneel = _v3_tekst(ruw), _v3_html_redactioneel(ruw)
                bron = "doorloop.html (terugval)"
    tekst = tekst or titel
    redactioneel = redactioneel or tekst
    g = st.get("goedkeuring") if isinstance(st, dict) else None
    versie = bron_versie
    akkoord_sha = str(g.get("bron_sha") or g.get("bronhash") or "") if isinstance(g, dict) else ""
    sha = hashlib.sha256(tekst.encode()).hexdigest()[:16]
    akkoord_bestaat = bool(isinstance(g, dict) and g.get("tijd"))
    akkoord_actueel = akkoord_bestaat and g.get("versie") == versie and akkoord_sha == sha
    return {"id": str(creatie.get("id") or "artikel-2027"), "slug": "2027-het-jaar-dat-ai-ophoudt-met-praten-en-gaat-werken",
            "titel": titel, "versie": versie, "tekst": tekst, "sha": sha,
            "bron": bron, "woorden_redactioneel": len(redactioneel.split()),
            "goedgekeurd": akkoord_actueel, "akkoord_bestaat": akkoord_bestaat,
            "verouderd": akkoord_bestaat and not akkoord_actueel, "goedkeuring_sha": akkoord_sha,
            "goedkeuring": g}


from social_leesadapter import social_leesindeling


def social_leesblad(html, u):
    """Vul uitsluitend de leesconfig aan; bronuiting en versies blijven intact.

    De vooraf gebouwde HTML bevat een oudere inline renderer. Vervang die voor
    het opstarten door de huidige module en volledige catalogus. Geen rebuild
    of stille opslagmigratie nodig. Overig is een leesgroep, geen nieuw product.
    """
    pattern = r'(<script\b(?=[^>]*\bid="wb-config")(?=[^>]*\btype="application/json")[^>]*>)(.*?)(</script>)'
    match = re.search(pattern, html, re.S)
    if not match:
        return html
    data = json.loads(match[2])
    media = data['config']['media']
    groups = {}
    for block, sid in zip(u.get('blokken', []), social_leesindeling(u)):
        groups.setdefault(sid, []).append(block.get('id') or block.get('data-id'))
    for medium in media:
        if medium.get('uiting') == 'social-nl' and medium.get('submedium'):
            medium['blokken'] = groups.get(medium['submedium'], [])
    if groups.get('overig-oud') and not any(m.get('submedium') == 'overig-oud' for m in media):
        media.append({'id': 'social-overig-oud', 'label': 'Social · Overig (oud concept)',
                      'bladTitel': 'Overig (oud concept)', 'plek': 'SO', 'uiting': 'social-nl',
                      'submedium': 'overig-oud', 'blokken': groups['overig-oud'], 'demo': False})
    safe = lambda value: json.dumps(value, ensure_ascii=True).replace('<', '\\u003c')
    html = html[:match.start(2)] + safe(data) + html[match.end(2):]
    root = Path(__file__).resolve().parent
    script = (root / 'werkboard-social.js').read_text()
    catalogue = json.loads((root / 'social_submedia.json').read_text())
    hook = "(function(){\n  const data=JSON.parse(document.getElementById('wb-config').textContent)"
    return html.replace(hook, script + '\nwindow.WerkboardSocialCatalogus=' + safe(catalogue) + ';\n' + hook, 1)


# Context is request-local: concurrent submedium actions never share a selection.
from contextvars import ContextVar
_SOCIAL_CONTEXT = ContextVar('social_submedium', default=None)


def _social_state(m, sid):
    import export_social
    if sid not in export_social.submedia_specs():
        raise ValueError('social vereist een geldig submedium')
    states = m.setdefault('submedia', {})
    if sid not in states:
        # A legacy medium approval must never silently approve eleven forms.
        status = m.get('status', 'voorgesteld')
        if status not in ('voorgesteld', 'gekozen', 'briefing open'):
            status = 'briefing open'
        states[sid] = {'status': status, 'versie': None, 'akkoord': None, 'planning': None,
                       'publicatieakkoord': None, 'briefing': dict(m.get('briefing') or {}, akkoord=False, submedium=sid),
                       'opdrachten': [], 'goedgekeurde_versie': None}
    elif states[sid].get('status') in ('voorgesteld', 'gekozen', 'briefing open') and m.get('status') in ('voorgesteld', 'gekozen', 'briefing open'):
        states[sid]['status'] = m['status']
        if m.get('briefing', {}).get('submedium') == sid and not states[sid].get('briefing_eigen'):
            states[sid]['briefing'] = dict(m.get('briefing') or {}, akkoord=False, submedium=sid)
    if m.get('briefing', {}).get('submedium') != sid and states[sid]['briefing'].get('vorm_gekozen_voor') != sid:
        from vormkeuze import standaard, sleutel
        bestaand, fout = _lees_json(KETEN)
        if fout: raise ValueError('Je vormstandaarden kunnen niet worden gelezen.')
        states[sid]['briefing']['vormkeuze'] = copy.deepcopy((bestaand or {}).get('vormstandaarden', {}).get(sleutel(m['soort'], sid), standaard(m['soort'], sid)))
        states[sid]['briefing']['vorm_schema'] = 2
        states[sid]['briefing'].pop('format_id', None)
    return states[sid]


def _social_project(m, sid):
    state = _social_state(m, sid)
    projected = dict(m, **state, submedium_id=sid, submedia={})
    token = _SOCIAL_CONTEXT.set(sid)
    try:
        projected.update(_v3_afleiding(projected))
    finally:
        _SOCIAL_CONTEXT.reset(token)
    if projected['status'] == 'briefing akkoord':
        projected.update(bal='Richard', eigenaar='Richard')
    return projected


def _social_claimchecks(naam, old, new):
    """One idempotent maker request per changed content snapshot, including Accepteer."""
    if naam != 'social-nl' or not isinstance(old, dict):
        return []
    import export_social
    requests = []
    for sid in export_social.submedia_specs():
        before, after = (export_social.select_submedium(u, sid) for u in (old, new))
        old_blocks = {b['id']: b for b in before['blokken'] if b.get('soort') != 'claimcheck'}
        changed = any(b.get('soort') != 'claimcheck' and b.get('id') in old_blocks and
                      (b.get('v'), b.get('inhoud')) != (old_blocks[b['id']].get('v'), old_blocks[b['id']].get('inhoud'))
                      for b in after['blokken'])
        # Ook een rode uitslag is een afgeronde controle van deze versie.
        # De render wijzigt bestanden; dat mag niet opnieuw dezelfde controle starten.
        checked = [b.get('inhoud') for b in after['blokken'] if b.get('soort') == 'claimcheck']
        current_check = (len(checked) == 1 and isinstance(checked[0], dict)
                         and checked[0].get('dekt') == claimcheck_dekking(after))
        if changed and claimcheck_fout(after) and not current_check:
            requests.append({'soort': 'claimcheck', 'plek': BOARD_V3_MEDIA[naam][1],
                             'tekst': 'Controleer de feiten opnieuw voor de geaccepteerde blokversie.',
                             'sleutel': 'claimcheck-' + hashlib.sha256((sid + uiting_sha(after['blokken'])).encode()).hexdigest()[:32],
                             'data': {'uiting': naam, 'submedium_id': sid, 'wat': 'claimcheck',
                                      'dekking': claimcheck_dekking(after)}})
    return requests


def _v3_uiting(naam: str) -> tuple[dict | None, int, str | None]:
    env, fout = _lees_json(UITINGEN / f"{naam}.json")
    u = env.get("uiting") if isinstance(env, dict) and isinstance(env.get("uiting"), dict) else None
    if naam == 'social-nl' and u is not None and _SOCIAL_CONTEXT.get():
        import export_social
        sid = _SOCIAL_CONTEXT.get()
        selected = export_social.select_submedium(u, sid)
        u = selected
    return u, int(env.get("rev") or 0) if isinstance(env, dict) else 0, fout


def _v3_uiting_info(naam: str) -> dict:
    u, rev, fout = _v3_uiting(naam)
    if fout or not u:
        return {"bestaat": False, "versie": None, "goedgekeurd": False, "gewijzigd": False}
    versies = [int(b.get("v") or 0) for b in (u.get("blokken") or []) if isinstance(b, dict)]
    versie = max(versies or [rev])
    if naam == 'social-nl' and _SOCIAL_CONTEXT.get():
        return {'bestaat': bool(u.get('blokken')), 'versie': versie,
                'goedgekeurd': bool(u.get('blokken')) and not claimcheck_fout(u), 'gewijzigd': False}
    g = u.get("goedkeuringen") or ([u["goedgekeurd"]] if isinstance(u.get("goedgekeurd"), dict) else [])
    return {"bestaat": bool(u.get("blokken")), "versie": versie, "goedgekeurd": bool(g) and not bool(u.get("gewijzigd")),
            "gewijzigd": bool(u.get("gewijzigd")), "goedkeuring": g[-1] if g else None}


def _v3_briefing(naam: str, soort: str, profiel: dict, artikel: dict) -> dict:
    doel = {"social-linkedin": "het kerninzicht bespreekbaar maken", "infographic": "claims visueel en controleerbaar samenvatten",
            "video": "leiders in maximaal 75 seconden informeren", "e-book": "het artikel praktisch verdiepen",
            "keynote": "het artikel als lezing ondersteunen", "nieuwsbrief": "lezers naar het volledige artikel leiden"}.get(soort, "de kern overbrengen")
    voorstel = (f"Maak een {soort} vanuit artikel v{artikel['versie']}; volg toon {profiel['toon']}, lengte {profiel['lengte']} "
                 f"en de vaste blokken: {', '.join(profiel['vaste_blokken'])}.")
    return {"doel": doel, "doelgroep": "leiders en beslissers", "kernboodschap": artikel["titel"], "formaat": profiel["beeldverhouding"],
            "lengte": profiel["lengte"], "stijl": profiel["toon"], "deadline": None, "verplicht": list(profiel["vaste_blokken"]),
            "uitsluiten": ["ongecontroleerde claims"], "uploads": [], "voorbeeld_urls": [], "voorbeelden": [],
            "advisorvragen": [], "ai_voorstel": voorstel, "eigen_instructie": "", "effectieve_instructie": voorstel,
            "nog_te_typen": [], "akkoord": False}


def _v3_instructie_geldt_voor_medium(instructie: dict, naam: str) -> bool:
    """Een algemene instructie kan per medium al een vervolgopdracht zijn en elders nog briefingtekst."""
    per_medium = instructie.get("status_per_medium")
    status = per_medium.get(naam) if isinstance(per_medium, dict) else instructie.get("status")
    return status in ("in briefing", "voor eerste uitwerking")


def _v3_effectieve_instructie(k: dict, m: dict) -> str:
    """Contract OW-110333: alle, eigen, medium-instructies en pas daarna het AI-voorstel."""
    from vormkeuze import instructie
    naam = str(m.get("id") or "")
    vormregel = instructie(m.get("briefing", {}).get("vormkeuze", []))
    delen = [vormregel] + [str(x.get("tekst") or "").strip() for x in k.get("instructie_alle") or []
             if isinstance(x, dict) and _v3_instructie_geldt_voor_medium(x, naam)]
    eigen = str(m.get("briefing", {}).get("eigen_instructie") or "").strip()
    if eigen:
        delen.append(eigen)
    delen.extend(str(x.get("tekst") or "").strip() for x in m.get("instructies") or []
                 if isinstance(x, dict) and _v3_instructie_geldt_voor_medium(x, naam))
    voorstel = str(m.get("briefing", {}).get("ai_voorstel") or "").strip()
    if voorstel:
        delen.append(voorstel)
    return "\n\n".join(x for x in delen if x)


def _v3_makerbriefing(k: dict, m: dict) -> dict:
    """Neem ook late instructies en hun voorbeeld/upload mee in de makersnapshot."""
    naam = str(m.get("id") or "")
    return dict({key: value for key, value in m["briefing"].items() if key not in ("vorm_catalogus", "vorm_conflict")}, effectieve_instructie=_v3_effectieve_instructie(k, m),
                instructie_verwijzingen=[{v: copy.deepcopy(x.get(v)) for v in ("id", "voorbeeld_url", "upload")}
                                        for x in (k.get("instructie_alle") or []) + (m.get("instructies") or [])
                                        if _v3_instructie_geldt_voor_medium(x, naam)])


def _v3_adviesvragen(k: dict, m: dict) -> list[dict]:
    from advisor175 import vragen
    return vragen(k, m, _v3_profielen().get(m.get("soort"), {}))


def _v3_adviescontext(k: dict) -> dict:
    from advisor175 import context
    return context(k, HIER, _v3_v5_tekst)


def _v3_afleiding(m: dict) -> dict:
    status = m.get("status")
    if status == "in correctie":
        bal = "AI" if _v3_heeft_open_ai_werk(str(m.get("id") or "")) else "Richard"
    elif status in ("voorgesteld", "gekozen", "briefing open", "goedgekeurd", "gepland", "gepauzeerd", "afgewezen"):
        bal = "Richard"
    else:
        bal = "AI"
    volgende = {"voorgesteld": "Kiezen of afwijzen", "gekozen": "Briefing openen", "briefing open": "Briefing beoordelen en akkoord geven",
                "briefing akkoord": "Productie starten", "in productie": "Maker rondt de taak af", "in correctie": "Correcties afronden en versie goedkeuren",
                "goedgekeurd": "Publicatiedatum plannen", "gepland": "Publicatieakkoord geven", "gepubliceerd": "Geen actie",
                "afgewezen": "Geen actie", "gepauzeerd": "Hervatten", "mislukt": "Productie opnieuw starten"}.get(status, "Status beoordelen")
    sinds = _tijd(m.get("status_sinds"))
    stil = bool(status == "in correctie" and sinds and time.time() - sinds.timestamp() >= 24 * 3600)
    blokkade = m.get("blokkade")
    if m.get("verouderd"):
        blokkade = "bronartikel gewijzigd na goedkeuring"
        volgende = "Bron opnieuw beoordelen"
        if status in ("goedgekeurd", "gepland", "gepubliceerd"):
            bal = "Richard"
    return {"bal": bal, "eigenaar": bal, "volgende_actie": volgende, "stilstand": stil,
            "blokkade": blokkade, "open_vragen": list(m.get("open_vragen") or []), "opdrachten": list(m.get("opdrachten") or [])}


def _v3_nieuw_medium(naam: str, soort: str, artikel: dict, status: str | None = None) -> dict:
    profielen = _v3_profielen()
    if soort not in profielen:
        raise ValueError(f"Onbekend kanaal: {soort}. Kies een kanaal uit de kanaalinstellingen.")
    profiel = profielen[soort]
    info = _v3_uiting_info(naam)
    if status is None:
        # Fix 9: een bestaande uiting is een concept van vóór de keten, geen voldane poort (zie `bestaand_concept`).
        status = "voorgesteld"
    briefing = _v3_briefing(naam, soort, profiel, artikel)
    # Standaarden blijven in dezelfde ketenopslag en gaan mee naar een nieuw artikel.
    bestaand, fout = _lees_json(KETEN)
    if fout:
        raise ValueError("Je vormstandaarden kunnen niet worden gelezen.")
    from vormkeuze import standaard, sleutel, omzetting
    sub = briefing.get("submedium", "")
    briefing["vormkeuze"] = copy.deepcopy((bestaand or {}).get("vormstandaarden", {}).get(sleutel(soort, sub), standaard(soort, sub)))
    omzetting(briefing, soort, sub)
    m = {"id": naam, "soort": soort, "kanaal": profiel["kanaal"], "status": status, "status_sinds": _nu(),
         "gekozen": status not in ("voorgesteld", "afgewezen"),
         "keuze_herkomst": None,
         "versie": info["versie"], "goedgekeurde_versie": None,
         "briefing": briefing, "deadline": None, "blokkade": None, "verouderd": False,
         "verschilregels": [], "open_vragen": [], "opdrachten": [], "instructies": [], "planning": None, "publicatieakkoord": None,
         "raming": {"minuten": {"nieuwsbrief": 45, "social-linkedin": 20, "infographic": 90, "video": 120, "e-book": 480, "keynote": 120}[soort],
                    "kosten": 0, "basis": "inschatting"}, "werkelijk": {"minuten": None, "kosten": 0},
         "bronversie": artikel["versie"], "bron_sha": artikel["sha"], "afhankelijkheden": []}
    m.update(_v3_afleiding(m))
    return m


def _v3_artikelmedium(k: dict) -> dict:
    """Leesadapter voor de gedeelde schil; geen nieuw produceerbaar medium."""
    bron = _v3_artikelbron()
    # Eén artikelversie: die van de bron (v5_writer.json, fix 13). Blokversies van de correctie-uiting
    # zijn een tweede telling (gaf o.a. "v222") en worden door artikel_akkoord geweigerd.
    versie = int(bron["versie"])
    a = k["artikel"]
    akkoord = bool(a.get("goedgekeurd") and a.get("sha") == bron["sha"] and a.get("versie") == versie)
    return {**a, "id": "longread-nl", "versie": versie, "artikel_versie": versie,
            "status": "goedgekeurd" if akkoord else "in correctie", "bal": "Richard",
            "kanaal": "Website", "briefing": {"akkoord": True},
            "artikel_akkoord": akkoord, "blokkade": None, "woorden_redactioneel": bron.get("woorden_redactioneel")}


def _v3_seed() -> dict:
    artikel = _v3_artikelbron()
    st, _ = _lees_json(STAND)
    st = st.get("stand") if isinstance(st, dict) and isinstance(st.get("stand"), dict) else (st or {})
    creatie = st.get("creatie") if isinstance(st, dict) and isinstance(st.get("creatie"), dict) else {}
    namen = ["nieuwsbrief-nl", "nieuwsbrief-nl-kort", "nieuwsbrief-nl-lang", "longread-en", "nieuwsbrief-en",
             "social-nl", "infographic-nl", "video-nl", "ebook-nl", "keynote-nl"]
    for x in creatie.get("uitingen") or []:
        naam = x.get("id") if isinstance(x, dict) else x
        if naam in BOARD_V3_MEDIA and naam not in namen:
            namen.append(naam)
    media = {n: _v3_nieuw_medium(n, BOARD_V3_MEDIA[n][0], artikel) for n in namen if n in BOARD_V3_MEDIA}
    for n, m in media.items():
        if _v3_is_nl_nieuwsbrief(n):
            m["afhankelijkheden"] = ["artikel vN akkoord"]
        else:
            m["afhankelijkheden"] = ["nieuwsbrief-nl goedgekeurd", "keuze", "Briefing akkoord"]
    artikel_board = {k: v for k, v in artikel.items() if k != "tekst"}
    artikel_board.update({"status": "goedgekeurd" if artikel["goedgekeurd"] else "in correctie", "bal": "Richard",
                          "volgende_actie": "Nieuwsbrief volgt automatisch" if artikel["goedgekeurd"] else "Artikel akkoord geven"})
    bestaand, _ = _lees_json(KETEN)
    return {"vormstandaarden": copy.deepcopy((bestaand or {}).get("vormstandaarden", {})), "rev": 0, "bijgewerkt": _nu(), "artikel": artikel_board, "artikel_tekst": artikel["tekst"], "instructie_alle": [],
            "media": media, "adviezen": [], "advisor_gedaan": False, "bibliotheek": [], "logboek": [], "kalender": []}


def _v3_kosten() -> dict:
    k, fout = _lees_json(KOSTEN)
    boekingen = k.get("boekingen") if isinstance(k, dict) and isinstance(k.get("boekingen"), list) else []
    werkelijk = sum(float(b.get("bedrag") or b.get("kosten") or 0) for b in boekingen if isinstance(b, dict) and b.get("stand") in ("geboekt", "onzeker"))
    return {"bron": "werkplek-kosten.json", "werkelijk": round(werkelijk, 4), "alleen_lezen": True, "beschikbaar": not bool(fout)}


def _v3_werkelijk(naam: str) -> dict:
    """Meet per medium afgeronde taakduur en gekoppelde kosten; beide registers blijven hier alleen-lezen."""
    afgerond = [x for x in taken().values() if x.get("status") == "verwerkt" and
                isinstance(x.get("data"), dict) and x["data"].get("uiting") == naam]
    seconden = 0.0
    for taak in afgerond:
        tijden = taak.get("tijden") or {}
        begin, eind = _tijd(tijden.get("in bewerking") or tijden.get("ontvangen")), _tijd(tijden.get("verwerkt"))
        if begin and eind and eind >= begin:
            seconden += (eind - begin).total_seconds()
    sleutels = {x.get("sleutel") for x in afgerond if x.get("sleutel")}
    register, fout = _lees_json(KOSTEN)
    boekingen = register.get("boekingen") if isinstance(register, dict) and isinstance(register.get("boekingen"), list) else []
    bedrag = sum(float(x.get("bedrag") or x.get("kosten") or 0) for x in boekingen if isinstance(x, dict) and
                 x.get("sleutel") in sleutels and x.get("stand") in ("geboekt", "onzeker"))
    return {"minuten": int(round(seconden / 60)) if afgerond else None, "kosten": round(bedrag, 4)}


def _v3_leerstand(k: dict) -> dict:
    keuzes = [x for x in k.get("logboek", []) if x.get("wat") in
              ("advies overgenomen", "advies afgewezen", "medium weggeklikt", "opnieuw voorgesteld")]
    over = len([x for x in keuzes if x.get("wat") == "advies overgenomen"])
    correcties = len([x for x in keuzes if x.get("wat") == "opnieuw voorgesteld"])
    positief = over + correcties
    return {"keuzes": len(keuzes), "overgenomen": over, "correcties": correcties,
            "overnamepercentage": round(100 * positief / len(keuzes), 1) if keuzes else None}


def _v3_draai_demo_terug(k: dict) -> None:
    """Fix 9: draai de afgeleide demo-poorten van fix 6 terug. Een poort is alleen voldaan met echt bewijs."""
    teruggedraaid = []
    artikel = k.get("artikel") or {}
    if str((artikel.get("goedkeuring") or {}).get("herkomst") or "").startswith("demo:"):
        _v3_bewaar_waarden(k, artikel, "afgeleide demo-poorten teruggedraaid", "goedkeuring")
        artikel["goedgekeurd"], artikel["goedkeuring"] = False, None
        teruggedraaid.append("artikel")
    echt_gekozen = {x.get("medium") for x in k.get("logboek", []) if x.get("wat") in ("advies overgenomen", "eigen medium toegevoegd")}
    for naam, m in k.get("media", {}).items():
        b = m.setdefault("briefing", {})
        demo = any(str(x or "").startswith("demo:") for x in (m.get("keuze_herkomst"), b.get("herkomst")))
        # een seed van vóór fix 6: status voorbij Briefing akkoord zonder enig akkoord
        demo = demo or (m.get("status") in ("in productie", "in correctie", "goedgekeurd", "gepland", "gepubliceerd") and not b.get("akkoord"))
        if not demo:
            continue
        _v3_bewaar_waarden(k, m, "afgeleide demo-poorten teruggedraaid", "briefing", "keuze_herkomst",
                          "goedgekeurde_versie", "planning", "publicatieakkoord", "hervat_status")
        b["akkoord"] = False
        b.pop("herkomst", None)
        echt = naam in echt_gekozen
        m.update({"status": "gekozen" if echt else "voorgesteld", "gekozen": echt, "keuze_herkomst": None, "status_sinds": _nu(),
                  "goedgekeurde_versie": None, "planning": None, "publicatieakkoord": None})
        m.pop("hervat_status", None)
        teruggedraaid.append(naam)
    if teruggedraaid:
        _v3_log(k, "afgeleide demo-poorten teruggedraaid", poorten=teruggedraaid)
    # Een bestaande uiting van vóór de keten: eerlijk kenmerk, geen voldane poort. Een echte goedkeuring blijft zichtbaar als feit.
    for naam, m in k.get("media", {}).items():
        if m.get("status") not in ("voorgesteld", "gekozen", "briefing open", "briefing akkoord", "afgewezen"):
            continue
        info = _v3_uiting_info(naam)
        if info["bestaat"]:
            m["bestaand_concept"] = {"versie": info["versie"], "goedgekeurd": info["goedgekeurd"],
                                     "goedkeuring": info.get("goedkeuring"), "label": f"concept van vóór de keten (v{info['versie']})"}
            m["versie"] = info["versie"]


def _v3_toegestane_stap(k: dict, actie: str, naam: str = "", **extra) -> dict | None:
    """Toets de echte actie op een kopie, zonder taken of ketenopslag te schrijven."""
    if naam == 'social-nl' and _SOCIAL_CONTEXT.get():
        extra['submedium'] = _SOCIAL_CONTEXT.get()
    stap = {"actie": actie, **extra}
    if naam:
        stap["medium"] = naam
    proef = dict(stap)
    if actie == "plan":
        proef["datum"] = _nu()  # de datum kiest Richard; hier toetsen we de status- en bronpoorten
    code, _ = _v3_actie(copy.deepcopy(k), proef, lambda b: {"id": "alleen-toets", "status": "ontvangen"})
    return stap if code == 200 else None


def _v3_aan_zet(k: dict) -> None:
    _v3_aan_zet_medium(k)
    parent = k.get('media', {}).get('social-nl')
    if not parent:
        return
    import export_social
    k['wacht_op_jou'] = [x for x in k['wacht_op_jou'] if x['id'] != 'social-nl']
    for sid in export_social.submedia_specs():
        state = _social_state(parent, sid)
        projected = _social_project(parent, sid)
        token = _SOCIAL_CONTEXT.set(sid)
        try:
            u, _, _ = _v3_uiting('social-nl')
            state['versie'] = max([int(b.get('v') or 0) for b in (u or {}).get('blokken', [])] or [0]) or None
            if state.get('akkoord') and (not u or state['akkoord'].get('sha') != uiting_sha(u['blokken'])):
                _v3_bewaar_waarden(k, state, 'submedium gewijzigd na akkoord', 'akkoord', 'planning', 'publicatieakkoord')
                state.update(status='in correctie', akkoord=None, planning=None, publicatieakkoord=None, goedgekeurde_versie=None)
                projected = _social_project(parent, sid)
            trial = dict(k, artikel=copy.deepcopy(k.get('artikel', {})),
                         media={'social-nl': projected, 'nieuwsbrief-nl': copy.deepcopy(k.get('media', {}).get('nieuwsbrief-nl', {}))})
            _v3_aan_zet_medium(trial)
            for field in ('wacht_op', 'volgende_actie', 'volgende_stap', 'bal', 'open_werk', 'overgang_uit'):
                state[field] = projected.get(field)
            state['wacht_op_jou'] = []
            for item in trial['wacht_op_jou']:
                if item['id'] == 'social-nl':
                    item.update(id='social-nl:' + sid, medium='social-nl', submedium=sid)
                    if 'werkplek' in item['volgende_stap']:
                        item['volgende_stap']['submedium'] = sid
                    state['wacht_op_jou'].append(item)
                    k['wacht_op_jou'].append(item)
            if state['status'] == 'in correctie' and u and claimcheck_fout(u):
                checks = [t for t in taken().values() if t.get('soort') == 'claimcheck' and
                          (t.get('data') or {}).get('uiting') == 'social-nl' and
                          (t.get('data') or {}).get('submedium_id') == sid]
                last = checks[-1] if checks else None
                state['claimcheck'] = {'taak': last['id'], 'status': last['status'],
                                      'opnieuw': {'route': '/taak/opnieuw', 'id': last['id']}} if last else None
                state['wacht_op'] = 'claimcheck'
                state['volgende_actie'] = ('Feitencheck opnieuw aanvragen' if last and last['status'] in ('kon niet', 'geblokkeerd')
                                           else 'Feitencheck door de maker volgen')
                for item in state['wacht_op_jou']:
                    item['volgende_actie'] = state['volgende_actie']
                if last and last['status'] in ('ontvangen', 'in bewerking'):
                    state['bal'] = 'AI'
                    state['wacht_op_jou'] = []
                    k['wacht_op_jou'] = [x for x in k['wacht_op_jou'] if x['id'] != 'social-nl:' + sid]

        finally:
            _SOCIAL_CONTEXT.reset(token)


def _v3_aan_zet_medium(k: dict) -> None:
    """Fix 9: `Aan zet` en volgende actie volgen de echte poort; `wacht_op_jou` is daar consistent mee."""
    a = k.setdefault("artikel", {})
    a.update({"status": "verouderd" if a.get("verouderd") else "goedgekeurd" if a.get("goedgekeurd") else "in correctie", "bal": "Richard",
              "volgende_actie": "Nieuwsbrief volgt automatisch" if a.get("goedgekeurd") else "Artikel akkoord geven"})
    a["volgende_stap"] = None if a.get("goedgekeurd") else (
        _v3_toegestane_stap(k, "artikel_akkoord", versie=_v3_artikelbron()["versie"]) or
        {"werkplek": "/module-werkplek.html", "tab": "longread-nl"})  # de teksttab met Artikel akkoord
    nb = k.get("media", {}).get("nieuwsbrief-nl", {})
    for naam, m in k.get("media", {}).items():
        m["volgende_stap"] = None
        m["overgang_uit"] = _v3_overgang_uit(k, naam, m)  # media-audit 8821: één reden voor board en tab
        m["open_werk"] = _v3_open_werk(naam, m)
        m["wacht_op"] = None
        if not a.get("goedgekeurd"):
            m.update({"wacht_op": "artikel", "volgende_actie": "Bron opnieuw beoordelen" if m.get("verouderd") else "Artikel akkoord geven",
                      "bal": "Richard", "eigenaar": "Richard"})
            continue
        if not _v3_is_nl_nieuwsbrief(naam) and m.get("status") == "voorgesteld" and nb.get("status") not in ("goedgekeurd", "gepland", "gepubliceerd"):
            bal = nb.get("bal") or "AI"
            m.update({"wacht_op": "nieuwsbrief-nl", "volgende_actie": "Wacht op goedkeuring van de NL-nieuwsbrief", "bal": bal, "eigenaar": bal})
            continue
        if not _v3_is_nl_nieuwsbrief(naam) and m.get("status") == "voorgesteld" and not k.get("advisor_gedaan"):
            m.update({"wacht_op": "advisor", "volgende_actie": "Advisor laten adviseren", "bal": "Richard", "eigenaar": "Richard"})
            continue
        status = m.get("status")
        if m.get("verouderd"):
            m["volgende_stap"] = (_v3_toegestane_stap(k, "herbeoordeel_bron", naam) or
                                   _v3_toegestane_stap(k, "heropen_na_bronwijziging", naam))
        else:
            actie = {"voorgesteld": "kies", "gekozen": "open_briefing", "briefing open": "briefing_akkoord",
                     "briefing akkoord": "start_productie", "in correctie": "goedkeuren", "goedgekeurd": "plan",
                     "gepland": "publiceer" if m.get("publicatieakkoord") else "publicatieakkoord",
                     "gepauzeerd": "hervat", "mislukt": "start_productie"}.get(status)
            if _v3_nieuwsbrief_herstart(naam, m):
                actie = 'start_productie'
            if actie:
                m["volgende_stap"] = _v3_toegestane_stap(k, actie, naam)
                if m["volgende_stap"] and actie == "publiceer":
                    m["volgende_actie"] = "Publiceren"
            if status == "briefing open" and not m["volgende_stap"]:
                m["volgende_stap"] = _v3_toegestane_stap(k, "briefing_bijwerken", naam)
                m["volgende_actie"] = "Briefing aanvullen"
        if not m["volgende_stap"] and status == "in correctie" and m.get("briefing", {}).get("akkoord"):
            m["volgende_stap"] = {"werkplek": "/uiting?naam=" + naam}
        if not m["volgende_stap"] and status not in ("in productie", "afgewezen", "gepubliceerd"):
            m["wacht_op"] = "bronherbeoordeling" if m.get("verouderd") else "poort"
            if not m.get("verouderd"):
                m["volgende_actie"] = "Blokkade beoordelen"
    wacht = [] if a.get("goedgekeurd") else [{"id": "artikel", "volgende_actie": a["volgende_actie"],
                                              "volgende_stap": a["volgende_stap"]}]
    if a.get("goedgekeurd") and nb.get("status") in ("goedgekeurd", "gepland", "gepubliceerd") and not k.get("advisor_gedaan"):
        if stap := _v3_toegestane_stap(k, "adviseer"):
            wacht.append({"id": "advisor", "volgende_actie": "Advisor laten adviseren", "volgende_stap": stap})
    wacht += [{"id": n, "volgende_actie": m.get("volgende_actie"), "volgende_stap": m["volgende_stap"]}
              for n, m in k.get("media", {}).items()
              if m.get("bal") == "Richard" and m.get("volgende_stap") and not m.get("wacht_op") and not m.get("weggeklikt")
              and (m.get("status") not in ("afgewezen", "gepubliceerd") or m.get("verouderd"))]
    k["wacht_op_jou"] = wacht
    from tekstpoort import verrijk as tekstverrijk
    tekstverrijk(k)
    for m in k.get("media", {}).values():  # fix 10: weggeklikt is serverstand, altijd aanwezig in GET
        m.setdefault("weggeklikt", None)
    k["acties_beschikbaar"] = list(BOARD_V3_ACTIES)
    k["weggeklikt_teller"] = sum(1 for m in k.get("media", {}).values() if m.get("weggeklikt"))


def _v3_verrijk(k: dict) -> dict:
    k.setdefault("instructie_alle", [])
    # Oude nieuwsbriefpoorten zijn geen akkoord op tekst/creative. Bewaar de
    # oorspronkelijke stand voordat dezelfde keten als de andere media begint.
    for naam, m in k.get("media", {}).items():
        if _v3_is_nl_nieuwsbrief(naam) and m.pop("vast_proces", False):
            _v3_bewaar_waarden(k, m, "nieuwsbrief naar gedeelde keten", "status", "briefing",
                              "goedgekeurde_versie", "planning", "publicatieakkoord", "creative")
            m.update(status="voorgesteld", gekozen=False, goedgekeurde_versie=None,
                     planning=None, publicatieakkoord=None, creative=None)
            m.setdefault("briefing", {})["akkoord"] = False
    _v3_draai_demo_terug(k)
    nu_artikel = _v3_artikelbron()
    from advisor175 import status as adviesstatus
    adviesstatus(k, _v3_adviescontext(k))
    oud_sha = k.get("artikel", {}).get("sha")
    verouderd_voor = {n: bool(m.get("verouderd")) for n, m in k.get("media", {}).items()}
    if k.get("artikel", {}).get("goedgekeurd") and (oud_sha != nu_artikel["sha"] or
            k["artikel"].get("versie") != nu_artikel["versie"] or not nu_artikel["goedgekeurd"]):
        k["artikel"].update({"goedgekeurd": False, "verouderd": True, "actuele_sha": nu_artikel["sha"],
                             "actuele_bron": nu_artikel["bron"]})
        regels = list(difflib.unified_diff(str(k.get("artikel_tekst") or "").splitlines(), nu_artikel["tekst"].splitlines(), lineterm=""))[:40]
        for m in k.get("media", {}).values():
            if m.get("status") not in ("voorgesteld", "afgewezen"):
                if not m.get("verouderd"):
                    m["bronwijziging_basisversie"] = _v3_uiting_info(m.get("id") or "").get("versie") or 0
                # eis 8 (Astra r9): de verrijking (bij elke GET) vervangt nooit bestaande verschilregels van een al
                # verouderd medium; alleen een eerste of lege stand wordt gevuld. Zo verdwijnt er niets en groeit de historie niet per verzoek.
                if m.get("verouderd") and m.get("verschilregels"):
                    # een latere bronwijziging: het nieuwe verschil komt erbij (alleen toevoegen, elk verschil één keer),
                    # zodat het terug te halen blijft, ook nadat artikel_tekst later bij een akkoord wordt bijgewerkt
                    later = m.setdefault("verschilregels_later", [])
                    _v3_later_vastleggen(k, m, nu_artikel["sha"], regels)
                    continue
                if m.get("verschilregels") and m.get("verschilregels") != regels:
                    _v3_bewaar_waarden(k, m, "medium verouderd door bronwijziging", "verschilregels")
                m["verouderd"], m["verschilregels"] = True, regels
    for naam, m in k.get("media", {}).items():
        m.setdefault("instructies", [])
        m["instructie_alle"] = k["instructie_alle"]
        m["instructies_teller"] = len(m["instructies"])
        m["laatste_instructie"] = str(m["instructies"][-1].get("tekst") or "") if m["instructies"] else None
        m.setdefault("briefing", {})["effectieve_instructie"] = _v3_effectieve_instructie(k, m)
        info = _v3_uiting_info(naam)
        if m.get("status") not in ("voorgesteld", "afgewezen") and (int(m.get("bronversie") or 0) != nu_artikel["versie"] or
                                                                     m.get("bron_sha") != nu_artikel["sha"]):
            if not m.get("verouderd"):
                m["bronwijziging_basisversie"] = _v3_uiting_info(naam).get("versie") or 0
            m["verouderd"] = True
            regels_nu = list(difflib.unified_diff(str(k.get("artikel_tekst") or "").splitlines(),
                                                  nu_artikel["tekst"].splitlines(), lineterm=""))[:40]
            if not m.get("verschilregels"):
                m["verschilregels"] = regels_nu
            else:  # eis 8 (Astra r10): een latere bronwijziging komt erbij, alleen toevoegen en elk verschil één keer
                later = m.setdefault("verschilregels_later", [])
                _v3_later_vastleggen(k, m, nu_artikel["sha"], regels_nu)
        if m.get("goedgekeurde_versie") and info["versie"] and info["versie"] != m["goedgekeurde_versie"]:
            _v3_bewaar_waarden(k, m, "inhoud gewijzigd na goedkeuring", "publicatieakkoord")
            m["status"], m["versie"], m["blokkade"] = "in correctie", info["versie"], "inhoud gewijzigd na goedkeuring"
            m["publicatieakkoord"] = None
        m["werkelijk"] = _v3_werkelijk(naam)
        m.update(_v3_afleiding(m))
        if m.get("verouderd") and not verouderd_voor[naam]:
            _v3_log(k, "medium verouderd door bronwijziging", naam,
                    bronversie=m.get("bronversie"), bron_sha=m.get("bron_sha"),
                    actuele_versie=nu_artikel["versie"], actuele_sha=nu_artikel["sha"])
    bibliotheek = []
    for naam, m in k.get("media", {}).items():
        if not m.get("goedgekeurde_versie"):
            continue
        u, _, _ = _v3_uiting(naam)
        for b in (u or {}).get("blokken") or []:
            if isinstance(b, dict) and not b.get("verwijderd") and b.get("soort") in ("tekst", "kop", "post", "stat", "beeld", "cta", "dia", "element"):
                bibliotheek.append({"medium": naam, "blok": b.get("id"), "soort": b.get("soort"), "inhoud": b.get("inhoud"),
                                    "versie": b.get("v"), "bronversie": m.get("bronversie")})
    _v3_aan_zet(k)
    k["bibliotheek"] = bibliotheek
    k["kalender"] = [{"medium": n, "datum": m.get("planning"), "afhankelijkheden": m.get("afhankelijkheden") or []}
                       for n, m in k.get("media", {}).items() if m.get("planning")]
    k['kalender'] += [{'medium': 'social-nl', 'submedium': sid, 'datum': st['planning']}
                       for sid, st in k.get('media', {}).get('social-nl', {}).get('submedia', {}).items() if st.get('planning')]
    k["leren"] = _v3_leerstand(k)
    k["profielen"], k["kosten"] = _v3_profielen(), _v3_kosten()
    return k


def _v3_laad(schrijf_indien_nieuw=True) -> dict:
    k, fout = _lees_json(KETEN)
    if fout:
        raise ValueError("de ketenopslag is niet leesbaar")
    if not isinstance(k, dict):
        if _ITEMSCHRIJVER is not None:
            raise ValueError("de ketenopslag ontbreekt; herstel vereist, geen automatische seed")
        k = _v3_seed()
        if schrijf_indien_nieuw:
            schrijf_atomisch(KETEN, json.dumps(k, ensure_ascii=False, indent=1))
    if _ITEMSCHRIJVER is not None:
        if not isinstance(k.get('artikel'), dict) or not isinstance(k.get('media'), dict):
            raise ValueError('de ketenopslag is corrupt; herstel vereist')
        manifest = _ITEMSCHRIJVER.opslag.manifest()
        if manifest['schema'] == 2 and k.get('item_schema') != 1:
            raise ValueError('de itemidentiteit ontbreekt; herstel vereist')
    from vormkeuze import migreer
    migreer(k)
    if _ITEMSCHRIJVER is not None:
        k["generation"] = _ITEMSCHRIJVER.generation
    return _v3_verrijk(k)


def _v3_bewaar(k: dict, rev: int) -> int:
    from posttekst176 import voor_bewaren
    oud176, _ = _lees_json(KETEN)
    if isinstance(oud176, dict):
        voor_bewaren(oud176, k)
    if _ITEMSCHRIJVER is not None:
        from itemopslag143 import lees, OpslagFout
        with _item_transactie():
            oud = lees(KETEN)
            if int(oud.get("rev") or 0) != rev:
                raise OpslagFout("De ketenrevisie is verouderd.", 409)
            if oud.get('item_schema') and (k.get('item') != oud.get('item') or
                    {a: m.get('uiting_id') for a, m in k.get('media', {}).items()} !=
                    {a: m.get('uiting_id') for a, m in oud.get('media', {}).items()}):
                raise OpslagFout("Identiteit mag niet via een legacyprojectie worden overschreven.", 409)
            return _v3_bewaar_legacy(k, rev)
    return _v3_bewaar_legacy(k, rev)


def _v3_bewaar_legacy(k: dict, rev: int) -> int:
    k = {a: b for a, b in k.items() if a not in ("profielen", "kosten", "leren", "wacht_op_jou", "weggeklikt_teller", "acties_beschikbaar", "generation")}
    k["rev"], k["bijgewerkt"] = rev + 1, _nu()
    schrijf_atomisch(KETEN, json.dumps(k, ensure_ascii=False, indent=1))
    return rev + 1


def _v3_advies(k: dict) -> list:
    from advisor175 import adviezen
    return adviezen(k, _v3_adviescontext(k))


def _v3_mag_starten(k: dict, naam: str) -> str | None:
    if naam.startswith("nieuwsbrief-nl"):
        return None if k.get("artikel", {}).get("goedgekeurd") else "eerst moet een vaste artikelversie zijn goedgekeurd"
    nb = k.get("media", {}).get("nieuwsbrief-nl", {})
    if nb.get("status") not in ("goedgekeurd", "gepland", "gepubliceerd"):
        return "eerst moet de NL-nieuwsbrief zijn goedgekeurd"
    if not k.get("advisor_gedaan"):
        return "eerst moet de advisor zijn uitgevoerd"
    return None


def _v3_versieopdrachten(naam: str) -> list[str]:
    """Aantoonbare opdrachten van Richard uit het vaste correctiecontract; één opdracht geeft recht op één vervolgversie."""
    u, _, _ = _v3_uiting(naam)
    if not isinstance(u, dict):
        return []
    opmerkingen = list(u.get("feedback") or [])
    for b in u.get("blokken") or []:
        if isinstance(b, dict):
            opmerkingen.extend(b.get("opmerkingen") or [])
    for c in u.get("correcties") or []:
        if isinstance(c, dict):
            opmerkingen.extend(c.get("opmerkingen") or [])
    for stap in (u.get("stappen") or {}).values():
        if isinstance(stap, dict):
            opmerkingen.extend(stap.get("opmerkingen") or [])
    uit = [f"opdracht:{o.get('id')}" for o in opmerkingen if isinstance(o, dict) and o.get("id") and
           o.get("soort") == "opdracht" and o.get("status") in ("verstuurd", "beantwoord", "verwerkt")]
    uit.extend(f"vraag:{v.get('id')}" for v in u.get("vragen") or [] if isinstance(v, dict) and v.get("id") and
               v.get("status") == "akkoord" and isinstance(v.get("antwoord"), str) and v["antwoord"].strip())
    return list(dict.fromkeys(uit))


def _v3_heeft_open_ai_werk(naam: str) -> bool:
    """Open werk dat Richard in het correctiemechanisme aan AI heeft gegeven; afgerond werk telt niet meer mee."""
    u, _, _ = _v3_uiting(naam)
    if not isinstance(u, dict):
        return False
    opmerkingen = list(u.get("feedback") or [])
    for b in u.get("blokken") or []:
        if isinstance(b, dict):
            opmerkingen.extend(b.get("opmerkingen") or [])
    for c in u.get("correcties") or []:
        if isinstance(c, dict):
            opmerkingen.extend(c.get("opmerkingen") or [])
    for stap in (u.get("stappen") or {}).values():
        if isinstance(stap, dict):
            opmerkingen.extend(stap.get("opmerkingen") or [])
    if any(isinstance(o, dict) and o.get("soort") in ("opdracht", "vraag") and
           o.get("status") in ("open", "verstuurd") for o in opmerkingen):
        return True
    return any(isinstance(v, dict) and v.get("status") == "akkoord" and
               isinstance(v.get("antwoord"), str) and v["antwoord"].strip() for v in u.get("vragen") or [])


def _v3_instructieopdrachten(k: dict, naam: str) -> list[str]:
    """Instructies na Briefing akkoord zijn aantoonbare, eenmalig te gebruiken vervolgopdrachten."""
    m = k.get("media", {}).get(naam) or {}
    uit = [f"instructie:{x.get('id')}" for x in m.get("instructies") or [] if isinstance(x, dict) and
           x.get("id") and x.get("status") == "opdracht volgende versie"]
    for x in k.get("instructie_alle") or []:
        if not isinstance(x, dict) or not x.get("id"):
            continue
        per_medium = x.get("status_per_medium")
        status = per_medium.get(naam) if isinstance(per_medium, dict) else x.get("status")
        if status == "opdracht volgende versie":
            uit.append(f"instructie:{x['id']}:{naam}")
    return list(dict.fromkeys(uit))


def _v3_instructie_uit_body(b: dict, status: str) -> tuple[dict | None, str | None]:
    tekst = str(b.get("tekst") or "").strip()
    if not tekst:
        return None, "de instructietekst ontbreekt"
    if len(tekst) > 4000:
        return None, "de instructietekst is te lang (maximaal 4000 tekens)"
    voorbeeld_url = str(b.get("voorbeeld_url") or "").strip()
    if voorbeeld_url and (len(voorbeeld_url) > 2000 or not re.fullmatch(r"https?://[^\s]+", voorbeeld_url, re.I)):
        return None, "de voorbeeld-URL moet een geldige http(s)-URL zijn"
    upload = b.get("upload")
    if upload is not None:
        if not isinstance(upload, dict) or set(upload) != {"naam", "pad"}:
            return None, "upload is alleen een verwijzing met naam en pad"
        upload = {"naam": str(upload.get("naam") or "").strip(), "pad": str(upload.get("pad") or "").strip()}
        pad = Path(upload["pad"])
        if (not upload["naam"] or len(upload["naam"]) > 255 or "/" in upload["naam"] or "\\" in upload["naam"] or
                not upload["pad"].startswith("werkplek-media/") or pad.is_absolute() or ".." in pad.parts):
            return None, "upload moet alleen verwijzen naar een bestandsnaam en een veilig pad in werkplek-media"
    return {"id": "instructie-" + uuid.uuid4().hex[:12], "tekst": tekst, "voorbeeld_url": voorbeeld_url or None,
            "upload": upload, "tijd": _nu(), "door": "Richard", "status": status}, None


def _v3_bronfout(k: dict, m: dict | None = None) -> str | None:
    """Eén actuele-bronpoort voor beoordelen, plannen en publiceren."""
    bron = _v3_artikelbron()
    artikel = k.get("artikel") or {}
    if int(artikel.get("versie") or 0) != bron["versie"] or artikel.get("sha") != bron["sha"]:
        return "de actuele bronversie of bronhash wijkt af; leg eerst het exacte artikelakkoord vast"
    if not bron.get("goedgekeurd"):
        return "de actuele artikelbron heeft geen artikelakkoord"
    if m is not None and (m.get("verouderd") or int(m.get("bronversie") or 0) != bron["versie"] or m.get("bron_sha") != bron["sha"]):
        return "de uiting is verouderd door een andere bronversie of bronhash; herbeoordeel eerst de actuele bron"
    return None


def _v3_open_werk(naam: str, m: dict, *, alle_taken: dict | None = None) -> str | None:
    """Media-audit 8821: open werk dat naar correctie en goedkeuren tegenhoudt (één regel voor server, board en tab).
    Open = een taak van dit medium die nog ontvangen/in bewerking is (o.a. de testuitwerking), of in de uiting een opdracht
    of vraag die nog niet verwerkt/afgehandeld is."""
    alle = taken() if alle_taken is None else alle_taken
    if naam == 'social-nl' and _SOCIAL_CONTEXT.get():
        for task in alle.values():
            data = task.get('data') or {}
            if data.get('uiting') == naam and data.get('submedium_id') == _SOCIAL_CONTEXT.get() and task.get('status') in ('ontvangen', 'in bewerking'):
                return 'de maker werkt nog aan dit submedium: ' + str(data.get('wat') or task.get('soort'))
    for o in m.get("opdrachten") or []:
        t = alle.get(str(o.get("taak") or "")) or {}
        if (t.get("status") or o.get("status")) in ("ontvangen", "in bewerking"):
            wat = "de testuitwerking" if (t.get("data") or {}).get("wat") == "testuitwerking" else "een opdracht aan de maker"
            return f"{wat} staat nog open (taak {t.get('status') or o.get('status')}); wacht tot de maker een versie heeft opgeleverd"
    u, _, _ = _v3_uiting(naam)
    if not u:
        return None
    opm = [o for b in (u.get("blokken") or []) if isinstance(b, dict) for o in (b.get("opmerkingen") or []) if isinstance(o, dict)]
    opm += [o for st in (u.get("stappen") or {}).values() if isinstance(st, dict) for o in (st.get("opmerkingen") or []) if isinstance(o, dict)]
    open_opm = [o for o in opm if o.get("status") in ("verstuurd", "beantwoord") or (o.get("status") == "open" and o.get("tekst"))]
    vragen = [v for v in (u.get("vragen") or []) if isinstance(v, dict) and v.get("status") in ("open", "beantwoord")]
    correcties = [c for c in (u.get("correcties") or []) if isinstance(c, dict) and c.get("status") == "open"]
    n_vraag = len(vragen) + sum(1 for o in open_opm if o.get("soort") == "vraag")
    n_opdracht = len(correcties) + sum(1 for o in open_opm if o.get("soort") != "vraag")
    if n_opdracht:
        return f"{n_opdracht} {'opdracht staat' if n_opdracht == 1 else 'opdrachten staan'} nog open; handel die eerst af"
    if n_vraag:
        return f"{n_vraag} {'vraag staat' if n_vraag == 1 else 'vragen staan'} nog open; handel die eerst af"
    return None


def _v3_overgang_uit(k: dict, naam: str, m: dict) -> dict:
    """Waarom naar correctie / goedkeuren nu niet kan (None = kan). Board en tab tonen precies deze reden."""
    uit = {"in correctie": None, "goedgekeurd": None}
    if m.get("status") == "in productie":
        uit["in correctie"] = _v3_overgangsfout(k, naam, "in correctie")
    if m.get("status") == "in correctie":
        uit["goedgekeurd"] = _v3_overgangsfout(k, naam, "goedgekeurd")
    return uit


def _v3_overgangsfout(k: dict, naam: str, nieuw: str) -> str | None:
    """Alle inhoudelijke poorten die voor iedere schrijfroute gelden, inclusief `zet_status`."""
    m = k.get("media", {}).get(naam)
    if not m:
        return "onbekend medium"
    if nieuw in ("goedgekeurd", "gepland", "gepubliceerd") and (f := _v3_bronfout(k, m)):
        return f
    # Media-audit 8821: uit productie naar correctie, en goedkeuren, pas zonder open werk (testuitwerking, opdracht, vraag).
    if (nieuw == "in correctie" and m.get("status") == "in productie") or nieuw == "goedgekeurd":
        if (f := _v3_open_werk(naam, m)):
            return f
        if nieuw == "in correctie" and not _v3_uiting_info(naam).get("bestaat"):
            return "er is nog geen uitwerking om te corrigeren"
    if nieuw == "goedgekeurd":
        info = _v3_uiting_info(naam)
        if not info["goedgekeurd"]:
            return "keur eerst de actuele versie goed via /uiting"
        if info["versie"] is None:
            return "de actuele /uiting-versie ontbreekt"
    if naam == 'social-nl' and _SOCIAL_CONTEXT.get() and nieuw in ('gepland', 'gepubliceerd'):
        u, _, _ = _v3_uiting(naam)
        if not u or (m.get('akkoord') or {}).get('sha') != uiting_sha(u['blokken']) or claimcheck_fout(u):
            return 'dit submedium vereist akkoord op de actuele inhoud'
    if nieuw == "gepland" and not m.get("goedgekeurde_versie"):
        return "plannen vereist een goedgekeurde actuele /uiting-versie"
    if nieuw == "gepubliceerd":
        akkoord = m.get("publicatieakkoord") or {}
        if not akkoord:
            return "publiceren vereist een afzonderlijk publicatieakkoord"
        if akkoord.get("versie") != m.get("goedgekeurde_versie"):
            return "het publicatieakkoord hoort niet bij de goedgekeurde actuele versie"
    return None


def _v3_zet_status(k: dict, naam: str, nieuw: str) -> str | None:
    m = k.get("media", {}).get(naam)
    if not m:
        return "onbekend medium"
    oud = m.get("status")
    if nieuw not in BOARD_V3_STATUSSEN:
        return "onbekende status"
    herstart = nieuw == 'in productie' and _v3_nieuwsbrief_herstart(naam, m)
    if nieuw not in BOARD_V3_OVERGANGEN.get(oud, set()) and not herstart:
        return f"overgang van ‘{oud}’ naar ‘{nieuw}’ is niet toegestaan; geen poort mag worden overgeslagen"
    if herstart and (f := _v3_open_werk(naam, m)):
        return f
    if (f := _v3_overgangsfout(k, naam, nieuw)):
        return f
    if oud == "gepauzeerd" and nieuw != m.get("hervat_status"):
        return "dit medium kan alleen hervatten bij de status van vóór de pauze"
    hervatten = oud == "gepauzeerd"
    if hervatten and m.get("verouderd"):
        return "hervatten geblokkeerd: het bronartikel is gewijzigd; beoordeel eerst de actuele bron"
    if (nieuw == "gekozen" or (hervatten and nieuw not in ("voorgesteld", "afgewezen"))) and (f := _v3_mag_starten(k, naam)):
        return ("hervatten geblokkeerd: " if hervatten else "") + f
    if nieuw == "in productie" and not m.get("briefing", {}).get("akkoord"):
        return "uitwerken kan pas na Briefing akkoord"
    if nieuw == "in productie" and (f := _v3_bronfout(k, m)):
        return f
    versieopdracht = None
    if oud in ("goedgekeurd", "gepland", "gepubliceerd") and nieuw == "in correctie":
        gebruikt = set(m.get("gebruikte_versieopdrachten") or [])
        kandidaten = _v3_versieopdrachten(naam) + _v3_instructieopdrachten(k, naam)
        versieopdracht = next((x for x in kandidaten if x not in gebruikt), None)
        if not versieopdracht:
            return "een nieuwe versie kan alleen na een nieuwe Richards opdracht of zijn akkoord op een antwoord; ongevraagde varianten zijn niet toegestaan"
    if nieuw == "gepauzeerd":
        m["hervat_status"] = oud
    if versieopdracht:
        m.setdefault("gebruikte_versieopdrachten", []).append(versieopdracht)
    m["status"], m["status_sinds"] = nieuw, _nu()
    if nieuw in ("voorgesteld", "afgewezen"):
        m["gekozen"] = False
    elif nieuw != "gepauzeerd":
        m["gekozen"] = True
    m.update(_v3_afleiding(m))
    return None


def _v3_log(k: dict, wat: str, medium=None, **extra):
    if wat in ("advies overgenomen", "advies afgewezen", "medium weggeklikt", "opnieuw voorgesteld"):
        from advisor175 import besluit
        extra.update(besluit(k, medium, wat, _nu()))
    k.setdefault("logboek", []).append({"tijd": _nu(), "wat": wat, "medium": medium, **extra})


def _v3_later_vastleggen(k: dict, m: dict, sha: str, regels: list) -> None:
    """Eis 8 (Astra r11): een latere bronwijziging van een al verouderd medium, één keer per bron-sha vastgelegd en gelogd."""
    later = m.setdefault("verschilregels_later", [])
    if not sha or not regels or sha == m.get("bron_sha") or sha in [x.get("bron_sha") for x in later]:
        return
    later.append({"tijd": _nu(), "bron_sha": sha, "regels": regels})
    _v3_log(k, "latere bronwijziging vastgelegd", m.get("id", ""), bron_sha=sha)


def _v3_bewaar_waarden(k: dict, m: dict, reden: str, *velden) -> None:
    """Bewaar vóór wissen onafhankelijke snapshots; historie en logboek groeien alleen."""
    waarden = {v: copy.deepcopy(m[v]) for v in velden if v in m and m[v] not in (None, "", [], {})}
    if not waarden:
        return
    regel = {"tijd": _nu(), "wat": reden, "oude_waarden": waarden}
    m.setdefault("historie", []).append(copy.deepcopy(regel))
    _v3_log(k, reden, m.get("id", "artikel"), oude_waarden=waarden)


# Fix 11d: alle acties die `_v3_actie` kent; GET /keten geeft ze als `acties_beschikbaar`, zodat de UI een niet-bestaande actie verbergt.
BOARD_V3_ACTIES = ("tekstvoorstel", "tekst_akkoord", "volgorde_instellen", "artikel_akkoord", "artikel_gewijzigd", "adviseer", "herbeoordeel_bron", "heropen_na_bronwijziging",
                   "medium_weg", "medium_terug", "terug_naar_correctie", "briefing_bijwerken", "kies", "open_briefing",
                   "briefing_akkoord", "start_productie", "naar_correctie", "goedkeuren", "plan", "publicatieakkoord",
                   "publiceer", "wijs_af", "opnieuw_voorstellen", "pauzeer", "hervat", "mislukt", "zet_status",
                   "instructie_toevoegen", "vraag_advies")
BOARD_V3_VEROUDERD_FOUT = ("verouderd: het bronartikel is gewijzigd na goedkeuring; plannen en publiceren zijn geblokkeerd tot de bron "
                           "opnieuw is beoordeeld (heropen_na_bronwijziging, een nieuwe versie via /uiting, daarna herbeoordeel_bron)")


def _v3_actie(k: dict, b: dict, taak_maken=nieuwe_taak, taken_maken=None) -> tuple[int, dict]:
    from posttekst176 import actie as postactie
    resultaat = postactie(k, b, HIER)
    if resultaat is not None:
        return resultaat
    if _SOCIAL_CONTEXT.get() and b.get('medium') == 'social-nl':
        return _v3_actie_medium(k, b, taak_maken, taken_maken)
    scoped = ('tekstvoorstel', 'tekst_akkoord', 'volgorde_instellen', 'briefing_akkoord', 'start_productie', 'naar_correctie', 'goedkeuren', 'plan',
              'publicatieakkoord', 'publiceer', 'terug_naar_correctie', 'heropen_na_bronwijziging')
    if b.get('submedium') and b.get('actie') in ('adviseer', 'vraag_advies', 'briefing_bijwerken'):
        scoped += ('adviseer', 'vraag_advies', 'briefing_bijwerken')
    if b.get('medium') != 'social-nl' or b.get('actie') not in scoped:
        return _v3_actie_medium(k, b, taak_maken, taken_maken)
    parent = k.get('media', {}).get('social-nl')
    if not parent:
        return 400, {'fout': 'onbekend medium'}
    sid = b.get('submedium')
    try:
        projected = _social_project(parent, sid)
    except (ValueError, TypeError) as exc:
        return 400, {'fout': str(exc)}
    token = _SOCIAL_CONTEXT.set(sid)
    if b.get('actie') in ('plan', 'publicatieakkoord', 'publiceer') and projected.get('akkoord'):
        u, _, _ = _v3_uiting('social-nl')
        if not u or projected['akkoord'].get('sha') != uiting_sha(u['blokken']) or claimcheck_fout(u):
            _SOCIAL_CONTEXT.reset(token)
            return 409, {'fout': 'dit submedium is gewijzigd; keur de actuele inhoud opnieuw goed'}
    k['media']['social-nl'] = projected
    log_start = len(k.get('logboek', []))
    def maker(body):
        body = copy.deepcopy(body)
        body.setdefault('data', {})['submedium_id'] = sid
        body['sleutel'] = str(body.get('sleutel', 'social')) + '-' + sid
        return taak_maken(body)
    try:
        code, answer = _v3_actie_medium(k, b, maker, taken_maken)
        if code == 200:
            if b['actie'] == 'goedkeuren':
                u, _, _ = _v3_uiting('social-nl')
                projected['akkoord'] = {'tijd': _nu(), 'versie': projected['versie'], 'sha': uiting_sha(u['blokken'])}
            if b['actie'] == 'plan':
                projected['kanaal'] = b.get('kanaal')
            state = parent['submedia'][sid]
            if b['actie'] in ('vraag_advies', 'briefing_bijwerken'):
                state['briefing_eigen'] = True
            state.update({key: copy.deepcopy(value) for key, value in projected.items()
                          if key in ('status', 'status_sinds', 'versie', 'akkoord', 'planning', 'publicatieakkoord',
                                     'briefing', 'opdrachten', 'goedgekeurde_versie', 'kanaal', 'testuitwerking',
                                     'tekstvoorstel', 'tekstakkoord', 'tekstvolgorde', 'teksthistorie', 'creative', 'creativehistorie', 'label', 'deadline', 'gebruikte_versieopdrachten', 'historie', 'publicatiemarkering', 'instructies')})
            for entry in k.get('logboek', [])[log_start:]:
                if entry.get('medium') == 'social-nl' and 'submedium' not in entry:
                    entry['submedium'] = sid
        return code, answer
    finally:
        k['media']['social-nl'] = parent
        _SOCIAL_CONTEXT.reset(token)


def _v3_actie_medium(k: dict, b: dict, taak_maken=nieuwe_taak, taken_maken=None) -> tuple[int, dict]:
    actie, naam = str(b.get("actie") or ""), str(b.get("medium") or "")
    m = k.get("media", {}).get(naam)
    from tekstpoort import ACTIES, actie as tekstactie, fout as tekstfout
    if m and actie in ACTIES:
        return tekstactie(m, b, naam)
    if m and actie in ('start_productie', 'goedkeuren', 'plan', 'publicatieakkoord', 'publiceer'):
        if fout := tekstfout(m):
            return 409, {"fout": fout}
    if m and actie in ('goedkeuren', 'plan', 'publicatieakkoord', 'publiceer'):
        if naam in ('social-nl', 'infographic-nl', 'keynote-nl', 'ebook-nl', 'video-nl'):
            from vormpoort import vereis_bewijs, kies
            huidige_uiting, _, leesfout = _v3_uiting(naam)
            try:
                if leesfout or not huidige_uiting:
                    raise ValueError('Je makerexport ontbreekt. Maak en controleer je export eerst.')
                vereis_bewijs(huidige_uiting, plan=kies(m['soort'], m['briefing']))
            except (ValueError, OSError) as exc:
                return 409, {'fout': str(exc)}
        creative = m.get('creative') or {}
        akkoord = m.get('tekstakkoord') or {}
        if (creative.get('staat') in ('vervallen', 'nieuwe render en controle nodig') or
                creative.get('tekst_sha') != akkoord.get('sha') or
                creative.get('tekstversie') != akkoord.get('versie')):
            return 409, {'fout': 'Laat je creative opnieuw maken of renderen en controleer de actuele tekst voordat je verdergaat.'}
    if m and actie == 'start_productie':
        oorspronkelijke_maker = taak_maken
        def taak_maken(body):
            body = copy.deepcopy(body)
            body.setdefault('data', {})['tekst_ref'] = copy.deepcopy(m['tekstakkoord'])
            for veld in ('vormkeuze', 'format_id', 'vorm_catalogus_sha256', 'eigen_instructie', 'beeld_ref'):
                if veld in m.get('briefing', {}):
                    body['data'][veld] = copy.deepcopy(m['briefing'][veld])
            body['data']['tekst_bewerkbaar'] = True
            return oorspronkelijke_maker(body)
    if actie in ("briefing_akkoord", "start_productie") and m:
        from vormkeuze import conflict
        if fout := conflict(m["soort"], m.get("briefing", {})):
            return 409, {"fout": fout}
    if actie in ("adviseer", "kies", "open_briefing", "briefing_akkoord", "start_productie") or (
            actie == "hervat" and m and m.get("hervat_status") not in ("voorgesteld", "afgewezen")):
        # De afgeleide nieuwsbriefstatus is pas een poort ná een actueel artikelakkoord.
        artikel = k.get("artikel") or {}
        if artikel.get("verouderd") or not artikel.get("goedgekeurd"):
            return 409, {"fout": "eerst moet het actuele artikel zijn goedgekeurd; het artikelakkoord ontbreekt of is verouderd"}
        if fout := _v3_bronfout(k):
            return 409, {"fout": fout}
    if actie == "artikel_akkoord":
        bron = _v3_artikelbron(); versie = int(b.get("versie") or 0)
        if not bron.get("akkoord_bestaat"):
            return 409, {"fout": "in de werkplekstand staat geen bestaand artikelakkoord"}
        if versie != bron["versie"]:
            return 409, {"fout": f"eis exact de goedgekeurde artikelversie v{bron['versie']}; v{versie or '?'} is niet akkoord"}
        if bron["goedkeuring"].get("versie") != versie:
            return 409, {"fout": f"in de werkplekstand ontbreekt Richards artikelakkoord voor de actuele versie v{versie}"}
        if not bron.get("goedkeuring_sha") or bron["goedkeuring_sha"] != bron["sha"]:
            return 409, {"fout": "de actuele brontekst heeft niet de bronhash van de goedgekeurde artikelversie; keur het artikel opnieuw goed"}
        # Ook de afgeleide velden uit de seed bijwerken (akkoord_bestaat/goedkeuring_sha bleven anders op de beginstand staan).
        k["artikel"].update({"akkoord_bestaat": True, "goedkeuring_sha": bron["goedkeuring_sha"]})
        k["artikel"].update({"versie": versie, "sha": bron["sha"], "goedgekeurd": True, "goedkeuring": bron["goedkeuring"],
                             "verouderd": False})
        _v3_bewaar_waarden(k, k["artikel"], "artikel akkoord", "actuele_sha", "actuele_bron")
        k["artikel"].pop("actuele_sha", None); k["artikel"].pop("actuele_bron", None)
        for x in k.get("media", {}).values():
            if x.get("status") in ("voorgesteld", "afgewezen"):
                x["bronversie"], x["bron_sha"] = versie, bron["sha"]
        k["artikel_tekst"] = bron["tekst"]; _v3_log(k, "artikel akkoord", versie=versie); return 200, {}
    if actie == "artikel_gewijzigd":
        tekst = str(b.get("inhoud") or "");
        if not tekst.strip(): return 400, {"fout": "de nieuwe artikelinhoud ontbreekt"}
        oud = str(k.get("artikel_tekst") or ""); regels = list(difflib.unified_diff(oud.splitlines(), tekst.splitlines(), lineterm=""))[:40]
        k["artikel_tekst"] = tekst; k["artikel"]["versie"] = int(b.get("versie") or int(k["artikel"].get("versie") or 0) + 1)
        k["artikel"]["sha"] = hashlib.sha256(tekst.encode()).hexdigest()[:16]
        for x in k["media"].values():
            if x["status"] not in ("voorgesteld", "afgewezen"):
                if not x.get("verouderd"):
                    x["bronwijziging_basisversie"] = _v3_uiting_info(x.get("id") or "").get("versie") or 0
                if x.get("verschilregels") != regels:  # eis 8 (Astra r9): oude verschilregels altijd bewaren vóór vervangen
                    _v3_bewaar_waarden(k, x, "artikel gewijzigd", "verschilregels")
                x["verouderd"], x["verschilregels"] = True, regels
        _v3_log(k, "artikel gewijzigd", versie=k["artikel"]["versie"]); return 200, {}
    if actie == "adviseer":
        if naam and not m:
            return 400, {'fout': 'onbekend medium'}
        nb = k.get("media", {}).get("nieuwsbrief-nl", {})
        if nb.get("status") not in ("goedgekeurd", "gepland", "gepubliceerd"):
            return 409, {"fout": "de advisor start pas na goedkeuring van de NL-nieuwsbrief"}
        from advisor175 import adviezen, ronde, status
        ctx = _v3_adviescontext(k)
        r = ronde(k, 'media', ctx, adviezen(k, ctx, naam or None), _nu(), m)
        k["adviezen"], k["advisor_gedaan"] = copy.deepcopy(r['adviezen']), True
        status(k, ctx)
        _v3_log(k, "advisor uitgevoerd", ronde_id=r['id'], bron=r['bron'])
        return 200, {"adviezen": k["adviezen"], "ronde_id": r['id']}
    if actie == "instructie_toevoegen":
        if naam != "alle" and not m:
            return 400, {"fout": "onbekend medium"}
        doelen = list(k.get("media", {}).items()) if naam == "alle" else [(naam, m)]
        statussen = {}
        for n, x in doelen:
            if _v3_is_nl_nieuwsbrief(n):
                statussen[n] = "opdracht volgende versie"
            elif not x.get("briefing", {}).get("akkoord"):
                statussen[n] = "in briefing"
            else:
                # Na claimen heeft de maker al een snapshot: dan hoort de instructie bij de volgende versie.
                geclaimd = any((t.get("data") or {}).get("uiting") == n and
                              (t.get("data") or {}).get("wat") == "testuitwerking" and "in bewerking" in (t.get("tijden") or {})
                              for t in taken().values())
                # Een vervolgopdracht alleen waar de claimpoort hem ook toelaat (_v3_taak_schrijffout): vanaf productie.
                # Vóór productie is een bestaand concept van vóór de keten alleen-lezen; de instructie gaat mee met start_productie.
                na_productie = x.get("status") in ("in productie", "in correctie", "goedgekeurd", "gepland", "gepubliceerd")
                statussen[n] = ("opdracht volgende versie" if na_productie and (_v3_uiting_info(n).get("bestaat") or geclaimd)
                                else "voor eerste uitwerking")
        status = next(s for s in ("in briefing", "voor eerste uitwerking", "opdracht volgende versie") if s in statussen.values())
        instructie, fout = _v3_instructie_uit_body(b, status)
        if fout:
            return 400, {"fout": fout}
        if naam == "alle":
            instructie["status_per_medium"] = statussen
        taak_bodies = []
        for doelnaam, doelmedium in doelen:
            if statussen[doelnaam] != "opdracht volgende versie":
                continue
            _, plek = BOARD_V3_MEDIA[doelnaam]
            taak_bodies.append({"soort": "opmerking", "plek": plek, "tekst": instructie["tekst"],
                                "sleutel": f"instr-{instructie['id'][11:]}-{doelnaam}",
                                "data": {"uiting": doelnaam, "onderdeel": {"uiting": True}, "soort": "opdracht",
                                         "instructie_id": instructie["id"], "voorbeeld_url": instructie["voorbeeld_url"],
                                         "upload": instructie["upload"], "keten_rev": int(k.get("rev") or 0) + 1,
                                         "keten_log": "instructie toegevoegd"}})
        # Social instructions reach each already active maker, with an explicit form.
        social = k.get('media', {}).get('social-nl') if naam in ('alle', 'social-nl') else None
        if social and social.get('submedia'):
            taak_bodies = [t for t in taak_bodies if t['data']['uiting'] != 'social-nl']
            instructie['status_per_submedium'] = {}
            for sid, state in social['submedia'].items():
                local = _social_project(social, sid)
                token = _SOCIAL_CONTEXT.set(sid)
                try:
                    exists = _v3_uiting_info('social-nl')['bestaat']
                finally:
                    _SOCIAL_CONTEXT.reset(token)
                claimed = any((t.get('data') or {}).get('submedium_id') == sid and
                              (t.get('data') or {}).get('uiting') == 'social-nl' and
                              'in bewerking' in (t.get('tijden') or {}) for t in taken().values())
                active = local['status'] in ('in productie', 'in correctie', 'goedgekeurd', 'gepland', 'gepubliceerd')
                vervolg = active and (exists or claimed)
                instructie['status_per_submedium'][sid] = 'opdracht volgende versie' if vervolg else 'in briefing'
                if vervolg:
                    taak_bodies.append({'soort': 'opmerking', 'plek': BOARD_V3_MEDIA['social-nl'][1],
                        'tekst': instructie['tekst'], 'sleutel': 'instr-' + instructie['id'][11:] + '-' + sid,
                        'data': {'uiting': 'social-nl', 'submedium_id': sid, 'soort': 'opdracht',
                                 'instructie_id': instructie['id'], 'voorbeeld_url': instructie['voorbeeld_url'],
                                 'upload': instructie['upload'], 'keten_rev': int(k.get('rev') or 0) + 1}})
        # Fix 14d: de hele groep is zuiver gevalideerd voordat de eerste taak kan worden geschreven.
        for taak_body in taak_bodies:
            if fout := _nieuwe_taak_fout(taak_body):
                return 400, {"fout": fout}
        if taken_maken is not None:
            gemaakte_taken = taken_maken(taak_bodies)
            if isinstance(gemaakte_taken, dict):
                return 400, {"fout": gemaakte_taken["fout"]}
        else:
            gemaakte_taken = []
            for taak_body in taak_bodies:
                taak = taak_maken(taak_body)
                if taak.get("fout"):
                    return 400, {"fout": taak["fout"]}
                gemaakte_taken.append(taak)
        taken_bij_medium = {body['data']['uiting']: taak for body, taak in zip(taak_bodies, gemaakte_taken)
                            if not body['data'].get('submedium_id')}
        for body, taak in zip(taak_bodies, gemaakte_taken):
            if sid := body['data'].get('submedium_id'):
                social['submedia'][sid].setdefault('opdrachten', []).append(
                    {'taak': taak['id'], 'status': taak['status'], 'instructie': instructie['id']})

        if naam == "alle":
            k.setdefault("instructie_alle", []).append(instructie)
        else:
            m.setdefault("instructies", []).append(instructie)
        for doelnaam, doelmedium in doelen:
            if doelnaam in taken_bij_medium:
                taak = taken_bij_medium[doelnaam]
                doelmedium.setdefault("opdrachten", []).append({"taak": taak["id"], "status": taak["status"],
                                                                 "instructie": instructie["id"]})
            doelmedium.setdefault("briefing", {})["effectieve_instructie"] = _v3_effectieve_instructie(k, doelmedium)
        _v3_log(k, "instructie toegevoegd", None if naam == "alle" else naam, instructie=instructie["id"], status=status)
        return 200, {"instructie": instructie}
    if not m:
        return 400, {"fout": "onbekend medium"}
    if m.get("verouderd") and (actie in ("plan", "publicatieakkoord", "publiceer") or
                               (actie == "zet_status" and str(b.get("status") or "") in ("gepland", "gepubliceerd"))):
        return 409, {"fout": BOARD_V3_VEROUDERD_FOUT}  # fix 11b: harde weigering, geen waarschuwing
    if actie == "terug_naar_correctie":  # fix 14b: alleen samen met Richards concrete vervolgopdracht
        if m.get("status") != "goedgekeurd":
            return 409, {"fout": "terug naar correctie kan alleen vanuit goedgekeurd"}
        opdracht = str(b.get("opdracht") or "").strip()
        if not opdracht:
            return 409, {"fout": "terug naar correctie vereist een korte vervolgopdracht van Richard in het veld opdracht"}
        instructie, fout = _v3_instructie_uit_body({"tekst": opdracht}, "opdracht volgende versie")
        if fout:
            return 400, {"fout": fout}
        _, plek = BOARD_V3_MEDIA[naam]
        taak_body = {"soort": "opmerking", "plek": plek, "tekst": opdracht,
                     "sleutel": f"instr-{instructie['id'][11:]}-{naam}",
                     "data": {"uiting": naam, "onderdeel": {"uiting": True}, "soort": "opdracht",
                              "instructie_id": instructie["id"], "voorbeeld_url": None, "upload": None,
                              "keten_rev": int(k.get("rev") or 0) + 1, "keten_log": "terug naar correctie"}}
        if naam == 'social-nl' and _SOCIAL_CONTEXT.get():
            taak_body['data']['submedium_id'] = _SOCIAL_CONTEXT.get()
        if fout := _nieuwe_taak_fout(taak_body):
            return 400, {"fout": fout}
        taak = taak_maken(taak_body)
        if taak.get("fout"):
            return 400, {"fout": taak["fout"]}
        m.setdefault("instructies", []).append(instructie)
        m.setdefault("opdrachten", []).append({"taak": taak["id"], "status": taak["status"],
                                                 "instructie": instructie["id"]})
        m.setdefault("gebruikte_versieopdrachten", []).append(f"instructie:{instructie['id']}")
        m["status"], m["status_sinds"] = "in correctie", _nu()
        m.update(_v3_afleiding(m))
        _v3_log(k, "terug naar correctie", naam, vanuit="goedgekeurd", versie=m.get("goedgekeurde_versie"),
                opdracht=instructie["id"], taak=taak["id"]); return 200, {"instructie": instructie}
    if actie == "vraag_advies":
        from advisor175 import ronde
        r = ronde(k, 'vragen', _v3_adviescontext(k), _v3_adviesvragen(k, m), _nu(), m)
        m.setdefault("briefing", {})["advisorvragen"] = copy.deepcopy(r['vragen'])
        m['briefing']['adviesronde_id'] = r['id']
        _v3_log(k, "adviesvragen gemaakt", naam, aantal=len(r['vragen']), ronde_id=r['id'], bron=r['bron'])
        return 200, {"advisorvragen": m["briefing"]["advisorvragen"], "ronde_id": r['id']}
    if actie == "herbeoordeel_bron":
        if (f := _v3_bronfout(k)):
            return 409, {"fout": f}
        info = _v3_uiting_info(naam)
        basisversie = int(m["bronwijziging_basisversie"] if "bronwijziging_basisversie" in m else (info.get("versie") or 0))
        if not m.get("verouderd") or not info.get("goedgekeurd") or int(info.get("versie") or 0) <= basisversie:
            return 409, {"fout": (f"de gewijzigde bron vereist een werkelijk nieuwe versie na v{basisversie}, "
                                   "die Richard daarna opnieuw via /uiting heeft goedgekeurd")}
        bron = _v3_artikelbron()
        _v3_bewaar_waarden(k, m, "bron herbeoordeeld", "verschilregels", "bronwijziging_basisversie")
        m["bronversie"], m["bron_sha"] = bron["versie"], bron["sha"]
        m["verouderd"], m["verschilregels"] = False, []
        m.pop("bronwijziging_basisversie", None)
        _v3_log(k, "bron herbeoordeeld", naam, bronversie=bron["versie"], bron_sha=bron["sha"])
        return 200, {}
    if actie == "heropen_na_bronwijziging":
        if not m.get("verouderd"):
            return 409, {"fout": "de correctieronde kan alleen heropenen nadat de bronwijziging deze uiting verouderd heeft gemaakt"}
        if m.get("status") not in ("goedgekeurd", "gepland", "gepubliceerd"):
            return 409, {"fout": "heropenen na bronwijziging kan alleen vanuit goedgekeurd, gepland of gepubliceerd"}
        if (f := _v3_bronfout(k)):
            return 409, {"fout": f}
        oude_status = m["status"]
        _v3_bewaar_waarden(k, m, "correctieronde heropend na bronwijziging", "planning", "publicatieakkoord")
        m["status"], m["status_sinds"] = "in correctie", _nu()
        m["planning"], m["publicatieakkoord"] = None, None
        m.update(_v3_afleiding(m))
        _v3_log(k, "correctieronde heropend na bronwijziging", naam, vanuit=oude_status,
                bronversie=k.get("artikel", {}).get("versie"), bron_sha=k.get("artikel", {}).get("sha"))
        return 200, {}
    if actie == "medium_weg":  # fix 10: alleen verbergen; status, briefing en alle velden blijven bewaard
        if m.get("weggeklikt"):
            return 409, {"fout": "dit medium is al weggeklikt; zet het terug met medium_terug"}
        m["weggeklikt"] = {"tijd": _nu(), "door": "Richard"}
        _v3_log(k, "medium weggeklikt", naam, status=m.get("status"), telt_als="advies afgewezen"); return 200, {}
    if actie == "medium_terug":
        if not m.get("weggeklikt"):
            return 409, {"fout": "dit medium is niet weggeklikt"}
        _v3_bewaar_waarden(k, m, "medium teruggezet", "weggeklikt")
        m.setdefault("weggeklikt_historie", []).append(dict(m["weggeklikt"], teruggezet=_nu()))
        m["weggeklikt"] = None
        _v3_log(k, "medium teruggezet", naam, status=m.get("status")); return 200, {}
    if actie == "opnieuw_voorstellen":
        if m.get("status") != "afgewezen":
            return 409, {"fout": "opnieuw voorstellen kan alleen vanuit afgewezen"}
        # Fix 15: dit corrigeert alleen de afwijzing. Briefing, instructies en de lege keuze-/akkoordpoorten blijven exact staan.
        m["status"], m["status_sinds"] = "voorgesteld", _nu()
        m.update(_v3_afleiding(m))
        _v3_log(k, "opnieuw voorgesteld", naam)
        return 200, {}
    if actie == "briefing_bijwerken":
        if m["status"] != "briefing open": return 409, {"fout": "de briefing kan alleen worden gewijzigd als zij open is"}
        from vormkeuze import valideer, sleutel, standaard
        if "format_id" in b and (not isinstance(b["format_id"], str) or len(b["format_id"]) > 120):
            return 400, {"fout": "Je formatverwijzing is niet geldig."}
        if "submedium" in b and b["submedium"] != m["briefing"].get("submedium") and "vormkeuze" not in b:
            sub = b["submedium"]
            b["vormkeuze"] = copy.deepcopy(k.get("vormstandaarden", {}).get(sleutel(m["soort"], sub), standaard(m["soort"], sub)))
        if "vormkeuze" in b and (fout := valideer(b["vormkeuze"])):
            return 400, {"fout": fout}
        if "vorm_standaard" in b and not isinstance(b["vorm_standaard"], bool):
            return 400, {"fout": "Kies of je deze vorm als standaard wilt bewaren."}
        if 'advisorvragen' in b:
            from advisor175 import valideer_antwoorden
            if fout := valideer_antwoorden(m, b['advisorvragen']):
                return 409, {'fout': fout}
            from advisor175 import status as advies_status
            advies_status(k, _v3_adviescontext(k))
            if any(k['adviesronde_status'].get(q.get('ronde_id'), {'verouderd': True})['verouderd']
                   for q in b['advisorvragen'] if isinstance(q, dict)):
                return 409, {'fout': 'Deze vragen horen bij een eerdere bron; vraag opnieuw advies.'}
        velden = ("vormkeuze", "format_id", "submedium", "doel", "doelgroep", "kernboodschap", "formaat", "lengte", "stijl", "deadline", "verplicht", "uitsluiten",
                  "uploads", "voorbeeld_urls", "voorbeelden", "advisorvragen", "ai_voorstel", "eigen_instructie")
        if any(veld in b and b[veld] in (None, "", [], {}) and m["briefing"].get(veld) not in (None, "", [], {}) for veld in velden):
            _v3_bewaar_waarden(k, m, "briefing gewijzigd", "briefing")
        if b.get("deadline", m["briefing"].get("deadline")) in (None, "", [], {}):
            _v3_bewaar_waarden(k, m, "briefing gewijzigd", "deadline")
        if 'advisorvragen' in b:
            from advisor175 import bewaar_antwoorden
            bewaar_antwoorden(k, m, b['advisorvragen'], _nu())
        for veld in velden:
            if veld in b and veld != 'advisorvragen': m["briefing"][veld] = copy.deepcopy(b[veld])
        if "vormkeuze" in b:
            m["briefing"]["vorm_gekozen_voor"] = m["briefing"].get("submedium", "")
        if len(m["briefing"].get("advisorvragen") or []) > 3: return 400, {"fout": "de advisor mag hoogstens 3 vragen stellen"}
        if b.get("vorm_standaard"):
            k.setdefault("vormstandaarden", {})[sleutel(m["soort"], m["briefing"].get("submedium", ""))] = copy.deepcopy(m["briefing"].get("vormkeuze", []))
            _v3_log(k, "vormstandaard bewaard", naam, soort=m["soort"])
        eigen = str(m["briefing"].get("eigen_instructie") or "").strip()
        m["briefing"]["effectieve_instructie"] = _v3_effectieve_instructie(k, m)
        m["deadline"] = m["briefing"].get("deadline"); _v3_log(k, "briefing gewijzigd", naam, overrule=bool(eigen)); return 200, {}
    doel = {"kies": "gekozen", "open_briefing": "briefing open", "briefing_akkoord": "briefing akkoord",
            "start_productie": "in productie", "naar_correctie": "in correctie", "goedkeuren": "goedgekeurd", "plan": "gepland",
            "publiceer": "gepubliceerd", "wijs_af": "afgewezen", "pauzeer": "gepauzeerd", "mislukt": "mislukt"}.get(actie)
    if actie == "hervat":
        doel = m.get("hervat_status")
        if not doel or m.get("status") != "gepauzeerd": return 409, {"fout": "dit medium is niet gepauzeerd"}
    if actie == "zet_status":
        doel = str(b.get("status") or "")
        if not doel: return 400, {"fout": "zet_status mist de gewenste status"}
        # Fix 14a: een statusactie zonder de bijbehorende domeinhandeling zou taken, logregels of poorten omzeilen.
        proef = copy.deepcopy(k)
        if fout := _v3_zet_status(proef, naam, doel):
            return 409, {"fout": fout}
        bijbehorende_actie = {"gekozen": "kies", "briefing open": "open_briefing", "briefing akkoord": "briefing_akkoord",
                              "in productie": "start_productie", "in correctie": "naar_correctie", "goedgekeurd": "goedkeuren",
                              "gepland": "plan", "gepubliceerd": "publiceer", "afgewezen": "wijs_af",
                              "gepauzeerd": "pauzeer", "mislukt": "mislukt"}.get(doel, "de bijbehorende bordactie")
        return 409, {"fout": f"zet_status mag deze overgang niet uitvoeren; gebruik {bijbehorende_actie}, zodat geen poort of uitwerking wordt omzeild"}
    if actie == "publicatieakkoord":
        if m["status"] != "gepland": return 409, {"fout": "publicatieakkoord kan pas na planning"}
        m["publicatieakkoord"] = {"tijd": _nu(), "door": "Richard", "versie": m.get("goedgekeurde_versie")}
        _v3_log(k, "publicatieakkoord", naam, versie=m.get("goedgekeurde_versie")); return 200, {}
    if not doel:
        return 400, {"fout": "onbekende actie"}
    if actie == "start_productie" and naam == "social-nl":
        import export_social
        catalog = {"submedia": list(export_social.submedia_specs().values())}
        if m.get("briefing", {}).get("submedium") not in {s["id"] for s in catalog["submedia"]}:
            return 409, {"fout": "kies eerst een vorm uit social_submedia.json in de briefing (submedium)"}
    if actie == "briefing_akkoord":
        vereist = ("doel", "doelgroep", "kernboodschap", "formaat", "lengte", "stijl", "verplicht", "uitsluiten")
        leeg = [x for x in vereist if m["briefing"].get(x) in (None, "", [])]
        if leeg: return 400, {"fout": "de briefing mist: " + ", ".join(leeg)}
    if actie == "goedkeuren":
        info = _v3_uiting_info(naam)
        if not info["goedgekeurd"]: return 409, {"fout": "keur eerst de actuele versie goed via /uiting"}
        gevraagd = int(b.get("versie") or info["versie"] or 0)
        if gevraagd != info["versie"]: return 409, {"fout": "goedkeuring hoort niet bij de actuele versie"}
    if actie == "plan" and not _moment(b.get("datum")):
        return 400, {"fout": "planning vereist een geldige ISO-datum"}
    if actie == "publiceer" and not m.get("publicatieakkoord"):
        return 409, {"fout": "publiceren vereist een afzonderlijk publicatieakkoord"}
    infographic_data = None
    if actie == 'start_productie' and naam in ('infographic-nl', 'video-nl', 'ebook-nl', 'keynote-nl'):
        if naam == 'keynote-nl':
            from keynote_route import start_data as keynote_start_data
            start_data = lambda k, m: keynote_start_data(k, m, HIER / 'v5_writer.json')
        elif naam == 'ebook-nl':
            from lange_publicatie_route import start_data
        elif naam == 'video-nl':
            from video_route import start_data as video_start_data
            start_data = lambda k, m: video_start_data(k, m, HIER / 'v5_writer.json')
        else:
            from infographic_route import start_data
        try:
            infographic_data = start_data(k, m)
        except ValueError as exc:
            return 400, {'fout': str(exc)}
    if actie in ('kies', 'wijs_af') and b.get('advies_id'):
        from advisor175 import status
        status(k, _v3_adviescontext(k))
        gekozen_advies = next((a for a in k.get('adviezen', []) if a.get('medium') == naam and a.get('advies_id') == b['advies_id']), None)
        if not gekozen_advies or gekozen_advies.get('verouderd'):
            return 409, {'fout': 'Dit advies is verouderd; vraag opnieuw advies.'}
    if (f := _v3_zet_status(k, naam, doel)):
        return 409, {"fout": f}
    if actie == "kies":
        advies = next((a for a in k.get("adviezen", []) if a.get("medium") == naam and not a.get("verouderd")), None)
        _v3_log(k, "advies overgenomen" if advies else "eigen medium toegevoegd", naam)
    elif actie == "wijs_af": _v3_log(k, "advies afgewezen", naam)
    elif actie == "briefing_akkoord":
        m["briefing"].update({"akkoord": True, "herkomst": "Richard: Briefing akkoord"}); _v3_log(k, "Briefing akkoord", naam)
    elif actie == "start_productie":
        soort, plek = BOARD_V3_MEDIA[naam]
        # Fix 11a: Richard wil de media samen uitwerken; de maker krijgt alleen één gemarkeerde testuitwerking (stijl), geen volledige productie.
        taak = taak_maken({"soort": "opmerking" if plek == "NB" else "uitwerken", "plek": plek,
                            "tekst": f"Testuitwerking van {naam} volgens de goedgekeurde briefing: één gemarkeerde proef voor de stijl, "
                                     "geen volledige productie",
                            "sleutel": f"keten-{naam}-{k['rev']}", "data": infographic_data or {"uiting": naam, "wat": "testuitwerking",
                            "testuitwerking": True, "label": "testuitwerking",
                            "soort": "opdracht", "briefing": _v3_makerbriefing(k, m), "bronversie": k["artikel"]["versie"],
                            "submedium_id": m["briefing"].get("submedium"),
                            **({"artikel_ref": {"bron_sha": k["artikel"]["sha"], "versie": k["artikel"]["versie"]}}
                               if naam == "social-nl" or _v3_is_nl_nieuwsbrief(naam) else {"artikel_tekst": k.get("artikel_tekst")}),
                            "bron_sha": k["artikel"]["sha"]}})
        if taak.get("fout"): m["status"] = "briefing akkoord"; return 400, {"fout": taak["fout"]}
        if m.get("creative"):
            m.setdefault("creativehistorie", []).append(copy.deepcopy(m["creative"]))
        m["creative"] = {"staat": "in productie", "tekstversie": m["tekstakkoord"]["versie"],
                         "tekst_sha": m["tekstakkoord"]["sha"], "taak": taak["id"]}
        m["testuitwerking"], m["label"] = True, "testuitwerking"
        m.setdefault("opdrachten", []).append({"taak": taak["id"], "status": taak["status"]})
        _v3_log(k, "testuitwerking gemaakt", naam, taak=taak["id"])
    elif actie == "goedkeuren":
        info = _v3_uiting_info(naam); m["versie"] = info["versie"]; m["goedgekeurde_versie"] = info["versie"]
        _v3_log(k, "versie akkoord", naam, versie=info["versie"])
    elif actie == "plan": m["planning"] = b["datum"]; m["deadline"] = b["datum"]; _v3_log(k, "gepland", naam, datum=b["datum"])
    elif actie == "publiceer":
        m["publicatiemarkering"] = {"tijd": _nu(), "extern_verzonden": False, "wordpress": "hoogstens draft", "beehiiv": False, "linkedin": False}
        _v3_log(k, "lokaal als gepubliceerd gemarkeerd", naam)
    elif actie in ("pauzeer", "hervat", "mislukt"):
        _v3_log(k, {"pauzeer": "medium gepauzeerd", "hervat": "medium hervat", "mislukt": "productie mislukt"}[actie], naam,
                status=m["status"], hervat_status=m.get("hervat_status"))
    return 200, {}


def _v3_verwerk_actie(b: dict) -> tuple[int, dict]:
    """Verwerk één bordactie atomisch; alleen productie bezit ook het taken-slot en gebruikt de slotloze interne schrijver."""
    if _ITEMSCHRIJVER is not None and b.get('generation', _ITEMSCHRIJVER.generation) != _ITEMSCHRIJVER.generation:
        return 409, {'fout': 'De opslaggeneratie is gewijzigd; herlaad het item.'}
    maakt_taak = b.get("actie") in ("start_productie", "instructie_toevoegen", "terug_naar_correctie")
    with sloten("keten", *(("taken",) if maakt_taak else ())):
        try:
            k = _v3_laad()
        except ValueError as e:
            return 500, {"fout": str(e)}
        rev = int(k.get("rev") or 0)
        if b.get("rev") != rev:
            return 409, {"fout": "de keten is intussen elders gewijzigd", "rev": rev}
        taken_bestond = TAKEN.exists()
        taken_voor = TAKEN.read_bytes() if maakt_taak and taken_bestond else b""
        code, antwoord = _v3_actie(k, b, _nieuwe_taak_onder_slot if maakt_taak else nieuwe_taak,
                                   _nieuwe_taken_onder_slot if maakt_taak else None)
        if code != 200:
            return code, antwoord
        try:
            nieuw = _v3_bewaar(k, rev)
        except Exception:
            # Fix 14d: ook een mislukte ketenbewaring mag geen taak zonder revisie/logboek achterlaten.
            if maakt_taak:
                if taken_bestond:
                    schrijf_atomisch(TAKEN, taken_voor.decode("utf-8"))
                else:
                    with contextlib.suppress(FileNotFoundError):
                        TAKEN.unlink()
            return 500, {"fout": "de keten en bijbehorende taken konden niet samen worden bewaard"}
        return 200, dict(antwoord, rev=nieuw)


def _v3_route_medium(naam: str) -> tuple[dict | None, dict | None]:
    """Vind alleen een werkelijk opgeslagen v3-medium; zonder ketenbestand blijft het bestaande B1-contract onaangeraakt."""
    if not KETEN.exists():
        return None, None
    k, fout = _lees_json(KETEN)
    if fout or not isinstance(k, dict):
        return None, None
    return k, k.get("media", {}).get(naam)


def _v3_uiting_schrijffout(naam: str, data: dict) -> str | None:
    k, m = _v3_route_medium(naam)
    if not m:
        return None
    if m.get('posttekst_id'):
        return 'Deze uiting gebruikt een publicatiebundel; wijzig tekst via de gezamenlijke tekstpoort.'
    # A completed render cannot race past a newer text approval.
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent / 'gedeeld'))
    from maker_tekstpoort import schrijffout as tekstschrijffout
    if naam in ('infographic-nl', 'keynote-nl', 'video-nl', 'ebook-nl'):
        if reason := tekstschrijffout(data, m):
            return reason
    if _v3_is_nl_nieuwsbrief(naam):
        from tekstpoort import fout as tekstfout
        if fout := tekstfout(m):
            return fout
        # Ook de losse correctiecomponent mag geen ketenstap overslaan.
        oud, _, _ = _v3_uiting(naam)
        if isinstance(data, dict) and data.get('goedkeuringen') != (oud or {}).get('goedkeuringen'):
            if m.get('status') != 'in correctie':
                return 'Goedkeuren kan pas tijdens correctie.'
            creative, akkoord = m.get('creative') or {}, m.get('tekstakkoord') or {}
            if (creative.get('staat') in ('vervallen', 'nieuwe render en controle nodig') or
                    creative.get('tekst_sha') != akkoord.get('sha') or
                    creative.get('tekstversie') != akkoord.get('versie')):
                return 'Laat je creative bij de actuele tekst maken voordat je goedkeurt.'
            if fout := _v3_open_werk(naam, m):
                return fout
    if naam == 'social-nl' and m.get('submedia'):
        import export_social
        old, _, _ = _v3_uiting(naam)
        known = {b['id'] for sid in export_social.submedia_specs()
                 for b in export_social.select_submedium(data, sid)['blokken']}
        old_by_id = {b['id']: b for b in (old or {}).get('blokken', [])}
        for block in data.get('blokken', []):
            if block != old_by_id.get(block['id']) and block['id'] not in known:
                return 'een nieuw of gewijzigd socialblok vereist submedium_id'
            previous = old_by_id.get(block['id'], {})
            if previous.get('submedium_id') and previous['submedium_id'] != block.get('submedium_id'):
                return 'het submedium van een bestaand blok ligt vast'
        for sid in export_social.submedia_specs():
            before, after = (export_social.select_submedium(u or {}, sid) for u in (old, data))
            if all(before.get(f) == after.get(f) for f in ('blokken', 'vragen', 'correcties', 'feedback')):
                continue
            state = _social_project(m, sid)
            selected = copy.deepcopy(after)
            selected.update(copy.deepcopy(data.get('teksten_per_submedium', {}).get(sid, {})))
            if reason := tekstschrijffout(selected, state):
                return reason
            if not state.get('briefing', {}).get('akkoord') or state.get('status') not in ('in productie', 'in correctie'):
                return 'dit submedium vereist Briefing akkoord en productie of correctie: ' + sid
        return _v3_bronfout(k)
    if not m.get("briefing", {}).get("akkoord"):
        return "v3-uiting schrijven kan pas na Briefing akkoord"
    if m.get("status") not in ("in productie", "in correctie"):
        return "v3-uiting schrijven kan alleen tijdens productie of een gecontroleerde correctieronde"
    # Een verouderde uiting moet juist herschreven kunnen worden; de ketenbrede
    # artikelpoort blijft gelden en herbeoordelen/goedkeuren toetst daarna het medium.
    if (f := _v3_bronfout(k)):
        return f
    versies = [int(x.get("v") or 0) for x in (data.get("blokken") or []) if isinstance(x, dict)] if isinstance(data, dict) else []
    if m.get("goedgekeurde_versie") and max(versies or [0]) <= int(m["goedgekeurde_versie"]):
        return "na goedkeuring vereist de v3-keten een werkelijk nieuwe uitingversie"
    return None


def _v3_taak_schrijffout(b: dict, *, bij_claim: bool = False) -> str | None:
    data = b.get("data") if isinstance(b.get("data"), dict) else {}
    naam = str(data.get("uiting") or "")
    k, m = _v3_route_medium(naam)
    if not m:
        return None
    if naam == 'social-nl':
        try:
            m = _social_project(m, data.get('submedium_id'))
        except (ValueError, TypeError) as exc:
            return str(exc)

    from tekstpoort import fout as tekstfout
    if b.get('soort') != 'claimcheck':
        if fout := tekstfout(m):
            return fout
    if bij_claim and data.get('wat') in ('testuitwerking', 'eindversie'):
        if data.get('tekst_ref') != m.get('tekstakkoord'):
            return 'Je tekst is gewijzigd sinds deze opdracht. Maak een nieuwe opdracht bij je actuele tekstakkoord.'
    if not m.get("briefing", {}).get("akkoord"):
        return "een taak voor een v3-medium kan pas na Briefing akkoord"
    if not k.get("artikel", {}).get("goedgekeurd") or k["artikel"].get("verouderd"):
        return "een taak voor een v3-medium vereist een actueel artikelakkoord"
    if (f := _v3_bronfout(k, m)):
        return f
    soort = str(b.get("soort") or "")
    if naam in ('infographic-nl', 'video-nl', 'ebook-nl', 'keynote-nl') and data.get('wat') == 'eindversie':
        if m.get('status') not in ('in productie', 'in correctie'):
            return 'wacht tot de infographic-testuitwerking klaar is'
        return _nieuwe_taak_fout(b)
    if bij_claim and data.get("wat") == "testuitwerking":
        # Fix 18: uitsluitend de al door start_productie gekoppelde taak claimen.
        # Aanmaken en opnieuw in de rij zetten houden hun bestaande (strengere) contract.
        if not b.get("id") or not any(x.get("taak") == b["id"] for x in m.get("opdrachten") or []):
            return "de wachtende testuitwerking is niet meer aan dit medium gekoppeld"
        if m.get("status") != "in productie":
            return "de testuitwerking vereist status in productie; de huidige status is " + str(m.get("status"))
        plek = BOARD_V3_MEDIA[naam][1]
        if (data.get("testuitwerking") is True and data.get("bronversie") == k["artikel"]["versie"] and
                b.get("plek") == plek and soort == ("opmerking" if plek == "NB" else "uitwerken")):
            return None
        return "de wachtende testuitwerking past niet bij de actuele productieopdracht"
    if naam == 'social-nl' and soort == 'uitwerken' and b.get('plek') == BOARD_V3_MEDIA[naam][1] and data.get('wat') in {'voorstellen', 'eindversie'}:
        if m.get('status') not in {'in correctie', 'goedgekeurd', 'gepland', 'gepubliceerd'}:
            return 'wacht tot de testuitwerking klaar is'
        if fout := _nieuwe_taak_fout(b):
            return fout
        u, _, fout = _v3_uiting(naam)
        if fout or not u:
            return 'de uitwerking ontbreekt'
        if data['wat'] == 'voorstellen' and not any(block.get('id') == data.get('blok_id') and sid == data['submedium_id'] and not block.get('verwijderd') for block, sid in zip(u.get('blokken', []), social_leesindeling(u))):
            return 'de voorstelplek hoort niet bij dit submedium'
        return None
    if naam == 'social-nl' and soort == 'claimcheck' and data.get('wat') == 'claimcheck' and b.get('plek') == BOARD_V3_MEDIA[naam][1]:
        return None
    correctieopdracht = (soort == "opmerking" and data.get("soort") in ("opdracht", "vraag") and not data.get("wat") and
                          (m.get("status") in ("in correctie", "goedgekeurd", "gepland", "gepubliceerd") or
                           (bij_claim and data.get("instructie_id") and m.get("status") == "in productie")) and
                          _v3_uiting_info(naam).get("bestaat"))
    if correctieopdracht:
        return None
    return ("maak de v3-productietaak uitsluitend met de bordactie start_productie, of maak na productie een toegestane "
            "correctieopdracht; opmerking, nieuw-voorstel en variant mogen de taakpoort niet omzeilen")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # stil; de log staat in werkplek-media/log.jsonl
        pass

    def _stuur(self, code: int, data: bytes, soort: str = "application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", soort)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        try:
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # Herladen sluit soms een lopend pollantwoord af. Alleen het
            # transport is geannuleerd; voer de requestactie niet opnieuw uit.
            self.close_connection = True

    def _stuur_bestand(self, doel: Path, soort: str, bijlage: bool):
        """Een eindbestand: heel (200) of één bereik (206), 416 buiten het bestand; in stukken, nooit alles in het geheugen."""
        maat = doel.stat().st_size
        b = bereik(self.headers.get("Range"), maat)
        if b == "fout":
            self.send_response(416)
            for k_, v_ in (("Content-Range", f"bytes */{maat}"), ("Content-Length", "0"), ("Cache-Control", "no-store")):
                self.send_header(k_, v_)
            self.end_headers()
            return None
        a, z = b if b else (0, maat - 1)
        self.send_response(206 if b else 200)
        kop = [("Content-Type", soort), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", "sandbox"),
               ("Accept-Ranges", "bytes"), ("Content-Length", str(max(0, z - a + 1)))]
        if b:
            kop.append(("Content-Range", f"bytes {a}-{z}/{maat}"))
        if bijlage:
            kop.append(("Content-Disposition", 'attachment; filename="' + re.sub(r"[^A-Za-z0-9._-]", "_", doel.name) + '"'))
        for k_, v_ in kop:
            self.send_header(k_, v_)
        self.end_headers()
        with doel.open("rb") as fh:
            fh.seek(a)
            rest = z - a + 1
            while rest > 0:
                stuk = fh.read(min(rest, 1 << 16))
                if not stuk:
                    break
                try:
                    self.wfile.write(stuk)
                except (BrokenPipeError, ConnectionResetError):  # <video> breekt een verbinding vaak af bij spoelen
                    return None
                rest -= len(stuk)
        return None

    def _json(self, code: int, obj):
        self._stuur(code, json.dumps(obj, ensure_ascii=False).encode())

    def do_GET(self):
        import export_social as social_export
        if self.path.startswith("/social/download?"):
            return social_export.handle_get(self, sys.modules[__name__])
        pad = self.path.split("?")[0].split("#")[0]
        if pad == "/sessie":  # OW-106281: een open pagina vernieuwt zelf haar sessie (alleen eigen origin kan het antwoord lezen)
            return self._json(200, {"sessie": nieuwe_sessie()})
        if pad == "/mogelijkheden":  # TOEZICHT 24-11: de pagina vraagt bij het laden wat deze server kan (een oude server kent deze route niet)
            return self._json(200, {"statzoek": "snel"})
        if pad in PAGINAS:  # de stand van Richard en een nieuw sessietoken meesturen
            sessie = nieuwe_sessie()
            inj = (f"window.__SESSIE = {json.dumps(sessie)}; window.__STAND = {js_waarde(STAND, {})}; "
                   f"window.__VOORSTEL = {js_waarde(HIER / 'werkplek-voorstellen.json', {})}; "
                   f"window.__STAT = {js_waarde(STAT_BESTAND(), [])}; "
                   f"window.__VIDEOS = {js_waarde(HIER / 'modules-richard' / 'video-voorstellen.json', [])}; window.__FOTOS = {js_waarde(HIER / 'werkplek-fotos.json', {})};")
            bestand = HIER / PAGINAS[pad]
            if not bestand.exists() and pad == "/module-werkplek.html":  # zonder v2-bestand: de oude werkplek
                bestand = HIER / "module-werkplek.html"
            if not bestand.exists():
                return self._json(404, {"fout": "niet gevonden"})
            html = bestand.read_text(encoding="utf-8").replace("<script>", f"<script>{inj}</script><script>", 1)
            if pad == "/werkboard-demo.html":
                env, _ = _lees_json(UITINGEN / 'social-nl.json')
                html = social_leesblad(html, (env or {}).get('uiting') or {})
                html = html.replace("</body>", social_export.BOARD_SCRIPT + "</body>")
            return self._stuur(200, html.encode(), "text/html; charset=utf-8")
        if pad == "/uiting":  # één uiting lezen (alleen met een geldige sessie)
            from urllib.parse import parse_qs, urlparse
            naam = (parse_qs(urlparse(self.path).query).get("naam") or [""])[0]
            with _draad:
                ok = SESSIES.get(self.headers.get("X-Werkplek-Sessie") or "", 0) >= time.time()
            if not ok:
                return self._json(403, {"fout": "geen geldige sessie; herlaad de pagina"})
            if not UITING_RE.fullmatch(naam):
                return self._json(400, {"fout": "onbekende uiting"})
            p_ = UITINGEN / f"{naam}.json"
            d_ = json.loads(p_.read_text(encoding="utf-8")) if p_.exists() else {}
            return self._json(200, {"rev": int(d_.get("rev") or 0), "uiting": d_.get("uiting")})
        if pad == "/uitingen":  # publicatieboard B1: alle uitingen met status, alleen lezen en alleen met een geldige sessie
            with _draad:
                ok = SESSIES.get(self.headers.get("X-Werkplek-Sessie") or "", 0) >= time.time()
            return self._json(200, board()) if ok else self._json(403, {"fout": "geen geldige sessie; herlaad de pagina"})
        if pad == "/keten" or pad.startswith("/keten/"):  # Board v3: heel bord of één medium, dezelfde sessiegrens als /uiting
            with _draad:
                ok = SESSIES.get(self.headers.get("X-Werkplek-Sessie") or "", 0) >= time.time()
            if not ok:
                return self._json(403, {"fout": "geen geldige sessie; herlaad de pagina"})
            try:
                with _keten_leesslot():
                    k = _v3_laad()
            except ValueError as e:
                return self._json(500, {"fout": str(e)})
            social = k.get('media', {}).get('social-nl')
            if social is not None:
                social.setdefault('submedia', {})['overig-oud'] = {
                    'status': 'concept', 'briefing': {}, 'akkoord': None,
                    'planning': None, 'publicatieakkoord': None}
            if pad == "/keten":
                return self._json(200, k)
            from urllib.parse import unquote
            naam = unquote(pad[len("/keten/"):])
            m = k.get("media", {}).get(naam)
            if naam == "longread-nl":
                m = _v3_artikelmedium(k)
            return self._json(200, {"rev": k["rev"], "medium": m}) if m else self._json(404, {"fout": "onbekend medium"})
        if pad.startswith("/proef/"):  # r2: proefmappen alleen lezend (zoals de pagina's zonder sessie); sandbox: geen eigen herkomst, dus geen /sessie of POST
            from urllib.parse import unquote
            code, inhoud, soort = proef_bestand(unquote(pad[len("/proef/"):]))
            if code != 200:
                return self._json(404, {"fout": "niet gevonden"})
            self.send_response(200)
            for k_, v_ in (("Content-Type", soort), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("Content-Security-Policy", "sandbox allow-scripts allow-downloads allow-popups"), ("Content-Length", str(len(inhoud)))):
                self.send_header(k_, v_)
            self.end_headers()
            self.wfile.write(inhoud)
            return None
        if pad.startswith("/uit/"):  # maker-api §5: eindbestanden alleen lezend; Range voor <video>, ?download=1 als bijlage
            from urllib.parse import parse_qs, unquote, urlparse
            doel = uit_bestand(unquote(pad[len("/uit/"):]))
            if doel is None:
                return self._json(404, {"fout": "niet gevonden"})
            return self._stuur_bestand(doel, UIT_TYPEN[doel.suffix.lower()], (parse_qs(urlparse(self.path).query).get("download") or [""])[0] == "1")
        if pad.startswith("/briefing/"):  # maker-api §6: alleen lezen, zonder sessie (Faceless Studio op een andere poort leest hem)
            rest = pad[len("/briefing/"):]
            j = briefing(rest[:-len(".json")]) if rest.endswith(".json") and "/" not in rest else None
            if j is None:
                return self._json(404, {"fout": "niet gevonden"})
            data = json.dumps(j, ensure_ascii=False).encode()
            self.send_response(200)
            herkomst = self.headers.get("Origin") or ""
            kop = [("Content-Type", "application/json; charset=utf-8"), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Content-Length", str(len(data)))]
            if re.fullmatch(r"http://(127\.0\.0\.1|localhost):\d{1,5}", herkomst):  # alleen lokale pagina's (de studio) mogen het antwoord lezen
                kop += [("Access-Control-Allow-Origin", herkomst), ("Vary", "Origin")]
            for k_, v_ in kop:
                self.send_header(k_, v_)
            self.end_headers()
            self.wfile.write(data)
            return None
        if pad == "/taken":  # de wachtrij voor statusbalk, log en correctiepaneel; alleen met een geldige sessie
            with _draad:
                ok = SESSIES.get(self.headers.get("X-Werkplek-Sessie") or "", 0) >= time.time()
            return self._json(200, stand_taken()) if ok else self._json(403, {"fout": "geen geldige sessie; herlaad de pagina"})
        from urllib.parse import unquote
        rel = unquote(pad.lstrip("/"))
        p = binnen(rel, GET_MAPPEN) if Path(rel).suffix.lower() in GET_TYPEN else None
        if not p:
            return self._json(404, {"fout": "niet gevonden"})
        return self._stuur(200, p.read_bytes(), GET_TYPEN[p.suffix.lower()])

    def _poort_ok(self) -> str | None:
        """Alleen de eigen pagina: Origin van deze server, JSON en een geldig sessietoken (punt 2)."""
        poort = self.server.server_address[1]
        toegestaan = (f"http://127.0.0.1:{poort}", f"http://localhost:{poort}") + ((EXTRA_ORIGIN,) if EXTRA_ORIGIN else ())
        if self.headers.get("Origin") not in toegestaan:  # exacte gelijkheid: geen voorvoegsel-, subdomein- of schematrucs
            return "verkeerde herkomst"
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return "alleen application/json"
        s = self.headers.get("X-Werkplek-Sessie") or ""
        with _draad:
            if SESSIES.get(s, 0) < time.time():
                return "geen geldige sessie; herlaad de pagina"
        return None

    def _body(self, maximum: int):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0 or n > maximum:
            return None
        return self.rfile.read(n)

    def do_POST(self):
        from itemopslag143 import OpslagFout
        try:
            with _item_transactie():
                return self._do_POST_bestaand()
        except OpslagFout as exc:
            return self._json(exc.code, {'fout': str(exc)})

    def _do_POST_bestaand(self):
        fout = self._poort_ok()
        if fout:
            return self._json(403, {"fout": fout})
        ruw = self._body(MAX_UITING_BODY if self.path == "/uiting" else MAX_STAND if self.path in ("/stand", "/keten/actie") else MAX_BODY)
        if ruw is None:
            return self._json(413, {"fout": "verzoek te groot"})
        try:
            b = json.loads(ruw or b"{}")
            assert isinstance(b, dict)
        except Exception:  # noqa: BLE001
            return self._json(400, {"fout": "geen geldig JSON-object"})
        if self.path in ("/social/export", "/social/plan"):
            import export_social as social_export
            return social_export.handle_post(self, b, sys.modules[__name__])
        if self.path == "/keten/actie":  # Board v3: revisie eerst, daarna poorten/inhoud; nooit stil overschrijven
            code, antwoord = _v3_verwerk_actie(b)
            return self._json(code, antwoord)
        if self.path == "/uiting":  # eigen opslag per uiting, met revisie (verouderd → 409)
            naam, data = str(b.get("naam") or ""), b.get("uiting")
            if not UITING_RE.fullmatch(naam):
                return self._json(400, {"fout": "onbekende uiting"})
            with sloten("uiting-" + naam, "taken"):  # §6.5: eerst de revisie, daarna pas elke inhoudscontrole, alles onder hetzelfde slot
                pad = UITINGEN / f"{naam}.json"
                oud = json.loads(pad.read_text(encoding="utf-8")) if pad.exists() else {}
                rev = int(oud.get("rev") or 0)
                if b.get("rev") != rev:
                    return self._json(409, {"fout": "deze uiting is intussen elders gewijzigd", "rev": rev})
                if f := _v3_uiting_schrijffout(naam, data):
                    return self._json(409, {"fout": f})
                f = controleer_stand(data, UIT_SRC_RE)
                if not f:
                    try:
                        json.dumps(data, ensure_ascii=False).encode("utf-8")
                    except UnicodeEncodeError:
                        f = "de tekst bevat ongeldige tekens (een losse surrogaat)"
                vast = vast_van(oud.get("uiting"), oud.get("vast"))
                f = f or controleer_uiting(data, oud.get("uiting"), vast)  # correctiecontract §2-§3 en §6, tegen wat nu op schijf staat
                if f:
                    return self._json(400, {"fout": f})
                UITINGEN.mkdir(exist_ok=True)
                env = {"naam": naam, "rev": rev + 1, "bijgewerkt": _nu(), "uiting": data}
                nv = vast_na(data, oud.get("uiting"), vast)  # server-eigen: welke versie per blok bij de laatste goedkeuring hoorde
                if nv is not None:
                    env["vast"] = nv
                requests = _social_claimchecks(naam, oud.get('uiting'), data)
                tasks_before = TAKEN.read_text() if TAKEN.exists() else ''
                queued = _nieuwe_taken_onder_slot(requests) if requests else []
                if isinstance(queued, dict):
                    return self._json(409, queued)
                try:
                    schrijf_atomisch(pad, json.dumps(env, ensure_ascii=False, indent=1))
                except Exception:
                    if requests:
                        schrijf_atomisch(TAKEN, tasks_before)
                    raise
            return self._json(200, {"rev": rev + 1, "claimcheck_taken": [t['id'] for t in queued]})
        if self.path == "/stand":  # punt 6: revisie; verouderd → 409, nooit stil overschrijven
            nieuw = b.get("stand")
            f = controleer_stand(nieuw)
            if f:
                return self._json(400, {"fout": f})
            with slot("stand"):
                oud = json.loads(STAND.read_text(encoding="utf-8")) if STAND.exists() else {}
                rev = int(oud.get("_rev") or 0)
                if b.get("rev") != rev:
                    return self._json(409, {"fout": "de stand is intussen elders gewijzigd", "rev": rev})
                nieuw["_rev"] = rev + 1
                # Het artikelakkoord legt ook de inhoud vast. Zonder deze server-eigen
                # snapshot kon dezelfde versie na stil tekstwijzigen opnieuw worden gebruikt.
                oud_stand = oud.get("stand") if isinstance(oud, dict) and isinstance(oud.get("stand"), dict) else oud
                oud_g = oud_stand.get("goedkeuring") if isinstance(oud_stand, dict) else None
                nieuw_g = nieuw.get("goedkeuring") if isinstance(nieuw, dict) else None
                if isinstance(nieuw_g, dict) and nieuw_g.get("tijd"):
                    if not isinstance(oud_g, dict) or nieuw_g.get("tijd") != oud_g.get("tijd"):
                        bron = _v3_artikelbron()
                        if "versie" in nieuw_g and nieuw_g["versie"] != bron["versie"]:
                            return self._json(409, {"fout": "het artikelakkoord hoort niet bij de actuele artikelversie"})
                        nieuw_g["bron_sha"], nieuw_g["versie"] = bron["sha"], bron["versie"]
                    else:
                        # Hetzelfde akkoord mag nooit aan een andere versie of bron worden gehangen.
                        for veld in ("bron_sha", "bronhash", "versie"):
                            if veld in oud_g:
                                nieuw_g[veld] = oud_g[veld]
                            else:
                                nieuw_g.pop(veld, None)
                schrijf_atomisch(STAND, json.dumps(nieuw, ensure_ascii=False, indent=1))
            return self._json(200, {"rev": rev + 1})
        if self.path == "/taak" and b.get("soort") == "opmerking" and isinstance(b.get("data"), dict) and \
                ("vraag" in b["data"] or b["data"].get("soort") == "vraag"):  # §6.4: een vraag pas na akkoord, idempotent
            un, vid = str(b["data"].get("uiting") or ""), str(b["data"].get("vraag") or "")
            if not UITING_RE.fullmatch(un) or not ID_RE.fullmatch(vid):
                return self._json(400, {"fout": "onbekende uiting of vraag"})
            with slot("uiting-" + un):
                p_ = UITINGEN / f"{un}.json"
                try:
                    u_ = json.loads(p_.read_text(encoding="utf-8")).get("uiting") if p_.exists() else None
                except ValueError:
                    u_ = None
            q_ = next((v for v in ((u_ or {}).get("vragen") or []) if isinstance(u_, dict) and isinstance(v, dict) and v.get("id") == vid), None)
            if not q_ or q_.get("status") != "akkoord" or not (isinstance(q_.get("antwoord"), str) and q_["antwoord"].strip()):
                return self._json(409, {"fout": "vraag nog niet akkoord"})
            b["sleutel"] = f"vraag-{un}-{vid}"
        if self.path == "/taak":  # betaalde soorten alleen met het eenmalige token van deze klik (zelfde grens als de oude knoproute)
            if f := _v3_taak_schrijffout(b):
                return self._json(409, {"fout": f})
            route = BETAALD_ROUTE.get(str(b.get("soort") or ""))
            if route:
                plek = str(b.get("plek") or "")
                with _draad:
                    tk = TOKENS.pop(self.headers.get("X-Werkplek-Token") or "", None)
                if not tk or tk[0] != route or tk[1] != plek or tk[2] < time.time():
                    return self._json(403, {"fout": "geen geldig eenmalig token voor deze klik"})
            try:
                uit = nieuwe_taak(b)
            except Geweigerd as e:
                uit = {"fout": str(e)[:200]}
            return self._json(400 if uit.get("fout") else 200, uit)
        if self.path == "/taak/opnieuw":
            uit = opnieuw(b)
            return self._json(uit.get("code", 400) if uit.get("fout") else 200, uit)
        mid = re.sub(r"[^A-Za-z0-9_-]", "", str(b.get("mid") or "x"))[:20]
        if self.path == "/token":
            if b.get("route") not in BETAALD:
                return self._json(400, {"fout": "onbekende route"})
            tok = secrets.token_urlsafe(24)
            with _draad:
                TOKENS[tok] = (b["route"], mid, time.time() + 120)
            return self._json(200, {"token": tok})
        f = ROUTES.get(self.path)
        if not f:
            return self._json(404, {"fout": "onbekende route"})
        if self.path in BETAALD:  # punt 2 en 4: eenmalig token voor deze route en module, plus idempotentiesleutel
            with _draad:
                t = TOKENS.pop(self.headers.get("X-Werkplek-Token") or "", None)
            if not t or t[0] != self.path or t[1] != mid or t[2] < time.time():
                return self._json(403, {"fout": "geen geldig eenmalig token voor deze klik"})
            if not SLEUTEL_RE.fullmatch(str(b.get("sleutel") or "")):
                return self._json(400, {"fout": "geen geldige idempotentiesleutel"})
        b["mid"] = mid
        try:
            uit = f(b)
            code = 200 if not uit.get("fout") else 400
        except Geweigerd as e:
            uit, code = {"fout": maskeer(str(e)[:200])}, 403
        except Exception as e:  # noqa: BLE001
            uit, code = {"fout": maskeer(f"{type(e).__name__}: {str(e)[:200]}")}, 500
        self._json(code, uit)


if __name__ == "__main__":
    if sys.argv[1:] == ["--controleer"]:  # launchagent-8812: dezelfde configuratie en imports als een echte start, zonder poort of werkers
        print(f"werkplek: configuratie in orde (CODE={CODE}) extra origin: {EXTRA_ORIGIN or 'geen'}"
              f" gemini-credential: {'aanwezig' if _GEMINI else 'geen'}")  # ax42-8812: alleen aanwezig/geen, nooit de waarde
        sys.exit(0)
    poort = int(sys.argv[1]) if len(sys.argv) > 1 else 8812
    try:  # launchagent-8812 P1: eerst de poort binden; die binding is de grens tegen een tweede server, voor elke startwijze
        server = ThreadingHTTPServer(("127.0.0.1", poort), Handler)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        print(f"werkplek: 127.0.0.1:{poort} is al bezet; gestopt zonder werkers", flush=True)
        sys.exit(0)
    print(f"werkplek: http://127.0.0.1:{poort}/module-werkplek.html", flush=True)
    laad_sessies()  # open pagina's blijven werken na een herstart
    start_verwerkers(threading.Event())  # de wachtrij loopt vanzelf, met 3 werkers; pas na de binding
    server.serve_forever()
