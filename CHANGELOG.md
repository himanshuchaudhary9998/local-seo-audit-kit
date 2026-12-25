# Changelog

All notable changes to **Local SEO Audit Kit** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-25

### Added
- Business intake form for **name**, **website URL**, **city**, and **category**.
- Zero-dependency Python 3 server (`server.py`) with polite single-page fetching, redirect SSRF checks, 10s timeout, and 2 MB cap.
- Seven basic website SEO checks: **HTTPS**, **Title Tag**, **Meta Description**, **H1 Heading**, **Image Alt Text**, **Mobile Viewport**, and **Page Size Hints**.
- Honest fallback reporting: uncheckable items are marked `Check nahi ho paya` with no guessed scores.
- Interactive 10-item manual **Google Business Profile** checklist (categories, photos, reviews, posts, hours, NAP consistency).
- Live-updating report with **50/50 Overall Score**, **What Looks Good**, and prioritized **What to Fix** list (`High` → `Medium` → `Low`).
- **Download HTML** (self-contained, escaped static report) and **Print / Save PDF** support.
- Unit tests (`test_audit.py`) covering URL validation, SSRF guards, HTML analysis, scoring, and failure fallbacks.
- Open-source documentation: `README.md`, `LICENSE` (MIT), `CONTRIBUTING.md`, `CHANGELOG.md`, and `.github/ISSUE_TEMPLATE/`.
