"""Optional process-local resolver for the supervised Adaption launcher."""
from ipaddress import IPv4Address
from time import monotonic

import httpx


class HostedDNS:
    """Resolve only the fixed public API hostname. TLS continues to verify that name."""

    host = "api.prod.adaptionlabs.ai"

    def __init__(self):
        self.address = None
        self.expires = 0.0

    async def __call__(self, request: httpx.Request) -> None:
        if (request.url.scheme != "https" or request.url.host != self.host
                or request.url.port not in (None, 443) or request.headers.get("host") != self.host):
            raise httpx.ConnectError("Unexpected Adaption origin.")
        now = monotonic()
        if self.address is None or now >= self.expires:
            # A separate client prevents credentials and lesson content reaching the resolver.
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=5) as resolver:
                response = await resolver.get("https://dns.google/resolve", params={"name": self.host, "type": "A"})
            try:
                data = response.json()
                if response.status_code != 200 or data["Status"] != 0:
                    raise ValueError
                answers = data["Answer"]
                ttl = min(60, *(int(item["TTL"]) for item in answers))
                address = next(IPv4Address(item["data"]) for item in answers if item["type"] == 1)
                if not address.is_global or address.is_multicast:
                    raise ValueError
            except (KeyError, TypeError, ValueError, StopIteration, RecursionError):
                raise httpx.ConnectError("Cannot resolve Adaption API hostname.") from None
            self.address = str(address)
            self.expires = now + max(0, ttl)
        # HTTPX has already populated Host. HTTPCore uses sni_hostname for TLS verification.
        request.extensions["sni_hostname"] = self.host
        request.url = request.url.copy_with(host=self.address)
