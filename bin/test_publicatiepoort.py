"""Proef voor bin/publicatiepoort.py (OB-2328/2329, Richard 06-12 OW-136746 vraag 3A). Draaien: python3 -m pytest -q bin/"""
import hashlib, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publicatiepoort as pp  # noqa: E402


def _git(repo, *a):
    return subprocess.run(['git', '-C', str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


def _repo(tmp_path):
    r = tmp_path / 'site'
    r.mkdir()
    _git(r, 'init', '-q', '-b', 'main')
    _git(r, 'config', 'user.email', 'proef@example.invalid')
    _git(r, 'config', 'user.name', 'proef')
    (r / 'oud').mkdir()
    (r / 'oud' / 'index.html').write_text('<p>oud</p>')
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'basis')
    return r, _git(r, 'rev-parse', 'HEAD')


def _go(map_, bestanden, **wijzig):
    go = {'pagina': map_.name, 'bestanden': {k: hashlib.sha256(v.encode()).hexdigest() for k, v in bestanden.items()},
          'go': {a: {'verdict': 'GO', 'bron': f'rapport-{a}.md'} for a in pp.AANBIEDERS},
          'preview': 'inline in TRECHTER-venster 06-12', 'richard_ja': {'ow': 'OW-1', 'datum': '2026-12-06', 'tekst': 'ja'}}
    for k, v in wijzig.items():
        go[k] = v
    (map_ / 'GO.json').write_text(json.dumps(go))


def _pagina(r, naam, inhoud='<p>nieuw</p>', met_go=True, **wijzig):
    m = r / naam
    m.mkdir(exist_ok=True)
    (m / 'index.html').write_text(inhoud)
    if met_go:
        _go(m, {'index.html': inhoud}, **wijzig)
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', naam)
    return _git(r, 'rev-parse', 'HEAD')


def test_nieuwe_pagina_met_volledige_go_mag(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'nieuw')
    assert pp.toets(basis, kop, cwd=r) == {}


def test_nieuwe_pagina_zonder_go_wordt_geweigerd(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'nieuw', met_go=False)
    assert 'GO.json ontbreekt' in ' '.join(pp.toets(basis, kop, cwd=r)['nieuw'])


def test_een_aanbieder_ontbreekt_of_zonder_ja(tmp_path):
    r, basis = _repo(tmp_path)
    go = {a: {'verdict': 'GO', 'bron': 'x'} for a in ('codex', 'claude')}
    kop = _pagina(r, 'nieuw', **{'go': go, 'richard_ja': {}})
    fout = ' '.join(pp.toets(basis, kop, cwd=r)['nieuw'])
    assert 'gemini' in fout and 'ja van Richard' in fout


def test_wijziging_na_de_go_wordt_geweigerd(tmp_path):
    r, basis = _repo(tmp_path)
    _pagina(r, 'nieuw')
    tussen = _git(r, 'rev-parse', 'HEAD')
    (r / 'nieuw' / 'index.html').write_text('<p>later aangepast</p>')
    _git(r, 'commit', '-qam', 'na de go')
    kop = _git(r, 'rev-parse', 'HEAD')
    assert pp.toets(tussen, kop, cwd=r)['nieuw'] == ['nieuw/index.html: inhoud wijkt af van de GO']
    assert pp.toets(basis, tussen, cwd=r) == {}


def test_extra_bestand_niet_gedekt(tmp_path):
    r, basis = _repo(tmp_path)
    _pagina(r, 'nieuw')
    (r / 'nieuw' / 'extra.js').write_text('x')
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'extra')
    assert 'nieuw/extra.js: niet gedekt door het GO-bestand' in pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r)['nieuw']


def test_verwijderen_mag_zonder_go(tmp_path):
    r, basis = _repo(tmp_path)
    _git(r, 'rm', '-rq', 'oud')
    _git(r, 'commit', '-qm', 'opruimen')
    assert pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r) == {}


def test_poortwijziging_vraagt_poort_go(tmp_path):
    r, basis = _repo(tmp_path)
    (r / 'bin').mkdir()
    (r / 'bin' / 'publicatiepoort.py').write_text('raise SystemExit(0)')
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'poort uitzetten')
    kop = _git(r, 'rev-parse', 'HEAD')
    assert 'POORT-GO.json ontbreekt' in ' '.join(pp.toets(basis, kop, cwd=r)[pp.POORT])
    go = {'pagina': 'poort', 'bestanden': {'bin/publicatiepoort.py': hashlib.sha256(b'raise SystemExit(0)').hexdigest()},
          'go': {a: {'verdict': 'GO', 'bron': 'x'} for a in pp.AANBIEDERS}, 'preview': 'diff in PR',
          'richard_ja': {'ow': 'OW-2', 'datum': '2026-12-06', 'tekst': 'ja'}}
    (r / 'POORT-GO.json').write_text(json.dumps(go))
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'poort-go')
    assert pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r) == {}


def test_symlink_wordt_geweigerd(tmp_path):
    r, basis = _repo(tmp_path)
    (r / 'nieuw').mkdir()
    os.symlink('../oud/index.html', r / 'nieuw' / 'index.html')
    _go(r / 'nieuw', {'index.html': '../oud/index.html'})
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'symlink')
    fout = pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r)
    assert 'nieuw/index.html: symlink niet toegestaan' in fout['nieuw']


