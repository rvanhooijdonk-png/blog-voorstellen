#!/usr/bin/env python3
"""Topic-generator prototype (Richard OW-126138/9, proef C14). Los van de studio; niets live.

Stappen (per onderwerp, in één uitvoermap):
  vraag        bouw de engineprompt (vraag.md) met doelgroep, doel, vermijd- en meer-zoals-dit-lijst
  draai        Opus (claude -p, websearch), Codex (--search) en Gemini (API, Google Search) parallel; ruwe uitvoer in <uit>/ruw/
  controle     (verbeter1) koppen tegen de primaire bron: één aanroep per onderwerp via codex2 (--search, read-only) of de
               Gemini-API met grounding; per getal een record (wie, wat, waar, wanneer, soort, citaat) in ruw/broncontrole.json.
               --broncontrole droog schrijft alleen de vraag en het commando; --controle-fixture leest opgenomen antwoorden.
  samenvoegen  ruwe uitvoer lezen, bronnen toetsen, lokale zoekdata (GSC + zoekwoordplanner) erbij, ontdubbelen,
               scoren (geen bron = lege score) en voorstellen.json + voorstellen.md schrijven (ongefilterde kandidatenlijst)
  selecteer    (verbeter1) nabewerking over één of meer runs: bronkracht los van bronbestaan, kop tegen bron, marktvraag apart
               (doelgroepvraag + vraagsignaal), redactionele poort vóór de rangschikking, ontdubbelen binnen en over onderwerpen;
               per onderwerp selectie.json + selectie.md (6-10) en nabewerking.json (alle kandidaten met hun toetsing)
               verbeter2 (Astra r3): harde eisen bronpoort (één primaire bron draagt de hele kop), eigen NL-doelgroepvraag, eigen
               dilemma, artikel én lezing; rangschikking op redactionele kracht; hooguit 10, nooit opvullen; één gezamenlijke
               selectiestap over alle runs met SAMEN-selectie.md (winnende variant per cluster, overlapcontrole)
  aanvul       (verbeter2) bij een tekort: nieuw onderzochte ideeën via de engines (ruw/aanvul-<k>/), broncontrole, opnieuw selecteren
  --poort      (topic-generator-interactie, Richard OW-127017, 01-12) pragmatisch (standaard): alleen de BRONPOORT is hard (de kop mag
               zijn bron niet verdraaien); doelgroepvraag, dilemma, artikel en lezing worden een SCORE. Eerst de voorstellen die alles
               halen; zijn dat er minder dan --selectie-min, dan vult de selectie aan met de best scorende die de bronpoort halen, met
               het zichtbare label 'aangevuld'. streng: de harde poort van verbeter2 (alle vijf eisen hard, nooit opvullen).

Gebruik: zie topics.zsh, of: python3 topics.py alles "<X>" --doelgroep ... --doel ... --uit <map> [--over <andere runs>]
         python3 topics.py selecteer --runs <map1>,<map2>,<map3>
"""
import argparse, csv, datetime as dt, json, os, re, sqlite3, subprocess, sys, time, unicodedata
from pathlib import Path

HIER = Path(__file__).resolve().parent
SCHEMA = 'topicgen-voorstellen/0.1'
CRITERIA = ['bereik', 'actualiteit', 'marktvraag', 'verrassend', 'uniek', 'fit']
GEWICHT = {'bereik': 1.0, 'actualiteit': 1.0, 'marktvraag': 1.2, 'verrassend': 1.0, 'uniek': 1.0, 'fit': 1.2}
ENGINES = ['opus', 'codex', 'gemini']
VRAAG_GEMEEN = Path.home() / 'toezicht-gereedschap/vraag-gemeen.md'
GSC = Path.home() / 'Developer/blog-seo-geo/data/gsc.sqlite'
PLANNER = Path.home() / 'Developer/blog-sea/data/zoekwoorden/volumes-nl-2026-11-02.csv'
AFGEKEURD = Path.home() / 'Developer/blog-voorstellen/leren/afgekeurd-onderwerp.jsonl'
MEER_ZOALS_DIT = Path.home() / 'Developer/blog-voorstellen/leren/meer-zoals-dit.jsonl'
GEMINI_API = Path.home() / 'Developer/stack-director-recovery-048d59df/state/DIRECTOR/gemini-api.py'
VERDUIDELIJKING = ('Voor wie schrijf je dit en wat moet het opleveren? '
                   '(bijvoorbeeld: "bestuurders en HR-leiders NL; artikel + lezing")')

STOP = set('de het een en of van voor in op met aan als bij naar door om over uit tot dan dat die dit is zijn wordt worden '
           'je jij uw we wij ze zij hun hoe wat wie waarom waar niet geen ook nog al maar meer minder te er zo the a of '
           'and to in for on with is are be how what why who ai'.split())
HYPE = ['inspirerend', 'inspirerende', 'baanbrekend', 'baanbrekende', 'revolutionair', 'revolutionaire', 'gamechanger',
        'game changer', 'game-changer', 'ongekend', 'ongekende', 'disruptief', 'disruptieve', 'hype', 'magisch', 'magische']
GEBIEDEND = ['stop', 'vergeet', 'maak', 'laat', 'geef', 'controleer', 'vraag', 'leer', 'houd', 'begin', 'durf', 'kies',
             'zorg', 'ontdek', 'bouw', 'neem', 'zet', 'ga', 'denk', 'gebruik', 'investeer', 'omarm']
AI_ACT = re.compile(r'\b(ai[- ]?act|ai-verordening|ai verordening|eu ai act|regelgeving|wetgeving|compliance)\b', re.I)


# ---------- hulp ----------
def nu():
    return dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def log(uit, tekst):
    regel = f'{nu()} {tekst}'
    print(regel, file=sys.stderr)
    with open(Path(uit) / 'log', 'a') as f:
        f.write(regel + '\n')


