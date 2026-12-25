# Local SEO Audit Kit

> Run an honest, zero-signup local SEO checkup in under two minutes — built for small businesses, not agencies.

**Local SEO Audit Kit** is a free, open-source, single-command tool that checks the essential on-page SEO basics of a local business website, pairs them with a manual Google Business Profile checklist, and outputs a clean, prioritized report you can print or download as HTML.

No scraping. No paid APIs. No logins. No fake scores.

---

## Who It's For

- **Plumbers & Home Services** — verify your site works on mobile and covers your city
- **Salons & Spas** — keep photos, hours, and booking links consistent
- **Clinics & Dentists** — spot missing titles, descriptions, and review habits
- **Cafes & Restaurants** — generate a quick audit sheet you can print or share
- **Freelancers & Helpers** — give local shop owners a plain-English checklist without expensive tools

---

## Screenshot

> `![Local SEO Audit Kit screenshot](docs/screenshot.png)`
> *(Placeholder — add a screenshot of your audit report here after running locally.)*

---

## Quick Start (One Command)

**Requirement:** Python 3.9+ (zero third-party packages needed).

```bash
python server.py
```

*(On macOS/Linux you may need `python3 server.py`.)*

Then open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.

---

## Features (v0.1.0)

### 1. Business Intake
- Enter your **business name**, **website URL**, **city**, and **category**.

### 2. Polite Single-Page Website Checks
Makes **one polite GET request** to the URL you enter (10s timeout, 2 MB cap, public hosts only) and checks:
- **HTTPS Connection** — confirms the page loads securely over HTTPS
- **Title Tag** — checks presence, length (30–60 chars), and city mention hint
- **Meta Description** — checks presence, length (110–160 chars), and duplicate-title warning
- **H1 Heading** — verifies one clear primary `<h1>` heading
- **Image Alt Text** — counts images missing `alt` attributes or text (plus missing `width`/`height` hint)
- **Mobile Viewport** — checks `<meta name="viewport">` includes `width=device-width`
- **Page Size Hints** — reports raw HTML size, external script count, stylesheet count, and image count

### 3. Google Business Profile Manual Checklist
Interactive checkboxes across six high-impact local areas:
- **Categories** — accurate primary category and relevant secondary categories
- **Photos** — at least 10 real photos and recent uploads
- **Reviews** — replying to recent reviews and honest review-request habits
- **Posts** — recent update, offer, or event post
- **Hours** — regular and holiday hours verified
- **NAP Consistency** — Name, Address, Phone match across GBP and website, plus working links

### 4. Honest, Prioritized Report
- Transparent **Website SEO** score, **GBP Checklist** score, and **50/50 Overall Score**
- Clear split: **What Looks Good** vs. **What to Fix** (sorted `High` → `Medium` → `Low`)
- Any item that cannot be measured is clearly marked **`Check nahi ho paya`** — never guessed

### 5. Download & Print
- **Download HTML** — exports a self-contained, offline-safe HTML report
- **Print / Save PDF** — clean print stylesheet with buttons and form controls hidden

---

## Honest Limitations

- Fetches **only the single raw HTML page** you enter — it does not crawl other pages, download images/fonts, or execute JavaScript.
- Client-rendered (SPA) pages may show incomplete results; a notice is displayed when little body text is present.
- Does **not** check live Google Map Pack rankings, backlinks, CrUX/Core Web Vitals field data, or private GBP Insights.
- Blocks localhost and private/internal IP addresses for safety.

---

## Running Tests

```bash
python -m unittest test_audit.py
```

---

## Contributing

Contributions that keep the tool simple, honest, and dependency-free are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

- Found a bug? Use the [Bug Report](.github/ISSUE_TEMPLATE/bug_report.md) template.
- Have an idea? Use the [Feature Request](.github/ISSUE_TEMPLATE/feature_request.md) template.

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for release notes.

---

## Maintainer & License

Maintained by **Himanshu Patel** ([@himanshuchaudhary9998](https://github.com/himanshuchaudhary9998)).

Licensed under the [MIT License](LICENSE).
