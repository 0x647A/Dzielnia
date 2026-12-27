# Dzielnia: a neighbourhood item sharing app

Dzielnia is a web app for lending things (tools, books, equipment) between
neighbours. Users browse the items and request them for chosen dates. An
administrator approves or rejects the requests. The interface is in Polish and
English.

The name is a Polish play on words. It mixes *dzielić się* (to share) and
*dzielnica* (neighbourhood).

The pages are rendered on the server with Jinja2. HTMX is used for a few
dynamic actions, like cancelling a reservation without reloading the page.
HTMX and the compiled Tailwind CSS are stored in the repository, so the app
does not load anything from a CDN.

## Features

- Login with email and password. Two roles: user and administrator.
- Item list with a category filter (tools, books, other) and an item page.
- Reservation requests with date checks (no past dates, the start date cannot
  be after the end date).
- Only approved reservations block an item. When the admin approves a request,
  the app checks again that it does not overlap another approved reservation.
- "My reservations" page, where users can cancel pending and approved requests.
- Admin panel:
  - items: add, edit, delete, name and description in Polish and English,
    optional HTTPS image URL,
  - reservations: approve or reject, history with pagination,
  - users: add, edit, delete, set the role and a new password. The app does
    not allow deleting the last administrator.
- PL/EN language switch and dark mode.

## Tech stack

FastAPI, SQLAlchemy 2, Alembic, SQLite, Jinja2, HTMX 2.0.3, Tailwind CSS 3.4
(prebuilt), bcrypt, slowapi, pytest, uv.

## Security

- Passwords are hashed with bcrypt. For an unknown email the login still runs
  a bcrypt check, so the response time does not show which accounts exist.
- Every POST, PUT, PATCH and DELETE request needs a CSRF token.
- Each login starts a new session. Logging out or changing the password
  makes all existing sessions of that user invalid.
- Login is limited to 5 attempts per minute per IP address.
- Security headers and a Content Security Policy on every response. The API
  docs (`/docs`, `/openapi.json`) are turned off.
- `SECRET_KEY` is required when `HTTPS_ONLY=true`.

## How to run

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env              # set SECRET_KEY before using it in production
uv sync                           # install dependencies (needs internet once)
uv run python seed.py             # optional: demo users and items
uv run uvicorn main:app --reload
```

Open <http://localhost:8000>. Database migrations (Alembic) run automatically
when the app starts.

### Configuration

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | auto-generated `.secret_key` file (development only) | Signs the session cookies |
| `DATABASE_URL` | `sqlite:///./inventory.db` | SQLAlchemy database URL |
| `HTTPS_ONLY` | `false` | Secure cookies; requires `SECRET_KEY` |
| `TRUST_PROXY` | `false` | Use `X-Forwarded-For` for the rate limit (only behind a trusted proxy) |

### Demo accounts

`seed.py` creates these accounts. The passwords are public, so use them only on
your own computer. The script does not run when `HTTPS_ONLY=true`.

| Role | Email | Password |
|---|---|---|
| Admin | admin@home.local | admin1234 |
| User | anna@home.local | user1234 |
| User | piotr@home.local | user1234 |

## Tests

```bash
cd backend
uv run pytest
```

The tests use an in-memory SQLite database. One test runs all Alembic
migrations on a temporary file and compares the result with the models.
The tests also run in GitHub Actions on every push to `main` and on pull
requests.

## Translations

The texts are in `backend/locales/pl.json` and `backend/locales/en.json`. Item
names and descriptions can have an English version. If it is empty, the Polish
text is shown.

To add a language:

1. Copy `en.json` to `locales/xx.json` (ISO 639-1 code) and translate it.
2. Add `"xx"` to `SUPPORTED_LANGS` in `backend/i18n.py`.
3. Add a button to the language switch in `backend/templates/base.html`.

## Changing the styles

If you add new Tailwind classes to the templates, rebuild the CSS with the
standalone Tailwind CLI (the binary is in `.gitignore`):

```bash
cd backend
# macOS Apple Silicon (for other systems see the Tailwind v3.4.17 release page)
curl -sLo tailwindcss https://github.com/tailwindlabs/tailwindcss/releases/download/v3.4.17/tailwindcss-macos-arm64
chmod +x tailwindcss
./tailwindcss -i input.css -o static/styles.css --minify
```

## Project structure

```
backend/
  main.py          FastAPI app, middleware, startup migrations
  auth.py          passwords, sessions, CSRF
  database.py      SQLAlchemy engine and session, Alembic runner
  models.py        User, Item, Reservation
  config.py        template rendering with translations
  i18n.py          translation loader
  limiter.py       login rate limit
  seed.py          demo data
  routers/         auth, items, reservations, admin, lang
  migrations/      Alembic migrations
  templates/       Jinja2 templates
  static/          htmx.min.js, compiled styles.css
  locales/         pl.json, en.json
  tests/           pytest tests
```

## Limitations

- SQLite and an in-memory rate limiter: the app is designed for one server process.
- Item images are external HTTPS links, so they need an internet connection.
- No email notifications.

## License

MIT, see [LICENSE](LICENSE).
