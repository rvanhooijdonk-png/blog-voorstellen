# -*- coding: utf-8 -*-
"""Overdracht van browserstanden van de oude github.io-pagina's (ontwerp v4 §13.4, §14.8, §14.9).

Exportvorm (vast in PR 3, tak keuzes-export van blog-voorstellen, gedeeld/werkplek-extra.js):
  {"soort": "blog-voorstellen-keuzes", "versie": 1, "profiel": "<uuid>", "tijd": "<iso>", "herkomst": "<origin>",
   "paginas": [{"pad": "/blog-voorstellen/<map>", "bronhash": "<sha256 van de HTML>" | null,
                "bewaar": {"gek": ["<data-n>", ...], "tekst": {"n<data-n>" | "id<data-id>" | "#alg" | "i<index>": "..."},
                           "radio": {"titel": "<value>"}},
                "weg": {"<data-n>" | "§<n>": {"r": "<reden>", "d": "<datum>"}},
                "log": [{"t": "...", "a": "...", "w": "..."}]}]}
  De export bevat geen titels: een onzekere regel toont het volgnummer uit de export naast het kandidaat-item uit het manifest.

Regels:
- Het importmanifest (`<data>/import/manifest.json`) is bevroren: pad, sha256 van de HTML, titel en URL per volgnummer.
- R04: de regels worden alleen automatisch aan het item-id gekoppeld als de export bewijst op welke bronversie de keuze bewaard
  is (bronhash_bewaard) en die versie, net als de exportversie (bronhash), dezelfde canonieke inhoud heeft als het manifest
  (zie inhoud() en canon()). Anders, ook bij een bronhash gelijk aan het manifest, gaat elke regel van die pagina naar
  'onzeker, beoordelen'. Er wordt nooit stil aan een ander item gekoppeld.
- Meerdere browserprofielen: gelijke waarden worden overgenomen, verschillende waarden vragen per item een keuze (A, B of
  beide commentaren, of de studio houden). Geen 'nieuwste wint'.
- Overnemen gebeurt per artikel met een expliciet akkoord; per profiel wordt geregistreerd welke pagina's verwerkt zijn.
- Doorverwijzing van een oude pagina mag pas als elk geregistreerd profiel die pagina verwerkt heeft, of na Richards akkoord.
"""
import hashlib
import json
import re
from urllib.parse import unquote

from .opslag import Opslag, OpslagFout, atomisch_schrijf, nu_iso, vingerafdruk

REGISTER = 'register'
SOORT = 'blog-voorstellen-keuzes'
LABELS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


class ImportFout(Exception):
    def __init__(self, status, melding, **extra):
        super().__init__(melding)
        self.status, self.melding, self.extra = status, melding, extra


# -- manifest -------------------------------------------------------------------------------------------------------
def manifest_pad(datamap):
    from pathlib import Path
    return Path(datamap) / 'import' / 'manifest.json'


def _norm(t):
    return ' '.join(str(t or '').lower().split())


def indeling(soort, v):
    """R04: de complete sleutel -> item-mapping van één bronversie, zoals de export (D04) ze gebruikt. Dit is de veldmapping:
      onderzoek: '<data-n>' -> naam van het item. Exportvelden: bewaar.gek[] (gekozen), bewaar.tekst['n<data-n>'] (commentaar),
                 weg['<data-n>'] (weg met reden en datum); bewaar.tekst['#alg'] = algemeen (geen item).
      outline:   'titel:<value van de radio>' -> titeltekst  (bewaar.radio.titel)
                 'commentaar:<data-id van .opmw>' -> kop van het onderdeel  (bewaar.tekst['id<data-id>'])
                 'eruit:§<nr>' -> kop van het onderdeel  (weg['§<nr>'])
                 bewaar.tekst['#alg'] = algemeen (geen item). Elke andere sleutel is 'onbekend-veld' en dus onzeker.
    Genormaliseerd met _norm (kleine letters, witruimte samengevoegd)."""
    if soort == 'onderzoek':
        return {str(it['bron_nr']): _norm(it['naam']) for it in v['items']}
    m = {f'titel:{t["bron_nr"]}': _norm(t['tekst']) for t in v['titels']}
    for od in v['onderdelen']:
        if od.get('commentaar_sleutel'):
            m[f'commentaar:{od["commentaar_sleutel"]}'] = _norm(od['kop'])
        if od.get('snr'):
            m[f'eruit:§{od["snr"]}'] = _norm(od['kop'])
    return m


def _blok(b):
    return [b.get('soort') or '', _norm(b.get('tekst')), [str(l.get('url') or '').strip() for l in b.get('links') or []]]


def inhoud(soort, v):
    """R04: de canonieke inhoud van één bronversie; alleen wat een keuze betekenis geeft, niet de bytes van de pagina.
      onderzoek: {'items': {'<data-n>': {'naam', 'zin', 'verdieping': [[soort, tekst, [url, ...]], ...], 'bronnen': [url, ...]}}}
      outline:   {'titels': {'<value>': tekst},
                  'onderdelen': [{'nr', 'kop', 'sleutel' (data-id van .opmw of null), 'snr' (§-nummer of null),
                                  'blokken': [[soort, tekst, [url, ...]], ...]}, ...]}
    Tekst via _norm (kleine letters, witruimte samengevoegd); url's letterlijk (alleen gestript), in paginavolgorde.
    Buiten de canonieke vorm: alles buiten de items/onderdelen (banner, exportknop, kop, scripts, stijl), labels en groepen.
    Een banner of exportknop verandert dus de bytes maar niet de canonieke hash; een andere naam, zin, kop, bron of blokinhoud wel."""
    if soort == 'onderzoek':
        return {'items': {str(it['bron_nr']): {'naam': _norm(it['naam']), 'zin': _norm(it.get('zin')),
                                                'verdieping': [_blok(b) for b in it.get('verdieping') or []],
                                                'bronnen': [str(b.get('url') or '').strip() for b in it.get('bronnen') or []]}
                          for it in v['items']}}
    return {'titels': {str(t['bron_nr']): _norm(t['tekst']) for t in v['titels']},
            'onderdelen': [{'nr': od['nr'], 'kop': _norm(od['kop']), 'sleutel': od.get('commentaar_sleutel'), 'snr': od.get('snr'),
                            'blokken': [_blok(b) for b in od.get('blokken') or []]} for od in v['onderdelen']]}


