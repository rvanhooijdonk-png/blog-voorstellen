# -*- coding: utf-8 -*-
"""Artikelstudio fase 1: statusmachine, operaties met operatie-id en taakafhandeling (ontwerp v3 §2, §13.1, §13.3, §13.4).

Elke klik is één operatie met een operatie-id (UUID uit de pagina). Een tweede verzoek met hetzelfde operatie-id
(netwerkretry, dubbelklik) geeft het opgeslagen antwoord terug zonder iets opnieuw te doen. Een nieuwe klik
(nieuw operatie-id) met dezelfde keuzes is een nieuwe, toegestane ronde.
"""
import contextlib
import datetime
import hashlib
import json
import re
import threading
import time
import unicodedata
import uuid

from .opslag import Opslag, nu_iso, vingerafdruk
from .taken import BRIEFING_VAST, ENGINES, ONDERZOEK_ENGINES, TAAKSOORTEN, Takenrij, crash, invoer_hash, klaar_geldig
from .veilig import schoon_blokken, schoon_links, zonder_geheimen

FASEN = ['briefing', 'onderzoek', 'outline', 'schrijven', 'concept', 'live', 'archief']

# §13.1: toegestane overgangen (van, naar) -> trigger. Al het andere geeft 409.
OVERGANGEN = {
    ('briefing', 'onderzoek'): 'taak onderzoek-ronde klaar',
    ('onderzoek', 'outline'): 'akkoord (>= 1 gekozen) + taak outline-maak klaar',
    ('outline', 'schrijven'): 'akkoord (titel gekozen) + taak werkplek-aanmaak klaar',
    ('schrijven', 'concept'): 'Artikel akkoord + taak wp-concept klaar',
    ('concept', 'live'): 'tweede bevestiging + taak wp-live klaar',
    ('onderzoek', 'onderzoek'): 'nieuwe ronde',
    ('outline', 'outline'): 'nieuwe versie',
}
for _f in FASEN[:-1]:
    OVERGANGEN[(_f, 'archief')] = 'knop archief'

KOSTEN = {s: v['kosten'] for s, v in TAAKSOORTEN.items()}
OPEN_STATUS = ('open', 'gestart', 'extern_bezig')

STANDAARD_CONFIG = {
    'max_tegelijk': 2,
    'dagplafond': {'onderzoek-ronde': 6},
    'hartslag_max': 600,
    'tijdslimiet': {'onderzoek-ronde': 1200, 'outline-maak': 600, 'werkplek-aanmaak': 300, 'wp-droogloop': 300, 'briefing-compleet': 600},
}


CLAIM_ID = re.compile(r'^[A-Za-z0-9._:-]{1,64}$')


def schoon_controle(lijst):
    """R31: onzekere cijfers/citaten die een engine markeerde: alleen tekstvelden, begrensd (onvertrouwde inhoud). De claim-id van
    de engine blijft behouden (traceerbaar tot outline en pagina); ontbreekt hij of is hij ongeldig, dan krijgt de claim een vaste
    id uit soort en tekst. Een claim die de engine expliciet zeker noemt (onzeker: false), is geen controlepunt."""
    uit = []
    for p in (lijst if isinstance(lijst, list) else [])[:20]:
        if isinstance(p, dict) and isinstance(p.get('tekst'), str) and p['tekst'].strip() and p.get('onzeker') is not False:
            soort = p.get('soort') if p.get('soort') in ('cijfer', 'citaat') else 'cijfer'
            cid = p.get('claim_id')
            if not (isinstance(cid, str) and CLAIM_ID.match(cid)):
                cid = 'claim-' + hashlib.sha256(f'{soort}\n{p["tekst"]}'.encode('utf-8')).hexdigest()[:12]
            uit.append({'claim_id': cid, 'soort': soort, 'tekst': p['tekst'][:500], 'reden': str(p.get('reden') or '')[:300],
                        'bron': str(p.get('bron') or '')[:300]})
    return uit


def controle_van(it):
    """R31: de controlepunten van één engine-item: de lijst `onzeker` plus elke claim uit `claims` met onzeker: true."""
    return schoon_controle(list(it.get('onzeker') or []) + [c for c in (it.get('claims') or []) if isinstance(c, dict) and c.get('onzeker') is True])


