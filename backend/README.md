# SignalCare Backend

FastAPI implementation for tap-first clinical intake, R1-R7 draft rules, instruction cards, WebSockets, MongoDB persistence, and provider adapters.

## Run locally

```powershell
cd backend
python -m pip install -r requirements.txt
$env:PYTHONPATH = (Get-Location).Path
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs`.

## Environment variables

Copy `.env.example` to `.env` (already gitignored) and supply rotated credentials locally. Never commit real credentials or API keys.

- `ENVIRONMENT`: `development` or `production`
- `MONGODB_URI`: MongoDB Atlas connection string
- `DATABASE_NAME`: MongoDB database name (default `signalcare`)
- `JWT_SECRET_KEY`: HS256 secret for Bearer JWT authentication (mandatory in `production`)
- `JWT_ACCESS_TOKEN_MINUTES`: access-token lifetime in minutes (default `480`, maximum `1440`)
- `ENABLE_DEVELOPMENT_TOKEN`: explicitly enables the development-only `/auth/token` endpoint (default `false`; never enable in production)
- `ALLOWED_ORIGINS`: Comma-separated CORS origins
- `GNANI_API_KEY`, `GNANI_BASE_URL`, `GNANI_WS_URL`: Gnani Vachana STT proxy
- `FEATHERLESS_API_KEY`, `FEATHERLESS_BASE_URL`, `FEATHERLESS_MODEL`: Optional FeatherlessAI instruction drafter
- `ADAPTION_API_KEY`, `ADAPTION_BASE_URL`: Adaption AI text-corpus adapter

## Database modes

- Set `MONGODB_URI` to connect to MongoDB Atlas (24-hour TTL indexes are ensured at startup).
- If `MONGODB_URI` is absent or unavailable at startup, the backend falls back to an in-memory store for local testing. In-memory state is not persistent and must not be used for production.

## Security headers

- Until `JWT_SECRET_KEY` is configured in `development`, role checks accept `X-Role: patient|staff|doctor|admin`.
- The development token endpoint is disabled by default and requires `ENABLE_DEVELOPMENT_TOKEN=true` as well as a non-production environment.
- When `JWT_SECRET_KEY` is configured (or when `ENVIRONMENT=production`), `Authorization: Bearer <token>` is required on protected REST endpoints. Access tokens default to eight hours; the configured lifetime is returned as `expiresIn` and expired tokens require a fresh login (there is no refresh-token endpoint).
- `POST /auth/login` authenticates an existing user. Public `POST /auth/register` creates patient accounts only; clinician, staff, and admin accounts must be provisioned through an authorized administrative process.
- `GET /auth/me` validates the current access token and returns its role and subject.
- Browser clients should request `POST /auth/ws-ticket` with a session ID and connect to `/ws/sessions/{sessionId}?ticket=<ticket>`. Tickets are signed, session-scoped, and valid for 60 seconds. WebSocket routes still accept `?token=<jwt>` for existing clients, but long-lived access tokens should not be placed in URLs.
- The STT WebSocket accepts clinician, staff, and admin roles only; patient session sockets remain scoped to the session owner.

## Provider status

Gnani, Featherless, and Adaption live endpoints are used only when valid credentials are configured. Rule-based instruction drafting and typed/browser transcripts remain functional without external providers.
