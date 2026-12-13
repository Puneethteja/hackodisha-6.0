# SIGNAL CARE Production Bugfix Report

## Status

Local authentication fixes are implemented and verified. The deployed production root cause and behavior remain **unconfirmed** because production URLs and authorized test accounts were not available. No production requests, deployments, commits, or pushes were made.

## Changes made

- Centralized HS256 token creation and added `JWT_ACCESS_TOKEN_MINUTES` (default: 480 minutes; accepted range: 1-1440). Existing eight-hour expiry was preserved; there is no refresh-token endpoint, so users must sign in again after expiry.
- Added username/password login for patient and clinician flows using `/auth/login`. Patient self-registration remains available, while public registration now rejects doctor, staff, and admin roles. Clinician accounts must be provisioned by an authorized administrator.
- Validated persisted clinician tokens through `/auth/me`. Invalid or expired tokens are cleared and routed back to sign-in; 403 permission errors are surfaced without discarding the token; transient network errors preserve the token and allow retry.
- Added auth-expiry synchronization across tabs and prevented the frontend from silently using localhost when a production API base URL is missing.
- Added signed, session-scoped WebSocket tickets via `POST /auth/ws-ticket`, valid for 60 seconds. Browser WebSocket connections use the ticket rather than the long-lived access token. Existing `?token=` connections remain supported for compatibility. STT WebSockets now reject patient-role connections.
- Limited WebSocket reconnect attempts and retry behavior to avoid rapid, unbounded connection loops.
- Updated backend and frontend READMEs with the authentication and deployment requirements.

## Verification

- Backend: `python -m pytest -q` — **27 passed**.
- Frontend: `npm test` — **14 passed across 3 test files**.
- Frontend TypeScript check: `npm run typecheck` — passed.
- Production frontend build: `npm run build` — passed. Vite still reports the existing large optional recognition chunk warning.
- Local browser smoke test used synthetic mocked login and `/auth/me` responses: patient welcome -> login -> consent; clinician login -> workspace; a valid session survived page refresh; a simulated 401 cleared the token and returned to sign-in. These checks did not contact production.
- MongoDB Atlas, external speech/AI providers, deployed REST/WebSocket endpoints, and real production accounts were not tested.

## Production follow-up required

Provide the authorized production frontend, API, and WebSocket origins plus test patient and clinician accounts. Then validate deployment configuration, CORS, the shared `JWT_SECRET_KEY` across backend instances, clock synchronization, login/expiry behavior, and WebSocket ticket connections against the deployed environment. Until then, do not treat any production root cause as confirmed.

## Safety

The existing user modification to `frontend/.env.example` and the prior `PRODUCTION_TEST_REPORT.md` were preserved. No production credentials were used, and no commit, push, or redeploy was performed.