def briefing_basis(b):
    """F2-03: hash van de briefingvelden die "Maak compleet" samenvoegt (keuze X) plus de toevoeging (Y, O)."""
    schoon = {k: (b or {}).get(k) or '' for k in BRIEFING_VAST + ('aanvulling',)}
    return hashlib.sha256(json.dumps(schoon, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


class Fout(Exception):
    def __init__(self, status, melding, **extra):
        super().__init__(melding)
        self.status, self.melding, self.extra = status, melding, extra


def norm(t):
    t = unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


def slugify(t):
    s = re.sub(r'[^a-z0-9]+', '-', norm(t)).strip('-')[:50].strip('-')
    return s or 'artikel'


def nieuw_id():
    return f'it-{uuid.uuid4()}'


def tekst_(waarde, maximum, naam):
    """F1-03: invoer wordt nooit stil afgekapt. Te lang = zichtbaar geweigerd (413); de pagina houdt de invoer."""
    t = '' if waarde is None else str(waarde)
    if len(t) > maximum:
        raise Fout(413, f'{naam} is te lang: {len(t)} tekens, maximaal {maximum}; niet opgeslagen, je tekst blijft staan', max=maximum, lengte=len(t))
    return t


def inhoudshash(obj, weg=('nr', 'overgenomen', '_rev')):
    schoon = {k: v for k, v in obj.items() if k not in weg}
    return hashlib.sha256(json.dumps(schoon, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Studio:
    def __init__(self, wortel, config=None, nep_config=None, wie='richard'):
        cfg = json.loads(json.dumps(STANDAARD_CONFIG))
        for k, v in (config or {}).items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
        self.config = cfg
        self.opslag = Opslag(wortel)
        self.wie = wie
        self._nieuw_lock = threading.Lock()
        self.rij = Takenrij(self, max_tegelijk=cfg['max_tegelijk'], hartslag_max=float(cfg['hartslag_max']),
                            tijdslimiet=cfg['tijdslimiet'], nep_config=nep_config)
        self.herstel_verslag = {}

    # -- opstarten -------------------------------------------------------------------------------------------
    def start(self, rij=True):
        self.herstel_verslag['wal'] = self.opslag.herstel_alles()
        self.herstel_verslag['taken'] = self.herstel_taken()
        if rij:
            self.rij.start()
        return self.herstel_verslag

    def herstel_taken(self):
        """§13.1 + v4 §14.1: een onafgemaakte taak na herstart wordt nooit automatisch opnieuw gestart.
        Compleet KLAAR in de uitvoer = klaar zonder nieuwe uitvoering. Anders: een externe/betaalde taak wordt `onbekend`
        (Richard beslist na controle), een interne taak `fout (herstart)`."""
        uit = []
        for slug in self.opslag.slugs():
            for taak in self.taken(slug):
                if taak['status'] in OPEN_STATUS:
                    klaar, waarom = klaar_geldig(self.opslag.pad(slug, f'taken/{taak["id"]}/uitvoer'), taak)
                    t2 = self.taak_klaar(slug, taak['id'], herstel=True) if klaar else None
                    if t2 and t2['status'] == 'klaar':
                        uitkomst = 'klaar'
                    elif t2:
                        uitkomst = t2['status']
                    elif TAAKSOORTEN.get(taak['soort'], {}).get('extern'):
                        self.taak_onbekend(slug, taak['id'], f'herstart terwijl de taak {taak["status"]} was; uitvoer niet compleet ({waarom})')
                        uitkomst = 'onbekend'
                    else:
                        self.taak_fout(slug, taak['id'], 'herstart', herstel=True)
                        uitkomst = 'fout (herstart)'
                    uit.append({'slug': slug, 'taak': taak['id'], 'was': taak['status'], 'uitkomst': uitkomst})
        return uit

    # -- hulpfuncties ----------------------------------------------------------------------------------------
    def artikel(self, slug):
        a = self.opslag.lees(slug, 'artikel.json')
        if not a:
            raise Fout(404, f'artikel {slug} bestaat niet')
        return a

    def versies(self, slug, soort):
        d = self.opslag.pad(slug, soort)
        if not d.is_dir():
            return []
        return sorted(int(m.group(1)) for p in d.iterdir() if (m := re.match(r'^v(\d+)\.json$', p.name)))

    def versie(self, slug, soort, n=None):
        vs = self.versies(slug, soort)
        if not vs:
            return None
        n = vs[-1] if n is None else int(n)
        if n not in vs:
            raise Fout(404, f'{soort} v{n} bestaat niet')
        return self.opslag.lees(slug, f'{soort}/v{n}.json')

    def taken(self, slug):
        d = self.opslag.pad(slug, 'taken')
        uit = []
        if d.is_dir():
            for p in d.iterdir():
                t = self.opslag.lees(slug, f'taken/{p.name}/taak.json')
                if t:
                    uit.append(t)
        return sorted(uit, key=lambda t: (t['aangemaakt'], t['id']))

    def _eis_rev(self, slug, rel, rev):
        if rev is None:
            raise Fout(400, 'rev ontbreekt')
        huidig = self.opslag.rev(slug, rel)
        if int(rev) != huidig:
            raise Fout(409, f'{rel} is intussen gewijzigd (rev {huidig}, jij had {rev})',
                       rev=huidig, bestand=rel)

    def _overgang(self, artikel, naar):
        van = artikel['fase']
        if (van, naar) not in OVERGANGEN:
            raise Fout(409, f'overgang {van} -> {naar} is niet toegestaan')
        return OVERGANGEN[(van, naar)]

    @contextlib.contextmanager
    def _slot(self, slug):
        """Het artikelslot, met F2-01: staat de stand na een mislukte vastlegging nog open (onzeker), dan wordt de WAL eerst
        afgespeeld, vóór iemand onder dit slot leest, de rev controleert of een nieuwe inhoud samenstelt."""
        with self.opslag.slot(slug):
            self.opslag.zeker(slug)
            yield

    def _uitvoeren(self, slug, op, fn):
        """Idempotent op operatie-id: een bekend op-id geeft het opgeslagen antwoord terug (R12: alleen voor dezelfde klik)."""
        if not isinstance(op, str) or not (8 <= len(op) <= 100):
            raise Fout(400, 'operatie-id (op) ontbreekt of is ongeldig')
        with self._slot(slug):
            return self._met_reservering(op, slug, fn)

    def _herhaald(self, bekend, vinger=None):
        self.opslag.zeker(bekend[0])     # F1-02: een herhaald succes alleen als de stand uit de WAL echt is toegepast
        ev = self.opslag.gebeurtenis(*bekend)
        eerder = ev['extra'].get('vinger')
        if vinger and eerder and eerder != vinger:
            # R12: hetzelfde operatie-id met een andere handeling of andere invoer is geen herhaling: weigeren, niets doen
            raise Fout(409, f'operatie-id {ev["op"]} is al gebruikt voor een andere handeling of andere invoer ({ev["wat"][:80]}); '
                            'niets gedaan', op=ev['op'])
        antwoord = dict(ev['extra'].get('antwoord', {}))
        antwoord['herhaald'] = True
        return antwoord

    def _crash(self, punt):
        crash(punt, self.rij.cfg())

    def _met_reservering(self, op, slug, fn):
        """H02: eerst het bekende antwoord (geheugen of WAL op schijf), anders een atomische reservering (O_EXCL) van het
        operatie-id. Wie de reservering niet krijgt, wacht op de WAL-regel van de winnaar en geeft diens antwoord terug.
        R12: de vingerafdruk van de klik (handeling + invoer) gaat mee in de WAL-regel; een herhaling moet erbij passen."""
        vinger = vingerafdruk(fn)
        bekend = self.opslag.op_bekend(op) or self.opslag.zoek_op(op, slug)
        if bekend:
            return self._herhaald(bekend, vinger)
        res = self.opslag.reserveer(op, slug)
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
            self._crash('na_reservering')       # proefgrens R12: duurzaam gereserveerd, nog niets vastgelegd
            return fn()
        except BaseException:
            if not self.opslag.zoek_op(op, slug):
                res.unlink(missing_ok=True)      # er is niets vastgelegd: dezelfde klik mag opnieuw
            raise
        finally:
            self.opslag.los(op)

    def _vastleggen(self, slug, wat, op, bestanden, antwoord=None, leren=None, wie=None, extra=None):
        extra = dict(extra or {})
        if antwoord is not None:
            antwoord = dict(antwoord)
            antwoord['revs'] = {rel: self.opslag.laatste_rev(slug) + 1 for rel in bestanden}
            extra['antwoord'] = antwoord
        ev = self.opslag.vastleggen(slug, wat, wie or self.wie, op=op, bestanden=bestanden, leren=leren, extra=extra)
        return ev, antwoord

    def vandaag_aantal(self, soort):
        vandaag = datetime.date.today().isoformat()
        n = 0
        for slug in self.opslag.slugs():
            for t in self.taken(slug):
                if t['soort'] == soort and t['aangemaakt'][:10] == vandaag:
                    n += 1
        return n

    def plafond_reden(self, soort):
        plafond = self.config['dagplafond'].get(soort)
        if plafond is not None and self.vandaag_aantal(soort) >= plafond:
            return f'dagplafond bereikt: {self.vandaag_aantal(soort)} van {plafond} x {soort} vandaag (te verzetten in config)'
        return None

    def _nieuwe_taak(self, slug, soort, invoer, op, artikel, vorige=None):
        if soort not in TAAKSOORTEN:
            raise Fout(400, f'onbekende taaksoort {soort!r}; bekend: {", ".join(TAAKSOORTEN)}')
        if not TAAKSOORTEN[soort]['fase1']:
            raise Fout(409, f'taaksoort {soort} bestaat, maar heeft in fase 1 geen uitvoerder (fase 3)')
        reden = self.plafond_reden(soort)
        if reden:
            raise Fout(429, reden)
        tid = f'tk-{uuid.uuid4().hex[:12]}'
        # R15: de invoer is een onveranderlijke snapshot van wat Richard goedkeurde; de takenrij en KLAAR (R17) toetsen deze hash
        taak = {'id': tid, 'soort': soort, 'slug': slug, 'op': op, 'status': 'open', 'reden': None,
                'aangemaakt': datetime.datetime.now().isoformat(timespec='microseconds'), 'gestart': None, 'beeindigd': None,
                'uitvoerder': 'nep', 'kosten': KOSTEN.get(soort, ''), 'vorige': vorige, 'invoer_sha256': invoer_hash(invoer)}
        a = dict(artikel, bezig=tid, bezig_soort=soort, wacht_op='taak', gewijzigd=nu_iso())
        bestanden = {f'taken/{tid}/taak.json': taak, f'taken/{tid}/invoer.json': invoer, 'artikel.json': a}
        return tid, bestanden

    def _vrij(self, artikel, knop):
        if artikel.get('bezig'):
            raise Fout(409, f'{knop}: er loopt al een taak ({artikel.get("bezig_soort")}); wordt gemaakt')
        if artikel.get('onbekend'):
            raise Fout(409, f'{knop}: taak {artikel["onbekend"]["taak"]} heeft een onbekende uitkomst; eerst controleren en beslissen')

    # -- nieuw artikel (briefing) ----------------------------------------------------------------------------
    def _nieuwe_kaart(self, op, titel, maak, vinger=None):
        """Maak een nieuw artikel onder één operatie-id (idempotent, H02-reservering). `maak(slug)` geeft (wat, bestanden,
        antwoord, taak_id of None)."""
        if not isinstance(op, str) or not (8 <= len(op) <= 100):
            raise Fout(400, 'operatie-id (op) ontbreekt of is ongeldig')
        vinger = vinger or vingerafdruk(maak)
        with self._nieuw_lock:
            bekend = self.opslag.op_bekend(op) or self.opslag.zoek_op(op)
            if bekend:
                return self._herhaald(bekend, vinger)
            res = self.opslag.reserveer(op, '')
            if res is None:
                eind = time.monotonic() + 10
                while time.monotonic() < eind:
                    bekend = self.opslag.zoek_op(op)
                    if bekend:
                        return self._herhaald(bekend, vinger)
                    time.sleep(0.05)
                raise Fout(409, f'operatie {op} is al gereserveerd (bezig of afgebroken)')
            self.opslag.vingers[op] = vinger
            try:
                self._crash('na_reservering')
                basis = slugify(titel)
                slug, i = basis, 2
                while self.opslag.map(slug).exists():
                    slug, i = f'{basis}-{i}', i + 1
                with self._slot(slug):
                    wat, bestanden, antwoord, tid = maak(slug)
                    _, antwoord = self._vastleggen(slug, wat, op, bestanden, antwoord=antwoord)
            except BaseException:
                if not self.opslag.zoek_op(op):
                    res.unlink(missing_ok=True)
                raise
            finally:
                self.opslag.los(op)
        if tid:
            self.rij.plaats(slug, tid)
        return antwoord

    def _artikel_basis(self, slug, titel, briefing, bron, **extra):
        return dict({'slug': slug, 'titel': titel, 'briefing': briefing, 'fase': 'briefing', 'wacht_op': 'taak',
                     'bezig': None, 'bezig_soort': None, 'versies': {'onderzoek': 0, 'outline': 0},
                     'wp': {'id': None, 'url': None, 'status': None}, 'aangemaakt': nu_iso(), 'gewijzigd': nu_iso(),
                     'laatste_fout': None, 'bron': bron}, **extra)

    @staticmethod
    def _lege_keuzes():
        return {'keuzes.json': {'items': {}, 'algemeen': '', 'akkoord': None},
                'outline-keuzes.json': {'titel': None, 'commentaar': {}, 'eruit': {}, 'algemeen': '', 'akkoord': None}}

    def nieuw_artikel(self, op, vraag, doel='', taal='nl', bronnen='', titel=''):
        """C01: formulier Nieuw artikel; opslaan start meteen een onderzoek-ronde."""
        vraag = (vraag or '').strip()
        if not vraag:
            raise Fout(400, 'vraag is verplicht')
        if taal not in ('nl', 'en', 'nl+en'):
            raise Fout(400, 'taal moet nl, en of nl+en zijn')
        titel = (titel or '').strip() or vraag[:70]

        def maak(slug):
            briefing = {'vraag': vraag, 'doel': (doel or '').strip(), 'taal': taal, 'bronnen': (bronnen or '').strip()}
            artikel = self._artikel_basis(slug, titel, briefing, 'briefing')
            invoer = {'briefing': briefing, 'ronde': 1, 'bestaande': [], 'afgekeurd': [], 'algemeen': '', 'huidige_versie': 0}
            tid, bestanden = self._nieuwe_taak(slug, 'onderzoek-ronde', invoer, op, artikel)
            bestanden.update(self._lege_keuzes())
            return 'nieuw artikel (briefing) + taak onderzoek-ronde', bestanden, {'ok': True, 'slug': slug, 'taak': tid}, tid
        return self._nieuwe_kaart(op, titel, maak)

    BRIEFING_VELDEN = {'vraag': 2000, 'invalshoek': 2000, 'doelgroep': 1000, 'deelonderwerpen': 4000, 'links': 4000, 'commentaar': 10000,
                       'aanvulling': 4000}

    def nieuw_briefing(self, op, velden, inspiratie=None, titel=None, vinger=None):
        """C11/C12: een briefingkaart in kolom 1, zonder taak (er start niets). Velden: vraag (waarover wil ik schrijven),
        invalshoek, doelgroep, links, commentaar. `inspiratie`: {'uuid', 'items': [{titel, link, samenvatting}], ...} uit
        de gedeelde inbox (C12) of de feed (C13)."""
        velden = velden or {}
        briefing = {'vraag': '', 'invalshoek': '', 'doelgroep': '', 'deelonderwerpen': '', 'links': '', 'commentaar': '', 'aanvulling': '',
                    'doel': '', 'taal': 'nl', 'bronnen': ''}
        for k, n in self.BRIEFING_VELDEN.items():
            v = velden.get(k)
            if v is not None and not isinstance(v, str):
                raise Fout(400, f'{k} moet tekst zijn')
            briefing[k] = tekst_((v or '').strip(), n, k)
        if not briefing['vraag'] and not inspiratie:
            raise Fout(400, 'vul in waarover je wilt schrijven')
        titel = (titel or briefing['vraag'] or 'Nieuw onderwerp')[:70]

        def maak(slug):
            extra = {'wacht_op': 'richard', 'titel_auto': not inspiratie}
            if inspiratie:
                extra['inspiratie'] = inspiratie
            artikel = self._artikel_basis(slug, titel, briefing, 'inspiratie' if inspiratie else 'briefing', **extra)
            bestanden = dict({'artikel.json': artikel}, **self._lege_keuzes())
            wat = (f'briefingkaart uit inspiratie {inspiratie["uuid"]} ({len(inspiratie["items"])} items)' if inspiratie
                   else 'briefingkaart (nieuw onderwerp)')
            return wat, bestanden, {'ok': True, 'slug': slug}, None
        return self._nieuwe_kaart(op, titel, maak, vinger)

    def _briefing_open(self, slug, knop):
        a = self.artikel(slug)
        if a['fase'] != 'briefing' or a['versies'].get('onderzoek'):
            raise Fout(409, f'{knop}: de briefing is al onderzocht (fase {a["fase"]})')
        self._vrij(a, knop)
        return a

    def briefing_wijzig(self, slug, op, rev, veld, waarde):
        """C11: autosave van één briefingveld (rev-controle: 409 bij een oude rev, nooit stil overschrijven)."""
        if veld not in self.BRIEFING_VELDEN:
            raise Fout(400, f'onbekend briefingveld {veld!r}')
        if not isinstance(waarde, str):
            raise Fout(400, 'waarde moet tekst zijn')

        def fn():
            a = self._briefing_open(slug, 'briefing wijzigen')
            self._eis_rev(slug, 'artikel.json', rev)
            b = dict(a['briefing'], **{veld: tekst_(waarde.strip(), self.BRIEFING_VELDEN[veld], veld)})
            a2 = dict(a, briefing=b, gewijzigd=nu_iso())
            if veld == 'vraag' and a.get('titel_auto') and b['vraag']:
                a2['titel'] = b['vraag'][:70]
            v = a.get('voorstel')
            if v:
                # F2-03: het voorstel van "Maak compleet" hoort bij de briefing die de taak kreeg; wijkt die nu af, dan is het
                # voorstel verouderd (Gebruik deze weigert; opnieuw Maak compleet of Verwerp)
                gelijk = v.get('basis') == briefing_basis(b)
                a2['voorstel'] = dict(v, verouderd=None if gelijk else {'tijd': nu_iso(), 'veld': veld})
            _, ant = self._vastleggen(slug, f'briefing: {veld}', op, {'artikel.json': a2}, antwoord={'ok': True, 'veld': veld})
            return ant
        return self._uitvoeren(slug, op, fn)

    def onderzoek_start(self, slug, op, rev):
        """C11: één knop 'Start onderzoek' start de onderzoeksronde via drie engines (C10). Idempotent op operatie-id
        (H01/H02); een tweede start terwijl er een taak loopt of na het onderzoek geeft 409."""
        def fn():
            a = self._briefing_open(slug, 'start onderzoek')
            self._eis_rev(slug, 'artikel.json', rev)
            if a.get('voorstel'):
                raise Fout(409, 'start onderzoek: beslis eerst over het voorstel van "Maak compleet" (Gebruik deze of Verwerp)')
            tid, bestanden = self._onderzoek_taak(slug, a, op)
            _, ant = self._vastleggen(slug, f'start onderzoek -> taak {tid} (drie engines)', op, bestanden,
                                      antwoord={'ok': True, 'slug': slug, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def _onderzoek_taak(self, slug, a, op):
        b = a['briefing']
        if not (b.get('vraag') or a.get('inspiratie')):
            raise Fout(409, 'start onderzoek: vul eerst in waarover je wilt schrijven')
        briefing = {k: v for k, v in b.items() if k != 'aanvulling'}
        if a.get('inspiratie'):
            briefing['inspiratie'] = [dict(x) for x in a['inspiratie']['items']]
        invoer = {'briefing': briefing, 'ronde': 1, 'bestaande': [], 'afgekeurd': [], 'algemeen': '', 'huidige_versie': 0}
        return self._nieuwe_taak(slug, 'onderzoek-ronde', invoer, op, a)

    # -- C15: bijslijpen ("ik koos X, voeg Y en O toe, maak het compleet") --------------------------------------------
    def briefing_compleet(self, slug, op, rev):
        """C15: 'Maak compleet' start één taak (claude3) die de oorspronkelijke keuze en de toevoegingen samenvoegt tot één
        volledige briefing. Er start nog geen onderzoek; het voorstel komt naast de huidige briefing. Idempotent op operatie-id."""
        def fn():
            a = self._briefing_open(slug, 'maak compleet')
            self._eis_rev(slug, 'artikel.json', rev)
            b = a['briefing']
            if not (b.get('aanvulling') or '').strip():
                raise Fout(409, 'maak compleet: vul eerst in wat je wilt toevoegen of veranderen')
            briefing = {k: b.get(k, '') for k in BRIEFING_VAST}
            if a.get('inspiratie'):
                briefing['inspiratie'] = [dict(x) for x in a['inspiratie']['items']]
            invoer = {'briefing': briefing, 'aanvulling': b['aanvulling'], 'artikel_rev': a['_rev']}
            tid, bestanden = self._nieuwe_taak(slug, 'briefing-compleet', invoer, op, a)
            _, ant = self._vastleggen(slug, f'maak compleet -> taak {tid} (claude3)', op, bestanden,
                                      antwoord={'ok': True, 'slug': slug, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def briefing_gebruik(self, slug, op, rev):
        """C15: 'Gebruik deze': de vorige briefing wordt bewaard als versie (briefing/v<n>.json, nooit overschreven), het voorstel
        wordt de briefing en het onderzoek (C10, drie engines) start, alles in één vastlegging. Idempotent op operatie-id."""
        def fn():
            a = self._briefing_open(slug, 'gebruik deze')
            self._eis_rev(slug, 'artikel.json', rev)
            v = a.get('voorstel')
            if not v:
                raise Fout(409, 'gebruik deze: er is geen voorstel (eerst "Maak compleet")')
            if v.get('basis') != briefing_basis(a['briefing']):
                # F2-03: nooit een voorstel overnemen dat op een oudere briefing is gemaakt
                raise Fout(409, 'gebruik deze: je wijzigde de briefing na dit voorstel; het voorstel is gemaakt op de vorige briefing. '
                                'Maak opnieuw compleet of verwerp; er is niets overgenomen en geen onderzoek gestart')
            n = int(a.get('briefing_versies') or 0) + 1
            vorige = {'versie': n, 'briefing': dict(a['briefing']), 'vervangen': nu_iso(), 'door_taak': v['taak'],
                      'aanvulling': a['briefing'].get('aanvulling', '')}
            nieuw = dict(a['briefing'], **v['briefing'], aanvulling='')
            a2 = dict(a, briefing=nieuw, voorstel=None, briefing_versies=n, gewijzigd=nu_iso())
            if a.get('titel_auto') and nieuw.get('vraag'):
                a2['titel'] = nieuw['vraag'][:70]
            tid, bestanden = self._onderzoek_taak(slug, a2, op)
            bestanden[f'briefing/v{n}.json'] = vorige
            _, ant = self._vastleggen(slug, f'gebruik voorstel (briefing v{n} bewaard) -> start onderzoek, taak {tid}', op, bestanden,
                                      antwoord={'ok': True, 'slug': slug, 'taak': tid, 'briefing_versie': n})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def briefing_verwerp(self, slug, op, rev):
        """C15: het voorstel niet gebruiken; de briefing blijft zoals ze was (het voorstel blijft in de taakuitvoer en het log)."""
        def fn():
            a = self._briefing_open(slug, 'verwerp voorstel')
            self._eis_rev(slug, 'artikel.json', rev)
            if not a.get('voorstel'):
                raise Fout(409, 'er is geen voorstel om te verwerpen')
            _, ant = self._vastleggen(slug, f'voorstel van taak {a["voorstel"]["taak"]} verworpen', op,
                                      {'artikel.json': dict(a, voorstel=None, gewijzigd=nu_iso())}, antwoord={'ok': True})
            return ant
        return self._uitvoeren(slug, op, fn)

    # -- onderzoek -------------------------------------------------------------------------------------------
    def _onderzoek_open(self, slug, akkoord=False):
        a = self.artikel(slug)
        k = self.opslag.lees(slug, 'keuzes.json') or {'items': {}, 'algemeen': '', 'akkoord': None}
        if a['fase'] != 'onderzoek':
            raise Fout(409, f'onderzoek kan niet worden gewijzigd in fase {a["fase"]}')
        return a, self._akkoord_open(a, k, 'onderzoek', akkoord)

    @staticmethod
    def _akkoord_open(a, k, wat, akkoord):
        """R22: een geldig akkoord blijft staan zolang er niets wijzigt. Zolang de taak van dat akkoord loopt, wordt niets gewijzigd
        (R15: de taak leest de goedgekeurde snapshot). Loopt er geen taak (bv. de vervolgtaak faalde), dan mag Richard wijzigen: het
        akkoord blijft met al zijn gegevens bewaard, maar wordt zichtbaar 'verouderd' en autoriseert geen vervolgtaak meer (geen
        'opnieuw'); een nieuw akkoord maakt de vervolgstap weer mogelijk. Geeft de keuzes terug zoals ze na deze wijziging horen."""
        akk = k.get('akkoord')
        if not akk or akk.get('verouderd'):
            return k
        if akkoord:
            raise Fout(409, f'{wat} heeft al akkoord op v{akk.get("versie")} en er is niets gewijzigd; gebruik "opnieuw" bij een mislukte taak')
        if a.get('bezig'):
            raise Fout(409, f'{wat} heeft akkoord en de taak van dat akkoord loopt ({a.get("bezig_soort")}); wijzigen kan pas als die klaar is')
        return dict(k, akkoord=dict(akk, verouderd={'tijd': nu_iso(), 'rev': k.get('_rev')}))

    @staticmethod
    def _akkoord_geldig(k):
        return bool((k or {}).get('akkoord')) and not k['akkoord'].get('verouderd')

    def _onderzoek_item(self, slug, iid):
        v = self.versie(slug, 'onderzoek')
        for it in (v or {}).get('items', []):
            if it['id'] == iid:
                return it
        raise Fout(404, f'item {iid} staat niet in de actuele onderzoeksversie')

    def onderzoek_keuze(self, slug, op, rev, iid, gekozen=None, commentaar=None):
        def fn():
            a, k = self._onderzoek_open(slug)
            self._eis_rev(slug, 'keuzes.json', rev)
            self._onderzoek_item(slug, iid)
            items = dict(k['items'])
            ik = dict(items.get(iid, {'gekozen': False, 'commentaar': '', 'weg': None}))
            if ik.get('weg') and gekozen:
                raise Fout(409, 'item is weggeklikt; zet het eerst terug')
            wat = []
            if gekozen is not None:
                ik['gekozen'] = bool(gekozen)
                wat.append('gekozen' if gekozen else 'niet gekozen')
            if commentaar is not None:
                ik['commentaar'] = tekst_(commentaar, 5000, 'commentaar')
                wat.append('commentaar')
            if not wat:
                raise Fout(400, 'niets te wijzigen')
            items[iid] = ik
            _, ant = self._vastleggen(slug, f'onderzoek {iid}: {", ".join(wat)}', op, {'keuzes.json': dict(k, items=items)},
                                      antwoord={'ok': True, 'item': iid, 'keuze': ik})
            return ant
        return self._uitvoeren(slug, op, fn)

    def onderzoek_weg(self, slug, op, rev, iid, reden):
        def fn():
            a, k = self._onderzoek_open(slug)
            self._eis_rev(slug, 'keuzes.json', rev)
            item = self._onderzoek_item(slug, iid)
            r = (reden or '').strip()
            if not r:
                raise Fout(400, 'reden is verplicht bij ✕')
            items = dict(k['items'])
            ik = dict(items.get(iid, {'gekozen': False, 'commentaar': '', 'weg': None}))
            ik['weg'] = {'reden': tekst_(r, 1000, 'reden'), 'datum': nu_iso()}
            ik['gekozen'] = False
            items[iid] = ik
            leren = [{'slug': slug, 'id': iid, 'naam': item['naam'], 'reden': ik['weg']['reden'], 'datum': ik['weg']['datum'],
                      'versie': self.versies(slug, 'onderzoek')[-1], 'soort': 'weg'}]
            _, ant = self._vastleggen(slug, f'onderzoek {iid}: ✕ weg ({r[:60]})', op, {'keuzes.json': dict(k, items=items)},
                                      antwoord={'ok': True, 'item': iid, 'keuze': ik}, leren=leren)
            return ant
        return self._uitvoeren(slug, op, fn)

    def onderzoek_terug(self, slug, op, rev, iid):
        def fn():
            a, k = self._onderzoek_open(slug)
            self._eis_rev(slug, 'keuzes.json', rev)
            item = self._onderzoek_item(slug, iid)
            items = dict(k['items'])
            ik = dict(items.get(iid, {}))
            if not ik.get('weg'):
                raise Fout(409, 'item is niet weggeklikt')
            ik['weg'] = None
            items[iid] = ik
            leren = [{'slug': slug, 'id': iid, 'naam': item['naam'], 'datum': nu_iso(), 'soort': 'teruggezet'}]
            _, ant = self._vastleggen(slug, f'onderzoek {iid}: teruggezet', op, {'keuzes.json': dict(k, items=items)},
                                      antwoord={'ok': True, 'item': iid, 'keuze': ik}, leren=leren)
            return ant
        return self._uitvoeren(slug, op, fn)

    def onderzoek_algemeen(self, slug, op, rev, tekst):
        def fn():
            a, k = self._onderzoek_open(slug)
            self._eis_rev(slug, 'keuzes.json', rev)
            _, ant = self._vastleggen(slug, 'onderzoek: algemeen commentaar', op,
                                      {'keuzes.json': dict(k, algemeen=tekst_(tekst, 10000, 'algemeen commentaar'))}, antwoord={'ok': True})
            return ant
        return self._uitvoeren(slug, op, fn)

    def _gekozen_items(self, slug, k):
        v = self.versie(slug, 'onderzoek') or {'items': []}
        uit = []
        for it in v['items']:
            ik = k['items'].get(it['id'], {})
            if ik.get('gekozen') and not ik.get('weg'):
                uit.append(dict(it, commentaar=ik.get('commentaar', '')))
        return uit

    def onderzoek_nieuwe_ronde(self, slug, op, rev, basis_versie=None, keuzes_rev=None):
        """Nieuwe onderwerpen: de uitvoerder krijgt de bestaande items mét id (behalve weggeklikte) en de weggeklikte
        als 'afgekeurd'. Een oude versie mag de basis zijn; er wordt niets gewist."""
        def fn():
            a, k = self._onderzoek_open(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            if keuzes_rev is not None:      # F1-13: de pagina stuurt de keuzes-rev mee die ze toont
                self._eis_rev(slug, 'keuzes.json', keuzes_rev)
            self._vrij(a, 'nieuwe onderwerpen')
            self._overgang(a, 'onderzoek')
            basis = self.versie(slug, 'onderzoek', basis_versie)
            bestaande, afgekeurd = [], []
            # F1-06: een oudere basis laat actuele keuzes niet vallen. Gekozen of becommentarieerde items uit andere versies en
            # alle weggeklikte items gaan mee (met hun id), naast de items van de basis.
            index = self._item_index(slug)
            ids = [it['id'] for it in basis['items']]
            ids += [i for i, ik in k['items'].items() if i not in ids and i in index and
                    (ik.get('gekozen') or ik.get('weg') or ik.get('commentaar'))]
            for iid in ids:
                it = index.get(iid) or next(x for x in basis['items'] if x['id'] == iid)
                ik = k['items'].get(iid, {})
                if ik.get('weg'):
                    afgekeurd.append({'id': it['id'], 'naam': it['naam'], 'reden': ik['weg']['reden']})
                else:
                    bestaande.append(dict({x: it[x] for x in ('id', 'naam', 'zin', 'labels', 'verdieping', 'bronnen') if x in it},
                                          gekozen=bool(ik.get('gekozen')), commentaar=ik.get('commentaar', '')))
            # R31: elke afkeuring (✕ met reden) en elk herstel (terugzetten) gaat aantoonbaar mee als leerregel; een teruggezet
            # onderwerp draagt dat ook zelf (het telt niet meer als afgekeurd)
            leerregels = [{x: r.get(x) for x in ('id', 'naam', 'soort', 'reden', 'datum', 'versie', 'bron') if r.get(x) is not None}
                          for r in self.opslag.lees_leren(slug) if r.get('soort') in ('weg', 'teruggezet') and not r.get('onderdeel')]
            laatste = {}
            for r in leerregels:
                laatste[r.get('id') or norm(r.get('naam'))] = r['soort']
            for b in bestaande:
                if laatste.get(b['id']) == 'teruggezet':
                    b['teruggezet'] = True
            invoer = {'briefing': a['briefing'], 'ronde': self.versies(slug, 'onderzoek')[-1] + 1, 'basis_versie': basis['versie'],
                      'bestaande': bestaande, 'afgekeurd': afgekeurd, 'leerregels': leerregels, 'algemeen': k.get('algemeen', ''),
                      'huidige_versie': self.versies(slug, 'onderzoek')[-1]}
            tid, bestanden = self._nieuwe_taak(slug, 'onderzoek-ronde', invoer, op, a)
            if k.get('akkoord'):
                bestanden['keuzes.json'] = k      # R22: het akkoord is hiermee verouderd (bewaard, gemarkeerd)
            _, ant = self._vastleggen(slug, f'nieuwe onderwerpen (basis v{basis["versie"]}) -> taak {tid}', op, bestanden,
                                      antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def _item_index(self, slug, soort='onderzoek'):
        """id -> element uit de NIEUWSTE versie waarin het voorkomt (items; voor outline: titels en onderdelen)."""
        uit = {}
        for n in self.versies(slug, soort):
            v = self.opslag.lees(slug, f'{soort}/v{n}.json') or {}
            for x in v.get('items', []) + v.get('titels', []) + v.get('onderdelen', []):
                uit[x['id']] = x
        return uit

    def onderzoek_akkoord(self, slug, op, rev):
        def fn():
            a, k = self._onderzoek_open(slug, akkoord=True)
            self._eis_rev(slug, 'keuzes.json', rev)
            self._vrij(a, 'akkoord')
            gekozen = self._gekozen_items(slug, k)
            if not gekozen:
                raise Fout(409, 'akkoord vereist minstens één gekozen item')
            versie = self.versies(slug, 'onderzoek')[-1]
            invoer = {'briefing': a['briefing'], 'ronde': 1, 'onderzoek_versie': versie, 'gekozen': gekozen,
                      'algemeen': k.get('algemeen', ''), 'huidige_versie': (self.versies(slug, 'outline') or [0])[-1]}
            tid, bestanden = self._nieuwe_taak(slug, 'outline-maak', invoer, op, a)
            # R22: het akkoord legt versie, revisie en tijd vast, plus de taak en de hash van de goedgekeurde invoer
            k2 = dict(k, akkoord={'tijd': nu_iso(), 'versie': versie, 'rev': k['_rev'], 'gekozen': [g['id'] for g in gekozen],
                                  'taak': tid, 'invoer_sha256': bestanden[f'taken/{tid}/taak.json']['invoer_sha256']})
            if k.get('akkoord'):        # R22: het verouderde akkoord blijft bewaard
                k2['akkoord_eerder'] = list(k.get('akkoord_eerder') or []) + [k['akkoord']]
            bestanden['keuzes.json'] = k2
            _, ant = self._vastleggen(slug, f'akkoord onderzoek v{versie} ({len(gekozen)} gekozen) -> taak {tid}', op, bestanden,
                                      antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    # -- outline ---------------------------------------------------------------------------------------------
    def _outline_open(self, slug, akkoord=False):
        a = self.artikel(slug)
        k = self.opslag.lees(slug, 'outline-keuzes.json') or {'titel': None, 'commentaar': {}, 'eruit': {}, 'algemeen': '', 'akkoord': None}
        if a['fase'] != 'outline':
            raise Fout(409, f'outline kan niet worden gewijzigd in fase {a["fase"]}')
        return a, self._akkoord_open(a, k, 'outline', akkoord)

    def _outline_ids(self, slug):
        v = self.versie(slug, 'outline') or {'titels': [], 'onderdelen': []}
        return {t['id'] for t in v['titels']}, {o['id'] for o in v['onderdelen']}

    def outline_titel(self, slug, op, rev, iid):
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            titels, _ = self._outline_ids(slug)
            if iid not in titels:
                raise Fout(404, f'titel {iid} staat niet in de actuele outline')
            _, ant = self._vastleggen(slug, f'outline: titel {iid} gekozen', op, {'outline-keuzes.json': dict(k, titel=iid)},
                                      antwoord={'ok': True, 'titel': iid})
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_commentaar(self, slug, op, rev, iid, tekst):
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            titels, onderdelen = self._outline_ids(slug)
            if iid not in onderdelen and iid != 'titel':
                raise Fout(404, f'onderdeel {iid} staat niet in de actuele outline')
            c = dict(k['commentaar'])
            c[iid] = tekst_(tekst, 5000, 'commentaar')
            _, ant = self._vastleggen(slug, f'outline: commentaar {iid}', op, {'outline-keuzes.json': dict(k, commentaar=c)},
                                      antwoord={'ok': True})
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_eruit(self, slug, op, rev, iid, reden):
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            _, onderdelen = self._outline_ids(slug)
            if iid not in onderdelen:
                raise Fout(404, f'onderdeel {iid} staat niet in de actuele outline')
            r = (reden or '').strip()
            if not r:
                raise Fout(400, 'reden is verplicht bij ✕')
            e = dict(k['eruit'])
            e[iid] = {'reden': tekst_(r, 1000, 'reden'), 'datum': nu_iso()}
            kop = next((o.get('kop', '') for o in self.versie(slug, 'outline')['onderdelen'] if o['id'] == iid), '')
            leren = [{'slug': slug, 'id': iid, 'naam': kop, 'reden': e[iid]['reden'], 'datum': e[iid]['datum'],
                      'versie': self.versies(slug, 'outline')[-1], 'soort': 'eruit'}]
            _, ant = self._vastleggen(slug, f'outline: {iid} ✕ eruit ({r[:60]})', op, {'outline-keuzes.json': dict(k, eruit=e)},
                                      antwoord={'ok': True}, leren=leren)
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_terug(self, slug, op, rev, iid):
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            if iid not in k['eruit']:
                raise Fout(409, 'onderdeel staat niet op eruit')
            e = dict(k['eruit'])
            del e[iid]
            kop = next((o.get('kop', '') for o in self.versie(slug, 'outline')['onderdelen'] if o['id'] == iid), '')
            leren = [{'slug': slug, 'id': iid, 'naam': kop, 'datum': nu_iso(), 'soort': 'teruggezet', 'onderdeel': True}]
            _, ant = self._vastleggen(slug, f'outline: {iid} teruggezet', op, {'outline-keuzes.json': dict(k, eruit=e)},
                                      antwoord={'ok': True}, leren=leren)
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_algemeen(self, slug, op, rev, tekst):
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            _, ant = self._vastleggen(slug, 'outline: algemeen commentaar', op,
                                      {'outline-keuzes.json': dict(k, algemeen=tekst_(tekst, 10000, 'algemeen commentaar'))}, antwoord={'ok': True})
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_opnieuw(self, slug, op, rev, basis_versie=None, keuzes_rev=None):
        """Maak opnieuw / nieuwe versie: krijgt de volledige actuele keuzes en het commentaar mee (§13.3)."""
        def fn():
            a, k = self._outline_open(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            if keuzes_rev is not None:      # F1-13
                self._eis_rev(slug, 'outline-keuzes.json', keuzes_rev)
            self._vrij(a, 'maak opnieuw')
            self._overgang(a, 'outline')
            basis = self.versie(slug, 'outline', basis_versie)
            bestaande = {'titels': [dict(t) for t in basis['titels']],
                         'onderdelen': [dict(o) for o in basis['onderdelen'] if o['id'] not in k['eruit']]}
            # F1-06: een oudere basis laat de gekozen titel en becommentarieerde onderdelen uit latere versies niet vallen
            index = self._item_index(slug, 'outline')
            nieuwste = self.versie(slug, 'outline')
            t_ids = {t['id'] for t in bestaande['titels']}
            o_ids = {o['id'] for o in bestaande['onderdelen']}
            if k.get('titel') and k['titel'] not in t_ids and k['titel'] in index:
                bestaande['titels'].append(dict(index[k['titel']]))
            for o in nieuwste['onderdelen']:
                if o['id'] not in o_ids and o['id'] not in k['eruit'] and k['commentaar'].get(o['id']):
                    bestaande['onderdelen'].append(dict(o))
            invoer = {'briefing': a['briefing'], 'ronde': self.versies(slug, 'outline')[-1] + 1, 'basis_versie': basis['versie'],
                      'bestaande': bestaande, 'keuzes': {x: k[x] for x in ('titel', 'commentaar', 'eruit', 'algemeen')},
                      'eruit': [{'id': i, 'kop': next((o['kop'] for o in basis['onderdelen'] if o['id'] == i), ''), **v}
                                for i, v in k['eruit'].items()],
                      'huidige_versie': self.versies(slug, 'outline')[-1]}
            tid, bestanden = self._nieuwe_taak(slug, 'outline-maak', invoer, op, a)
            if k.get('akkoord'):
                bestanden['outline-keuzes.json'] = k      # R22: het akkoord is hiermee verouderd (bewaard, gemarkeerd)
            _, ant = self._vastleggen(slug, f'outline maak opnieuw (basis v{basis["versie"]}) -> taak {tid}', op, bestanden,
                                      antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def outline_akkoord(self, slug, op, rev):
        def fn():
            a, k = self._outline_open(slug, akkoord=True)
            self._eis_rev(slug, 'outline-keuzes.json', rev)
            self._vrij(a, 'akkoord')
            if not k.get('titel'):
                raise Fout(409, 'akkoord vereist een gekozen titel')
            versie = self.versies(slug, 'outline')[-1]
            data = self.opslag.pad(slug, f'outline/v{versie}.json').read_bytes()
            titel = next((t['tekst'] for t in self.versie(slug, 'outline')['titels'] if t['id'] == k['titel']), '')
            if not (titel or '').strip():     # F1-06: alleen een bestaande, niet-lege titel uit de actuele outline
                raise Fout(409, f'akkoord vereist een gekozen titel uit de actuele outline v{versie}; kies opnieuw')
            invoer = {'outline_versie': versie, 'outline_sha256': hashlib.sha256(data).hexdigest(), 'titel': titel}
            tid, bestanden = self._nieuwe_taak(slug, 'werkplek-aanmaak', invoer, op, a)
            k2 = dict(k, akkoord={'tijd': nu_iso(), 'versie': versie, 'rev': k['_rev'], 'titel': k['titel'], 'taak': tid,
                                  'invoer_sha256': bestanden[f'taken/{tid}/taak.json']['invoer_sha256']})
            if k.get('akkoord'):        # R22: het verouderde akkoord blijft bewaard
                k2['akkoord_eerder'] = list(k.get('akkoord_eerder') or []) + [k['akkoord']]
            bestanden['outline-keuzes.json'] = k2
            _, ant = self._vastleggen(slug, f'akkoord outline v{versie} (titel {k["titel"]}) -> taak {tid}', op, bestanden,
                                      antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    # -- archief en opnieuw ----------------------------------------------------------------------------------
    def archiveer(self, slug, op, rev):
        def fn():
            a = self.artikel(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            self._overgang(a, 'archief')
            a2 = dict(a, fase='archief', wacht_op=None, vorige_fase=a['fase'], gewijzigd=nu_iso())
            _, ant = self._vastleggen(slug, f'archief (vanuit {a["fase"]})', op, {'artikel.json': a2},
                                      antwoord={'ok': True, 'fase': 'archief'})
            return ant
        return self._uitvoeren(slug, op, fn)

    def taak_nieuw(self, slug, op, rev, soort):
        """Losse taak op knop. In fase 1 alleen wp-droogloop (gratis, schrijft niets extern) vanaf de fase schrijven."""
        def fn():
            a = self.artikel(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            if soort not in TAAKSOORTEN:
                raise Fout(400, f'onbekende taaksoort {soort!r}; bekend: {", ".join(TAAKSOORTEN)}')
            if soort != 'wp-droogloop':
                raise Fout(409, f'taaksoort {soort} start niet los via deze knop' +
                           ('' if TAAKSOORTEN[soort]['fase1'] else ' (fase 3)'))
            if a['fase'] not in ('schrijven', 'concept', 'live'):
                raise Fout(409, f'wp-droogloop kan pas vanaf de fase schrijven (nu {a["fase"]})')
            self._vrij(a, 'wp-droogloop')
            ok = self.opslag.lees(slug, 'outline-keuzes.json') or {}
            titel = next((t['tekst'] for t in (self.versie(slug, 'outline') or {}).get('titels', [])
                          if t['id'] == ok.get('titel')), a['titel'])
            invoer = {'titel': titel, 'slug': slug, 'taal': a['briefing'].get('taal')}
            tid, bestanden = self._nieuwe_taak(slug, soort, invoer, op, a)
            _, ant = self._vastleggen(slug, f'taak {soort} -> {tid}', op, bestanden, antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def taak_opnieuw(self, slug, op, rev, taak_id):
        """'opnieuw (kost X)': een nieuwe taak met dezelfde invoer; nooit automatisch."""
        def fn():
            a = self.artikel(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            self._vrij(a, 'opnieuw')
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t:
                raise Fout(404, f'taak {taak_id} bestaat niet')
            if t['status'] != 'fout':
                raise Fout(409, f'taak {taak_id} is {t["status"]}, alleen een fout-taak kan opnieuw')
            if a['fase'] == 'archief':
                raise Fout(409, 'artikel staat in het archief')
            # F1-15: alleen de laatst mislukte taak van dit artikel, en alleen zolang de fase bij de taaksoort past
            if (a.get('laatste_fout') or {}).get('taak') != taak_id:
                raise Fout(409, f'taak {taak_id} is niet de laatst mislukte taak van dit artikel; niets opnieuw gestart')
            if not self._past_bij_fase(slug, a, t['soort']):
                raise Fout(409, f'taak {taak_id} ({t["soort"]}) past niet meer bij de fase {a["fase"]}; niets opnieuw gestart')
            akk = (self.opslag.lees(slug, 'keuzes.json' if t['soort'] == 'outline-maak' else 'outline-keuzes.json') or {}).get('akkoord')
            volgt_op_akkoord = (t['soort'] == 'outline-maak' and a['fase'] == 'onderzoek') or t['soort'] == 'werkplek-aanmaak'
            if volgt_op_akkoord and akk and akk.get('verouderd'):
                # R22: na een wijziging is het akkoord verouderd; het autoriseert geen vervolgtaak voor de gewijzigde inhoud
                raise Fout(409, f'akkoord verouderd: de keuzes zijn na het akkoord van {akk.get("tijd")} gewijzigd; geef eerst opnieuw '
                                'akkoord. Niets opnieuw gestart')
            if volgt_op_akkoord and akk and t.get('invoer_sha256') != akk.get('invoer_sha256'):
                raise Fout(409, f'taak {taak_id} hoort niet bij het geldige akkoord (andere invoer-hash); niets opnieuw gestart')
            invoer = self.opslag.lees(slug, f'taken/{taak_id}/invoer.json')
            invoer = {x: y for x, y in invoer.items() if x != '_rev'}
            if t.get('invoer_sha256') and invoer_hash(invoer) != t['invoer_sha256']:
                # R22: opnieuw voert exact de goedgekeurde snapshot uit; een gewijzigde invoer autoriseert geen nieuwe taak
                raise Fout(409, f'taak {taak_id}: de invoer wijkt af van de goedgekeurde snapshot (invoer-hash); niets opnieuw gestart')
            tid, bestanden = self._nieuwe_taak(slug, t['soort'], invoer, op, a, vorige=taak_id)
            _, ant = self._vastleggen(slug, f'opnieuw: taak {taak_id} -> {tid} ({t["kosten"]})', op, bestanden,
                                      antwoord={'ok': True, 'taak': tid})
            self.rij.plaats(slug, tid)
            return ant
        return self._uitvoeren(slug, op, fn)

    def _past_bij_fase(self, slug, a, soort):
        k = self.opslag.lees(slug, 'keuzes.json') or {}
        ok = self.opslag.lees(slug, 'outline-keuzes.json') or {}
        if soort == 'onderzoek-ronde':
            return a['fase'] in ('briefing', 'onderzoek') and not self._akkoord_geldig(k)
        if soort == 'outline-maak':
            return (a['fase'] == 'onderzoek' and bool(k.get('akkoord'))) or (a['fase'] == 'outline' and not self._akkoord_geldig(ok))
        if soort == 'werkplek-aanmaak':
            return a['fase'] == 'outline' and bool(ok.get('akkoord'))
        if soort == 'briefing-compleet':
            return a['fase'] == 'briefing' and not a['versies'].get('onderzoek')
        return a['fase'] in ('schrijven', 'concept', 'live')

    # -- taakstatus (door de takenrij) -----------------------------------------------------------------------
    def taak_gestart(self, slug, taak_id, sessie):
        """open -> gestart (de takenrij heeft de taak opgepakt; de uitvoerder is nog niet aangeroepen)."""
        with self._slot(slug):
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] != 'open':
                return None
            t2 = dict(t, status='gestart', gestart=nu_iso(), sessie=sessie)
            self._vastleggen(slug, f'taak {taak_id} ({t["soort"]}) gestart (sessie {sessie})', None,
                             {f'taken/{taak_id}/taak.json': t2}, wie=f'taak:{taak_id}')
            return t2

    def taak_extern(self, slug, taak_id):
        """gestart -> extern_bezig, vastgelegd vóór de aanroep van de (betaalde) uitvoerder."""
        with self._slot(slug):
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] != 'gestart':
                return None
            t2 = dict(t, status='extern_bezig', extern_sinds=nu_iso())
            self._vastleggen(slug, f'taak {taak_id} ({t["soort"]}) extern bezig (sessie {t.get("sessie")})', None,
                             {f'taken/{taak_id}/taak.json': t2}, wie=f'taak:{taak_id}')
            return t2

    def taak_onbekend(self, slug, taak_id, reden):
        """v4 §14.1: na een crash is de uitkomst van een externe taak onbekend; er wordt niets opnieuw gestart."""
        with self._slot(slug):
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] not in OPEN_STATUS:
                return None
            reden = zonder_geheimen(reden)
            t2 = dict(t, status='onbekend', reden=reden, was=t['status'])
            bestanden = {f'taken/{taak_id}/taak.json': t2}
            a = self.opslag.lees(slug, 'artikel.json')
            if a and a.get('bezig') == taak_id:
                bestanden['artikel.json'] = dict(a, bezig=None, bezig_soort=None, wacht_op='richard' if a['fase'] != 'archief' else None,
                                                 onbekend={'taak': taak_id, 'soort': t['soort'], 'reden': reden,
                                                           'was': t['status']}, gewijzigd=nu_iso())
            self._vastleggen(slug, f'taak {taak_id} ({t["soort"]}) onbekend: {reden}', None, bestanden, wie='studio (herstel)')
            return t2

    def taak_beslis(self, slug, op, rev, taak_id, besluit):
        """'controleer en beslis' voor een onbekende taak: 'controleer' (KLAAR compleet -> klaar) of 'mislukt' (-> fout,
        daarna eventueel 'opnieuw (kost X)'). Nooit automatisch herhalen."""
        if besluit not in ('controleer', 'mislukt'):
            raise Fout(400, "besluit moet 'controleer' of 'mislukt' zijn")

        def fn():
            self.artikel(slug)
            self._eis_rev(slug, 'artikel.json', rev)
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t:
                raise Fout(404, f'taak {taak_id} bestaat niet')
            if t['status'] != 'onbekend':
                raise Fout(409, f'taak {taak_id} is {t["status"]}, niet onbekend')
            if besluit == 'controleer':
                ok, waarom = klaar_geldig(self.opslag.pad(slug, f'taken/{taak_id}/uitvoer'), t)
                if not ok:
                    raise Fout(409, f'controle: geen complete uitvoer ({waarom}); de uitkomst blijft onbekend')
                t2 = self.taak_klaar(slug, taak_id, herstel=True, van=('onbekend',), op=op)
                return {'ok': True, 'taak': taak_id, 'status': t2['status'] if t2 else None}
            t2 = self._fout_binnen_slot(slug, dict(t), 'onbekend; door Richard als mislukt gemarkeerd', False, op=op)
            return {'ok': True, 'taak': taak_id, 'status': t2['status']}
        return self._uitvoeren(slug, op, fn)

    def taak_fout(self, slug, taak_id, reden, herstel=False):
        with self._slot(slug):
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] not in OPEN_STATUS:
                return None
            reden = zonder_geheimen(reden)
            t2 = dict(t, status='fout', reden=reden, beeindigd=nu_iso())
            bestanden = {f'taken/{taak_id}/taak.json': t2}
            a = self.opslag.lees(slug, 'artikel.json')
            if a and a.get('bezig') == taak_id:
                bestanden['artikel.json'] = dict(a, bezig=None, bezig_soort=None,
                                                 wacht_op='richard' if a['fase'] != 'archief' else None,
                                                 laatste_fout={'taak': taak_id, 'soort': t['soort'], 'reden': reden,
                                                               'kosten': t['kosten']}, gewijzigd=nu_iso())
            self._vastleggen(slug, f'taak {taak_id} ({t["soort"]}) fout: {reden}', None, bestanden,
                             wie='studio (herstel)' if herstel else f'taak:{taak_id}')
            return t2

    def taak_klaar(self, slug, taak_id, herstel=False, van=OPEN_STATUS, op=None):
        with self._slot(slug):
            t = self.opslag.lees(slug, f'taken/{taak_id}/taak.json')
            if not t or t['status'] not in van:
                return None
            uitvoer = self.opslag.pad(slug, f'taken/{taak_id}/uitvoer')
            try:
                ok, reden = klaar_geldig(uitvoer, t)
                if not ok:
                    raise Fout(500, reden)
                resultaat = json.loads((uitvoer / 'resultaat.json').read_bytes())
                a = self.opslag.lees(slug, 'artikel.json')
                if a and a['fase'] == 'archief':
                    # R19: een late uitkomst wijzigt de actuele artikelinhoud niet; de uitvoer blijft bewaard als 'niet toegepast'
                    bestanden, leren, wat, toepassing = self._niet_toepassen(slug, t, a)
                else:
                    bestanden, leren, wat = self._verwerk_resultaat(slug, t, resultaat)
                    toepassing = {'toegepast': True}
            except Fout as e:
                toepassing = {'toegepast': False, 'reden': e.melding} if e.status == 409 else None
                return self._fout_binnen_slot(slug, t, e.melding, herstel, op=op, toepassing=toepassing)
            except (OSError, ValueError, KeyError, TypeError) as e:
                return self._fout_binnen_slot(slug, t, f'uitvoer onbruikbaar: {type(e).__name__}: {e}', herstel, op=op)
            reden = None
            if herstel:
                reden = 'KLAAR gevonden na herstart' if t['status'] != 'onbekend' else 'na controle door Richard: KLAAR compleet'
            t2 = dict(t, status='klaar', reden=reden, beeindigd=nu_iso(), toepassing=toepassing)
            bestanden[f'taken/{taak_id}/taak.json'] = t2
            if t['status'] == 'onbekend' and 'artikel.json' in bestanden:
                bestanden['artikel.json'] = dict(bestanden['artikel.json'], onbekend=None)
            antwoord = {'ok': True, 'taak': taak_id, 'status': 'klaar'} if op else None
            self._vastleggen(slug, f'taak {taak_id} ({t["soort"]}) klaar: {wat}', op, bestanden, leren=leren, antwoord=antwoord,
                             wie='studio (herstel)' if herstel else f'taak:{taak_id}')
            return t2

    def _fout_binnen_slot(self, slug, t, reden, herstel, op=None, toepassing=None):
        reden = zonder_geheimen(reden)
        t2 = dict(t, status='fout', reden=reden, beeindigd=nu_iso())
        if toepassing:
            t2['toepassing'] = dict(toepassing, reden=zonder_geheimen(toepassing.get('reden', '')))
        bestanden = {f'taken/{t["id"]}/taak.json': t2}
        a = self.opslag.lees(slug, 'artikel.json')
        if a and (a.get('bezig') == t['id'] or (a.get('onbekend') or {}).get('taak') == t['id']):
            bestanden['artikel.json'] = dict(a, bezig=None, bezig_soort=None, wacht_op='richard' if a['fase'] != 'archief' else None,
                                             onbekend=None, gewijzigd=nu_iso(),
                                             laatste_fout={'taak': t['id'], 'soort': t['soort'], 'reden': reden, 'kosten': t['kosten']})
        antwoord = {'ok': True, 'taak': t['id'], 'status': 'fout'} if op else None
        self._vastleggen(slug, f'taak {t["id"]} ({t["soort"]}) fout: {reden}', op, bestanden, antwoord=antwoord,
                         wie='studio (herstel)' if herstel else f'taak:{t["id"]}')
        return t2

    def _verwerk_resultaat(self, slug, taak, resultaat):
        a = self.opslag.lees(slug, 'artikel.json')
        invoer = self.opslag.lees(slug, f'taken/{taak["id"]}/invoer.json')
        soort = taak['soort']
        bestanden, leren = {}, []
        a2 = dict(a, gewijzigd=nu_iso(), laatste_fout=None)
        if a.get('bezig') == taak['id']:
            a2.update(bezig=None, bezig_soort=None, wacht_op='richard')
        oud = self._verouderd(slug, taak, invoer)
        if oud:
            raise Fout(409, f'{oud}; niet toegepast (bewaard in taken/{taak["id"]}/uitvoer)')
        engines = self._eis_engines(slug, taak, resultaat)
        if soort == 'onderzoek-ronde':
            n = (self.versies(slug, 'onderzoek') or [0])[-1] + 1
            items, gefilterd = self._onderzoek_items(slug, invoer, resultaat)
            bestanden[f'onderzoek/v{n}.json'] = {'versie': n, 'gemaakt': nu_iso(), 'bron': f'taak:{taak["id"]}',
                                                 'basis_versie': invoer.get('basis_versie'), 'uitvoerder': 'nep',
                                                 'invoer_sha256': taak.get('invoer_sha256'),
                                                 'engines': engines, 'samenvoeging': resultaat.get('samenvoeging'),
                                                 'herkomst': self._herkomst(items, resultaat),
                                                 'items': items, 'geweerd': gefilterd}
            a2['versies'] = dict(a['versies'], onderzoek=n)
            if a['fase'] == 'briefing':
                self._overgang(a, 'onderzoek')
                a2['fase'] = 'onderzoek'
            wat = f'onderzoek v{n} ({len(items)} items, {len(gefilterd)} geweerd)'
            for g in gefilterd:
                leren.append({'slug': slug, 'naam': g['naam'], 'soort': 'geweerd', 'reden': g['reden'], 'versie': n})
        elif soort == 'outline-maak':
            n = (self.versies(slug, 'outline') or [0])[-1] + 1
            titels, onderdelen = self._outline_items(slug, invoer, resultaat)
            controlepunten = self._controlepunten(slug, onderdelen)
            bestanden[f'outline/v{n}.json'] = {'versie': n, 'gemaakt': nu_iso(), 'bron': f'taak:{taak["id"]}',
                                               'basis_versie': invoer.get('basis_versie'),
                                               'onderzoek_versie': invoer.get('onderzoek_versie'), 'uitvoerder': 'nep',
                                               'invoer_sha256': taak.get('invoer_sha256'),
                                               'engines': engines, 'controlepunten': controlepunten,
                                               'titels': titels, 'onderdelen': onderdelen}
            a2['versies'] = dict(a['versies'], outline=n)
            if a['fase'] == 'onderzoek':
                k = self.opslag.lees(slug, 'keuzes.json') or {}
                if not self._akkoord_geldig(k):
                    raise Fout(409, 'onderzoek -> outline zonder geldig akkoord (geen of verouderd akkoord)')
                self._overgang(a, 'outline')
                a2['fase'] = 'outline'
            wat = f'outline v{n} ({len(titels)} titels, {len(onderdelen)} onderdelen)'
        elif soort == 'werkplek-aanmaak':
            # R15: de werkplek-bron verwijst naar exact de goedgekeurde outline (versie + sha256 uit de invoer van de taak)
            if (resultaat.get('outline_versie'), resultaat.get('outline_sha256')) != (invoer.get('outline_versie'), invoer.get('outline_sha256')):
                raise Fout(500, 'werkplek-bron hoort niet bij de goedgekeurde outline (versie of sha256 wijkt af van de invoer)')
            bestanden['werkplek/outline-bron.json'] = dict(resultaat, invoer_sha256=taak.get('invoer_sha256'))
            if a['fase'] == 'outline':
                ok = self.opslag.lees(slug, 'outline-keuzes.json') or {}
                if not self._akkoord_geldig(ok):
                    raise Fout(409, 'outline -> schrijven zonder geldig akkoord (geen of verouderd akkoord)')
                self._overgang(a, 'schrijven')
                a2['fase'] = 'schrijven'
            wat = f'werkplek-bron outline v{resultaat.get("outline_versie")}'
        elif soort == 'briefing-compleet':
            nb = resultaat.get('briefing')
            if not isinstance(nb, dict) or not all(isinstance(nb.get(k), str) for k in BRIEFING_VAST):
                raise Fout(500, f'uitvoerder gaf geen volledige briefing ({", ".join(BRIEFING_VAST)})')
            if a['fase'] != 'briefing' or a['versies'].get('onderzoek'):
                raise Fout(409, f'verouderd voorstel: het artikel is al in fase {a["fase"]}; niet toegepast')
            for k in BRIEFING_VAST:
                tekst_(nb[k], self.BRIEFING_VELDEN[k], k)
            basis = briefing_basis(dict(invoer.get('briefing') or {}, aanvulling=invoer.get('aanvulling', '')))
            if basis != briefing_basis(a['briefing']):
                raise Fout(409, 'verouderd voorstel: de briefing is gewijzigd sinds Maak compleet; niet toegepast')
            a2['voorstel'] = {'taak': taak['id'], 'gemaakt': nu_iso(), 'briefing': {k: nb[k] for k in BRIEFING_VAST}, 'basis': basis,
                              'aanvulling': invoer.get('aanvulling', ''), 'toelichting': str(resultaat.get('toelichting', ''))[:500]}
            wat = 'voorstel volledige briefing (bijslijpen)'
        elif soort == 'wp-droogloop':
            bestanden[f'wp/droogloop-{taak["id"]}.json'] = {k: v for k, v in resultaat.items()}
            wat = f'wp-droogloop: verslag met {len(resultaat.get("stappen", []))} stappen (droog)'
        else:
            raise Fout(500, f'onbekende taaksoort {soort}')
        if a['fase'] == 'archief':
            a2['fase'] = 'archief'      # een taak die na archiveren klaar is, verandert de fase niet
            a2['wacht_op'] = None
        bestanden['artikel.json'] = a2
        return bestanden, leren, wat

    def _verouderd(self, slug, taak, invoer):
        """Reden waarom de uitvoer bij een oudere bronversie hoort dan de actuele (of None)."""
        soort = taak['soort']
        if soort in ('onderzoek-ronde', 'outline-maak') and 'huidige_versie' in (invoer or {}):
            nu = (self.versies(slug, 'onderzoek' if soort == 'onderzoek-ronde' else 'outline') or [0])[-1]
            if nu != invoer['huidige_versie']:
                return f'verouderd resultaat: gemaakt tegen v{invoer["huidige_versie"]}, huidige versie is v{nu}'
        return None

    def _niet_toepassen(self, slug, taak, a):
        """R19: uitvoer van een taak die klaar werd nadat het artikel gearchiveerd is. De taak eindigt als klaar (haar werkelijke
        uitkomst); de uitvoer blijft bewaard in taken/<id>/uitvoer met de registratie 'niet toegepast' en de reden. Er komt geen
        nieuwe versie, de actuele versies, briefing en fase blijven gelijk; alleen bezig en wacht-op worden leeg."""
        reden = f'artikel gearchiveerd tijdens de taak; uitvoer bewaard in taken/{taak["id"]}/uitvoer, niet toegepast op de actuele inhoud'
        oud = self._verouderd(slug, taak, self.opslag.lees(slug, f'taken/{taak["id"]}/invoer.json'))
        if oud:
            reden += f'; bovendien {oud}'
        bestanden = {}
        if a.get('bezig') == taak['id']:
            bestanden['artikel.json'] = dict(a, bezig=None, bezig_soort=None, wacht_op=None, gewijzigd=nu_iso())
        return bestanden, [], 'uitvoer niet toegepast (gearchiveerd)', {'toegepast': False, 'reden': reden}

    def _controlepunten(self, slug, onderdelen):
        """R31: onzekere cijfers en citaten uit het onderzoek komen als controlepunt bij het outline-onderdeel dat op dat item
        steunt (bron_item), door de studio zelf en dus ook als de uitvoerder ze wegliet. Geeft de lijst voor de hele outline."""
        index = self._item_index(slug)
        uit = []
        for o in onderdelen:
            punten = (index.get(o.get('bron_item')) or {}).get('controle') or []
            o['controlepunten'] = punten
            for p in punten:
                uit.append(dict(p, onderdeel=o['id'], kop=o.get('kop', ''), item=o.get('bron_item')))
        return uit

    def _eis_engines(self, slug, taak, resultaat):
        """C10: een onderzoeksronde is alleen geldig met alle drie de engines (elk een eigen, ongewijzigd bronbestand in de
        uitvoer); een outline alleen met claude3. Een resultaat met minder engines geeft een fout: nooit stil twee bronnen."""
        soort = taak['soort']
        if soort not in ENGINES:
            return None
        nodig = ENGINES[soort]
        status = resultaat.get('engines')
        if not isinstance(status, list):
            raise Fout(500, f'uitvoerder gaf geen engine-overzicht; verwacht {", ".join(nodig)}')
        namen = [s.get('engine') for s in status if isinstance(s, dict)]
        ok = [s.get('engine') for s in status if isinstance(s, dict) and s.get('status') == 'ok']
        if sorted(ok) != sorted(nodig) or len(namen) != len(nodig):
            ontbreekt = [e for e in nodig if e not in ok]
            raise Fout(500, f'{soort} niet via {" + ".join(nodig)}: ontbreekt {", ".join(ontbreekt) or "-"}'
                            f' (geleverd: {", ".join(map(str, namen)) or "niets"}); geen stille ronde met minder bronnen')
        if soort == 'onderzoek-ronde':
            uitvoer = self.opslag.pad(slug, f'taken/{taak["id"]}/uitvoer')
            for s in status:
                p = uitvoer / f'bron-{s["engine"]}.json'
                if s.get('bestand') != p.name or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != s.get('sha256'):
                    raise Fout(500, f'bronbestand van {s["engine"]} ontbreekt of wijkt af ({p.name})')
        return [{k: s.get(k) for k in ('engine', 'wat', 'status', 'aantal', 'bestand', 'sha256') if s.get(k) is not None}
                for s in status]

    def _herkomst(self, items, resultaat):
        """id -> engines die het onderwerp leverden (uit de samenvoeging; op naam voor nieuwe items)."""
        uit = {}
        geleverd = resultaat.get('items', [])
        herkomst = resultaat.get('herkomst') or []
        per_id = {it.get('id'): herkomst[i] for i, it in enumerate(geleverd) if it.get('id') and i < len(herkomst)}
        per_naam = {norm(it.get('naam')): herkomst[i] for i, it in enumerate(geleverd) if i < len(herkomst)}
        for it in items:
            h = per_id.get(it['id']) or per_naam.get(norm(it['naam']))
            if h:
                uit[it['id']] = [e for e in h if e in ONDERZOEK_ENGINES]
        return uit

    def _onderzoek_items(self, slug, invoer, resultaat):
        """§13.4: bestaande items houden hun id; de uitvoerder mag geen id verzinnen; nieuwe items krijgen it-<uuid>.
        Weggeklikte items en opnieuw voorgestelde afgekeurde onderwerpen komen niet terug in de lijst."""
        bestaande = {b['id']: b for b in invoer.get('bestaande', [])}
        afgekeurd_ids = {x['id'] for x in invoer.get('afgekeurd', [])}
        afgekeurd_namen = {norm(x['naam']) for x in invoer.get('afgekeurd', [])}
        afgekeurd_namen |= {norm(r['naam']) for r in self.opslag.lees_leren(slug) if r.get('soort') == 'weg'}
        bestaande_namen = {norm(b['naam']): b['id'] for b in invoer.get('bestaande', [])}
        # een teruggezet onderwerp telt alleen niet meer als afgekeurd als het terugzetten ná de laatste ✕ kwam
        laatste = {}
        for r in self.opslag.lees_leren(slug):
            if r.get('soort') in ('weg', 'teruggezet') and not r.get('onderdeel'):
                laatste[norm(r['naam'])] = r['soort']
        afgekeurd_namen -= {n for n, soort in laatste.items() if soort == 'teruggezet'}
        uit, gezien, gefilterd = [], set(), []
        eerder = self._item_index(slug)
        for it in resultaat.get('items', []):
            if not isinstance(it, dict) or not it.get('naam'):
                raise Fout(500, 'uitvoerder gaf een item zonder naam')
            iid = it.get('id')
            if iid is not None:
                if iid in afgekeurd_ids:
                    gefilterd.append({'naam': it['naam'], 'id': iid, 'reden': 'weggeklikt id teruggegeven'})
                    continue
                self._eis_bekend_id(slug, iid, bestaande, gezien)
            else:
                if norm(it['naam']) in afgekeurd_namen:
                    gefilterd.append({'naam': it['naam'], 'id': None, 'reden': 'afgekeurd onderwerp opnieuw voorgesteld'})
                    continue
                if norm(it['naam']) in bestaande_namen:
                    raise Fout(500, f'uitvoerder gaf een bestaand item terug zonder id (ontbrekend id; hoort '
                                    f'{bestaande_namen[norm(it["naam"])]}): {it["naam"][:80]}')
                iid = nieuw_id()    # nieuwe id's kent alleen de server toe
            gezien.add(iid)
            uit.append({'id': iid, 'nr': len(uit) + 1, 'naam': str(it['naam']), 'zin': str(it.get('zin', '')),
                        'labels': [l if isinstance(l, dict) else str(l) for l in it.get('labels', [])],
                        'groep': str(it.get('groep', '')), 'verdieping': schoon_blokken(it.get('verdieping', [])),
                        'bronnen': schoon_links(it.get('bronnen', [])),
                        # R31: een onzeker cijfer of citaat blijft gemarkeerd tot een engine het opnieuw beoordeelt
                        'controle': controle_van(it) if ('onzeker' in it or 'claims' in it) else (eerder.get(iid) or {}).get('controle', [])})
        # Gekozen items die de uitvoerder wegliet en weggeklikte items blijven met hun id bewaard (niet stil kwijt).
        if invoer.get('basis_versie'):
            index = self._item_index(slug)
            k = self.opslag.lees(slug, 'keuzes.json') or {'items': {}}
            for iid, ik in k['items'].items():
                if iid not in gezien and iid in index and (ik.get('weg') or ik.get('gekozen')):
                    uit.append(dict(index[iid], nr=len(uit) + 1, overgenomen=True))
                    gezien.add(iid)
        return uit, gefilterd

    def _id_elders(self, slug, iid):
        """Geeft de slug van een ander artikel waarin dit id voorkomt (artikelvreemd id), anders None."""
        for ander in self.opslag.slugs():
            if ander == slug:
                continue
            for soort in ('onderzoek', 'outline'):
                for n in self.versies(ander, soort):
                    v = self.opslag.lees(ander, f'{soort}/v{n}.json') or {}
                    for x in v.get('items', []) + v.get('titels', []) + v.get('onderdelen', []):
                        if x.get('id') == iid:
                            return ander
        return None

    def _eis_bekend_id(self, slug, iid, bekend, gezien):
        """v4 §14.9: een uitvoerder mag alleen bestaande id's van dit artikel en deze bronversie teruggeven."""
        if not isinstance(iid, str):
            raise Fout(500, f'uitvoerder gaf een ongeldig id terug: {iid!r}')
        if iid in gezien:
            raise Fout(500, f'uitvoerder gaf id {iid} dubbel terug')
        if iid not in bekend:
            elders = self._id_elders(slug, iid)
            if elders:
                raise Fout(500, f'uitvoerder gaf een artikelvreemd id terug: {iid} (hoort bij {elders})')
            raise Fout(500, f'uitvoerder gaf een onbekend id terug: {iid}')

    def _outline_items(self, slug, invoer, resultaat):
        bestaande = invoer.get('bestaande') or {'titels': [], 'onderdelen': []}
        t_ids = {t['id'] for t in bestaande['titels']}
        o_ids = {o['id'] for o in bestaande['onderdelen']}
        eruit = {e['id'] for e in invoer.get('eruit', [])}
        titels, onderdelen, gezien = [], [], set()
        t_namen = {norm(t.get('tekst')): t['id'] for t in bestaande['titels']}
        o_namen = {norm(o.get('kop')): o['id'] for o in bestaande['onderdelen']}
        for t in resultaat.get('titels', []):
            tid = t.get('id')
            if tid is not None:
                self._eis_bekend_id(slug, tid, t_ids, gezien)
            elif norm(t.get('tekst')) in t_namen:      # F1-07: bestaande titel zonder id = ontbrekend id
                raise Fout(500, f'uitvoerder gaf een bestaande titel terug zonder id (ontbrekend id; hoort '
                                f'{t_namen[norm(t.get("tekst"))]}): {str(t.get("tekst"))[:80]}')
            tid = tid or nieuw_id()
            gezien.add(tid)
            titels.append(dict(t, id=tid, nr=len(titels) + 1))
        for o in resultaat.get('onderdelen', []):
            oid = o.get('id')
            if oid is not None:
                if oid in eruit:
                    continue
                self._eis_bekend_id(slug, oid, o_ids, gezien)
            elif norm(o.get('kop')) in o_namen:        # F1-07: bestaand onderdeel zonder id = ontbrekend id
                raise Fout(500, f'uitvoerder gaf een bestaand onderdeel terug zonder id (ontbrekend id; hoort '
                                f'{o_namen[norm(o.get("kop"))]}): {str(o.get("kop"))[:80]}')
            oid = oid or nieuw_id()
            gezien.add(oid)
            onderdelen.append(dict(o, id=oid, nr=len(onderdelen) + 1, blokken=schoon_blokken(o.get('blokken', []))))
        if invoer.get('basis_versie'):
            basis = self.versie(slug, 'outline', invoer['basis_versie'])
            for o in basis['onderdelen']:
                if o['id'] in eruit and o['id'] not in gezien:
                    onderdelen.append(dict(o, nr=len(onderdelen) + 1, overgenomen=True))
            # F1-06: de gekozen titel blijft in de nieuwe versie, ook als de uitvoerder hem wegliet
            gekozen = (invoer.get('keuzes') or {}).get('titel')
            if gekozen and gekozen not in gezien:
                t = next((t for t in bestaande['titels'] if t['id'] == gekozen), None)
                if t:
                    titels.append(dict(t, nr=len(titels) + 1, overgenomen=True))
        return titels, onderdelen

    # -- lezen voor de pagina's (schrijft nooit) -------------------------------------------------------------
    def board(self):
        uit = []
        for slug in self.opslag.slugs():
            with self._slot(slug):      # R13: artikel en taken uit dezelfde, complete gebeurtenis
                a = self.opslag.lees(slug, 'artikel.json')
                taken = self.taken(slug)
            uit.append({'slug': slug, 'titel': a['titel'], 'fase': a['fase'], 'wacht_op': a.get('wacht_op'),
                        'bezig': a.get('bezig'), 'bezig_soort': a.get('bezig_soort'), 'versies': a.get('versies'),
                        'laatste_fout': a.get('laatste_fout'), 'onbekend': a.get('onbekend'), 'rev': a['_rev'], 'bron': a.get('bron'),
                        'inspiratie': len((a.get('inspiratie') or {}).get('items', [])),
                        'taken_open': sum(1 for t in taken if t['status'] in OPEN_STATUS)})
        return {'artikelen': uit, 'fasen': FASEN, 'vandaag': {s: self.vandaag_aantal(s) for s in self.config['dagplafond']},
                'dagplafond': self.config['dagplafond'], 'max_tegelijk': self.config['max_tegelijk'],
                'plafond_reden': {s: self.plafond_reden(s) for s in self.config['dagplafond']}}

    def stand(self, slug):
        """R13: onder het artikelslot gelezen: een lezer ziet nooit een half toegepaste gebeurtenis (artikel, keuzes en taak uit
        verschillende revisies). Een vastlegging houdt hetzelfde slot vast tot al haar standbestanden staan."""
        with self._slot(slug):
            return self._stand(slug)

    def _stand(self, slug):
        a = self.artikel(slug)
        def lijst(soort):
            uit = []
            for n in self.versies(slug, soort):
                v = self.opslag.lees(slug, f'{soort}/v{n}.json')
                uit.append({'versie': n, 'gemaakt': v.get('gemaakt'), 'bron': v.get('bron'), 'basis_versie': v.get('basis_versie'),
                            'aantal': len(v.get('items', v.get('onderdelen', [])))})
            return uit
        return {'artikel': a, 'keuzes': self.opslag.lees(slug, 'keuzes.json'),
                'outline_keuzes': self.opslag.lees(slug, 'outline-keuzes.json'),
                'onderzoek': self.versie(slug, 'onderzoek'), 'outline': self.versie(slug, 'outline'),
                'versies': {'onderzoek': lijst('onderzoek'), 'outline': lijst('outline')},
                'taken': self.taken(slug), 'leren': self.opslag.lees_leren(slug),
                'werkplek': self.opslag.lees(slug, 'werkplek/outline-bron.json'),
                'briefing_versies': [self.opslag.lees(slug, f'briefing/v{n}.json')
                                     for n in range(1, int(a.get('briefing_versies') or 0) + 1)],
                'import_log': self.opslag.lees(slug, 'import/oud-log.json'),
                'plafond_reden': {s: self.plafond_reden(s) for s in self.config['dagplafond']},
                'overgangen': [{'van': v, 'naar': n, 'trigger': t} for (v, n), t in OVERGANGEN.items()]}

    def log(self, slug):
        self.artikel(slug)
        uit = []
        for ev in self.opslag.lees_log(slug):
            uit.append({'rev': ev['rev'], 'op': ev['op'], 'tijd': ev['tijd'], 'wie': ev['wie'], 'wat': ev['wat'],
                        'bestanden': sorted(ev['bestanden']), 'voor': ev['voor'], 'na': ev['na']})
        return {'gebeurtenissen': uit}

    def vergelijk(self, slug, soort, n):
        if soort not in ('onderzoek', 'outline'):
            raise Fout(400, 'soort moet onderzoek of outline zijn')
        n = int(n)
        nieuw = self.versie(slug, soort, n)
        vorige = self.versie(slug, soort, n - 1) if n > 1 else None

        def elementen(v):
            if not v:
                return {}
            if soort == 'onderzoek':
                return {it['id']: ('item', it.get('naam'), inhoudshash(it)) for it in v['items']}
            d = {t['id']: ('titel', t.get('tekst'), inhoudshash(t)) for t in v['titels']}
            d.update({o['id']: ('onderdeel', o.get('kop'), inhoudshash(o)) for o in v['onderdelen']})
            return d
        a, b = elementen(vorige), elementen(nieuw)
        return {'soort': soort, 'versie': n, 'vorige': n - 1 if vorige else None,
                'toegevoegd': [{'id': i, 'soort': b[i][0], 'naam': b[i][1]} for i in b if i not in a],
                'weg': [{'id': i, 'soort': a[i][0], 'naam': a[i][1]} for i in a if i not in b],
                'gewijzigd': [{'id': i, 'soort': b[i][0], 'naam': b[i][1], 'was': a[i][1]} for i in b if i in a and a[i][2] != b[i][2]],
                'gelijk': sum(1 for i in b if i in a and a[i][2] == b[i][2])}
