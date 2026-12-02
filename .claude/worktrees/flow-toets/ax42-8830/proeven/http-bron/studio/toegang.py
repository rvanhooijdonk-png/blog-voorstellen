# -*- coding: utf-8 -*-
"""Toegang (ontwerp v3 §5 en §13.2).

- Origin + sessiegebonden CSRF-token verplicht op álle statuswijzigende methoden (POST/PUT/PATCH/DELETE).
- GET schrijft nooit en heeft geen Origin nodig.
- JWT in Access-stijl (`Cf-Access-Jwt-Assertion`): RS256-handtekening tegen de JWKS, vastgepinde `iss` en `aud`, `exp`/`nbf`,
  e-mail; ontbrekende claims worden geweigerd (v4 §14.10).
  JWKS-cache van hoogstens 1 uur; bij een onbekende `kid` hoogstens één verversing per minuut, één tegelijk, timeout 3 s.
  Een defecte JWKS of geen netwerk geeft weigeren; een mislukte authenticatie wijzigt nooit de stand.
  Staat achter een vlag (`jwt.aan`), op de Mac uit.
Alleen standaardbibliotheek.
"""
import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
import urllib.request

STATUSWIJZIGEND = {'POST', 'PUT', 'PATCH', 'DELETE'}
SESSIECOOKIE = 'studio_sessie'
# DigestInfo-prefix voor SHA-256 (RFC 8017 §9.2)
_SHA256_PREFIX = bytes.fromhex('3031300d060960864801650304020105000420')


class Geweigerd(Exception):
    """403 met reden."""


def b64url_dec(s):
    if isinstance(s, str):
        s = s.encode('ascii')
    return base64.urlsafe_b64decode(s + b'=' * (-len(s) % 4))


