# -*- coding: utf-8 -*-
"""Takenrij met NEP-uitvoerders (ontwerp v3 §2, §13.1, §13.6; v4 §14.1, §14.3). Fase 1 doet geen echte modelaanroepen.

- Zeven taaksoorten (TAAKSOORTEN), inclusief wp-droogloop; een onbekende soort wordt geweigerd.
- Hoogstens `max_tegelijk` (2) taken tegelijk: precies zoveel werkthreads in het serverproces; de rest wacht (status open).
- Externe/betaalde taken lopen `open -> gestart -> extern_bezig -> klaar | fout | onbekend`. `extern_bezig` wordt in de WAL
  vastgelegd vóór de uitvoerder wordt aangeroepen, met een sessie-id. Na een crash wordt een onafgemaakte externe taak
  `onbekend` (of `klaar` als de uitvoer met KLAAR compleet is); er wordt nooit automatisch herhaald.
- Elke uitvoerder schrijft naar `taken/<id>/uitvoer/` en sluit af met een `KLAAR`-bestand (sha256 van resultaat.json).
- Elke echte aanroep van een uitvoerder komt als regel in `<data>/uitvoerder-runs.jsonl` (de teller van "betaalde runs";
  één regel per taak, met de engines). Elke engine-aanroep staat daarnaast in `<data>/engine-runs.jsonl`.
- C10 (Richard, vaste regel onderzoek-multi-engine): een onderzoeksronde loopt via drie engines (ONDERZOEK_ENGINES). Elke engine
  levert een eigen bronbestand `bron-<engine>.json`; de studio voegt ze samen tot één ontdubbelde lijst (`voeg_samen`). Valt er
  één uit, dan faalt de taak zichtbaar met de naam van de engine: er ontstaat nooit stil een ronde met twee bronnen.
  Outline-maak loopt via één engine (OUTLINE_ENGINE, claude3).
- Hartslag: zonder hartslag langer dan `hartslag_max` s -> fout (verlopen). Tijdslimiet per soort -> fout (timeout).
"""
import hashlib
import json
import os
import queue
import re
import threading
import time
import uuid
from pathlib import Path

# soort -> eigenschappen. extern = externe of betaalde handeling (toestand 'onbekend' na een crash).
TAAKSOORTEN = {
    'onderzoek-ronde': {'extern': True, 'betaald': True, 'kosten': '1 onderzoeksronde van het dagplafond (nep: geen geld)', 'fase1': True},
    'outline-maak': {'extern': True, 'betaald': True, 'kosten': '1 outline-ronde (nep: geen geld)', 'fase1': True},
    'werkplek-aanmaak': {'extern': False, 'betaald': False, 'kosten': 'geen kosten', 'fase1': True},
    'wp-droogloop': {'extern': False, 'betaald': False, 'kosten': 'gratis (droog, schrijft niets extern)', 'fase1': True},
    # C15 (OW-126191): bijslijpen van een gekozen onderwerp; claude3 maakt van keuze + toevoegingen één volledige briefing
    'briefing-compleet': {'extern': True, 'betaald': True, 'kosten': '1 claude3-ronde (nep: geen geld)', 'fase1': True},
    'wp-concept': {'extern': True, 'betaald': False, 'kosten': 'geen geld; schrijft een WP-concept', 'fase1': False},
    'wp-topbeeld': {'extern': True, 'betaald': False, 'kosten': 'geen geld; zet het topbeeld', 'fase1': False},
    'wp-live': {'extern': True, 'betaald': False, 'kosten': 'geen geld; zet het artikel live', 'fase1': False},
}

# C10 / besluit 3 (OW-126132): onderzoek = claude3 (Opus + websearch) + codex2 (--search) + Gemini-API; outline = claude3.
ONDERZOEK_ENGINES = {
    'claude3': 'Opus + websearch op claude3',
    'codex2': 'Codex --search op codex2',
    'gemini': 'Gemini via de API',
}
OUTLINE_ENGINE = 'claude3'
ENGINES = {'onderzoek-ronde': list(ONDERZOEK_ENGINES), 'outline-maak': [OUTLINE_ENGINE], 'briefing-compleet': [OUTLINE_ENGINE]}

