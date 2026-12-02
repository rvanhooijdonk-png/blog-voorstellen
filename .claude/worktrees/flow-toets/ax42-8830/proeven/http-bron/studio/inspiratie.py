# -*- coding: utf-8 -*-
"""Inspiratie -> onderzoek (C12) en het startscherm "Waarover ga ik schrijven?" (C13), OW-126131.

Koppeling met de inspiratiepagina (8797) via een GEDEELDE INBOX, niet via HTTP: 8797 schrijft
`<inbox>/inspiratie/<uuid>.json` (schema `artikelstudio-inspiratie` v1, atomisch: eerst een tmp-bestand, dan rename) en de
studio neemt het op. Er is dus geen Origin-uitzondering nodig. Opname:
- geldig bestand -> één briefingkaart met de items als bron (titel, link, samenvatting) en een eigen commentaarveld;
  idempotent op uuid (operatie-id `inspiratie-<uuid>`, dezelfde reservering als elke klik). Het bestand gaat naar
  `inspiratie/verwerkt/`; een tweede levering met dezelfde uuid maakt geen tweede kaart (`verwerkt/<uuid>.dubbel-<ms>.json`).
- kapot of ongeldig bestand -> `inspiratie/quarantaine/<naam>.<ms>` met een `.reden.txt` ernaast; er ontstaat geen kaart.
- bestanden die met '.' beginnen of op '.tmp' eindigen (nog in aanmaak) worden overgeslagen.
Elke opname staat als regel in `<data>/inbox-log.jsonl`.

Feed (C13, alleen lezen): `<inbox>/inspiratie-feed.json` (schema `artikelstudio-inspiratie-feed` v1), geschreven door 8797, met
de laatste sterren en uitwerkingen. De studio schrijft er nooit in. Zonder (leesbare) feed zegt het startscherm "geen suggesties".
"""
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

from .logica import Fout
from .opslag import nu_iso
from .veilig import veilige_url

SCHEMA = 'artikelstudio-inspiratie'
FEED_SCHEMA = 'artikelstudio-inspiratie-feed'
_UUID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
MAX_BESTAND = 1_000_000
MAX_ITEMS = 20
FEED_MAX = 10


class Ongeldig(ValueError):
    pass


def _tekst(x, veld, n, verplicht=False):
    if x is None:
        x = ''
    if not isinstance(x, str):
        raise Ongeldig(f'{veld} moet tekst zijn')
    x = x.strip()
    if verplicht and not x:
        raise Ongeldig(f'{veld} ontbreekt')
    return x[:n]


def schoon_item(it, i):
    if not isinstance(it, dict):
        raise Ongeldig(f'item {i} is geen object')
    titel = _tekst(it.get('titel'), f'item {i}: titel', 300, verplicht=True)
    link = it.get('link')
    url = veilige_url(link) if link else None
    if link and not url:
        raise Ongeldig(f'item {i}: link is geen http(s)-URL')
    return {'titel': titel, 'link': url or '', 'samenvatting': _tekst(it.get('samenvatting'), f'item {i}: samenvatting', 2000)}


