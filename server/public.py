"""Admission controls for the HTTPS frontends. Job access always requires the bearer."""
import hashlib
import secrets
import time
from collections import OrderedDict
from ipaddress import ip_address, ip_network

from .jobs import JobError

HOSTS = ("planetsechoes.com", "thelovenityjade.me")
# Caddy overwrites X-PE-Peer with the socket peer. Ignore any supplied client
# address unless that peer belongs to the CDN. See https://www.cloudflare.com/ips/
CDN = tuple(map(ip_network, """
173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18
108.162.192.0/18 190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17
162.158.0.0/15 104.16.0.0/13 104.24.0.0/14 172.64.0.0/13 131.0.72.0/22
2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32 2405:8100::/32
2a06:98c0::/29 2c0f:f248::/32
""".split()))

class Admission:
    """Memory-only, bounded buckets per network. Neither addresses nor keys go to disk."""
    def __init__(self):
        self.key = secrets.token_bytes(32)
        self.buckets = OrderedDict()

    def owner(self, headers):
        try:
            ip = ip_address(headers.get("x-pe-peer", "127.0.0.1"))
            if any(ip in net for net in CDN):
                ip = ip_address(headers.get("cf-connecting-ip", str(ip)))
        except ValueError as exc:
            raise JobError(400, "Origine refusée.") from exc
        net = ip.packed if ip.version == 4 else ip.packed[:8]
        return hashlib.blake2s(net, key=self.key, digest_size=16).hexdigest()

    def allow(self, headers, action):
        owner = self.owner(headers)
        # A short burst of interactive previews is normal. Bound concurrent
        # requests separately, without throttling status polling or deletion.
        limit, per_second = {"preview": (24, 3), "create": (6, .1),
                             "download": (8, .1)}[action]
        now = time.monotonic()
        index = owner, action
        remaining, last = self.buckets.pop(index, (limit, now))
        remaining = min(limit, remaining+(now-last)*per_second)
        self.buckets[index] = (max(0, remaining-1) if remaining >= 1 else remaining, now)
        if len(self.buckets) > 4096:
            self.buckets.popitem(last=False)
        if remaining < 1:
            raise JobError(429, "Trop de demandes. Réessaie dans un instant.")
        return owner
