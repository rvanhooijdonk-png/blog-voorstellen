# -*- coding: utf-8 -*-
"""Eigen testsleutels voor de JWT-proef (alleen proeven, nooit productie): RSA-sleutelpaar in pure Python,
JWKS-uitvoer en RS256-ondertekening in Access-stijl."""
import hashlib
import json
import secrets

from .toegang import _SHA256_PREFIX, b64url_enc

_KLEIN = [p for p in range(3, 2000) if all(p % q for q in range(2, int(p ** 0.5) + 1))]


def _waarschijnlijk_priem(n, rondes=24):
    if n < 2:
        return False
    for p in _KLEIN:
        if n % p == 0:
            return n == p
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rondes):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _priem(bits):
    while True:
        k = secrets.randbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1
        if _waarschijnlijk_priem(k):
            return k


def maak_sleutel(kid, bits=2048):
    e = 65537
    while True:
        p, q = _priem(bits // 2), _priem(bits // 2)
        phi = (p - 1) * (q - 1)
        if p != q and phi % e:
            break
    n = p * q
    return {'kid': kid, 'n': n, 'e': e, 'd': pow(e, -1, phi)}


def jwk(sleutel):
    def b(i):
        return b64url_enc(i.to_bytes((i.bit_length() + 7) // 8, 'big'))
    return {'kty': 'RSA', 'alg': 'RS256', 'use': 'sig', 'kid': sleutel['kid'], 'n': b(sleutel['n']), 'e': b(sleutel['e'])}


def jwks(*sleutels):
    return {'keys': [jwk(s) for s in sleutels]}


def teken(claims, sleutel, kid=None, alg='RS256'):
    kop = {'alg': alg, 'kid': kid or sleutel['kid'], 'typ': 'JWT'}
    deel = b64url_enc(json.dumps(kop).encode()) + '.' + b64url_enc(json.dumps(claims).encode())
    k = (sleutel['n'].bit_length() + 7) // 8
    t = _SHA256_PREFIX + hashlib.sha256(deel.encode('ascii')).digest()
    em = b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t
    s = pow(int.from_bytes(em, 'big'), sleutel['d'], sleutel['n']).to_bytes(k, 'big')
    return deel + '.' + b64url_enc(s)
