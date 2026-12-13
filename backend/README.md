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
- `ALLOWED_ORIGINS`: Comma-separated CORS origins
- `GNANI_API_KEY`, `GNANI_BASE_URL`, `GNANI_WS_URL`: Gnani Vachana STT proxy
- `FEATHERLESS_API_KEY`, `FEATHERLESS_BASE_URL`, `FEATHERLESS_MODEL`: Optional FeatherlessAI instruction drafter
- `ADAPTION_API_KEY`, `ADAPTION_BASE_URL`: Adaption AI text-corpus adapter

## Database modes

- Set `MONGODB_URI` to connect to MongoDB Atlas (24-hour TTL indexes are ensured at startup).
- If `MONGODB_URI` is absent or unavailable at startup, the backend falls back to an in-memory store for local testing. In-memory state is not persistent and must not be used for production.

## Security headers

- Until `JWT_SECRET_KEY` is configured in `development`, role checks accept `X-Role: patient|staff|doctor|admin`.
- When `JWT_SECRET_KEY` is configured (or when `ENVIRONMENT=production`), `Authorization: Bearer <token>` is required on REST endpoints and `?token=<jwt>` (or Bearer header) on WebSockets.

## Provider status

Gnani, Featherless, and Adaption live endpoints are used only when valid credentials are configured. Rule-based instruction drafting and typed/browser transcripts remain functional without external providers.