def lees_levering(ruw):
    """Valideer één inboxbestand (bytes). Geeft {'uuid', 'items', 'bron', 'gemaakt', 'commentaar'} of Ongeldig."""
    if len(ruw) > MAX_BESTAND:
        raise Ongeldig(f'bestand groter dan {MAX_BESTAND} bytes')
    try:
        d = json.loads(ruw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as e:
        raise Ongeldig(f'geen geldige JSON ({type(e).__name__})')
    if not isinstance(d, dict):
        raise Ongeldig('geen JSON-object')
    if d.get('schema') != SCHEMA or d.get('versie') != 1:
        raise Ongeldig(f'schema moet {SCHEMA} v1 zijn (kreeg {d.get("schema")!r} v{d.get("versie")!r})')
    u = d.get('uuid')
    if not isinstance(u, str) or not _UUID.match(u):
        raise Ongeldig('uuid ontbreekt of is geen UUID')
    items = d.get('items')
    if not isinstance(items, list) or not (1 <= len(items) <= MAX_ITEMS):
        raise Ongeldig(f'items moet een lijst met 1 tot {MAX_ITEMS} items zijn')
    return {'uuid': u, 'items': [schoon_item(it, i + 1) for i, it in enumerate(items)],
            'bron': _tekst(d.get('bron'), 'bron', 100) or '8797', 'gemaakt': _tekst(d.get('gemaakt'), 'gemaakt', 40),
            'commentaar': _tekst(d.get('commentaar'), 'commentaar', 10000)}


def kaarttitel(items):
    t = items[0]['titel']
    return t if len(items) == 1 else f'{t} (+{len(items) - 1})'


class Inbox:
    def __init__(self, studio, inbox, interval=2.0):
        self.studio = studio
        self.inbox = Path(inbox)
        self.map = self.inbox / 'inspiratie'
        self.interval = float(interval)
        self.log_pad = studio.opslag.wortel / 'inbox-log.jsonl'
        self._lock = threading.Lock()
        self._gestart = False

    # -- opname (C12) ----------------------------------------------------------------------------------------
    def start(self):
        if self._gestart or self.interval <= 0:
            return
        self._gestart = True
        threading.Thread(target=self._lus, name='inbox-inspiratie', daemon=True).start()

    def _lus(self):
        while True:
            try:
                self.verwerk()
            except Exception as e:      # de lus mag nooit stoppen; de fout staat in het inboxlog
                self._log({'uitkomst': 'fout', 'reden': f'{type(e).__name__}: {e}'})
            time.sleep(self.interval)

    def _log(self, regel):
        regel = dict(regel, tijd=nu_iso())
        with open(self.log_pad, 'a', encoding='utf-8') as f:
            f.write(json.dumps(regel, ensure_ascii=False) + '\n')
            f.flush()
            os.fsync(f.fileno())

    def _verplaats(self, p, doelmap, naam):
        doelmap.mkdir(parents=True, exist_ok=True)
        doel = doelmap / naam
        os.replace(p, doel)
        fd = os.open(str(doelmap), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return doel

    def wachtend(self):
        if not self.map.is_dir():
            return []
        return sorted(p for p in self.map.iterdir()
                      if p.is_file() and p.suffix == '.json' and not p.name.startswith('.') and not p.name.endswith('.tmp'))

    def verwerk(self):
        """Neem alle wachtende bestanden op. Geeft per bestand {'bestand', 'uitkomst', ...}."""
        uit = []
        with self._lock:
            for p in self.wachtend():
                ms = int(time.time() * 1000)
                try:
                    lev = lees_levering(p.read_bytes())
                except FileNotFoundError:
                    continue
                except Ongeldig as e:
                    doel = self._verplaats(p, self.map / 'quarantaine', f'{p.name}.{ms}')
                    doel.with_name(doel.name + '.reden.txt').write_text(str(e) + '\n', encoding='utf-8')
                    r = {'bestand': p.name, 'uitkomst': 'quarantaine', 'reden': str(e), 'naar': str(doel.relative_to(self.inbox))}
                    self._log(r)
                    uit.append(r)
                    continue
                ant = self.kaart(lev)
                naam = f'{lev["uuid"]}.json' if not ant.get('herhaald') else f'{lev["uuid"]}.dubbel-{ms}.json'
                doel = self._verplaats(p, self.map / 'verwerkt', naam)
                r = {'bestand': p.name, 'uuid': lev['uuid'], 'uitkomst': 'dubbel' if ant.get('herhaald') else 'kaart',
                     'slug': ant.get('slug'), 'items': len(lev['items']), 'naar': str(doel.relative_to(self.inbox))}
                self._log(r)
                uit.append(r)
        return uit

    def kaart(self, lev):
        """Briefingkaart voor één levering (idempotent op uuid)."""
        insp = {'uuid': lev['uuid'], 'items': lev['items'], 'bron': lev.get('bron') or '8797', 'gemaakt': lev.get('gemaakt', ''),
                'ontvangen': nu_iso()}
        velden = {'vraag': '; '.join(it['titel'] for it in lev['items'])[:2000], 'commentaar': lev.get('commentaar', '')}
        # contract C12: de uuid is de identiteit van de levering; een herlevering met dezelfde uuid is dezelfde levering (dubbel)
        vinger = hashlib.sha256(f'inspiratie-levering:{lev["uuid"]}'.encode('utf-8')).hexdigest()
        return self.studio.nieuw_briefing(f'inspiratie-{lev["uuid"]}', velden, inspiratie=insp, titel=kaarttitel(lev['items']), vinger=vinger)

    def quarantaine(self):
        q = self.map / 'quarantaine'
        if not q.is_dir():
            return []
        uit = []
        for p in sorted(q.iterdir()):
            if p.name.endswith('.reden.txt'):
                continue
            r = p.with_name(p.name + '.reden.txt')
            uit.append({'bestand': p.name, 'reden': r.read_text(encoding='utf-8').strip() if r.is_file() else ''})
        return uit

    # -- feed en startscherm (C13; alleen lezen) ---------------------------------------------------------------
    def feed(self):
        p = self.inbox / 'inspiratie-feed.json'
        if not p.is_file():
            return {'aanwezig': False, 'suggesties': [], 'melding': 'geen suggesties (geen feed van de inspiratiepagina)'}
        try:
            d = json.loads(p.read_bytes()[:MAX_BESTAND].decode('utf-8'))
            if not isinstance(d, dict) or d.get('schema') != FEED_SCHEMA or d.get('versie') != 1:
                raise Ongeldig(f'schema moet {FEED_SCHEMA} v1 zijn')
            ruw = d.get('items')
            if not isinstance(ruw, list):
                raise Ongeldig('items ontbreekt')
        except (OSError, UnicodeDecodeError, ValueError) as e:
            return {'aanwezig': True, 'suggesties': [], 'melding': f'geen suggesties (feed onleesbaar: {e})'}
        sug = []
        for it in ruw:
            try:
                if not isinstance(it, dict) or not _UUID.match(str(it.get('uuid', ''))):
                    continue
                s = schoon_item(it, len(sug) + 1)
            except Ongeldig:
                continue
            s.update(uuid=it['uuid'], soort='ster' if it.get('soort') == 'ster' else 'uitwerking',
                     tijd=str(it.get('tijd') or '')[:40])
            sug.append(s)
        sug.sort(key=lambda s: s['tijd'], reverse=True)
        sug = sug[:FEED_MAX]
        return {'aanwezig': True, 'suggesties': sug, 'gemaakt': str(d.get('gemaakt') or '')[:40],
                'melding': None if sug else 'geen suggesties (feed is leeg)'}

    def start_scherm(self):
        feed = self.feed()
        bekend = {}
        for slug in self.studio.opslag.slugs():
            a = self.studio.opslag.lees(slug, 'artikel.json') or {}
            if a.get('inspiratie'):
                bekend[a['inspiratie']['uuid']] = slug
        for s in feed['suggesties']:
            s['kaart'] = bekend.get(s['uuid'])
        lopend = []
        for slug in self.studio.opslag.slugs():
            a = self.studio.opslag.lees(slug, 'artikel.json')
            if a and a['fase'] != 'archief':
                lopend.append({'slug': slug, 'titel': a['titel'], 'fase': a['fase'], 'bezig': bool(a.get('bezig')),
                               'wacht_op': a.get('wacht_op'), 'gewijzigd': a.get('gewijzigd')})
        lopend.sort(key=lambda x: x.get('gewijzigd') or '', reverse=True)
        return {'feed': feed, 'lopend': lopend, 'quarantaine': self.quarantaine()}

    def start_suggestie(self, op, uuid):
        """C13: 'Start onderzoek' bij een suggestie = C12 (briefingkaart met het item als bron, idempotent op uuid) en daarna
        C11 'Start onderzoek' (drie engines), onder het operatie-id van de klik."""
        if not isinstance(uuid, str) or not _UUID.match(uuid):
            raise Fout(400, 'uuid ontbreekt of is ongeldig')
        s = next((x for x in self.feed()['suggesties'] if x['uuid'] == uuid), None)
        if not s:
            raise Fout(404, f'suggestie {uuid} staat niet (meer) in de feed')
        lev = {'uuid': uuid, 'items': [{k: s[k] for k in ('titel', 'link', 'samenvatting')}], 'bron': f'8797-feed ({s["soort"]})',
               'gemaakt': s['tijd'], 'commentaar': ''}
        kaart = self.kaart(lev)
        slug = kaart['slug']
        self._log({'bestand': None, 'uuid': uuid, 'uitkomst': 'suggestie', 'slug': slug})
        rev = self.studio.opslag.rev(slug, 'artikel.json')
        ant = self.studio.onderzoek_start(slug, op, rev)
        return dict(ant, slug=slug)