def tokens(s):
    s = unicodedata.normalize('NFKD', (s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return [t for t in re.findall(r'[a-z0-9]+', s) if t not in STOP and len(t) > 2]


def stam(t):
    for suf in ('ingen', 'ing', 'en', 'ers', 'er', 's', 'e'):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[:-len(suf)]
    return t


def jaccard(a, b):
    a, b = {stam(t) for t in a}, {stam(t) for t in b}
    return len(a & b) / len(a | b) if a and b else 0.0


def datum(s):
    """Lees een datum (YYYY-MM-DD, YYYY-MM of '12 november 2026'); None als onleesbaar."""
    if not s:
        return None
    s = str(s).strip()
    m = re.search(r'(20\d\d)-(\d\d)-(\d\d)', s)
    if m:
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return None
    maanden = {'jan': 1, 'feb': 2, 'mrt': 3, 'maa': 3, 'mar': 3, 'apr': 4, 'mei': 5, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8,
               'sep': 9, 'okt': 10, 'oct': 10, 'nov': 11, 'dec': 12}
    m = re.search(r'(\d{1,2})\s+([a-z]{3})[a-z]*\.?\s+(20\d\d)', s.lower())
    if m and m[2] in maanden:
        try:
            return dt.date(int(m[3]), maanden[m[2]], int(m[1]))
        except ValueError:
            return None
    return None


def lees_jsonl(p):
    p = Path(p).expanduser()
    if not p.is_file():
        return None
    uit = []
    for r in p.read_text(errors='replace').splitlines():
        r = r.strip()
        if r:
            try:
                uit.append(json.loads(r))
            except json.JSONDecodeError:
                uit.append({'tekst': r})
    return uit


def leer_tekst(item):
    if isinstance(item, dict):
        return ' '.join(str(item.get(k, '')) for k in ('onderwerp', 'titel', 'werktitel', 'invalshoek', 'tekst', 'reden') if item.get(k))
    return str(item)


# ---------- 1. vraag ----------
def context_richard():
    try:
        regels = VRAAG_GEMEEN.read_text().split('\n\n')
        return '\n\n'.join(regels[:2]).strip()  # context + RECENTHEID-alinea; het artikelformaat uit dat bestand niet
    except OSError:
        return ('Context: je onderzoekt voor Richard van Hooijdonk, trendwatcher en keynote-spreker (NL/BE; publiek: '
                'bestuurders, leiders, managers). Zijn thema: de toekomst van AI en organisaties. Niet over de AI Act.')


def bouw_vraag(onderwerp, doelgroep, doel, vandaag, vermijd, meer):
    grens30 = (vandaag - dt.timedelta(days=30)).isoformat()
    v = [context_richard(), '',
         f'OPDRACHT: Richard wil schrijven over "{onderwerp}". Doelgroep: {doelgroep}. Doel: {doel}.',
         'Zoek 12-15 onderwerpen die hierbij passen en een hoog bereik of een actueel karakter hebben: bijzondere invalshoeken, '
         'grote behoefte of open vragen in de markt, verrassend, niet wat iedereen al schreef. Zoek op het web (Nederlands én '
         'internationaal): nieuws en X/LinkedIn van de laatste 7-30 dagen, Google "Mensen vragen ook", Reddit, LinkedIn-discussies, '
         'vragen die bestuurders en HR-leiders in lezingen en panels stellen, recente onderzoeken en cijfers.',
         f'VANDAAG IS {vandaag.isoformat()}. "Actueel" betekent: een bron gedateerd op of na {grens30}.',
         '',
         'BRONREGELS (hard):',
         '- Elke score 1-5 krijgt precies één bron: url die je in deze sessie echt in een zoekresultaat zag of opende, de titel, '
         'de publicatiedatum (JJJJ-MM-DD) en in één zin wat er in de bron staat dat de score draagt.',
         '- Geen bron gevonden? Zet score en bron op null. Verzin nooit een url, titel, datum of cijfer. Liever null dan gokken.',
         '- bereik: zoekvolume of publieke signalen van bereik (Google Trends, zoekvolume, views/shares, oplage, aantal reacties).',
         f'- actualiteit: een nieuwsbericht, post of publicatie van op of na {grens30}.',
         '- marktvraag: een concrete vraag uit "Mensen vragen ook", Reddit, LinkedIn, een forum, een enquête of een panel/lezing.',
         '- verrassend: het feit of cijfer dat tegen de verwachting ingaat, met bron.',
         '- uniek: concurrentietoets. Noem bij "concurrentie" wie hier al over schreef (titel, url, datum). Weinig of oude '
         'concurrentie = hoge score; de bron is dan het beste concurrerende stuk dat je vond.',
         '- Geen onderwerpen over de AI Act, regelgeving of compliance.',
         '',
         'STIJL: Nederlands, nuchter, zonder hype. Werktitel concreet, liefst met een cijfer; geen gebiedende wijs; geen '
         'woorden als inspirerend, baanbrekend, revolutionair, gamechanger; geen lange streepjes; geen wij-vorm.',
         '']
    if vermijd:
        v.append('VERMIJD (Richard keurde deze onderwerpen eerder af; stel niets voor dat hierop lijkt):')
        v += [f'- {leer_tekst(x)[:200]}' for x in vermijd[:40]]
        v.append('')
    if meer:
        v.append('MEER ZOALS DIT (Richard vond deze goed; zoek vergelijkbare scherpte):')
        v += [f'- {leer_tekst(x)[:200]}' for x in meer[:40]]
        v.append('')
    v += ['UITVOER: alleen één JSON-blok tussen ```json en ```, in dit schema:',
          '{"voorstellen": [{"werktitel": "...", "invalshoek": "één zin", "waarom_nu": "één of twee zinnen met datum",',
          ' "zoektermen_nl": ["2-4 Nederlandse zoektermen die lezers zouden typen"],',
          ' "scores": {"bereik": {"score": 1-5 of null, "bron": {"titel": "...", "url": "https://...", "datum": "JJJJ-MM-DD", "wat": "..."} of null},',
          '            "actualiteit": {...}, "marktvraag": {...}, "verrassend": {...}, "uniek": {...}},',
          ' "concurrentie": [{"titel": "...", "url": "https://...", "datum": "JJJJ-MM-DD", "uitgever": "..."}],',
          ' "dilemma": "de eigen bestuurlijke afweging: wie moet kiezen tussen wat en wat",',
          ' "lezing": "waarom dit ook op het podium werkt: het gegeven of de casus die de zaal raakt",',
          ' "doelgroepvraag": {"vraag": "letterlijke NEDERLANDSE vraag van de doelgroep over precies deze kop", "wie_vraagt": "...",',
          '   "url": "https://...", "datum": "JJJJ-MM-DD", "citaat": "letterlijk uit de bron"} of null}]}',
          'Een doelgroepvraag is alleen geldig als een Nederlandse bestuurder, HR- of organisatieleider (of de Nederlandse zorgsector) '
          'die vraag aantoonbaar stelt over dit specifieke onderwerp; een algemene zoekterm als "AI en leiderschap" telt niet.']
    return '\n'.join(v) + '\n'


# ---------- 2. draai ----------
def engine_cmds(d, vraag_pad, codex_home, claude_sleutel):
    u = os.environ.get('USER') or subprocess.run(['id', '-un'], capture_output=True, text=True).stdout.strip()
    vraag = Path(vraag_pad).read_text()
    opus_vraag = vraag + '\nGebruik WebSearch en WebFetch (minstens 15 bronnen). Geef het JSON-blok als eindantwoord.\n'
    (d / 'vraag-opus.md').write_text(opus_vraag)
    env_opus = {'HOME': str(Path.home()), 'PATH': '/opt/homebrew/bin:/usr/bin:/bin', 'USER': u, 'LOGNAME': u,
                'CLAUDE_CONFIG_DIR': str(Path.home() / '.claude-keten-bouw'),
                'CLAUDE_SECURESTORAGE_CONFIG_DIR': str(Path.home() / f'.claude-sleutel-{claude_sleutel}')}
    env_codex = dict(os.environ, CODEX_HOME=str(Path.home() / f'.{codex_home}'))
    env_gem = dict(os.environ, GEMINI_ZOEK='1', GEMINI_MODEL=os.environ.get('GEMINI_MODEL', 'gemini-pro-latest'))
    return {
        'opus': (['/opt/homebrew/bin/claude', '-p', opus_vraag, '--model', 'opus', '--allowedTools', 'WebSearch WebFetch',
                  '--output-format', 'json'], env_opus, d / 'opus.json'),
        'codex': (['/opt/homebrew/bin/codex', '--search', 'exec', '-s', 'read-only', '--skip-git-repo-check', '-C', str(d),
                   '-o', str(d / 'codex.txt'), vraag], env_codex, d / 'codex.log'),
        'gemini': ([sys.executable, str(HIER / 'gemini_zoek.py'), '--vraag', str(vraag_pad), '--json', str(d / 'gemini.json')],
                   env_gem, d / 'gemini.txt'),
    }


def draai(uit, engines, codex_home, claude_sleutel, limiet, d=None, vraag=None):
    d = Path(d) if d else Path(uit) / 'ruw'
    d.mkdir(parents=True, exist_ok=True)
    cmds = engine_cmds(d, Path(vraag) if vraag else Path(uit) / 'vraag.md', codex_home, claude_sleutel)
    proc, t0 = {}, {}
    for e in engines:
        cmd, env, stdout = cmds[e]
        t0[e] = time.time()
        proc[e] = subprocess.Popen(cmd, env=env, cwd=d, stdin=subprocess.DEVNULL, stdout=open(stdout, 'w'),
                                   stderr=open(d / f'{e}.err', 'w'), start_new_session=True)
        log(uit, f'engine {e} gestart (pid {proc[e].pid})')
    duur = {}
    for e, p in proc.items():
        try:
            rc = p.wait(timeout=max(1, limiet - (time.time() - t0[e])))
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 15)
            rc = p.wait()
            log(uit, f'engine {e} gestopt na tijdslimiet {limiet}s')
        duur[e] = round(time.time() - t0[e])
        log(uit, f'engine {e} klaar: exit {rc}, {duur[e]} s')
    (d / 'duur.json').write_text(json.dumps(duur))
    if 'opus' in engines and (d / 'opus.json').is_file():   # claude -p --output-format json -> tekst + kosten
        try:
            j = json.loads((d / 'opus.json').read_text())
            (d / 'opus.txt').write_text(j.get('result', ''))
            (d / 'opus-kosten.json').write_text(json.dumps({k: j.get(k) for k in ('total_cost_usd', 'duration_ms', 'num_turns', 'usage')}))
        except (json.JSONDecodeError, AttributeError):
            pass
    return duur


# ---------- 3. samenvoegen ----------
def json_blok(tekst):
    """Haal het voorstellen-JSON uit engine-uitvoer (```json-blok of los object)."""
    kand = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', tekst, re.S)
    if not kand:
        i = tekst.find('{"voorstellen"')
        if i < 0:
            i = tekst.find('{')
        kand = [tekst[i:tekst.rfind('}') + 1]] if i >= 0 else []
    for k in sorted(kand, key=len, reverse=True):
        try:
            j = json.loads(k)
            if isinstance(j, dict) and isinstance(j.get('voorstellen'), list):
                return j['voorstellen']
        except json.JSONDecodeError:
            continue
    return []


def lees_engine(ruw, e):
    p = ruw / f'{e}.txt'
    if not p.is_file() or not p.read_text(errors='replace').strip():
        return None
    return json_blok(p.read_text(errors='replace'))


def gemini_grond(ruw):
    """Url's die Gemini via Google Search-grounding echt ophaalde (titel -> lijst)."""
    p = ruw / 'gemini.json'
    try:
        j = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    gm = (j.get('candidates') or [{}])[0].get('groundingMetadata') or {}
    return [c.get('web', {}) for c in gm.get('groundingChunks', [])]


def bron_ok(b, url_grond=None):
    if not isinstance(b, dict):
        return 'geen bron'
    url = str(b.get('url') or '')
    if not re.match(r'https?://[^\s/]+\.[^\s/]+', url):
        return 'geen bron (url ontbreekt of ongeldig)'
    if url_grond is not None and not url_in_grond(url, url_grond):
        return 'geen bron (url niet in de zoekresultaten van de engine gevonden)'
    return None


def url_in_grond(url, grond):
    host = re.sub(r'^www\.', '', re.sub(r'^https?://', '', url).split('/')[0].lower())
    for g in grond:
        t = (g.get('title') or '').lower()
        if host and (host in t or t in host or (g.get('uri') or '').lower().find(host) >= 0):
            return True
    return False


def toets_score(crit, s, vandaag, url_grond=None):
    """Geef (score|None, bron|None, opmerking). Score zonder geldige bron = leeg."""
    if not isinstance(s, dict) or s.get('score') in (None, '', 0):
        return None, None, 'geen bron'
    try:
        sc = int(round(float(s['score'])))
    except (TypeError, ValueError):
        return None, None, 'geen bron (score onleesbaar)'
    sc = min(5, max(1, sc))
    b = s.get('bron')
    fout = bron_ok(b, url_grond)
    if fout:
        return None, None, fout
    if crit == 'actualiteit':
        d = datum(b.get('datum'))
        if not d:
            return None, None, 'geen bron (datum ontbreekt)'
        oud = (vandaag - d).days
        if oud > 30:
            return None, None, f'geen bron binnen 30 dagen (bron van {d.isoformat()}, {oud} dagen oud)'
        if oud < -1:
            return None, None, f'geen bron (datum {d.isoformat()} ligt in de toekomst)'
    bron = {k: b.get(k) for k in ('titel', 'url', 'datum', 'wat') if b.get(k)}
    return sc, bron, ''


ZOEK_STOP = set('de het een van en in op voor met aan the of and to for in on a an'.split())


def zoekwoorden(zt):
    """Woorden van een zoekterm voor matching op zoekvragen; 'ai' telt hier wel mee (anders matcht 'leadership ai' op 'leadership')."""
    s = unicodedata.normalize('NFKD', (zt or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return [t for t in re.findall(r'[a-z0-9]+', s) if t not in ZOEK_STOP and len(t) >= 2]


def woordmatch(tk, query):
    """Elk zoekwoord komt als (begin van een) heel woord voor in de zoekvraag; zoekvragen langer dan 12 woorden zijn ruis."""
    woorden = zoekwoorden(query)
    if not woorden or len(woorden) > 12:
        return False
    return all(any(w.startswith(stam(t)) for w in woorden) for t in tk)


def lokaal_bereik(zoektermen, gsc, planner, vandaag):
    """Bereik uit eigen data: GSC (blog + site, 90 dagen) en de zoekwoordplanner van blog-sea."""
    hits, bron = [], None
    if gsc and Path(gsc).is_file():
        sinds = (vandaag - dt.timedelta(days=90)).isoformat()
        con = sqlite3.connect(f'file:{gsc}?mode=ro', uri=True)
        tot = con.execute('select max(datum) from rij').fetchone()[0]
        for zt in zoektermen[:6]:
            tk = zoekwoorden(zt)
            if not tk:
                continue
            where = ' and '.join(['query like ?'] * len(tk))
            rijen = con.execute(f"select query, sum(vertoningen), sum(klikken) from rij where soort='zoekvraag' and datum>=? "
                                f"and {where} group by query order by 2 desc limit 200", [sinds] + [f'%{t}%' for t in tk]).fetchall()
            rijen = [x for x in rijen if woordmatch(tk, x[0])][:5]
            hits += [{'bron': 'gsc', 'zoekterm': zt, 'query': q, 'vertoningen': v, 'kliks': k} for q, v, k in rijen]
        con.close()
        bron = f'GSC (gsc.sqlite blog-seo-geo, zoekvragen {sinds} t/m {tot})'
    if planner and Path(planner).is_file():
        for r in csv.DictReader(open(planner)):
            kw = r.get('zoekwoord', '')
            for zt in zoektermen[:6]:
                tk = zoekwoorden(zt)
                if tk and woordmatch(tk, kw) and r.get('gem_maandelijks'):
                    hits.append({'bron': 'zoekwoordplanner', 'zoekterm': zt, 'query': kw,
                                 'gem_maandelijks': int(r['gem_maandelijks']), 'bestand': Path(planner).name})
    ontdubbeld, gezien = [], set()
    for h in sorted(hits, key=lambda h: -(h.get('vertoningen') or h.get('gem_maandelijks') or 0)):
        if (h['bron'], h['query']) not in gezien:
            gezien.add((h['bron'], h['query']))
            ontdubbeld.append(h)
    if not ontdubbeld:
        return None, None, None
    gsc_v = sum(h.get('vertoningen', 0) for h in ontdubbeld if h['bron'] == 'gsc')
    plan_v = max([h.get('gem_maandelijks', 0) for h in ontdubbeld if h['bron'] == 'zoekwoordplanner'] or [0])
    maat = max(gsc_v, plan_v * 3)  # planner = per maand, GSC = 90 dagen
    sc = 5 if maat >= 1000 else 4 if maat >= 300 else 3 if maat >= 100 else 2 if maat >= 30 else 1
    top = ontdubbeld[:3]
    wat = '; '.join(f"'{h['query']}' " + (f"{h['vertoningen']} vertoningen/90 d (GSC)" if h['bron'] == 'gsc'
                                          else f"{h['gem_maandelijks']}/mnd (zoekwoordplanner)") for h in top)
    return sc, {'titel': 'Eigen zoekdata: ' + (bron or 'zoekwoordplanner'), 'url': None, 'lokaal': True,
                'datum': vandaag.isoformat(), 'wat': wat}, ontdubbeld


def fit_score(v):
    tekst = ' '.join([v.get('werktitel', ''), v.get('invalshoek', ''), v.get('waarom_nu', '')]).lower()
    if AI_ACT.search(tekst):
        return 1, 'buiten thema: regelgeving/AI Act'
    ai = re.search(r'\b(ai|a\.i\.|kunstmatige intelligentie|algoritme|agent|robot|automatiser|genai|chatgpt|llm|copilot|taalmodel)', tekst)
    org = re.search(r'(organisatie|leider|leiding|bestuur|manager|management|team|werk|medewerker|personeel|hr\b|cultuur|'
                    r'strategie|bedrijf|zorg|sector|baan|banen|functie|vakmanschap|cao|werkgever|werknemer)', tekst)
    sc = 1 + (2 if ai else 0) + (2 if org else 0)
    delen = [x for x, ok in (('AI/technologie', ai), ('organisatie/werk', org)) if ok]
    return sc, 'raakt ' + (' en '.join(delen) if delen else 'geen kernthema')


# Thema's die Astra (r2) als herhaalde varianten aanwees; een voorstel krijgt hooguit één hoofdthema (titel telt dubbel).
THEMA = {
    'werkdruk': r'werkdruk|zwaarder|werkdag|mentale (belasting|impact)|overbelast|burn-?out|\bstress',
    'juniorpijplijn': r'junior|starter|instroom|onderste trede|pijplijn|gen z|jongeren|afgestudeerd|schoolverlater|senior',
    'scholing': r'scholing|opleid|training|om te leren|leertijd|bijleren|upskill|reskill|omscholing',
    'adoptie': r'strategisch ge[iï]ntegreerd|ge[iï]ntegreerd|wekelijks|nauwelijks anders|enthousiasteling|opschal|adoptie',
    'agents': r'\bagents?\b|agentic|ai-agents?|virtuele ai-collega',
    'robotpersoneel': r'(meer|minder) (zorg)?(personeel|medewerkers|zorgmedewerkers|verzorgenden)|personeelstekort|tien keer minder|vacatures in de zorg',
}


def hoofdthema(v):
    titel, rest = (v.get('werktitel') or '').lower(), (v.get('invalshoek') or '').lower()
    tel = {t: 3 * len(re.findall(p, titel)) + len(re.findall(p, rest)) for t, p in THEMA.items()}
    rij = sorted(tel.values(), reverse=True)
    beste = max(tel, key=lambda t: tel[t])
    return beste if rij[0] >= 2 and rij[0] > rij[1] else None    # gelijkspel tussen twee thema's = geen hoofdthema


def norm_url(u):
    u = re.sub(r'[?#].*$', '', str(u or '').strip().lower())
    u = re.sub(r'^https?://(www\.)?', '', u).rstrip('/')
    return u if '/' in u and 'vertexaisearch' not in u else None   # alleen een echte pagina, geen homepage of redirect


def kernurl(v):
    s = (v.get('_getoetst') or {}).get('verrassend')
    if s and s[0] and s[1]:
        return norm_url(s[1].get('url'))
    b = (((v.get('scores') or {}).get('verrassend') or {}).get('bron') or {}) if '_getoetst' not in v else {}
    return norm_url(b.get('url'))


def verwant(a, b):
    """Reden waarom twee voorstellen hetzelfde verhaal zijn, of None. Zelfde kernbron, veel woordoverlap of zelfde hoofdthema."""
    if a.get('_overlap') and a['_overlap'] == b.get('_overlap'):
        return f"overlapthema ({a['_overlap']})"      # verbeter2: juniorloopbaan, agentrol, AI-beoordeling vallen altijd samen
    # een overlapthema is exclusief: een voorstel binnen zo'n thema valt niet via een los hoofdthema samen met een voorstel erbuiten
    botst = bool(a['_thema'] and b['_thema'] and a['_thema'] != b['_thema'])
    j = jaccard(a['_tk'], b['_tk'])
    if a['_kern'] and a['_kern'] == b['_kern'] and not botst:
        return f"zelfde kernbron ({a['_kern'][:60]})"
    botst = botst or bool(a.get('_overlap') or b.get('_overlap'))
    if j >= 0.4 or (j >= 0.25 and not botst):
        return f'woordoverlap {j:.2f}'
    if a['_thema'] and a['_thema'] == b['_thema'] and not botst and (a.get('_run') == b.get('_run') or j >= 0.08):
        return f"zelfde thema ({a['_thema']})"
    return None


def cluster(voorstellen, drempel=None):
    """Ontdubbelen: union-find over verwant(); geeft groepen (lijsten van voorstellen met _tk/_zt/_kern/_thema)."""
    vs = []
    for v in voorstellen:
        tk = tokens(v.get('werktitel', '') + ' ' + v.get('invalshoek', ''))
        zt = {' '.join(sorted(stam(t) for t in tokens(z))) for z in v.get('zoektermen_nl') or []}
        vs.append(dict(v, _tk=tk, _zt=zt, _kern=kernurl(v), _thema=hoofdthema(v), _overlap=overlap_thema(v)))
    ouder = list(range(len(vs)))

    def wortel(i):
        while ouder[i] != i:
            ouder[i] = ouder[ouder[i]]
            i = ouder[i]
        return i
    for i in range(len(vs)):
        for j in range(i):
            r = verwant(vs[i], vs[j])
            if r and wortel(i) != wortel(j):
                vs[i].setdefault('_waarom', []).append(f"{vs[j].get('_id', j)}: {r}")
                ouder[wortel(i)] = wortel(j)
    groepen = {}
    for i, v in enumerate(vs):
        groepen.setdefault(wortel(i), []).append(v)
    return list(groepen.values())


def kop_sleutel(t):
    """Vergelijkingssleutel voor een kop: opgeschoond zoals in de selectie, kleine letters, enkele spaties."""
    return ' '.join(schoon_titel(str(t or ''))[0].lower().split())


def lees_kandidaten(uit, vandaag, vermijd):
    """Alle engine-voorstellen van één run met getoetste scores; (kandidaten, bijdrage per engine, afgewezen door vermijd)."""
    ruw = Path(uit) / 'ruw'
    alle, bijdrage = [], {}
    # verbeter2: aanvulrondes (ruw/aanvul-<k>/) leveren nieuw onderzochte kandidaten met id 'aanvul-<k>-<engine>-<n>'
    for d, pre in [(ruw, '')] + [(x, x.name + '-') for x in sorted(ruw.glob('aanvul-*')) if x.is_dir()]:
        for e in ENGINES:
            vs = lees_engine(d, e)
            if vs is None:
                if not pre:
                    bijdrage[e] = {'status': 'geen uitvoer', 'voorstellen': 0}
                continue
            grond = gemini_grond(d) if e == 'gemini' else None
            if not pre:
                bijdrage[e] = {'status': 'ok', 'voorstellen': len(vs), 'grounding_urls': len(grond) if grond is not None else None}
            for i, v in enumerate(vs):
                if not isinstance(v, dict) or not v.get('werktitel'):
                    continue
                v = dict(v, _engine=e, _id=f'{pre}{e}-{i + 1}')
                v['_getoetst'] = {c: toets_score(c, (v.get('scores') or {}).get(c), vandaag, grond) for c in CRITERIA[:5]}
                alle.append(v)
    afgewezen = []
    if vermijd:
        vt = [(tokens(leer_tekst(x)), leer_tekst(x)) for x in vermijd]
        # topic-generator-interactie: een kop die Richard in de studio wegklikte (✕) telt altijd, ook als de reden de woordoverlap
        # verdunt; vergeleken op de opgeschoonde engine-kop (werktitel) en de getoonde, eventueel gecorrigeerde kop (kop)
        exact = {kop_sleutel(x.get(k)): leer_tekst(x) for x in vermijd if isinstance(x, dict) for k in ('werktitel', 'kop', 'kop_bron') if x.get(k)}
        over = []
        for v in alle:
            tk = tokens(v['werktitel'] + ' ' + v.get('invalshoek', ''))
            hit = max(((jaccard(tk, a), t) for a, t in vt), default=(0, ''))
            if kop_sleutel(v['werktitel']) in exact:
                hit = (1.0, exact[kop_sleutel(v['werktitel'])])
            if hit[0] >= 0.5:
                afgewezen.append({'id': v['_id'], 'werktitel': v['werktitel'], 'reden': f'lijkt op afgekeurd: {hit[1][:120]}'})
            else:
                over.append(v)
        alle = over
    return alle, bijdrage, afgewezen


def samenvoegen(uit, onderwerp, doelgroep, doel, vandaag, vermijd, meer, gsc, planner, aantal=15):
    uit = Path(uit)
    ruw = uit / 'ruw'
    alle, bijdrage, afgewezen = lees_kandidaten(uit, vandaag, vermijd)
    meer_tk = [tokens(leer_tekst(x)) for x in (meer or [])]
    # lokale zoekdata: live uit GSC/planner als die er zijn, anders uit de cache van de vorige samenvoeging (herbouw zonder ~/Developer)
    cache_pad = ruw / 'lokaal-cache.json'
    try:
        cache = json.loads(cache_pad.read_text())
    except (OSError, json.JSONDecodeError):
        cache = {}
    alle = [v for v in alle if not AI_ACT.search(' '.join([v.get('werktitel', ''), v.get('invalshoek', ''), v.get('waarom_nu', '')]))]
    groepen = cluster(alle)   # AI Act/regelgeving vóór het clusteren eruit, zodat zo'n voorstel geen cluster meesleept
    uitk = []
    for g in groepen:
        # vertegenwoordiger: het voorstel met de meeste bronnen
        g.sort(key=lambda v: -sum(1 for c in v['_getoetst'].values() if c[0]))
        hoofd = g[0]
        scores = {}
        for c in CRITERIA[:5]:
            geldig = [(v['_getoetst'][c], v['_engine']) for v in g if v['_getoetst'][c][0]]
            if geldig:
                waarden = sorted(x[0][0] for x in geldig)
                med = waarden[len(waarden) // 2]
                scores[c] = {'score': med, 'bronnen': [dict(x[0][1], engine=x[1]) for x in geldig], 'opmerking': ''}
            else:
                reden = next((v['_getoetst'][c][2] for v in g if v['_getoetst'][c][2]), 'geen bron')
                scores[c] = {'score': None, 'bronnen': [], 'opmerking': reden}
        zt = []
        for v in g:
            for z in v.get('zoektermen_nl') or []:
                if z.lower() not in [x.lower() for x in zt]:
                    zt.append(z)
        sleutel = json.dumps(zt, ensure_ascii=False)
        if gsc and Path(gsc).is_file():
            cache[sleutel] = lokaal_bereik(zt, gsc, planner, vandaag)
        lsc, lbron, lhits = cache.get(sleutel) or (None, None, None)
        if lsc:   # eigen data gaat voor; publieke signalen blijven erbij als tweede bron
            scores['bereik'] = {'score': lsc, 'bronnen': [lbron] + scores['bereik']['bronnen'], 'opmerking': 'eigen zoekdata',
                                'lokaal': lhits[:8]}
        fsc, fwat = fit_score(hoofd)
        scores['fit'] = {'score': fsc, 'bronnen': [{'titel': "Richards thema's (vraag-gemeen.md: toekomst AI en organisaties, niet de AI Act)",
                                                    'url': None, 'lokaal': True, 'wat': fwat}], 'opmerking': ''}
        conc, gezien = [], set()
        for v in g:
            for c in v.get('concurrentie') or []:
                if isinstance(c, dict) and re.match(r'https?://', str(c.get('url', ''))) and c['url'] not in gezien:
                    gezien.add(c['url'])
                    conc.append({k: c.get(k) for k in ('titel', 'url', 'datum', 'uitgever') if c.get(k)})
        totaal = sum(GEWICHT[c] * (scores[c]['score'] or 0) for c in CRITERIA)
        mz = max((jaccard(hoofd['_tk'], m) for m in meer_tk), default=0)
        if mz >= 0.3:
            totaal += 1.0
        labels = []
        b, mv = scores['bereik']['score'] or 0, scores['marktvraag']['score'] or 0
        if b >= 4 or (b >= 3 and mv >= 4):
            labels.append('populair')
        if (scores['uniek']['score'] or 0) >= 4:
            labels.append('uniek')
        if (scores['verrassend']['score'] or 0) >= 4:
            labels.append('verrassend')
        titel, titel_orig = schoon_titel(hoofd['werktitel'])
        uitk.append({
            'werktitel': titel, 'werktitel_engine': titel_orig if titel_orig != titel else None,
            'invalshoek': schoon(hoofd.get('invalshoek', '')), 'waarom_nu': schoon(hoofd.get('waarom_nu', '')),
            'zoektermen_nl': zt[:6], 'scores': scores, 'labels': labels, 'totaal': round(totaal, 2),
            'engines': sorted({v['_engine'] for v in g}), 'bron_ids': [v['_id'] for v in g],
            'concurrentie': conc[:6], 'buiten_thema': fsc == 1 and 'AI Act' in fwat, 'lijkt_op_meer_zoals_dit': mz >= 0.3,
        })
    if gsc and Path(gsc).is_file():
        cache_pad.write_text(json.dumps(cache, ensure_ascii=False))
    uitk = [u for u in uitk if not u['buiten_thema']]
    uitk.sort(key=lambda u: (-u['totaal'], u['werktitel']))
    gekozen = uitk[:aantal]
    for i, u in enumerate(gekozen, 1):
        u['rang'] = i
        u['id'] = f'{slug(onderwerp)}-{i:02d}'
        u['briefingkaart'] = briefingkaart(u, onderwerp, doelgroep, doel, vermijd)
    for e in ENGINES:
        if bijdrage[e]['status'] == 'ok':
            bijdrage[e]['in_eindlijst'] = sum(1 for u in gekozen if e in u['engines'])
            bijdrage[e]['alleen_deze_engine'] = sum(1 for u in gekozen if u['engines'] == [e])
            bijdrage[e]['bronnen_in_eindlijst'] = sum(1 for u in gekozen for c in CRITERIA for b in u['scores'][c]['bronnen']
                                                      if b.get('engine') == e)
    duur = {}
    try:
        duur = json.loads((ruw / 'duur.json').read_text())
    except (OSError, json.JSONDecodeError):
        pass
    res = {'schema': SCHEMA, 'onderwerp': onderwerp, 'doelgroep': doelgroep, 'doel': doel, 'datum': vandaag.isoformat(),
           'engines': bijdrage, 'duur_s': duur, 'aantal_kandidaten': len(alle), 'aantal_clusters': len(groepen),
           'afgewezen_vermijd': afgewezen, 'voorstellen': gekozen,
           'leerbestanden': {'afgekeurd': str(AFGEKEURD), 'afgekeurd_regels': len(vermijd) if vermijd is not None else None,
                             'meer_zoals_dit_regels': len(meer) if meer is not None else None}}
    if len(gekozen) < 10:
        res['waarschuwing'] = f'slechts {len(gekozen)} voorstellen (doel 10-15)'
    (uit / 'voorstellen.json').write_text(json.dumps(res, ensure_ascii=False, indent=2) + '\n')
    (uit / 'voorstellen.md').write_text(markdown(res))
    return res


def briefingkaart(u, onderwerp, doelgroep, doel, vermijd):
    """Voorstel -> briefingkaart (C11). Velden zoals de studio ze later nodig heeft; bronnen alleen met url."""
    bronnen = [b for c in CRITERIA for b in u['scores'][c]['bronnen'] if b.get('url')]
    return {'onderwerp': onderwerp, 'werktitel': u['werktitel'], 'invalshoek': u['invalshoek'], 'waarom_nu': u['waarom_nu'],
            'doelgroep': doelgroep, 'doel': doel, 'zoektermen': u['zoektermen_nl'], 'labels': u['labels'],
            'kernbronnen': [{k: b.get(k) for k in ('titel', 'url', 'datum')} for b in bronnen[:6]],
            'concurrentie': u['concurrentie'][:3],
            'open_punten': [f'{c}: {u["scores"][c]["opmerking"]}' for c in CRITERIA if u['scores'][c]['score'] is None],
            'status': 'voorstel'}


def schoon(s):
    s = str(s or '').replace('—', ', ').replace('–', '-')
    return re.sub(r'\s+,', ',', re.sub(r'\s+', ' ', s)).strip()


def schoon_titel(t):
    orig = schoon(t)
    s = orig
    for w in sorted(HYPE, key=len, reverse=True):
        s = re.sub(rf'\b{re.escape(w)}\b\s*', '', s, flags=re.I)
    s = re.sub(r'\s+', ' ', s).strip(' :,-')
    return (s[:1].upper() + s[1:]) if s else orig, orig


def slug(s):
    return '-'.join(tokens(s))[:40] or 'onderwerp'


def stijlmeldingen(tekst):
    """Stijlregels (ASTRA-CORPUS STIJL) op de echte md-tekst, kanaal: interne voorstellijst NL. Letterlijke citaten tellen niet mee:
    url's, brontitels in een markdown-link en tekst tussen dubbele aanhalingstekens (engine-kop, zoekvraag) zijn uitgezonderd."""
    tekst = re.sub(r'\]\([^)]*\)', ']', tekst)              # link-doel (url)
    tekst = re.sub(r'\[[^\]]*\]', '[bron]', tekst)            # brontitel als linktekst = citaat
    tekst = re.sub(r'https?://\S+', '<url>', tekst)
    tekst = re.sub(r'"[^"\n]*"', '"citaat"', tekst)
    m = []
    for w in HYPE:
        for x in re.finditer(rf'\b{re.escape(w)}\b', tekst, re.I):
            m.append(f'hype-woord "{x.group(0)}"')
    if re.search('[—–]', tekst):
        m.append('lang streepje')
    for r in tekst.splitlines():
        if r.startswith('#'):
            kop = re.sub(r'^#+\s*(\d+\.\s*)?', '', r).strip().lower()
            if kop.split(' ')[0] in GEBIEDEND:
                m.append(f'gebiedende kop: {r[:80]}')
    for x in re.finditer(r'\b(wij|we|ons|onze)\b', tekst, re.I):
        m.append(f'wij-vorm "{x.group(0)}"')
    return m


def fmt_bron(b):
    if b.get('lokaal'):
        return f"{b['titel']}: {b.get('wat', '')}"
    d = f", {b['datum']}" if b.get('datum') else ''
    url = b.get('url') or ''
    kop = f"[{schoon(b.get('titel') or url)}]({url})" if url else f"{schoon(b.get('titel') or '')} (zonder url)"
    return kop + d + (f": {schoon(b['wat'])}" if b.get('wat') else '')


def markdown(res):
    naam = {'bereik': 'Bereik', 'actualiteit': 'Actualiteit', 'marktvraag': 'Marktvraag', 'verrassend': 'Verrassend',
            'uniek': 'Uniek', 'fit': 'Fit met thema'}
    r = [f"# Onderwerpvoorstellen: {res['onderwerp']}", '',
         f"Doelgroep: {res['doelgroep']}. Doel: {res['doel']}. Datum: {res['datum']}.",
         f"Engines: " + ', '.join(f"{e} ({b['voorstellen']} voorstellen)" if b['status'] == 'ok' else f"{e} (geen uitvoer)"
                                  for e, b in res['engines'].items()) + '.',
         'Scores 1-5. Een score zonder controleerbare bron blijft leeg ("geen bron"). Bereik komt eerst uit eigen zoekdata '
         '(Search Console, zoekwoordplanner), anders uit een publiek signaal met link.', '']
    if res.get('waarschuwing'):
        r += [f"Let op: {res['waarschuwing']}.", '']
    for u in res['voorstellen']:
        lab = f" [{', '.join(u['labels'])}]" if u['labels'] else ''
        r += [f"## {u['rang']}. {u['werktitel']}{lab}", '',
              f"Invalshoek: {u['invalshoek']}", '', f"Waarom nu: {u['waarom_nu']}", '',
              f"Totaal {u['totaal']} · gevonden door: {', '.join(u['engines'])} · zoektermen: {', '.join(u['zoektermen_nl']) or 'geen'}", '']
        for c in CRITERIA:
            s = u['scores'][c]
            if s['score'] is None:
                r.append(f"- {naam[c]}: leeg ({s['opmerking']})")
            else:
                r.append(f"- {naam[c]} {s['score']}: " + ' | '.join(fmt_bron(b) for b in s['bronnen'][:2]))
        if u['concurrentie']:
            r.append('- Al geschreven door: ' + '; '.join(fmt_bron(c | {'titel': (c.get('uitgever') + ': ' if c.get('uitgever') else '') + (c.get('titel') or c['url'])})
                                                       for c in u['concurrentie'][:3]))
        r.append('')
    if res['afgewezen_vermijd']:
        r += ['## Weggelaten (lijkt op eerder afgekeurd)', ''] + [f"- {a['werktitel']}: {a['reden']}" for a in res['afgewezen_vermijd']] + ['']
    return '\n'.join(r)


# ---------- 4. nabewerking (verbeter1, Astra r2): bronkracht, kop-tegen-bron, marktvraag, redactionele poort, selectie ----------
SELECTIE_SCHEMA = 'topicgen-selectie/0.1'
PRIMAIR_DOMEIN = ('cbs.nl', 'ncbi.nlm.nih.gov', 'doi.org', 'arxiv.org', 'nature.com', 'sciencedirect.com', 'springer.com', 'wiley.com',
                  'bmj.com', 'thelancet.com', 'jamanetwork.com', 'oecd.org', 'europa.eu', 'rijksoverheid.nl', 'overheid.nl', 'cpb.nl',
                  'scp.nl', 'rivm.nl', 'nivel.nl', 'tno.nl', 'ser.nl', 'uwv.nl', 'dnb.nl', 'wrr.nl', 'rathenau.nl', 'ilo.org', '.edu',
                  '.ac.uk', 'uva.nl', 'utwente.nl', 'universiteitleiden.nl', 'tudelft.nl', 'rug.nl', 'uu.nl', 'ru.nl', 'eur.nl', 'vu.nl',
                  'wur.nl', 'maastrichtuniversity.nl', 'tilburguniversity.edu', 'kuleuven.be', 'ugent.be', 'fraunhofer.de',
                  'conference-board.org', 'gartner.com', 'gallup.com', 'pewresearch.org', 'mckinsey.com', 'bcg.com', 'deloitte.com',
                  'pwc.com', 'kpmg.com', 'mercer.com', 'rabobank.nl', 'rabobank.com', 'abnamro.nl', 'ing.com', 'paconsulting.com',
                  'sdworx.be', 'sdworx.nl', 'imaginingthedigitalfuture.org', 'isala.nl')
ZWAK_DOMEIN = {'reddit.com': 'forum (Reddit)', 'linkedin.com': 'social (LinkedIn)', 'x.com': 'social (X)', 'twitter.com': 'social (X)',
               'facebook.com': 'social', 'medium.com': 'blog', 'substack.com': 'blog', 'quora.com': 'forum', 'youtube.com': 'video',
               'globenewswire.com': 'persbericht', 'prnewswire.com': 'persbericht', 'businesswire.com': 'persbericht',
               'einpresswire.com': 'persbericht', 'accesswire.com': 'persbericht'}
CONGRES = re.compile(r'\b(congres|event|evenement|symposium|conferentie|sessie|panel|webinar|beurs|bezoekers|zaalvraag|'
                     r'centrale vraag|stelde (de|expliciet de) vraag)', re.I)
LEVERANCIER = re.compile(r'\b(leverancier|fabrikant|lanceert|lancering|introduceert|productaankondiging|persbericht|'
                         r'kondigt\b.{0,40}\baan)', re.I)
OPINIE = re.compile(r'\b(vindt|vinden|denkt|denken|zegt|zeggen|zei|zeiden|gaf aan|gaven aan|peiling|gelooft|geloven|zou(den)? kiezen|kiest|kiezen|liever|bang|vreest|'
                    r'vrezen|steunt|steunen|voorstander|meent|verwacht(en)?)\b', re.I)
NL_TEKST = re.compile(r'\b(nederland\w*|vlaanderen|vlaams\w*|belgi\w*|dutch|amsterdam|rotterdam|utrecht|den haag|eindhoven|twente|'
                      r'leiden|groningen|nijmegen|zwolle|isala|rijk|cao)\b', re.I)
LAND = [(r'\bnederland\w*|\bdutch\b', 'Nederland'), (r'vlaams|vlaanderen|belgi', 'België'), (r'japan', 'Japan'),
        (r'amerika|\bvs\b|\bus\b|verenigde staten', 'VS'), (r'brits|engel|\buk\b|schotland|aberdeen', 'VK'),
        (r'duits', 'Duitsland'), (r'canad', 'Canada'), (r'itali', 'Italië'), (r'chin', 'China')]
TLD_LAND = {'.nl': 'Nederland', '.be': 'België', '.de': 'Duitsland', '.it': 'Italië', '.ca': 'Canada', '.jp': 'Japan', '.uk': 'VK'}
KRACHT_MAX = {'verrassend': {'primair': 5, 'vakpers': 3, 'zwak': None},
              'bereik': {'primair': 5, 'vakpers': 3, 'zwak': 1},
              'actualiteit': {'primair': 5, 'vakpers': 5, 'zwak': 2}}
DOELGROEP = re.compile(r'\b(bestuur\w*|directie|directeur\w*|leidinggev\w*|leider\w*|leiderschap|manager\w*|management|hr\w*|ceo|'
                       r'chro|toezicht\w*|werkgever\w*|organisatie\w*|zorgbestuur\w*|lezing\w*|spreker\w*|keynote)\b', re.I)
VRAAGWOORD = re.compile(r'^(hoe|wat|waarom|welke|wie|wanneer|kan|moet|is|zijn|wordt|how|what|why|which|who)\b|\?', re.I)
ACTOR = re.compile(r'\b(bestuur\w*|directie|leider\w*|leidinggev\w*|manager\w*|hr\b|hr-\w+|organisatie\w*|werkgever\w*|'
                   r'zorginstelling\w*|ziekenh\w*|verpleeghu\w*|raad|ceo\w*|team\w*|instelling\w*|begroting\w*|'
                   r'personeelsplanning|beleid|investering\w*|strategie|cao|bestuurskamer|zorgbegroting|businesscase|invoering|'
                   r'implementatie\w*|inkoop|aanschaf|personeel|medewerkers|werkvloer|succesindicator|indicator\w*)', re.I)
DILEMMA = re.compile(r'\b(maar|terwijl|toch|afweg\w*|keuze|kiezen|dilemma|spanning|wie|wanneer|welke|hoe|ten koste|prijs|risico|'
                     r'zonder|niet minder|juist|voordat|ondanks|tegelijk|in plaats van|versus|tegenover|blinde vlek|kloof)\b|\?', re.I)
KOP_NIET_FEIT = re.compile(r'\?|verwacht|scenario|gedachte|belofte|\bzou|\bkan\b|mogelijk|vraag|hypothetisch|denkt|vindt|kiest|willen|wil\b', re.I)
TELWOORD = {'twee': 2, 'drie': 3, 'vier': 4, 'vijf': 5, 'zes': 6, 'zeven': 7, 'acht': 8, 'negen': 9, 'tien': 10, 'elf': 11,
            'twaalf': 12, 'dertien': 13, 'veertien': 14, 'vijftien': 15, 'twintig': 20, 'dertig': 30, 'veertig': 40, 'vijftig': 50,
            'zestig': 60, 'zeventig': 70, 'tachtig': 80, 'negentig': 90, 'honderd': 100, 'duizend': 1000}
BREUK = {'helft': 50.0, 'derde': 33.3, 'kwart': 25.0}
AFWIJKING = ('eenheid wijkt af', 'meetobject verschuift', 'soort verschuift')


def host_van(url):
    return re.sub(r'^www\.', '', re.sub(r'^https?://', '', str(url or '').lower()).split('/')[0])


def bron_kracht(b):
    """Bronkracht los van bronbestaan: primair (studie/meting/officiële bron) > vakpers > zwak (forum, social, blog, persbericht,
    leverancier, congres, buitenlandse opinie). Geeft {'niveau', 'soort', 'nl'}."""
    if not isinstance(b, dict):
        return {'niveau': 'zwak', 'soort': 'geen bron', 'nl': False}
    if b.get('lokaal'):
        return {'niveau': 'eigen', 'soort': 'eigen zoekdata', 'nl': True}
    url, host = str(b.get('url') or '').lower(), host_van(b.get('url'))
    tekst = ' '.join(str(b.get(k) or '') for k in ('titel', 'wat'))
    wat = str(b.get('wat') or '')
    nl = (host.endswith(('.nl', '.be')) or '/nl-' in url or '/nl/' in url or bool(NL_TEKST.search(str(b.get('titel') or '')))
          or bool(NL_TEKST.search(wat) and not re.search(r'ontbreek|ontbrak|\bgeen\b|\bniet\b|nauwelijks', wat)))
    for d, soort in ZWAK_DOMEIN.items():
        if host == d or host.endswith('.' + d):
            # persbericht van de onderzoeker zelf: niet de studie, wel meer dan een forum (Astra r2 noemde dit 'het onderzoek')
            return {'niveau': 'vakpers' if soort == 'persbericht' else 'zwak', 'soort': soort, 'nl': nl}
    if LEVERANCIER.search(tekst) or LEVERANCIERSCLAIM.search(tekst):
        return {'niveau': 'zwak', 'soort': 'leverancier/persbericht', 'nl': nl}
    if CONGRES.search(tekst):
        return {'niveau': 'zwak', 'soort': 'congres/event', 'nl': nl}
    if '/blog' in url or re.search(r'\bblog\b', str(b.get('titel') or ''), re.I):
        return {'niveau': 'zwak', 'soort': 'blog', 'nl': nl}
    primair = any(host.endswith(d) if d.startswith('.') else (host == d or host.endswith('.' + d)) for d in PRIMAIR_DOMEIN)
    return {'niveau': 'primair', 'soort': 'studie/meting', 'nl': nl} if primair else {'niveau': 'vakpers', 'soort': 'vakpers/nieuws', 'nl': nl}


def kracht_score(crit, sc, kracht):
    """Score begrensd door bronkracht; None = leeg."""
    if sc is None or crit not in KRACHT_MAX or kracht['niveau'] == 'eigen':
        return sc
    m = KRACHT_MAX[crit][kracht['niveau']]
    return None if m is None else min(sc, m)


def woorden(s):
    """Tokens met getallen ('28%', '37,9', '25.000') en leestekens; kleine letters, accenten weg."""
    s = unicodedata.normalize('NFKD', str(s or '').lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.findall(r"\d+(?:[.,]\d+)*%?|[a-z][a-z'’-]*|[,:;?!.()]", s)


def telwaarde(t):
    if re.fullmatch(r'\d+', t):
        return float(t)
    return float(TELWOORD[t]) if t in TELWOORD else 1.0 if t in ('een', 'eén') else None


def getal_waarde(toks, i):
    """(waarde, procent?, lengte) voor het getal op positie i, of None. Jaartallen en losse 'een' tellen niet als dragend getal."""
    t = toks[i]
    nxt = toks[i + 1] if i + 1 < len(toks) else ''
    if i + 3 < len(toks) and nxt == 'op' and toks[i + 2] == 'de' and telwaarde(t) and telwaarde(toks[i + 3]):
        return round(100 * telwaarde(t) / telwaarde(toks[i + 3]), 1), True, 4      # '1 op de 3', 'negen op de tien'
    if re.fullmatch(r'\d+(?:[.,]\d+)*%?', t):
        pct = t.endswith('%') or nxt in ('procent', 'percent', 'pct', 'procentpunt')
        x = t.rstrip('%')
        x = x.replace('.', '') if re.fullmatch(r'\d{1,3}(\.\d{3})+', x) else x.replace(',', '.')
        try:
            w = float(x)
        except ValueError:
            return None
        if not pct and 1900 <= w <= 2100 and '.' not in x:
            return None
        return w, pct, 1
    if t in TELWOORD:
        if nxt in BREUK:
            return (100.0 if nxt == 'helft' else round(TELWOORD[t] * BREUK[nxt], 1)), True, 2
        return float(TELWOORD[t]), nxt in ('procent', 'percent'), 1
    if t in ('een', 'de') and nxt in BREUK:
        return BREUK[nxt], True, 2
    return None


def getallen(tekst):
    toks = woorden(tekst)
    uit, i = [], 0
    while i < len(toks):
        g = getal_waarde(toks, i)
        if g:
            uit.append((i, g[0], g[1], g[2]))
            i += g[2]
        else:
            i += 1
    return toks, uit


LEESTEKEN = re.compile(r'[,:;?!.()]')
ZINGRENS = {'maar', 'terwijl', 'toch', 'want', 'omdat', 'hoewel', 'ondanks'}
ONGEVEER = {'bijna', 'ruim', 'circa', 'ongeveer', "zo'n", 'rond', 'nagenoeg', 'krap', 'dik', 'zowat', 'vrijwel'}


def inhoud(t):
    return len(t) > 3 and t not in STOP and not re.fullmatch(r'[\d.,%]+', t) and t not in ('procent', 'percent', 'keer')


def eenheid(toks, i, n):
    """Inhoudswoorden rond een getal in de kop: erna en ervoor, tot een leesteken of ander getal (max 3 per kant)."""
    na, voor = [], []
    for t in toks[i + n:]:
        if LEESTEKEN.fullmatch(t) or getal_waarde([t], 0):
            break
        if inhoud(t):
            na.append(t)
        if len(na) == 3:
            break
    for t in reversed(toks[:i]):
        if LEESTEKEN.fullmatch(t) or getal_waarde([t], 0):
            break
        if inhoud(t):
            voor.append(t)
        if len(voor) == 3:
            break
    return na, voor


def zin_rond(toks, j, n, maxi=14):
    """De deelzin rond een getal: tot een leesteken of voegwoord als 'maar'/'terwijl' (max maxi tokens per kant)."""
    a = j
    while a > 0 and j - a < maxi and not LEESTEKEN.fullmatch(toks[a - 1]) and toks[a - 1] not in ZINGRENS:
        a -= 1
    b = j + n
    while b < len(toks) and b - j < maxi and not LEESTEKEN.fullmatch(toks[b]) and toks[b] not in ZINGRENS:
        b += 1
    return toks[a:b]


def lijkt(a, b):
    a, b = stam(a), stam(b)
    return len(a) >= 4 and len(b) >= 4 and (a in b or b in a)


def soort_van(zin):
    v = ' '.join(zin)
    if re.search(r'\bvraag\b|gedachte|scenario|\bzou\b|\bzouden\b|stelde', v):
        return 'scenario'
    if re.search(r'verwacht|voorspel|tegen 20\d\d|in 20[3-9]\d', v):
        return 'verwachting'
    if OPINIE.search(v):
        return 'opinie'
    return 'feit'


def land_van(tekst, url):
    t = str(tekst or '').lower()
    for p, naam in LAND:
        if re.search(p, t):
            return naam
    h = host_van(url)
    return next((n for tld, n in TLD_LAND.items() if h.endswith(tld)), None)


WIE_OVERSLAAN = {'procent', 'percent', '%', 'op', 'de', 'van', 'het', 'een', 'onder', 'bij', 'ruim', 'bijna', 'circa', 'ongeveer', 'meer',
                 'minder', 'dan', 'alle', 'ondervraagde', 'tien', 'drie', 'vier', 'vijf', 'zeven', 'acht', 'negen', 'derde', 'kwart', 'helft'}


def wie_van(toks, j, n):
    """Wie of wat is gemeten: de eerste inhoudswoorden na het getal (na 'procent van de', 'op de tien', ...), hooguit twee,
    tot een stopwoord. None als er niets bruikbaars staat; de broncontrole vult dit dan uit de primaire bron."""
    uit = []
    for t in toks[j + n:j + n + 8]:
        if LEESTEKEN.fullmatch(t) or (uit and (t in STOP or t in WIE_OVERSLAAN)):
            break
        if t in WIE_OVERSLAAN or t in STOP or re.fullmatch(r'[\d.,%]+', t):
            continue
        uit.append(t)
        if len(uit) == 2:
            break
    return ' '.join(uit) or None


def kop_tegen_bron(kop, bronnen):
    """Per dragend getal in de kop een record (wie, wat, waar, wanneer, soort, bron, bronkracht, status) uit de bronzinnen.
    bronnen: lijst van bron-dicts met url/titel/wat/datum. Status 'gedekt', 'ongedekt' of een afwijking (zie AFWIJKING)."""
    ktoks, kgetallen = getallen(kop)
    records = []
    kop_l = kop.lower()
    persoonlijk = re.search(r'\bzich\b|\bvoelt\b|\bvoelen\b', kop_l) and not re.search(r'organisatie|bedrijf', kop_l)
    for i, w, pct, n in kgetallen:
        na, voor = eenheid(ktoks, i, n)
        rec = {'getal': ('%g' % w) + (' %' if pct else ''), 'in_kop': ' '.join(ktoks[max(0, i - 2):i + n + 3]),
               'status': 'ongedekt', 'reden': 'getal staat in geen enkele bronzin (primaire bron nodig, zie broncontrole)'}
        treffers = []
        for b in bronnen:
            if not b.get('url') or not b.get('wat'):
                continue
            btoks, bget = getallen(f"{b.get('titel', '')} . {b.get('wat', '')}")
            for j, bw, bpct, bn in bget:
                ruim = j > 0 and btoks[j - 1] in ONGEVEER
                tol = (3.0 if ruim else 1.0 if (w % 1 or bw % 1) else 0.5) if pct else (0.1 * w if ruim else 0.0)
                if abs(bw - w) > tol or pct != bpct:
                    continue
                venster = btoks[max(0, j - 8):j + bn + 9]
                eenheid_ok = pct or not (na or voor) or any(lijkt(k, x) for k in na + voor for x in venster)
                treffers.append({'eenheid_ok': eenheid_ok, 'zin': zin_rond(btoks, j, bn), 'wie': wie_van(btoks, j, bn), 'venster': venster, 'bron': b, 'kracht': bron_kracht(b)})
        if treffers:
            goed = [t for t in treffers if t['eenheid_ok']]
            k = max(goed or treffers, key=lambda t: {'primair': 2, 'vakpers': 1}.get(t['kracht']['niveau'], 0))
            b = k['bron']
            rec.update({'wie': k['wie'], 'wat': ' '.join(k['zin']), 'waar': land_van(f"{b.get('titel')} {b.get('wat')}", b.get('url')),
                        'wanneer': b.get('datum'), 'soort': soort_van(k['zin']), 'bron': b.get('url'),
                        'bronkracht': k['kracht']['niveau'], 'bronsoort': k['kracht']['soort']})
            if not goed:
                rec.update(status='eenheid wijkt af', reden=f"in de bron hoort {rec['getal']} bij iets anders: '{' '.join(k['venster'])[:90]}'")
            elif persoonlijk and any(re.search(r'organisatie|bedrijf', ' '.join(t['zin'])) for t in goed):
                t = next(t for t in goed if re.search(r'organisatie|bedrijf', ' '.join(t['zin'])))
                rec.update(status='meetobject verschuift', wat=' '.join(t['zin']), bron=t['bron'].get('url'),
                           reden='bron meet het oordeel over de organisatie, de kop maakt er een persoonlijk gevoel van')
            elif all(soort_van(t['zin']) in ('scenario', 'verwachting') for t in goed) and not KOP_NIET_FEIT.search(kop):
                rec.update(status='soort verschuift', reden=f"bron beschrijft een {rec['soort']}, de kop brengt het als feit")
            else:
                rec.update(status='gedekt', reden=f"gedekt door {rec['bronsoort']}")
                if rec['soort'] in ('opinie', 'verwachting') and rec['waar'] not in ('Nederland', 'België') and rec['wie']:
                    rec.update(bronkracht='zwak', bronsoort='buitenlandse opinie',
                               reden=f"opinie of verwachting van respondenten buiten NL/BE ({rec['waar'] or 'land onbekend'})")
        records.append(rec)
    if not records:
        oordeel = 'geen getal'
    elif any(r['status'] in AFWIJKING for r in records):
        oordeel = 'afwijking'
    elif any(r['status'] == 'ongedekt' for r in records):
        oordeel = 'ongedekt'
    elif all(r.get('bronkracht') == 'primair' for r in records):
        oordeel = 'gedekt (primaire bron)'
    else:
        oordeel = 'gedekt (secundaire bron; primaire bron nog controleren)'
    return records, oordeel


# ----- broncontrole (stap 'controle'): kop tegen de primaire bron via codex2 (--search, read-only) of Gemini-API met grounding -----
CONTROLE_VELDEN = ('getal', 'in_kop', 'wie', 'wat', 'waar', 'wanneer', 'soort', 'citaat')


def kop_sha(kop):
    import hashlib
    return hashlib.sha256(schoon(kop).encode()).hexdigest()[:16]


def controle_vraag(onderwerp, items, vandaag):
    v = [f'BRONCONTROLE voor onderwerpvoorstellen over "{onderwerp}" (vandaag {vandaag.isoformat()}).',
         'Controleer per voorstel de KOP tegen de PRIMAIRE bron. Open de genoemde url; verwijst die naar een oorspronkelijke studie, '
         'meting of enquête, open dan die oorspronkelijke bron. Leg per getal in de kop vast: wie is gemeten (populatie), wat is gemeten, '
         'waar, wanneer, en of het een feit, verwachting, scenario of opinie is. Neem een letterlijk citaat uit de bron op.',
         'Oordeel: "klopt" (kop zegt hetzelfde als de bron), "wijkt_af" (kop verschuift wie/wat/aantal/soort; geef dan een '
         'gecorrigeerde kop die alleen zegt wat de bron draagt, in het Nederlands, zonder hype en zonder gebiedende wijs) of "onbekend" '
         '(bron niet te openen of niet te vinden). Verzin nooit een citaat, url of getal; liever "onbekend".',
         'HELE KOP (verbeter2): dezelfde primaire bron moet de hele kop dragen. Leg in "kop_dekt" per onderdeel vast of die ene bron '
         'het draagt: meetgroep (wie), tijd (wanneer), status (meting of verwachting/doel/scenario/opinie) en uitkomst (het beweerde '
         'effect of getal). Beweert de kop een effect (tijdwinst, minder fouten, meer personeel, besparing)? Zet "effectmeting" op true '
         'alleen als de bron een onafhankelijke meting van dat effect beschrijft. Komt de claim van de leverancier of fabrikant zelf, '
         'zet dan "leveranciersclaim" op true. Geef je een gecorrigeerde kop, dan gelden kop_dekt en effectmeting voor die gecorrigeerde kop.',
         'DOELGROEPVRAAG: zoek daarnaast per voorstel een verifieerbare NEDERLANDSE vraag van de doelgroep (Nederlandse bestuurders, '
         'HR- of organisatieleiders, zorgbestuurders) over precies deze kop, niet over het algemene onderwerp: een Nederlandse '
         'vakbladvraag, Kamervraag, ledenvraag, forumvraag of "Mensen vragen ook". Neem url en letterlijk citaat op; geen gevonden = null.', '',
         'VOORSTELLEN (JSON):', json.dumps(items, ensure_ascii=False, indent=1), '',
         'UITVOER: alleen één JSON-blok tussen ```json en ```, in dit schema:',
         '{"controles": [{"id": "...", "kop": "<de kop letterlijk zoals hierboven>", "oordeel": "klopt|wijkt_af|onbekend",',
         ' "primaire_bron": {"url": "https://...", "titel": "...", "datum": "JJJJ-MM-DD", "soort": "studie|meting|enquete|vakpers|leverancier|congres|forum|opinie"},',
         ' "getallen": [{"getal": "...", "in_kop": "...", "wie": "...", "wat": "...", "waar": "...", "wanneer": "...",',
         '   "soort": "feit|verwachting|scenario|opinie", "citaat": "letterlijk uit de bron", "klopt": true}],',
         ' "kop_dekt": {"meetgroep": true, "tijd": true, "status": true, "uitkomst": true},',
         ' "effectmeting": true|false|null, "leveranciersclaim": true|false,',
         ' "doelgroepvraag": {"vraag": "...", "wie_vraagt": "...", "url": "https://...", "datum": "JJJJ-MM-DD", "citaat": "..."} of null,',
         ' "afwijking": "één zin of null", "gecorrigeerde_kop": "... of null"}]}']
    return '\n'.join(v) + '\n'


def controle_json(tekst):
    kand = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', tekst, re.S) or ([tekst[tekst.find('{'):tekst.rfind('}') + 1]] if '{' in tekst else [])
    for k in sorted(kand, key=len, reverse=True):
        try:
            j = json.loads(k)
            if isinstance(j, dict) and isinstance(j.get('controles'), list):
                return j['controles']
        except json.JSONDecodeError:
            continue
    return None


def valideer_controle(c, items_per_id, grond=None):
    """Toets één engine-antwoord. Geeft (geldig-dict, opmerking). Onvolledig of verdacht = oordeel 'onbekend'."""
    if not isinstance(c, dict) or c.get('id') not in items_per_id:
        return None, 'onbekend id'
    item = items_per_id[c['id']]
    uit = {'id': c['id'], 'kop': item['kop'], 'kop_sha': item['kop_sha'], 'oordeel': c.get('oordeel'), 'afwijking': c.get('afwijking'),
           'gecorrigeerde_kop': c.get('gecorrigeerde_kop'), 'primaire_bron': c.get('primaire_bron') or {}, 'getallen': [], 'opmerking': ''}
    # verbeter2: hele-kopdekking, effectmeting, leveranciersclaim en de doelgroepvraag (alleen met url en letterlijk citaat)
    kd = c.get('kop_dekt')
    uit['kop_dekt'] = {k: kd.get(k) for k in ('meetgroep', 'tijd', 'status', 'uitkomst') if isinstance(kd.get(k), bool)} if isinstance(kd, dict) else None
    uit['effectmeting'] = c.get('effectmeting') if isinstance(c.get('effectmeting'), bool) else None
    uit['leveranciersclaim'] = c.get('leveranciersclaim') if isinstance(c.get('leveranciersclaim'), bool) else None
    dv = c.get('doelgroepvraag')
    uit['doelgroepvraag'] = None
    if isinstance(dv, dict) and str(dv.get('vraag') or '').strip() and str(dv.get('citaat') or '').strip() \
            and re.match(r'https?://[^\s/]+\.[^\s/]+', str(dv.get('url') or '')) and (grond is None or url_in_grond(dv['url'], grond)):
        uit['doelgroepvraag'] = {k: dv.get(k) for k in ('vraag', 'wie_vraagt', 'url', 'datum', 'citaat')}
    if schoon(c.get('kop') or '') != schoon(item['kop']):
        return dict(uit, oordeel='onbekend', opmerking='antwoord hoort bij een andere kop (verouderd)'), 'andere kop'
    if uit['oordeel'] not in ('klopt', 'wijkt_af', 'onbekend'):
        return dict(uit, oordeel='onbekend', opmerking=f"onleesbaar oordeel {c.get('oordeel')!r}"), 'oordeel'
    if uit['oordeel'] == 'onbekend':
        return uit, ''
    pb = uit['primaire_bron']
    if not re.match(r'https?://[^\s/]+\.[^\s/]+', str(pb.get('url') or '')):
        return dict(uit, oordeel='onbekend', opmerking='geen geldige url van de primaire bron'), 'url'
    if grond is not None and not url_in_grond(pb['url'], grond):
        return dict(uit, oordeel='onbekend', opmerking='url van de primaire bron niet in de grounding-resultaten'), 'grounding'
    for g in c.get('getallen') or []:
        if not isinstance(g, dict) or any(not str(g.get(k) or '').strip() for k in CONTROLE_VELDEN):
            return dict(uit, oordeel='onbekend', opmerking='getal-record onvolledig (wie/wat/waar/wanneer/soort/citaat verplicht)'), 'record'
        uit['getallen'].append({k: g.get(k) for k in CONTROLE_VELDEN + ('klopt',)})
    kopwaarden = {round(w, 1) for _, w, _, _ in getallen(item['kop'])[1]}
    recwaarden = {round(w, 1) for g in uit['getallen'] for _, w, _, _ in getallen(str(g['getal']) + (' procent' if '%' in str(g['getal']) else ''))[1]}
    if kopwaarden - recwaarden:
        return dict(uit, oordeel='onbekend', opmerking='geen record voor elk getal in de kop: ' + ', '.join('%g' % w for w in sorted(kopwaarden - recwaarden))), 'record'
    if uit['oordeel'] == 'wijkt_af' and uit['gecorrigeerde_kop']:
        nieuw = schoon_titel(uit['gecorrigeerde_kop'])[0]
        citaten = [{'url': pb['url'], 'titel': pb.get('titel', ''), 'datum': pb.get('datum'), 'wat': g['citaat'] + ' . ' + g['wat']}
                   for g in uit['getallen']]
        rec, oordeel = kop_tegen_bron(nieuw, citaten)
        if oordeel in ('afwijking', 'ongedekt'):
            uit.update(gecorrigeerde_kop=None, opmerking='gecorrigeerde kop niet gedekt door de citaten: ' +
                       '; '.join(f"{r['getal']} {r['status']}" for r in rec if r['status'] != 'gedekt'))
        else:
            uit['gecorrigeerde_kop'] = nieuw
    return uit, ''


def controle_items(uit, vandaag, vermijd, maxi, sub=None):
    """De kandidaten die de broncontrole krijgen: per run de hoogst scorende voorstellen met een kernbron (max maxi; verbeter2:
    standaard 40, dus in de praktijk alle). sub = alleen de kandidaten van één aanvulronde."""
    alle, _, _ = lees_kandidaten(uit, vandaag, vermijd)
    alle = [v for v in alle if (v['_id'].startswith(sub + '-') if sub else not v['_id'].startswith('aanvul-'))]
    rij = []
    for v in alle:
        bronnen = [x[1] for x in v['_getoetst'].values() if x[0] and x[1]]
        if not bronnen:
            continue
        tot = sum(GEWICHT[c] * (v['_getoetst'][c][0] or 0) for c in CRITERIA[:5])
        rij.append((-tot, v['_id'], {'id': v['_id'], 'kop': schoon_titel(v['werktitel'])[0], 'kop_sha': kop_sha(schoon_titel(v['werktitel'])[0]),
                                    'invalshoek': schoon(v.get('invalshoek')),
                                    'bronnen': [{k: b.get(k) for k in ('url', 'titel', 'datum', 'wat')} for b in bronnen],
                                    **({'doelgroepvraag_engine': v['doelgroepvraag']} if isinstance(v.get('doelgroepvraag'), dict) else {})}))
    return [x[2] for x in sorted(rij)[:maxi]]


def controle(uit, onderwerp, vandaag, vermijd, wijze, codex_home='codex2', limiet=1800, maxi=40, fixture=None, bin_=None, sub=None):
    """Stap 'controle': schrijft ruw/broncontrole-vraag.md en (behalve bij droog) ruw/broncontrole.json.
    wijze: codex | gemini | droog | uit. fixture: json-bestand {run-naam: {"herkomst": ..., "antwoord": {...}}} in plaats van een engine.
    Geeft een korte status-dict terug."""
    uit = Path(uit)
    ruw = uit / 'ruw' / sub if sub else uit / 'ruw'
    items = controle_items(uit, vandaag, vermijd, maxi, sub)
    per_id = {x['id']: x for x in items}
    vraag = controle_vraag(onderwerp, [{k: x[k] for k in ('id', 'kop', 'invalshoek', 'bronnen', 'doelgroepvraag_engine') if k in x}
                                       for x in items], vandaag)
    (ruw / 'broncontrole-vraag.md').write_text(vraag)
    if wijze == 'uit':
        return {'wijze': 'uit', 'items': len(items)}
    out_txt = ruw / 'broncontrole.txt'
    env = dict(os.environ, CODEX_HOME=str(Path.home() / f'.{codex_home}'))
    if wijze == 'codex':
        cmd = [bin_ or '/opt/homebrew/bin/codex', '--search', 'exec', '-s', 'read-only', '--skip-git-repo-check', '-C', str(ruw),
               '-o', str(out_txt), vraag]
    elif wijze == 'gemini':
        env = dict(os.environ, GEMINI_ZOEK='1', GEMINI_MODEL=os.environ.get('GEMINI_MODEL', 'gemini-pro-latest'))
        cmd = [bin_ or sys.executable, str(HIER / 'gemini_zoek.py'), '--vraag', str(ruw / 'broncontrole-vraag.md'),
               '--json', str(ruw / 'broncontrole-gemini.json')] if not bin_ else [bin_, str(ruw / 'broncontrole-vraag.md'), str(out_txt)]
    else:
        cmd = None
    if wijze == 'droog':
        toon = [c if len(c) < 200 else f'<vraag: {len(c)} tekens, zie ruw/broncontrole-vraag.md>' for c in (cmd or [])]
        log(uit, f'controle DROOG: {len(items)} koppen; zou draaien (codex2): ' + ' '.join(
            ['/opt/homebrew/bin/codex', '--search', 'exec', '-s', 'read-only', '--skip-git-repo-check', '-C', str(ruw), '-o', str(out_txt),
             '<vraag>']) + f'; vraag in {ruw / "broncontrole-vraag.md"}' + (f' ({" ".join(toon)})' if toon else ''))
        return {'wijze': 'droog', 'items': len(items)}
    t0, rc, herkomst, grond = time.time(), None, wijze, None
    if fixture:
        fx = json.loads(Path(fixture).read_text())
        ingang = fx.get(f'{uit.name}/{sub}' if sub else uit.name) or {}
        tekst = '```json\n' + json.dumps(ingang.get('antwoord') or {'controles': []}, ensure_ascii=False) + '\n```'
        herkomst, rc = f"fixture {Path(fixture).name}: {ingang.get('herkomst') or fx.get('_herkomst', 'opgenomen antwoord')}", 0
    else:
        for oud in (out_txt, ruw / 'broncontrole-gemini.json'):    # nooit het antwoord van een vorige aanroep lezen (bv. na tijdslimiet)
            oud.unlink(missing_ok=True)
        stdout = open(ruw / f'broncontrole-{wijze}.log', 'w')
        p = subprocess.Popen(cmd, env=env, cwd=ruw, stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.STDOUT, start_new_session=True)
        log(uit, f'controle {wijze} gestart (pid {p.pid}), {len(items)} koppen, limiet {limiet}s')
        try:
            rc = p.wait(timeout=limiet)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 15)
            rc = p.wait()
            log(uit, f'controle {wijze} gestopt na tijdslimiet {limiet}s')
        stdout.close()
        if wijze == 'gemini' and not bin_:
            tekst = (ruw / f'broncontrole-{wijze}.log').read_text(errors='replace')
            try:
                j = json.loads((ruw / 'broncontrole-gemini.json').read_text())
                gm = (j.get('candidates') or [{}])[0].get('groundingMetadata') or {}
                grond = [c.get('web', {}) for c in gm.get('groundingChunks', [])]
            except (OSError, json.JSONDecodeError):
                grond = []
        else:
            tekst = out_txt.read_text(errors='replace') if out_txt.is_file() else ''
    antw = controle_json(tekst)
    res = {'schema': 'topicgen-broncontrole/0.1', 'onderwerp': onderwerp, 'datum': vandaag.isoformat(),
           'wijze': 'fixture' if fixture else wijze, 'herkomst': herkomst,
           'exit': rc, 'duur_s': round(time.time() - t0), 'gevraagd': [{'id': x['id'], 'kop': x['kop'], 'kop_sha': x['kop_sha']} for x in items],
           'controles': [], 'genegeerd': []}
    if antw is None:
        res['fout'] = 'geen leesbaar JSON-antwoord'
    for c in antw or []:
        g, fout = valideer_controle(c, per_id, grond)
        if g is None:
            res['genegeerd'].append({'antwoord': str(c)[:200], 'reden': fout})
        else:
            res['controles'].append(g)
    (ruw / 'broncontrole.json').write_text(json.dumps(res, ensure_ascii=False, indent=1) + '\n')
    tel = {o: sum(1 for c in res['controles'] if c['oordeel'] == o) for o in ('klopt', 'wijkt_af', 'onbekend')}
    log(uit, f"controle {herkomst[:60]}: exit {rc}, {len(res['controles'])} antwoorden {tel}, genegeerd {len(res['genegeerd'])}")
    return {'wijze': res['wijze'], 'items': len(items), 'exit': rc, **tel, 'fout': res.get('fout')}


def lees_broncontrole(uit):
    """Broncontrole van de hoofdronde plus die van de aanvulrondes (ruw/aanvul-<k>/broncontrole.json)."""
    ruw = Path(uit) / 'ruw'
    hoofd, alle = None, {}
    for p in [ruw / 'broncontrole.json'] + sorted(ruw.glob('aanvul-*/broncontrole.json')):
        try:
            j = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        hoofd = hoofd or j
        alle.update({c['id']: c for c in j.get('controles', [])})
    return hoofd, alle


# ----- selectie: per onderwerp 6-10 voorstellen na redactionele poort, ontdubbeld binnen en over onderwerpen -----
def run_meta(uit):
    uit = Path(uit)
    for p in (uit / 'meta.json', uit / 'voorstellen.json'):
        try:
            j = json.loads(p.read_text())
            return {k: j.get(k) for k in ('onderwerp', 'doelgroep', 'doel')}
        except (OSError, json.JSONDecodeError):
            continue
    v = (uit / 'vraag.md').read_text() if (uit / 'vraag.md').is_file() else ''
    m = re.search(r'schrijven over "([^"]+)"\. Doelgroep: (.+?)\. Doel: (.+?)\.\n', v)
    return {'onderwerp': m[1], 'doelgroep': m[2], 'doel': m[3]} if m else {'onderwerp': uit.name, 'doelgroep': None, 'doel': None}


def marktvraag(zt, hits, bronnen):
    """Marktvraag los van bereik: concrete doelgroepvraag + verifieerbaar vraagsignaal. Eigen zoekdata (zoekvragen met een
    doelgroep- of vraagwoord) of een Nederlandse/Vlaamse vraagbron; zonder signaal blijft de score leeg."""
    vragen = [h for h in (hits or []) if DOELGROEP.search(h['query']) or VRAAGWOORD.search(h['query'])]
    if vragen:
        maat = sum(h.get('vertoningen', 0) for h in vragen if h['bron'] == 'gsc') + 3 * max(
            [h.get('gem_maandelijks', 0) for h in vragen if h['bron'] == 'zoekwoordplanner'] or [0])
        sc = 5 if maat >= 1000 else 4 if maat >= 300 else 3 if maat >= 100 else 2 if maat >= 30 else 1
        top = sorted(vragen, key=lambda h: -(h.get('vertoningen') or 3 * h.get('gem_maandelijks', 0)))[:3]
        return {'score': sc, 'doelgroepvraag': top[0]['query'],
                'signaal': '; '.join(f"'{h['query']}' " + (f"{h['vertoningen']} vertoningen/90 d (GSC)" if h['bron'] == 'gsc'
                                                         else f"{h['gem_maandelijks']}/mnd (zoekwoordplanner)") for h in top),
                'bron': 'eigen zoekdata', 'opmerking': ''}
    for b in bronnen:
        k = bron_kracht(b)
        wat = str(b.get('wat') or '')
        if k['nl'] and k['niveau'] != 'zwak' and re.search(r'\?|\bvra(ag|gen)\b|zoeken|willen weten|worstel', wat) and DOELGROEP.search(wat):
            return {'score': min(3, b.get('_score') or 3), 'doelgroepvraag': wat, 'signaal': f"{b.get('titel')} ({b.get('url')})",
                    'bron': b.get('url'), 'opmerking': 'vraagsignaal uit Nederlandse/Vlaamse bron, max 3'}
    return {'score': None, 'doelgroepvraag': None, 'signaal': None, 'bron': None,
            'opmerking': 'geen verifieerbaar vraagsignaal van de NL-doelgroep (enquêtecijfer, Reddit of zaalvraag telt niet)'}


# ----- verbeter2 (Astra r3 NO_GO, Gemini r3 GO): harde bronpoort, eigen NL-doelgroepvraag, niet-compenseerbaar dilemma en
#       artikel+lezing, één gezamenlijke selectiestap over de runs, rangschikking op redactionele kracht; 10 is een maximum -----
EFFECT = re.compile(r'(tijd terug|terug per|per dag terug|uur per (dag|dienst|week)|uren per|minuten per|bespaa?r\w*|tijdwinst|'
                    r'halveer\w*|verdubbel\w*|\bsneller\b|minder (fouten|tijd|werkdruk|uitval|verzuim|kosten|tillen|loopwerk)|'
                    r'meer (tijd|productiv\w*|personeel)|vermindert|verlaagt|reduceert|scheelt|maakt .{0,20}vrij)', re.I)
OPINIE_KOP = re.compile(r'\b(meldt|melden|meldde|vindt|vinden|zegt|zeggen|noemt|noemen|noemden|verwacht\w*|denkt|denken|volgens|'
                        r'ondervraagd\w*|enqu[eê]te\w*|peiling|zaalpeiling|geeft aan|geven aan|ziet|zien|ervaart|ervaren|oordeel|'
                        r'rapporteert|rapporteren)\b', re.I)
STATUS_KOP = re.compile(KOP_NIET_FEIT.pattern + r'|\bdoel\b|\bplan\w*|uiteindelijk|streeft|\bwil\b|\bwillen\b', re.I)
SPANNING = re.compile(r'\b(maar|terwijl|toch|afweg\w*|keuze|kiezen|kiest|dilemma|spanning|ten koste van|versus|in plaats van|'
                      r'tegenover|of juist|tussen)\b', re.I)
BESTUURLIJK = re.compile(r'\b(bestuur\w*|directie|leider\w*|leidinggev\w*|manager\w*|management|hr\b|hr-\w+|werkgever\w*|organisatie\w*|'
                         r'zorgbestuur\w*|zorginstelling\w*|ziekenh\w*|verpleeghu\w*|raad|ceo\w*|cao|vakbond\w*|fnv|instelling\w*|bedrijven|top)\b', re.I)
BESLUIT = re.compile(r'\b(kiezen|kiest|besluit\w*|beslis\w*|investe\w*|inzet\w*|aannemen|aanwerv\w*|schrappen|afbouw\w*|inkoop|inkopen|'
                     r'aanschaf\w*|toezicht|aanstur\w*|beoordel\w*|herinricht\w*|planning|budget\w*|begroting\w*|businesscase|rooster\w*|'
                     r'cao|opleid\w*|stimuler\w*|belon\w*|beleid|zeggenschap|verantwoordelijk\w*|controle\w*)\b', re.I)
OVERLAP = {   # Astra r3: deze verhalen kwamen in meer dan één selectie terug; varianten vallen samen tot één cluster
    'juniorloopbaan': r'(junior|starter|instap|beginnend|afgestudeerd)\w*.{0,120}(leerwerk|leren|oefen|ladder|loopba|senior|manager|'
                      r'vlieguren|vervangbaar|pijplijn)|leerwerk|instapwerk|starterswerk|vlieguren|carri[eè]reladder|onderste trede',
    'agentrol': r"ai-medewerker|'medewerker'|digitale collega|organisatieschema|organogram|formele titel|functietitel|"
                r'virtuele ai-collega|\bagents?\b.{0,60}(titel|verantwoordelijk|toezicht|aanstur|collega|medewerker|\bbaas\b)',
    'ai-beoordeling': r'(wie ai gebruikt|ai[- ]gebruik\w*|ai gebruiken|gebruik(t|en)? (van )?(ai|chatgpt)|chatgpt op je werk).{0,120}'
                      r'(vertrouw|promotie|beoordel|competent|werktijd|strafpunt)|(vertrouw|promotie|beoordel|competent|werktijd|'
                      r'strafpunt).{0,120}(ai[- ]gebruik|gebruik(t|en)? (van )?(ai|chatgpt))',
}
GENERIEK = {stam(t) for t in ('ai kunstmatige intelligentie artificial intelligence leiderschap leider leiders leidinggevend '
                              'leidinggevende leidinggevenden manager managers management bestuur bestuurder bestuurders hrm '
                              'organisatie organisaties werk werken toekomst zorg robot robots robotica beste lezing lezingen spreker '
                              'sprekers keynote tips voorbeelden trends trend nederland nederlandse grote bedrijven bedrijf procent '
                              'meer minder nieuwe nieuw gebruik gebruiken gebruikt verwacht verwachten verwachting hebben heeft nodig '
                              'moeten moet worden wordt maken maakt doen gaan komen krijgen zien helpen helpt medewerker medewerkers '
                              'werknemer werknemers mensen personeel taken taak tijd jaar jaren goede eigen andere welke deze proces '
                              'processen digitale digitaal technologie technologieen toekomstbeeld verwerkt automatisch kunnen').split()}
NL_WOORD = re.compile(r'\b(de|het|een|en|van|voor|bij|met|wat|hoe|waarom|welke|wie|zijn|wordt|kan|moet|leiderschap|leidinggevend\w*|'
                      r'bestuurder\w*|werkgever\w*|medewerker\w*|zorg\w*|werkdruk|banen|personeel|verpleeg\w*|ziekenhui\w*|organisatie\w*)\b', re.I)
EN_WOORD = re.compile(r'\b(the|of|for|and|on|with|vs|how|what|why|which|who|are|does|do|best|leadership|management|services|hiring|'
                      r'workers?|jobs?|companies|should|will|can)\b', re.I)
LEVERANCIERSCLAIM = re.compile(r'volgens (de |het )?(leverancier|fabrikant|bedrijf|maker|makers|oprichter|start-?up)|\bclaimt\b|\bbelooft\b|'
                               r'(komt|afkomstig) van (het bedrijf|de leverancier|de fabrikant|de maker)|(het bedrijf|de leverancier|'
                               r'de fabrikant) zelf|\boprichter\b', re.I)


def overlap_thema(v):
    t = f"{v.get('werktitel', '')} || {v.get('invalshoek', '')}".lower()
    return next((k for k, p in OVERLAP.items() if re.search(p, t)), None)


def nederlands(q):
    return bool(NL_WOORD.search(q or '')) and not EN_WOORD.search(q or '')


def specifiek(vraag, kop_tekst, onderwerp):
    """Inhoudswoorden van de vraag die niet algemeen zijn (onderwerp, doelgroep, 'ai', ...) en wél in kop of invalshoek staan."""
    ond = {stam(t) for t in tokens(onderwerp)}
    q = {stam(t) for t in tokens(vraag)} - GENERIEK - ond
    k = {stam(t) for t in tokens(kop_tekst)}
    return sorted(x for x in q if len(x) >= 4 and any(lijkt(x, y) for y in k))


_GSC_STAM = {}


def doelgroep_zoekvragen(kop_tekst, onderwerp, gsc, planner, vandaag):
    """Eigen zoekdata: Nederlandse zoekvragen (doelgroep- of vraagwoord) die een specifiek woord uit deze kop bevatten."""
    ond = {stam(t) for t in tokens(onderwerp)}
    sleutels = sorted({t for t in tokens(kop_tekst) if stam(t) not in GENERIEK and stam(t) not in ond and len(t) >= 5
                       and not re.fullmatch(r'\d+', t)}, key=len, reverse=True)[:8]
    hits = []
    if gsc and Path(gsc).is_file() and sleutels:
        sinds = (vandaag - dt.timedelta(days=90)).isoformat()
        con = None
        for t in sleutels:
            sl = (str(gsc), sinds, stam(t))
            if sl not in _GSC_STAM:      # één selectiestap vraagt dezelfde stam vaak voor meerdere varianten op
                con = con or sqlite3.connect(f'file:{gsc}?mode=ro', uri=True)
                _GSC_STAM[sl] = con.execute("select query, sum(vertoningen) from rij where soort='zoekvraag' and datum>=? and query like ? "
                                            "group by query order by 2 desc limit 300", [sinds, f'%{stam(t)}%']).fetchall()
            hits += [{'bron': 'gsc', 'query': q, 'vertoningen': vt} for q, vt in _GSC_STAM[sl]]
        if con:
            con.close()
    if planner and Path(planner).is_file():
        for r in csv.DictReader(open(planner)):
            if r.get('gem_maandelijks') and any(stam(t) in r.get('zoekwoord', '').lower() for t in sleutels):
                hits.append({'bron': 'zoekwoordplanner', 'query': r['zoekwoord'], 'gem_maandelijks': int(r['gem_maandelijks'])})
    uit, gezien = [], set()
    for h in hits:
        if h['query'] in gezien or len(zoekwoorden(h['query'])) > 16:
            continue
        gezien.add(h['query'])
        if nederlands(h['query']) and DOELGROEP_VRAAG.search(h['query']) and not BOEKING.search(h['query']) \
                and len(specifiek(h['query'], kop_tekst, onderwerp)) >= MIN_SPECIFIEK:
            uit.append(h)
    return sorted(uit, key=lambda h: -(h.get('vertoningen') or 3 * h.get('gem_maandelijks', 0)))[:5]


# wie vraagt: een doelgroepwoord in de zoekvraag zelf; boekingsvragen (spreker, lezing, keynote) zijn geen onderwerpvraag
DOELGROEP_VRAAG = re.compile(r'\b(bestuur\w*|directie|directeur\w*|leidinggev\w*|leider\w*|leiderschap|manager\w*|management|hr\w*|ceo|'
                             r'chro|toezicht\w*|werkgever\w*|organisatie\w*|zorgbestuur\w*|zorginstelling\w*|ziekenh\w*|verpleeghu\w*|'
                             r'ondernemer\w*|mkb)\b', re.I)
BOEKING = re.compile(r'\b(spreker\w*|lezing\w*|keynote\w*|dagvoorzitter|workshop\w*|inhuren|boeken)\b', re.I)
MIN_SPECIFIEK = 2     # zoekdata: minstens twee specifieke inhoudswoorden gemeen met kop/invalshoek (één woord = toeval)


def doelgroepvraag(kop_tekst, onderwerp, bc, hits):
    """Verplichte eigen, verifieerbare NEDERLANDSE doelgroepvraag bij precies deze kop. Bronnen: de broncontrole (url + letterlijk
    citaat, live gecontroleerd) of eigen zoekdata (GSC/zoekwoordplanner). Algemene zoektermen tellen niet. Geeft dict met 'ok'."""
    afgewezen = []
    dv = (bc or {}).get('doelgroepvraag')
    if dv:
        sp = specifiek(dv['vraag'], kop_tekst, onderwerp)
        if nederlands(dv['vraag']) and sp:
            return {'ok': True, 'vraag': schoon(dv['vraag']), 'wie_vraagt': dv.get('wie_vraagt'), 'bron': dv.get('url'), 'url': dv.get('url'),
                    'citaat': dv.get('citaat'), 'herkomst': 'broncontrole (url en letterlijk citaat)', 'specifiek': sp, 'label': 'gemeten'}
        afgewezen.append(f"'{schoon(dv['vraag'])[:80]}' (broncontrole): " + ('niet Nederlands' if not nederlands(dv['vraag']) else 'niet specifiek voor deze kop'))
    for h in hits or []:
        sp = specifiek(h['query'], kop_tekst, onderwerp)
        if not nederlands(h['query']):
            afgewezen.append(f"'{h['query'][:60]}': niet Nederlands")
        elif not DOELGROEP_VRAAG.search(h['query']) or BOEKING.search(h['query']):
            afgewezen.append(f"'{h['query'][:60]}': " + ('boekingsvraag (spreker/lezing), geen onderwerpvraag' if BOEKING.search(h['query'])
                                                        else 'geen doelgroepwoord (wie vraagt dit?)'))
        elif len(sp) < MIN_SPECIFIEK:
            afgewezen.append(f"'{h['query'][:60]}': algemene zoekvraag, niet specifiek voor deze kop" + (f" (alleen '{sp[0]}' gemeen)" if sp else ''))
        else:
            sig = f"{h['vertoningen']} vertoningen/90 d (GSC)" if h['bron'] == 'gsc' else f"{h['gem_maandelijks']}/mnd (zoekwoordplanner)"
            return {'ok': True, 'vraag': h['query'], 'wie_vraagt': 'zoekers op Richards eigen site (NL)', 'bron': 'eigen zoekdata', 'url': None,
                    'citaat': sig, 'herkomst': f"eigen zoekdata ({h['bron']})", 'specifiek': sp, 'label': 'gemeten'}
    return {'ok': False, 'vraag': None, 'herkomst': None, 'afgewezen': afgewezen[:4], 'label': None,
            'reden': 'geen eigen, verifieerbare Nederlandse doelgroepvraag bij deze kop' + (f" (afgewezen: {'; '.join(afgewezen[:3])})" if afgewezen else '')}


# aannemelijk (Richard OW-126839, 01-12): zonder gemeten signaal mag de doelgroepvraag een redactionele INSCHATTING zijn, zichtbaar
# gelabeld 'niet gemeten'. De vraag blijft verplicht, citeert precies deze kop en is gesteld vanuit een Nederlandse bestuurder,
# HR-directeur of zorgbestuurder. Een gemeten signaal (url + citaat, of eigen zoekdata) gaat altijd voor. Vanaf 07-12 vervangen de
# SEO-weekcijfers het label (--doelgroepvraag gemeten).
DGV_WIJZEN = ('aannemelijk', 'gemeten')
# topic-generator-interactie (OW-127017): pragmatisch = alleen de bronpoort hard, de rest score; streng = alle vijf eisen hard
POORTEN = ('pragmatisch', 'streng')
# fix1 (Richard via codex4 NO_GO, 01-12): een kaart zonder artikelinvalshoek valt af (artikel is in pragmatisch ook hard), en dilemma
# en lezing tellen zwaarder dan de doelgroepvraag (die is zonder SEO-data meestal 'niet gemeten').
HARDE_PRAGMATISCH = ('bronpoort', 'artikel')
ZACHTE_EISEN = ('doelgroepvraag', 'dilemma', 'lezing')
ZACHT_PUNTEN = {'doelgroepvraag': 2, 'dilemma': 4, 'lezing': 4}   # per gehaalde zachte eis bij de redactionele kracht opgeteld


def pragmatische_score(a):
    """Pragmatisch: redactionele kracht + ZACHT_PUNTEN per gehaalde zachte eis. Bronpoort en artikel tellen niet mee (die zijn hard)."""
    zacht = {k: bool(a['poort']['punten'][k]['ok']) for k in ZACHTE_EISEN}
    a['zachte_eisen'] = zacht
    a['pragmatische_score'] = a['redactionele_kracht'] + sum(ZACHT_PUNTEN[k] for k, ok in zacht.items() if ok)
    return a['pragmatische_score']


def bronpoort_ok(a):
    """Pragmatisch: haalt de harde eisen (bronpoort én artikel: houdbare kernclaim, 2 bronnen, eigen invalshoek)."""
    return all(a['poort']['punten'][k]['ok'] for k in HARDE_PRAGMATISCH)
ROL_ZORG = re.compile(r'\b(zorg\w*|ziekenh\w*|verpleeg\w*|patiënt\w*|cliënt\w*|arts\w*|ouderen\w*|umc|ggz|vvt)\b', re.I)
ROL_HR = re.compile(r'\b(junior\w*|starter\w*|personeel\w*|medewerker\w*|werknemer\w*|werkenden|opleid\w*|promotie\w*|beoordel\w*|'
                    r'functie\w*|training\w*|vacature\w*|cao|ww\w*|loopba\w*|instapwerk|hr)\b', re.I)


def rol_van(kop, onderwerp):
    if ROL_ZORG.search(kop) or ROL_ZORG.search(onderwerp or ''):
        return 'zorgbestuurder'
    return 'HR-directeur' if ROL_HR.search(kop) else 'bestuurder'


def keuze_uit_dilemma(dilemma):
    """De twee opties uit een eigen dilemma 'kiest/kiezen tussen X en Y.' (letterlijk overgenomen). Alleen bij precies één ' en ' in de
    keuzezin, zodat de opties niet verkeerd worden geknipt; anders None."""
    m = re.search(r'\bkie(?:s|st|zen)\s+tussen\s+([^.;:?!]+)', dilemma or '', re.I)
    delen = m.group(1).strip().split(' en ') if m else []
    if len(delen) == 2 and all(len(x.split()) >= 2 for x in delen):
        return [x.strip().rstrip(',') for x in delen]
    return None


def inschatting_doelgroepvraag(kop, onderwerp, dilemma, gemeten):
    """Redactionele inschatting (label 'niet gemeten'): de vraag die een Nederlandse bestuurder/HR-leider bij precies deze kop stelt.
    De kop staat letterlijk in de vraag (geen betekenisverschuiving); het dilemma is de redactionele grond. Geen eigen bron."""
    kop = schoon(kop).rstrip('.?!')
    rol = rol_van(kop, onderwerp)
    keuze = keuze_uit_dilemma(dilemma)
    vraag = (f'Wat betekent "{kop}" voor mijn organisatie: kies ik als {rol} voor {keuze[0]} of voor {keuze[1]}?' if keuze else
             f'Wat betekent "{kop}" voor mijn organisatie, en welke keuze moet ik als {rol} nu maken?')
    # de kop mag geen Engels zijn (een kop zonder lidwoord, zoals 'Technologie integreren door lokale mantelzorg', is wel Nederlands);
    # 'of' is ook Nederlands ('meet niet of AI rendement oplevert') en telt hier niet als Engels
    nl_kop = not EN_WOORD.search(re.sub(r'\bof\b', ' ', kop, flags=re.I))
    ok = bool(kop) and nl_kop and bool(DOELGROEP_VRAAG.search(vraag)) and f'"{kop}"' in vraag
    uit = {'ok': ok, 'vraag': vraag if ok else None, 'wie_vraagt': f'Nederlandse {rol}', 'bron': None, 'url': None,
           'citaat': None, 'herkomst': 'redactionele inschatting (niet gemeten)', 'label': 'niet gemeten' if ok else None,
           'grond': dilemma, 'afgewezen_gemeten': gemeten.get('afgewezen') or []}
    if not ok:
        uit['reden'] = 'geen bruikbare inschatting: de vraag bij deze kop is niet Nederlands of noemt geen doelgroep'
    return uit


def eigen_verklaring(kop, pb):
    """De bron is de organisatie zelf en de kop gaat over haar eigen besluit of plan (FNV over de FNV-inzet, Isala over Isala)."""
    h = host_van((pb or {}).get('url')).split('.')
    naam = h[-2] if len(h) >= 2 else ''
    return len(naam) >= 3 and bool(re.search(rf'\b{re.escape(naam)}\b', kop.lower()))


def bronpoort(kop, records, oordeel, bc, kern):
    """Harde bronpoort: dezelfde primaire bron draagt de HELE kop (meetgroep, tijd, meting of verwachting, uitkomst). Een bron over
    iets anders, een leveranciersclaim zonder effectmeting of een kop zonder controle tegen de primaire bron zakt. (ok, redenen)."""
    red = []
    effect = bool(EFFECT.search(kop)) and not OPINIE_KOP.search(kop)       # 'meldt sneller' = gerapporteerd, geen effectclaim
    if oordeel == 'afwijking':
        red.append('kop wijkt af van de bron: ' + '; '.join(f"{r['getal']}: {r['status']}" for r in records if r['status'] in AFWIJKING))
    elif oordeel == 'ongedekt':
        red.append('dragend getal niet gedekt door een bronzin: ' + ', '.join(r['getal'] for r in records if r['status'] == 'ongedekt'))
    elif oordeel == 'broncontrole wijkt af':
        red.append('broncontrole: kop wijkt af van de primaire bron en er is geen gedekte correctie')
    if oordeel in ('bevestigd door broncontrole', 'gecorrigeerd na broncontrole'):
        pb = bc.get('primaire_bron') or {}
        soort = str(pb.get('soort') or '').lower()
        mis = [k for k, ok in (bc.get('kop_dekt') or {}).items() if ok is False]
        if mis:
            red.append('de primaire bron draagt niet de hele kop: ' + ', '.join(mis) + ' niet gedekt')
        lev = bc.get('leveranciersclaim') is True or soort == 'leverancier' or bool(LEVERANCIERSCLAIM.search(str(pb.get('titel') or '')))
        if lev:
            red.append('leveranciersclaim' + (' zonder onafhankelijke effectmeting' if bc.get('effectmeting') is not True else '')
                       + f" ({host_van(pb.get('url'))})")
        elif soort not in ('studie', 'meting', 'enquete') and not eigen_verklaring(kop, pb):
            red.append(f"de bron die de kop draagt is {soort or 'onbekend'} ({host_van(pb.get('url'))}), geen studie, meting, enquête "
                       f"of eigen verklaring van de genoemde organisatie")
        if effect and not lev and (bc.get('effectmeting') is False or (soort not in ('studie', 'meting') and bc.get('effectmeting') is not True)):
            red.append(f'effectclaim in de kop zonder effectmeting in de primaire bron ({soort or "onbekend"})')
        kw = {round(w, 1) for _, w, _, _ in getallen(kop)[1]}
        for r in records:
            rw = {round(w, 1) for _, w, _, _ in getallen(str(r.get('getal')) + (' procent' if '%' in str(r.get('getal')) else ''))[1]}
            if rw and not rw & kw:
                continue     # getal uit de oude engine-kop, niet meer in de (gecorrigeerde) kop
            s = r.get('soort')
            if s in ('verwachting', 'scenario') and not STATUS_KOP.search(kop):
                red.append(f"status verschuift: de bron geeft voor {r.get('getal')} een {s}, de kop brengt het als meting")
            elif s == 'opinie' and not OPINIE_KOP.search(kop):
                red.append(f"status verschuift: de bron meet voor {r.get('getal')} een opinie, de kop brengt het als feit")
    elif bc and bc.get('oordeel') == 'onbekend':
        red.append('broncontrole kon de kop niet aan één primaire bron koppelen: ' + schoon(bc.get('afwijking') or bc.get('opmerking') or 'onbekend'))
    elif oordeel != 'broncontrole wijkt af':     # niet gecontroleerd: alleen de bronzinnen van de engines
        ku = norm_url((kern or {}).get('bron', {}).get('url'))
        ru = {norm_url(r.get('bron')) or r.get('bron') for r in records if r.get('bron')}
        if len(ru) > 1:
            red.append('de getallen in de kop komen uit verschillende bronnen: ' + ', '.join(sorted(host_van('https://' + str(u)) for u in ru)))
        if ku and ru and ku not in ru:
            red.append(f"de opgegeven kernbron ({host_van('https://' + ku)}) is niet de bron van het getal in de kop "
                       f"({', '.join(sorted(host_van('https://' + str(u)) for u in ru))})")
        if any(r.get('bronkracht') != 'primair' for r in records):
            red.append('dragend getal alleen via een secundaire bron')
        kb = (kern or {}).get('bron') or {}
        if (kern and kern['kracht']['soort'].startswith('leverancier')) or LEVERANCIERSCLAIM.search(f"{kb.get('titel', '')} {kb.get('wat', '')}"):
            red.append(f"kernbron geeft een leveranciersclaim ({host_van(kb.get('url'))})" + (' zonder effectmeting' if effect else ''))
        elif effect:
            red.append('effectclaim in de kop zonder gecontroleerde effectmeting door een primaire bron')
        if not kern:
            red.append('kernclaim zonder bron')
        red.append('kop niet gecontroleerd tegen de primaire bron (broncontrole ontbreekt of gaf geen antwoord)')
    return not red, red


def dilemma_van(v, kop, kopschrijf=None):
    """Eigen bestuurlijk dilemma: een bestuurlijke actor en een echte afweging (maar/terwijl/kiezen/ten koste van/...). Een open
    vraagwoord of 'risico' telt niet. Het veld 'dilemma' van de engine gaat voor; dan (fix1) het goedgekeurde dilemma van de
    kopschrijver bij precies deze kop (redactioneel, zichtbaar gelabeld); anders kop + invalshoek."""
    eng = schoon(v.get('dilemma')) if isinstance(v.get('dilemma'), str) else ''
    ok = bool(eng and BESTUURLIJK.search(eng) and SPANNING.search(eng))
    if not ok and kopschrijf and kopschrijf.get('ok') and kopschrijf.get('dilemma_ok') and kopschrijf.get('kop_sha') == kop_sha(kop):
        return True, kopschrijf['dilemma'], 'redactie (kopschrijver)'
    tekst = eng or f"{kop}. {schoon(v.get('invalshoek'))}"
    ok = bool(BESTUURLIJK.search(tekst) and SPANNING.search(tekst))
    return ok, tekst, ('engine' if eng else 'kop en invalshoek')


def analyseer(v, groep, controles, lokaal, onderwerp='', dgv_hits=None, dgv_wijze='aannemelijk', kopschrijf=None):
    """Alles voor één kandidaat: bronkracht-scores, kop-tegen-bron (eventueel met broncontrole), harde bronpoort, doelgroepvraag,
    dilemma, artikel+lezing, redactionele kracht en (alleen als tiebreak) het totaal."""
    eigen = [(c, x[1], x[0]) for c, x in v['_getoetst'].items() if x[0] and x[1]]
    clusterbronnen = [dict(x[1], _score=x[0]) for w in groep for c, x in w['_getoetst'].items() if x[0] and x[1]]
    kop, kop_engine = schoon_titel(v['werktitel'])
    records, oordeel = kop_tegen_bron(kop, [b for _, b, _ in eigen] + clusterbronnen)
    bc = controles.get(v['_id'])
    bc_noot = None
    if bc and bc.get('kop_sha') == kop_sha(kop) and bc['oordeel'] in ('klopt', 'wijkt_af'):
        pb = bc['primaire_bron']
        bcrec = [dict(g, status='gedekt' if g.get('klopt', True) else ('in kop gecorrigeerd' if bc.get('gecorrigeerde_kop')
                                                                      else 'afwijking primaire bron'), bron=pb.get('url'),
                      bronkracht='primair' if pb.get('soort') in ('studie', 'meting', 'enquete') else bron_kracht(pb)['niveau'],
                      bronsoort=pb.get('soort')) for g in bc['getallen']]
        if bc['oordeel'] == 'klopt':
            records, oordeel, bc_noot = bcrec, 'bevestigd door broncontrole', bc.get('afwijking')
        elif bc.get('gecorrigeerde_kop'):
            records, oordeel = bcrec, 'gecorrigeerd na broncontrole'
            bc_noot = bc.get('afwijking')
            kop_engine, kop = kop, bc['gecorrigeerde_kop']
        else:
            records, oordeel, bc_noot = bcrec, 'broncontrole wijkt af', bc.get('afwijking') or bc.get('opmerking')
    v['_kop'] = kop
    scores = {}
    for c in CRITERIA[:5]:
        s = v['_getoetst'][c]
        if not s[0]:
            scores[c] = {'score': None, 'bron': None, 'kracht': None, 'opmerking': s[2]}
            continue
        k = bron_kracht(s[1])
        sc = kracht_score(c, s[0], k)
        scores[c] = {'score': sc, 'engine_score': s[0], 'bron': s[1], 'kracht': k,
                     'opmerking': '' if sc == s[0] else (f"leeg: zwakke bron ({k['soort']})" if sc is None
                                                          else f"begrensd op {sc}: {k['soort']}")}
    if any(r.get('bronsoort') == 'buitenlandse opinie' for r in records) and scores['verrassend']['score']:
        scores['verrassend'].update(score=None, opmerking='leeg: dragend getal is een buitenlands opiniecijfer (zwakke bron)')
    lsc, lbron, lhits = lokaal or (None, None, None)
    if lsc:
        scores['bereik'] = {'score': lsc, 'engine_score': scores['bereik'].get('engine_score'), 'bron': lbron,
                            'kracht': {'niveau': 'eigen', 'soort': 'eigen zoekdata', 'nl': True}, 'opmerking': 'eigen zoekdata'}
    mv = marktvraag(None, lhits, clusterbronnen)
    scores['marktvraag'] = {'score': mv['score'], 'bron': None, 'kracht': None, 'opmerking': mv['opmerking'],
                            'engine_score': v['_getoetst']['marktvraag'][0]}
    fsc, fwat = fit_score(dict(v, werktitel=kop))
    scores['fit'] = {'score': fsc, 'bron': None, 'kracht': None, 'opmerking': fwat}
    kern = None
    vs = v['_getoetst']['verrassend']
    pb = bc.get('primaire_bron') if bc and oordeel in ('bevestigd door broncontrole', 'gecorrigeerd na broncontrole') else None
    if pb:
        # de broncontrole heeft de primaire bron van de kernclaim gelezen: die bepaalt nu de bronkracht van kernbron en verrassend
        kk = ({'niveau': 'primair', 'soort': f"{pb.get('soort')}, volgens broncontrole", 'nl': bron_kracht(pb)['nl']}
              if pb.get('soort') in ('studie', 'meting', 'enquete') else bron_kracht(pb))
        kern = {'bron': pb, 'kracht': kk}
        if vs[0]:
            sc = kracht_score('verrassend', vs[0], kk)
            if not any(r.get('bronsoort') == 'buitenlandse opinie' for r in records):
                scores['verrassend'].update(score=sc, bron=pb, kracht=kk, opmerking='bronkracht uit broncontrole')
    elif vs[0] and vs[1]:
        kern = {'bron': vs[1], 'kracht': bron_kracht(vs[1])}
    elif records and records[0].get('bron'):
        kern = {'bron': {'url': records[0]['bron'], 'titel': records[0].get('bronsoort')},
                'kracht': {'niveau': records[0].get('bronkracht') or 'vakpers', 'soort': records[0].get('bronsoort') or ''}}
    conc = [c for w in groep for c in (w.get('concurrentie') or []) if isinstance(c, dict) and c.get('url')]
    alle_bronnen = clusterbronnen + ([lbron] if lbron else []) + ([pb] if pb else [])
    kop_tekst = f"{kop} {schoon(v.get('invalshoek'))}"

    # (1) harde bronpoort
    b_ok, b_red = bronpoort(kop, records, oordeel, bc, kern)
    # (2) eigen, verifieerbare Nederlandse doelgroepvraag
    dgv = doelgroepvraag(kop_tekst, onderwerp, bc if bc and bc.get('kop_sha') == kop_sha(schoon_titel(v['werktitel'])[0]) else None,
                         (dgv_hits or []) + [h for h in (lhits or []) if h.get('query')])
    # (4) eigen bestuurlijk dilemma + geschiktheid artikel én lezing; niet compenseerbaar
    d_ok, d_tekst, d_herkomst = dilemma_van(v, kop, kopschrijf)
    if not dgv['ok'] and dgv_wijze == 'aannemelijk':     # geen gemeten signaal: redactionele inschatting, label 'niet gemeten'
        dgv = inschatting_doelgroepvraag(kop, onderwerp, d_tekst if d_ok else None, dgv)
    hosts = {host_van(b.get('url')) for b in alle_bronnen if b and b.get('url')}
    vr = scores['verrassend']['score']
    nl = (any(bron_kracht(b)['nl'] for b in alle_bronnen if b) or bool(NL_TEKST.search(kop_tekst)) or bool(lhits))
    inv = schoon(v.get('invalshoek'))
    artikel = (b_ok and len(hosts) >= 2 and bool(inv), ('geen houdbare kernclaim (bronpoort)' if not b_ok else 'geen eigen invalshoek'
                                                        if not inv else f'houdbare kernclaim, {len(hosts)} onafhankelijke bron(nen)'
                                                        + ('' if len(hosts) >= 2 else ' (minstens 2 nodig)')))
    lezing_tekst = schoon(v.get('lezing')) if isinstance(v.get('lezing'), str) else ''
    gegeven = bool(vr and vr >= 3) or (nl and b_ok)
    lezing = (d_ok and gegeven, (lezing_tekst or ('verrassend gegeven' if vr and vr >= 3 else 'Nederlandse casus' if gegeven else ''))
              if d_ok and gegeven else ('geen eigen dilemma voor de zaal' if not d_ok else 'geen verrassend gegeven of Nederlandse casus voor de zaal'))
    uq = scores['uniek']['score']
    kopie = bool(kern and kern['kracht']['niveau'] != 'primair' and any(norm_url(c.get('url')) == norm_url(kern['bron'].get('url')) for c in conc))
    hard = {'bronpoort': (b_ok, 'één primaire bron draagt de hele kop' if b_ok else '; '.join(b_red)),
            'doelgroepvraag': (dgv['ok'], (f"\"{dgv['vraag']}\" ({dgv['label']}: {dgv['herkomst']})" if dgv['ok'] else dgv['reden'])),
            'dilemma': (d_ok, (d_tekst if d_ok else 'geen eigen bestuurlijk dilemma') + f' [{d_herkomst}]'),
            'artikel': artikel, 'lezing': lezing}
    door = all(x[0] for x in hard.values())
    # (5) redactionele kracht na de bronpoort: concrete beslissing, verrassend maar houdbaar, Nederlands, nog niet elders te lezen
    kracht = {'beslissing': 2 if BESLUIT.search(d_tekst + ' ' + kop) else 0, 'verrassend': vr or 0, 'nederlands': 2 if nl else 0,
              'nog_niet_gelezen': 0 if kopie else (uq or 0)}
    pt = {'punten': {k: {'ok': x[0], 'reden': x[1]} for k, x in hard.items()}, 'door': door,
          'reden': '' if door else next(f'{k}: {x[1]}' for k, x in hard.items() if not x[0]),
          'gezakt_op': [k for k, x in hard.items() if not x[0]]}
    totaal = sum(GEWICHT[c] * (scores[c]['score'] or 0) for c in CRITERIA)
    return {'id': v['_id'], 'werktitel': kop, 'werktitel_engine': kop_engine if kop_engine != kop else None, 'invalshoek': schoon(v.get('invalshoek')),
            'waarom_nu': schoon(v.get('waarom_nu')), 'engine': v['_engine'], 'overlapthema': overlap_thema(v),
            'kop_tegen_bron': {'oordeel': oordeel, 'getallen': records,
                               'broncontrole': ({'oordeel': bc['oordeel'], 'primaire_bron': bc.get('primaire_bron'), 'noot': bc_noot,
                                                 'kop_dekt': bc.get('kop_dekt'), 'effectmeting': bc.get('effectmeting'),
                                                 'leveranciersclaim': bc.get('leveranciersclaim')} if bc else None)},
            'kernbron': ({'url': kern['bron'].get('url'), 'titel': kern['bron'].get('titel'), 'datum': kern['bron'].get('datum'),
                          'bronkracht': kern['kracht']['niveau'], 'bronsoort': kern['kracht']['soort']} if kern else None),
            'scores': scores, 'marktvraag': mv, 'doelgroepvraag': dgv, 'dilemma': d_tekst if d_ok else None,
            'dilemma_herkomst': d_herkomst if d_ok else None,
            'poort': pt, 'kracht': kracht, 'redactionele_kracht': sum(kracht.values()), 'totaal': round(totaal, 2),
            'concurrentie': [{k: c.get(k) for k in ('titel', 'url', 'datum', 'uitgever') if c.get(k)} for c in conc[:3]]}


def selecteer(runs, vandaag, vermijd, gsc, planner, maxi=10, mini=6, naar=None, samen=None, dgv_wijze='aannemelijk', poort='pragmatisch'):
    """Eén gezamenlijke selectiestap over alle runs: ontdubbelen binnen en over onderwerpen (per cluster één winnende variant,
    zichtbaar in SAMEN-selectie.md), harde poort vóór de rangschikking, rangschikking op redactionele kracht. Hooguit maxi per
    onderwerp; minder dan mini = tekort, nooit opvullen met gezakte voorstellen. Schrijft per run selectie.json/md + nabewerking.json.
    poort='pragmatisch' (standaard): alleen de bronpoort is hard; per cluster wint de beste variant die de bronpoort haalt (eerst wie alle
    eisen haalt). Minder dan mini die alles halen: aanvullen tot mini met de best scorende die de bronpoort halen (label 'aangevuld')."""
    if poort not in POORTEN:
        raise ValueError(f'poort moet een van {", ".join(POORTEN)} zijn')
    pragmatisch = poort == 'pragmatisch'
    runs = [Path(r) for r in runs]
    alle, meta, controles, bc_meta, kp_per_run = [], {}, {}, {}, {}
    for r in runs:
        meta[r.name] = run_meta(r)
        ks, _, _ = lees_kandidaten(r, vandaag, vermijd)
        bj, bc = lees_broncontrole(r)
        kp_per_run[r.name] = lees_koppen(r)
        bc_meta[r.name] = {'wijze': bj.get('wijze'), 'herkomst': bj.get('herkomst'), 'antwoorden': len(bc)} if bj else None
        for v in ks:
            v['_run'] = r.name
            controles[(r.name, v['_id'])] = bc.get(v['_id'])
            alle.append(v)
    buiten = [v for v in alle if AI_ACT.search(' '.join([v.get('werktitel', ''), v.get('invalshoek', ''), v.get('waarom_nu', '')]))]
    alle = [v for v in alle if v not in buiten]
    groepen = cluster(alle)
    caches = {}
    for r in runs:
        try:
            caches[r.name] = json.loads((r / 'ruw' / 'lokaal-cache.json').read_text())
        except (OSError, json.JSONDecodeError):
            caches[r.name] = {}
    live = bool(gsc and Path(gsc).is_file())
    per_run = {r.name: {'alle': [], 'gekozen': [], 'gezakt': [], 'dubbel': [], 'buiten': [v for v in buiten if v['_run'] == r.name]} for r in runs}
    clusters_uit = []
    for ci, g in enumerate(groepen, 1):
        zt = []
        for v in g:
            for z in v.get('zoektermen_nl') or []:
                if z.lower() not in [x.lower() for x in zt]:
                    zt.append(z)
        sleutel = json.dumps(zt, ensure_ascii=False)
        cache = caches[g[0]['_run']]
        if live:
            cache[sleutel] = lokaal_bereik(zt, gsc, planner, vandaag)
        lokaal = cache.get(sleutel)
        an = []
        for v in g:
            c = caches[v['_run']]
            kt = schoon_titel(v['werktitel'])[0] + ' ' + schoon(v.get('invalshoek'))
            bc = controles.get((v['_run'], v['_id']))
            if bc and bc.get('gecorrigeerde_kop'):
                kt = bc['gecorrigeerde_kop'] + ' ' + schoon(v.get('invalshoek'))
            dsl = 'doelgroepvraag|' + kt
            if live:
                c[dsl] = doelgroep_zoekvragen(kt, meta[v['_run']]['onderwerp'], gsc, planner, vandaag)
            a = analyseer(v, g, {v['_id']: bc} if bc else {}, lokaal, meta[v['_run']]['onderwerp'], c.get(dsl), dgv_wijze,
                          kp_per_run[v['_run']].get(v['_id']))
            a.update(run=v['_run'], cluster=ci)
            pragmatische_score(a)
            koppen_toepassen(a, kp_per_run[v['_run']])
            an.append(a)
            per_run[v['_run']]['alle'].append(a)
        # een gemeten doelgroepvraag gaat voor op een inschatting (aannemelijk); daarna redactionele kracht
        if pragmatisch:      # alleen de bronpoort is hard; wie alle eisen haalt gaat voor, daarna de pragmatische score
            door = sorted([a for a in an if bronpoort_ok(a)], key=lambda a: (not a['poort']['door'], a['doelgroepvraag'].get('label') != 'gemeten',
                                                                             -a['pragmatische_score'], -a['totaal'], a['run'], a['id']))
        else:
            door = sorted([a for a in an if a['poort']['door']], key=lambda a: (a['doelgroepvraag']['label'] != 'gemeten', -a['redactionele_kracht'],
                                                                               -a['totaal'], a['run'], a['id']))
        cl = {'cluster': ci, 'thema': next((v['_thema'] for v in g if v['_thema']), None),
              'overlapthema': sorted({a['overlapthema'] for a in an if a['overlapthema']}),
              'leden': [{'run': a['run'], 'id': a['id'], 'werktitel': a['werktitel'], 'door': a['poort']['door'],
                         'gezakt_op': a['poort']['gezakt_op'], 'redactionele_kracht': a['redactionele_kracht']} for a in an],
              'onderwerpen': sorted({a['run'] for a in an}), 'waarom': [w for v in g for w in v.get('_waarom', [])][:6], 'gekozen': None}
        if door:
            best = door[0]
            best['cluster_varianten'] = [{'run': a['run'], 'id': a['id'], 'werktitel': a['werktitel'],
                                          'uitkomst': 'door de poort, lagere voorrang (gemeten vraag, dan redactionele kracht)' if a['poort']['door']
                                          else 'haalt de bronpoort, lagere voorrang (pragmatische score)' if pragmatisch and bronpoort_ok(a)
                                          else 'gezakt op ' + ', '.join(a['poort']['gezakt_op'])} for a in an if a is not best]
            per_run[best['run']]['gekozen'].append(best)
            cl['gekozen'] = {'run': best['run'], 'id': best['id'], 'werktitel': best['werktitel'],
                             'redactionele_kracht': best['redactionele_kracht'], 'onderwerp': meta[best['run']]['onderwerp']}
            for a in an:
                if a is best:
                    continue
                if a['poort']['door'] or (pragmatisch and bronpoort_ok(a)):
                    per_run[a['run']]['dubbel'].append({'id': a['id'], 'werktitel': a['werktitel'], 'cluster': ci,
                                                        'samengevoegd_met': f"{meta[best['run']]['onderwerp']}: {best['werktitel']}"})
                else:
                    per_run[a['run']]['gezakt'].append(a)
        else:
            for a in an:
                per_run[a['run']]['gezakt'].append(a)
        clusters_uit.append(cl)
    for r in runs:
        if live:
            (r / 'ruw' / 'lokaal-cache.json').write_text(json.dumps(caches[r.name], ensure_ascii=False))
    uitkomst = {}
    for r in runs:
        p = per_run[r.name]
        if pragmatisch:
            volledig = sorted([a for a in p['gekozen'] if a['poort']['door']],
                              key=lambda a: (a['doelgroepvraag']['label'] != 'gemeten', -a['redactionele_kracht'], -a['totaal'], a['id']))
            aanvullers = sorted([a for a in p['gekozen'] if not a['poort']['door']],
                                key=lambda a: (-a['pragmatische_score'], a['doelgroepvraag'].get('label') != 'gemeten', -a['totaal'], a['id']))
            n_aanvul = max(0, mini - len(volledig))
            gekozen = volledig[:maxi] + aanvullers[:n_aanvul]
            reserve = volledig[maxi:] + aanvullers[n_aanvul:]
            for a in volledig:
                a['aangevuld'], a['selectielabel'] = False, 'haalt alle eisen'
            for a in aanvullers[:n_aanvul]:
                a['aangevuld'] = True
                a['selectielabel'] = 'aangevuld: haalt bronpoort en artikel, mist ' + ', '.join(a['poort']['gezakt_op'])
        else:
            gekozen = sorted(p['gekozen'], key=lambda a: (a['doelgroepvraag']['label'] != 'gemeten', -a['redactionele_kracht'], -a['totaal'], a['id']))
            reserve = gekozen[maxi:]
            gekozen = gekozen[:maxi]
        for i, a in enumerate(gekozen, 1):
            a['rang'] = i
        m = meta[r.name]
        overzicht = [{'rang': a['rang'], 'kop': a.get('kop_kort') or a['werktitel'], 'kop_bron': a['werktitel'], 'gecontroleerde_bron': gecontroleerde_bron(a),
                      'doelgroepvraag': a['doelgroepvraag']['vraag'], 'label': a['doelgroepvraag']['label'],
                      'doelgroepvraag_url': a['doelgroepvraag'].get('url'), 'selectielabel': a.get('selectielabel'),
                      'aangevuld': bool(a.get('aangevuld'))} for a in gekozen]
        res = {'schema': SELECTIE_SCHEMA, **m, 'datum': vandaag.isoformat(), 'runs_samen_ontdubbeld': [x.name for x in runs],
               'broncontrole': bc_meta[r.name], 'aantal_kandidaten': sum(1 for v in alle if v['_run'] == r.name),
               'aantal_clusters_totaal': len(groepen), 'aantal_clusters_dit_onderwerp': len({a['cluster'] for a in gekozen + p['gezakt']}
                                                                                        | {d['cluster'] for d in p['dubbel']}),
               'poort': poort, 'harde_eisen': list(HARDE_PRAGMATISCH) if pragmatisch else ['bronpoort', 'doelgroepvraag', 'dilemma', 'artikel', 'lezing'],
               'score_eisen': list(ZACHTE_EISEN) if pragmatisch else [], 'aangevuld': sum(1 for a in gekozen if a.get('aangevuld')),
               'maximum': maxi, 'gewenst_minimum': mini,
               'doelgroepvraag_wijze': dgv_wijze, 'overzicht': overzicht,
               'doelgroepvraag_labels': {l: sum(1 for o in overzicht if o['label'] == l) for l in ('gemeten', 'niet gemeten')},
               'selectie': gekozen, 'reserve': [{'id': a['id'], 'werktitel': a['werktitel'], 'redactionele_kracht': a['redactionele_kracht'],
                                                'pragmatische_score': a.get('pragmatische_score')} for a in reserve],
               'samengevoegd': p['dubbel'],
               'buiten_thema': [{'id': v['_id'], 'werktitel': schoon(v['werktitel']), 'reden': 'AI Act/regelgeving (buiten thema)'} for v in p['buiten']],
               'gezakt': [{'id': a['id'], 'werktitel': a['werktitel'], 'werktitel_engine': a['werktitel_engine'], 'cluster': a['cluster'],
                           'reden': a['poort']['reden'], 'gezakt_op': a['poort']['gezakt_op'], 'kop_tegen_bron': a['kop_tegen_bron']['oordeel'],
                           'redactionele_kracht': a['redactionele_kracht']}
                          for a in sorted(p['gezakt'], key=lambda a: (len(a['poort']['gezakt_op']), -a['redactionele_kracht'], a['id']))],
               'gezakt_per_eis': {k: sum(1 for a in p['gezakt'] if k in a['poort']['gezakt_op'])
                                  for k in ('bronpoort', 'doelgroepvraag', 'dilemma', 'artikel', 'lezing')},
               'clusters': [c for c in clusters_uit if r.name in c['onderwerpen']]}
        if len(gekozen) < mini and pragmatisch:
            res['tekort'] = mini - len(gekozen)
            res['waarschuwing'] = (f'slechts {len(gekozen)} voorstellen halen de bronpoort en hebben een artikelinvalshoek (gewenst {mini}, maximum {maxi}); '
                                   f'{res["aangevuld"]} daarvan zijn aangevuld zonder alle eisen. De bronpoort blijft hard: er wordt niet '
                                   f'verder opgevuld. Aanvullen met nieuw onderzoek: topics.zsh aanvul --runs <runs>')
        elif len(gekozen) < mini:
            res['tekort'] = mini - len(gekozen)
            res['waarschuwing'] = (f'slechts {len(gekozen)} voorstellen halen alle harde eisen (gewenst {mini}, maximum {maxi}); '
                                   f'de lijst wordt niet opgevuld met gezakte voorstellen. Aanvullen: topics.zsh aanvul --runs <runs>')
        doel = (Path(naar) / r.name) if naar else r
        doel.mkdir(parents=True, exist_ok=True)
        (doel / 'selectie.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + '\n')
        (doel / 'selectie.md').write_text(selectie_markdown(res))
        # alle kandidaten met bronkracht, kop-tegen-bron, marktvraag en poort: bewijs voor de selectie (niet voor Richard)
        (doel / 'nabewerking.json').write_text(json.dumps({'schema': SELECTIE_SCHEMA + '/kandidaten', 'onderwerp': m['onderwerp'],
                                                           'kandidaten': sorted(p['alle'], key=lambda a: a['id'])},
                                                          ensure_ascii=False, indent=1, default=str) + '\n')
        uitkomst[r.name] = res
    if len(runs) > 1 or samen:
        s = Path(samen) if samen else (Path(naar) if naar else runs[0].parent)
        s.mkdir(parents=True, exist_ok=True)
        sj = {'schema': SELECTIE_SCHEMA + '/samen', 'datum': vandaag.isoformat(), 'runs': [x.name for x in runs], 'doelgroepvraag_wijze': dgv_wijze,
              'onderwerpen': {r.name: meta[r.name]['onderwerp'] for r in runs},
              'per_onderwerp': {n: {'gekozen': len(x['selectie']), 'tekort': x.get('tekort', 0), 'gezakt_per_eis': x['gezakt_per_eis'],
                                    'doelgroepvraag_labels': x['doelgroepvraag_labels']}
                                for n, x in uitkomst.items()},
              'overlapcontrole': overlapcontrole(clusters_uit),
              'clusters': [c for c in clusters_uit if len(c['leden']) > 1 or c['gekozen']]}
        (s / 'SAMEN-selectie.json').write_text(json.dumps(sj, ensure_ascii=False, indent=1) + '\n')
        (s / 'SAMEN-selectie.md').write_text(samen_markdown(sj))
    return uitkomst


def gecontroleerde_bron(a):
    """De primaire bron waartegen de broncontrole de kop heeft gecontroleerd (alleen bij bevestigd/gecorrigeerd), anders None."""
    kb = a['kop_tegen_bron']
    if kb['oordeel'] in ('bevestigd door broncontrole', 'gecorrigeerd na broncontrole') and kb.get('broncontrole'):
        return (kb['broncontrole'].get('primaire_bron') or {}).get('url')
    return None


def overlapcontrole(clusters):
    """Per overlapthema: in hoeveel clusters komt het voor en hoeveel winnaars heeft het (moet 0 of 1 zijn)."""
    uit = {}
    for t in OVERLAP:
        cl = [c for c in clusters if t in c['overlapthema']]
        uit[t] = {'clusters': [c['cluster'] for c in cl], 'leden': [f"{x['run']}/{x['id']}" for c in cl for x in c['leden']],
                  'winnaars': [f"{c['gekozen']['run']}/{c['gekozen']['id']}" for c in cl if c['gekozen']],
                  'samengevallen': len(cl) <= 1}
    return uit


def samen_markdown(sj):
    r = ['# Gezamenlijke selectie over de onderwerpen', '',
         f"Datum: {sj['datum']}. Runs in één selectiestap: " + ', '.join(f"{v} ({k})" for k, v in sj['onderwerpen'].items()) + '.',
         'Per cluster van varianten wint hooguit één voorstel: alleen een variant die alle harde eisen haalt (bronpoort, eigen '
         'Nederlandse doelgroepvraag, eigen dilemma, artikel, lezing) kan winnen; daarna beslist de redactionele kracht.',
         DGV_UITLEG[sj.get('doelgroepvraag_wijze') or 'gemeten'], '',
         '## Per onderwerp', '']
    for k, x in sj['per_onderwerp'].items():
        r.append(f"- {sj['onderwerpen'][k]}: {x['gekozen']} gekozen" + (f", tekort {x['tekort']}" if x['tekort'] else '')
                 + '; gezakt per eis: ' + ', '.join(f'{e} {n}' for e, n in x['gezakt_per_eis'].items())
                 + '; doelgroepvraag ' + ', '.join(f'{l} {n}' for l, n in (x.get('doelgroepvraag_labels') or {}).items()))
    r += ['', '## Overlapcontrole', '']
    for t, x in sj['overlapcontrole'].items():
        r.append(f"- {t}: {len(x['leden'])} varianten in {len(x['clusters'])} cluster(s), "
                 + ('samengevallen' if x['samengevallen'] else 'NIET samengevallen') + f"; winnaar: {', '.join(x['winnaars']) or 'geen'}"
                 + (f" (varianten: {', '.join(x['leden'])})" if x['leden'] else ''))
    r += ['', '## Clusters met meer dan één variant of een winnaar', '']
    for c in sj['clusters']:
        w = c['gekozen']
        r.append(f"### Cluster {c['cluster']}" + (f" ({', '.join(c['overlapthema'])})" if c['overlapthema'] else '')
                 + f": {', '.join(sj['onderwerpen'][o] for o in c['onderwerpen'])}")
        r.append(f"Winnaar: {w['werktitel']} ({sj['onderwerpen'][w['run']]}, {w['id']}, redactionele kracht {w['redactionele_kracht']})."
                 if w else 'Geen winnaar: geen variant haalt alle harde eisen.')
        for x in c['leden']:
            if w and x['run'] == w['run'] and x['id'] == w['id']:
                continue
            r.append(f"- {x['werktitel']} ({sj['onderwerpen'][x['run']]}, {x['id']}): "
                     + ('haalt de poort, lagere voorrang (gemeten vraag, dan redactionele kracht)' if x['door'] else 'gezakt op ' + ', '.join(x['gezakt_op'])))
        r.append('')
    return '\n'.join(r)


def fmt_record(r):
    delen = [f"wie: {schoon(r.get('wie')) or 'onbekend'}", f"waar: {schoon(r.get('waar')) or 'onbekend'}",
             f"wanneer: {schoon(r.get('wanneer')) or 'onbekend'}", f"soort: {r.get('soort') or 'onbekend'}"]
    bron = f"; bron: {r['bron']} ({r.get('bronsoort') or r.get('bronkracht')})" if r.get('bron') else ''
    herkomst = 'citaat broncontrole' if r.get('citaat') else 'bronzin engine, automatisch gelezen'
    wat = f"; gemeten ({herkomst}): {schoon(r.get('citaat') or r.get('wat'))[:160].rstrip('.')}" if (r.get('citaat') or r.get('wat')) else ''
    return f"{r['getal']} ({r['status']}): " + ', '.join(delen) + wat + bron


DGV_UITLEG = {
    'aannemelijk': 'Doelgroepvraag: een gemeten signaal (url en letterlijk citaat, of eigen zoekdata) gaat voor en heeft het label '
                   '"gemeten". Zonder gemeten signaal staat er een redactionele inschatting met het label "niet gemeten". Die vraag citeert '
                   'precies deze kop en is gesteld vanuit een Nederlandse bestuurder of HR-leider.',
    'gemeten': 'Doelgroepvraag: alleen een gemeten signaal telt (url en letterlijk citaat, of eigen zoekdata), label "gemeten".'}


def cel(t):
    return schoon(str(t or '')).replace('|', '/')


def selectie_markdown(res):
    naam = {'bereik': 'Bereik', 'actualiteit': 'Actualiteit', 'marktvraag': 'Marktvraag', 'verrassend': 'Verrassend', 'uniek': 'Uniek',
            'fit': 'Fit met thema'}
    eis = {'bronpoort': 'Bronpoort', 'doelgroepvraag': 'Doelgroepvraag', 'dilemma': 'Dilemma', 'artikel': 'Artikel', 'lezing': 'Lezing'}
    bc = res.get('broncontrole')
    r = [f"# Selectie: {res['onderwerp']}", '',
         f"Doelgroep: {res['doelgroep']}. Doel: {res['doel']}. Datum: {res['datum']}.",
         f"Uit {res['aantal_kandidaten']} engine-voorstellen, in één selectiestap samen ontdubbeld met: {', '.join(res['runs_samen_ontdubbeld'])} "
         f"(per cluster de winnende variant: zie SAMEN-selectie.md).",
         ('Poort pragmatisch: hard zijn de bronpoort (dezelfde primaire bron draagt de hele kop) en de artikelinvalshoek (houdbare '
          'kernclaim, twee onafhankelijke bronnen, eigen invalshoek). Dilemma en lezing tellen als score (4 punten per gehaalde eis), de '
          'doelgroepvraag 2 punten, bovenop de redactionele kracht. Eerst de voorstellen die alles '
          f"halen; bij minder dan {res['gewenst_minimum']} aangevuld met de best scorende die de harde eisen halen, met het label 'aangevuld'. "
          f"{res['maximum']} is een maximum, geen doel." if res.get('poort') == 'pragmatisch' else
          'Harde eisen, niet compenseerbaar: dezelfde primaire bron draagt de hele kop (bronpoort), een eigen Nederlandse '
          'doelgroepvraag, een eigen bestuurlijk dilemma, en geschikt voor artikel én lezing. Daarna rangschikking op redactionele kracht '
          f"(beslissing, verrassend, Nederlands, nog niet elders te lezen). {res['maximum']} is een maximum, geen doel."),
         'Broncontrole van de koppen tegen de primaire bron: ' + (f"{bc['wijze']} ({bc['herkomst']}), {bc['antwoorden']} antwoorden."
                                                                  if bc else 'niet uitgevoerd; daardoor haalt geen kop de bronpoort.'),
         DGV_UITLEG[res.get('doelgroepvraag_wijze') or 'gemeten'], '']
    if res.get('waarschuwing'):
        r += [f"Let op: {res['waarschuwing']}.", '']
    if not res['selectie']:
        r += ['Geen voorstel haalt alle harde eisen.', '']
    else:
        r += ['## Overzicht', '', '| # | Kop | Gecontroleerde bron | Doelgroepvraag | Label | Selectie |', '|---:|---|---|---|---|---|']
        r += [f"| {o['rang']} | {cel(o['kop'])} | {o['gecontroleerde_bron'] or 'geen'} | {cel(o['doelgroepvraag']) or 'geen'} | "
              f"{o['label'] or 'niet gemeten'}{' (' + o['doelgroepvraag_url'] + ')' if o.get('doelgroepvraag_url') else ''} | "
              f"{cel(o.get('selectielabel') or 'haalt alle eisen')} |" for o in res.get('overzicht') or []]
        r.append('')
    for a in res['selectie']:
        r += [f"## {a['rang']}. {a.get('kop_kort') or a['werktitel']}", '']
        if a.get('kop_kort'):
            r += [f"Wat de bron zegt (gecontroleerde kop): {a['werktitel']}", '']
        elif a.get('kop_kort_status'):
            r += [f"Korte kop: {a['kop_kort_status']}.", '']
        if a.get('aangevuld'):
            r += [f"Label: {a['selectielabel']}.", '']
        if a.get('werktitel_engine'):
            r += [f"Kop gecorrigeerd. Engine-kop was: \"{a['werktitel_engine']}\"", '']
        r += [f"Invalshoek: {a['invalshoek']}", '', f"Waarom nu: {a['waarom_nu']}", '']
        if a['poort']['punten']['lezing']['ok']:
            r += [f"Lezing: {a['poort']['punten']['lezing']['reden']}", '']
        kb = a['kop_tegen_bron']
        r.append(f"Kop tegen bron: {kb['oordeel']}.")
        if kb.get('broncontrole') and kb['broncontrole'].get('noot'):
            r.append(f"Broncontrole: {schoon(kb['broncontrole']['noot'])}")
        r += [f"- {fmt_record(x)}" for x in kb['getallen']]
        if a['kernbron']:
            k = a['kernbron']
            r.append(f"Kernbron: [{schoon(k['titel'] or k['url'])}]({k['url']}), {k.get('datum') or 'zonder datum'}; bronkracht {k['bronkracht']} ({k['bronsoort']}).")
        dv = a['doelgroepvraag']
        if not dv.get('ok'):
            r.append(f"Doelgroepvraag: geen ({dv.get('reden') or 'niet gevonden'}).")
        elif dv.get('label') == 'niet gemeten':
            r.append(f"Doelgroepvraag (niet gemeten): {dv['vraag']} Dit is een redactionele inschatting vanuit een {dv['wie_vraagt']}; "
                     'er is geen gemeten signaal (url en citaat) bij deze kop.')
        else:
            r.append(f"Doelgroepvraag (gemeten): \"{dv['vraag']}\" ({dv['herkomst']}; {dv.get('url') or dv.get('bron') or ''}; "
                     f"{dv.get('citaat') or ''}).")
        r.append(f"Dilemma{' (' + a['dilemma_herkomst'] + ')' if a.get('dilemma_herkomst') and a['dilemma_herkomst'] != 'engine' else ''}: "
                 f"{a['dilemma'] or 'geen eigen bestuurlijk dilemma'}")
        r.append(('Eisen (bronpoort en artikel hard): ' if res.get('poort') == 'pragmatisch' else 'Harde eisen: ') + '; '.join(f"{eis[k]} {'ja' if x['ok'] else 'nee'}" for k, x in a['poort']['punten'].items()) + '.')
        r.append(f"Redactionele kracht {a['redactionele_kracht']}: " + ', '.join(f"{k.replace('_', ' ')} {x}" for k, x in a['kracht'].items())
                 + f". Totaal (alleen bij gelijke kracht) {a['totaal']}. "
                 + ' · '.join(f"{naam[c]} {a['scores'][c]['score'] if a['scores'][c]['score'] is not None else 'leeg'}" for c in CRITERIA))
        if a.get('cluster_varianten'):
            r.append('Varianten in hetzelfde cluster: ' + '; '.join(f"{x['werktitel']} ({x['run']}: {x['uitkomst']})" for x in a['cluster_varianten'][:5]))
        r.append('')
    if res['samengevoegd']:
        r += ['## Samengevoegd met een ander voorstel', ''] + [f"- {d['werktitel']}: zelfde cluster als \"{d['samengevoegd_met']}\""
                                                              for d in res['samengevoegd']] + ['']
    if res['gezakt']:
        r += ['## Gezakt op een harde eis', '',
              'Per eis: ' + ', '.join(f"{eis[k]} {n}" for k, n in res['gezakt_per_eis'].items()) + ' (een voorstel kan op meer eisen zakken).', ''] + [
            f"- \"{g['werktitel']}\"" + (f" (engine-kop: \"{g['werktitel_engine']}\")" if g.get('werktitel_engine') else '')
            + f": zakt op {', '.join(g['gezakt_op'])}. {schoon(g['reden'])}" for g in res['gezakt']] + ['']
    return '\n'.join(r)


# ---------- koppen (fix1, Richard via codex4 NO_GO 01-12): korte, prikkelende kop + het verrassende perspectief ----------
# De gecontroleerde kop is vaak een lange onderzoeksstatistiek. Een kopschrijver (engine: claude -p, zonder web; of een opgenomen
# antwoord) maakt per kandidaat die de harde eisen haalt een STELLING of VRAAG van hooguit 12 woorden en één zin invalshoek (het
# verrassende perspectief). Die gaan alleen mee als ze de bron niet verdraaien: elk getal in de korte kop of invalshoek staat in de
# gecontroleerde bronrecords of de engine-tekst, verwachtingen en opinies blijven als zodanig herkenbaar, geen hype, geen gebiedende
# wijs. Anders blijft de gecontroleerde kop staan (zichtbaar: 'korte kop afgewezen'). De lange kop blijft op de kaart als bronzin.
KOP_MAX_WOORDEN = 12
INVALSHOEK_MAX_WOORDEN = 35
# fix3 (codex3 NO_GO 02-12): de korte kop mag de meetgroep niet weglaten. Noemt de bronzin (gecontroleerde kop) een populatie na
# 'van (de)', 'bij' of 'onder' ('van de ondervraagde Britse senior leiders', 'bij managers met AI-agenten op het organisatieschema'),
# dan moet de korte kop elk inhoudswoord daarvan noemen, en bij 'ondervraagde' ook dat het om een peiling gaat.
POP_HOOFD = re.compile(r"^(?:(?:niet-)?leidinggevenden|leiders|managers|hr(?:-\w+)?|werkenden|werknemers|medewerkers|organisaties|"
                       r"bedrijven|ondernemingen|werkgevers|respondenten|deelnemers|professionals|bestuurders|directeuren|ceo'?s|"
                       r"consumenten|jongeren|studenten|magazijnen|(?:[\w]+-)?centra|nederlanders|britten|amerikanen)$", re.I)
POP_ADJ = re.compile(r'^(?:[A-Z][\w-]+|senior|junior|europese|nederlandse|britse|amerikaanse|duitse|grote|kleine|middelgrote)$')
POP_PEILING = {'ondervraagde', 'bevraagde', 'onderzochte'}
POP_VOOR = {'met', 'in', 'op', 'uit', 'zonder', 'binnen'}
POP_LIDWOORD = {'de', 'het', 'een'}
POP_STOP_WW = re.compile(r'^(?:meldt|melden|zegt|zeggen|leidde|leidt|gebruikt|gebruiken|wil|willen|ziet|zien|verwacht|verwachten|heeft|'
                         r'hebben|is|zijn|was|waren|kreeg|kregen|vindt|vinden|noemt|noemen|werkt|werken|doet|doen|kan|kunnen|daalt|'
                         r'stijgt|tegenover)$', re.I)
PEILING_KOP = re.compile(r'ondervraagd|bevraagd|respondent|enquête|peiling|\bzeg|\bmeld|\bnoem|volgens', re.I)
STEEKPROEF_BEPERKT = re.compile(r'subgroep|geen representatie|niet[- ]representatie', re.I)
STEEKPROEF_KOP = re.compile(r'ondervraagd|bevraagd|respondent|steekproef|enquête|peiling|deelnemers|onderzochte', re.I)


def populaties(bronzin):
    """[(populatie als tekst, inhoudswoorden, peiling)] die de bronzin na 'van (de)', 'bij' of 'onder' noemt (zie POP_HOOFD)."""
    t = re.findall(r"[\w’'%-]+|[:;,.?!]", bronzin or '')
    uit = []
    for i, w in enumerate(t):
        if w.lower() not in ('van', 'bij', 'onder'):
            continue
        j = i + 1
        while j < len(t) and t[j].lower() in POP_LIDWOORD:
            j += 1
        peiling = j < len(t) and t[j].lower() in POP_PEILING
        j += peiling
        start, adj = j, 0
        while j < len(t) and adj < 3 and not POP_HOOFD.match(t[j]) and POP_ADJ.match(t[j]):
            j, adj = j + 1, adj + 1
        if j >= len(t) or not POP_HOOFD.match(t[j]):
            continue
        eind = j + 1
        if eind < len(t) and t[eind].lower() in POP_VOOR:          # nadere bepaling ('met AI-agenten op het organisatieschema')
            k = eind
            while k < len(t) and k - eind < 7 and re.match(r'[\w’-]', t[k]) and not POP_STOP_WW.match(t[k]) and not re.match(r'\d', t[k]):
                k += 1
            eind = k
        woorden = [x for x in t[start:eind] if x.lower() not in POP_VOOR | POP_LIDWOORD]
        uit.append((' '.join(t[i + 1:eind]), woorden, peiling))
    return uit


def _noemt(kop_tokens, woord):
    w = woord.lower().strip("’'")
    delen = set(kop_tokens) | {d for k in kop_tokens for d in k.split('-') if d}      # 'HR' staat in 'HR-professionals'
    return any(k == w or (min(len(k), len(w)) >= 5 and (k.startswith(w) or w.startswith(k))) for k in delen)


def toets_populatie(kort, item):
    """Redenen als de korte kop de meetgroep weglaat: populatie uit de bronzin, en een beperkte steekproef uit de bronrecords."""
    red = []
    kt = [x.lower().strip("’'") for x in re.findall(r"[\w’'-]+", kort)]
    for tekst, woorden, peiling in populaties(item['kop']):
        mist = [w for w in woorden if not _noemt(kt, w)]
        if mist:
            red.append(f'populatie uit de bronzin ontbreekt: "{tekst}" (mist: {", ".join(mist)})')
        elif peiling and not PEILING_KOP.search(kort):
            red.append(f'populatie uit de bronzin ontbreekt: "{tekst}" (niet herkenbaar als peiling)')
    for r in item['bronrecords']:
        rw = kop_getallen(str(r.get('getal')) + (' procent' if '%' in str(r.get('getal')) else ''))
        if rw and rw & kop_getallen(kort) and STEEKPROEF_BEPERKT.search(str(r.get('wie') or '')) and not STEEKPROEF_KOP.search(kort):
            red.append(f"meetgroep beperkt: {r.get('getal')} geldt voor {_kort_wie(r.get('wie'))}; de korte kop noemt dat niet")
    return red


def _kort_wie(wie):
    w = schoon(str(wie or '')).rstrip('.')
    return w if len(w) <= 110 else w[:109].rsplit(' ', 1)[0] + '…'


def kop_getallen(tekst):
    return {round(w, 1) for _, w, _, _ in getallen(tekst)[1]}


def koppen_items(run):
    """Kandidaten uit nabewerking.json (na selecteer) die de harde eisen van pragmatisch halen, met hun gecontroleerde records."""
    n = json.loads((Path(run) / 'nabewerking.json').read_text())
    uit = []
    for a in n['kandidaten']:
        if not all(a['poort']['punten'][k]['ok'] for k in HARDE_PRAGMATISCH):
            continue
        uit.append({'id': a['id'], 'kop': a['werktitel'], 'kop_sha': kop_sha(a['werktitel']), 'invalshoek': a['invalshoek'],
                    'waarom_nu': a['waarom_nu'], 'dilemma': a.get('dilemma') if a.get('dilemma_herkomst') == 'engine' else None, 'lezing': a['poort']['punten']['lezing']['reden'],
                    'bronrecords': [{k: r.get(k) for k in ('getal', 'wie', 'wat', 'waar', 'wanneer', 'soort', 'citaat') if r.get(k)}
                                    for r in a['kop_tegen_bron']['getallen']]})
    return uit


def koppen_vraag(onderwerp, items):
    v = [f'KOPPEN voor onderwerpvoorstellen over "{onderwerp}" (Richard van Hooijdonk; publiek: Nederlandse bestuurders en HR-leiders).',
         'Richard wil koppen die inspireren: bijzondere invalshoek, verrassend, een vraag of spanning die de lezer herkent. Herschrijf per '
         f'voorstel de gecontroleerde kop tot een korte, prikkelende STELLING of VRAAG van hooguit {KOP_MAX_WOORDEN} woorden.',
         'Regels (hard; een kop die ze breekt wordt automatisch afgewezen):',
         '- De kop mag de bron NIET verdraaien: zelfde meetgroep, zelfde richting, zelfde status. Een getal mag erin, maar alleen een getal '
         'uit de bronrecords, en nooit afgerond naar iets anders. Is het een verwachting of opinie, laat dat zien (verwacht, zegt, meldt, '
         'denkt, volgens) of maak er een vraag van.',
         '- Noemt de gecontroleerde kop een meetgroep ("van de ondervraagde Britse senior leiders", "bij managers met AI-agenten op het '
         'organisatieschema"), dan noemt de korte kop diezelfde meetgroep, met al haar woorden; "ondervraagde" mag ook als "zegt" of '
         '"meldt". Geldt een getal volgens de bronrecords voor een subgroep of een niet-representatieve steekproef, zeg dat dan '
         '("ondervraagde", "in een peiling", "deelnemers").',
         '- Geen hype (inspirerend, baanbrekend, revolutionair, gamechanger), geen gebiedende wijs, geen lange streepjes, geen wij-vorm.',
         '- "invalshoek": één zin (hooguit 35 woorden) met het VERRASSENDE PERSPECTIEF: wat de lezer niet verwacht, of de vraag erachter. '
         'Geen nieuwe feiten of getallen buiten de bronrecords en de gegeven invalshoek.',
         '- "dilemma" (alleen als het voorstel geen dilemma heeft): de bestuurlijke afweging in één zin, "<bestuurder, HR-directeur, '
         'directie, manager> moet kiezen tussen <optie A> en <optie B>". Geen nieuwe feiten of getallen. Anders weglaten.',
         '', 'VOORSTELLEN (JSON):', json.dumps(items, ensure_ascii=False, indent=1), '',
         'UITVOER: alleen één JSON-blok tussen ```json en ```:',
         '{"koppen": [{"id": "...", "kop_sha": "<letterlijk overnemen>", "kop_kort": "...", "vorm": "stelling|vraag", "invalshoek": "...",',
         ' "dilemma": "... of weglaten"}]}']
    return '\n'.join(v) + '\n'


def toets_kop_kort(k, item):
    """(ok, redenen) voor één antwoord van de kopschrijver tegen het item (gecontroleerde kop + records)."""
    red = []
    kort, inv = schoon(k.get('kop_kort')), schoon(k.get('invalshoek'))
    if not kort:
        return False, ['geen korte kop']
    if k.get('kop_sha') != item['kop_sha']:
        red.append('antwoord hoort bij een andere kop (kop_sha)')
    n = len(kort.split())
    if n > KOP_MAX_WOORDEN:
        red.append(f'{n} woorden (max {KOP_MAX_WOORDEN})')
    vorm = 'vraag' if kort.endswith('?') else 'stelling'
    if k.get('vorm') and k['vorm'] != vorm:
        red.append(f"vorm '{k['vorm']}' klopt niet met de kop ({vorm})")
    toegestaan = kop_getallen(item['kop']) | {w for r in item['bronrecords'] for w in kop_getallen(
        str(r.get('getal')) + (' procent' if '%' in str(r.get('getal')) else ''))}
    if kop_getallen(kort) - toegestaan:
        red.append('getal niet uit de bron: ' + ', '.join('%g' % w for w in sorted(kop_getallen(kort) - toegestaan)))
    for r in item['bronrecords']:
        rw = kop_getallen(str(r.get('getal')) + (' procent' if '%' in str(r.get('getal')) else ''))
        if not rw or not rw & kop_getallen(kort):
            continue
        if r.get('soort') in ('verwachting', 'scenario') and not STATUS_KOP.search(kort):
            red.append(f"status verschuift: {r.get('getal')} is een {r['soort']}, de korte kop brengt het als feit")
        elif r.get('soort') == 'opinie' and not (OPINIE_KOP.search(kort) or kort.endswith('?')):
            red.append(f"status verschuift: {r.get('getal')} is een opinie, de korte kop brengt het als feit")
    red += toets_populatie(kort, item)
    if kort.split()[0].lower().strip('¿?,.') in GEBIEDEND:
        red.append('gebiedende wijs')
    red += [f'stijl kop: {m}' for m in stijlmeldingen(kort)]
    if not inv:
        red.append('geen invalshoek')
    else:
        if len(inv.split()) > INVALSHOEK_MAX_WOORDEN:
            red.append(f'invalshoek {len(inv.split())} woorden (max {INVALSHOEK_MAX_WOORDEN})')
        nieuw = kop_getallen(inv) - toegestaan - kop_getallen(item.get('invalshoek') or '') - kop_getallen(item.get('waarom_nu') or '')
        if nieuw:
            red.append('getal in de invalshoek niet uit de bron: ' + ', '.join('%g' % w for w in sorted(nieuw)))
        red += [f'stijl invalshoek: {m}' for m in stijlmeldingen(inv)]
    return not red, red


def toets_dilemma(k, item):
    """(ok, redenen) voor het optionele redactionele dilemma van de kopschrijver: bestuurlijke actor + echte afweging, geen nieuwe
    getallen, stijl schoon. Alleen nodig als de engine geen eigen dilemma gaf."""
    d = schoon(k.get('dilemma'))
    if not d:
        return False, ['geen dilemma geleverd']
    red = []
    if not (BESTUURLIJK.search(d) and SPANNING.search(d)):
        red.append('geen bestuurlijke actor met een echte afweging')
    if len(d.split()) > 45:
        red.append(f'{len(d.split())} woorden (max 45)')
    toegestaan = kop_getallen(item['kop']) | kop_getallen(item.get('invalshoek') or '') | kop_getallen(item.get('waarom_nu') or '')
    if kop_getallen(d) - toegestaan:
        red.append('getal niet uit de bron: ' + ', '.join('%g' % w for w in sorted(kop_getallen(d) - toegestaan)))
    red += [f'stijl dilemma: {m}' for m in stijlmeldingen(d)]
    return not red, red


def koppen(run, wijze, antwoord=None, claude_sleutel='claude3', limiet=900, vandaag=None):
    """Stap 'koppen': schrijft ruw/koppen-vraag.md en (behalve bij droog) ruw/koppen.json. Vereist een eerdere selecteer (nabewerking.json).
    wijze: claude (claude -p, opus, zonder tools) | antwoord (een opgenomen antwoord van de kopschrijver, --koppen-antwoord) | droog."""
    run = Path(run)
    ruw = run / 'ruw'
    items = koppen_items(run)
    per_id = {x['id']: x for x in items}
    vraag = koppen_vraag(run_meta(run)['onderwerp'], items)
    (ruw / 'koppen-vraag.md').write_text(vraag)
    if wijze == 'droog':
        log(run, f'koppen DROOG: {len(items)} kandidaten; vraag in {ruw / "koppen-vraag.md"}')
        return {'wijze': 'droog', 'items': len(items)}
    t0, rc = time.time(), 0
    if wijze == 'antwoord':
        tekst, herkomst = Path(antwoord).read_text(), f'opgenomen antwoord {Path(antwoord).name}'
    else:
        u = os.environ.get('USER') or ''
        env = {'HOME': str(Path.home()), 'PATH': '/opt/homebrew/bin:/usr/bin:/bin', 'USER': u, 'LOGNAME': u,
               'CLAUDE_CONFIG_DIR': str(Path.home() / '.claude-keten-bouw'),
               'CLAUDE_SECURESTORAGE_CONFIG_DIR': str(Path.home() / f'.claude-sleutel-{claude_sleutel}')}
        p = subprocess.run(['/opt/homebrew/bin/claude', '-p', vraag, '--model', 'opus', '--output-format', 'json'], env=env, cwd=ruw,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=limiet, start_new_session=True)
        rc = p.returncode
        try:
            tekst = json.loads(p.stdout).get('result', '')
        except (json.JSONDecodeError, AttributeError):
            tekst = p.stdout
        (ruw / 'koppen.txt').write_text(tekst)
        herkomst = f'claude -p (opus, {claude_sleutel})'
    kand = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', tekst, re.S) or [tekst[tekst.find('{'):tekst.rfind('}') + 1]]
    antw = None
    for k in sorted(kand, key=len, reverse=True):
        try:
            j = json.loads(k)
            if isinstance(j, dict) and isinstance(j.get('koppen'), list):
                antw = j['koppen']
                break
        except json.JSONDecodeError:
            continue
    res = {'schema': 'topicgen-koppen/0.1', 'onderwerp': run_meta(run)['onderwerp'], 'wijze': wijze, 'herkomst': herkomst, 'exit': rc,
           'duur_s': round(time.time() - t0), 'gevraagd': len(items), 'koppen': {}, 'genegeerd': []}
    if antw is None:
        res['fout'] = 'geen leesbaar JSON-antwoord'
    for k in antw or []:
        if not isinstance(k, dict) or k.get('id') not in per_id:
            res['genegeerd'].append({'antwoord': str(k)[:200], 'reden': 'onbekend id'})
            continue
        ok, red = toets_kop_kort(k, per_id[k['id']])
        res['koppen'][k['id']] = {'kop_sha': per_id[k['id']]['kop_sha'], 'kop': per_id[k['id']]['kop'], 'kop_kort': schoon(k.get('kop_kort')),
                                  'vorm': 'vraag' if schoon(k.get('kop_kort')).endswith('?') else 'stelling',
                                  'invalshoek': schoon(k.get('invalshoek')), 'ok': ok, 'afgewezen': red}
        if k.get('dilemma'):
            d_ok, d_red = toets_dilemma(k, per_id[k['id']])
            res['koppen'][k['id']].update(dilemma=schoon(k['dilemma']), dilemma_ok=d_ok, dilemma_afgewezen=d_red)
    (ruw / 'koppen.json').write_text(json.dumps(res, ensure_ascii=False, indent=1) + '\n')
    n_ok = sum(1 for x in res['koppen'].values() if x['ok'])
    log(run, f"koppen {herkomst}: exit {rc}, {len(res['koppen'])} antwoorden, {n_ok} goedgekeurd, genegeerd {len(res['genegeerd'])}")
    return {'wijze': wijze, 'items': len(items), 'antwoorden': len(res['koppen']), 'goed': n_ok, 'exit': rc, 'fout': res.get('fout')}


def lees_koppen(run):
    try:
        return json.loads((Path(run) / 'ruw' / 'koppen.json').read_text()).get('koppen') or {}
    except (OSError, json.JSONDecodeError):
        return {}


def koppen_toepassen(a, kp):
    """Zet de goedgekeurde korte kop en invalshoek op de kandidaat; de gecontroleerde kop blijft 'werktitel' (bronzin, id, vermijd)."""
    k = kp.get(a['id'])
    a['kop_kort'], a['invalshoek_bron'] = None, None
    if not k:
        a['kop_kort_status'] = 'geen korte kop gevraagd of geleverd'
    elif k.get('kop_sha') != kop_sha(a['werktitel']):
        a['kop_kort_status'] = 'korte kop hoort bij een andere kop (verouderd)'
    elif not k.get('ok'):
        a['kop_kort_status'] = 'korte kop afgewezen: ' + '; '.join(k.get('afgewezen') or [])
    else:
        a.update(kop_kort=k['kop_kort'], kop_vorm=k['vorm'], invalshoek_bron=a['invalshoek'], invalshoek=k['invalshoek'],
                 kop_kort_status='korte kop goedgekeurd (getallen en status tegen de bronrecords)')
    return a


# ---------- aanvullen (verbeter2): te weinig voorstellen door de harde eisen -> nieuw onderzochte ideeën ----------
def bouw_aanvulvraag(onderwerp, doelgroep, doel, vandaag, vermijd, meer, gezien, tekort, per_eis):
    v = bouw_vraag(onderwerp, doelgroep, doel, vandaag, vermijd, meer).replace('Zoek 12-15 onderwerpen', f'Zoek {max(8, 2 * tekort)} NIEUWE onderwerpen')
    extra = ['', f'AANVULRONDE: de vorige ronde leverde {tekort} voorstel(len) te weinig die alle harde eisen halen '
                 f"(gezakt per eis: {', '.join(f'{k} {n}' for k, n in per_eis.items())}). Elk nieuw voorstel MOET:",
             '1. een kop hebben die volledig gedragen wordt door ÉÉN primaire bron (studie, meting, enquête, of een eigen verklaring van '
             'de organisatie over haar eigen besluit): dezelfde meetgroep, dezelfde periode, meting of verwachting zoals de bron het zegt, '
             'en dezelfde uitkomst. Geen leveranciersclaim; een effect (tijdwinst, minder fouten) alleen met een onafhankelijke meting.',
             '2. een eigen, verifieerbare NEDERLANDSE doelgroepvraag hebben over precies deze kop (veld doelgroepvraag, met url en '
             'letterlijk citaat). Algemene zoektermen als "AI en leiderschap" tellen niet.',
             '3. een eigen bestuurlijk dilemma hebben (veld dilemma) en een gegeven of Nederlandse casus voor de zaal (veld lezing).',
             'Liever 4 voorstellen die dit halen dan 12 die het niet halen.', '',
             'AL ONDERZOCHT (niet opnieuw voorstellen, ook geen variant ervan):'] + [f'- {t[:160]}' for t in gezien[:120]]
    return v + '\n'.join(extra) + '\n'


def aanvul(uit, a, vandaag, vermijd, meer, tekort, per_eis, gezien):
    """Eén aanvulronde voor één run: vraag in ruw/aanvul-<k>/vraag.md, engines, broncontrole van alleen de nieuwe kandidaten.
    a.aanvul_droog: alleen de vraag en de commando's (geen aanroep)."""
    uit = Path(uit)
    m = run_meta(uit)
    k = 1 + len([x for x in (uit / 'ruw').glob('aanvul-*') if x.is_dir()])
    sub = f'aanvul-{k}'
    d = uit / 'ruw' / sub
    d.mkdir(parents=True, exist_ok=True)
    (d / 'vraag.md').write_text(bouw_aanvulvraag(m['onderwerp'], m['doelgroep'], m['doel'], vandaag, vermijd, meer, gezien, tekort, per_eis))
    engines = [e for e in a.engines.split(',') if e in ENGINES]
    if a.aanvul_droog:
        cmds = engine_cmds(d, d / 'vraag.md', a.codex, a.claude)
        log(uit, f'aanvul DROOG {sub}: tekort {tekort}; vraag in {d / "vraag.md"}; zou draaien: ' +
            ' | '.join(' '.join(c if len(c) < 120 else '<vraag>' for c in cmds[e][0]) for e in engines)
            + f'; daarna controle {a.broncontrole} op {sub}')
        return {'sub': sub, 'droog': True}
    log(uit, f'aanvul {sub}: tekort {tekort}, engines {",".join(engines)}')
    draai(uit, engines, a.codex, a.claude, a.limiet, d=d, vraag=d / 'vraag.md')
    st = controle(uit, m['onderwerp'], vandaag, vermijd, a.broncontrole, a.codex, a.controle_limiet, a.controle_max,
                  a.controle_fixture, a.controle_bin, sub=sub)
    return {'sub': sub, 'droog': False, 'controle': st}


def aanvul_rondes(runs, vandaag, vermijd, meer, a):
    """Selecteer samen; vul runs met een tekort aan met nieuw onderzochte ideeën; herhaal tot a.aanvullen rondes of geen tekort."""
    rc = selecteer_en_log(runs, vandaag, vermijd, a)
    for ronde in range(1, a.aanvullen + 1):
        uitk = {n: json.loads(((Path(a.naar) / n) if a.naar else next(r for r in runs if r.name == n)).joinpath('selectie.json').read_text())
                for n in [r.name for r in runs]}
        kort = [r for r in runs if uitk[r.name].get('tekort')]
        if not kort:
            break
        gezien = [schoon(v['werktitel']) for r in runs for v in lees_kandidaten(r, vandaag, vermijd)[0]]
        for r in kort:
            st = aanvul(r, a, vandaag, vermijd, meer, uitk[r.name]['tekort'], uitk[r.name]['gezakt_per_eis'], gezien)
            print(f"{r.name}: aanvulronde {ronde}: {json.dumps(st, ensure_ascii=False)}")
        if a.aanvul_droog:
            break
        rc = selecteer_en_log(runs, vandaag, vermijd, a)
    return rc


# ---------- main ----------
def main(argv=None):
    ap = argparse.ArgumentParser(description='Topic-generator prototype')
    ap.add_argument('stap', choices=['vraag', 'draai', 'controle', 'samenvoegen', 'selecteer', 'koppen', 'aanvul', 'alles'])
    ap.add_argument('onderwerp', nargs='?')
    ap.add_argument('--doelgroep')
    ap.add_argument('--doel')
    ap.add_argument('--uit', help='runmap (verplicht behalve bij selecteer --runs)')
    ap.add_argument('--engines', default='opus,codex,gemini')
    ap.add_argument('--vandaag', help='JJJJ-MM-DD (standaard: systeemdatum)')
    ap.add_argument('--vermijd', default=str(AFGEKEURD))
    ap.add_argument('--meer-zoals-dit', default=str(MEER_ZOALS_DIT))
    ap.add_argument('--gsc', default=str(GSC))
    ap.add_argument('--planner', default=str(PLANNER))
    ap.add_argument('--codex', default='codex2')
    ap.add_argument('--claude', default='claude3')
    ap.add_argument('--limiet', type=int, default=2400, help='tijdslimiet per engine in seconden')
    ap.add_argument('--aantal', type=int, default=15)
    ap.add_argument('--broncontrole', choices=['codex', 'gemini', 'droog', 'uit'], default='codex',
                    help='controle van de koppen tegen de primaire bron: codex2 (--search, read-only), Gemini-API met grounding, '
                         'droog (alleen de vraag en het commando, geen aanroep) of uit')
    ap.add_argument('--controle-fixture', help='opgenomen antwoorden (json per runmap) in plaats van een engine-aanroep')
    ap.add_argument('--controle-max', type=int, default=40, help='hooguit zoveel koppen per onderwerp controleren (verbeter2: alle)')
    ap.add_argument('--controle-limiet', type=int, default=1800, help='tijdslimiet broncontrole in seconden')
    ap.add_argument('--controle-bin', help='ander programma dan /opt/homebrew/bin/codex (alleen voor proeven)')
    ap.add_argument('--sub', help='controle: alleen de kandidaten van één aanvulronde (ruw/<sub>, bv. aanvul-1)')
    ap.add_argument('--runs', help='selecteer: komma-gescheiden runmappen die samen worden ontdubbeld')
    ap.add_argument('--over', help='alles/selecteer: andere bestaande runmappen om over onderwerpen heen mee te ontdubbelen')
    ap.add_argument('--selectie-max', type=int, default=10)
    ap.add_argument('--selectie-min', type=int, default=6)
    ap.add_argument('--naar', help='selecteer: schrijf selectie.json/md in <naar>/<runnaam> in plaats van in de runmap')
    ap.add_argument('--samen', help='map voor SAMEN-selectie.json/md (standaard: --naar of de bovenliggende map van de runs)')
    ap.add_argument('--alleen', action='store_true', help='alles: niet samen selecteren met de andere runs in dezelfde map')
    ap.add_argument('--aanvullen', type=int, default=0, help='alles/aanvul: hooguit zoveel aanvulrondes bij een tekort (aanvul: standaard 1)')
    ap.add_argument('--aanvul-droog', action='store_true', help='aanvul: alleen de aanvulvraag en de commando\'s, geen engine-aanroep')
    ap.add_argument('--koppen', choices=['claude', 'antwoord', 'droog', 'uit'], default='claude',
                    help='fix1: korte kop + invalshoek door de kopschrijver (claude -p), een opgenomen antwoord (--koppen-antwoord), '
                         'droog (alleen ruw/koppen-vraag.md) of uit; daarna wordt opnieuw geselecteerd')
    ap.add_argument('--koppen-antwoord', help='koppen: bestand met het opgenomen antwoord van de kopschrijver')
    ap.add_argument('--doelgroepvraag', choices=DGV_WIJZEN, default='aannemelijk',
                    help='aannemelijk (standaard): zonder gemeten signaal telt een redactionele inschatting met label "niet gemeten"; '
                         'gemeten: alleen url + citaat of eigen zoekdata (vanaf 07-12 met de SEO-weekcijfers)')
    ap.add_argument('--poort', choices=POORTEN, default='pragmatisch',
                    help='pragmatisch (standaard): alleen de bronpoort is hard; doelgroepvraag, dilemma, artikel en lezing zijn een score, '
                         'en bij minder dan --selectie-min vult de selectie aan met de best scorende die de bronpoort halen (label '
                         '"aangevuld"). streng: alle vijf eisen hard, nooit opvullen (verbeter2)')
    a = ap.parse_args(argv)
    vandaag = datum(a.vandaag) if a.vandaag else dt.date.today()
    vermijd, meer = lees_jsonl(a.vermijd), lees_jsonl(a.meer_zoals_dit)
    if a.stap in ('controle', 'selecteer', 'koppen', 'aanvul'):
        runs = [Path(x) for x in (a.runs.split(',') if a.runs else [a.uit] if a.uit else [])] + \
               [Path(x) for x in (a.over.split(',') if a.over else [])]
        if not runs:
            print('geef --uit of --runs', file=sys.stderr)
            return 2
        if a.stap == 'controle':
            rc = 0
            for r in runs[:1] if not a.runs else runs:
                st = controle(r, a.onderwerp or run_meta(r)['onderwerp'], vandaag, vermijd or [], a.broncontrole, a.codex,
                              a.controle_limiet, a.controle_max, a.controle_fixture, a.controle_bin, a.sub)
                print(f'{r.name}: {json.dumps(st, ensure_ascii=False)}')
                rc |= int(bool(st.get('fout')) or (st.get('exit') not in (None, 0)))
            return rc
        if a.stap == 'koppen':
            return koppen_en_selecteer(runs, vandaag, vermijd or [], a)
        if a.stap == 'aanvul':
            a.aanvullen = a.aanvullen or 1
            return aanvul_rondes(runs, vandaag, vermijd or [], meer or [], a)
        return selecteer_en_log(runs, vandaag, vermijd or [], a)
    if not a.uit or not a.onderwerp:
        print('geef een onderwerp en --uit', file=sys.stderr)
        return 2
    if not a.doelgroep or not a.doel:
        print(VERDUIDELIJKING)
        if sys.stdin.isatty():
            antw = input('> ').strip()
            delen = [x.strip() for x in antw.split(';', 1)]
            a.doelgroep = a.doelgroep or delen[0]
            a.doel = a.doel or (delen[1] if len(delen) > 1 else 'artikel')
        else:
            return 3
    uit = Path(a.uit)
    uit.mkdir(parents=True, exist_ok=True)
    engines = [e for e in a.engines.split(',') if e in ENGINES]
    if a.stap in ('vraag', 'alles'):
        log(uit, f'vraag: "{a.onderwerp}"; vermijd {a.vermijd}: ' + ('ontbreekt' if vermijd is None else f'{len(vermijd)} regels')
            + f'; meer-zoals-dit: ' + ('ontbreekt' if meer is None else f'{len(meer)} regels'))
        (uit / 'vraag.md').write_text(bouw_vraag(a.onderwerp, a.doelgroep, a.doel, vandaag, vermijd or [], meer or []))
        (uit / 'meta.json').write_text(json.dumps({'onderwerp': a.onderwerp, 'doelgroep': a.doelgroep, 'doel': a.doel}, ensure_ascii=False) + '\n')
    if a.stap in ('draai', 'alles'):
        draai(uit, engines, a.codex, a.claude, a.limiet)
    if a.stap == 'alles':
        controle(uit, a.onderwerp, vandaag, vermijd or [], a.broncontrole, a.codex, a.controle_limiet, a.controle_max,
                 a.controle_fixture, a.controle_bin)
    if a.stap in ('samenvoegen', 'alles'):
        res = samenvoegen(uit, a.onderwerp, a.doelgroep, a.doel, vandaag, vermijd or [], meer or [], a.gsc, a.planner, a.aantal)
        st = stijlmeldingen((uit / 'voorstellen.md').read_text())
        log(uit, f"samengevoegd: {res['aantal_kandidaten']} kandidaten, {res['aantal_clusters']} clusters, "
                 f"{len(res['voorstellen'])} voorstellen; stijlmeldingen: {len(st)}")
        for s in st:
            log(uit, f'STIJL {s}')
        if not res['voorstellen']:
            return 1
    if a.stap == 'alles':
        # verbeter2: één gezamenlijke selectiestap; standaard met alle andere runs in dezelfde map (tenzij --alleen of --over)
        over = [Path(x) for x in a.over.split(',')] if a.over else [] if a.alleen else sorted(
            d for d in uit.parent.iterdir() if d.resolve() != uit.resolve() and (d / 'ruw').is_dir() and (d / 'meta.json').is_file())
        if over:
            log(uit, 'samen selecteren met: ' + ', '.join(d.name for d in over))
        rc = aanvul_rondes([uit] + over, vandaag, vermijd or [], meer or [], a)
        if a.koppen in ('claude', 'droog'):     # fix1: korte koppen voor deze run, daarna opnieuw selecteren
            st = koppen(uit, a.koppen, None, a.claude)
            log(uit, f'koppen: {json.dumps(st, ensure_ascii=False)}')
            selecteer_en_log([uit] + over, vandaag, vermijd or [], a)
        return rc
    return 0


def koppen_en_selecteer(runs, vandaag, vermijd, a):
    """fix1: selecteer (voor nabewerking.json), kopschrijver per run, daarna opnieuw selecteer met de goedgekeurde korte koppen."""
    selecteer_en_log(runs, vandaag, vermijd, a)
    if a.koppen == 'uit':
        return 0
    rc = 0
    for r in runs:
        st = koppen(r, a.koppen, a.koppen_antwoord, a.claude)
        print(f'{r.name}: koppen {json.dumps(st, ensure_ascii=False)}')
        rc |= int(bool(st.get('fout')) or st.get('exit') not in (None, 0))
    selecteer_en_log(runs, vandaag, vermijd, a)
    return rc


def selecteer_en_log(runs, vandaag, vermijd, a):
    uitk = selecteer(runs, vandaag, vermijd, a.gsc, a.planner, a.selectie_max, a.selectie_min, a.naar, a.samen, a.doelgroepvraag, a.poort)
    rc = 0
    for naam, res in uitk.items():
        doel = (Path(a.naar) / naam) if a.naar else next(r for r in runs if r.name == naam)
        st = stijlmeldingen((doel / 'selectie.md').read_text())
        logmap = next(r for r in runs if r.name == naam) if not a.naar else doel
        log(logmap, f"selectie: {res['aantal_kandidaten']} kandidaten, {len(res['selectie'])} gekozen, {len(res['gezakt'])} gezakt, "
                    f"{len(res['samengevoegd'])} samengevoegd, poort {res['poort']}, {res['aangevuld']} aangevuld; doelgroepvraag {res['doelgroepvraag_wijze']} "
                    f"({', '.join(f'{l} {n}' for l, n in res['doelgroepvraag_labels'].items())}); stijlmeldingen: {len(st)}" + (f"; {res['waarschuwing']}" if res.get('waarschuwing') else ''))
        for s in st:
            log(logmap, f'STIJL {s}')
    return rc     # een tekort is een uitkomst (zie waarschuwing en SAMEN-selectie.md), geen fout


if __name__ == '__main__':
    sys.exit(main())
