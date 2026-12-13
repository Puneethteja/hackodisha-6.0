# SIGNAL CARE Production Bugfix Report

## Status

The user supplied the production frontend and backend URLs. Read-only checks confirmed that the Vercel homepage and in-app login screens load, unauthenticated `/auth/me` returns 401, and backend health reports MongoDB. Two deployment issues were observed: direct Vercel client-route requests return 404, and backend health reports `environment: development` although the checked-in Render blueprint specifies `production`. Authenticated production behavior remains unverified because no authorized test accounts were supplied.

## Changes made

- Centralized HS256 token creation and added `JWT_ACCESS_TOKEN_MINUTES` (default: 480 minutes; accepted range: 1-1440). Existing eight-hour expiry was preserved; there is no refresh-token endpoint, so users must sign in again after expiry.
- Added username/password login for patient and clinician flows using `/auth/login`. Patient self-registration remains available, while public registration now rejects doctor, staff, and admin roles. Clinician accounts must be provisioned by an authorized administrator.
- Validated persisted clinician tokens through `/auth/me`. Invalid or expired tokens are cleared and routed back to sign-in; 403 permission errors are surfaced without discarding the token; transient network errors preserve the token and allow retry.
- Added auth-expiry synchronization across tabs and prevented the frontend from silently using localhost when a production API base URL is missing.
- Added signed, session-scoped WebSocket tickets via `POST /auth/ws-ticket`, valid for 60 seconds. Browser WebSocket connections use the ticket rather than the long-lived access token. Existing `?token=` connections remain supported for compatibility. STT WebSockets now reject patient-role connections.
- Limited WebSocket reconnect attempts and retry behavior to avoid rapid, unbounded connection loops.
- Added `ENABLE_DEVELOPMENT_TOKEN`, defaulting to `false`; `/auth/token` now requires explicit opt-in and a non-production environment. The Render blueprint explicitly sets the flag to `false`.
- Added a Vercel SPA rewrite so direct navigation and refreshes can resolve client-side routes. This is a local change and requires deployment to fix the observed 404s.
- Updated backend and frontend READMEs with the authentication and deployment requirements.

## Verification

- Backend: `python -m pytest -q` — **28 passed**.
- Frontend: `npm test` — **14 passed across 3 test files**.
- Frontend TypeScript check: `npm run typecheck` — passed.
- Production frontend build: `npm run build` — passed. Vite still reports the existing large optional recognition chunk warning.
- Local browser smoke test used synthetic mocked login and `/auth/me` responses: patient welcome -> login -> consent; clinician login -> workspace; a valid session survived page refresh; a simulated 401 cleared the token and returned to sign-in. These checks did not contact production.
- Production read-only checks: homepage and in-app patient/clinician login routes loaded; direct `/patient` and `/doctor/login` requests returned Vercel 404; `/health` reported `status: ok`, `database: mongodb`, and `environment: development`; `/openapi.json` returned; unauthenticated `/auth/me` returned 401.
- No production token issuance, login, session listing, WebSocket, provider, or database write was attempted.
- MongoDB persistence, external speech/AI providers, protected production API workflows, WebSockets, and real production accounts were not tested.

## Production follow-up required

Deploy the Vercel rewrite and verify direct routes; align the live Render environment with the checked-in production blueprint and confirm `ENABLE_DEVELOPMENT_TOKEN=false`. Provide authorized synthetic patient and clinician test accounts through a secure method to test login, expiry, ownership, and WebSocket behavior. Do not use real patient credentials or data. The live configuration mismatch and routing failure are confirmed observations; the broader deployed authentication root cause remains unconfirmed.

## Safety

The prior audit report was updated with the live read-only results. No credentials were used, no production data was created or changed, and no commit, push, or redeploy was performed.
