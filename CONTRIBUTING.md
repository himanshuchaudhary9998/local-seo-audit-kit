# Contributing to Local SEO Audit Kit

Thanks for helping make local SEO simpler and more honest for small businesses!

## Core Principles

Every contribution must follow these rules:

- **No scraping** — do not scrape Google Maps, search results, or third-party directories.
- **No paid APIs or logins** — keep the tool free and runnable locally with zero keys.
- **Polite single-page checks** — fetch only the single public URL entered by the user.
- **No fake data** — if a check cannot be verified, report it honestly as `Check nahi ho paya`.
- **Keep it simple** — prefer Python/HTML/CSS/JS standard features over adding dependencies.

## How to Run Locally

```bash
python server.py
```

Open `http://127.0.0.1:8000` in your browser.

## Running Tests

```bash
python -m unittest test_audit.py
```

## Making Changes

1. Open an issue first for larger changes using the templates in `.github/ISSUE_TEMPLATE/`.
2. Keep pull requests small and focused on one fix or improvement.
3. Add a brief comment above new major functions explaining what they do.
4. Run `python -m unittest test_audit.py` and verify the UI manually before submitting.
5. Update `CHANGELOG.md` for user-visible changes.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
