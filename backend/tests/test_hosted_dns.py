"""No external network. Check that DNS and authenticated traffic stay separate."""
import unittest
from unittest.mock import patch

import httpx
from httpx import AsyncClient

from backend.app import hosted_dns, provider


class HostedDNSTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.lookups = []
        self.address = "8.8.8.8"
        self.resolver = hosted_dns.HostedDNS()

        def answer(request):
            self.lookups.append(request)
            return httpx.Response(200, json={
                "Status": 0, "Answer": [{"type": 1, "TTL": 12, "data": self.address}],
            })

        def client(**options):
            self.assertFalse(options["trust_env"])
            self.assertFalse(options["follow_redirects"])
            return AsyncClient(transport=httpx.MockTransport(answer), **options)

        self.enterContext(patch.object(hosted_dns.httpx, "AsyncClient", client))

    async def test_tls_host_and_body_survive_but_are_absent_from_dns(self):
        with patch.object(hosted_dns, "monotonic", side_effect=[100, 105, 113]):
            for _ in range(3):
                req = httpx.Request("POST", provider.ADAPTION_CHAT_URL, content=b"lesson",
                                    headers={"Authorization": "Bearer fixture"})
                await self.resolver(req)
                self.assertEqual(req.url.host, self.address)
                self.assertEqual(req.url.scheme, "https")
                self.assertEqual(req.headers["host"], "api.prod.adaptionlabs.ai")
                self.assertEqual(req.extensions["sni_hostname"], req.headers["host"])
                self.assertEqual(req.headers["authorization"], "Bearer fixture")
                self.assertEqual(req.content, b"lesson")
        self.assertEqual(len(self.lookups), 2)
        for query in self.lookups:
            self.assertEqual(str(query.url), "https://dns.google/resolve?name=api.prod.adaptionlabs.ai&type=A")
            self.assertEqual(query.method, "GET")
            self.assertNotIn("authorization", query.headers)
            self.assertFalse(query.content)

    async def test_other_origins_and_nonpublic_addresses_are_blocked(self):
        for url in ("http://api.prod.adaptionlabs.ai/", "https://tuned.invalid/",
                    "https://api.prod.adaptionlabs.ai:4433/"):
            with self.assertRaises(httpx.ConnectError):
                await self.resolver(httpx.Request("GET", url))
        self.assertFalse(self.lookups)
        for self.address in ("10.0.0.1", "127.0.0.1", "169.254.169.254", "224.0.0.1", "invalid"):
            with self.assertRaises(httpx.ConnectError):
                await self.resolver(httpx.Request("GET", provider.ADAPTION_CHAT_URL))
