"""Unit tests for Local SEO Audit Kit's URL validation, SSRF guard, and HTML analyzer."""

import unittest
from unittest.mock import patch

import server


class LocalSEOAuditTests(unittest.TestCase):
    def test_normalize_url_valid_and_default_scheme(self) -> None:
        url, err = server.normalize_url("example.com")
        self.assertIsNone(err)
        self.assertEqual(url, "https://example.com/")

        url, err = server.normalize_url("http://example.com/contact?ref=1#top")
        self.assertIsNone(err)
        self.assertEqual(url, "http://example.com/contact?ref=1")

    def test_normalize_url_rejects_bad_inputs(self) -> None:
        for bad in ("", "file:///etc/passwd", "javascript:alert(1)", "notadomain", "https://user:pass@example.com"):
            url, err = server.normalize_url(bad)
            self.assertIsNone(url)
            self.assertIsNotNone(err)

    def test_ssrf_blocks_localhost_and_private_ips(self) -> None:
        ok, _ = server._is_public_hostname("localhost")
        self.assertFalse(ok)

        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 0))]):
            ok, _ = server._is_public_hostname("internal.example")
            self.assertFalse(ok)

        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.5", 0))]):
            ok, _ = server._is_public_hostname("router.example")
            self.assertFalse(ok)

    def test_analyze_html_good_page(self) -> None:
        page = """<!doctype html>
        <html lang="en">
        <head>
          <title>Best Emergency Plumber in Pune | Sharma Plumbing</title>
          <meta name="description" content="Trusted 24/7 plumber in Pune for leak repairs, pipe fitting, and bathroom installations. Fast local service with transparent pricing.">
          <meta name="viewport" content="width=device-width, initial-scale=1">
        </head>
        <body>
          <h1>Reliable Plumbing Services in Pune</h1>
          <p>We help homeowners across Pune with fast, clean, and affordable plumbing repairs every day of the week.</p>
          <img src="van.jpg" alt="Sharma Plumbing service van in Pune" width="600" height="400">
        </body>
        </html>"""
        result = server.analyze_html(
            page, "https://sharmaplumbing.example/", len(page.encode()), city="Pune", category="Plumber / Home Services"
        )
        statuses = {c["id"]: c["status"] for c in result["checks"]}
        self.assertEqual(
            statuses,
            {
                "https": "pass",
                "title": "pass",
                "meta_description": "pass",
                "h1": "pass",
                "image_alt": "pass",
                "viewport": "pass",
                "page_size": "pass",
            },
        )
        self.assertEqual(result["website_score"], 100)
        self.assertEqual(result["notices"], [])

    def test_analyze_html_flags_missing_and_unknown_items(self) -> None:
        page = """<html><head></head><body>
        <h1>One</h1><h1>Two</h1>
        <script src="/a.js"></script>
        </body></html>"""
        result = server.analyze_html(page, "http://example.com/", 300 * 1024)
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertEqual(by_id["https"]["status"], "fail")
        self.assertEqual(by_id["title"]["status"], "fail")
        self.assertEqual(by_id["meta_description"]["status"], "fail")
        self.assertEqual(by_id["h1"]["status"], "warn")
        self.assertEqual(by_id["image_alt"]["status"], "unknown")
        self.assertIn("check nahi ho paya", by_id["image_alt"]["finding"].lower())
        self.assertEqual(by_id["viewport"]["status"], "fail")
        self.assertEqual(by_id["page_size"]["status"], "fail")
        self.assertTrue(any("JavaScript" in n for n in result["notices"]))

    def test_analyze_html_image_alt_and_duplicate_meta(self) -> None:
        page = """<html><head>
        <title>Same Text For Both Title And Description Here</title>
        <meta name="description" content="Same Text For Both Title And Description Here">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        </head><body>
        <h1>Cafe</h1>
        <img src="a.jpg"><img src="b.jpg" alt="Coffee cup">
        </body></html>"""
        result = server.analyze_html(page, "https://cafe.example/", len(page.encode()))
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertEqual(by_id["meta_description"]["status"], "warn")
        self.assertEqual(by_id["image_alt"]["status"], "fail")

    def test_score_checks_ignores_unknown(self) -> None:
        checks = [
            server._make_check("a", "A", "pass", "High", 10, "", ""),
            server._make_check("b", "B", "unknown", "High", 10, "", ""),
        ]
        self.assertEqual(server.score_checks(checks), 100)
        self.assertIsNone(server.score_checks([checks[1]]))

    def test_run_audit_when_fetch_fails_reports_unknown(self) -> None:
        with patch.object(server, "fetch_single_page", return_value={"ok": False, "error": "Timeout"}):
            result = server.run_audit(
                {
                    "business_name": "Test Cafe",
                    "url": "https://unreachable.example",
                    "city": "Jaipur",
                    "category": "Cafe / Restaurant",
                }
            )
        self.assertTrue(result["ok"])
        self.assertFalse(result["fetch_ok"])
        self.assertIsNone(result["website_score"])
        self.assertTrue(all(c["status"] == "unknown" for c in result["checks"]))
        self.assertTrue(all("check nahi ho paya" in c["finding"].lower() for c in result["checks"]))

    def test_run_audit_non_html_content_type(self) -> None:
        with patch.object(
            server,
            "fetch_single_page",
            return_value={
                "ok": True,
                "status": 200,
                "final_url": "https://example.com/menu.pdf",
                "redirects": [],
                "content_type": "application/pdf",
                "html": "%PDF-1.4",
                "byte_size": 8,
                "truncated": False,
            },
        ):
            result = server.run_audit(
                {
                    "business_name": "Test Clinic",
                    "url": "https://example.com/menu.pdf",
                    "city": "Indore",
                    "category": "Clinic / Healthcare",
                }
            )
        self.assertTrue(result["ok"])
        self.assertFalse(result["fetch_ok"])
        self.assertIsNone(result["website_score"])


if __name__ == "__main__":
    unittest.main()
