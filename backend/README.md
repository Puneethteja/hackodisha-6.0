# SignalCare Backend

FastAPI implementation for tap-first clinical intake, R1-R7 draft rules, instruction cards, WebSockets and provider adapters.

## Run locally

```powershell
cd backend
python -m pip install -r requirements.txt
$env:PYTHONPATH = (Get-Location).Path
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs`.

## Database modes

- Set `MONGODB_URI` to connect to MongoDB Atlas.
- If it is absent or unavailable at startup, the backend uses an in-memory store for local testing. In-memory state is not persistent and must not be used for production.
- Database credentials and provider keys come only from environment variables.

## Security headers

Until `JWT_SECRET_KEY` is configured, development role checks accept `X-Role: patient|staff|doctor|admin`. When JWT is configured, send `Authorization: Bearer <token>`.

## Provider status

Gnani, Featherless and Adaption are not claimed live until credentials are configured and integration-tested. Rule-based instruction drafting and typed transcripts remain functional without providers.
