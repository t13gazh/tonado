"""Client IP extraction honouring trusted reverse proxies.

Nginx on the same host proxies every request from 127.0.0.1, which
otherwise globalises rate-limit buckets. We therefore read the real
client address from the one header our own nginx config sets.

Deliberately NOT X-Forwarded-For: our nginx (system/install.sh and the
pi-gen stage) only sets X-Real-IP and passes any client-supplied
X-Forwarded-For straight through. Trusting it let a caller pick a fresh
fake address per request, which both defeats the PIN brute-force lockout
and grows one rate-limit bucket per forged value — on a 512 MB box that
is also a memory issue. The peer being loopback says nothing about who
sent the header.
"""

from fastapi import Request

_TRUSTED_PROXIES = frozenset({"127.0.0.1", "::1"})


def extract_client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in _TRUSTED_PROXIES:
        real = request.headers.get("x-real-ip")
        if real:
            return real.strip()
    return peer
