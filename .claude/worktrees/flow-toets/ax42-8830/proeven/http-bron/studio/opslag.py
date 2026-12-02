# -*- coding: utf-8 -*-
"""Opslag van de artikelstudio (ontwerp v3 §3 en §13.1): één vastlegging per wijziging.

Per artikel `artikelen/<slug>/`:
  gebeurtenissen.jsonl   append-only WAL: elke gebeurtenis met operatie-id, de volledige nieuwe inhoud van de
                         standbestanden die ze raakt, en per bestand de hash vóór en na.
  artikel.json, keuzes.json, outline-keuzes.json, onderzoek/v<n>.json, outline/v<n>.json, taken/<id>/taak.json
                         standbestanden; elk met `_rev` = nummer van de gebeurtenis die het bestand het laatst schreef.
  leren/afgekeurd-onderwerp.jsonl
                         append-only, afgeleid uit gebeurtenissen (elke regel draagt `_rev`).

Volgorde per wijziging: (1) gebeurtenis toevoegen aan de WAL + fsync, (2) standbestanden atomisch vervangen
(tmp + fsync + rename + fsync map). Bij opstarten speelt `herstel()` elke gebeurtenis opnieuw af waarvan de
`_rev` nog niet in een standbestand staat. Versiebestanden (v<n>) worden nooit overschreven met andere inhoud.

Elke WAL-regel (ontwerp v4 §14.2) bevat het operatie-id, per geraakt bestand de volledige nieuwe inhoud, de hash vóór en na,
de `_rev` vóór en na, en een checksum (`som`, sha256 over de regel zonder `som`). Alleen een aantoonbaar onvolledige laatste
regel (geen afsluitende newline: de append met fsync is niet afgemaakt, dus nooit bevestigd) wordt genegeerd, apart bewaard en
gemeld (`meldingen`). Een complete regel (mét newline) met een foute checksum of zonder geldige JSON is beschadigd, waar hij ook
staat en ook als de stand nog achterloopt: herstel tot daar, niets afkappen, schrijven geblokkeerd (R14, F3-01).
Nieuwe mappen worden duurzaam gemaakt door ook de oudermap te fsyncen (F3-01: anders kan een bevestigde eerste gebeurtenis van
een nieuw artikel bij stroomuitval met de hele artikelmap verdwijnen).
"""
import hashlib
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path

SLUG = re.compile(r'^[a-z0-9][a-z0-9-]{0,79}$')
_ACTIEF = set()             # R12: operatie-id's die DIT proces nu uitvoert (alle Opslag-instanties samen; H02 draait er twee)
LEREN = 'leren/afgekeurd-onderwerp.jsonl'


class OpslagFout(RuntimeError):
    pass


def _geen_json(regel):
    try:
        json.loads(regel)
        return False
    except ValueError:
        return True


def _canon(r):
    return json.dumps(r, sort_keys=True, ensure_ascii=False)


def nu_iso():
    return time.strftime('%Y-%m-%dT%H:%M:%S%z')


def serialiseer(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=1) + '\n').encode('utf-8')


