# -*- coding: utf-8 -*-
"""Onvertrouwde inhoud en geheimen (ontwerp v4 §14.10, P2-06).

- `veilige_url`: alleen http/https; al het andere (javascript:, data:, vbscript:, relatief) wordt None.
- `zonder_geheimen`: filtert Authorization-koppen, bearer-tokens, sleutels, wachtwoorden en bonnetjes-id's uit tekst
  vóór opslag en vóór weergave (foutredenen, kaarten, API-antwoorden).
"""
import re

_URL = re.compile(r'^https?://[^\s<>"\'`]+$', re.I)

_GEHEIM = [
    re.compile(r'(?i)\b(authorization|proxy-authorization|cookie|set-cookie|cf-access-jwt-assertion|x-api-key)\s*[:=]\s*[^\n,;]+'),
    re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{6,}'),
    re.compile(r'(?i)\b(api[_-]?key|apikey|token|access[_-]?token|refresh[_-]?token|secret|client[_-]?secret|password|passwd|'
               r'wachtwoord|sleutel|private[_-]?key|bonnetje[_-]?id)\s*[:=]\s*["\']?[^\s"\',;]+'),
    re.compile(r'\bsk-[A-Za-z0-9_-]{8,}'),
    re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'),
    re.compile(r'\bgh[pousr]_[A-Za-z0-9]{20,}\b'),
    re.compile(r'\bxox[abpr]-[A-Za-z0-9-]{10,}\b'),
    re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b'),     # JWT
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)', re.S),
]


def veilige_url(url):
    if not isinstance(url, str):
        return None
    u = url.strip()
    return u if _URL.match(u) else None


def zonder_geheimen(tekst):
    if tekst is None:
        return None
    t = str(tekst)
    for p in _GEHEIM:
        t = p.sub('[gefilterd]', t)
    return t


def schoon_links(links):
    """Lijst {'tekst','url'}: onveilige URL's vallen weg (de tekst blijft als gewone tekst bewaard)."""
    uit = []
    for l in links or []:
        if not isinstance(l, dict):
            continue
        u = veilige_url(l.get('url'))
        if u:
            uit.append({'tekst': str(l.get('tekst') or ''), 'url': u})
    return uit


def schoon_blokken(blokken):
    uit = []
    for b in blokken or []:
        if not isinstance(b, dict):
            continue
        b2 = dict(b, tekst=str(b.get('tekst') or ''))
        if 'links' in b2:
            b2['links'] = schoon_links(b2['links'])
        uit.append(b2)
    return uit
