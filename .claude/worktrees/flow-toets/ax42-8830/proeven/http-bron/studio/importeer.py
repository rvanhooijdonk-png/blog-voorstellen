# -*- coding: utf-8 -*-
"""Eenmalige import van de oude onderzoeks- en outlinepagina's (ontwerp v3 §8 en §13.4).

De bron wordt alleen gelezen. Item-id's worden hier eenmalig afgeleid uit paginapad + volgnummer
(uuid5 = sha1-hash, als `it-<uuid>`) en daarna nooit meer herberekend. De verdieping wordt als blokken
(kop / alinea / lijstpunt, met links) opgeslagen, niet als ruwe HTML.
"""
import hashlib
import json
import re
import uuid
from html.parser import HTMLParser
from pathlib import Path

from .keuzesimport import bevries_manifest, bouw_manifest
from .logica import Studio
from .opslag import nu_iso

LEEG = {'br', 'img', 'input', 'meta', 'link', 'hr', 'wbr', 'source', 'col', 'area', 'base', 'embed', 'param', 'track'}

# De 16 onderzoekspagina's (alle mappen met div.tr[data-n] + div.verd in blog-voorstellen) en hun artikel-slug.
# ai-kunnen-2027 en ai-kunnen-2027-v2 zijn twee rondes van hetzelfde artikel: v1 en v2.
ONDERZOEK = [
    ('ai-trends-2027', 'ai-trends-2027'), ('ai-kunnen-2027', 'ai-kunnen-2027'), ('ai-kunnen-2027-v2', 'ai-kunnen-2027'),
    ('ai-fysiek', 'ai-fysiek'), ('ai-wakker-2030', 'ai-wakker-2030'), ('ai-leiders-2027', 'ai-leiders-2027'),
    ('ai-kinderen', 'ai-kinderen'), ('ai-ideeen', 'ai-ideeen'), ('ai-menselijke-wil', 'ai-menselijke-wil'),
    ('ai-stroom', 'ai-stroom'), ('oost-west-technologie', 'oost-west-technologie'), ('agents-toekomst', 'agents-toekomst'),
    ('oorlog-stoppen-technologie', 'oorlog-stoppen-technologie'), ('macht-ai-modellen', 'macht-ai-modellen'),
    ('ai-politie', 'ai-politie'), ('anti-trends-2027', 'anti-trends-2027'),
]
OUTLINES = [('ai-trends-2027/outline', 'ai-trends-2027'), ('ai-leiders-2027/outline', 'ai-leiders-2027')]


class Knoop:
    __slots__ = ('tag', 'attrs', 'kinderen', 'ouder')

    def __init__(self, tag, attrs, ouder):
        self.tag, self.attrs, self.kinderen, self.ouder = tag, dict(attrs), [], ouder

    def klassen(self):
        return (self.attrs.get('class') or '').split()


class _Bouwer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.wortel = Knoop('#doc', {}, None)
        self.huidig = self.wortel
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self._in_script = True
            return
        k = Knoop(tag, attrs, self.huidig)
        self.huidig.kinderen.append(k)
        if tag not in LEEG:
            self.huidig = k

    def handle_startendtag(self, tag, attrs):
        self.huidig.kinderen.append(Knoop(tag, attrs, self.huidig))

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self._in_script = False
            return
        k = self.huidig
        while k is not self.wortel and k.tag != tag:
            k = k.ouder
        if k is not self.wortel:
            self.huidig = k.ouder

    def handle_data(self, data):
        if not self._in_script:
            self.huidig.kinderen.append(data)


def parse(html):
    b = _Bouwer()
    b.feed(html)
    b.close()
    return b.wortel


def alle(k, pred):
    for c in k.kinderen:
        if isinstance(c, Knoop):
            if pred(c):
                yield c
            yield from alle(c, pred)


def eerste(k, pred):
    return next(alle(k, pred), None)


def met_klasse(naam, tag=None):
    return lambda k: naam in k.klassen() and (tag is None or k.tag == tag)


def tekst(k):
    if k is None:
        return ''
    delen = []

    def loop(x):
        for c in x.kinderen:
            if isinstance(c, str):
                delen.append(c)
            elif c.tag == 'br':
                delen.append(' ')
            else:
                loop(c)
    loop(k)
    return re.sub(r'\s+', ' ', ''.join(delen)).strip()


