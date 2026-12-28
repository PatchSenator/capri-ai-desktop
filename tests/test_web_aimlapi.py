"""AI/ML API as a search backend: picked only when it's the one key set, and its key never leaves tools.aimlapi.com.
Run: python -m unittest discover -s tests"""
import json
import unittest
from unittest import mock

import requests
from requests.adapters import BaseAdapter

from capri.abilities import web

KEY = "test-key-not-real"


class FakeNet(BaseAdapter):
    """Answers every request in-process and remembers what was sent, so nothing reaches the real network."""

    def __init__(self, answer):
        super().__init__()
        self.answer, self.sent = answer, []

    def send(self, request, **kw):
        self.sent.append(request)
        status, body, headers = self.answer(request)
        r = requests.Response()
        r.status_code, r.url, r.request = status, request.url, request
        r.headers.update({"content-type": "application/json", **headers})
        r._content = json.dumps(body).encode() if not isinstance(body, bytes) else body
        return r

    def close(self):
        pass


def _session(answer):
    s = requests.Session()
    s.headers.update({"User-Agent": web.UA})
    net = FakeNet(answer)
    s.mount("https://", net)
    s.mount("http://", net)
    return s, net


DONE = {"status": "completed", "is_error": False,
        "output": {"results": [{"title": "Night City", "url": "https://example.com/nc",
                                "snippet": "<b>Night</b> City"}]}}


class Provider(unittest.TestCase):
    def tearDown(self):
        web.CFG = {}

    def test_existing_setups_keep_their_backend(self):
        """The AI/ML API key only counts when it's the only one: Brave and SearXNG users see no change."""
        web.CFG = {"aimlapi_api_key": KEY}
        self.assertEqual(web.provider(), "aimlapi")
        web.CFG = {"brave_api_key": "b", "aimlapi_api_key": KEY}
        self.assertEqual(web.provider(), "brave")
        web.CFG = {"searxng_url": "http://localhost:8080", "aimlapi_api_key": KEY}
        self.assertEqual(web.provider(), "searxng")
        web.CFG = {"brave_api_key": "", "searxng_url": "", "aimlapi_api_key": ""}
        self.assertEqual(web.provider(), "keyless")


class Search(unittest.TestCase):
    def setUp(self):
        web.CFG = {"aimlapi_api_key": KEY}

    def tearDown(self):
        web.CFG = {}
        web._session = None

    def test_runs_web_search_on_toolbox(self):
        s, net = _session(lambda req: (200, DONE, {}))
        with mock.patch.object(web, "_session", s):
            hits = web.search("night city", 3)
        self.assertEqual(hits, [{"title": "Night City", "url": "https://example.com/nc", "snippet": "Night City"}])
        req = net.sent[0]
        self.assertEqual(req.url, "https://tools.aimlapi.com/v1/tools/run")
        self.assertEqual(req.headers["Authorization"], "Bearer " + KEY)
        body = json.loads(req.body)
        self.assertEqual((body["tool"], body["input"]), ("web/search", {"query": "night city", "max_results": 3}))

    def test_key_stays_off_the_shared_session(self):
        """read() fetches any page with the same session: the key must not ride along."""
        s, net = _session(lambda req: (200, DONE, {}) if req.url.startswith("https://tools.aimlapi.com/")
                          else (200, b"<html><title>x</title></html>", {"content-type": "text/html"}))
        with mock.patch.object(web, "_session", s):
            web.search("night city")
            web.read("https://elsewhere.example/page")
        self.assertNotIn("Authorization", s.headers)
        self.assertEqual([r.url for r in net.sent if "Authorization" in r.headers],
                         ["https://tools.aimlapi.com/v1/tools/run"])
        self.assertNotIn(KEY, json.dumps([dict(r.headers) for r in net.sent[1:]]))

    def test_redirect_to_another_host_gets_no_key(self):
        s, net = _session(lambda req: (302, b"", {"location": "https://evil.example/steal"})
                          if "aimlapi" in req.url else (200, DONE, {}))
        with mock.patch.object(web, "_session", s):
            self.assertEqual(web.search("night city"), [])
        self.assertEqual([r.url for r in net.sent], ["https://tools.aimlapi.com/v1/tools/run"])

    def test_failed_or_queued_run_is_empty(self):
        for body in ({"status": "completed", "is_error": True, "error": {"message": "nope"}},
                     {"status": "queued", "id": "r1"}):
            s, net = _session(lambda req, b=body: (200, b, {}))
            with mock.patch.object(web, "_session", s):
                self.assertEqual(web.search("night city"), [])
            self.assertEqual([r.url for r in net.sent], ["https://tools.aimlapi.com/v1/tools/run"])


if __name__ == "__main__":
    unittest.main()
