# -*- coding: utf-8 -*-
"""Topic-generator als interactie op het startscherm (Richard OW-127017, 01-12; C13 "Waarover ga ik schrijven?").

"Ik wil schrijven over X" (optioneel doelgroep en doel) start één taak `topic-generatie` in de BESTAANDE takenrij (zelfde
werkthreads, hoogstens `max_tegelijk` taken tegelijk, open -> gestart -> extern_bezig -> klaar | fout | onbekend, KLAAR met
taakidentiteit), idempotent op operatie-id. De uitkomst is 6-10 voorstellen als KAARTEN: kop, invalshoek, waarom nu, de
gecontroleerde bron (url) en het label marktvraag 'niet gemeten' (tot er SEO-data is).

Uitvoerder (`wijze`):
- `nep` (Mac, proef): een OPGENOMEN run uit topic-generator/runs/<naam> (de ruwe uitvoer van claude3, codex2 en Gemini plus de
  broncontrole van die run) wordt gekopieerd en topics.py `selecteer --poort pragmatisch` draait er echt op, met de leerbestanden
  als vermijd- en meer-zoals-dit-lijst. Er gaat geen engine of betaalde aanroep uit. Geen opgenomen run voor X = zichtbare fout.
- `echt` (server): topics.zsh "<X>" --doelgroep --doel --uit <taakmap> --alleen --poort pragmatisch (claude3, codex2, Gemini en
  de broncontrole). Niet gedraaid in de proef (niets live, geen betaalde runs).

Per kaart (operatie-id per klik, WAL per sessie zoals elk artikel):
- ster: bewaard in de sessie en één regel in het leerbestand meer-zoals-dit.jsonl. Ster weg (fix1) haalt precies die regel
  (zelfde operatie-id) weer uit het bestand; opnieuw een ster schrijft een nieuwe regel.
- ✕ met reden: bewaard in de sessie en één regel in afgekeurd-onderwerp.jsonl (topics.py leest die als vermijd-lijst).
- naar onderzoek: een briefingkaart (C11/C12) met de kaart als bron (kop, link, invalshoek + waarom nu), idempotent per kaart.
Een leerregel draagt het operatie-id; na een crash tussen WAL en leerbestand vult de start van de studio de ontbrekende regel aan
(nooit dubbel: per operatie-id hooguit één regel).

fix2 (WEBSITE 02-12, robots in logistiek): de grens van 12 woorden geldt voor elke kaart. Een kaart zonder goedgekeurde korte kop
krijgt in de echte run de kopschrijver alsnog (topics.py koppen op de runmap, daarna opnieuw selecteren). Een opgenomen run roept
geen kopschrijver aan: de gecontroleerde kop blijft staan, wordt niet door de studio ingekort en draagt zichtbaar 'kop te lang'.

fix3 (codex3 NO_GO 02-12): de grens van 12 woorden is hard en de korte kop moet de meetgroep uit de bronzin noemen (kopschrijvertoets in
topicgen/topics.py, toets_populatie). Elke run draait daarom de kopschrijver (bestaande stap 'koppen'): echt met claude -p voor de
kaarten zonder goedgekeurde korte kop, opgenomen met het opgenomen antwoord van de kopschrijver uit die run, opnieuw getoetst. Een
kaart die daarna geen goedgekeurde korte kop van hooguit 12 woorden heeft, valt af; het scherm meldt hoeveel ('1 kaart weggelaten:
geen korte kop'). De lange gecontroleerde kop komt nooit meer als kop op het scherm (wel als 'Wat de bron zegt').
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from .logica import Fout, norm, slugify
from .opslag import Opslag, maak_map, nu_iso, vingerafdruk
from .taken import _regel, _wacht, invoer_hash, klaar_geldig, schrijf_json, schrijf_resultaat
from .veilig import veilige_url, zonder_geheimen

SOORT = 'topic-generatie'
TOPIC_SOORTEN = {SOORT: {'extern': True, 'betaald': True, 'fase1': True,
                         'kosten': 'echt: 1 topic-run (claude3 + codex2 + Gemini + broncontrole); nep: opgenomen run, geen geld'}}
OPEN_STATUS = ('open', 'gestart', 'extern_bezig')
STANDAARD_DOELGROEP = 'bestuurders en HR/organisatie-leiders in Nederland'
STANDAARD_DOEL = 'artikel en lezing'
KAART_RE = re.compile(r'^k-[0-9a-f]{12}$')
KOP_MAX_WOORDEN = 12          # zoals topicgen/topics.py (KOP_MAX_WOORDEN, telling: str.split)
SESSIE_RE = re.compile(r'^x-[a-z0-9][a-z0-9-]{0,70}$')
MAX = {'onderwerp': 300, 'doelgroep': 300, 'doel': 300, 'reden': 1000}
HIER = Path(__file__).resolve().parents[1]
THUIS = Path.home()
STANDAARD = {
    'wijze': 'nep',
    'topicgen': str(HIER / 'topicgen'),                                  # topics.py met --poort (kopie; zie topicgen/LEESMIJ)
    # opgenomen runs (alleen gelezen), zoekpad: eerst de fix1-runs met korte koppen (topicgen/runs-fix1), dan topic-generator/runs
    'runs': [str(HIER / 'topicgen' / 'runs-fix1'), str(HIER.parent / 'topic-generator' / 'runs')],
    'leer_afgekeurd': str(THUIS / 'Developer/blog-voorstellen/leren/afgekeurd-onderwerp.jsonl'),
    'leer_meer': str(THUIS / 'Developer/blog-voorstellen/leren/meer-zoals-dit.jsonl'),
    'poort': 'pragmatisch',
    'dagplafond': 6,
    'tijdslimiet': {'nep': 300, 'echt': 7200},
}


def runnaam(x):
    """Zoals topics.zsh de runmap noemt: kleine letters, spatie -> '-', alleen a-z0-9-."""
    return re.sub(r'[^a-z0-9-]', '', x.lower().replace(' ', '-'))


def kaart_id(kop):
    return 'k-' + hashlib.sha256(norm(kop).encode('utf-8')).hexdigest()[:12]


def korte_titel(kop, n=70):
    """Kaarttitel van hooguit n tekens, afgebroken op een woordgrens met '…' (de volledige kop blijft de vraag van de briefing)."""
    if len(kop) <= n:
        return kop
    return kop[:n - 1].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'


def _tekst(x, n):
    return re.sub(r'\s+', ' ', str(x or '')).strip()[:n]


class SessieOpslag(Opslag):
    """Dezelfde WAL-opslag als de artikelen, met de sessies in <data>/topics/sessies/<x-...>/."""

    def __init__(self, wortel):
        super().__init__(wortel)
        self.artikelen = self.wortel / 'sessies'
        maak_map(self.artikelen)


def kaarten_uit_selectie(sel, eis_korte_kop=True):
    """Zet selectie.json van topics.py om naar kaarten. Alleen voorstellen met een gecontroleerde http(s)-bron (bronpoort) en, fix1,
    met een artikelinvalshoek (eis 'artikel' gehaald en een eigen invalshoek); een kaart zonder valt af.
    Kop = de korte kop van de kopschrijver als topics.py die goedkeurde, anders de gecontroleerde kop; de gecontroleerde kop blijft
    als 'kop_bron' (wat de bron zegt) op de kaart en bepaalt het kaart-id (stabiel over runs).
    fix3: met eis_korte_kop (standaard) valt een kaart zonder goedgekeurde korte kop van hooguit KOP_MAX_WOORDEN woorden af
    (reden 'geen korte kop'); zonder_korte_kop() leest de kaarten vóór die eis."""
    uit, geweigerd = [], []
    for a in sel.get('selectie') or []:
        kb = a.get('kop_tegen_bron') or {}
        pb = ((kb.get('broncontrole') or {}).get('primaire_bron') or {})
        url = veilige_url(pb.get('url')) if kb.get('oordeel') in ('bevestigd door broncontrole', 'gecorrigeerd na broncontrole') else None
        kop_bron = _tekst(a.get('werktitel'), 300)
        if not kop_bron or not url:
            geweigerd.append({'kop': kop_bron, 'reden': 'geen gecontroleerde bron (bronpoort)'})
            continue
        punten = (a.get('poort') or {}).get('punten') or {}
        if not _tekst(a.get('invalshoek'), 1000) or not (punten.get('artikel') or {}).get('ok', True):
            geweigerd.append({'kop': kop_bron, 'reden': 'geen artikelinvalshoek'})
            continue
        kop = _tekst(a.get('kop_kort'), 200) or kop_bron
        n_woorden = len(kop.split())
        if eis_korte_kop and (not a.get('kop_kort') or n_woorden > KOP_MAX_WOORDEN):
            geweigerd.append({'kop': kop_bron, 'reden': 'geen korte kop',
                              'kop_status': _tekst(a.get('kop_kort_status'), 600) or 'geen korte kop gevraagd of geleverd'})
            continue
        lezing = punten.get('lezing') or {}
        dv = a.get('doelgroepvraag') or {}
        uit.append({'id': kaart_id(kop_bron), 'rang': int(a.get('rang') or len(uit) + 1), 'kop': kop, 'kop_bron': kop_bron,
                    'kop_vorm': a.get('kop_vorm') if a.get('kop_kort') else None,
                    'kop_engine': _tekst(a.get('werktitel_engine'), 300) or None,
                    'kop_woorden': n_woorden, 'kop_te_lang': n_woorden > KOP_MAX_WOORDEN,
                    'kop_status': _tekst(a.get('kop_kort_status'), 300) or None,
                    'invalshoek': _tekst(a.get('invalshoek'), 1000), 'waarom_nu': _tekst(a.get('waarom_nu'), 1000),
                    'bron': {'url': url, 'titel': _tekst(pb.get('titel'), 300), 'datum': _tekst(pb.get('datum'), 20),
                             'soort': _tekst(pb.get('soort'), 40), 'oordeel': kb.get('oordeel')},
                    'marktvraag': 'gemeten' if dv.get('label') == 'gemeten' else 'niet gemeten',
                    'doelgroepvraag': _tekst(dv.get('vraag'), 600) or None,
                    'dilemma': _tekst(a.get('dilemma'), 1000) or None, 'dilemma_herkomst': _tekst(a.get('dilemma_herkomst'), 60) or None,
                    'lezing': _tekst(lezing.get('reden'), 600) if lezing.get('ok') else None,
                    'aangevuld': bool(a.get('aangevuld')), 'selectielabel': _tekst(a.get('selectielabel'), 200) or 'haalt alle eisen',
                    'mist': [k for k in (a.get('poort') or {}).get('gezakt_op') or [] if k not in ('bronpoort', 'artikel')],
                    'score': a.get('pragmatische_score'), 'redactionele_kracht': a.get('redactionele_kracht')})
    return uit[:10], geweigerd


def zonder_korte_kop(sel):
    """Kaarten (na kaarten_uit_selectie) zonder goedgekeurde korte kop van de kopschrijver: die krijgen de kopschrijver alsnog."""
    kaarten, _ = kaarten_uit_selectie(sel, eis_korte_kop=False)
    return [k for k in kaarten if k['kop'] == k['kop_bron'] and not k.get('kop_vorm')]


def opgenomen_kopantwoord(ruw):
    """Het opgenomen antwoord van de kopschrijver in <run>/ruw (fix3), of None: ruw/koppen.txt (claude -p) of het bestand dat
    ruw/koppen.json als herkomst noemt ('opgenomen antwoord <naam>')."""
    try:
        kj = json.loads((Path(ruw) / 'koppen.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    m = re.match(r'opgenomen antwoord (\S+)$', str(kj.get('herkomst') or ''))
    pad = Path(ruw) / (m.group(1) if m else 'koppen.txt')
    return pad if pad.is_file() and pad.resolve().parent == Path(ruw).resolve() else None


def _draai(cmd, logpad, hartslag, eind):
    """Draait cmd met log, hartslag en tijdslimiet (monotone eindtijd); nooit een verweesd proces. Geeft de exitcode."""
    with open(logpad, 'wb') as log:
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            while p.poll() is None:
                hartslag()
                if time.monotonic() > eind:
                    raise RuntimeError(f'{next((Path(x).name for x in cmd if x.endswith((".py", ".zsh"))), cmd[0])} gestopt (tijdslimiet)')
                time.sleep(0.2)
        finally:
            if p.poll() is None:       # nooit een verweesd proces: de hele procesgroep stopt met de taak
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                    p.wait(5)
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    p.wait(5)
    return p.returncode


class Topics:
    """Topic-sessies: eigen WAL-opslag, taken in de gedeelde takenrij (interface: opslag, taak_gestart, taak_extern,
    taak_fout, taak_klaar, taaksoorten, tijdslimiet, uitvoerder)."""

    taaksoorten = TOPIC_SOORTEN

    def __init__(self, studio, cfg=None):
        self.studio = studio
        c = dict(STANDAARD, **{k: v for k, v in (cfg or {}).items() if v is not None})
        if c['wijze'] not in ('nep', 'echt'):
            raise ValueError('topics-wijze moet nep of echt zijn')
        self.cfg = c
        self.opslag = SessieOpslag(Path(studio.opslag.wortel) / 'topics')
        self.rij = studio.rij
        self.tijdslimiet = {SOORT: float(c['tijdslimiet'][c['wijze']] if isinstance(c['tijdslimiet'], dict) else c['tijdslimiet'])}
        self._nieuw_lock = threading.Lock()
        self._leer_lock = threading.Lock()
        self.herstel_verslag = {}

    # -- opstarten ---------------------------------------------------------------------------------------------------
    def start(self):
        self.herstel_verslag['wal'] = self.opslag.herstel_alles()
        self.herstel_verslag['leren'] = self._herstel_leren()
        uit = []
        for slug in self.opslag.slugs():
            for t in self.taken(slug):
                if t['status'] in OPEN_STATUS:
                    ok, waarom = klaar_geldig(self.opslag.pad(slug, f'taken/{t["id"]}/uitvoer'), t)
                    t2 = self.taak_klaar(slug, t['id'], herstel=True) if ok else None
                    if not t2:
                        t2 = self._onbekend(slug, t['id'], f'herstart terwijl de taak {t["status"]} was; uitvoer niet compleet ({waarom})')
                    uit.append({'sessie': slug, 'taak': t['id'], 'was': t['status'], 'uitkomst': t2['status'] if t2 else None})
        self.herstel_verslag['taken'] = uit
        return self.herstel_verslag

    # -- hulp ----------------------------------------------------------------------------------------------------------
    def taken(self, slug):
        d = self.opslag.pad(slug, 'taken')
        uit = [t for p in (d.iterdir() if d.is_dir() else []) if (t := self.opslag.lees(slug, f'taken/{p.name}/taak.json'))]
        return sorted(uit, key=lambda t: (t['aangemaakt'], t['id']))

    def sessie(self, slug):
        if not isinstance(slug, str) or not SESSIE_RE.match(slug) or not self.opslag.bestaat(slug):
            raise Fout(404, f'topic-sessie {slug} bestaat niet')
        return self.opslag.lees(slug, 'artikel.json')

    def _herhaald(self, bekend, vinger):
        ev = self.opslag.gebeurtenis(*bekend)
        eerder = ev['extra'].get('vinger')
        if vinger and eerder and eerder != vinger:
            raise Fout(409, f'operatie-id {ev["op"]} is al gebruikt voor een andere handeling of andere invoer; niets gedaan', op=ev['op'])
        return dict(ev['extra'].get('antwoord', {}), herhaald=True)

    def _reserveer_en_doe(self, op, slug, fn, vinger):
        """H02-patroon: bekend op-id -> opgeslagen antwoord; anders O_EXCL-reservering, dan fn()."""
        bekend = self.opslag.op_bekend(op) or self.opslag.zoek_op(op, slug)
        if bekend:
            return self._herhaald(bekend, vinger)
        res = self.opslag.reserveer(op, slug or '')
        if res is None:
            eind = time.monotonic() + 10
            while time.monotonic() < eind:
                bekend = self.opslag.zoek_op(op, slug)
                if bekend:
                    return self._herhaald(bekend, vinger)
                time.sleep(0.05)
            raise Fout(409, f'operatie {op} is al gereserveerd (bezig of afgebroken); niets opnieuw gedaan')
        self.opslag.vingers[op] = vinger
        try:
            return fn()
        except BaseException:
            if not self.opslag.zoek_op(op, slug):
                res.unlink(missing_ok=True)
            raise
        finally:
            self.opslag.los(op)

    def _uitvoeren(self, slug, op, fn):
        if not isinstance(op, str) or not (8 <= len(op) <= 100):
            raise Fout(400, 'operatie-id (op) ontbreekt of is ongeldig')
        self.sessie(slug)
        with self.opslag.slot(slug):
            self.opslag.zeker(slug)
            return self._reserveer_en_doe(op, slug, fn, vingerafdruk(fn))

    def _vastleggen(self, slug, wat, op, bestanden, antwoord=None, wie='richard', extra=None):
        extra = dict(extra or {})
        if antwoord is not None:
            extra['antwoord'] = dict(antwoord)
        self.opslag.vastleggen(slug, wat, wie, op=op, bestanden=bestanden, extra=extra)
        return antwoord

    def vandaag_aantal(self):
        vandaag = datetime.date.today().isoformat()
        return sum(1 for s in self.opslag.slugs() for t in self.taken(s) if t['aangemaakt'][:10] == vandaag)

    def plafond_reden(self):
        n, m = self.vandaag_aantal(), int(self.cfg['dagplafond'])
        return f'dagplafond bereikt: {n} van {m} topic-runs vandaag (te verzetten met --topics-dagplafond)' if n >= m else None

    def _taak(self, slug, invoer, op, s):
        reden = self.plafond_reden()
        if reden:
            raise Fout(429, reden)
        tid = f'tk-{uuid.uuid4().hex[:12]}'
        taak = {'id': tid, 'soort': SOORT, 'slug': slug, 'op': op, 'status': 'open', 'reden': None,
                'aangemaakt': datetime.datetime.now().isoformat(timespec='microseconds'), 'gestart': None, 'beeindigd': None,
                'uitvoerder': self.cfg['wijze'], 'kosten': TOPIC_SOORTEN[SOORT]['kosten'], 'invoer_sha256': invoer_hash(invoer)}
        s2 = dict(s, status='bezig', bezig=tid, laatste_fout=None, onbekend=None, gewijzigd=nu_iso())
        return tid, {f'taken/{tid}/taak.json': taak, f'taken/{tid}/invoer.json': invoer, 'artikel.json': s2}

    def _invoer(self, s):
        return {'onderwerp': s['onderwerp'], 'doelgroep': s['doelgroep'], 'doel': s['doel'], 'poort': self.cfg['poort'],
                'wijze': self.cfg['wijze'], 'runnaam': runnaam(s['onderwerp']), 'vermijd': self.cfg['leer_afgekeurd'],
                'meer_zoals_dit': self.cfg['leer_meer'], 'ronde': int(s.get('rondes') or 0) + 1}

    # -- starten -------------------------------------------------------------------------------------------------------
    def nieuw(self, op, onderwerp, doelgroep=None, doel=None):
        """'Ik wil schrijven over X': nieuwe sessie + taak topic-generatie (idempotent op operatie-id)."""
        if not isinstance(op, str) or not (8 <= len(op) <= 100):
            raise Fout(400, 'operatie-id (op) ontbreekt of is ongeldig')
        x = _tekst(onderwerp, MAX['onderwerp'] + 1)
        if not x:
            raise Fout(400, 'vul in waarover je wilt schrijven')
        for naam, w in (('onderwerp', onderwerp), ('doelgroep', doelgroep), ('doel', doel)):
            if w is not None and len(str(w)) > MAX[naam]:
                raise Fout(413, f'{naam} is te lang: {len(str(w))} tekens, maximaal {MAX[naam]}; niets gestart', max=MAX[naam])
        dg, dl = _tekst(doelgroep, MAX['doelgroep']), _tekst(doel, MAX['doel'])

        def maak():
            basis = 'x-' + slugify(x)[:60].strip('-')
            slug, i = basis, 2
            while self.opslag.map(slug).exists():
                slug, i = f'{basis}-{i}', i + 1
            s = {'slug': slug, 'onderwerp': x, 'doelgroep': dg or STANDAARD_DOELGROEP, 'doel': dl or STANDAARD_DOEL,
                 'standaard': {'doelgroep': not dg, 'doel': not dl}, 'poort': self.cfg['poort'], 'wijze': self.cfg['wijze'],
                 'status': 'bezig', 'bezig': None, 'rondes': 0, 'kaarten': [], 'selectie': None, 'laatste_fout': None,
                 'onbekend': None, 'aangemaakt': nu_iso(), 'gewijzigd': nu_iso()}
            with self.opslag.slot(slug):
                tid, bestanden = self._taak(slug, self._invoer(s), op, s)
                bestanden['keuzes.json'] = {'kaarten': {}}
                ant = self._vastleggen(slug, f'topic-generatie gestart: "{x}" -> taak {tid}', op, bestanden,
                                       antwoord={'ok': True, 'sessie': slug, 'taak': tid})
            self.rij.plaats(slug, tid, doel=self)
            return ant
        with self._nieuw_lock:
            return self._reserveer_en_doe(op, None, maak, vingerafdruk(maak))

    def opnieuw(self, slug, op):
        """Nieuwe run in dezelfde sessie (na fout of onbekend, of om de leerbestanden mee te nemen). Kaartkeuzes blijven."""
        def fn():
            s = self.sessie(slug)
            if s.get('bezig'):
                raise Fout(409, 'er loopt al een topic-run voor dit onderwerp')
            tid, bestanden = self._taak(slug, self._invoer(s), op, s)
            ant = self._vastleggen(slug, f'topic-generatie opnieuw -> taak {tid}', op, bestanden, antwoord={'ok': True, 'sessie': slug, 'taak': tid})
            self.rij.plaats(slug, tid, doel=self)
            return ant
        return self._uitvoeren(slug, op, fn)

    # -- takenrij-interface --------------------------------------------------------------------------------------------
    def _zet_taak(self, slug, taak_id, van, wat, wie, **wijzig):
        with self.opslag.slot(slug):
            self.opslag.zeker(slug)
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] not in van:
                return None
            t2 = dict(t, **wijzig)
            bestanden = {f'taken/{taak_id}/taak.json': t2}
            s = self.opslag.lees(slug, 'artikel.json')
            if wijzig.get('status') in ('fout', 'onbekend') and s and s.get('bezig') == taak_id:
                veld = 'laatste_fout' if wijzig['status'] == 'fout' else 'onbekend'
                bestanden['artikel.json'] = dict(s, status=wijzig['status'], bezig=None, gewijzigd=nu_iso(),
                                                 **{veld: {'taak': taak_id, 'reden': wijzig.get('reden')}})
            self._vastleggen(slug, wat, None, bestanden, wie=wie)
            return t2

    def taak_gestart(self, slug, taak_id, sessie):
        return self._zet_taak(slug, taak_id, ('open',), f'taak {taak_id} ({SOORT}) gestart (sessie {sessie})', f'taak:{taak_id}',
                              status='gestart', gestart=nu_iso(), sessie=sessie)

    def taak_extern(self, slug, taak_id):
        return self._zet_taak(slug, taak_id, ('gestart',), f'taak {taak_id} ({SOORT}) extern bezig', f'taak:{taak_id}',
                              status='extern_bezig', extern_sinds=nu_iso())

    def taak_fout(self, slug, taak_id, reden, herstel=False):
        reden = zonder_geheimen(reden)
        return self._zet_taak(slug, taak_id, OPEN_STATUS, f'taak {taak_id} ({SOORT}) fout: {reden[:300]}',
                              'studio (herstel)' if herstel else f'taak:{taak_id}', status='fout', reden=reden, beeindigd=nu_iso())

    def _onbekend(self, slug, taak_id, reden):
        reden = zonder_geheimen(reden)
        return self._zet_taak(slug, taak_id, OPEN_STATUS, f'taak {taak_id} ({SOORT}) onbekend: {reden[:300]}', 'studio (herstel)',
                              status='onbekend', reden=reden)

    def taak_klaar(self, slug, taak_id, herstel=False):
        with self.opslag.slot(slug):
            self.opslag.zeker(slug)
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] not in OPEN_STATUS:
                return None
            uitvoer = self.opslag.pad(slug, f'taken/{taak_id}/uitvoer')
            try:
                ok, waarom = klaar_geldig(uitvoer, t)
                if not ok:
                    raise ValueError(waarom)
                r = json.loads((uitvoer / 'resultaat.json').read_bytes())
                kaarten, geweigerd = kaarten_uit_selectie({'selectie': r['selectie_ruw']})
                if [k['id'] for k in kaarten] != [k['id'] for k in r['kaarten']]:
                    raise ValueError('kaarten in resultaat.json wijken af van de selectie')
            except (OSError, ValueError, KeyError, TypeError) as e:
                return None if herstel else self.taak_fout(slug, taak_id, f'uitvoer onbruikbaar: {type(e).__name__}: {e}')
            s = self.opslag.lees(slug, 'artikel.json')
            sel = r.get('selectie') or {}
            s2 = dict(s, status='klaar', bezig=None, onbekend=None, laatste_fout=None, kaarten=kaarten, rondes=int(s.get('rondes') or 0) + 1,
                      selectie=dict(sel, geweigerd=geweigerd, run=r.get('run')), gewijzigd=nu_iso(), klaar_taak=taak_id)
            t2 = dict(t, status='klaar', reden='KLAAR gevonden na herstart' if herstel else None, beeindigd=nu_iso())
            self._vastleggen(slug, f'taak {taak_id} ({SOORT}) klaar: {len(kaarten)} kaarten'
                                   f' ({sel.get("aangevuld", 0)} aangevuld, poort {sel.get("poort")})', None,
                             {f'taken/{taak_id}/taak.json': t2, 'artikel.json': s2}, wie='studio (herstel)' if herstel else f'taak:{taak_id}')
            return t2

    # -- uitvoerder ----------------------------------------------------------------------------------------------------
    def uitvoerder(self, soort, invoer, uitvoermap, hartslag, cfg, runs_pad=None, taak_id=None, sessie=None, op=None):
        """Draait topics.py (nep: selecteer op een opgenomen run; echt: topics.zsh alles) en schrijft resultaat.json + KLAAR."""
        uit = Path(uitvoermap)
        uit.mkdir(parents=True, exist_ok=True)
        # proefknoppen uit de nep-config van de takenrij (zoals bij de andere taaksoorten): vertraging en een gedwongen fout
        _wacht(float((cfg.get('vertraging') or {}).get(soort, 0) or 0), hartslag, False)
        if (cfg.get('fout') or {}).get(soort):
            raise RuntimeError(str(cfg['fout'][soort]))
        tg = Path(self.cfg['topicgen'])
        naam = invoer['runnaam'] or 'onderwerp'
        doel = uit / 'run' / naam
        if doel.exists():
            shutil.rmtree(doel)
        doel.parent.mkdir(parents=True, exist_ok=True)
        identiteit = {'taak': taak_id, 'op': op, 'sessie': sessie, 'invoer_sha256': invoer_hash(invoer)}
        gemeenschappelijk = ['--poort', invoer['poort'], '--vermijd', invoer['vermijd'], '--meer-zoals-dit', invoer['meer_zoals_dit'],
                             '--selectie-min', '6', '--selectie-max', '10']
        if invoer['wijze'] == 'nep':
            zoek = [Path(x) for x in ([self.cfg['runs']] if isinstance(self.cfg['runs'], str) else self.cfg['runs'])]
            bron = next((d / naam for d in zoek if (d / naam / 'ruw').is_dir() and (d / naam / 'meta.json').is_file()), zoek[0] / naam)
            if not (bron / 'ruw').is_dir() or not (bron / 'meta.json').is_file():
                bekend = sorted({p.name for d in zoek if d.is_dir() for p in d.iterdir() if (p / 'ruw').is_dir()})
                raise RuntimeError(f'geen opgenomen run voor "{invoer["onderwerp"]}" (gezocht: {naam}; opgenomen: {", ".join(bekend) or "geen"}). '
                                   'Op de Mac draait de proef alleen met opgenomen runs; de echte run gaat via topics.zsh (wijze echt)')
            doel.mkdir()
            shutil.copy2(bron / 'meta.json', doel / 'meta.json')
            kopie = ['cp', '-c', '-R', str(bron / 'ruw'), str(doel / 'ruw')] if sys.platform == 'darwin' else None
            if not kopie or subprocess.run(kopie, capture_output=True).returncode != 0:
                shutil.rmtree(doel / 'ruw', ignore_errors=True)
                shutil.copytree(bron / 'ruw', doel / 'ruw')
            try:
                vandaag = json.loads((bron / 'selectie.json').read_text())['datum']
            except (OSError, ValueError, KeyError):
                vandaag = datetime.date.today().isoformat()
            cmd = [sys.executable, '-B', str(tg / 'topics.py'), 'selecteer', '--runs', str(doel), '--vandaag', vandaag,
                   '--gsc', str(uit / 'geen-gsc.sqlite')] + gemeenschappelijk
            kopschrijver = ' + kopschrijver (ruw/koppen.json)' if (bron / 'ruw' / 'koppen.json').is_file() else ''
            engines = [f'opgenomen run {naam} uit {bron.parent} (claude3 + codex2 + Gemini + broncontrole van {vandaag}{kopschrijver}); '
                       'selectie opnieuw gedraaid']
        else:
            cmd = ['zsh', str(tg / 'topics.zsh'), invoer['onderwerp'], '--doelgroep', invoer['doelgroep'], '--doel', invoer['doel'],
                   '--uit', str(doel), '--alleen'] + gemeenschappelijk
            engines = ['claude3', 'codex2', 'gemini', 'broncontrole']
        if runs_pad:
            _regel(runs_pad, {'taak': taak_id, 'soort': soort, 'sessie': sessie, 'engines': engines, 'wijze': invoer['wijze'], 'tijd': time.time()})
        (uit / 'commando.json').write_text(json.dumps({'cmd': cmd}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        eind = time.monotonic() + self.tijdslimiet[SOORT] - 5
        rc = _draai(cmd, uit / 'topics.log', hartslag, eind)
        if rc != 0:
            staart = (uit / 'topics.log').read_text(errors='replace')[-600:]
            raise RuntimeError(f'topics.py exit {rc}: {staart}')
        sel = json.loads((doel / 'selectie.json').read_text(encoding='utf-8'))
        kopschrijver = self._kopschrijver_alsnog(invoer, sel, doel, uit, tg, gemeenschappelijk, hartslag, eind,
                                                 cmd[cmd.index('--vandaag'):cmd.index('--vandaag') + 4] if '--vandaag' in cmd else [])
        if kopschrijver.get('gedraaid'):
            sel = json.loads((doel / 'selectie.json').read_text(encoding='utf-8'))
        kaarten, geweigerd = kaarten_uit_selectie(sel)
        extra = {'selectie.json': schrijf_json(uit / 'selectie.json', sel)}
        shutil.copy2(doel / 'selectie.md', uit / 'selectie.md')
        meta = json.loads((doel / 'meta.json').read_text(encoding='utf-8'))
        resultaat = {'kaarten': kaarten, 'selectie_ruw': sel.get('selectie') or [], 'sessie': sessie,
                     'selectie': {k: sel.get(k) for k in ('poort', 'aangevuld', 'tekort', 'waarschuwing', 'aantal_kandidaten', 'datum',
                                                          'doelgroepvraag_wijze', 'gezakt_per_eis', 'harde_eisen', 'score_eisen')},
                     'run': {'wijze': invoer['wijze'], 'naam': naam, 'meta': meta,
                             'let_op': (None if invoer['wijze'] == 'echt' or (meta.get('doelgroep'), meta.get('doel')) == (invoer['doelgroep'], invoer['doel'])
                                        else f'opgenomen run gemaakt voor doelgroep "{meta.get("doelgroep")}" en doel "{meta.get("doel")}"; '
                                             'een andere doelgroep of een ander doel gaat pas mee in een echte run')}}
        resultaat['selectie']['geweigerd_zonder_bron'] = sum(1 for g in geweigerd if g['reden'] != 'geen korte kop')
        resultaat['selectie']['weggelaten_geen_korte_kop'] = [g for g in geweigerd if g['reden'] == 'geen korte kop']
        resultaat['selectie']['kopschrijver'] = dict(kopschrijver, te_lang=[k['id'] for k in kaarten if k['kop_te_lang']])
        schrijf_resultaat(uit, resultaat, extra=extra, identiteit=identiteit)

    def _kopschrijver_alsnog(self, invoer, sel, doel, uit, tg, gemeenschappelijk, hartslag, eind, dag=()):
        """Kopschrijver (topics.py koppen --runs <run>: selecteren, kopschrijver met de toets, opnieuw selecteren).
        Echt (fix2): claude -p, alleen als er kaarten zonder goedgekeurde korte kop zijn.
        Opgenomen (fix3): altijd, met het opgenomen antwoord van de kopschrijver uit die run (--koppen antwoord), zodat de huidige
        toets (12 woorden, getallen, status, meetgroep) op elke korte kop draait. Geen geld, geen engine.
        Wat daarna geen goedgekeurde korte kop heeft, valt af in kaarten_uit_selectie (zichtbaar geteld). Een mislukte kopschrijver
        is geen taakfout."""
        zonder = zonder_korte_kop(sel)
        uitk = {'zonder_korte_kop': [k['id'] for k in zonder], 'gedraaid': False}
        if invoer['wijze'] == 'echt':
            if not zonder:
                return uitk
            cmd = [sys.executable, '-B', str(tg / 'topics.py'), 'koppen', '--runs', str(doel), '--koppen', 'claude'] + gemeenschappelijk
        else:
            antw = opgenomen_kopantwoord(doel / 'ruw')
            if not antw:
                return dict(uitk, reden='opgenomen run zonder opgenomen antwoord van de kopschrijver')
            cmd = [sys.executable, '-B', str(tg / 'topics.py'), 'koppen', '--runs', str(doel), '--koppen', 'antwoord',
                   '--koppen-antwoord', str(antw)] + list(dag) + gemeenschappelijk
            uitk['antwoord'] = antw.name
        (uit / 'kopschrijver-commando.json').write_text(json.dumps({'cmd': cmd}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        rc = _draai(cmd, uit / 'kopschrijver.log', hartslag, eind)
        return dict(uitk, gedraaid=rc == 0, exit=rc, reden=None if rc == 0 else 'kopschrijver mislukt (zie kopschrijver.log); koppen ongewijzigd')

    # -- kaartacties ---------------------------------------------------------------------------------------------------
    def _kaart(self, slug, kid):
        if not isinstance(kid, str) or not KAART_RE.match(kid):
            raise Fout(400, 'kaart-id ongeldig')
        s = self.sessie(slug)
        k = next((k for k in s.get('kaarten') or [] if k['id'] == kid), None)
        if not k:
            raise Fout(404, f'kaart {kid} hoort niet bij deze sessie')
        keuzes = self.opslag.lees(slug, 'keuzes.json') or {'kaarten': {}}
        return s, k, keuzes, dict(keuzes['kaarten'].get(kid) or {})

    def _leerregel(self, s, k, **extra):
        # werktitel = de kop zoals de engine hem gaf (daarop vergelijkt topics.py de kandidaten); kop = de getoonde, eventueel na de
        # broncontrole gecorrigeerde kop. Geen sleutel 'onderwerp' of 'titel': die zou topics.py in de vergelijkingstekst meenemen.
        return dict({'werktitel': k.get('kop_engine') or k.get('kop_bron') or k['kop'], 'kop': k['kop'], 'kop_bron': k.get('kop_bron') or k['kop'],
                     'invalshoek': k['invalshoek'],
                     'zoekonderwerp': s['onderwerp'], 'bron': k['bron']['url'],
                     'herkomst': 'artikelstudio topic-generator', 'sessie': s['slug'], 'kaart': k['id'], 'tijd': nu_iso()}, **extra)

    def ster(self, slug, op, kid, aan):
        if not isinstance(aan, bool):
            raise Fout(400, 'aan moet true/false zijn')

        def fn():
            s, k, keuzes, kk = self._kaart(slug, kid)
            if kk.get('weg') and aan:
                raise Fout(409, 'deze kaart is weggeklikt; een ster kan niet')
            if bool(kk.get('ster')) == aan:
                return {'ok': True, 'kaart': kid, 'ster': aan, 'ongewijzigd': True}
            leer = weg = None
            if aan and not kk.get('leer_meer'):
                leer = {'pad': self.cfg['leer_meer'], 'regel': self._leerregel(s, k, op=op, soort='meer-zoals-dit')}
                kk['leer_meer'] = {'op': op, 'tijd': nu_iso(), 'pad': self.cfg['leer_meer']}
            elif not aan and kk.get('leer_meer'):
                # fix1 (codex4 NO_GO): ster weg = de positieve leerregel van die ster gaat ook uit meer-zoals-dit.jsonl
                weg = {'pad': kk['leer_meer']['pad'], 'op_regel': kk['leer_meer']['op'], 'op': op}
                kk.pop('leer_meer')
            kk.update(ster=aan, ster_tijd=nu_iso())
            keuzes['kaarten'][kid] = kk
            ant = self._vastleggen(slug, f'kaart {kid} ster {"aan" if aan else "uit"}: {k["kop"][:80]}', op, {'keuzes.json': keuzes},
                                   antwoord={'ok': True, 'kaart': kid, 'ster': aan},
                                   extra={'extern_leren': leer} if leer else {'extern_leren_weg': weg} if weg else None)
            if leer:
                self._schrijf_leer(leer)
            if weg:
                self._haal_leer_weg(weg)
            return ant
        return self._uitvoeren(slug, op, fn)

    def weg(self, slug, op, kid, reden):
        r = _tekst(reden, MAX['reden'] + 1)
        if not r:
            raise Fout(400, 'geef een reden voor ✕ (die gaat naar het leerbestand)')

        def fn():
            s, k, keuzes, kk = self._kaart(slug, kid)
            if kk.get('weg'):
                raise Fout(409, 'deze kaart is al weggeklikt')
            if kk.get('ster'):
                raise Fout(409, 'deze kaart heeft een ster; haal eerst de ster weg')
            leer = {'pad': self.cfg['leer_afgekeurd'], 'regel': self._leerregel(s, k, op=op, reden=r, soort='afgekeurd-onderwerp')}
            kk['weg'] = {'reden': r, 'tijd': nu_iso(), 'op': op, 'pad': self.cfg['leer_afgekeurd']}
            keuzes['kaarten'][kid] = kk
            ant = self._vastleggen(slug, f'kaart {kid} weggeklikt ({r[:80]}): {k["kop"][:80]}', op, {'keuzes.json': keuzes},
                                   antwoord={'ok': True, 'kaart': kid, 'weg': True}, extra={'extern_leren': leer})
            self._schrijf_leer(leer)
            return ant
        return self._uitvoeren(slug, op, fn)

    def naar_onderzoek(self, slug, op, kid):
        """Briefingkaart (C11/C12) met de kaart als bron. Idempotent per kaart: een tweede klik geeft dezelfde briefingkaart."""
        def fn():
            s, k, keuzes, kk = self._kaart(slug, kid)
            if kk.get('weg'):
                raise Fout(409, 'deze kaart is weggeklikt; eerst terughalen kan niet, start een nieuwe run')
            uid = str(uuid.uuid5(uuid.NAMESPACE_URL, f'artikelstudio-topic:{slug}:{kid}'))
            bronzin = k.get('kop_bron') if k.get('kop_bron') and k.get('kop_bron') != k['kop'] else ''
            samenvatting = ' '.join(x for x in (f'Wat de bron zegt: {bronzin}.' if bronzin else '', k['invalshoek'],
                                                f'Dilemma: {k["dilemma"]}' if k.get('dilemma') else '',
                                                f'Waarom nu: {k["waarom_nu"]}' if k['waarom_nu'] else '') if x)
            insp = {'uuid': uid, 'items': [{'titel': k['kop'], 'link': k['bron']['url'], 'samenvatting': samenvatting[:2000]}],
                    'bron': 'topic-generator', 'gemaakt': s.get('gewijzigd', ''), 'ontvangen': nu_iso(),
                    'topic': {'sessie': slug, 'kaart': kid, 'onderwerp': s['onderwerp'], 'marktvraag': k['marktvraag'],
                              'selectielabel': k['selectielabel']}}
            velden = {'vraag': k['kop'], 'invalshoek': k['invalshoek'], 'doelgroep': s['doelgroep'], 'links': k['bron']['url'],
                      'commentaar': f'Uit de topic-generator ("{s["onderwerp"]}").' + (f' Wat de bron zegt: {bronzin}.' if bronzin else '')
                                    + f' Waarom nu: {k["waarom_nu"]}'}
            vinger = hashlib.sha256(f'topic-kaart:{uid}'.encode('utf-8')).hexdigest()
            b = self.studio.nieuw_briefing(f'topic-{uid}', velden, inspiratie=insp, titel=korte_titel(k['kop']), vinger=vinger)
            kk['onderzoek'] = {'slug': b['slug'], 'tijd': nu_iso(), 'op': op}
            keuzes['kaarten'][kid] = kk
            return self._vastleggen(slug, f'kaart {kid} naar onderzoek -> briefingkaart {b["slug"]}', op, {'keuzes.json': keuzes},
                                    antwoord={'ok': True, 'kaart': kid, 'slug': b['slug']})
        return self._uitvoeren(slug, op, fn)

    # -- leerbestanden (append-only, gedeeld met topics.py) ------------------------------------------------------------------
    def _schrijf_leer(self, leer):
        """Eén regel per operatie-id: staat het op-id er al, dan niets (herhaling of herstel)."""
        p = Path(leer['pad']).expanduser()
        with self._leer_lock:
            maak_map(p.parent)
            if p.is_file():
                for r in p.read_text(encoding='utf-8', errors='replace').splitlines():
                    try:
                        if json.loads(r).get('op') == leer['regel']['op']:
                            return False
                    except (ValueError, AttributeError):
                        continue
                if p.stat().st_size and not p.read_bytes().endswith(b'\n'):
                    with open(p, 'ab') as f:       # halve laatste regel van een andere schrijver: eerst afsluiten
                        f.write(b'\n')
            with open(p, 'ab') as f:
                f.write(json.dumps(leer['regel'], ensure_ascii=False).encode('utf-8') + b'\n')
                f.flush()
                os.fsync(f.fileno())
            return True

    def _haal_leer_weg(self, weg):
        """Haal de regel met operatie-id weg['op_regel'] uit het leerbestand (atomisch: tijdelijk bestand + os.replace). Andere regels
        blijven byte-gelijk. Alleen de studio schrijft in de leerbestanden (topics.py leest ze), onder dezelfde _leer_lock."""
        p = Path(weg['pad']).expanduser()
        with self._leer_lock:
            if not p.is_file():
                return False
            regels = p.read_bytes().splitlines(keepends=True)
            blijft = []
            for r in regels:
                try:
                    if json.loads(r).get('op') == weg['op_regel']:
                        continue
                except (ValueError, AttributeError):
                    pass
                blijft.append(r)
            if len(blijft) == len(regels):
                return False
            tmp = p.with_name(p.name + '.tmp-fix1')
            with open(tmp, 'wb') as f:
                f.write(b''.join(blijft))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, p)
            return True

    def _herstel_leren(self):
        """Na een crash tussen WAL en leerbestand: ontbrekende regels aanvullen en ingetrokken sterren (ster weg) weghalen.
        Een regel waarvan de ster later is weggehaald wordt nooit opnieuw geschreven."""
        n = 0
        evs = [ev.get('extra') or {} for slug in self.opslag.slugs() for ev in self.opslag.lees_log(slug)]
        ingetrokken = {x['extern_leren_weg']['op_regel'] for x in evs if x.get('extern_leren_weg')}
        for x in evs:
            leer = x.get('extern_leren')
            if leer and leer['regel'].get('op') not in ingetrokken and self._schrijf_leer(leer):
                n += 1
            if x.get('extern_leren_weg') and self._haal_leer_weg(x['extern_leren_weg']):
                n += 1
        return n

    # -- lezen ---------------------------------------------------------------------------------------------------------
    def stand(self, slug):
        s = self.sessie(slug)
        keuzes = (self.opslag.lees(slug, 'keuzes.json') or {}).get('kaarten', {})
        taken = self.taken(slug)
        return {'sessie': s, 'keuzes': keuzes, 'taken': [{k: t.get(k) for k in ('id', 'status', 'reden', 'aangemaakt', 'beeindigd', 'uitvoerder')}
                                                        for t in taken],
                'leerbestanden': {'afgekeurd': self.cfg['leer_afgekeurd'], 'meer_zoals_dit': self.cfg['leer_meer']}}

    def overzicht(self):
        lijst = []
        for slug in self.opslag.slugs():
            s = self.opslag.lees(slug, 'artikel.json')
            lijst.append({'slug': slug, 'onderwerp': s['onderwerp'], 'status': s['status'], 'kaarten': len(s.get('kaarten') or []),
                          'gewijzigd': s.get('gewijzigd'), 'aangemaakt': s.get('aangemaakt')})
        lijst.sort(key=lambda x: (x['aangemaakt'] or '', x['slug']), reverse=True)
        return {'sessies': lijst, 'wijze': self.cfg['wijze'], 'poort': self.cfg['poort'], 'plafond_reden': self.plafond_reden(),
                'vandaag': self.vandaag_aantal(), 'dagplafond': int(self.cfg['dagplafond'])}