def links(k):
    return [{'tekst': tekst(a), 'url': a.attrs.get('href')} for a in alle(k, lambda x: x.tag == 'a')
            if (a.attrs.get('href') or '').startswith(('http://', 'https://'))]


def blokken(k, overslaan=lambda x: False, klasse=''):
    """Zet de kinderen van k om in blokken: h (kop), p (alinea), li (lijstpunt); elk met links."""
    uit = []
    for c in k.kinderen:
        if isinstance(c, str):
            if c.strip():
                uit.append({'soort': 'p', 'tekst': re.sub(r'\s+', ' ', c).strip(), 'links': [], 'klasse': klasse})
            continue
        if overslaan(c):
            continue
        if c.tag in ('h1', 'h2', 'h3', 'h4', 'h5'):
            uit.append({'soort': 'h', 'tekst': tekst(c), 'links': links(c), 'klasse': klasse})
        elif c.tag in ('ul', 'ol'):
            kl = ' '.join(c.klassen()) or klasse
            for li in c.kinderen:
                if isinstance(li, Knoop) and li.tag == 'li':
                    uit.append({'soort': 'li', 'tekst': tekst(li), 'links': links(li), 'klasse': kl})
                elif isinstance(li, str) and li.strip():
                    uit.append({'soort': 'p', 'tekst': li.strip(), 'links': [], 'klasse': kl})
        elif c.tag in ('div', 'section', 'label') and any(isinstance(x, Knoop) and x.tag in ('ul', 'ol', 'p', 'div', 'h4', 'h3') for x in c.kinderen):
            uit.extend(blokken(c, overslaan, ' '.join(c.klassen()) or klasse))
        else:
            t = tekst(c)
            if t:
                uit.append({'soort': 'p', 'tekst': t, 'links': links(c), 'klasse': ' '.join(c.klassen()) or klasse})
    return uit


def afgeleid_id(paginapad, volgnummer):
    """§13.4: alleen bij de import afgeleid uit paginapad + volgnummer; daarna nooit meer herberekend."""
    return f'it-{uuid.uuid5(uuid.NAMESPACE_URL, f"blog-voorstellen/{paginapad}#{volgnummer}")}'


def lees_onderzoek(bronmap, pad):
    html_pad = Path(bronmap) / pad / 'index.html'
    data = html_pad.read_bytes()
    doc = parse(data.decode('utf-8'))
    titel = tekst(eerste(doc, lambda k: k.tag == 'h1')) or tekst(eerste(doc, lambda k: k.tag == 'title'))
    items, groep = [], ''
    main = eerste(doc, lambda k: k.tag == 'main') or doc
    for k in alle(main, lambda x: x.tag == 'h2' or (x.tag == 'div' and 'tr' in x.klassen() and 'data-n' in x.attrs)):
        if k.tag == 'h2':
            groep = tekst(k)
            continue
        verd = eerste(k, met_klasse('verd'))
        labels = [{'tekst': tekst(s), 'klasse': ' '.join(x for x in s.klassen() if x != 'lab'), 'titel': s.attrs.get('title') or ''}
                  for s in alle(k, met_klasse('lab', 'span'))]
        items.append({'id': afgeleid_id(f'{pad}/', k.attrs['data-n']), 'nr': len(items) + 1, 'bron_nr': k.attrs['data-n'],
                      'naam': tekst(eerste(k, met_klasse('naam'))), 'zin': tekst(eerste(k, met_klasse('zin'))),
                      'labels': labels, 'groep': groep,
                      'verdieping': blokken(verd) if verd else [], 'bronnen': links(verd) if verd else []})
    return {'titel': titel, 'items': items, 'bron': f'import:{pad}/index.html', 'bron_sha256': hashlib.sha256(data).hexdigest()}