NEP_STANDAARD = {
    'vertraging': {'onderzoek-ronde': 1.0, 'outline-maak': 1.0, 'werkplek-aanmaak': 0.3, 'wp-droogloop': 0.3, 'briefing-compleet': 0.5},
    'fout': {},                 # soort -> foutmelding (uitvoerder faalt)
    'stil': {},                 # soort -> true: geen hartslag (proef 'verlopen')
    'geen_klaar': {},           # soort -> true: schrijft resultaat maar geen KLAAR
    'deels': {},                # F3-04/R20: soort -> s: eerst een half resultaat.json op schijf, zo lang wachten, dan het hele
    'klaar_pauze': {},          # F3-04/R20: soort -> s: resultaat compleet op schijf, zo lang wachten vóór KLAAR
    'verzin_id': False,         # geeft een niet-bestaand it-id terug (moet fout geven)
    'id_fout': None,            # 'ontbrekend' | 'dubbel' | 'onbekend' | 'artikelvreemd' (proef D05)
    'vreemd_id': None,          # het id uit een ander artikel voor id_fout = 'artikelvreemd'
    'outline_id_fout': None,    # 'ontbrekend' | 'ontbrekend_titel' | 'dubbel' | 'artikelvreemd' in een nieuwe outlineversie (proef F1-07)
    'laat_weg': 0,              # laat de laatste n niet-gekozen bestaande items weg (proef C05: 'weg' in de vergelijking)
    'herhaal_afgekeurd': True,  # stelt een weggeklikt onderwerp opnieuw voor (studio moet het weren)
    'kwaad': False,             # onvertrouwde inhoud: eventhandlers en javascript:-URL's (proef E05)
    'log_geheim': None,         # tekst met een dummygeheim die de uitvoerder in zijn eigen log schrijft (proef E06)
    'crash': None,              # 'voor_start' | 'na_start' | 'na_extern': het serverproces stopt hard op die grens (proef B04);
                                # R12: 'na_reservering' | 'voor_dispatch'; R17: 'voor_klaar' (resultaat staat, KLAAR nog niet) |
                                # 'in_verwerking' (WAL-regel van de afronding staat, standbestanden nog niet)
    'engine_uit': {},           # engine -> foutmelding: die engine valt uit (proef C10)
    'engine_eigen': False,      # elke engine levert ook een eigen onderwerp en een dubbel met andere schrijfwijze (proef C10)
    'engine_stil_weg': None,    # een kapotte uitvoerder die één engine stil weglaat uit het resultaat (proef C10: studio weigert)
    'onzeker': False,           # R31: de engines markeren een onzeker cijfer en citaat bij het eerste nieuwe onderwerp
}


