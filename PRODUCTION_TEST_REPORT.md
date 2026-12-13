# SIGNAL CARE Production Test Report

**Audit date:** 2026-12-13

**Scope:** Production-only, non-destructive audit requested in the provided specification
**Decision:** **INCONCLUSIVE - INSUFFICIENT TEST ACCESS**

## 1. Executive summary

No production endpoint could be tested. The process environment did not contain any of the four required production URLs, a test mode, test credentials, or dedicated test session IDs. No production HTTP request, browser session, WebSocket connection, provider request, or database operation was made.

Local source was inspected only to prepare an endpoint inventory and identify static concerns. That is not evidence that the deployed version has the same code or behavior. No application, configuration, dependency, database, or environment file was changed. No dependencies were installed. The only new file is this report.

The primary blocker is missing production and authorized test access. Static inspection also found a critical account-provisioning concern and a database-degraded-mode concern; see [Security audit](#13-security-audit). Neither was exercised against a deployed service.

## 2. Production URLs and environment

| Variable | Availability | Value |
|---|---|---|
| `PRODUCTION_FRONTEND_URL` | Missing | Not provided |
| `PRODUCTION_BACKEND_URL` | Missing | Not provided |
| `PRODUCTION_API_URL` | Missing | Not provided |
| `PRODUCTION_WS_URL` | Missing | Not provided |
| `TEST_MODE` | Missing | Not provided |
| `TEST_USER_EMAIL` | Missing | Not provided |
| `TEST_USER_PASSWORD` | Missing | Not provided |
| `TEST_PATIENT_SESSION_ID` | Missing | Not provided |
| `TEST_DOCTOR_SESSION_ID` | Missing | Not provided |

No production URL was inferred from source code, local configuration, or provider URLs. No URL was tested.

`backend/.env` exists locally. Only its variable names were inspected; its values were withheld and were not used for production testing. `frontend/.env` is absent. The existing modified `frontend/.env.example` was left untouched.

## 3. Status definitions and summary

- **PASS:** Executed and met the expected result.
- **FAIL:** Executed and did not meet the expected result.
- **BLOCKED:** Could not execute because required production URLs, credentials, or fixtures were unavailable.
- **NOT EXECUTED:** Would require a production write or data change without authorization.
- **NOT APPLICABLE:** Does not apply to this system.

| Summary | Count |
|---|---:|
| Total planned checks in this report | 135 |
| Passed | 0 |
| Failed | 0 |
| Blocked | 105 |
| Not executed - production writes not authorized | 30 |
| Not applicable | 0 |

**Executed production checks:** 0. **Pass percentage:** N/A (there were no executed production checks; blocked and not-executed checks are not counted as passes).

## 4. Frontend testing (19 checks)

No browser was opened against production because `PRODUCTION_FRONTEND_URL` was missing.

| # | Check | Status | Evidence / reason |
|---:|---|---|---|
| 1 | Production homepage availability and HTTPS | BLOCKED | No frontend URL |
| 2 | Blank screen and essential asset loading | BLOCKED | No frontend URL |
| 3 | JavaScript runtime and console errors | BLOCKED | No production browser session |
| 4 | Internal navigation and primary calls to action | BLOCKED | No frontend URL |
| 5 | Footer and section links | BLOCKED | No frontend URL |
| 6 | Desktop layout and overflow | BLOCKED | No production browser session |
| 7 | Tablet layout and overflow | BLOCKED | No production browser session |
| 8 | Mobile layout, text and touch targets | BLOCKED | No production browser session |
| 9 | Patient kiosk entry and welcome screen | BLOCKED | No frontend URL |
| 10 | Consent screen and decline behavior | BLOCKED | No frontend URL |
| 11 | Camera permission grant/denial handling | BLOCKED | No production browser or authorized camera test |
| 12 | Manual symptom selection | NOT EXECUTED | Would create production session/event data |
| 13 | Slot confirmation, correction and removal | NOT EXECUTED | Would mutate production clinical-intake data |
| 14 | Additional patient information | NOT EXECUTED | Would create production patient data |
| 15 | Final review, submission and waiting state | NOT EXECUTED | Submission would create production data |
| 16 | Doctor login and authentication behavior | BLOCKED | No frontend URL or authorized test credentials |
| 17 | Dashboard, session list and session detail | BLOCKED | No frontend URL or approved session ID |
| 18 | Report, alert and communication display | BLOCKED | No frontend URL or approved session ID |
| 19 | Instruction approval, acknowledgement and logout | NOT EXECUTED | Approval/acknowledgement can mutate production records |

## 5. REST API inventory and testing matrix

The following inventory was derived from local FastAPI route declarations. It is **not** a fetched production OpenAPI document. Every listed production route remains unverified.

`BLOCKED` means the read-only route/method check could not be made without a production URL. `NOT EXECUTED` means the operation could modify production records and no isolated test session or explicit write authorization was supplied. No request was sent.

| Method | Local route | Status |
|---|---|---|
| POST | `/auth/token` | BLOCKED |
| POST | `/auth/register` | NOT EXECUTED |
| POST | `/auth/login` | BLOCKED |
| GET | `/auth/me` | BLOCKED |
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
| GET | `/health` | BLOCKED |
| GET | `/openapi.json` | BLOCKED |
| GET | `/docs` | BLOCKED |
| GET | `/redoc` | BLOCKED |

The ten cross-cutting route checks for authentication failures, role/ownership authorization, required-field and type validation, invalid JSON, boundary values, invalid/nonexistent IDs, unsupported methods, response structure/content type, error behavior, and response timing are all **BLOCKED** because no production API URL or credentials were supplied. No HTTP status codes or response times were observed.

## 6. MongoDB and persistence (8 checks)

All checks are **BLOCKED**. No production health endpoint or read-only data API was reachable, and no direct database connection was attempted.

1. Database connectivity and actual MongoDB health.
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

Live HTTPS, authentication, authorization, session ownership, CORS, sensitive-data exposure, public docs, validation, upload limits, WebSocket authentication, and rate-limit behavior are **BLOCKED**. No production URL or token was available. No penetration, brute-force, data-extraction, or destructive test was attempted.

### Static source findings (deployment not confirmed)

#### Finding F-1 - Public self-registration accepts privileged roles

- **Severity:** CRITICAL if this route is enabled in the deployed build.
- **Evidence:** The local `POST /auth/register` route has no authentication dependency ([auth route](backend/app/api/routes/auth.py#L35)). Its request schema accepts `patient`, `doctor`, `staff`, and `admin` ([registration schema](backend/app/schemas/auth.py#L15)); the service persists the caller-supplied role ([auth service](backend/app/services/auth_service.py#L34)). The login flow issues a token containing the stored role.
- **Impact:** An unauthenticated caller may be able to self-register with a privileged role. This is a static code concern; production exposure and deployed behavior were not verified.
- **Test status:** NOT EXECUTED - attempting registration would create a production account. No request was made.
- **Recommendation:** Disable public privileged-role registration; assign elevated roles only through an authenticated, controlled provisioning process. Verify this in isolated staging before any production test.

#### Finding F-2 - Database startup failure falls back to in-memory storage

- **Severity:** HIGH reliability/data-integrity risk if this occurs in production.
- **Evidence:** Startup catches a database exception and continues ([application lifespan](backend/app/main.py#L18-L27)). The health handler can return `status: ok` while reporting `database: memory` ([health handler](backend/app/main.py#L61-L69)).
- **Impact:** A process can appear available while writes are not persistent. The database field helps distinguish this state, but no deployed health response or logs were available.
- **Test status:** BLOCKED - production health/log access unavailable; database was not touched.
- **Recommendation:** Require an explicit healthy persistent database for production readiness and alert on degraded status. Verify the deployed health response and startup logs.

#### Configuration checks not verified in production

- Local CORS defaults are localhost origins ([settings](backend/app/core/config.py#L26)); the production allowlist was not read or tested.
- Local code has a development role-header path when not in production; production mode requires a JWT secret ([security module](backend/app/core/security.py)). The deployed environment mode and auth enforcement were not tested.
- Default FastAPI documentation routes are present in local source; their production exposure was not verified.
- No production bundle was available to scan for credentials, and no production error responses or logs were available to assess leakage.
- The backend `.env` exists locally; its values were withheld and not used. No credentials or tokens were printed in this report.

## 14. Performance and responsiveness (8 checks)

All checks are **BLOCKED**. No production page or API was reachable, so no timings were recorded. No load or stress test was run.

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

All checks are **BLOCKED** because no production browser page could be opened.

1. JavaScript console errors.
2. Failed essential asset/API requests and HTTP status codes.
3. CORS failures.
4. WebSocket failures.
5. Mixed content, redirects, and authentication errors.

No production URL or response status is available to report.

## 16. Failed tests

No production test was executed, so there are no observed production test failures or response codes. Static findings F-1 and F-2 are documented above and must not be interpreted as confirmed deployed behavior.

## 17. Recommendations and retest prerequisites

1. Provide the production frontend, backend, API and WebSocket URLs through the requested environment variables.
2. Provide an explicitly authorized isolated test account and synthetic test session IDs. Confirm `TEST_MODE` and which production writes, if any, are permitted.
3. Resolve or formally verify the privileged-role self-registration concern before exposing registration in production.
4. Confirm the production service fails visibly and safely when MongoDB is unavailable; verify the deployed health response reports persistence state.
5. Supply safe provider test access and synthetic audio/transcript fixtures only if Gnani, FeatherlessAI or Adaption tests are required.
6. Re-run read-only checks first; perform production writes only against an approved isolated test tenant/session.

## 18. Final production readiness assessment

**INCONCLUSIVE - INSUFFICIENT TEST ACCESS**

There is no production evidence for frontend behavior, API responses, database persistence, WebSocket delivery, provider integrations, performance, or deployment security. No blocked or not-executed test has been counted as passed. Static source inspection identifies a critical registration-role concern that should be resolved or disproved for the deployed build before a readiness decision is made.