def lees_outline(bronmap, pad):
    html_pad = Path(bronmap) / pad / 'index.html'
    data = html_pad.read_bytes()
    doc = parse(data.decode('utf-8'))
    main = eerste(doc, lambda k: k.tag == 'main') or doc
    titels, onderdelen, deel = [], [], ''
    titelblok = None
    for lab in alle(main, met_klasse('titel', 'label')):
        b = eerste(lab, lambda x: x.tag == 'b')
        inp = eerste(lab, lambda x: x.tag == 'input')
        nr = (inp.attrs.get('value') if inp else None) or str(len(titels) + 1)
        titels.append({'id': afgeleid_id(f'{pad}/', f'titel-{nr}'), 'nr': len(titels) + 1, 'bron_nr': nr, 'tekst': tekst(b),
                       'eng': re.sub(r'^ENG:\s*', '', tekst(eerste(lab, met_klasse('eng')))),
                       'pct': tekst(eerste(lab, met_klasse('pct'))), 'waarom': tekst(eerste(lab, met_klasse('waarom')))})
        titelblok = lab.ouder
    advies = [tekst(p) for p in (titelblok.kinderen if titelblok else []) if isinstance(p, Knoop) and p.tag == 'p']
    for k in alle(main, lambda x: (x.tag == 'section' and 'blok' in x.klassen()) or (x.tag == 'p' and 'deel' in x.klassen())):
        if k.tag == 'p':
            deel = tekst(k)
            continue
        if k is titelblok or 'alg' in k.klassen():
            continue
        kop = eerste(k, lambda x: x.tag in ('h2', 'h3'))
        opmw = eerste(k, met_klasse('opmw'))
        soort = 'sec' if 'sec' in k.klassen() else ('wijz' if 'wijz' in k.klassen() else 'blok')
        volg = len(onderdelen) + 1
        snr = tekst(eerste(k, met_klasse('snr'))) or None
        onderdelen.append({'id': afgeleid_id(f'{pad}/', f'onderdeel-{volg}'), 'nr': volg, 'kop': tekst(kop), 'soort': soort,
                           'deel': deel if soort == 'sec' else '', 'commentaar_sleutel': opmw.attrs.get('data-id') if opmw else None,
                           'snr': snr,
                           'blokken': blokken(k, overslaan=lambda x: x is kop or 'opmw' in x.klassen())})
    sub = tekst(eerste(main, met_klasse('sub', 'p')))
    return {'titels': titels, 'titel_advies': advies, 'onderdelen': onderdelen, 'kop_info': sub,
            'bron': f'import:{pad}/index.html', 'bron_sha256': hashlib.sha256(data).hexdigest()}


def briefings(bronmap):
    """Vraag per onderzoekspad uit werkplek-artikelen/kaarten.json (alleen gelezen)."""
    p = Path(bronmap) / 'werkplek-artikelen' / 'kaarten.json'
    uit = {}
    if p.is_file():
        for kaart in json.loads(p.read_text(encoding='utf-8')):
            o = (kaart.get('onderzoek') or '').strip('./').strip('/')
            if o:
                uit[o] = kaart
    return uit