def canon(c):
    """R04: één canonieke hash per bronversie: sha256 (hex) over json.dumps(inhoud(...), sort_keys=True, ensure_ascii=False) in
    UTF-8, met de standaardscheiders van json.dumps (', ' en ': ')."""
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _bronhistorie(bronmap, pad, soort, lees):
    """R04: alle eerdere versies van <pad>/index.html uit de git-geschiedenis van de bron (alleen gelezen): sha256 van de bytes,
    canonieke hash en mapping. Zonder git-geschiedenis alleen de huidige versie."""
    import os
    import subprocess
    import tempfile
    from pathlib import Path
    try:
        r = subprocess.run(['git', '-C', str(bronmap), 'log', '--format=%H', '--', f'{pad}/index.html'],
                           capture_output=True, text=True, timeout=60)
        commits = r.stdout.split() if r.returncode == 0 else []
    except (OSError, subprocess.SubprocessError):
        commits = []
    uit, gezien = [], set()
    for c in commits:
        data = subprocess.run(['git', '-C', str(bronmap), 'show', f'{c}:{pad}/index.html'], capture_output=True, timeout=60).stdout
        h = hashlib.sha256(data).hexdigest()
        if h in gezien:
            continue
        gezien.add(h)
        with tempfile.TemporaryDirectory(prefix='as-historie-', dir=os.environ.get('TMPDIR') or None) as t:
            (Path(t) / pad).mkdir(parents=True)
            (Path(t) / pad / 'index.html').write_bytes(data)
            try:
                v = lees(t, pad)
                m, ch = indeling(soort, v), canon(inhoud(soort, v))
            except Exception:        # een oude vorm die de lezer niet begrijpt: die versie telt als onbekend
                m, ch = None, None
        uit.append({'commit': c[:12], 'sha256': h, 'canon': ch, 'indeling': m})
    return uit


def bouw_manifest(bronmap, onderzoek, outlines, lees_onderzoek, lees_outline):
    paginas = {}
    versie = {}
    from pathlib import Path
    for pad, slug in onderzoek:
        versie[slug] = versie.get(slug, 0) + 1
        if not (Path(bronmap) / pad / 'index.html').is_file():
            continue
        v = lees_onderzoek(bronmap, pad)
        paginas[pad] = {'soort': 'onderzoek', 'slug': slug, 'versie': versie[slug], 'sha256': v['bron_sha256'],
                        'titel': v['titel'],
                        'items': {it['bron_nr']: {'id': it['id'], 'titel': it['naam'], 'urls': [b['url'] for b in it['bronnen']]}
                                  for it in v['items']}}
        _met_historie(paginas[pad], bronmap, pad, indeling('onderzoek', v), canon(inhoud('onderzoek', v)), lees_onderzoek)
    for pad, slug in outlines:
        if not (Path(bronmap) / pad / 'index.html').is_file():
            continue
        o = lees_outline(bronmap, pad)
        paginas[pad] = {'soort': 'outline', 'slug': slug, 'versie': 1, 'sha256': o['bron_sha256'],
                        'titels': {t['bron_nr']: {'id': t['id'], 'tekst': t['tekst']} for t in o['titels']},
                        'onderdelen': {str(od['nr']): {'id': od['id'], 'kop': od['kop'], 'sleutel': od.get('commentaar_sleutel'),
                                                       'snr': od.get('snr'),
                                                       'urls': [l['url'] for b in od['blokken'] for l in b.get('links', [])]}
                                       for od in o['onderdelen']}}
        _met_historie(paginas[pad], bronmap, pad, indeling('outline', o), canon(inhoud('outline', o)), lees_outline)
    return {'schema': 1, 'bron': str(bronmap), 'paginas': paginas}


def _met_historie(mp, bronmap, pad, nu, ch, lees):
    """R04: canonieke hash van de huidige versie, de bekende bronversies (bytes -> indeling) en per sleutel de items die dat
    volgnummer in eerdere versies had, als dat verschilt ('wisselend'). Een versie die niet te lezen is, maakt alles onzeker."""
    mp['canon'] = ch
    hist = _bronhistorie(bronmap, pad, mp['soort'], lees)
    if not any(h['sha256'] == mp['sha256'] for h in hist):
        hist.insert(0, {'commit': None, 'sha256': mp['sha256'], 'canon': mp['canon'], 'indeling': nu})
    wisselend = {}
    for sleutel, titel in nu.items():
        andere = sorted({h['indeling'][sleutel] for h in hist if h['indeling'] and sleutel in h['indeling']} - {titel})
        if andere:
            wisselend[sleutel] = [titel] + andere
    mp['historie'] = [{'commit': h['commit'], 'sha256': h['sha256'], 'canon': h['canon']} for h in hist]
    mp['wisselend'] = wisselend
    mp['historie_onleesbaar'] = any(h['canon'] is None for h in hist)


def _manifest_bytes(m):
    return (json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + '\n').encode('utf-8')


def bevries_manifest(datamap, manifest):
    """Schrijf het manifest eenmalig. Bestaat het al: alleen een identieke inhoud is goed, anders weigeren (bevroren)."""
    p = manifest_pad(datamap)
    data = _manifest_bytes(manifest)
    if p.is_file():
        laad_manifest(datamap)      # controleert de eigen sha256
        if p.read_bytes() != data:
            raise ImportFout(409, 'importmanifest is bevroren en wijkt af van een nieuwe import; niets overschreven')
        return 'ongewijzigd'
    atomisch_schrijf(p, data)
    atomisch_schrijf(p.with_name('manifest.sha256'), f'{hashlib.sha256(data).hexdigest()}  manifest.json\n'.encode())
    return 'bevroren'


