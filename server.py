"""Local SEO Audit Kit — zero-dependency local web server and single-page SEO checker.

Run with: python server.py
Open:     http://127.0.0.1:8000
"""

from __future__ import annotations

import ipaddress
import json
import mimetypes
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HOST = "127.0.0.1"
PORT = 8000
REQUEST_TIMEOUT_SEC = 10
MAX_RESPONSE_BYTES = 2_000_000  # 2 MB cap for polite single-page checks
MAX_REDIRECTS = 3
USER_AGENT = (
    "LocalSEOAuditKit/0.1.0 (+https://github.com/himanshuchaudhary9998/local-seo-audit-kit)"
)
APP_DIR = Path(__file__).resolve().parent
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
ALLOWED_HTML_TYPES = ("text/html", "application/xhtml+xml")

# Security headers served on every local response
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'; object-src 'none'"
    ),
}


class PageSEOParser(HTMLParser):
    """Extracts basic SEO signals from a single HTML page without external packages."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.in_h1 = False
        self.in_body = False
        self.skip_text_depth = 0
        self.title_parts: list[str] = []
        self.current_h1: list[str] = []
        self.h1s: list[str] = []
        self.meta_description: str | None = None
        self.meta_viewport: str | None = None
        self.images: list[dict[str, Any]] = []
        self.script_src_count = 0
        self.inline_script_count = 0
        self.stylesheet_count = 0
        self.body_text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}

        if tag == "title" and not self.title_parts:
            self.in_title = True
        elif tag == "h1":
            self.in_h1 = True
            self.current_h1 = []
        elif tag == "body":
            self.in_body = True
        elif tag in ("script", "style", "noscript", "svg"):
            self.skip_text_depth += 1
            if tag == "script":
                if attr_map.get("src", "").strip():
                    self.script_src_count += 1
                else:
                    self.inline_script_count += 1
        elif tag == "meta":
            name = attr_map.get("name", "").strip().lower()
            content = attr_map.get("content", "").strip()
            if name == "description" and self.meta_description is None:
                self.meta_description = content
            elif name == "viewport" and self.meta_viewport is None:
                self.meta_viewport = content
        elif tag == "img":
            raw_keys = {k.lower() for k, _ in attrs}
            has_alt = "alt" in raw_keys
            alt_text = attr_map.get("alt", "").strip()
            has_dims = bool(attr_map.get("width", "").strip()) and bool(
                attr_map.get("height", "").strip()
            )
            self.images.append(
                {"has_alt": has_alt, "alt": alt_text, "has_dimensions": has_dims}
            )
        elif tag == "link":
            rel = attr_map.get("rel", "").lower()
            if "stylesheet" in rel.split():
                self.stylesheet_count += 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag == "h1" and self.in_h1:
            text = _clean_text("".join(self.current_h1))
            if text:
                self.h1s.append(text)
            self.in_h1 = False
            self.current_h1 = []
        elif tag == "body":
            self.in_body = False
        elif tag in ("script", "style", "noscript", "svg") and self.skip_text_depth > 0:
            self.skip_text_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.current_h1.append(data)
        if self.in_body and self.skip_text_depth == 0:
            stripped = data.strip()
            if stripped:
                self.body_text_parts.append(stripped)


def _clean_text(value: str) -> str:
    """Collapses whitespace inside extracted HTML text."""
    return re.sub(r"\s+", " ", value).strip()


def normalize_url(raw_url: str) -> tuple[str | None, str | None]:
    """Validates and normalizes a user-supplied HTTP/HTTPS URL."""
    url = raw_url.strip()
    if not url:
        return None, "Please enter a website URL."
    if "://" not in url:
        url = f"https://{url}"

    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https"):
        return None, "Only http:// and https:// website URLs are supported."
    if not parsed.hostname or "." not in parsed.hostname:
        return None, "Please enter a valid domain name (for example, https://example.com)."
    if parsed.username or parsed.password:
        return None, "URLs with embedded login credentials are not allowed."

    normalized = urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, "")
    )
    return normalized, None


def _is_public_hostname(hostname: str) -> tuple[bool, str | None]:
    """Blocks local, private, link-local, and reserved IP targets (SSRF guard)."""
    lower = hostname.strip().lower().rstrip(".")
    if lower in ("localhost", "localhost.localdomain") or lower.endswith(".local"):
        return False, "Local or private network URLs cannot be checked."

    try:
        infos = socket.getaddrinfo(lower, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False, f"Could not resolve domain '{lower}'."

    if not infos:
        return False, f"Could not resolve domain '{lower}'."

    for info in infos:
        ip_str = info[4][0]
        try:
            addr = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if (
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_multicast
            or addr.is_reserved
            or addr.is_unspecified
        ):
            return False, "Private or internal IP addresses cannot be checked."

    return True, None


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevents urllib from auto-following redirects so every hop is SSRF-checked."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ARG002
        return None


def fetch_single_page(url: str) -> dict[str, Any]:
    """Politely fetches one public HTML page (max 3 checked redirects, 2 MB cap)."""
    current_url = url
    opener = urllib.request.build_opener(_NoRedirectHandler())
    redirects: list[str] = []

    for _ in range(MAX_REDIRECTS + 1):
        parsed = urllib.parse.urlsplit(current_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return {"ok": False, "error": "Invalid redirect URL."}

        is_public, reason = _is_public_hostname(parsed.hostname)
        if not is_public:
            return {"ok": False, "error": reason or "Blocked non-public address."}

        req = urllib.request.Request(
            current_url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
                "Accept-Language": "en,hi;q=0.8",
            },
            method="GET",
        )

        try:
            with opener.open(req, timeout=REQUEST_TIMEOUT_SEC) as resp:
                status = getattr(resp, "status", resp.getcode())
                content_type = resp.headers.get("Content-Type", "").lower()
                raw_bytes = resp.read(MAX_RESPONSE_BYTES + 1)
                truncated = len(raw_bytes) > MAX_RESPONSE_BYTES
                if truncated:
                    raw_bytes = raw_bytes[:MAX_RESPONSE_BYTES]
                charset = resp.headers.get_content_charset() or "utf-8"
                body = raw_bytes.decode(charset, errors="replace")
                content_length_header = resp.headers.get("Content-Length")
                return {
                    "ok": True,
                    "status": status,
                    "requested_url": url,
                    "final_url": current_url,
                    "redirects": redirects,
                    "content_type": content_type,
                    "html": body,
                    "byte_size": len(raw_bytes),
                    "truncated": truncated,
                    "content_length_header": int(content_length_header)
                    if content_length_header and content_length_header.isdigit()
                    else None,
                }
        except urllib.error.HTTPError as err:
            if err.code in (301, 302, 303, 307, 308):
                location = err.headers.get("Location")
                if not location:
                    return {
                        "ok": False,
                        "status": err.code,
                        "error": f"Server returned redirect ({err.code}) without a destination.",
                    }
                if len(redirects) >= MAX_REDIRECTS:
                    return {
                        "ok": False,
                        "status": err.code,
                        "error": "Too many redirects (stopped after 3 hops).",
                    }
                next_url = urllib.parse.urljoin(current_url, location)
                redirects.append(next_url)
                current_url = next_url
                continue
            return {
                "ok": False,
                "status": err.code,
                "error": f"Website returned HTTP {err.code} ({err.reason}).",
            }
        except urllib.error.URLError as err:
            if isinstance(err.reason, ssl.SSLError):
                return {"ok": False, "error": f"SSL certificate error: {err.reason}"}
            return {"ok": False, "error": f"Could not connect to website: {err.reason}"}
        except TimeoutError:
            return {
                "ok": False,
                "error": f"Website took longer than {REQUEST_TIMEOUT_SEC} seconds to respond.",
            }
        except Exception as err:  # pragma: no cover - defensive fallback
            return {"ok": False, "error": f"Unexpected fetch error: {err}"}

    return {"ok": False, "error": "Too many redirects."}


def _make_check(
    check_id: str,
    label: str,
    status: str,
    priority: str,
    weight: int,
    finding: str,
    recommendation: str,
) -> dict[str, Any]:
    """Builds one normalized check result dict."""
    return {
        "id": check_id,
        "label": label,
        "status": status,  # "pass" | "warn" | "fail" | "unknown"
        "priority": priority,  # "High" | "Medium" | "Low"
        "weight": weight,
        "finding": finding,
        "recommendation": recommendation,
    }


def _unknown_checks(reason: str) -> list[dict[str, Any]]:
    """Returns honest 'check nahi ho paya' entries when the page cannot be read."""
    items = [
        ("https", "HTTPS Connection", "High", 15),
        ("title", "Title Tag", "High", 15),
        ("meta_description", "Meta Description", "Medium", 10),
        ("h1", "H1 Heading", "High", 10),
        ("image_alt", "Image Alt Text", "Medium", 10),
        ("viewport", "Mobile Viewport", "High", 10),
        ("page_size", "Page Size Hints", "Low", 5),
    ]
    return [
        _make_check(
            check_id,
            label,
            "unknown",
            priority,
            weight,
            f"Check nahi ho paya — {reason}",
            "Confirm the URL is public and opens in your browser, then run the audit again.",
        )
        for check_id, label, priority, weight in items
    ]


def analyze_html(
    page_html: str,
    final_url: str,
    byte_size: int,
    city: str = "",
    category: str = "",
    truncated: bool = False,
) -> dict[str, Any]:
    """Parses fetched HTML and scores the 7 basic local SEO checks."""
    parser = PageSEOParser()
    parser.feed(page_html)
    parser.close()

    checks: list[dict[str, Any]] = []
    city_lower = city.strip().lower()
    cat_keyword = category.split("/")[0].strip().lower() if category else ""
    kb = round(byte_size / 1024, 1)

    # 1. HTTPS
    scheme = urllib.parse.urlsplit(final_url).scheme.lower()
    if scheme == "https":
        checks.append(
            _make_check(
                "https",
                "HTTPS Connection",
                "pass",
                "High",
                15,
                f"Loaded securely over HTTPS ({final_url}).",
                "Keep your SSL certificate auto-renewed.",
            )
        )
    else:
        checks.append(
            _make_check(
                "https",
                "HTTPS Connection",
                "fail",
                "High",
                15,
                f"Page loaded over insecure HTTP ({final_url}).",
                "Enable HTTPS (free SSL via Let's Encrypt / your host) and redirect HTTP to HTTPS.",
            )
        )

    # 2. Title tag
    title = _clean_text("".join(parser.title_parts))
    title_len = len(title)
    if not title:
        checks.append(
            _make_check(
                "title",
                "Title Tag",
                "fail",
                "High",
                15,
                "No <title> tag found on this page.",
                f"Add a clear 50–60 character title mentioning your service and city (e.g., '{cat_keyword.title() or 'Service'} in {city or 'Your City'}').",
            )
        )
    else:
        has_city = bool(city_lower and city_lower in title.lower())
        local_note = (
            f" Mentions '{city}'." if has_city else (f" Tip: consider adding '{city}'." if city_lower else "")
        )
        if 30 <= title_len <= 60:
            checks.append(
                _make_check(
                    "title",
                    "Title Tag",
                    "pass",
                    "High",
                    15,
                    f"Good length ({title_len} chars): \"{title}\".{local_note}",
                    "Make sure the title clearly describes your main service and location.",
                )
            )
        elif title_len < 30:
            checks.append(
                _make_check(
                    "title",
                    "Title Tag",
                    "warn",
                    "Medium",
                    15,
                    f"Title is short ({title_len} chars): \"{title}\".{local_note}",
                    "Expand to roughly 40–60 characters with your main service and city name.",
                )
            )
        else:
            checks.append(
                _make_check(
                    "title",
                    "Title Tag",
                    "warn",
                    "Medium",
                    15,
                    f"Title may get cut off ({title_len} chars): \"{title}\".{local_note}",
                    "Shorten to 50–60 characters so Google displays it cleanly.",
                )
            )

    # 3. Meta description
    desc = _clean_text(parser.meta_description or "")
    desc_len = len(desc)
    if not desc:
        checks.append(
            _make_check(
                "meta_description",
                "Meta Description",
                "fail",
                "Medium",
                10,
                "Missing meta description.",
                "Add a helpful 120–155 character summary with your service, city, and why customers should call.",
            )
        )
    elif title and desc.lower() == title.lower():
        checks.append(
            _make_check(
                "meta_description",
                "Meta Description",
                "warn",
                "Medium",
                10,
                f"Meta description repeats the title verbatim ({desc_len} chars).",
                "Write a unique 120–155 character description highlighting services, area served, or a clear reason to visit.",
            )
        )
    elif 110 <= desc_len <= 160:
        checks.append(
            _make_check(
                "meta_description",
                "Meta Description",
                "pass",
                "Medium",
                10,
                f"Good length ({desc_len} chars): \"{desc[:160]}\".",
                "Keep it accurate and enticing for local searchers.",
            )
        )
    elif desc_len < 110:
        checks.append(
            _make_check(
                "meta_description",
                "Meta Description",
                "warn",
                "Low",
                10,
                f"Meta description is short ({desc_len} chars): \"{desc}\".",
                "Aim for 120–155 characters with clear local details.",
            )
        )
    else:
        checks.append(
            _make_check(
                "meta_description",
                "Meta Description",
                "warn",
                "Low",
                10,
                f"Meta description may truncate ({desc_len} chars).",
                "Trim the key message to fit within ~155 characters.",
            )
        )

    # 4. H1 heading
    h1_count = len(parser.h1s)
    if h1_count == 0:
        checks.append(
            _make_check(
                "h1",
                "H1 Heading",
                "fail",
                "High",
                10,
                "No non-empty <h1> heading found in the HTML.",
                "Add one clear <h1> heading describing your main service and city.",
            )
        )
    elif h1_count == 1:
        h1_text = parser.h1s[0]
        h1_city = f" Mentions '{city}'." if (city_lower and city_lower in h1_text.lower()) else ""
        checks.append(
            _make_check(
                "h1",
                "H1 Heading",
                "pass",
                "High",
                10,
                f"One clear H1 found: \"{h1_text}\".{h1_city}",
                "Keep one main H1 per page so visitors and search engines understand the topic.",
            )
        )
    else:
        sample = ", ".join(f'"{h[:40]}"' for h in parser.h1s[:3])
        checks.append(
            _make_check(
                "h1",
                "H1 Heading",
                "warn",
                "Medium",
                10,
                f"Found {h1_count} <h1> headings ({sample}).",
                "Keep one primary <h1> for the main page title and use <h2> for section headings.",
            )
        )

    # 5. Image alt text
    img_total = len(parser.images)
    if img_total == 0:
        checks.append(
            _make_check(
                "image_alt",
                "Image Alt Text",
                "unknown",
                "Medium",
                10,
                "Check nahi ho paya — no <img> tags found in the fetched HTML.",
                "If your site shows photos via JavaScript, inspect them manually. Otherwise add real business photos with descriptive alt text.",
            )
        )
    else:
        missing_alt = sum(1 for img in parser.images if not img["has_alt"])
        empty_alt = sum(1 for img in parser.images if img["has_alt"] and not img["alt"])
        missing_dims = sum(1 for img in parser.images if not img["has_dimensions"])
        dims_note = f" ({missing_dims} missing width/height attributes.)" if missing_dims else ""
        if missing_alt == 0 and empty_alt == 0:
            checks.append(
                _make_check(
                    "image_alt",
                    "Image Alt Text",
                    "pass",
                    "Medium",
                    10,
                    f"All {img_total} images have alt text.{dims_note}",
                    "Keep alt descriptions short and accurate (avoid keyword stuffing).",
                )
            )
        else:
            ratio = (missing_alt + empty_alt) / img_total
            status = "fail" if ratio >= 0.5 else "warn"
            detail_parts = []
            if missing_alt:
                detail_parts.append(f"{missing_alt} missing alt attribute")
            if empty_alt:
                detail_parts.append(f"{empty_alt} empty alt text")
            checks.append(
                _make_check(
                    "image_alt",
                    "Image Alt Text",
                    status,
                    "Medium",
                    10,
                    f"Out of {img_total} images: {', '.join(detail_parts)}.{dims_note}",
                    "Add short, descriptive alt text to meaningful photos (leave empty alt=\"\" only for purely decorative icons).",
                )
            )

    # 6. Mobile viewport
    viewport = (parser.meta_viewport or "").lower()
    if "width=device-width" in viewport:
        checks.append(
            _make_check(
                "viewport",
                "Mobile Viewport",
                "pass",
                "High",
                10,
                f"Mobile viewport meta tag is set ({parser.meta_viewport}).",
                "Still preview your site on a real phone to check button sizes and readability.",
            )
        )
    elif viewport:
        checks.append(
            _make_check(
                "viewport",
                "Mobile Viewport",
                "warn",
                "High",
                10,
                f"Viewport meta tag found, but missing 'width=device-width' ({parser.meta_viewport}).",
                'Use <meta name="viewport" content="width=device-width, initial-scale=1">.',
            )
        )
    else:
        checks.append(
            _make_check(
                "viewport",
                "Mobile Viewport",
                "fail",
                "High",
                10,
                "Missing mobile viewport meta tag.",
                'Add <meta name="viewport" content="width=device-width, initial-scale=1"> inside <head>.',
            )
        )

    # 7. Page size hints (HTML document only — polite single request)
    asset_note = (
        f"{parser.script_src_count} external scripts, {parser.stylesheet_count} stylesheets, "
        f"{img_total} images referenced."
    )
    if truncated or byte_size > 250 * 1024:
        size_label = f">{kb} KB (stopped at 2 MB limit)" if truncated else f"{kb} KB"
        checks.append(
            _make_check(
                "page_size",
                "Page Size Hints",
                "fail",
                "Medium",
                5,
                f"Raw HTML is heavy ({size_label}). {asset_note}",
                "Trim large inline scripts/SVG/base64 images from HTML and enable gzip/brotli compression.",
            )
        )
    elif byte_size > 100 * 1024 or parser.script_src_count > 15:
        checks.append(
            _make_check(
                "page_size",
                "Page Size Hints",
                "warn",
                "Low",
                5,
                f"Raw HTML is {kb} KB. {asset_note}",
                "Consider reducing external scripts or inline blobs so the page loads quickly on mobile data.",
            )
        )
    else:
        checks.append(
            _make_check(
                "page_size",
                "Page Size Hints",
                "pass",
                "Low",
                5,
                f"Lightweight HTML ({kb} KB). {asset_note}",
                "Images and fonts were not downloaded in this check — test full load speed manually if needed.",
            )
        )

    body_text_len = len(" ".join(parser.body_text_parts))
    notices: list[str] = []
    if body_text_len < 100 and (parser.script_src_count > 0 or parser.inline_script_count > 0):
        notices.append(
            "Very little readable text was found in raw HTML. This site may render content with JavaScript, so some checks could be incomplete."
        )
    if truncated:
        notices.append("HTML response exceeded 2 MB, so only the first 2 MB was analyzed.")

    score = score_checks(checks)
    return {
        "checks": checks,
        "website_score": score,
        "notices": notices,
        "metrics": {
            "html_bytes": byte_size,
            "html_kb": kb,
            "images": img_total,
            "external_scripts": parser.script_src_count,
            "stylesheets": parser.stylesheet_count,
            "body_text_chars": body_text_len,
        },
    }


def score_checks(checks: list[dict[str, Any]]) -> int | None:
    """Weighted score (0–100) across measurable checks only; None if none measured."""
    measured = [c for c in checks if c["status"] != "unknown"]
    total_weight = sum(c["weight"] for c in measured)
    if total_weight == 0:
        return None
    earned = 0.0
    for c in measured:
        if c["status"] == "pass":
            earned += c["weight"]
        elif c["status"] == "warn":
            earned += c["weight"] * 0.5
    return round((earned / total_weight) * 100)


def run_audit(payload: dict[str, Any]) -> dict[str, Any]:
    """Runs the full single-page local SEO audit for a validated payload."""
    business_name = _clean_text(str(payload.get("business_name", "")))
    city = _clean_text(str(payload.get("city", "")))
    category = _clean_text(str(payload.get("category", "")))
    raw_url = str(payload.get("url", ""))

    if not business_name:
        return {"ok": False, "error": "Please enter the business name."}
    if not city:
        return {"ok": False, "error": "Please enter the city."}
    if not category:
        return {"ok": False, "error": "Please select a business category."}

    normalized_url, url_err = normalize_url(raw_url)
    if url_err or not normalized_url:
        return {"ok": False, "error": url_err or "Invalid URL."}

    fetched = fetch_single_page(normalized_url)
    audited_at = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")

    if not fetched["ok"]:
        reason = fetched.get("error", "Page could not be reached.")
        return {
            "ok": True,
            "business": {
                "name": business_name,
                "url": normalized_url,
                "city": city,
                "category": category,
            },
            "audited_at": audited_at,
            "fetch_ok": False,
            "fetch_error": reason,
            "final_url": normalized_url,
            "redirects": [],
            "http_status": fetched.get("status"),
            "website_score": None,
            "checks": _unknown_checks(reason),
            "notices": [f"Website check nahi ho paya: {reason}"],
            "metrics": None,
        }

    content_type = fetched.get("content_type", "")
    if content_type and not any(t in content_type for t in ALLOWED_HTML_TYPES):
        reason = f"URL returned '{content_type.split(';')[0]}' instead of an HTML web page."
        return {
            "ok": True,
            "business": {
                "name": business_name,
                "url": normalized_url,
                "city": city,
                "category": category,
            },
            "audited_at": audited_at,
            "fetch_ok": False,
            "fetch_error": reason,
            "final_url": fetched["final_url"],
            "redirects": fetched["redirects"],
            "http_status": fetched["status"],
            "website_score": None,
            "checks": _unknown_checks(reason),
            "notices": [f"Website check nahi ho paya: {reason}"],
            "metrics": None,
        }

    analysis = analyze_html(
        fetched["html"],
        fetched["final_url"],
        fetched["byte_size"],
        city=city,
        category=category,
        truncated=fetched["truncated"],
    )
    return {
        "ok": True,
        "business": {
            "name": business_name,
            "url": normalized_url,
            "city": city,
            "category": category,
        },
        "audited_at": audited_at,
        "fetch_ok": True,
        "fetch_error": None,
        "final_url": fetched["final_url"],
        "redirects": fetched["redirects"],
        "http_status": fetched["status"],
        "website_score": analysis["website_score"],
        "checks": analysis["checks"],
        "notices": analysis["notices"],
        "metrics": analysis["metrics"],
    }


class AuditRequestHandler(BaseHTTPRequestHandler):
    """Serves the static UI files and the single POST /api/audit endpoint."""

    server_version = "LocalSEOAuditKit/0.1.0"

    def _send_security_headers(self) -> None:
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)

    def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        entry = STATIC_FILES.get(path)
        if not entry:
            self._send_json(404, {"ok": False, "error": "Not found"})
            return

        filename, content_type = entry
        file_path = APP_DIR / filename
        if not file_path.is_file():
            self._send_json(404, {"ok": False, "error": "Asset missing"})
            return

        content = file_path.read_bytes()
        guessed = content_type or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", guessed)
        self.send_header("Content-Length", str(len(content)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path != "/api/audit":
            self._send_json(404, {"ok": False, "error": "Not found"})
            return

        raw_len = self.headers.get("Content-Length", "0")
        if not raw_len.isdigit() or int(raw_len) > 16_384:
            self._send_json(400, {"ok": False, "error": "Invalid request size."})
            return

        raw_body = self.rfile.read(int(raw_len))
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "Invalid JSON body."})
            return

        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "Request body must be a JSON object."})
            return

        result = run_audit(payload)
        status_code = 200 if result.get("ok") else 400
        self._send_json(status_code, result)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep console output quiet except server startup and errors.
        if args and str(args[1]).startswith(("4", "5")):
            sys.stderr.write(f"[audit-kit] {format % args}\n")


def main() -> None:
    """Starts the Local SEO Audit Kit server on localhost."""
    server = ThreadingHTTPServer((HOST, PORT), AuditRequestHandler)
    print(f"Local SEO Audit Kit is running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