def b64url_enc(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode('ascii')


def _int(b64):
    return int.from_bytes(b64url_dec(b64), 'big')


def rsa_verifieer(n, e, bericht, handtekening):
    """RSASSA-PKCS1-v1_5 met SHA-256."""
    k = (n.bit_length() + 7) // 8
    if len(handtekening) != k:
        return False
    s = int.from_bytes(handtekening, 'big')
    if s >= n:
        return False
    em = pow(s, e, n).to_bytes(k, 'big')
    t = _SHA256_PREFIX + hashlib.sha256(bericht).digest()
    verwacht = b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t
    return hmac.compare_digest(em, verwacht)


class JWKSCache:
    """Haalt de Access-certificaten op (JSON {"keys": [...]}) en houdt ze hoogstens `max_leeftijd` s vast.
    `ophalen` is een functie zonder argumenten die het JWKS-dict geeft; standaard via urllib van `url`."""

    def __init__(self, url=None, ophalen=None, max_leeftijd=3600, klok=time.time, min_interval=60):
        self.url = url
        self._ophalen = ophalen or self._http
        self.max_leeftijd = min(max_leeftijd, 3600)
        self.min_interval = max(min_interval, 60)     # hoogstens 1 verversing per minuut bij een onbekende kid
        self.klok = klok
        self._sleutels, self._opgehaald, self._poging = {}, None, None
        self._lock = threading.Lock()
        self.aantal_opgehaald = 0       # gelukte verversingen
        self.aantal_pogingen = 0        # alle pogingen (ook mislukte)

    def _http(self):
        with urllib.request.urlopen(self.url, timeout=3) as r:
            return json.loads(r.read().decode('utf-8'))

    def _ververs(self):
        self.aantal_pogingen += 1
        self._poging = self.klok()
        try:
            jwks = self._ophalen()
            sleutels = {}
            for k in jwks.get('keys', []):
                if k.get('kty') == 'RSA' and k.get('kid'):
                    sleutels[k['kid']] = (_int(k['n']), _int(k['e']))
        except Exception as e:      # defecte JWKS, geen netwerk, timeout: bij twijfel weigeren
            raise Geweigerd(f'JWKS niet te gebruiken ({type(e).__name__}); geweigerd')
        self.aantal_opgehaald += 1
        self._sleutels, self._opgehaald = sleutels, self.klok()

    def sleutel(self, kid):
        with self._lock:        # één verversing tegelijk
            nu = self.klok()
            if self._opgehaald is None or nu - self._opgehaald >= self.max_leeftijd:
                self._sleutels = {}         # verlopen cache wordt nooit meer gebruikt
                self._ververs()
            elif kid not in self._sleutels and (self._poging is None or nu - self._poging >= self.min_interval):
                self._ververs()     # onbekende kid (rotatie): één keer opnieuw ophalen, hoogstens 1 per minuut
            return self._sleutels.get(kid)


VERPLICHT = ('iss', 'aud', 'exp', 'email')


def controleer_jwt(token, cache, aud, emails=None, klok=time.time, speling=0, iss=None):
    """Geeft de claims terug of gooit Geweigerd."""
    if not token or token.count('.') != 2:
        raise Geweigerd('geen of ongeldige JWT')
    kop_b, claims_b, sig_b = token.split('.')
    try:
        kop = json.loads(b64url_dec(kop_b))
        claims = json.loads(b64url_dec(claims_b))
        sig = b64url_dec(sig_b)
    except (ValueError, TypeError):
        raise Geweigerd('JWT niet te lezen')
    if not isinstance(kop, dict) or not isinstance(claims, dict):
        raise Geweigerd('JWT-kop of -claims geen object')
    if kop.get('alg') != 'RS256':
        raise Geweigerd(f'alg {kop.get("alg")!r} niet toegestaan')
    sleutel = cache.sleutel(kop.get('kid'))
    if not sleutel:
        raise Geweigerd(f'onbekende kid {kop.get("kid")!r} (ook na opnieuw ophalen)')
    if not rsa_verifieer(sleutel[0], sleutel[1], f'{kop_b}.{claims_b}'.encode('ascii'), sig):
        raise Geweigerd('handtekening klopt niet')
    ontbreekt = [c for c in VERPLICHT if c not in claims]
    if ontbreekt:
        raise Geweigerd(f'JWT mist claims: {", ".join(ontbreekt)}')
    if iss is not None and claims.get('iss') != iss:
        raise Geweigerd('iss klopt niet')
    nu = klok()
    auds = claims.get('aud')
    auds = auds if isinstance(auds, list) else [auds]
    if aud not in auds:
        raise Geweigerd('aud klopt niet')
    if not isinstance(claims['exp'], (int, float)) or nu > claims['exp'] + speling:
        raise Geweigerd('JWT verlopen')
    if 'nbf' in claims and nu + speling < claims['nbf']:
        raise Geweigerd('JWT nog niet geldig (nbf)')
    if emails is not None and claims.get('email') not in emails:
        raise Geweigerd('e-mail niet toegestaan')
    return claims


class Toegang:
    """Origin-, CSRF- en (optioneel) JWT-controle per verzoek."""

    def __init__(self, origin='http://127.0.0.1:8830', geheim=None, jwt_aan=False, jwt_aud=None, jwt_emails=None,
                 jwks=None, jwt_iss=None):
        self.origin = origin
        self.geheim = geheim or secrets.token_bytes(32)
        self.jwt_aan = jwt_aan
        self.jwt_aud = jwt_aud
        self.jwt_emails = jwt_emails
        self.jwks = jwks
        self.jwt_iss = jwt_iss
        if jwt_aan and (not jwt_aud or jwks is None or not jwt_iss):
            raise ValueError('jwt.aan vereist iss, aud en een JWKS-bron')

    @staticmethod
    def nieuwe_sessie():
        return secrets.token_urlsafe(24)

    def csrf_voor(self, sessie, email=''):
        return hmac.new(self.geheim, f'{sessie}|{email}'.encode('utf-8'), hashlib.sha256).hexdigest()

    def identiteit(self, headers):
        """JWT-controle (als de vlag aan staat). Geeft het e-mailadres ('' als de vlag uit staat)."""
        if not self.jwt_aan:
            return ''
        claims = controleer_jwt(headers.get('Cf-Access-Jwt-Assertion'), self.jwks, self.jwt_aud, self.jwt_emails, iss=self.jwt_iss)
        return claims.get('email', '')

    def controleer(self, methode, headers, sessie):
        """Gooit Geweigerd bij een verboden verzoek. Geeft het e-mailadres terug."""
        email = self.identiteit(headers)
        if methode.upper() in STATUSWIJZIGEND:
            if headers.get('Origin') != self.origin:
                raise Geweigerd(f'Origin {headers.get("Origin")!r} is niet {self.origin}')
            token = headers.get('X-CSRF-Token') or ''
            if not sessie:
                raise Geweigerd('geen sessie')
            if not hmac.compare_digest(token, self.csrf_voor(sessie, email)):
                raise Geweigerd('CSRF-token hoort niet bij deze sessie')
        return email