def laad_manifest(datamap):
    p = manifest_pad(datamap)
    if not p.is_file():
        raise ImportFout(409, 'geen importmanifest; draai eerst import.py')
    data = p.read_bytes()
    som = p.with_name('manifest.sha256')
    verwacht = som.read_text().split()[0] if som.is_file() else None
    if verwacht != hashlib.sha256(data).hexdigest():
        raise ImportFout(409, 'importmanifest is gewijzigd sinds het bevriezen (sha256 klopt niet); import geweigerd')
    return json.loads(data)


# -- export ---------------------------------------------------------------------------------------------------------
# R32 (F3-06): grenzen van het geneste exportschema (aantallen en lengtes in tekens). Alles wat erbuiten valt, wordt vóór het
# schrijven geweigerd: 400 bij een verkeerd type of ontbrekend veld, 413 bij te veel elementen of een te lange tekst.
EXPORT_GRENZEN = {'paginas': 500, 'pad': 500, 'tijd': 64, 'herkomst': 300, 'gek': 2000, 'gek_waarde': 50, 'tekst': 2000,
                  'sleutel': 200, 'tekst_waarde': 20000, 'radio': 200, 'radio_waarde': 500, 'weg': 2000, 'weg_reden': 5000,
                  'weg_datum': 64, 'log': 20000, 'log_velden': 10, 'log_waarde': 5000}


def _schema(pg, wat):
    """R32: één exportpagina tegen het schema van PR 3 (bewaar.gek/tekst/radio, weg, log)."""
    G = EXPORT_GRENZEN
    waar = pg['pad'][:80]

    def fout(status, tekst):
        raise ImportFout(status, f'export ongeldig bij {waar}: {tekst}; niets opgeslagen')

    def tekst(x, maximum, naam, leeg=False):
        if x is None and leeg:
            return
        if not isinstance(x, str):
            fout(400, f'{naam} moet tekst zijn (kreeg {type(x).__name__})')
        if len(x) > maximum:
            fout(413, f'{naam} is te lang ({len(x)} tekens, maximaal {maximum})')

    def woordenboek(x, maximum, naam):
        if not isinstance(x, dict):
            fout(400, f'{naam} moet een object zijn (kreeg {type(x).__name__})')
        if len(x) > maximum:
            fout(413, f'{naam} heeft te veel sleutels ({len(x)}, maximaal {maximum})')
        for k in x:
            tekst(k, G['sleutel'], f'sleutel in {naam}')
        return x

    b = pg.get('bewaar')
    if b is not None:
        woordenboek(b, 10, 'bewaar')
        gek = b.get('gek')
        if gek is not None:
            if not isinstance(gek, list):
                fout(400, f'bewaar.gek moet een lijst zijn (kreeg {type(gek).__name__})')
            if len(gek) > G['gek']:
                fout(413, f'bewaar.gek heeft te veel elementen ({len(gek)}, maximaal {G["gek"]})')
            for x in gek:
                if isinstance(x, bool) or not isinstance(x, (str, int)):
                    fout(400, f'bewaar.gek bevat een {type(x).__name__}; alleen volgnummers (tekst of getal)')
                tekst(str(x), G['gek_waarde'], 'volgnummer in bewaar.gek')
        for naam, maximum, wmax in (('tekst', G['tekst'], G['tekst_waarde']), ('radio', G['radio'], G['radio_waarde'])):
            if b.get(naam) is not None:
                for v in woordenboek(b[naam], maximum, f'bewaar.{naam}').values():
                    tekst(v, wmax, f'waarde in bewaar.{naam}', leeg=True)
    if pg.get('weg') is not None:
        for w in woordenboek(pg['weg'], G['weg'], 'weg').values():
            if isinstance(w, dict):
                tekst(w.get('r'), G['weg_reden'], 'weg.r', leeg=True)
                tekst(w.get('d'), G['weg_datum'], 'weg.d', leeg=True)
            else:
                tekst(w, G['weg_reden'], 'weg (reden)')       # oudere vorm: alleen de reden
    log = pg.get('log')
    if log is not None:
        if not isinstance(log, list):
            fout(400, f'log moet een lijst zijn (kreeg {type(log).__name__})')
        if len(log) > G['log']:
            fout(413, f'log heeft te veel regels ({len(log)}, maximaal {G["log"]})')
        for r in log:
            for v in woordenboek(r, G['log_velden'], 'logregel').values():
                tekst(v, G['log_waarde'], 'waarde in logregel', leeg=True)


def valideer_export(e):
    if not isinstance(e, dict) or e.get('soort') != SOORT:
        raise ImportFout(400, f"geen export van soort '{SOORT}'")
    if e.get('versie') != 1 or isinstance(e.get('versie'), bool):
        raise ImportFout(400, f'exportversie {e.get("versie")!r} onbekend (alleen versie 1)')
    if not isinstance(e.get('profiel'), str) or not re.fullmatch(r'[0-9A-Za-z-]{8,64}', e['profiel']):
        raise ImportFout(400, 'export zonder geldig browserprofiel-id')
    for veld in ('tijd', 'herkomst'):
        if e.get(veld) is not None and (not isinstance(e[veld], str) or len(e[veld]) > EXPORT_GRENZEN[veld]):
            raise ImportFout(400, f'export: {veld} moet tekst zijn van hoogstens {EXPORT_GRENZEN[veld]} tekens')
    if not isinstance(e.get('paginas'), list):
        raise ImportFout(400, 'export zonder paginas')
    if len(e['paginas']) > EXPORT_GRENZEN['paginas']:
        raise ImportFout(413, f'export heeft te veel pagina\'s ({len(e["paginas"])}, maximaal {EXPORT_GRENZEN["paginas"]})')
    for p in e['paginas']:
        if not isinstance(p, dict) or not isinstance(p.get('pad'), str):
            raise ImportFout(400, 'pagina zonder pad')
        ontleed = unquote(unquote(p['pad'])).replace('\\', '/')       # R32: ook gecodeerde traversal (%2e%2e, %2f, %252e)
        if len(p['pad']) > 500 or '..' in ontleed.split('/') or any(ord(t) < 32 for t in ontleed):
            raise ImportFout(400, f'ongeldig pad in de export: {p["pad"][:80]!r}')       # R32: geen traversal of stuurtekens
        for veld in ('bronhash', 'bronhash_bewaard'):
            if p.get(veld) is not None and not re.fullmatch(r'[0-9a-f]{64}', str(p[veld])):
                raise ImportFout(400, f'ongeldige {veld} bij {p["pad"][:80]}')
        _schema(p, 'pagina')
    return e


