#!/usr/bin/env python3
"""Zelfstandige aanroepproef; eigen tijdelijke fixtures, geen accounts/netwerk."""
import argparse
import importlib.util
import json
import multiprocessing
import subprocess
import sys
import tempfile
from pathlib import Path


def proef(pakket):
    spec = importlib.util.spec_from_file_location('starter', pakket / 'artikelstudio_ax42_start.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    with tempfile.TemporaryDirectory(prefix='claude-terugval-') as tmp:
        t = Path(tmp)
        print(f'fixture: eigen ({t})')
        m.DATA = t
        for naam in ('claude3', 'claude4'):
            (t / naam).write_text('fixture-pad-geen-sleutel')
        cred = {naam: t / naam for naam in ('claude3', 'claude4')}
        calls, meldingen, logs = [], [], []
        m.zeg = logs.append
        m.telegram = lambda cfg, tg, bericht: (meldingen.append(bericht) is None, 'fixture')
        fake = t / 'fake.py'
        fake.write_text('import sys\nprint(sys.argv[1])\n')
        responses = {}
        def engine(pad):
            calls.append(pad.name)
            # Echt subproces, uitsluitend nep-uitvoer en een credentialPAD aan de adapter.
            r = subprocess.run([sys.executable, str(fake), json.dumps(responses[pad.name])], capture_output=True, text=True, check=True)
            return json.loads(r.stdout)
        def run(a, b=None, now=100):
            responses.update(claude3=a, claude4=b or {'ok': True, 'text': 'stem4'})
            calls.clear()
            return m.claude_stem(engine, cred, {}, {}, nu=now)
        for tekst in ("You've hit your weekly limit", 'usage limit', 'rate limit', 'limit reached', '429'):
            r = run({'ok': False, 'error': tekst, 'reset_at': 200})
            assert r['account'] == 'claude4' and calls == ['claude3', 'claude4']
        assert len(meldingen) == 1, meldingen
        assert meldingen[0].startswith('studio: claude3 limiet tot ')
        for tekst in ('Not logged in', 'invalid', '401', 'invalid usage limit 429'):
            try:
                run({'ok': False, 'error': tekst})
            except m.ClaudeFout:
                pass
            else:
                raise AssertionError('inlogfout moet zichtbaar falen')
            assert calls == ['claude3']
        for _ in range(3):
            r = run({'ok': False, 'status': 429, 'reset_at': 200}, {'ok': False, 'status': 429, 'reset_at': 300})
            assert r == {'account': None, 'text': '', 'beschikbaar': False}
        assert len(meldingen) == 2, meldingen
        assert meldingen[-1].startswith('studio: geen Claude-stem tot ')
        run({'ok': False, 'status': 429, 'reset_at': 400}, now=201)
        assert len(meldingen) == 3
        assert run({'ok': True, 'text': 'stem3'})['account'] == 'claude3'
        assert calls == ['claude3']
        assert any('stem=claude4' in x for x in logs)
        assert any('stem=geen' in x for x in logs)
        assert 'LoadCredential=claude4:/etc/claude/claude4.env' in (pakket / 'artikelstudio-8830.service').read_text()
        # Ook na opnieuw laden: de staat op schijf voorkomt herhaling.
        spec.loader.exec_module(m)
        m.DATA = t
        m.zeg = logs.append
        m.telegram = lambda cfg, tg, bericht: (meldingen.append(bericht) is None, 'fixture')
        run({'ok': False, 'status': 429, 'reset_at': 400}, now=202)
        assert len(meldingen) == 3
        # Losse processen concurreren op hetzelfde statusbestand.
        ctx = multiprocessing.get_context('fork')
        q = ctx.Queue()
        m.telegram = lambda cfg, tg, bericht: (q.put(bericht) is None, 'fixture')
        jobs = [ctx.Process(target=m.claude_limietmelding, args=('claude3', {'reset_at': 600}, {}, {}, 401)) for _ in range(8)]
        for job in jobs:
            job.start()
        for job in jobs:
            job.join(10)
            assert not job.is_alive() and job.exitcode == 0
        assert q.get(timeout=2).startswith('studio: claude3 limiet tot ')
        import queue
        try:
            q.get(timeout=0.1)
        except queue.Empty:
            pass
        else:
            raise AssertionError('dubbele melding bij parallelle processen')
        q.close()
        q.join_thread()
        # Elke andere enginefout blijft een fout, inclusief claude4-login.
        for first, second, expected in [
            ({'ok': False, 'error': 'network'}, None, ['claude3']),
            ({'ok': False, 'status': 429}, {'ok': False, 'status': 401}, ['claude3', 'claude4'])]:
            try:
                run(first, second)
            except m.ClaudeFout:
                pass
            else:
                raise AssertionError('enginefout verborgen')
            assert calls == expected
        unit = (pakket / 'artikelstudio-8830.service').read_text()
        basisunit = (Path(__file__).parent / 'claude-basis' / 'artikelstudio-8830.service').read_text()
        assert unit.replace('LoadCredential=claude4:/etc/claude/claude4.env\n', '') == basisunit
        instspec = importlib.util.spec_from_file_location('installatie', pakket / 'installeer-ax42-8830.py')
        inst = importlib.util.module_from_spec(instspec)
        instspec.loader.exec_module(inst)
        assert str(inst.CREDS['claude4']) == '/etc/claude/claude4.env'
        inst.pakket()  # alleen bestanden lezen; nooit installeer/main aanroepen
        import os
        oud = os.environ.get('CREDENTIALS_DIRECTORY')
        os.environ['CREDENTIALS_DIRECTORY'] = str(t)
        try:
            for naam in ('claude3', 'claude4'):
                (t / naam).write_text('CLAUDE_CODE_OAUTH_TOKEN=synthetisch-niet-echt')
            (t / 'gemini').write_text('synthetisch')
            (t / 'telegram').write_text('TELEGRAM_BOT_TOKEN=123456:abcdefghijklmnopqrstuv\nTELEGRAM_CHAT_ID=123456')
            c = m.controleer_credentials()
            assert c['claude4'] == t / 'claude4'
            assert 'ARTIKELSTUDIO_CLAUDE4_CRED' in (pakket / 'artikelstudio_ax42_start.py').read_text()
        finally:
            if oud is None:
                del os.environ['CREDENTIALS_DIRECTORY']
            else:
                os.environ['CREDENTIALS_DIRECTORY'] = oud
        print('OK pakketmanifest, hardening byte-gelijk, claude4 credentialpad en installatiecontract')
        print('OK herladen, 8 parallelle processen, overige fouten en claude4-auth')
        print('OK limietvarianten, maximaal één terugval, auth stopt, deduplicatie, nieuw venster, beide op limiet, accountlog, unit')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pakket', type=Path, default=Path(__file__).resolve().parents[1])
    a = ap.parse_args()
    print('PROEF claude-terugval', flush=True)
    try:
        proef(a.pakket)
    except Exception:
        import traceback
        traceback.print_exc()
        print('exitcode: 1', flush=True)
        return 1
    print('exitcode: 0', flush=True)
    return 0

if __name__ == '__main__':
    sys.exit(main())