def lees_nep_config(pad):
    cfg = json.loads(json.dumps(NEP_STANDAARD))
    try:
        eigen = json.loads(Path(pad).read_text(encoding='utf-8'))
    except FileNotFoundError:
        eigen = {}
    for k, v in eigen.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def _fsync_bestand(p):
    fd = os.open(str(p), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def schrijf_json(pad, obj):
    """Schrijf JSON met fsync; geeft de sha256 van de geschreven bytes terug."""
    data = (json.dumps(obj, ensure_ascii=False, indent=1) + '\n').encode('utf-8')
    with open(pad, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return hashlib.sha256(data).hexdigest()


def invoer_hash(invoer):
    """R15: sha256 van de invoer van een taak (canoniek, zonder `_rev`): de onveranderlijke snapshot die Richard goedkeurde."""
    schoon = {k: v for k, v in (invoer or {}).items() if k != '_rev'}
    return hashlib.sha256(json.dumps(schoon, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


IDENTITEIT = ('taak', 'op', 'sessie', 'invoer_sha256')


def schrijf_resultaat(uitvoermap, resultaat, klaar=True, extra=None, identiteit=None, voor_klaar=None):
    """H08: eerst alle resultaatbestanden schrijven en fsyncen, dan de map; pas daarna KLAAR (atomisch, met fsync) met de
    sha256 van elk resultaatbestand. `extra`: naam -> sha256 van al geschreven (en gefsyncte) bestanden, zoals de bronbestanden
    per engine (C10); KLAAR noemt die ook. R17: `identiteit` (taak, op, sessie = poging, invoer_sha256) staat ook in KLAAR;
    de studio rondt alleen af als die bij de taak hoort."""
    uitvoermap = Path(uitvoermap)
    uitvoermap.mkdir(parents=True, exist_ok=True)
    hashes = dict(extra or {})
    hashes['resultaat.json'] = schrijf_json(uitvoermap / 'resultaat.json', resultaat)
    _fsync_bestand(uitvoermap)
    if voor_klaar:
        voor_klaar()
    if klaar:
        klaar_data = json.dumps(dict({k: (identiteit or {}).get(k) for k in IDENTITEIT if identiteit}, bestanden=hashes)).encode('utf-8') + b'\n'
        tmp = uitvoermap / '.KLAAR.tmp'
        with open(tmp, 'wb') as f:
            f.write(klaar_data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, uitvoermap / 'KLAAR')
        _fsync_bestand(uitvoermap)


def klaar_geldig(uitvoermap, taak=None):
    """(True, '') als KLAAR bestaat, resultaat.json noemt en elke genoemde hash klopt met het bestand; anders (False, reden).
    R17: met `taak` moet KLAAR ook bij die taak horen: zelfde taak-id, operatie-id, poging (sessie) en invoer-hash."""
    uitvoermap = Path(uitvoermap)
    try:
        k = json.loads((uitvoermap / 'KLAAR').read_text())
        bestanden = k['bestanden']
    except FileNotFoundError:
        return False, 'geen KLAAR'
    except (ValueError, KeyError, TypeError):
        return False, 'KLAAR niet leesbaar'
    if 'resultaat.json' not in bestanden:
        return False, 'KLAAR noemt resultaat.json niet'
    for naam, h in bestanden.items():
        p = uitvoermap / naam
        if '/' in naam or not p.is_file():
            return False, f'KLAAR noemt {naam}, maar dat resultaat ontbreekt'
        if hashlib.sha256(p.read_bytes()).hexdigest() != h:
            return False, f'KLAAR hoort niet bij {naam} (hash wijkt af)'
    if taak is not None:
        if 'taak' not in k:
            return False, 'KLAAR zonder taakidentiteit (taak, op, poging, invoer)'
        verwacht = {'taak': taak.get('id'), 'op': taak.get('op'), 'sessie': taak.get('sessie'), 'invoer_sha256': taak.get('invoer_sha256')}
        for veld, naam in (('taak', 'taak-id'), ('op', 'operatie-id'), ('sessie', 'poging (sessie)'), ('invoer_sha256', 'invoer-hash')):
            if veld == 'invoer_sha256' and not verwacht[veld]:
                continue        # taak van vóór R15 (geen invoer-hash vastgelegd)
            if k.get(veld) != verwacht[veld]:
                return False, f'KLAAR hoort bij een andere {naam} ({str(k.get(veld))[:24]}, taak heeft {str(verwacht[veld])[:24]})'
    return True, ''


def _wacht(seconden, hartslag, stil):
    eind = time.monotonic() + seconden
    while time.monotonic() < eind:
        if not stil:
            hartslag()
        time.sleep(min(0.1, max(0.0, eind - time.monotonic())))


KWAAD_NAAM = '<img src=x onerror="window.__xss=1">Kwaad onderwerp'
KWAAD_ZIN = '<script>window.__xss=2</script> en <a href="javascript:window.__xss=3">klik</a>'


def nep_onderzoek(invoer, cfg):
    """Vaste uitvoer. Eerste ronde: 6 onderwerpen. Vervolgronde: alle bestaande items mét id terug (één herschreven),
    3 nieuwe zonder id, en (als herhaal_afgekeurd) één weggeklikt onderwerp opnieuw voorgesteld zonder id."""
    vraag = invoer['briefing'].get('vraag', '')
    ronde = invoer.get('ronde', 1)
    bestaande = list(invoer.get('bestaande', []))
    n_weg = int(cfg.get('laat_weg') or 0)
    if n_weg:
        niet_gekozen = [b for b in bestaande if not b.get('gekozen')]
        weg_ids = {b['id'] for b in niet_gekozen[-n_weg:]}
        bestaande = [b for b in bestaande if b['id'] not in weg_ids]
    items = []
    for i, b in enumerate(bestaande):
        it = {k: b[k] for k in ('id', 'naam', 'zin', 'labels', 'verdieping', 'bronnen') if k in b}
        if i == 0:
            it['zin'] = (b.get('zin') or '') + f' (herschreven in ronde {ronde})'
        items.append(it)
    nieuw = 6 if not invoer.get('bestaande') else 3
    for j in range(1, nieuw + 1):
        nr = f'{ronde}.{j}'
        items.append({
            'naam': f'NEP-onderwerp {nr}',
            'zin': f'Vaste nep-uitvoer {nr} bij de vraag: {vraag[:80]}',
            'labels': ['nep-uitvoerder'],
            'verdieping': [{'soort': 'h', 'tekst': 'Wat'},
                           {'soort': 'p', 'tekst': f'Nep-verdieping {nr}; geen echte bron, geen modelaanroep.'}],
            'bronnen': [{'tekst': f'voorbeeldbron {nr}', 'url': f'https://example.org/nep/{nr}'}],
        })
    if cfg.get('onzeker'):
        eerste = next((it for it in items if 'id' not in it), None)
        if eerste:
            eerste['onzeker'] = [
                {'claim_id': f'nep-r{ronde}-cijfer', 'soort': 'cijfer', 'tekst': f'NEP: 37% van de bedrijven gebruikt dit al (ronde {ronde})',
                 'reden': 'één bron, niet bevestigd door de andere engines', 'bron': 'https://example.org/nep/cijfer'},
                {'claim_id': f'nep-r{ronde}-citaat', 'soort': 'citaat', 'tekst': 'NEP: "Dit verandert alles" (toegeschreven aan een bestuurder)',
                 'reden': 'citaat zonder primaire bron', 'bron': ''}]
            # R31: een zekere controleclaim (meerdere bronnen); die mag géén controlepunt worden
            eerste['claims'] = [
                {'claim_id': f'nep-r{ronde}-zeker', 'soort': 'cijfer', 'tekst': f'NEP: het rapport verscheen in 2026 (ronde {ronde})',
                 'onzeker': False, 'reden': '', 'bron': 'https://example.org/nep/zeker'}]
    if cfg.get('kwaad'):
        items.append({'naam': KWAAD_NAAM, 'zin': KWAAD_ZIN, 'labels': ['<b onmouseover="window.__xss=4">label</b>'],
                      'verdieping': [{'soort': 'p', 'tekst': '<svg onload="window.__xss=5">',
                                      'links': [{'tekst': 'javascript-link', 'url': 'javascript:window.__xss=6'},
                                                {'tekst': 'goede link', 'url': 'https://example.org/goed'}]}],
                      'bronnen': [{'tekst': 'javascript-bron', 'url': 'javascript:window.__xss=7'},
                                  {'tekst': 'data-bron', 'url': 'data:text/html,<script>window.__xss=8</script>'},
                                  {'tekst': 'goede bron', 'url': 'https://example.org/bron'}]})
    if cfg.get('verzin_id') and items:
        items[0] = dict(items[0], id='it-00000000-0000-0000-0000-000000000000')
    fout = cfg.get('id_fout')
    if fout and invoer.get('bestaande'):
        if fout == 'ontbrekend':
            items[0] = {k: v for k, v in items[0].items() if k != 'id'}
        elif fout == 'dubbel':
            items.append(dict(items[0]))
        elif fout == 'onbekend':
            items.append(dict(items[-1], id=f'it-{uuid.uuid4()}', naam='NEP: zelf verzonnen id'))
        elif fout == 'artikelvreemd':
            items.append(dict(items[-1], id=cfg.get('vreemd_id'), naam='NEP: id uit een ander artikel'))
    if cfg.get('herhaal_afgekeurd') and invoer.get('afgekeurd'):
        a = invoer['afgekeurd'][0]
        items.append({'naam': a['naam'], 'zin': 'Opnieuw voorgesteld (de studio moet dit weren).', 'labels': ['nep-uitvoerder'],
                      'verdieping': [], 'bronnen': []})
    return {'items': items}


def nep_engine_onderzoek(engine, invoer, cfg):
    """Eén nep-engine van de onderzoeksronde. De basislijst (nep_onderzoek) is de gezamenlijke uitkomst: claude3 levert alle
    onderwerpen, codex2 de oneven en gemini de even posities; elk onderwerp komt dus bij twee engines voor en de samenvoeging
    ontdubbelt het. Met engine_eigen levert elke engine ook één eigen onderwerp, en codex2 één dubbel met een andere schrijfwijze
    en een extra bron (de samenvoeging moet die herkennen en de bronnen bundelen)."""
    basis = nep_onderzoek(invoer, cfg)['items']
    if engine == 'claude3':
        items = [dict(it) for it in basis]
    elif engine == 'codex2':
        items = [dict(it) for i, it in enumerate(basis) if i % 2 == 0]
    else:
        items = [dict(it) for i, it in enumerate(basis) if i % 2 == 1]
    if cfg.get('engine_eigen'):
        ronde = invoer.get('ronde', 1)
        items.append({'naam': f'NEP-{engine}-eigen {ronde}', 'zin': f'Alleen {engine} vond dit onderwerp (nep).',
                      'labels': ['nep-uitvoerder'], 'verdieping': [],
                      'bronnen': [{'tekst': f'{engine}-bron', 'url': f'https://example.org/nep/{engine}/{ronde}'}]})
        if engine == 'codex2' and basis:
            dubbel = next((it for it in basis if 'id' not in it), None)
            if dubbel:
                items.append(dict(dubbel, naam=dubbel['naam'].upper() + '  ', bronnen=list(dubbel.get('bronnen', [])) +
                                  [{'tekst': 'codex2-extra', 'url': f'https://example.org/nep/codex2-extra/{ronde}'}]))
    return {'engine': engine, 'items': items}


def _sleutel(it):
    return ('id', it['id']) if it.get('id') else ('naam', ' '.join(str(it.get('naam', '')).lower().split()))


def voeg_samen(bronnen):
    """C10: voeg de lijsten van de engines samen tot één ontdubbelde lijst (zoals ai-trends-2027). Hetzelfde onderwerp (zelfde
    id, of zonder id dezelfde naam ongeacht hoofdletters en spaties) wordt één item; de bronnen worden gebundeld (uniek op URL)
    en `herkomst` noemt per item de engines. Twee keer hetzelfde id binnen één engine wordt NIET ontdubbeld: dat is een fout van
    de uitvoerder en de studio weigert het (D05). Dezelfde naam zonder id binnen één engine wordt wel samengevoegd.
    Volgorde: eerste voorkomen, engines in vaste volgorde."""
    uit, plek, herkomst = [], {}, []
    for engine, items in bronnen:
        eigen = set()
        for it in items:
            k = _sleutel(it)
            if (k in eigen and k[0] == 'id') or k not in plek:
                plek.setdefault(k, len(uit))
                uit.append(dict(it))
                herkomst.append([engine])
            else:
                i = plek[k]
                urls = {b.get('url') for b in uit[i].get('bronnen', [])}
                extra = [b for b in it.get('bronnen', []) if b.get('url') not in urls]
                if extra:
                    uit[i] = dict(uit[i], bronnen=list(uit[i].get('bronnen', [])) + extra)
                if engine not in herkomst[i]:
                    herkomst[i].append(engine)
            eigen.add(k)
    return uit, herkomst


def nep_outline(invoer, cfg):
    """Eerste versie: 3 titels, opening, één onderdeel per gekozen onderzoeksitem, slot. Nieuwe versie: alle
    bestaande titels en onderdelen mét id terug, commentaar verwerkt, plus één nieuwe titel."""
    ronde = invoer.get('ronde', 1)
    if invoer.get('bestaande'):
        b = invoer['bestaande']
        commentaar = invoer.get('keuzes', {}).get('commentaar', {})
        titels = [dict(t) for t in b['titels']]
        titels.append({'tekst': f'NEP-titel {ronde}.1 (nieuw in versie {ronde})', 'eng': '', 'pct': '', 'waarom': 'nep'})
        onderdelen = []
        for o in b['onderdelen']:
            o = dict(o)
            if commentaar.get(o['id']):
                o['blokken'] = list(o.get('blokken', [])) + [{'soort': 'p', 'tekst': f'Verwerkt commentaar: {commentaar[o["id"]]}'}]
            onderdelen.append(o)
        if cfg.get('verzin_id'):
            onderdelen.append({'id': 'it-00000000-0000-0000-0000-000000000000', 'kop': 'verzonnen', 'blokken': []})
        fout = cfg.get('outline_id_fout')
        if fout == 'ontbrekend' and onderdelen:
            onderdelen[1 if len(onderdelen) > 1 else 0] = {k: v for k, v in onderdelen[1 if len(onderdelen) > 1 else 0].items() if k != 'id'}
        elif fout == 'ontbrekend_titel' and titels:
            titels[0] = {k: v for k, v in titels[0].items() if k != 'id'}
        elif fout == 'dubbel' and onderdelen:
            onderdelen.append(dict(onderdelen[0]))
        elif fout == 'artikelvreemd':
            onderdelen.append({'id': cfg.get('vreemd_id'), 'kop': 'NEP: id uit een ander artikel', 'blokken': []})
        return {'titels': titels, 'onderdelen': onderdelen}
    vraag = invoer['briefing'].get('vraag', '')
    titels = [{'tekst': f'NEP-titel {i}: {vraag[:60]}', 'eng': '', 'pct': '', 'waarom': 'nep'} for i in (1, 2, 3)]
    onderdelen = [{'kop': 'Opening', 'soort': 'blok', 'blokken': [{'soort': 'p', 'tekst': f'Opening bij: {vraag[:80]}'}]}]
    for it in invoer.get('gekozen', []):
        bl = [{'soort': 'p', 'tekst': it.get('zin', '')}]
        if it.get('commentaar'):
            bl.append({'soort': 'p', 'tekst': f'Commentaar Richard: {it["commentaar"]}'})
        onderdelen.append({'kop': it['naam'], 'soort': 'sec', 'bron_item': it['id'], 'blokken': bl})
    onderdelen.append({'kop': 'Slot', 'soort': 'blok', 'blokken': [{'soort': 'p', 'tekst': 'Slot (nep).'}]})
    return {'titels': titels, 'onderdelen': onderdelen}


def nep_werkplek(invoer, cfg):
    return {'outline_versie': invoer['outline_versie'], 'outline_sha256': invoer['outline_sha256'],
            'titel': invoer.get('titel'), 'let_op': 'fase 1: alleen de bronverwijzing; de werkplek zelf is fase 2'}


def nep_droogloop(invoer, cfg):
    """wp-droogloop (v4 §13.5/§14.3): één verslag van de hele keten, alles droog; er wordt niets extern geschreven."""
    return {'droog': True, 'titel': invoer.get('titel'), 'slug': invoer.get('slug'), 'taal': invoer.get('taal'),
            'stappen': [{'stap': s, 'uitkomst': 'droog: zou worden uitgevoerd', 'extern_geschreven': False}
                        for s in ('omzetting', 'concept', 'topbeeld', 'live')],
            'let_op': 'nep-droogloop in fase 1; de echte WP-acties komen in fase 3'}


BRIEFING_VAST = ('vraag', 'invalshoek', 'doelgroep', 'deelonderwerpen', 'links')


def nep_briefing(invoer, cfg):
    """C15 (nep voor claude3): voeg de oorspronkelijke keuze (X) en de toevoegingen (bijv. 'Y' en 'O', één per regel) samen tot één
    volledige briefing: vraag, invalshoek, doelgroep, deelonderwerpen en links. Een regel 'invalshoek: …', 'doelgroep: …' of
    'vraag: …' vervangt dat veld; een URL komt bij de links; elke andere regel wordt een deelonderwerp. Vaste uitvoer, geen modelaanroep."""
    b = invoer.get('briefing') or {}
    regels = [r.strip(' -*\t') for r in re.split(r'[\n;]+', invoer.get('aanvulling') or '') if r.strip(' -*\t')]
    vervang = {}
    nieuw_deel, nieuwe_links = [], []
    for r in regels:
        m = re.match(r'(vraag|invalshoek|doelgroep)\s*:\s*(.+)$', r, re.I)
        if m:
            vervang[m.group(1).lower()] = m.group(2).strip()
        elif re.fullmatch(r'https?://\S+', r):
            nieuwe_links.append(r)
        else:
            nieuw_deel.append(r)
    deel = [x.strip() for x in (b.get('deelonderwerpen') or '').split('\n') if x.strip()]
    deel += [x for x in nieuw_deel if x not in deel]
    links = [x.strip() for x in (b.get('links') or '').split('\n') if x.strip()]
    links += [x['link'] for x in (b.get('inspiratie') or []) if x.get('link') and x['link'] not in links]
    links += [x for x in nieuwe_links if x not in links]
    vraag = vervang.get('vraag') or b.get('vraag') or (b.get('inspiratie') or [{}])[0].get('titel', '')
    if nieuw_deel and 'vraag' not in vervang:
        vraag = f'{vraag}, met aandacht voor ' + (' en '.join(nieuw_deel) if len(nieuw_deel) < 3 else ', '.join(nieuw_deel[:-1]) + ' en ' + nieuw_deel[-1])
    invalshoek = vervang.get('invalshoek') or b.get('invalshoek') or f'Wat dit betekent voor de lezer, uitgewerkt via: {", ".join(deel) or vraag} (nep-voorstel)'
    doelgroep = vervang.get('doelgroep') or b.get('doelgroep') or 'lezers van de blog (nep-voorstel)'
    return {'briefing': {'vraag': vraag, 'invalshoek': invalshoek, 'doelgroep': doelgroep, 'deelonderwerpen': '\n'.join(deel),
                         'links': '\n'.join(links)},
            'toelichting': f'samengevoegd: oorspronkelijke keuze + {len(regels)} toevoeging(en) (nep-uitvoerder, geen modelaanroep)'}


NEP = {'onderzoek-ronde': nep_onderzoek, 'outline-maak': nep_outline, 'werkplek-aanmaak': nep_werkplek,
       'wp-droogloop': nep_droogloop, 'briefing-compleet': nep_briefing}


def crash(punt, cfg):
    """Proefgrens (B04): het hele serverproces stopt hard, zonder opruimen, precies op deze grens."""
    if cfg.get('crash') == punt:
        os._exit(70)


def _regel(pad, obj):
    with open(pad, 'a', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')
        f.flush()
        os.fsync(f.fileno())


def nep_uitvoerder(soort, invoer, uitvoermap, hartslag, cfg, runs_pad=None, taak_id=None, sessie=None, op=None):
    if soort not in NEP:
        raise RuntimeError(f'geen uitvoerder voor taaksoort {soort} in fase 1')
    uitvoermap = Path(uitvoermap)
    uitvoermap.mkdir(parents=True, exist_ok=True)
    engines = ENGINES.get(soort, [])
    identiteit = {'taak': taak_id, 'op': op, 'sessie': sessie, 'invoer_sha256': invoer_hash(invoer)}   # R17: deze poging, deze invoer
    if runs_pad:
        _regel(runs_pad, {'taak': taak_id, 'soort': soort, 'sessie': sessie, 'engines': engines, 'tijd': time.time()})
    (uitvoermap / 'ontvangen.json').write_text(json.dumps(invoer, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    with open(uitvoermap / 'log.txt', 'a', encoding='utf-8') as log:
        log.write(f'start {soort} sessie {sessie}\n')
        if cfg.get('log_geheim'):
            log.write(str(cfg['log_geheim']) + '\n')
    stil = bool(cfg.get('stil', {}).get(soort))
    crash('na_start', cfg)
    _wacht(float(cfg.get('vertraging', {}).get(soort, 0)), hartslag, stil)
    if cfg.get('fout', {}).get(soort):
        raise RuntimeError(str(cfg['fout'][soort]))
    extra = {}
    if soort == 'onderzoek-ronde':
        resultaat, extra = _onderzoek_drie_engines(invoer, uitvoermap, hartslag, cfg, runs_pad, taak_id, sessie)
    else:
        resultaat = NEP[soort](invoer, cfg)
        if soort in ENGINES:
            if runs_pad:
                _regel(Path(runs_pad).with_name('engine-runs.jsonl'), {'taak': taak_id, 'soort': soort, 'engine': OUTLINE_ENGINE,
                                                                        'sessie': sessie, 'uitkomst': 'ok', 'tijd': time.time()})
            resultaat['engines'] = [{'engine': OUTLINE_ENGINE, 'wat': ONDERZOEK_ENGINES[OUTLINE_ENGINE], 'status': 'ok'}]
    resultaat['sessie'] = sessie
    deels = float((cfg.get('deels') or {}).get(soort, 0))
    if deels:       # F3-04: halfgeschreven uitvoer (de studio en de pagina's mogen die niet openen)
        data = (json.dumps(resultaat, ensure_ascii=False, indent=1) + '\n').encode('utf-8')
        with open(uitvoermap / 'resultaat.json', 'wb') as f:
            f.write(data[:len(data) // 2])
            f.flush()
            os.fsync(f.fileno())
        _wacht(deels, hartslag, stil)

    def voor_klaar():
        crash('voor_klaar', cfg)
        _wacht(float((cfg.get('klaar_pauze') or {}).get(soort, 0)), hartslag, stil)     # F3-04: KLAAR uitgesteld
    schrijf_resultaat(uitvoermap, resultaat, klaar=not cfg.get('geen_klaar', {}).get(soort), extra=extra, identiteit=identiteit,
                      voor_klaar=voor_klaar)


def _onderzoek_drie_engines(invoer, uitvoermap, hartslag, cfg, runs_pad, taak_id, sessie):
    """C10: roep de drie engines aan (nep), schrijf per engine `bron-<engine>.json` en voeg samen. Valt een engine uit, dan
    staat dat in `engines.json` en faalt de taak met de naam van de engine; er komt geen resultaat met twee bronnen."""
    status, bronnen, extra = [], [], {}
    for engine, wat in ONDERZOEK_ENGINES.items():
        hartslag()
        uitval = (cfg.get('engine_uit') or {}).get(engine)
        if runs_pad:
            _regel(Path(runs_pad).with_name('engine-runs.jsonl'), {'taak': taak_id, 'soort': 'onderzoek-ronde', 'engine': engine,
                                                                    'sessie': sessie, 'uitkomst': 'uit' if uitval else 'ok',
                                                                    'tijd': time.time()})
        if uitval:
            status.append({'engine': engine, 'wat': wat, 'status': 'uit', 'reden': str(uitval)})
            continue
        # R31: elke engine registreert de invoer die ze werkelijk kreeg (ook in KLAAR opgenomen)
        ontvangen = json.loads(json.dumps(invoer, ensure_ascii=False))
        extra[f'ontvangen-{engine}.json'] = schrijf_json(uitvoermap / f'ontvangen-{engine}.json', ontvangen)
        uit = nep_engine_onderzoek(engine, ontvangen, cfg)
        naam = f'bron-{engine}.json'
        extra[naam] = schrijf_json(uitvoermap / naam, dict(uit, sessie=sessie, wat=wat))
        status.append({'engine': engine, 'wat': wat, 'status': 'ok', 'aantal': len(uit['items']), 'bestand': naam,
                       'sha256': extra[naam]})
        bronnen.append((engine, uit['items']))
    schrijf_json(uitvoermap / 'engines.json', {'taak': taak_id, 'sessie': sessie, 'engines': status})
    uitgevallen = [s for s in status if s['status'] != 'ok']
    if uitgevallen:
        raise RuntimeError('onderzoek via drie engines onvolledig: ' +
                           '; '.join(f"{s['engine']} ({s['wat']}) viel uit: {s['reden']}" for s in uitgevallen) +
                           f'; geen ronde met {len(status) - len(uitgevallen)} bronnen gemaakt')
    weg = cfg.get('engine_stil_weg')
    if weg:      # kapotte uitvoerder (proef): laat één engine stil weg uit de samenvoeging en de status
        bronnen = [b for b in bronnen if b[0] != weg]
        status = [s for s in status if s['engine'] != weg]
    items, herkomst = voeg_samen(bronnen)
    totaal = sum(len(b[1]) for b in bronnen)
    return {'items': items, 'herkomst': herkomst, 'engines': status,
            'samenvoeging': {'aangeleverd': totaal, 'uniek': len(items), 'dubbel': totaal - len(items)}}, extra


def schrijf_onderzoek_uitvoer(uitvoermap, invoer, cfg=None, klaar=True):
    """Schrijf de complete uitvoer van een onderzoeksronde zoals de drie-engine-uitvoerder (bronbestanden, engines.json,
    resultaat.json en KLAAR), zonder de takenrij. Voor herstelproeven: een uitvoerder die buiten de studio klaar werd."""
    c = json.loads(json.dumps(NEP_STANDAARD))
    c.update(cfg or {})
    uitvoermap = Path(uitvoermap)
    uitvoermap.mkdir(parents=True, exist_ok=True)
    invoer = {k: v for k, v in invoer.items() if k != '_rev'}
    # de identiteit van de taak waarvoor deze uitvoer is (taak.json naast de uitvoermap), zoals een echte uitvoerder die meekrijgt
    try:
        t = json.loads((uitvoermap.parent / 'taak.json').read_text(encoding='utf-8'))
        identiteit = {'taak': t.get('id'), 'op': t.get('op'), 'sessie': t.get('sessie'), 'invoer_sha256': invoer_hash(invoer)}
    except (OSError, ValueError):
        identiteit = None
    resultaat, extra = _onderzoek_drie_engines(invoer, uitvoermap, lambda: None, c, None, None, identiteit and identiteit['sessie'])
    schrijf_resultaat(uitvoermap, resultaat, klaar=klaar, extra=extra, identiteit=identiteit)


class Takenrij:
    def __init__(self, studio, max_tegelijk=2, hartslag_max=600.0, tijdslimiet=None, nep_config=None):
        self.studio = studio
        self.max_tegelijk = max_tegelijk
        self.hartslag_max = hartslag_max
        self.tijdslimiet = tijdslimiet or {'onderzoek-ronde': 1200, 'outline-maak': 600, 'werkplek-aanmaak': 300, 'wp-droogloop': 300,
                                           'briefing-compleet': 600}
        self.nep_config = nep_config
        self.q = queue.Queue()
        self.lopend = {}
        self._lock = threading.Lock()
        self.max_gelijktijdig_gezien = 0
        self._gestart = False

    def start(self):
        if self._gestart:
            return
        self._gestart = True
        for i in range(self.max_tegelijk):
            threading.Thread(target=self._werker, name=f'takenrij-{i}', daemon=True).start()
        threading.Thread(target=self._waakhond, name='takenrij-waakhond', daemon=True).start()

    def plaats(self, slug, taak_id, doel=None):
        """`doel`: wie de taak bijhoudt (standaard de studio; topic-generator: studio.topics.Topics). Een doel levert opslag,
        taak_gestart/extern/fout/klaar en eventueel eigen taaksoorten, tijdslimiet en uitvoerder; de rij en het maximum zijn gedeeld."""
        crash('voor_dispatch', self.cfg())     # proefgrens R12: taak en operatie-id staan in de WAL, nog niet in de rij
        self.q.put((slug, taak_id, doel))

    def _werker(self):
        while True:
            slug, taak_id, doel = self.q.get()
            try:
                self._voer_uit(slug, taak_id, doel)
            except Exception as e:     # nooit een werkthread verliezen
                try:
                    (doel or self.studio).taak_fout(slug, taak_id, f'interne fout: {type(e).__name__}: {e}')
                except Exception:
                    pass
            finally:
                self.q.task_done()

    def cfg(self):
        return lees_nep_config(self.nep_config) if self.nep_config else json.loads(json.dumps(NEP_STANDAARD))

    def _voer_uit(self, slug, taak_id, doel=None):
        cfg = self.cfg()
        st = doel or self.studio
        soorten = getattr(st, 'taaksoorten', TAAKSOORTEN)
        sessie = f'sessie-{uuid.uuid4().hex[:12]}'
        taak = st.taak_gestart(slug, taak_id, sessie)
        if not taak:
            return
        soort = taak['soort']
        if soort not in soorten:
            st.taak_fout(slug, taak_id, f'onbekende taaksoort {soort!r}')
            return
        crash('voor_start', cfg)
        tmap = st.opslag.pad(slug, f'taken/{taak_id}')
        uitvoer = tmap / 'uitvoer'
        uitvoer.mkdir(parents=True, exist_ok=True)
        invoer = st.opslag.lees(slug, f'taken/{taak_id}/invoer.json')
        invoer = {k: v for k, v in invoer.items() if k != '_rev'}
        if taak.get('invoer_sha256') and invoer_hash(invoer) != taak['invoer_sha256']:
            # R15/R22: de uitvoerder krijgt alleen exact de goedgekeurde snapshot; een gewijzigde invoer wordt nooit uitgevoerd
            st.taak_fout(slug, taak_id, 'invoer wijkt af van de goedgekeurde snapshot (invoer-hash); niet uitgevoerd')
            return
        if soorten[soort]['extern']:
            # vastgelegd vóór de aanroep: na een crash weet de studio dat er misschien extern iets gebeurd is
            if not st.taak_extern(slug, taak_id):
                return
        uitvoerder = getattr(st, 'uitvoerder', None) or nep_uitvoerder
        limiet = getattr(st, 'tijdslimiet', {}).get(soort) or self.tijdslimiet.get(soort, 600)
        info = {'slug': slug, 'hartslag': time.time(), 'start': time.time(), 'afgehandeld': False, 'doel': st}
        with self._lock:
            self.lopend[taak_id] = info
            self.max_gelijktijdig_gezien = max(self.max_gelijktijdig_gezien, len(self.lopend))
        res = {}

        def hartslag():
            info['hartslag'] = time.time()

        def doel():
            try:
                uitvoerder(soort, invoer, uitvoer, hartslag, cfg, runs_pad=st.opslag.wortel / 'uitvoerder-runs.jsonl',
                           taak_id=taak_id, sessie=sessie, op=taak.get('op'))
                res['ok'] = True
            except Exception as e:
                res['fout'] = f'{type(e).__name__}: {e}'

        try:
            t = threading.Thread(target=doel, name=f'uitvoerder-{taak_id}', daemon=True)
            t.start()
            t.join(limiet)
            with self._lock:
                if info['afgehandeld']:
                    return          # waakhond was eerder (verlopen)
                info['afgehandeld'] = True
            if t.is_alive():
                st.taak_fout(slug, taak_id, f'timeout ({limiet:g} s)')
            elif 'fout' in res:
                st.taak_fout(slug, taak_id, f'uitvoerder: {res["fout"]}')
            elif (uitvoer / 'KLAAR').is_file():
                crash('na_extern', cfg)
                if cfg.get('crash') == 'in_verwerking':      # proefgrens R17: WAL-regel van de afronding staat, de stand nog niet
                    st.opslag.na_log_haak = lambda s, ev: os._exit(70) if f'taak {taak_id} ' in ev['wat'] else None
                st.taak_klaar(slug, taak_id)
            else:
                st.taak_fout(slug, taak_id, 'uitvoerder schreef geen KLAAR')
        finally:
            with self._lock:
                self.lopend.pop(taak_id, None)

    def _waakhond(self):
        while True:
            time.sleep(0.2)
            nu = time.time()
            with self._lock:
                verlopen = [(tid, i) for tid, i in self.lopend.items()
                            if not i['afgehandeld'] and nu - i['hartslag'] > self.hartslag_max]
                for _, i in verlopen:
                    i['afgehandeld'] = True
            for tid, i in verlopen:
                try:
                    i['doel'].taak_fout(i['slug'], tid, f'verlopen (geen hartslag > {self.hartslag_max:g} s)')
                except Exception:
                    pass