def koppel_pad(pad, manifest):
    p = re.sub(r'/index\.html$', '', pad.strip()).rstrip('/')
    beste = None
    for k in manifest['paginas']:
        if p == '/' + k or p.endswith('/' + k) or p == k:
            if beste is None or len(k) > len(beste):
                beste = k
    return beste


def _str(x):
    return '' if x is None else str(x)


def _sleutel(mp, veld, nr, waarde):
    if mp['soort'] == 'onderzoek' and veld in ('gekozen', 'commentaar', 'weg'):
        return str(nr)
    if veld == 'titel':
        return f'titel:{waarde}'
    if veld == 'commentaar':
        return f'commentaar:{nr}'
    if veld == 'eruit':
        return f'eruit:{nr}'
    return None


def zekerheid(mp, pg, veld, nr, waarde):
    """R04: (zeker, reden) voor één regel uit een exportpagina (veld None: de pagina als geheel). Zeker alleen met bewijs van de
    bronversie waarop de keuze bewaard is: de export noemt die (bronhash_bewaard), het is een bekende bronversie van deze pagina
    en die heeft dezelfde canonieke inhoud als het manifest; ook de bronversie waarop de export gemaakt is (bronhash) is bekend en
    heeft die inhoud. Zonder bronhash_bewaard blijft elke regel onzeker, ook als de bronhash gelijk is aan het manifest: de huidige
    pagina zegt niets over de versie waarop de browser de keuze ooit opsloeg. Nooit stil aan een ander item koppelen."""
    bron = pg.get('bronhash')
    bewaard = pg.get('bronhash_bewaard')
    canon_van = {h['sha256']: h['canon'] for h in mp.get('historie', [])}
    canon_van[mp['sha256']] = mp.get('canon')
    if bron is None:
        return False, 'export zonder bronhash'
    if bron not in canon_van:
        return False, 'bronhash is geen bekende bronversie van deze pagina'
    if 'canon' in mp and canon_van[bron] != mp['canon']:
        return False, 'export gemaakt op een bronversie met een andere inhoud (andere nummers, items of tekst)'
    if not bewaard:
        sleutel = _sleutel(mp, veld, nr, waarde)
        reden = ('de export noemt niet op welke bronversie de keuze bewaard is (bronhash_bewaard ontbreekt); ook bij een gelijke '
                 'bronhash niet zeker, zonder historische bronversie in de export')
        if sleutel and sleutel in (mp.get('wisselend') or {}):
            reden += '; dit nummer hoorde in een eerdere bronversie bij een ander item (' + ' / '.join(mp['wisselend'][sleutel][:3]) + ')'
        return False, reden
    if bewaard not in canon_van or canon_van[bewaard] is None:
        return False, 'keuzes bewaard bij een onbekende bronversie'
    if 'canon' not in mp:           # manifest van vóór R04: alleen de bytes
        return (bewaard == mp['sha256'], '' if bewaard == mp['sha256'] else 'keuzes bewaard bij een andere bronversie')
    if canon_van[bewaard] != mp['canon']:
        return False, 'keuzes bewaard bij een bronversie met een andere inhoud (verwisselde nummers of andere tekst); niet herkoppeld'
    return True, ''