def importeer(bronmap, datamap, alleen=None):
    """Importeer alle 16 onderzoekspagina's + 2 outlines in `datamap`. Bestaande artikelen worden niet overschreven."""
    studio = Studio(datamap, wie='import')
    studio.opslag.herstel_alles()
    kaarten = briefings(bronmap)
    verslag = {'tijd': nu_iso(), 'bron': str(bronmap), 'onderzoek': [], 'outline': [], 'overgeslagen': []}
    per_slug = {}
    for pad, slug in ONDERZOEK:
        if alleen and slug not in alleen:
            continue
        per_slug.setdefault(slug, []).append(pad)
    for slug, paden in per_slug.items():
        heeft_outline = any(s == slug and (Path(bronmap) / o / 'index.html').is_file() for o, s in OUTLINES)
        stappen = [f'import-{slug}-artikel'] + [f'import-{slug}-onderzoek-v{n}' for n in range(1, len(paden) + 1)] + \
            ([f'import-{slug}-outline-v1'] if heeft_outline else [])
        gedaan = {ev.get('op') for ev in studio.opslag.lees_log(slug)} if studio.opslag.map(slug).is_dir() else set()
        if studio.opslag.bestaat(slug) and (f'import-{slug}-artikel' not in gedaan or all(st in gedaan for st in stappen)):
            verslag['overgeslagen'].append({'slug': slug, 'reden': 'bestaat al; import overschrijft nooit'})
            continue
        # F1-11: een onderbroken import (artikel wel, niet alle versies) wordt afgemaakt: elke stap heeft een vast operatie-id en
        # wordt alleen uitgevoerd als hij nog niet in de WAL staat; bestaande versiebestanden worden nooit overschreven.
        if gedaan:
            verslag['hervat'] = verslag.get('hervat', []) + [{'slug': slug, 'ontbrak': [st for st in stappen if st not in gedaan]}]
        with studio.opslag.slot(slug):
            eerste_v = lees_onderzoek(bronmap, paden[0])
            kaart = kaarten.get(paden[-1]) or kaarten.get(paden[0]) or {}
            artikel = {'slug': slug, 'titel': kaart.get('t') or eerste_v['titel'],
                       'briefing': {'vraag': kaart.get('vraag', ''), 'doel': kaart.get('extra', ''), 'taal': 'nl', 'bronnen': ''},
                       'fase': 'onderzoek', 'wacht_op': 'richard', 'bezig': None, 'bezig_soort': None,
                       'versies': {'onderzoek': 0, 'outline': 0}, 'wp': {'id': kaart.get('wp_id'), 'url': None, 'status': None},
                       'aangemaakt': nu_iso(), 'gewijzigd': nu_iso(), 'laatste_fout': None, 'bron': 'import',
                       'oude_pagina': f'../{paden[-1]}/', 'oude_stap': kaart.get('stap')}
            if f'import-{slug}-artikel' not in gedaan:
                studio.opslag.vastleggen(slug, 'import: artikel aangemaakt', 'import', op=f'import-{slug}-artikel',
                                         bestanden={'artikel.json': artikel,
                                                    'keuzes.json': {'items': {}, 'algemeen': '', 'akkoord': None},
                                                    'outline-keuzes.json': {'titel': None, 'commentaar': {}, 'eruit': {}, 'algemeen': '',
                                                                            'akkoord': None}})
            for n, pad in enumerate(paden, 1):
                if f'import-{slug}-onderzoek-v{n}' in gedaan:
                    continue
                v = lees_onderzoek(bronmap, pad) if n > 1 else eerste_v
                inhoud = {'versie': n, 'gemaakt': nu_iso(), 'bron': v['bron'], 'bron_sha256': v['bron_sha256'],
                          'basis_versie': n - 1 or None, 'uitvoerder': 'import', 'titel': v['titel'], 'items': v['items']}
                artikel = dict(studio.opslag.lees(slug, 'artikel.json'), versies={'onderzoek': n, 'outline': 0})
                artikel.pop('_rev', None)
                studio.opslag.vastleggen(slug, f'import: onderzoek v{n} uit {pad}/ ({len(v["items"])} items)', 'import',
                                         op=f'import-{slug}-onderzoek-v{n}',
                                         bestanden={f'onderzoek/v{n}.json': inhoud, 'artikel.json': artikel})
                verslag['onderzoek'].append({'pad': f'{pad}/index.html', 'slug': slug, 'versie': n, 'items': len(v['items']),
                                             'bronnen': sum(len(i['bronnen']) for i in v['items']), 'sha256': v['bron_sha256']})
            if heeft_outline and f'import-{slug}-outline-v1' not in gedaan:
                opad = next(p for p, s in OUTLINES if s == slug)
                o = lees_outline(bronmap, opad)
                inhoud = {'versie': 1, 'gemaakt': nu_iso(), 'bron': o['bron'], 'bron_sha256': o['bron_sha256'], 'basis_versie': None,
                          'onderzoek_versie': len(paden), 'uitvoerder': 'import', 'kop_info': o['kop_info'],
                          'titel_advies': o['titel_advies'], 'titels': o['titels'], 'onderdelen': o['onderdelen']}
                artikel = dict(studio.opslag.lees(slug, 'artikel.json'), fase='outline', versies={'onderzoek': len(paden), 'outline': 1})
                artikel.pop('_rev', None)
                studio.opslag.vastleggen(slug, f'import: outline v1 uit {opad}/', 'import', op=f'import-{slug}-outline-v1',
                                         bestanden={'outline/v1.json': inhoud, 'artikel.json': artikel})
                verslag['outline'].append({'pad': f'{opad}/index.html', 'slug': slug, 'titels': len(o['titels']),
                                           'onderdelen': len(o['onderdelen']), 'sha256': o['bron_sha256']})
    # §14.9: het importmanifest wordt eenmalig bevroren (pad, sha256 van de HTML, titel en URL per volgnummer)
    verslag['manifest'] = bevries_manifest(datamap, bouw_manifest(bronmap, ONDERZOEK, OUTLINES, lees_onderzoek, lees_outline))
    return verslag