def sha256(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def checksum(ev):
    schoon = {k: v for k, v in ev.items() if k != 'som'}
    return hashlib.sha256(json.dumps(schoon, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def vingerafdruk(fn):
    """R12: wat een klik doet: de handeling (de methode waarin `fn` staat) en de invoer waar `fn` op sluit. De rev-voorwaarden
    tellen niet mee (een netwerkretry na een poll mag een nieuwere rev dragen); hetzelfde operatie-id met andere invoer wel."""
    naam = fn.__qualname__.split('.<locals>')[0]
    vrij = dict(zip(fn.__code__.co_freevars, (c.cell_contents for c in fn.__closure__ or ())))
    invoer = {k: v for k, v in vrij.items() if k not in ('self', 'op', 'rev', 'keuzes_rev', 'vergelijking') and not callable(v)}
    data = json.dumps({'handeling': naam, 'invoer': invoer}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def _proces_leeft(pid):
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except (PermissionError, ValueError, TypeError, OverflowError):
        return True
    return True


def regel_geldig(regel):
    """Geeft de gebeurtenis terug als de regel JSON is met een kloppende checksum, anders None."""
    try:
        ev = json.loads(regel)
    except ValueError:
        return None
    if not isinstance(ev, dict) or ev.get('som') != checksum(ev):
        return None
    return ev


def _fsync_map(pad):
    fd = os.open(str(pad), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def maak_map(pad):
    """F3-01: maak ontbrekende mappen aan en fsync na elke nieuwe map de oudermap, zodat de naam van de map duurzaam is."""
    pad = Path(pad)
    if pad.is_dir():
        return
    maak_map(pad.parent)
    try:
        pad.mkdir()
    except FileExistsError:
        return
    _fsync_map(pad.parent)


def atomisch_schrijf(pad, data):
    """Schrijf bytes via tmp + fsync + rename in dezelfde map; de map wordt daarna ook gefsynct."""
    pad = Path(pad)
    maak_map(pad.parent)
    fd, tmp = tempfile.mkstemp(prefix='.' + pad.name + '.', suffix='.tmp', dir=str(pad.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, pad)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    _fsync_map(pad.parent)


class Opslag:
    """Bestandsopslag met WAL per artikel. Alle schrijvende aanroepen gebeuren onder `slot(slug)`."""

    def __init__(self, wortel):
        self.wortel = Path(wortel)
        self.artikelen = self.wortel / 'artikelen'
        maak_map(self.artikelen)
        self._sloten = {}
        self._sloten_lock = threading.Lock()
        self._laatste_rev = {}
        self._ops = {}              # operatie-id -> (slug, rev)
        self.voor_log_haak = None   # proefhaak (H04): vóór de WAL-regel wordt geschreven
        self.na_log_haak = None     # proefhaak: wordt aangeroepen na de WAL-fsync en vóór de standbestanden
        self.na_bestand_haak = None  # proefhaak (crashproef A03): na elke afzonderlijke standwijziging (slug, ev, rel, i)
        self.meldingen = []         # herstelmeldingen (genegeerde of beschadigde WAL-regels)
        self.beschadigd = set()     # artikelen met een beschadigde regel midden in de WAL: geen nieuwe schrijfacties
        self.onzeker = set()        # F1-02: een vastlegging faalde na het begin van de WAL-append; eerst herstel uit de WAL
        self.vingers = {}           # R12: operatie-id -> vingerafdruk van de klik die nu loopt (gaat mee in de WAL-regel)

    # -- paden en sloten -------------------------------------------------------------------------------------
    def controleer_slug(self, slug):
        if not isinstance(slug, str) or not SLUG.match(slug):
            raise OpslagFout(f'ongeldige slug: {slug!r}')
        return slug

    def map(self, slug):
        return self.artikelen / self.controleer_slug(slug)

    def pad(self, slug, rel):
        if rel.startswith('/') or '..' in Path(rel).parts:
            raise OpslagFout(f'ongeldig relatief pad: {rel!r}')
        return self.map(slug) / rel

    def slot(self, slug):
        with self._sloten_lock:
            if slug not in self._sloten:
                self._sloten[slug] = threading.RLock()
            return self._sloten[slug]

    def bestaat(self, slug):
        return (self.map(slug) / 'artikel.json').is_file()

    def slugs(self):
        return sorted(p.name for p in self.artikelen.iterdir() if (p / 'artikel.json').is_file())

    # -- lezen -----------------------------------------------------------------------------------------------
    def lees(self, slug, rel, standaard=None):
        p = self.pad(slug, rel)
        try:
            return json.loads(p.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return standaard

    def rev(self, slug, rel):
        obj = self.lees(slug, rel)
        return obj.get('_rev', 0) if isinstance(obj, dict) else 0

    def lees_log(self, slug):
        p = self.map(slug) / 'gebeurtenissen.jsonl'
        if not p.is_file():
            return []
        uit = []
        ruw = p.read_bytes()
        for regel in ruw.split(b'\n')[:-1]:   # het laatste deel is leeg of een regel zonder afsluiter
            if not regel.strip():
                continue
            ev = regel_geldig(regel)
            if ev is None:
                break   # afgebroken of beschadigde regel: wordt in herstel() gemeld (en als laatste regel afgekapt)
            uit.append(ev)
        return uit

    def lees_leren(self, slug):
        p = self.pad(slug, LEREN)
        if not p.is_file():
            return []
        uit = []
        for regel in p.read_text(encoding='utf-8').splitlines():
            try:
                uit.append(json.loads(regel))
            except ValueError:
                pass
        return uit

    def laatste_rev(self, slug):
        if slug not in self._laatste_rev:
            log = self.lees_log(slug)
            self._laatste_rev[slug] = log[-1]['rev'] if log else 0
        return self._laatste_rev[slug]

    def op_bekend(self, op):
        return self._ops.get(op)

    # -- atomische reservering per operatie-id (H02) -------------------------------------------------------------
    def _res_pad(self, op):
        return self.wortel / 'ops' / (hashlib.sha256(op.encode('utf-8')).hexdigest()[:40] + '.res')

    def reserveer(self, op, slug):
        """Reserveert het operatie-id met O_CREAT|O_EXCL (ook tussen processen). Geeft het pad, of None als het al gereserveerd is."""
        p = self._res_pad(op)
        maak_map(p.parent)
        try:
            fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            if not self._verweesd(p, op):
                return None
            # R12: reservering van een gestopt (gecrasht) proces zonder WAL-regel: er is niets gebeurd, dezelfde klik mag nu
            p.unlink(missing_ok=True)
            try:
                fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                return None
        _ACTIEF.add(op)
        try:
            os.write(fd, json.dumps({'op': op, 'slug': slug, 'tijd': nu_iso(), 'pid': os.getpid()}).encode('utf-8'))
            os.fsync(fd)
        finally:
            os.close(fd)
        _fsync_map(p.parent)
        return p

    def _verweesd(self, p, op):
        """Een .res is verweesd als het proces dat hem schreef niet meer leeft (of dit proces is, maar de klik hier niet loopt)."""
        try:
            pid = json.loads(p.read_text(encoding='utf-8')).get('pid')
        except (OSError, ValueError, AttributeError):
            return False        # (nog) niet leesbaar: een ander proces schrijft hem net; wachten
        if pid == os.getpid():
            return op not in _ACTIEF
        return not _proces_leeft(pid)

    def los(self, op):
        _ACTIEF.discard(op)
        self.vingers.pop(op, None)

    def zoek_op(self, op, slug=None):
        """Zoekt een operatie-id in de WAL op schijf (ook als een ander proces hem schreef). Geeft (slug, rev) of None."""
        for s in ([slug] if slug else self.slugs()):
            for ev in self.lees_log(s):
                if ev.get('op') == op:
                    self._ops[op] = (s, ev['rev'])
                    return (s, ev['rev'])
        return None

    def zeker(self, slug):
        """F1-02: na een mislukte vastlegging (WAL-append, WAL-fsync of een standbestand) is de stand onzeker. Vóór een volgende
        schrijfactie of een herhaald antwoord wordt de WAL opnieuw gefsynct en afgespeeld; lukt dat niet, dan volgt een fout en
        claimt niemand succes."""
        if slug in self.onzeker:
            self.herstel(slug)
            self.onzeker.discard(slug)

    def gebeurtenis(self, slug, rev):
        for ev in self.lees_log(slug):
            if ev['rev'] == rev:
                return ev
        return None

    # -- schrijven -------------------------------------------------------------------------------------------
    def vastleggen(self, slug, wat, wie, op=None, bestanden=None, leren=None, extra=None):
        """WAL eerst (fsync), dan de standbestanden atomisch. Geeft de gebeurtenis terug."""
        self.controleer_slug(slug)
        self.zeker(slug)
        if slug in self.beschadigd:
            raise OpslagFout(f'WAL van {slug} is beschadigd of de stand wijkt af van de WAL (zie herstelmelding); schrijven geblokkeerd tot beoordeling')
        bestanden = bestanden or {}
        rev = self.laatste_rev(slug) + 1
        inhoud, voor, na, revs_voor = {}, {}, {}, {}
        for rel, obj in bestanden.items():
            self.pad(slug, rel)
            obj = dict(obj)
            obj['_rev'] = rev
            data = serialiseer(obj)
            p = self.pad(slug, rel)
            oud = p.read_bytes() if p.is_file() else None
            if re.search(r'(^|/)v\d+\.json$', rel) and oud is not None:
                raise OpslagFout(f'versiebestand bestaat al en wordt nooit overschreven: {rel}')
            inhoud[rel] = obj
            voor[rel] = sha256(oud)
            na[rel] = sha256(data)
            try:
                revs_voor[rel] = json.loads(oud).get('_rev', 0) if oud is not None else None
            except (ValueError, AttributeError):
                revs_voor[rel] = None
        extra = dict(extra or {})
        if op and op in self.vingers:
            extra['vinger'] = self.vingers[op]      # R12: hetzelfde operatie-id met andere invoer is later herkenbaar
        ev = {'rev': rev, 'op': op, 'tijd': nu_iso(), 'wie': wie, 'wat': wat,
              'bestanden': inhoud, 'voor': voor, 'na': na, 'revs_voor': revs_voor,
              'leren': [dict(r, _rev=rev) for r in (leren or [])], 'extra': extra}
        ev['som'] = checksum(ev)
        logpad = self.map(slug) / 'gebeurtenissen.jsonl'
        maak_map(logpad.parent)
        if self.voor_log_haak:
            self.voor_log_haak(slug, ev)
        nieuw = not logpad.exists()
        try:
            with open(logpad, 'ab') as f:
                f.write(json.dumps(ev, ensure_ascii=False).encode('utf-8') + b'\n')
                f.flush()
                os.fsync(f.fileno())
            if nieuw:
                _fsync_map(logpad.parent)
            self._laatste_rev[slug] = rev
            if self.na_log_haak:
                self.na_log_haak(slug, ev)
            self._pas_toe(slug, ev)
        except BaseException:
            # F1-02: de WAL-regel kan (deels) op schijf staan terwijl de stand achterloopt. Geen succes, geen bekend op-id;
            # de eerstvolgende schrijfactie of herhaling speelt eerst de WAL af (zeker()).
            self.onzeker.add(slug)
            self._laatste_rev.pop(slug, None)
            raise
        if op:
            self._ops[op] = (slug, rev)     # pas na het toepassen van álle standbestanden
        return ev

    def _pas_toe(self, slug, ev):
        for i, (rel, obj) in enumerate(ev['bestanden'].items(), 1):
            atomisch_schrijf(self.pad(slug, rel), serialiseer(obj))
            if self.na_bestand_haak:
                self.na_bestand_haak(slug, ev, rel, i)
        if ev.get('leren'):
            p = self.pad(slug, LEREN)
            maak_map(p.parent)
            with open(p, 'ab') as f:
                for r in ev['leren']:
                    f.write(json.dumps(r, ensure_ascii=False).encode('utf-8') + b'\n')
                f.flush()
                os.fsync(f.fileno())
            if self.na_bestand_haak:
                self.na_bestand_haak(slug, ev, LEREN, len(ev['bestanden']) + 1)

    # -- herstel ---------------------------------------------------------------------------------------------
    def herstel(self, slug):
        """Speel elke gebeurtenis af waarvan de `_rev` nog niet in de stand staat. Geeft het aantal herstelde
        bestanden/regels terug. Alleen een laatste WAL-regel zonder afsluitende newline wordt afgekapt (die gebeurtenis was niet
        vastgelegd); elke complete maar ongeldige regel blokkeert."""
        logpad = self.map(slug) / 'gebeurtenissen.jsonl'
        if not logpad.is_file():
            return 0
        fd = os.open(str(logpad), os.O_RDONLY)      # F1-02: wat in de WAL staat, eerst duurzaam maken, dan pas afspelen
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        ruw = logpad.read_bytes()
        pos, regelnr, slecht, geldig_rev = 0, 0, None, 0
        while pos < len(ruw):
            eind = ruw.find(b'\n', pos)
            regelnr += 1
            if eind == -1:
                slecht = ('geen afsluitende newline', pos)
                break
            regel = ruw[pos:eind]
            if regel.strip():
                ev = regel_geldig(regel)
                if ev is None:
                    slecht = ('geen geldige JSON' if _geen_json(regel) else 'checksum klopt niet', pos)
                    break
                geldig_rev = ev['rev']
            pos = eind + 1
        if slecht:
            reden, start = slecht
            # R14/F3-01: alleen een aantoonbaar onvolledige staart (geen afsluitende newline) wordt afgekapt. Een complete regel
            # met een foute checksum of zonder JSON is beschadigd, ook als de stand nog achterloopt: nooit stil afkappen.
            laatste = ruw.find(b'\n', start) == -1
            if not laatste:
                reden += ' (complete regel met afsluitende newline: beschadigd, niet afgekapt)'
            # Staat er een standbestand met een rev ná de laatste geldige regel, dan was die gebeurtenis al toegepast (bevestigd).
            toegepast = max((r for _, r, _ in self._stand_bestanden(slug).values()), default=0)
            if laatste and toegepast > geldig_rev:
                laatste = False
                reden += f'; rev {toegepast} staat al in de stand (bevestigde gebeurtenis beschadigd, niet afgekapt)'
            if laatste:
                # half geschreven laatste regel: negeren (de gebeurtenis was niet vastgelegd), apart bewaren en melden
                bewaar = logpad.with_name(f'gebeurtenissen.afgekapt-{int(time.time() * 1000)}.bin')
                atomisch_schrijf(bewaar, ruw[start:])
                with open(logpad, 'r+b') as f:
                    f.truncate(start)
                    f.flush()
                    os.fsync(f.fileno())
                self.meldingen.append({'slug': slug, 'soort': 'genegeerd', 'regel': regelnr, 'reden': reden,
                                       'bytes': len(ruw) - start, 'bewaard': bewaar.name})
            else:
                self.beschadigd.add(slug)
                self.meldingen.append({'slug': slug, 'soort': 'beschadigd', 'regel': regelnr, 'reden': reden,
                                       'let_op': 'complete of middelste WAL-regel ongeldig; herstel tot daar, niets afgekapt, schrijven geblokkeerd'})
        hersteld = 0
        aanwezig = self._herstel_leerbestand(slug)
        for ev in self.lees_log(slug):
            if ev.get('op'):
                self._ops[ev['op']] = (slug, ev['rev'])
            for rel, obj in ev['bestanden'].items():
                p = self.pad(slug, rel)
                huidig = None
                if p.is_file():
                    try:
                        huidig = json.loads(p.read_text(encoding='utf-8'))
                    except ValueError:
                        huidig = None
                if not isinstance(huidig, dict) or huidig.get('_rev', 0) < ev['rev']:
                    atomisch_schrijf(p, serialiseer(obj))
                    hersteld += 1
            # F1-10: elke leerregel van de gebeurtenis precies één keer (ook als er al een deel van die gebeurtenis staat)
            ontbreekt = []
            for r in ev.get('leren') or []:
                k = _canon(r)
                if aanwezig.get(k):
                    aanwezig[k] -= 1
                else:
                    ontbreekt.append(r)
            if ontbreekt:
                p = self.pad(slug, LEREN)
                maak_map(p.parent)
                with open(p, 'ab') as f:
                    for r in ontbreekt:
                        f.write(json.dumps(r, ensure_ascii=False).encode('utf-8') + b'\n')
                    f.flush()
                    os.fsync(f.fileno())
                hersteld += len(ontbreekt)
        log = self.lees_log(slug)
        self._laatste_rev[slug] = log[-1]['rev'] if log else 0
        if slug not in self.beschadigd:
            self._controleer_stand(slug, log)
        return hersteld

    def _stand_bestanden(self, slug):
        """R13/R14: rel -> (pad, _rev, bytes) van elk standbestand van het artikel (alles met een `_rev`; niet de uitvoer van taken)."""
        uit = {}
        m = self.map(slug)
        if not m.is_dir():
            return uit
        for p in m.rglob('*.json'):
            rel = p.relative_to(m).as_posix()
            if '/uitvoer/' in '/' + rel or p.name.startswith('.'):
                continue
            try:
                data = p.read_bytes()
                obj = json.loads(data)
            except (OSError, ValueError):
                continue
            if isinstance(obj, dict) and isinstance(obj.get('_rev'), int):
                uit[rel] = (p, obj['_rev'], data)
        return uit

    def _controleer_stand(self, slug, log):
        """R13: na het afspelen hoort elk standbestand precies bij de laatste gebeurtenis die het schreef. Een onverwachte revisie
        (hoger dan in de WAL) of een afwijkende inhoud bij dezelfde revisie is een conflict: niet stil overnemen of overschrijven,
        maar melden en schrijven blokkeren tot beoordeling."""
        laatst = {}
        for ev in log:
            for rel in ev['bestanden']:
                laatst[rel] = ev
        hoogste = log[-1]['rev'] if log else 0
        conflict = []
        for rel, (_, r, data) in sorted(self._stand_bestanden(slug).items()):
            ev = laatst.get(rel)
            if ev is None:
                if r > hoogste:
                    conflict.append({'bestand': rel, 'rev': r, 'wal': None, 'reden': f'rev {r} staat niet in de WAL (hoogste {hoogste})'})
            elif r > ev['rev']:
                conflict.append({'bestand': rel, 'rev': r, 'wal': ev['rev'], 'reden': f'onverwachte revisie {r} (WAL: {ev["rev"]})'})
            elif r == ev['rev'] and sha256(data) != ev['na'].get(rel):
                conflict.append({'bestand': rel, 'rev': r, 'wal': ev['rev'], 'reden': 'inhoud wijkt af van de WAL bij dezelfde revisie'})
        if conflict:
            self.beschadigd.add(slug)
            self.meldingen.append({'slug': slug, 'soort': 'conflict', 'bestanden': conflict,
                                   'let_op': 'stand wijkt af van de WAL; niets overschreven, schrijven geblokkeerd tot beoordeling'})

    def _herstel_leerbestand(self, slug):
        """F1-10: een leerbestand dat eindigt op een halve regel (onderbroken append) wordt tot de laatste volledige regel afgekapt;
        de halve staart wordt apart bewaard en gemeld. Geeft canonieke regel -> aantal van wat er (geldig) staat."""
        p = self.pad(slug, LEREN)
        if not p.is_file():
            return {}
        ruw = p.read_bytes()
        if ruw and not ruw.endswith(b'\n'):
            start = ruw.rfind(b'\n') + 1
            bewaar = p.with_name(f'afgekeurd-onderwerp.afgekapt-{int(time.time() * 1000)}.bin')
            atomisch_schrijf(bewaar, ruw[start:])
            with open(p, 'r+b') as f:
                f.truncate(start)
                f.flush()
                os.fsync(f.fileno())
            self.meldingen.append({'slug': slug, 'soort': 'leren-afgekapt', 'bytes': len(ruw) - start, 'bewaard': bewaar.name,
                                   'reden': 'halve laatste leerregel (onderbroken append); wordt uit de WAL hersteld'})
            ruw = ruw[:start]
        aanwezig = {}
        for regel in ruw.split(b'\n'):
            try:
                k = _canon(json.loads(regel))
            except ValueError:
                continue
            aanwezig[k] = aanwezig.get(k, 0) + 1
        return aanwezig

    def herstel_alles(self):
        totaal = {}
        for p in sorted(self.artikelen.iterdir()):
            if (p / 'gebeurtenissen.jsonl').is_file() and SLUG.match(p.name):
                totaal[p.name] = self.herstel(p.name)
        return totaal