def pagina_hash(pg):
    """F1-09: inhoud van één exportpagina (keuzes, tekst, weg, log), om een gewijzigde herupload te herkennen."""
    return hashlib.sha256(json.dumps(pg, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


class Keuzesimport:
    def __init__(self, studio):
        self.studio = studio
        self.datamap = studio.opslag.wortel
        self.reg = Opslag(self.datamap / 'import')
        self.reg.herstel_alles()

    # -- register ---------------------------------------------------------------------------------------------------
    def register(self):
        return self.reg.lees(REGISTER, 'register.json') or {'profielen': {}, 'exporten': {}, 'doorverwijzing': {}}

    def _reg_uitvoeren(self, op, fn):
        if not isinstance(op, str) or not (8 <= len(op) <= 100):
            raise ImportFout(400, 'operatie-id (op) ontbreekt of is ongeldig')
        vinger = vingerafdruk(fn)
        with self.reg.slot(REGISTER):
            self.reg.zeker(REGISTER)        # F2-01: eerst een onzekere stand uit de WAL afspelen, dan pas lezen
            bekend = self.reg.op_bekend(op) or self.reg.zoek_op(op, REGISTER)
            if bekend:
                ev = self.reg.gebeurtenis(*bekend)
                if ev['extra'].get('vinger') and ev['extra']['vinger'] != vinger:      # R12
                    raise ImportFout(409, f'operatie-id {op} is al gebruikt voor een andere handeling of andere invoer; niets gedaan')
                return dict(ev['extra'].get('antwoord', {}), herhaald=True)
            self.reg.vingers[op] = vinger
            try:
                return fn()
            finally:
                self.reg.los(op)

    def _reg_schrijf(self, wat, op, reg, extra_bestanden=None, antwoord=None):
        reg = {k: v for k, v in reg.items() if k != '_rev'}
        bestanden = {'register.json': reg}
        bestanden.update(extra_bestanden or {})
        self.reg.vastleggen(REGISTER, wat, 'richard', op=op, bestanden=bestanden, extra={'antwoord': antwoord or {'ok': True}})

    def _profiel(self, reg, pid, bron, naam=None):
        p = reg['profielen'].get(pid)
        if not p:
            p = {'label': LABELS[len(reg['profielen']) % 26], 'naam': naam or '', 'bron': bron, 'geregistreerd': nu_iso(),
                 'exporten': [], 'paginas': {}}
            reg['profielen'][pid] = p
        elif naam:
            p['naam'] = naam
        return p

    def upload(self, op, export):
        valideer_export(export)
        manifest = laad_manifest(self.datamap)

        def fn():
            reg = self.register()
            data = json.dumps(export, sort_keys=True, ensure_ascii=False).encode('utf-8')
            eid = 'ex-' + hashlib.sha256(data).hexdigest()[:16]
            pid = export['profiel']
            p = self._profiel(reg, pid, 'upload')
            p['bron'] = 'upload'
            # F2-02: de volgorde van de lijst is de uploadvolgorde; een eerder geüploade export die opnieuw komt, is nu de laatste
            if eid in p['exporten']:
                p['exporten'].remove(eid)
            p['exporten'].append(eid)
            gekoppeld = []
            for pg in export['paginas']:
                k = koppel_pad(pg['pad'], manifest)
                zeker = bool(k) and zekerheid(manifest['paginas'][k], pg, None, None, None)[0]     # R04: zelfde regel als per veld
                gekoppeld.append({'pad': pg['pad'], 'pagina': k, 'zeker': zeker})
                if not k:
                    continue
                h = pagina_hash(pg)
                oud = p['paginas'].get(k)
                if not oud or oud.get('hash') != h:
                    # F1-09: nieuwe of gewijzigde keuzes voor deze pagina: opnieuw beoordelen; ook een eerder akkoord van Richard
                    # voor de doorverwijzing dekt deze keuzes niet en vervalt (bewaard onder doorverwijzing_vervallen)
                    p['paginas'][k] = {'verwerkt': False, 'tijd': None, 'hash': h}
                    if oud and k in reg['doorverwijzing']:
                        reg.setdefault('doorverwijzing_vervallen', {})[k] = dict(reg['doorverwijzing'].pop(k), vervallen=nu_iso(),
                                                                                 reden=f'gewijzigde export van profiel {p["label"]}')
                    elif not oud and k in reg['doorverwijzing'] and (pg.get('bewaar') or pg.get('weg')):
                        reg.setdefault('doorverwijzing_vervallen', {})[k] = dict(reg['doorverwijzing'].pop(k), vervallen=nu_iso(),
                                                                                 reden=f'nieuwe export van profiel {p["label"]}')
            reg['exporten'][eid] = {'profiel': pid, 'tijd': export.get('tijd'), 'herkomst': export.get('herkomst'),
                                    'ontvangen': nu_iso(), 'paginas': gekoppeld}
            antwoord = {'ok': True, 'export': eid, 'profiel': pid, 'label': p['label'], 'paginas': gekoppeld}
            self._reg_schrijf(f'upload export {eid} (profiel {p["label"]}, {len(gekoppeld)} pagina\'s)', op, reg,
                              {f'exporten/{eid}.json': export}, antwoord)
            return antwoord
        return self._reg_uitvoeren(op, fn)

    def profiel_registreer(self, op, pid, naam=''):
        if not isinstance(pid, str) or not re.fullmatch(r'[0-9A-Za-z-]{8,64}', pid):
            raise ImportFout(400, 'ongeldig profiel-id')

        def fn():
            reg = self.register()
            p = self._profiel(reg, pid, 'handmatig', naam)
            antwoord = {'ok': True, 'profiel': pid, 'label': p['label']}
            self._reg_schrijf(f'profiel {p["label"]} geregistreerd ({naam or "zonder naam"})', op, reg, antwoord=antwoord)
            return antwoord
        return self._reg_uitvoeren(op, fn)

    # -- overzicht --------------------------------------------------------------------------------------------------
    def _exporten(self):
        """Per profiel en per pagina telt alleen de laatst geüploade export (een herupload vervangt de vorige; F1-09)."""
        reg = self.register()
        manifest = laad_manifest(self.datamap)
        uit = []
        for pid, p in reg['profielen'].items():
            laatste = {}
            for eid in p['exporten']:
                e = self.reg.lees(REGISTER, f'exporten/{eid}.json')
                for pg in (e or {}).get('paginas', []):
                    laatste[koppel_pad(pg['pad'], manifest) or ('?' + pg['pad'])] = (eid, e, pg)
            per_export = {}
            for eid, e, pg in laatste.values():
                per_export.setdefault(eid, (e, []))[1].append(pg)
            for eid, (e, paginas) in per_export.items():
                uit.append((pid, p['label'], eid, dict(e, paginas=paginas)))
        return reg, uit

    def _waarden(self, pagina, mp, pg):
        """Velden uit één exportpagina: lijst (veld, nr, waarde)."""
        bewaar = pg.get('bewaar') if isinstance(pg.get('bewaar'), dict) else None
        weg = pg.get('weg') if isinstance(pg.get('weg'), dict) else {}
        uit = []
        if mp['soort'] == 'onderzoek':
            nrs = set(mp['items'])
            if bewaar is not None:
                gek = {str(x) for x in bewaar.get('gek') or []}
                for nr in sorted(nrs | gek, key=lambda x: (len(x), x)):
                    if nr in gek or any(k == 'n' + nr for k in (bewaar.get('tekst') or {})) or nr in weg:
                        uit.append(('gekozen', nr, nr in gek))
                for k, v in (bewaar.get('tekst') or {}).items():
                    if k.startswith('n'):
                        uit.append(('commentaar', k[1:], _str(v)))
                    elif k == '#alg':
                        uit.append(('algemeen', '', _str(v)))
                    else:
                        uit.append(('onbekend-veld', k, _str(v)))
            for nr, w in weg.items():
                w = w if isinstance(w, dict) else {'r': _str(w), 'd': ''}
                uit.append(('weg', str(nr), {'reden': _str(w.get('r')), 'datum': _str(w.get('d'))}))
        else:
            if bewaar is not None:
                for naam, v in (bewaar.get('radio') or {}).items():
                    uit.append(('titel', '', _str(v)) if naam == 'titel' else ('onbekend-veld', 'radio:' + naam, _str(v)))
                for k, v in (bewaar.get('tekst') or {}).items():
                    if k.startswith('id'):
                        uit.append(('commentaar', k[2:], _str(v)))
                    elif k == '#alg':
                        uit.append(('algemeen', '', _str(v)))
                    else:
                        uit.append(('onbekend-veld', k, _str(v)))
            for nr, w in weg.items():
                w = w if isinstance(w, dict) else {'r': _str(w), 'd': ''}
                uit.append(('eruit', str(nr), {'reden': _str(w.get('r')), 'datum': _str(w.get('d'))}))
        return uit

    def _kandidaat(self, mp, veld, nr):
        """Het item in het manifest dat bij dit volgnummer/deze sleutel hoort: {'id', 'titel'} of None."""
        if mp['soort'] == 'onderzoek':
            it = mp['items'].get(nr)
            return {'id': it['id'], 'titel': it['titel']} if it else None
        if veld == 'titel':
            t = mp['titels'].get(nr)
            return {'id': t['id'], 'titel': t['tekst']} if t else None
        if veld == 'commentaar':
            if nr == 'titel':
                return {'id': 'titel', 'titel': '(commentaar op de titels)'}
            o = next((o for o in mp['onderdelen'].values() if o.get('sleutel') == nr), None)
            return {'id': o['id'], 'titel': o['kop']} if o else None
        if veld == 'eruit':
            o = next((o for o in mp['onderdelen'].values() if o.get('snr') and '§' + o['snr'] == nr), None)
            return {'id': o['id'], 'titel': o['kop']} if o else None
        return None

    def _studio_waarde(self, slug, veld, item_id):
        if not self.studio.opslag.bestaat(slug):
            return None
        k = self.studio.opslag.lees(slug, 'keuzes.json') or {'items': {}}
        ok = self.studio.opslag.lees(slug, 'outline-keuzes.json') or {}
        ik = (k.get('items') or {}).get(item_id or '', {})
        if veld == 'gekozen':
            return bool(ik.get('gekozen'))
        if veld == 'commentaar':
            return ik.get('commentaar', '')
        if veld == 'weg':
            w = ik.get('weg')
            return {'reden': w['reden'], 'datum': w['datum']} if w else None
        if veld == 'algemeen':
            return None
        if veld == 'titel':
            return ok.get('titel')
        if veld == 'eruit':
            e = (ok.get('eruit') or {}).get(item_id or '')
            return {'reden': e['reden'], 'datum': e['datum']} if e else None
        return None

    def overzicht(self, alleen_slug=None):
        manifest = laad_manifest(self.datamap)
        reg, exporten = self._exporten()
        rijen = {}
        onbekende_paginas = []
        bewaard = {}        # pagina -> {label: zeker} voor profielen die de keuzes van die pagina bewaarden (F1-08)
        for pid, label, eid, e in exporten:
            for pg in e['paginas']:
                k = koppel_pad(pg['pad'], manifest)
                if not k:
                    onbekende_paginas.append({'pad': pg['pad'], 'profiel': label})
                    continue
                mp = manifest['paginas'][k]
                if alleen_slug and mp['slug'] != alleen_slug:
                    continue
                if isinstance(pg.get('bewaar'), dict):
                    bewaard.setdefault(k, {})[label] = pg
                for veld, nr, waarde in self._waarden(k, mp, pg):
                    zeker, reden = zekerheid(mp, pg, veld, nr, waarde)
                    sleutel = f'{k}|{veld}|{nr}'
                    r = rijen.get(sleutel)
                    if not r:
                        kand = (self._kandidaat(mp, veld, nr) if veld not in ('algemeen', 'onbekend-veld', 'titel')
                                else {'id': 'titel', 'titel': '(titelkeuze)'} if veld == 'titel' else None)
                        r = rijen[sleutel] = {'sleutel': sleutel, 'slug': mp['slug'], 'pagina': k, 'soort': mp['soort'],
                                              'versie': mp['versie'], 'veld': veld, 'nr': nr, 'kandidaat': kand,
                                              'waarden': {}, 'zeker': {}, 'reden': {}}
                    r['waarden'][label] = waarde
                    r['zeker'][label] = zeker
                    if reden:
                        r['reden'][label] = reden
        # F1-08: een profiel dat de pagina bewaarde maar een item niet koos, telt als 'niet gekozen' (geen stille overname van A)
        for r in rijen.values():
            if r['veld'] == 'gekozen':
                for lab, pg in bewaard.get(r['pagina'], {}).items():
                    if lab not in r['waarden']:
                        r['waarden'][lab] = False
                        r['zeker'][lab], reden = zekerheid(manifest['paginas'][r['pagina']], pg, 'gekozen', r['nr'], False)
                        if reden:
                            r['reden'][lab] = reden
        for r in rijen.values():
            kand = r['kandidaat']
            iid = kand['id'] if kand else None
            if r['veld'] == 'algemeen':
                r['studio'] = self._algemeen(r['slug'], r['soort'])
            elif r['soort'] == 'outline' and r['veld'] == 'commentaar':
                ok = self.studio.opslag.lees(r['slug'], 'outline-keuzes.json') if self.studio.opslag.bestaat(r['slug']) else {}
                r['studio'] = ((ok or {}).get('commentaar') or {}).get(iid, '') if iid else None
            elif r['veld'] == 'titel':
                r['studio'] = self._studio_waarde(r['slug'], 'titel', None)
                r['waarde_id'] = {lab: (self._kandidaat(self._mp(manifest, r['pagina']), 'titel', v) or {}).get('id')
                                  for lab, v in r['waarden'].items()}
            else:
                r['studio'] = self._studio_waarde(r['slug'], r['veld'], iid) if iid else None
            r['status'] = self._status(r)
        per = {}
        for r in sorted(rijen.values(), key=lambda r: (r['slug'], r['pagina'], r['veld'], len(r['nr']), r['nr'])):
            per.setdefault(r['slug'], []).append(r)
        profielen = {pid: {'label': p['label'], 'naam': p['naam'], 'bron': p['bron'], 'exporten': p['exporten'],
                           'paginas': p['paginas']} for pid, p in reg['profielen'].items()}
        vergelijking = {slug: hashlib.sha256(json.dumps(rs, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
                        for slug, rs in per.items()}
        return {'artikelen': per, 'profielen': profielen, 'onbekende_paginas': onbekende_paginas, 'vergelijking': vergelijking,
                'paginas': {k: {'slug': v['slug'], 'soort': v['soort'], 'sha256': v['sha256']} for k, v in manifest['paginas'].items()}}

    @staticmethod
    def _mp(manifest, k):
        return manifest['paginas'][k]

    def _algemeen(self, slug, soort):
        if not self.studio.opslag.bestaat(slug):
            return None
        rel = 'keuzes.json' if soort == 'onderzoek' else 'outline-keuzes.json'
        return (self.studio.opslag.lees(slug, rel) or {}).get('algemeen', '')

    @staticmethod
    def _leeg(w):
        return w in (None, '', False, {})

    def _status(self, r):
        if r['veld'] == 'onbekend-veld':
            return 'onzeker'
        if not r['kandidaat'] and r['veld'] != 'algemeen':
            return 'onzeker'
        if not all(r['zeker'].values()):
            return 'onzeker'
        if r['veld'] == 'titel' and None in r['waarde_id'].values():
            return 'onzeker'
        vals = r.get('waarde_id') or r['waarden']
        uniek = []
        for v in vals.values():
            if v not in uniek:
                uniek.append(v)
        studio = r['studio']
        if len(uniek) > 1:
            return 'verschil'
        v = uniek[0]
        if v == studio:
            return 'gelijk'
        if self._leeg(studio):
            return 'auto'
        return 'verschil'

    # -- akkoord per artikel ----------------------------------------------------------------------------------------
    def akkoord(self, slug, op, beslissingen, vergelijking=None):
        beslissingen = beslissingen or {}
        if not isinstance(beslissingen, dict):
            raise ImportFout(400, 'beslissingen moet een object zijn (sleutel -> A/B/beide/S/negeer)')
        if not self.studio.opslag.bestaat(slug):
            raise ImportFout(404, f'artikel {slug} bestaat niet in de studio')

        def fn():
            ov = self.overzicht(alleen_slug=slug)
            rijen = ov['artikelen'].get(slug, [])
            if not rijen:
                raise ImportFout(409, f'geen geïmporteerde keuzes voor {slug}')
            if vergelijking is not None and vergelijking != ov['vergelijking'].get(slug):
                # F1-12: de beslissingen horen bij de vergelijking die Richard zag; is die intussen veranderd, dan opnieuw kijken
                raise ImportFout(409, 'de vergelijking is intussen gewijzigd (ander tabblad of nieuwe export); laad opnieuw en beslis '
                                      'op de actuele stand; er is niets overgenomen')
            open_ = [r['sleutel'] for r in rijen if r['status'] in ('verschil', 'onzeker') and r['sleutel'] not in beslissingen]
            if open_:
                raise ImportFout(409, f'beslis eerst per item ({len(open_)} open); er wordt niets overgenomen zonder keuze',
                                 open=open_)
            k = dict(self.studio.opslag.lees(slug, 'keuzes.json') or {'items': {}, 'algemeen': '', 'akkoord': None})
            ok = dict(self.studio.opslag.lees(slug, 'outline-keuzes.json') or
                      {'titel': None, 'commentaar': {}, 'eruit': {}, 'algemeen': '', 'akkoord': None})
            k.pop('_rev', None)
            ok.pop('_rev', None)
            items = {i: dict(v) for i, v in (k.get('items') or {}).items()}
            commentaar, eruit = dict(ok.get('commentaar') or {}), dict(ok.get('eruit') or {})
            leren, toegepast = [], []
            labels = {}
            for r in rijen:
                b = beslissingen.get(r['sleutel'])
                if b == 'negeer' or b == 'S' or r['status'] == 'gelijk':
                    continue
                if b in (None, 'auto'):
                    if r['status'] != 'auto':
                        continue
                    waarde = next(iter(r['waarden'].values()))
                    lab = next(iter(r['waarden']))
                elif b == 'beide':
                    if r['veld'] not in ('commentaar', 'algemeen'):
                        raise ImportFout(400, f'"beide" kan alleen bij commentaar of algemeen ({r["sleutel"]})')
                    waarde = '\n\n'.join(f'[profiel {lab}] {v}' for lab, v in r['waarden'].items() if v)
                    lab = '+'.join(r['waarden'])
                elif b in r['waarden']:
                    waarde, lab = r['waarden'][b], b
                else:
                    raise ImportFout(400, f'onbekende keuze {b!r} voor {r["sleutel"]}')
                iid = (r['kandidaat'] or {}).get('id')
                v = r['veld']
                if not (r['soort'] == 'onderzoek' and v == 'gekozen' and not waarde and iid not in items):
                    vast = k.get('akkoord') if r['soort'] == 'onderzoek' else ok.get('akkoord')
                    if vast:    # F1-14: na akkoord liggen de keuzes vast; een (oude) export verandert ze niet meer
                        raise ImportFout(409, f'{r["soort"]} van {slug} heeft al akkoord (v{vast.get("versie")}); geïmporteerde keuzes '
                                              f'kunnen de vastgezette keuzes niet meer wijzigen ({r["sleutel"]}); niets overgenomen')
                if r['soort'] == 'onderzoek':
                    if v == 'algemeen':
                        k['algemeen'] = waarde
                    elif v == 'gekozen' and not waarde and iid not in items:
                        continue        # 'niet gekozen' zonder bestaande keuze: niets te schrijven
                    else:
                        ik = items.setdefault(iid, {'gekozen': False, 'commentaar': '', 'weg': None})
                        if v == 'gekozen':
                            ik['gekozen'] = bool(waarde)
                        elif v == 'commentaar':
                            ik['commentaar'] = waarde
                        elif v == 'weg':
                            ik['weg'] = {'reden': waarde['reden'] or '(geen reden in de oude pagina)', 'datum': waarde['datum'],
                                         'bron': f'import profiel {lab}'}
                            ik['gekozen'] = False
                            leren.append({'slug': slug, 'id': iid, 'naam': r['kandidaat']['titel'], 'reden': ik['weg']['reden'],
                                          'datum': waarde['datum'], 'versie': r['versie'], 'soort': 'weg',
                                          'bron': f'import profiel {lab}'})
                else:
                    if v == 'algemeen':
                        ok['algemeen'] = waarde
                    elif v == 'titel':
                        if b == 'beide' or lab not in r['waarde_id'] or not r['waarde_id'][lab]:
                            raise ImportFout(400, f'titelkeuze {r["sleutel"]}: kies één profiel met een bekende titel')
                        ok['titel'] = r['waarde_id'][lab]
                    elif v == 'commentaar':
                        commentaar[iid] = waarde
                    elif v == 'eruit':
                        eruit[iid] = {'reden': waarde['reden'] or '(geen reden in de oude pagina)', 'datum': waarde['datum'],
                                      'bron': f'import profiel {lab}'}
                        leren.append({'slug': slug, 'id': iid, 'naam': r['kandidaat']['titel'], 'reden': eruit[iid]['reden'],
                                      'datum': waarde['datum'], 'versie': 1, 'soort': 'eruit', 'onderdeel': True,
                                      'bron': f'import profiel {lab}'})
                toegepast.append({'sleutel': r['sleutel'], 'keuze': b or 'auto', 'profiel': lab})
                labels[lab] = True
            k['items'] = items
            ok['commentaar'], ok['eruit'] = commentaar, eruit
            # oude logboeken per profiel (geen conflict: alles wordt bewaard)
            reg, exporten = self._exporten()
            manifest = laad_manifest(self.datamap)
            oudlog = dict(self.studio.opslag.lees(slug, 'import/oud-log.json') or {})
            oudlog.pop('_rev', None)
            verwerkt = []
            for pid, label, eid, e in exporten:
                for pg in e['paginas']:
                    kpag = koppel_pad(pg['pad'], manifest)
                    if not kpag or manifest['paginas'][kpag]['slug'] != slug:
                        continue
                    if isinstance(pg.get('log'), list) and pg['log']:
                        oudlog[f'{label}:{kpag}'] = pg['log']
                    verwerkt.append((pid, kpag, pagina_hash(pg)))
            bestanden = {'keuzes.json': k, 'outline-keuzes.json': ok}
            if oudlog:
                bestanden['import/oud-log.json'] = oudlog
            antwoord = {'ok': True, 'slug': slug, 'toegepast': toegepast, 'profielen': sorted(labels)}
            self.studio._vastleggen(slug, f'import browserkeuzes ({len(toegepast)} velden; akkoord Richard)', op, bestanden,
                                    antwoord=antwoord, leren=leren)
            with self.reg.slot(REGISTER):
                self.reg.zeker(REGISTER)
                reg = self.register()
                for pid, kpag, h in verwerkt:
                    reg['profielen'][pid]['paginas'][kpag] = {'verwerkt': True, 'tijd': nu_iso(), 'slug': slug, 'hash': h}
                self._reg_schrijf(f'artikel {slug} verwerkt voor {len(verwerkt)} profielpagina\'s', None, reg)
            return antwoord
        return self.studio._uitvoeren(slug, op, fn)

    # -- doorverwijzing -----------------------------------------------------------------------------------------------
    def doorverwijzing(self, pad):
        manifest = laad_manifest(self.datamap)
        k = koppel_pad(pad, manifest)
        if not k:
            raise ImportFout(404, f'pagina {pad} staat niet in het importmanifest')
        reg = self.register()
        open_ = []
        for pid, p in reg['profielen'].items():
            if p['bron'] == 'handmatig' and not p['exporten']:
                open_.append({'profiel': p['label'], 'reden': 'geregistreerd profiel heeft nog geen export geüpload'})
            elif k in p['paginas'] and not p['paginas'][k]['verwerkt']:
                open_.append({'profiel': p['label'], 'reden': 'keuzes van dit profiel nog niet verwerkt (geen akkoord)'})
        akk = reg['doorverwijzing'].get(k)
        if akk:
            return {'pagina': k, 'mag': True, 'reden': f'akkoord Richard ({akk["tijd"]})', 'open': open_}
        if open_:
            return {'pagina': k, 'mag': False, 'reden': f'{len(open_)} profiel(en) nog niet verwerkt', 'open': open_}
        return {'pagina': k, 'mag': True, 'reden': f'alle {len(reg["profielen"])} geregistreerde profielen verwerkt', 'open': []}

    def doorverwijzing_akkoord(self, op, pad):
        manifest = laad_manifest(self.datamap)
        k = koppel_pad(pad, manifest)
        if not k:
            raise ImportFout(404, f'pagina {pad} staat niet in het importmanifest')

        def fn():
            reg = self.register()
            reg['doorverwijzing'][k] = {'akkoord': 'richard', 'tijd': nu_iso()}
            antwoord = {'ok': True, 'pagina': k}
            self._reg_schrijf(f'doorverwijzing {k}: akkoord Richard', op, reg, antwoord=antwoord)
            return antwoord
        return self._reg_uitvoeren(op, fn)


__all__ = ['Keuzesimport', 'ImportFout', 'bouw_manifest', 'bevries_manifest', 'laad_manifest', 'koppel_pad', 'OpslagFout']
