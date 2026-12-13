# SIGNAL CARE Production Test Report

**Audit date:** 2026-12-13

**Scope:** Production-only, non-destructive audit requested in the provided specification
**Decision:** **INCONCLUSIVE - LIMITED READ-ONLY ACCESS; AUTHENTICATED TEST ACCESS MISSING**

## 1. Executive summary

The user has now provided the production frontend and backend origins. Limited read-only checks were made: the Vercel homepage loaded, in-app patient and clinician navigation reached their login screens, the backend health and OpenAPI endpoints responded, and an unauthenticated `/auth/me` request returned 401. Direct Vercel navigation to `/patient` and `/doctor/login` returned 404. The health response also reported `environment: development`, although the checked-in Render blueprint specifies `production`.

No production credentials were supplied. No login, token issuance, session/data route, WebSocket, provider, or database write/read workflow was attempted. Read-only observations do not establish that the deployed version matches the checked-in source. Local changes now add a Vercel SPA rewrite and an explicit default-off development-token guard, but these changes have not been deployed.

The primary blocker is missing production and authorized test access. Static inspection also found a critical account-provisioning concern and a database-degraded-mode concern; see [Security audit](#13-security-audit). Neither was exercised against a deployed service.

## 2. Production URLs and environment

| Variable | Availability | Value |
|---|---|---|
| `PRODUCTION_FRONTEND_URL` | Provided | `https://hackodisha-6-0.vercel.app/` |
| `PRODUCTION_BACKEND_URL` | Provided | `https://hackodisha-6-0.onrender.com/` |
| `PRODUCTION_API_URL` | Provided | `https://hackodisha-6-0.onrender.com/` |
| `PRODUCTION_WS_URL` | Missing | No WebSocket origin was explicitly supplied |
| `TEST_MODE` | Missing | Not provided |
| `TEST_USER_EMAIL` | Missing | Not provided |
| `TEST_USER_PASSWORD` | Missing | Not provided |
| `TEST_PATIENT_SESSION_ID` | Missing | Not provided |
| `TEST_DOCTOR_SESSION_ID` | Missing | Not provided |

The frontend and backend URLs above were supplied by the user. No WebSocket origin was inferred.

`backend/.env` exists locally. Only its variable names were inspected; its values were withheld and were not used for production testing. `frontend/.env` is absent. The existing modified `frontend/.env.example` was left untouched.

## 3. Status definitions and summary

- **PASS:** Executed and met the expected result.
- **FAIL:** Executed and did not meet the expected result.
- **PARTIAL:** A health signal was observed, but it does not prove the full underlying behavior.
- **BLOCKED:** Could not execute because required production URLs, credentials, or fixtures were unavailable.
- **NOT EXECUTED:** Would require a production write or data change without authorization.
- **NOT APPLICABLE:** Does not apply to this system.

| Summary | Count |
|---|---:|
| Total planned checks in this report | 136 (includes one added deep-link check) |
| Passed | 7 |
| Failed | 1 |
| Partial | 1 |
| Blocked | 96 |
| Not executed - production writes/token issuance not authorized | 31 |
| Not applicable | 0 |

**Observed checks:** 9 (7 pass, 1 fail, 1 partial). The remaining 127 checks are blocked or not executed. This is not a production-readiness certification.

## 4. Frontend testing (20 checks)

The homepage and client-side routes were opened in a production browser. No credentials were submitted.

| # | Check | Status | Evidence / reason |
|---:|---|---|---|
| 1 | Production homepage availability and HTTPS | PASS | Homepage loaded at the provided HTTPS origin |
| 2 | Blank screen and essential asset loading | PASS | Browser rendered the homepage and client application |
| 3 | JavaScript runtime and console errors | BLOCKED | Browser console was not captured |
| 4 | Internal navigation and primary calls to action | PASS | In-app patient and clinician links navigated to their login screens |
| 5 | Footer and section links | BLOCKED | Links not tested |
| 6 | Desktop layout and overflow | BLOCKED | Layout measurements not performed |
| 7 | Tablet layout and overflow | BLOCKED | Viewport not tested |
| 8 | Mobile layout, text and touch targets | BLOCKED | Viewport not tested |
| 9 | Patient kiosk entry and welcome screen | PASS | In-app navigation reached the patient welcome screen |
| 10 | Consent screen and decline behavior | BLOCKED | Authenticated patient flow was not tested |
| 11 | Camera permission grant/denial handling | BLOCKED | No production browser or authorized camera test |
| 12 | Manual symptom selection | NOT EXECUTED | Would create production session/event data |
| 13 | Slot confirmation, correction and removal | NOT EXECUTED | Would mutate production clinical-intake data |
| 14 | Additional patient information | NOT EXECUTED | Would create production patient data |
| 15 | Final review, submission and waiting state | NOT EXECUTED | Submission would create production data |
| 16 | Doctor login and authentication behavior | BLOCKED | Clinician login screen is reachable via in-app navigation; authentication requires an authorized test account |
| 17 | Dashboard, session list and session detail | BLOCKED | No approved session ID or clinician credentials |
| 18 | Report, alert and communication display | BLOCKED | No approved session ID or clinician credentials |
| 19 | Instruction approval, acknowledgement and logout | NOT EXECUTED | Approval/acknowledgement can mutate production records |
| 20 | Direct navigation and refresh on client-side routes | FAIL | Direct `/patient` and `/doctor/login` requests returned Vercel 404, although in-app navigation worked. A local SPA rewrite was added but is not deployed. |

## 5. REST API inventory and testing matrix

The following inventory was derived from local FastAPI route declarations. The production `/openapi.json` document was fetched, but no complete route-by-route comparison or protected behavior check was performed.

`BLOCKED` means required credentials or an approved fixture were unavailable. `NOT EXECUTED` means a request could mint credentials, modify records, or invoke a provider and was intentionally not sent.

| Method | Local route | Status |
|---|---|---|
| POST | `/auth/token` | NOT EXECUTED - token minting intentionally not attempted |
| POST | `/auth/register` | NOT EXECUTED |
| POST | `/auth/login` | BLOCKED |
| GET | `/auth/me` | PASS - unauthenticated request returned 401 |
| GET | `/sessions` | BLOCKED |
| POST | `/sessions` | NOT EXECUTED |
| GET | `/sessions/{session_id}` | BLOCKED |
| GET | `/sessions/{session_id}/status` | BLOCKED |
| PATCH | `/sessions/{session_id}` | NOT EXECUTED |
| POST | `/sessions/{session_id}/consent` | NOT EXECUTED |
| POST | `/sessions/{session_id}/close` | NOT EXECUTED |
| GET | `/sessions/{session_id}/audit` | BLOCKED |
| POST | `/sessions/{session_id}/slots` | NOT EXECUTED |
| GET | `/sessions/{session_id}/slots` | BLOCKED |
| PATCH | `/sessions/{session_id}/slots/{slot_id}` | NOT EXECUTED |
| POST | `/sessions/{session_id}/slots/{slot_id}/confirm` | NOT EXECUTED |
| DELETE | `/sessions/{session_id}/slots/{slot_id}` | NOT EXECUTED |
| POST | `/sessions/{session_id}/events` | NOT EXECUTED |
| GET | `/sessions/{session_id}/events` | BLOCKED |
| WS | `/ws/sessions/{session_id}` | BLOCKED |
| GET | `/rules` | BLOCKED |
| POST | `/sessions/{session_id}/rules/evaluate` | NOT EXECUTED |
| POST | `/sessions/{session_id}/report` | NOT EXECUTED |
| GET | `/sessions/{session_id}/report` | BLOCKED |
| POST | `/sessions/{session_id}/report/review` | NOT EXECUTED |
| POST | `/sessions/{session_id}/report/readout` | NOT EXECUTED |
| GET | `/sessions/{session_id}/instructions` | BLOCKED |
| POST | `/sessions/{session_id}/instructions/draft` | NOT EXECUTED |
| POST | `/sessions/{session_id}/instructions/approve` | NOT EXECUTED |
| POST | `/sessions/{session_id}/instructions/{card_id}/ack` | NOT EXECUTED |
| GET | `/sessions/{session_id}/notes` | BLOCKED |
| POST | `/sessions/{session_id}/notes` | NOT EXECUTED |
| POST | `/sessions/{session_id}/speech/transcript` | NOT EXECUTED |
| GET | `/providers/status` | BLOCKED |
| POST | `/providers/adaption/regression` | BLOCKED |
| WS | `/ws/stt/{session_id}` | BLOCKED |
| GET | `/sessions/{session_id}/alerts` | BLOCKED |
| POST | `/sessions/{session_id}/alerts/{alert_id}/ack` | NOT EXECUTED |
| GET | `/health` | PASS - returned `status: ok`, `database: mongodb`, `environment: development` |
| GET | `/openapi.json` | PASS - OpenAPI document returned |
| GET | `/docs` | BLOCKED |
| GET | `/redoc` | BLOCKED |

The ten cross-cutting checks for role/ownership authorization, request validation, boundary values, invalid IDs, unsupported methods, detailed response structure, error behavior, and response timing remain **BLOCKED**. Only the missing-token behavior of `/auth/me` was checked; it returned 401. No credentials were supplied.

## 6. MongoDB and persistence (8 checks)

The health endpoint reports `database: mongodb`, but production persistence and database reads/writes were not exercised. No direct database connection was attempted.

1. Database connectivity and actual MongoDB health (PARTIAL: health reports MongoDB; persistence was not independently verified).
2. Session persistence and retrieval.
3. Clinical slot persistence and consistency.
4. Report persistence, timestamp and null-field consistency.
5. Instruction persistence and approval state.
6. Alert and audit consistency.
7. Missing/unexpected null values and duplicate records.
8. Deployed TTL index configuration.

Local source defines TTL indexes, but deployed index presence and TTL behavior were not verified. Local source also has an in-memory fallback; see [Finding F-2](#finding-f-2-database-degraded-mode-can-look-healthy).

## 7. WebSocket testing (8 behavior checks)

All checks are **BLOCKED**. No WebSocket URL, test token, or dedicated test session was provided. No event was sent.

1. Session WebSocket authentication and connection.
2. STT WebSocket authentication and connection.
3. Session isolation.
4. Event schema, sequence number and timestamp format.
5. Invalid payload handling and connection closure.
6. Duplicate/replay behavior.
7. Reconnection behavior.
8. Event delivery latency and timing.

## 8. Rule engine and clinical reports (10 checks)

All checks are **BLOCKED** because no approved synthetic fixture or isolated test session was supplied. No emergency rule was evaluated and no alert was triggered.

1. Confirmed versus unconfirmed slot handling.
2. Slot provenance.
3. R1-R7 rule evaluation.
4. Severity mapping.
5. Duplicate alert protection.
6. Emergency event delivery.
7. Confirmed-only report summary.
8. Missing-information handling.
9. Report generation.
10. Report retrieval.

No rule is marked verified from production evidence.

## 9. Gnani Vachana STT (3 checks)

All checks are **BLOCKED**. No production provider status endpoint, safe synthetic audio, or authorized provider test was available. No audio was uploaded.

1. Provider connectivity and authentication.
2. Streaming initialization and audio format.
3. Transcript response, timeout, error and fallback behavior.

## 10. FeatherlessAI (3 checks)

All checks are **BLOCKED**. No production provider status endpoint or safe authorized transcript test was available. No provider request was made.

1. Provider connectivity and model availability.
2. Structured response and JSON handling.
3. Timeout/fallback and instruction validation, including dosage/timing checks.

## 11. Adaption integration (1 check)

**BLOCKED.** The local source exposes a parser-regression route and a provider status contract, but neither was requested in production. No external Adaption endpoint was inferred or contacted. Production connectivity, authentication and response behavior remain unverified.

## 12. End-to-end workflows (4 checks)

All four workflows are **NOT EXECUTED - DESTRUCTIVE ACTION NOT AUTHORIZED**. They require creating or mutating session, slot, report, alert, transcript, instruction, or acknowledgement data. No production records were created or changed.

| Flow | Status | Unverified stages |
|---|---|---|
| A - Patient intake | NOT EXECUTED | Session creation through clinician dashboard |
| B - Emergency detection | NOT EXECUTED | Rule evaluation through alert delivery |
| C - Doctor instructions | NOT EXECUTED | Transcript/provider through patient acknowledgement |
| D - Live synchronization | NOT EXECUTED | Event publication and delivery in both directions |

## 13. Security audit

### Production checks

Limited read-only production checks confirmed the HTTPS homepage responds, the backend health and OpenAPI endpoints are reachable, and unauthenticated `GET /auth/me` returns 401. Authentication with valid credentials, role authorization, session ownership, CORS behavior, sensitive-data exposure, validation, upload limits, WebSocket authentication, and rate-limit behavior remain **BLOCKED**. No token issuance, session listing, penetration, brute-force, data-extraction, or destructive test was attempted.

### Observed and static findings (deployment not fully confirmed)

#### Finding F-1 - Privileged self-registration behavior is unverified in the deployed build

- **Severity:** CRITICAL if this route is enabled in the deployed build.
- **Evidence:** The local `POST /auth/register` route now rejects every role except `patient`; regression tests cover doctor, staff, and admin roles. The deployed OpenAPI document lists the route, but its role behavior was not tested because registration would create a production account.
- **Impact:** The earlier local implementation allowed self-selected privileged roles. The current local fix does not prove that the deployed build has the restriction.
- **Test status:** NOT EXECUTED - attempting registration would create a production account. No request was made.
- **Recommendation:** Keep public registration patient-only; assign elevated roles only through an authenticated, controlled provisioning process. Verify in isolated staging before any production registration test.

#### Finding F-2 - Database startup failure falls back to in-memory storage

- **Severity:** HIGH reliability/data-integrity risk if this occurs in production.
- **Evidence:** Startup catches a database exception and continues ([application lifespan](backend/app/main.py#L18-L27)). The health handler can return `status: ok` while reporting `database: memory` ([health handler](backend/app/main.py#L61-L69)).
- **Impact:** A process can appear available while writes are not persistent. The observed health response currently reports `database: mongodb`, so memory fallback was not observed; persistence was not independently verified.
- **Test status:** PARTIAL - health response fetched; no database read/write test or logs.
- **Recommendation:** Require an explicit healthy persistent database for production readiness and alert on degraded status. Verify the deployed health response and startup logs.

#### Finding F-3 - Reported production environment is `development`

- **Severity:** HIGH until the deployed environment and development-token policy are confirmed.
- **Evidence:** The live `/health` response reports `environment: development`; the checked-in [`backend/render.yaml`](backend/render.yaml) specifies `ENVIRONMENT=production`. The unauthenticated `/auth/me` request returned 401, but no request was made to `/auth/token`. The deployed OpenAPI document lists `/auth/token`.
- **Risk:** If the deployed code matches the earlier implementation, a development environment could enable the role-selectable development token endpoint. This potential was not exercised. The local code now requires `ENABLE_DEVELOPMENT_TOKEN=true` in addition to a non-production environment; the checked-in Render blueprint explicitly sets it to `false`.
- **Recommendation:** Verify the actual Render environment settings and deployment revision. Keep `ENVIRONMENT=production`, `JWT_SECRET_KEY` configured, and `ENABLE_DEVELOPMENT_TOKEN=false`. Redeploy the local hardening before treating the endpoint as safe.

#### Finding F-4 - Vercel direct SPA routes return 404

- **Severity:** MEDIUM usability/deployment issue.
- **Evidence:** In-app navigation from the homepage reaches `/patient` and `/doctor/login`, but direct requests to those client-side routes return Vercel 404. The local [`frontend/vercel.json`](frontend/vercel.json) now rewrites routes to `index.html`; this change is not deployed.
- **Impact:** Deep links, bookmarks, and page refreshes on client-side routes fail even though navigation inside the loaded app works.
- **Recommendation:** Deploy the rewrite with the Vercel project rooted at `frontend`, then verify direct route loads and refreshes.

#### Other production configuration checks not verified

- Local CORS defaults are localhost origins ([settings](backend/app/core/config.py#L27)); the production allowlist was not read or tested.
- The production OpenAPI document is publicly reachable. This was recorded as availability only; protected route behavior was not tested beyond the unauthenticated `/auth/me` 401.
- No production bundle was scanned for credentials, and no production error logs were available.
- The backend `.env` exists locally; its values were withheld and not used. No credentials or tokens were printed in this report.

## 14. Performance and responsiveness (8 checks)

All checks are **BLOCKED**. The page and health endpoint were reachable, but no performance timings were recorded. No load or stress test was run.

1. Homepage load.
2. Dashboard load.
3. Session retrieval.
4. Report retrieval.
5. API response-time baseline.
6. WebSocket connection time.
7. Event delivery latency.
8. STT/LLM initialization and response time.

Desktop, tablet, and mobile production rendering could not be observed.

## 15. Browser console and network audit (5 checks)

The production homepage and in-app navigation were observed in a browser. Detailed console, CORS, and WebSocket inspection remains **BLOCKED**; direct client-route requests produced the Vercel 404 documented in check 20 and finding F-4.

1. JavaScript console errors.
2. Failed essential asset/API requests and HTTP status codes.
3. CORS failures.
4. WebSocket failures.
5. Mixed content, redirects, and authentication errors.

Production URL and route observations are recorded above; console, CORS, WebSocket, and mixed-content results remain uncollected.

## 16. Failed tests

One production routing check failed: direct `/patient` and `/doctor/login` requests returned Vercel 404. The unauthenticated `/auth/me` check returned the expected 401. No protected login, data, or WebSocket workflow was run. Findings F-1 and F-3 remain deployment-dependent and are not confirmed as exploitable deployed behavior.

## 17. Recommendations and retest prerequisites

1. Deploy the Vercel SPA rewrite and verify `/patient`, `/patient/login`, and `/doctor/login` by direct navigation and refresh.
2. Verify Render's actual environment matches `backend/render.yaml`: `ENVIRONMENT=production`, `ENABLE_DEVELOPMENT_TOKEN=false`, and the required JWT/database settings.
3. Provide authorized synthetic patient and clinician test accounts through a secure method, plus approved synthetic session IDs. Do not send real patient credentials or data.
4. Re-run read-only checks first. Perform production writes only against an explicitly approved isolated test tenant/session.
5. Confirm the production service fails safely when MongoDB is unavailable and verify persistence using an approved synthetic fixture.
6. Supply provider test access and synthetic audio/transcript fixtures only if Gnani, FeatherlessAI, or Adaption tests are required.

## 18. Final production readiness assessment

**INCONCLUSIVE - LIMITED READ-ONLY EVIDENCE; DEPLOYMENT FINDINGS AND AUTHENTICATED WORKFLOWS REMAIN UNVERIFIED**

The homepage and in-app login routes respond, `/auth/me` rejects a missing token, and the health endpoint reports MongoDB. However, Vercel deep links fail, the backend health endpoint reports `environment: development` contrary to the checked-in Render blueprint, and no authorized account was supplied. Database persistence, authenticated workflows, WebSockets, providers, performance, and deployed registration/token-issuance behavior remain unverified. No blocked or not-executed test has been counted as passed.