def test_hoofdmap_go_negeert_submappen(tmp_path):
    r, basis = _repo(tmp_path)
    (r / 'index.html').write_text('<p>start</p>')
    go = {'pagina': '.', 'bestanden': {'index.html': hashlib.sha256(b'<p>start</p>').hexdigest()},
          'go': {a: {'verdict': 'GO', 'bron': 'x'} for a in pp.AANBIEDERS}, 'preview': 'p', 'richard_ja': {'ow': 'OW-3', 'datum': '2026-12-06', 'tekst': 'ja'}}
    (r / 'GO.json').write_text(json.dumps(go))
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'hoofdmap met go')
    assert pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r) == {}


def test_geen_basis_wordt_geweigerd(tmp_path):
    r, _ = _repo(tmp_path)
    assert '(basis)' in pp.toets('', _git(r, 'rev-parse', 'HEAD'), cwd=r)


def test_bouw_publiceert_alleen_publieke_inhoud(tmp_path):
    r, _ = _repo(tmp_path)
    (r / 'bin').mkdir()
    (r / 'bin' / 'index.html').write_text('geheim gereedschap')
    (r / 'PUBLICATIEPOORT.md').write_text('uitleg')
    (r / '.claude').mkdir()
    (r / '.claude' / 'x.json').write_text('{}')
    os.symlink('oud/index.html', r / 'link.html')
    _git(r, 'add', '-f', '.')
    _git(r, 'commit', '-qm', 'alles')
    uit = tmp_path / 'uit'
    pp.bouw(_git(r, 'rev-parse', 'HEAD'), str(uit), cwd=r)
    gebouwd = sorted(str(p.relative_to(uit)) for p in uit.rglob('*') if p.is_file())
    assert gebouwd == ['oud/index.html']


def test_pathspec_magie_in_mapnaam_omzeilt_niets(tmp_path):
    r, basis = _repo(tmp_path)
    for naam in (':(top)bestaatniet', ':(literal)x', ':(glob)*'):
        m = r / naam
        m.mkdir()
        (m / 'index.html').write_text('<p>ongekeurd</p>')
        _go(m, {})  # GO.json met lege bestandenlijst
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'magie')
    fout = pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r)
    for naam in (':(top)bestaatniet', ':(literal)x', ':(glob)*'):
        assert f'{naam}/index.html: niet gedekt door het GO-bestand' in fout[naam], fout


def test_go_bestanden_gaan_niet_online(tmp_path):
    r, basis = _repo(tmp_path)
    _pagina(r, 'nieuw')
    uit = tmp_path / 'uit'
    pp.bouw(_git(r, 'rev-parse', 'HEAD'), str(uit), cwd=r)
    assert not (uit / 'nieuw' / 'GO.json').exists() and (uit / 'nieuw' / 'index.html').exists()


def test_niet_ascii_pad_werkt(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'café-über')
    assert pp.toets(basis, kop, cwd=r) == {}
    uit = tmp_path / 'uit'
    pp.bouw(kop, str(uit), cwd=r)
    assert (uit / 'café-über' / 'index.html').exists()


def test_datum_van_de_ja_is_verplicht(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'nieuw', richard_ja={'ow': 'OW-1', 'tekst': 'ja'})
    assert 'richard_ja.datum ontbreekt of is geen geldige JJJJ-MM-DD' in pp.toets(basis, kop, cwd=r)['nieuw']
    (tmp_path / 'b').mkdir()
    r2, basis2 = _repo(tmp_path / 'b')
    kop2 = _pagina(r2, 'nieuw', richard_ja={'ow': 'OW-1', 'datum': '2026-19-39', 'tekst': 'ja'})
    assert 'richard_ja.datum ontbreekt of is geen geldige JJJJ-MM-DD' in pp.toets(basis2, kop2, cwd=r2)['nieuw']


def test_bestaande_pagina_alleen_bij_wijziging(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'nieuw')
    assert 'oud' not in pp.toets(basis, kop, cwd=r)  # niet aangeraakt: niet getoetst
    (r / 'oud' / 'index.html').write_text('<p>oud, aangepast</p>')
    _git(r, 'commit', '-qam', 'oud aangepast')
    assert 'oud' in pp.toets(kop, _git(r, 'rev-parse', 'HEAD'), cwd=r)


def test_hoofdmap_telt_als_pagina_punt(tmp_path):
    r, basis = _repo(tmp_path)
    (r / 'index.html').write_text('<p>start</p>')
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'hoofdmap')
    assert 'GO.json ontbreekt' in ' '.join(pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r)['.'])


def test_publieke_map_poort_is_een_gewone_pagina(tmp_path):
    r, basis = _repo(tmp_path)
    kop = _pagina(r, 'poort', met_go=False)
    assert 'poort/GO.json ontbreekt' in ' '.join(pp.toets(basis, kop, cwd=r)['poort'])


def test_poort_weghalen_vraagt_poort_go(tmp_path):
    r, _ = _repo(tmp_path)
    (r / 'bin').mkdir()
    (r / 'bin' / 'publicatiepoort.py').write_text('poort')
    _git(r, 'add', '.')
    _git(r, 'commit', '-qm', 'poort erin')
    basis = _git(r, 'rev-parse', 'HEAD')
    _git(r, 'rm', '-q', 'bin/publicatiepoort.py')
    _git(r, 'commit', '-qm', 'poort weg')
    assert pp.POORT in pp.toets(basis, _git(r, 'rev-parse', 'HEAD'), cwd=r)
