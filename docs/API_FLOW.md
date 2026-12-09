# API Document and Flow Diagram

> [!NOTE]
> **Retries and concurrency.** Any `POST`/`PATCH` may carry an `Idempotency-Key` header (unique per logical operation, e.g. a UUID): a retry with the same key replays the first response with `Idempotent-Replayed: true` instead of executing twice (422 `idempotency_key_reused` if the body differs, 409 `idempotency_request_in_progress` while the first call runs). Single-resource reads return an `ETag`; send it back in `If-Match` on updates to get 412 `precondition_failed` instead of overwriting a concurrent change. Concurrent writes that still collide return 409 `concurrent_modification`.

> [!NOTE]
> **Error format.** Every error response is an [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) Problem Details object served as `application/problem+json`: `type` (`PROBLEM_TYPE_BASE_URI/<code>`), `title`, `status`, `detail`, `instance` (request path), a stable machine-readable `code` that clients should branch on, the `request_id` (also sent as the `X-Request-ID` header) and, for 422 responses, an `errors` list with one entry per invalid field. Failed requests (any 4xx/5xx) never persist partial writes.

> [!NOTE]
> **Access control.** Every endpoint has a stable `operationId` (OpenAPI) and is checked against the central access document [`config/access-control.json`](/config/access-control.json): it is allowed only if a role of the caller holds a privilege that includes `(service, operationId)`; everything else is refused (deny by default). Callers who are not signed in get **401** (`not_authenticated`, `invalid_token`, `token_expired`, `token_revoked`) unless the endpoint is public (granted to the `anonymous` role); signed-in callers without a grant get **403** `access_denied`. The "Auth Required" column names each endpoint's `operationId`. See [ADR 0017](/docs/adr/0017-central-access-control.md).

> [!IMPORTANT]
> If any API updates modify the underlying database schemas, fields, or relationships, make sure to update the [DATABASE_DESIGN.md](/docs/DATABASE_DESIGN.md) file, which contains the Mermaid entity-relationship diagram and detailed column descriptions.

## API Index

- **Auth Endpoints**

  - [User Signup (POST `/v1/auth/signup`)](#user-signup)
  - [User Signin (POST `/v1/auth/signin`)](#user-signin)
  - [User Signout (POST `/v1/auth/signout`)](#user-signout)
  - [Complete MFA Signin (POST `/v1/auth/mfa/verify`)](#complete-mfa-signin)
  - [Refresh Session (POST `/v1/auth/refresh`)](#refresh-session)
  - [Sign Out Everywhere (POST `/v1/auth/signout-all`)](#sign-out-everywhere)
  - [Verify Email (POST `/v1/auth/verify-email`)](#verify-email)
  - [Resend Verification Email (POST `/v1/auth/verify-email/resend`)](#resend-verification-email)
  - [Request Password Reset (POST `/v1/auth/password/forgot`)](#request-password-reset)
  - [Reset Password (POST `/v1/auth/password/reset`)](#reset-password)
  - [Change Password (POST `/v1/auth/password/change`)](#change-password)
  - [Start MFA Setup (POST `/v1/auth/mfa/setup`)](#start-mfa-setup)
  - [Enable MFA (POST `/v1/auth/mfa/enable`)](#enable-mfa)
  - [Disable MFA (POST `/v1/auth/mfa/disable`)](#disable-mfa)

- **Access Endpoints**

  - [Get My Access (GET `/v1/access/me`)](#get-my-access)

- **Users Endpoints**

  - [Get Current User (GET `/v2/user/me`)](#get-current-user)
  - [Delete Current User (DELETE `/v2/user/me`)](#delete-current-user)
  - [List Users (admin) (GET `/v2/users/`)](#list-users-admin)

- **Audit Endpoints**

  - [List Audit Logs (admin) (GET `/v2/audit-logs/`)](#list-audit-logs)

- **Data Acquisition Endpoints**

  - [Update Source (PATCH `/v1/sources/{source_id}`)](#update-source)

- **Health Endpoints**

  - [Liveness Probe (GET `/health/live`)](#liveness-probe)
  - [Readiness Probe (GET `/health/ready`)](#readiness-probe)

- **Data Acquisition Endpoints**

  - [List All Scraping Jobs (GET `/v1/scraping-jobs/`)](#list-all-scraping-jobs)
  - [List Scraping Job Attempts (GET `/v1/scraping-jobs/{scraping_job_id}/attempts`)](#list-scraping-job-attempts)
  - [List Scraping Jobs by Parent Execution (GET `/v1/parent-executions/{parent_execution_id}/scraping-jobs`)](#list-scraping-jobs-by-parent-execution)
  - [List All Scraping Schedules (GET `/v1/scraping-schedules/`)](#list-all-scraping-schedules)
  - [Get Scraping Schedule (GET `/v1/scraping-schedules/{schedule_id}`)](#get-scraping-schedule)
  - [Run Scraping Schedule Now (POST `/v1/scraping-schedules/{schedule_id}:run-now`)](#run-scraping-schedule-now)
  - [List All Schedule Occurrences (GET `/v1/schedule-occurrences/`)](#list-all-schedule-occurrences)
  - [Get Schedule Occurrence (GET `/v1/schedule-occurrences/{occurrence_id}`)](#get-schedule-occurrence)
  - [List All Parent Executions (GET `/v1/parent-executions/`)](#list-all-parent-executions)
  - [Get Parent Execution (GET `/v1/parent-executions/{parent_execution_id}`)](#get-parent-execution)
  - [Create Schedule Occurrence (POST `/v1/scraping-schedules/{schedule_id}/occurrences`)](#create-schedule-occurrence)

- **Development Tools** (local development only)

  - [Generate Code Graph (POST `/admin/code-graphs/generate`)](#generate-code-graph)

---

## Auth Endpoints

### <a id="user-signup"></a>User Signup

<details>
<summary>User Signup (POST /v1/auth/signup)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/signup` | POST | False | Registers a new user account if the email is not already taken. Generates a random username automatically. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `email` (string, **Required**): Unique email address for the new account.
> - `password` (string, **Required**): Password for the new account: at least 8 characters and at most 72 bytes (bcrypt limit).
>
> ```json
> {
>   "email": "user@example.com",
>   "password": "securepassword123"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> null
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **422 Unprocessable Entity** (If input email is invalid or missing required fields):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "email",
>       "message": "Value is not a valid email address",
>       "type": "value_error.email"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (If exceeding rate limit of 5 signups/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService.sign_up]
>     Repo[UserRepository.get_list]
>     DB[(PostgreSQL)]
>     Repo2[UserRepository.add]
>
>     Client -->|1. POST /v1/auth/signup| Router
>     Router -->|2. Validate SignUp Schema| Service
>     Service -->|3. Check existing user| Repo
>     Repo -->|4. SELECT| DB
>     DB -->|5. Return search results| Repo
>     Repo -->|6. Result list| Service
>     Service -->|7. Hash password & generate username| Repo2
>     Repo2 -->|8. INSERT| DB
>     DB -->|9. Success| Repo2
>     Repo2 -->|10. Success| Service
>     Service -->|11. 201 Created| Router
>     Router -->|12. 201 Created| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo,Repo2 repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---

### <a id="user-signin"></a>User Signin

<details>
<summary>User Signin (POST /v1/auth/signin)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/signin` | POST | False | Verifies credentials and starts a session (or returns an MFA challenge). Failed attempts are counted per account; after `LOGIN_MAX_FAILED_ATTEMPTS` the account is locked for `LOGIN_LOCKOUT_MINUTES` (401 `account_locked`). A deactivated account gets 401 `account_inactive`, but only after a correct password (a wrong one always answers `invalid_credentials`). |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `email` (string, **Required**): User's registered email address.
> - `password` (string, **Required**): User's password.
>
> ```json
> {
>   "email": "user@example.com",
>   "password": "securepassword123"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **200 OK.** Without MFA a session is started: `Set-Cookie` for the access token (`HttpOnly`, path `/`, `ACCESS_TOKEN_EXPIRE_MINUTES`), the refresh token (`HttpOnly`, path `/v1/auth`, `REFRESH_TOKEN_EXPIRE_DAYS`) and `csrf_token` (readable; echo it in the `X-CSRF-Token` header on unsafe requests).
>
> ```json
> {
>   "mfaRequired": false,
>   "mfaToken": null
> }
> ```
>
> With MFA enabled no cookies are set; complete sign-in with [Complete MFA Signin](#complete-mfa-signin):
>
> ```json
> {
>   "mfaRequired": true,
>   "mfaToken": "eyJhbGciOi..."
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (If password verification or email match fails):
> ```json
> {
>   "type": "https://errors.example.com/unauthenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Incorrect email or password",
>   "instance": "<request path>",
>   "code": "unauthenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (If the password is correct but the account is deactivated):
> ```json
> {
>   "type": "https://errors.example.com/account_inactive",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "This account is deactivated",
>   "instance": "/v1/auth/signin",
>   "code": "account_inactive",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (If validation format errors exist):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "password",
>       "message": "Field required",
>       "type": "missing"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (If exceeding rate limit of 10 sign-ins/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService.sign_in]
>     Repo[UserRepository.get_list]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/signin| Router
>     Router -->|2. Validate SignIn Schema| Service
>     Service -->|3. Fetch user by email| Repo
>     Repo -->|4. SELECT| DB
>     DB -->|5. Return user record| Repo
>     Repo -->|6. User record| Service
>     Service -->|7. Verify password hash & generate JWT| Router
>     Router -->|8. Set HttpOnly cookie & return 200 OK| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---

### <a id="user-signout"></a>User Signout

<details>
<summary>User Signout (POST /v1/auth/signout)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/signout` | POST | False | Revokes the current session (its refresh-token family) and expires all session cookies. Idempotent: returns 204 even when no session exists. Requires `X-CSRF-Token` when session cookies are present. |

> <details>
> <summary>Request body</summary>
>
> No request body. The session cookie (if any) is sent automatically by the browser.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**, with a `Set-Cookie` header that expires the auth cookie (`Max-Age=0; HttpOnly; SameSite=lax`, plus `Secure` outside development).
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **429 Too Many Requests** (If exceeding rate limit of 30 requests/minute):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Security[clear_auth_cookie]
>
>     Client -->|1. POST /v1/auth/signout| Router
>     Router -->|2. Expire auth cookie| Security
>     Security -->|3. Set-Cookie Max-Age=0| Router
>     Router -->|4. Return 204 No Content| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Security service
> ```
>
> </div>
> </details>

</details>

---

### <a id="complete-mfa-signin"></a>Complete MFA Signin

<details>
<summary>Complete MFA Signin (POST /v1/auth/mfa/verify)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/mfa/verify` | POST | False | Exchanges the MFA challenge token from sign-in plus a 6-digit TOTP code for a session. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `mfaToken` (string, **Required**, alias `mfa_token`): Challenge token returned by sign-in (valid 5 minutes).
> - `code` (string, **Required**): 6-digit code from the authenticator app.
>
> ```json
> {
>   "mfaToken": "eyJhbGciOi...",
>   "code": "492039"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content** with `Set-Cookie` for the access (`HttpOnly`, path `/`), refresh (`HttpOnly`, path `/v1/auth`) and `csrf_token` (readable) cookies.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (Wrong code; counts towards account lockout):
> ```json
> {
>   "type": "https://errors.example.com/invalid_mfa_code",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Invalid authentication code",
>   "instance": "<request path>",
>   "code": "invalid_mfa_code",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (Challenge token expired):
> ```json
> {
>   "type": "https://errors.example.com/token_expired",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Token expired",
>   "instance": "<request path>",
>   "code": "token_expired",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 10/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/mfa/verify| Router
>     Router -->|2. verify_mfa| Service
>     Service -->|3. Load user, verify TOTP| Repo
>     Repo -->|4. SELECT user / INSERT refresh_token| DB
>     Service -->|5. Session tokens| Router
>     Router -->|6. Set cookies, 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="refresh-session"></a>Refresh Session

<details>
<summary>Refresh Session (POST /v1/auth/refresh)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/refresh` | POST | Refresh cookie | Rotates the refresh token and issues a new short-lived access token. Replaying an already-rotated refresh token revokes the whole session family. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - Header `X-CSRF-Token` (**Required**): value of the `csrf_token` cookie.
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content** with `Set-Cookie` for the access (`HttpOnly`, path `/`), refresh (`HttpOnly`, path `/v1/auth`) and `csrf_token` (readable) cookies.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (Refresh token missing, unknown or expired):
> ```json
> {
>   "type": "https://errors.example.com/invalid_token",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Invalid refresh token",
>   "instance": "<request path>",
>   "code": "invalid_token",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (Rotated token replayed: possible theft, all sessions of this sign-in are revoked):
> ```json
> {
>   "type": "https://errors.example.com/refresh_token_reused",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Session has been revoked",
>   "instance": "<request path>",
>   "code": "refresh_token_reused",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 30/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/refresh| Router
>     Router -->|2. refresh(cookie)| Service
>     Service -->|3. Find token by SHA-256 hash| Repo
>     Repo -->|4. SELECT / UPDATE revoked_at / INSERT new| DB
>     Service -->|5. New session tokens| Router
>     Router -->|6. Set cookies, 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="sign-out-everywhere"></a>Sign Out Everywhere

<details>
<summary>Sign Out Everywhere (POST /v1/auth/signout-all)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/signout-all` | POST | True | Revokes every session of the current user: all refresh tokens and, via `token_version`, every issued access token. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - Header `X-CSRF-Token` (**Required**).
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**. Session cookies are (re)set via `Set-Cookie` where noted. All session cookies are expired.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 10/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/signout-all| Router
>     Router -->|2. sign_out_everywhere| Service
>     Service -->|3. Revoke tokens, bump token_version| Repo
>     Repo -->|4. UPDATE refresh_tokens, users| DB
>     Router -->|5. Clear cookies, 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="verify-email"></a>Verify Email

<details>
<summary>Verify Email (POST /v1/auth/verify-email)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/verify-email` | POST | False | Confirms the email address with the single-use token from the verification email (valid `EMAIL_VERIFICATION_EXPIRE_HOURS`). |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `token` (string, **Required**): token from the email link.
>
> ```json
> {
>   "token": "Xq3...single-use-token"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**. Session cookies are (re)set via `Set-Cookie` where noted.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **400 Bad Request** (Token unknown, already used or expired):
> ```json
> {
>   "type": "https://errors.example.com/invalid_or_expired_token",
>   "title": "Bad Request",
>   "status": 400,
>   "detail": "This link is invalid or has expired",
>   "instance": "<request path>",
>   "code": "invalid_or_expired_token",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 10/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/verify-email| Router
>     Router -->|2. verify_email| Service
>     Service -->|3. Consume one-time token| Repo
>     Repo -->|4. UPDATE used_at, users.email_verified_at| DB
>     Router -->|5. 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="resend-verification-email"></a>Resend Verification Email

<details>
<summary>Resend Verification Email (POST /v1/auth/verify-email/resend)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/verify-email/resend` | POST | True | Sends a new verification link; previous links stop working. No-op if already verified. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - Header `X-CSRF-Token` (**Required**).
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **202 Accepted**. The email is sent after the transaction commits.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 3/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>     Mail[[Email provider]]
>
>     Client -->|1. POST /v1/auth/verify-email/resend| Router
>     Router -->|2. resend_verification| Service
>     Service -->|3. Invalidate old, store new token hash| Repo
>     Repo -->|4. UPDATE / INSERT one_time_tokens| DB
>     Service -->|5. After commit: send link| Mail
>     Router -->|6. 202| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
>     class Mail service
> ```
>
> </div>
> </details>

</details>

---
### <a id="request-password-reset"></a>Request Password Reset

<details>
<summary>Request Password Reset (POST /v1/auth/password/forgot)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/password/forgot` | POST | False | Emails a single-use reset link (valid `PASSWORD_RESET_EXPIRE_MINUTES`) if the account exists. Always 202 so accounts cannot be enumerated. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `email` (string, **Required**).
>
> ```json
> {
>   "email": "user@example.com"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **202 Accepted** (also for unknown emails).
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 3/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>     Mail[[Email provider]]
>
>     Client -->|1. POST /v1/auth/password/forgot| Router
>     Router -->|2. forgot_password| Service
>     Service -->|3. Store reset token hash| Repo
>     Repo -->|4. INSERT one_time_tokens| DB
>     Service -->|5. After commit: send link| Mail
>     Router -->|6. 202| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
>     class Mail service
> ```
>
> </div>
> </details>

</details>

---
### <a id="reset-password"></a>Reset Password

<details>
<summary>Reset Password (POST /v1/auth/password/reset)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/password/reset` | POST | False | Sets a new password with a reset token, revokes every session (refresh tokens and access tokens) and emails a confirmation. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `token` (string, **Required**): token from the reset email.
> - `newPassword` (string, **Required**, alias `new_password`): 8 characters to 72 bytes.
>
> ```json
> {
>   "token": "Xq3...single-use-token",
>   "newPassword": "a-new-strong-password"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**. Session cookies are (re)set via `Set-Cookie` where noted. Session cookies are expired.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **400 Bad Request** (Token unknown, already used or expired):
> ```json
> {
>   "type": "https://errors.example.com/invalid_or_expired_token",
>   "title": "Bad Request",
>   "status": 400,
>   "detail": "This link is invalid or has expired",
>   "instance": "<request path>",
>   "code": "invalid_or_expired_token",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 5/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>     Mail[[Email provider]]
>
>     Client -->|1. POST /v1/auth/password/reset| Router
>     Router -->|2. reset_password| Service
>     Service -->|3. Consume token, set hash, revoke sessions| Repo
>     Repo -->|4. UPDATE users, refresh_tokens| DB
>     Service -->|5. After commit: password changed notice| Mail
>     Router -->|6. 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
>     class Mail service
> ```
>
> </div>
> </details>

</details>

---
### <a id="change-password"></a>Change Password

<details>
<summary>Change Password (POST /v1/auth/password/change)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/password/change` | POST | True | Changes the password of the signed-in user, signs out all other sessions and starts a fresh session on this device. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `currentPassword` (string, **Required**, alias `current_password`).
> - `newPassword` (string, **Required**, alias `new_password`): 8 characters to 72 bytes.
> - Header `X-CSRF-Token` (**Required**).
>
> ```json
> {
>   "currentPassword": "old-password",
>   "newPassword": "a-new-strong-password"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content** with `Set-Cookie` for the access (`HttpOnly`, path `/`), refresh (`HttpOnly`, path `/v1/auth`) and `csrf_token` (readable) cookies.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (Current password wrong):
> ```json
> {
>   "type": "https://errors.example.com/invalid_credentials",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Current password is incorrect",
>   "instance": "<request path>",
>   "code": "invalid_credentials",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 5/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/password/change| Router
>     Router -->|2. change_password| Service
>     Service -->|3. Verify, set hash, revoke sessions, new session| Repo
>     Repo -->|4. UPDATE users, refresh_tokens / INSERT| DB
>     Router -->|5. Set cookies, 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="start-mfa-setup"></a>Start MFA Setup

<details>
<summary>Start MFA Setup (POST /v1/auth/mfa/setup)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/mfa/setup` | POST | True | Generates a TOTP secret (stored encrypted, inactive until confirmed) to add to an authenticator app. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - Header `X-CSRF-Token` (**Required**).
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "secret": "JBSWY3DPEHPK3PXP",
>   "otpauthUri": "otpauth://totp/FastAPI%20Template:user%40example.com?secret=JBSWY3DPEHPK3PXP&issuer=FastAPI%20Template"
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **400 Bad Request** (MFA already enabled):
> ```json
> {
>   "type": "https://errors.example.com/mfa_already_enabled",
>   "title": "Bad Request",
>   "status": 400,
>   "detail": "MFA is already enabled",
>   "instance": "<request path>",
>   "code": "mfa_already_enabled",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 5/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/mfa/setup| Router
>     Router -->|2. start_mfa_setup| Service
>     Service -->|3. Store encrypted secret| Repo
>     Repo -->|4. UPDATE users.mfa_secret_encrypted| DB
>     Router -->|5. 200 secret + otpauth URI| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="enable-mfa"></a>Enable MFA

<details>
<summary>Enable MFA (POST /v1/auth/mfa/enable)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/mfa/enable` | POST | True | Activates MFA after verifying a code generated from the new secret. From then on sign-in requires a TOTP code. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `code` (string, **Required**): 6-digit code.
> - Header `X-CSRF-Token` (**Required**).
>
> ```json
> {
>   "code": "492039"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**. Session cookies are (re)set via `Set-Cookie` where noted.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **400 Bad Request** (Setup not started or code wrong):
> ```json
> {
>   "type": "https://errors.example.com/invalid_mfa_code",
>   "title": "Bad Request",
>   "status": 400,
>   "detail": "Invalid authentication code",
>   "instance": "<request path>",
>   "code": "invalid_mfa_code",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 10/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/mfa/enable| Router
>     Router -->|2. confirm_mfa_setup| Service
>     Service -->|3. Verify TOTP, set mfa_enabled_at| Repo
>     Repo -->|4. UPDATE users| DB
>     Router -->|5. 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="disable-mfa"></a>Disable MFA

<details>
<summary>Disable MFA (POST /v1/auth/mfa/disable)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/auth/mfa/disable` | POST | True | Turns MFA off and deletes the secret; requires a current code. |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `code` (string, **Required**): 6-digit code.
> - Header `X-CSRF-Token` (**Required**).
>
> ```json
> {
>   "code": "492039"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> **204 No Content**. Session cookies are (re)set via `Set-Cookie` where noted.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **400 Bad Request** (MFA not enabled or code wrong):
> ```json
> {
>   "type": "https://errors.example.com/invalid_mfa_code",
>   "title": "Bad Request",
>   "status": 400,
>   "detail": "Invalid authentication code",
>   "instance": "<request path>",
>   "code": "invalid_mfa_code",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (Session cookie present but `X-CSRF-Token` header missing or wrong):
> ```json
> {
>   "type": "https://errors.example.com/csrf_failed",
>   "title": "Forbidden",
>   "status": 403,
>   "detail": "Missing or invalid X-CSRF-Token header",
>   "instance": "<request path>",
>   "code": "csrf_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (Request body fails validation):
> ```json
> {
>   "type": "https://errors.example.com/validation_failed",
>   "title": "Validation Failed",
>   "status": 422,
>   "detail": "Input validation failed.",
>   "instance": "<request path>",
>   "code": "validation_failed",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>   "errors": [
>     {
>       "field": "code",
>       "message": "String should match pattern '^\\d{6}$'",
>       "type": "string_pattern_mismatch"
>     }
>   ]
> }
> ```
>
> **429 Too Many Requests** (More than 10/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Auth Router]
>     Service[AuthService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. POST /v1/auth/mfa/disable| Router
>     Router -->|2. disable_mfa| Service
>     Service -->|3. Verify TOTP, clear secret| Repo
>     Repo -->|4. UPDATE users| DB
>     Router -->|5. 204| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
## Access Endpoints

### <a id="get-my-access"></a>Get My Access

<details>
<summary>Get My Access (GET /v1/access/me)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/access/me` | GET | True (`getMyAccess`) | Returns the caller's roles and every identity `operationId` the access document lets them call, e.g. for the web app to hide actions the user cannot perform. Rate limit 60/minute. |

> <details>
> <summary>Request body</summary>
>
> No request body payload.
>
> ```json
> null
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "service": "identity",
>   "roles": ["user"],
>   "operations": ["changePassword", "deleteCurrentUser", "getCurrentUser", "getMyAccess", "signIn", "..."]
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (No role of the caller is granted `getMyAccess`):
> ```json
> {
>   "type": "https://errors.example.com/access_denied",
>   "title": "Access Denied",
>   "status": 403,
>   "detail": "You do not have access to this operation",
>   "instance": "<request path>",
>   "code": "access_denied",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 60/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Access Router]
>     Check[require_access]
>     Doc[(config/access-control.json)]
>
>     Client -->|1. GET /v1/access/me| Router
>     Router -->|2. Resolve session + roles| Check
>     Check -->|3. Role to operationIds, cached, reloaded on change| Doc
>     Check -->|4. getMyAccess granted| Router
>     Router -->|5. 200 roles and operations| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef auth fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Check,Doc auth
> ```
>
> </div>
> </details>

</details>

---

## Users Endpoints

### <a id="get-current-user"></a>Get Current User

<details>
<summary>Get Current User (GET /v2/user/me)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v2/user/me` | GET | True | Returns the profile information of the currently authenticated user based on session token. |

> <details>
> <summary>Request body</summary>
>
> No request body payload.
>
> ```json
> null
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "id": "d7e393b4-19dc-43ab-9a31-6ab9256123cb",
>   "email": "user@example.com",
>   "username": "friendly_llama_42",
>   "role": "user",
>   "emailVerified": true,
>   "mfaEnabled": false
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (If auth cookie is missing, expired, or invalid):
> ```json
> {
>   "type": "https://errors.example.com/unauthenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Missing credentials or invalid session token",
>   "instance": "<request path>",
>   "code": "unauthenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (If exceeding rate limit of 100 requests/minute):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[User Router]
>     Auth[get_current_user Dependency]
>
>     Client -->|1. GET /v2/user/me| Router
>     Router -->|2. Verify HTTP Cookie| Auth
>     Auth -->|3. Valid Session| Router
>     Router -->|4. Return current user model| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef auth fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Auth auth
> ```
>
> </div>
> </details>

</details>

---

### <a id="delete-current-user"></a>Delete Current User

<details>
<summary>Delete Current User (DELETE /v2/user/me)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v2/user/me` | DELETE | True | Deletes the currently authenticated user's account and clears the session. |

> <details>
> <summary>Request body</summary>
>
> No request body payload.
>
> ```json
> null
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> null
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (If auth cookie is missing, expired, or invalid):
> ```json
> {
>   "type": "https://errors.example.com/unauthenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Missing credentials or invalid session token",
>   "instance": "<request path>",
>   "code": "unauthenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (If exceeding rate limit of 100 requests/minute):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[User Router]
>     Auth[get_current_user Dependency]
>     Service[AuthService.remove]
>     DB[(PostgreSQL)]
>
>     Client -->|1. DELETE /v2/user/me| Router
>     Router -->|2. Verify HTTP Cookie| Auth
>     Auth -->|3. Valid Session| Service
>     Service -->|4. Hard-delete user & dependencies| DB
>     DB -->|5. Success| Service
>     Service -->|6. Delete Cookie & Return 204 No Content| Router
>     Router -->|7. 204 No Content| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef auth fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Auth auth
>     class Service service
>     class DB db
> ```
>
> </div>
> </details>

</details>

---

### <a id="list-users-admin"></a>List Users (admin)

<details>
<summary>List Users (admin) (GET /v2/users/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v2/users/` | GET | True (`listUsers`) | Lists all user accounts with pagination. Allowed to roles granted `listUsers` in the access document (by default `admin`, privilege `userAdministration`). |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `page` (integer, *Optional*, default `1`).
> - `pageSize` (integer, *Optional*, default `10`, max `100`).
> - `ordering` (string, *Optional*): `created_at` or `updated_at`, prefix `-` for descending.
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "founds": [
>     {
>       "id": "d7e393b4-19dc-43ab-9a31-6ab9256123cb",
>       "email": "user@example.com",
>       "username": "K3J9X2QW",
>       "role": "user",
>       "emailVerified": true,
>       "mfaEnabled": false,
>       "createdAt": "2026-10-16T09:00:00Z",
>       "lockedUntil": null
>     }
>   ],
>   "nextCursor": "eyJjIjoiMjAyNi0xMC0xNlQxMDoxNTowMCswMDowMCIsImkiOiIwYjdm..."
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (No role of the caller is granted `listUsers`):
> ```json
> {
>   "type": "https://errors.example.com/access_denied",
>   "title": "Access Denied",
>   "status": 403,
>   "detail": "You do not have access to this operation",
>   "instance": "<request path>",
>   "code": "access_denied",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 60/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Users Router]
>     Service[UserUseCases]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. GET /v2/users/| Router
>     Router -->|2. require_access listUsers + UserUseCases.get_list| Service
>     Service -->|3. Paginated query| Repo
>     Repo -->|4. SELECT users| DB
>     Router -->|5. 200 page of users| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
## Audit Endpoints

### <a id="list-audit-logs"></a>List Audit Logs (admin)

<details>
<summary>List Audit Logs (admin) (GET /v2/audit-logs/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v2/audit-logs/` | GET | True (`listAuditLogs`) | Searches the append-only audit trail of security-relevant and administrative actions (sign-ins, lockouts, refresh-token reuse, password/MFA changes, account deletion). |

> <details>
> <summary>Request body</summary>
>
> **Fields:**
>
> - `action` (string, *Optional*, alias `action__eq`): exact action, e.g. `auth.signin.failed`.
> - `actorId` (UUID, *Optional*, alias `actor_id__eq`): acting user.
> - `outcome` (string, *Optional*, alias `outcome__eq`): `success` or `failure`.
> - `limit` (integer, *Optional*, default `10`, max `100`).
> - `cursor` (string, *Optional*): `nextCursor` from the previous page (keyset pagination, newest first). Malformed cursors return 400 `invalid_cursor`.
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "items": [
>     {
>       "id": "0b7f2c1e-8f1a-4f53-9c2d-3a1e5b7c9d10",
>       "createdAt": "2026-10-16T10:15:00Z",
>       "actorId": null,
>       "action": "auth.signin.failed",
>       "resourceType": null,
>       "resourceId": null,
>       "outcome": "failure",
>       "ipAddress": "203.0.113.7",
>       "userAgent": "Mozilla/5.0 ...",
>       "requestId": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a",
>       "details": {
>         "reason": "unknown_email"
>       }
>     }
>   ],
>   "searchOptions": {
>     "page": 1,
>     "pageSize": 10,
>     "ordering": "-created_at",
>     "totalCount": 1
>   }
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **401 Unauthorized** (No valid session, or the session was revoked):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (No role of the caller is granted `listAuditLogs`):
> ```json
> {
>   "type": "https://errors.example.com/access_denied",
>   "title": "Access Denied",
>   "status": 403,
>   "detail": "You do not have access to this operation",
>   "instance": "<request path>",
>   "code": "access_denied",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **429 Too Many Requests** (More than 60/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Audit Router]
>     Service[AuditService]
>     Repo[Repositories]
>     DB[(PostgreSQL)]
>
>     Client -->|1. GET /v2/audit-logs/| Router
>     Router -->|2. require_access listAuditLogs + AuditService.get_list| Service
>     Service -->|3. Filtered, paginated query| Repo
>     Repo -->|4. SELECT audit_logs| DB
>     Router -->|5. 200 page of entries| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Service service
>     class Repo repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
## Data Acquisition Endpoints

### <a id="list-facility-category-snapshot"></a>List Facility Category Snapshot

<details>
<summary>List Facility Category Snapshot (GET /v1/source-registry/facility-category-snapshot)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/source-registry/facility-category-snapshot` | GET | True (`listFacilityCategorySnapshot`) | Read-only snapshot pairing each `approved` destination (optionally filtered by GN division) with every active facility-type category. Writes nothing. |

> **Path and query parameters:** none. No request body.
>
> ```text
> GET /v1/source-registry/facility-category-snapshot
> ```
>
> **Response** (`200`): `{ "snapshots": [ { "destinationId": "...", "destinationName": "Sigiriya", "facilityCategoryId": "...", "facilityCategoryName": "Accommodation" } ], "totalCount": 24 }`. Each destination that is not `rejected` or `archived` is paired with each active category whose `type` is `facility`; destination-type categories are ignored. Ordered by destination name, then category name.
</details>

### <a id="update-source"></a>Update Source

<details>
<summary>Update Source</summary>

| URL | Method | Auth Required | Description |
| --- | --- | --- | --- |
| `/v1/sources/{source_id}` | PATCH | Yes, bearer token and `updateSource` grant | Update the supplied details and record the authenticated actor as `updatedBy`. |
### Scheduled vs Manual Execution Flow

| Aspect | Scheduled Execution | Manual Execution (`POST /v1/parent-executions/` or `:run-now`) |
| :--- | :--- | :--- |
| **Trigger & Scope** | Enabled `ScrapingSchedule` with mandatory `gnIdentifiers` (`min_length=1`). | Explicit `gnIdentifiers` on `POST /v1/parent-executions/` or copied from `schedule.gnIdentifiers` via `:run-now` (admin-only). |
| **Occurrence Lifecycle** | `dispatch_due_schedules` creates one `ScheduleOccurrence` per due slot and advances `next_run_at` to the next future occurrence (`> now`). `dispatch_due_occurrences` claims it and starts `ParentExecution`. | `ParentExecution` starts directly (`triggerType: "manual"`, `occurrenceId: null`); `:run-now` enqueues `execute_parent` on ARQ after commit. |
| **Discovery & Execution** | `execute_scheduled` discovers `approved` destinations in `gnIdentifiers` × active facility categories, then runs child jobs sequentially in `EXECUTION_BATCH_SIZE = 10` transaction batches. | Same sequential discovery and execution; stops on retryable failure (`RETRYABLE_FAILURE`) until `dispatch_due_retries` resumes. |
| **Reconciliation** | Updates `ParentExecution` summary counts and marks `ScheduleOccurrence` `completed` or `failed`. | `POST /v1/parent-executions/{parent_execution_id}:reconcile` recomputes summary counts from child jobs. |

### Scraping Schedules & Parent Executions Endpoints

| URL | Method | `operationId` (Access Control) | Grant |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-schedules/` | GET / POST | `listAllScrapingSchedules` / `createScrapingSchedule` | `dataAcquisitionScrapingJobs` |
| `/v1/scraping-schedules/{scraping_schedule_id}` | GET / DELETE | `getScrapingSchedule` / `deleteScrapingSchedule` | `dataAcquisitionScrapingJobs` |
| `/v1/scraping-schedules/{scraping_schedule_id}:enable` | POST | `enableScrapingSchedule` | `dataAcquisitionScrapingJobs` |
| `/v1/scraping-schedules/{scraping_schedule_id}:disable` | POST | `disableScrapingSchedule` | `dataAcquisitionScrapingJobs` |
| `/v1/scraping-schedules/{scraping_schedule_id}:run-now` | POST | `runScrapingScheduleNow` | `dataAcquisitionScrapingJobsAdmin` (admin only) |
| `/v1/scraping-schedules/{scraping_schedule_id}/occurrences` | POST | `createScheduleOccurrence` | `dataAcquisitionScrapingJobs` |
| `/v1/schedule-occurrences/` / `/{id}` | GET | `listAllScheduleOccurrences` / `getScheduleOccurrence` | `dataAcquisitionScrapingJobs` |
| `/v1/schedule-occurrences/{occurrence_id}:claim` | POST | `claimScheduleOccurrence` | `dataAcquisitionScrapingJobs` |
| `/v1/parent-executions/` / `/{id}` | GET / POST | `listAllParentExecutions`, `startParentExecution`, `getParentExecution` | `dataAcquisitionScrapingJobs` |
| `/v1/parent-executions/{parent_execution_id}/scraping-jobs` | GET / POST | `listScrapingJobsByParentExecution` / `discoverAndCreateScrapingJobs` | `dataAcquisitionScrapingJobs` |
| `/v1/parent-executions/{parent_execution_id}:execute` | POST | `executeParentExecution` | `dataAcquisitionScrapingJobs` |
| `/v1/parent-executions/{parent_execution_id}:reconcile` | POST | `reconcileParentExecution` | `dataAcquisitionScrapingJobs` |

### <a id="list-all-scraping-jobs"></a>List All Scraping Jobs

<details>
<summary>List All Scraping Jobs (GET /v1/scraping-jobs/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-jobs/` | GET | True (`listAllScrapingJobs`) | Returns every row in `data_acquisition.scraping_jobs`, ordered by `id` ascending. |

> No request body and no query parameters.
>
> ```text
> GET /v1/scraping-jobs/
> ```
>
> `200 OK` returns `items` (each with `id`, `parentExecutionId`, `sequence`, `destinationId`, `placeName`, `latitude`, `longitude`, `categoryId`, `categoryCode`, `facilityCategoryName`, `radiusMeters`, `status`, `resultReference`, `retryPolicy`, `createdAt`, `updatedAt`) and `totalCount`. `sequence` is the discovery order within the parent execution.

</details>

### <a id="execute-parent-execution"></a>Execute Parent Execution

<details>
<summary>Execute Parent Execution (POST /v1/parent-executions/{parent_execution_id}:execute)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/parent-executions/{parent_execution_id}:execute` | POST | True (`executeParentExecution`) | Executes remaining child jobs sequentially in discovery order: facility discovery via the discovery module, persistence via the source registry, then the full job lifecycle to `SUCCEEDED`. Stops at the first retryable failure, which blocks later jobs. |

> No request body.
>
> ```text
> POST /v1/parent-executions/4ce9c768-29a3-4f3d-b77c-61db0cb4c761:execute
> ```
>
> `200 OK` returns the parent execution with updated `status` and succeeded/failed/cancelled counts. Each completed job records `resultReference` as `facilities:<persisted-count>`.

</details>

### <a id="list-scraping-jobs-by-parent-execution"></a>List Scraping Jobs by Parent Execution

<details>
<summary>List Scraping Jobs by Parent Execution (GET /v1/parent-executions/{parent_execution_id}/scraping-jobs)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/parent-executions/{parent_execution_id}/scraping-jobs` | GET | True (`listScrapingJobsByParentExecution`) | Returns one bounded page of child scraping jobs belonging to the parent execution, ordered by discovery `sequence`. |
| `/v1/scraping-jobs/{scraping_job_id}:begin-scraping` | POST | True (`beginScrapingJob`) | Begins a queued job only after every earlier job in the same parent execution is terminal; otherwise returns `409 previous_job_not_finished`. |

> <details>
> <summary>Request body</summary>
>
> The path requires a source UUID. Optional JSON fields: `name` (string), `description` (string or `null`), and `sourceUrls` (array of HTTPS URL strings; alias `source_urls`). Omit a field to leave it unchanged. Only `description` accepts `null`, which clears it.
>
> ```json
> {"description": null}
> **Path and query parameters:**
>
> - `parent_execution_id` (UUID, **Required**): Parent execution whose jobs are listed.
> - `page` (integer, *Optional*, default `1`, minimum `1`): 1-based page number.
> - `pageSize` (integer, *Optional*, default `20`, range `1`-`100`; snake_case alias `page_size` is not accepted by the HTTP query binding): Maximum number of jobs returned.
>
> No request body.
>
> ```text
> GET /v1/parent-executions/4ce9c768-29a3-4f3d-b77c-61db0cb4c761/scraping-jobs?page=1&pageSize=20
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns the updated source: `id`, `name`, `description`, `sourceUrls`, `isEnabled`, `createdBy`, `updatedBy`, `createdAt`, and `updatedAt`.
> ```json
> {
>   "items": [
>     {
>       "id": "fc9912cc-8810-47a1-9c2a-3bd0e71e5624",
>       "parentExecutionId": "4ce9c768-29a3-4f3d-b77c-61db0cb4c761",
>       "sourceId": "96f92dc1-988a-48ba-8e61-08385f593b33",
>       "sourceUrl": "https://example.com/products",
>       "categoryId": "a9b1320f-daf7-4a81-83e4-d1d938639a54",
>       "status": "queued",
>       "resultReference": null,
>       "retryPolicy": {
>         "maxAttempts": 3,
>         "delaySeconds": 60
>       },
>       "createdAt": "2026-11-25T10:00:00Z",
>       "updatedAt": "2026-11-25T10:00:00Z"
>     }
>   ],
>   "pageInfo": {
>     "page": 1,
>     "pageSize": 20,
>     "totalCount": 1
>   }
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> Responses use `application/problem+json` and include `status` and `code`. The route returns `401` for missing or invalid credentials, `403` for a missing grant, `404` for a missing source, `409` for a duplicate name or no change, `422` for invalid input, and `429` when rate limiting is enabled and the limit is exceeded.
>
> ```json
> {"status": 409, "code": "source_not_modified"}
> ```
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. PATCH source] --> B[2. Authorize actor]
>     B --> C[3. Apply supplied fields]
>     C --> D[4. Persist update]
>     D --> E[5. Return source]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A,B,C request;
>     class D,E outcome;
> ```
> **401 Unauthorized** (No valid authentication token):
> ```json
> {
>   "type": "https://errors.example.com/not_authenticated",
>   "title": "Unauthenticated",
>   "status": 401,
>   "detail": "Not authenticated",
>   "instance": "<request path>",
>   "code": "not_authenticated",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **403 Forbidden** (The caller lacks the operation grant):
> ```json
> {
>   "type": "https://errors.example.com/access_denied",
>   "title": "Access Denied",
>   "status": 403,
>   "detail": "You do not have access to this operation",
>   "instance": "<request path>",
>   "code": "access_denied",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
>
> **422 Unprocessable Entity** (The path UUID or `page`/`pageSize` value is invalid): RFC 9457 `validation_failed` Problem Details with the invalid parameter in `errors`.
>
> **429 Too Many Requests** (More than 200 requests/minute per client IP):
> ```json
> {
>   "type": "https://errors.example.com/rate_limited",
>   "title": "Too Many Requests",
>   "status": 429,
>   "detail": "Too many requests. Please try again later.",
>   "instance": "<request path>",
>   "code": "rate_limited",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client])
>     Router[Scraping Jobs Router]
>     UseCase[ScrapingJobUseCases.list_by_parent_page]
>     Repository[ScrapingJobRepository]
>     DB[(PostgreSQL)]
>
>     Client -->|1. GET parent jobs with page and pageSize| Router
>     Router -->|2. Validate parameters and access grant| UseCase
>     UseCase -->|3. Request bounded page and total| Repository
>     Repository -->|4. Count and SELECT with offset/limit| DB
>     DB -->|5. Page plus total count| Repository
>     Repository -->|6. Return typed page| UseCase
>     UseCase -->|7. Serialize items and pageInfo| Router
>     Router -->|8. 200 OK| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class UseCase service
>     class Repository repo
>     class DB db
> ```
>
> </div>
> </details>

</details>

---
### <a id="create-schedule-occurrence"></a>Create Schedule Occurrence

<details>
<summary>Create Schedule Occurrence (POST /v1/scraping-schedules/{schedule_id}/occurrences)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-schedules/{schedule_id}/occurrences` | POST | True (`createScheduleOccurrence`) | Creates a pending occurrence for the schedule's next-run timestamp. |

> <details>
> <summary>Request body</summary>
>
> **Path parameters:**
>
> - `schedule_id` (UUID, **Required**): Identifier of the schedule for which to create the occurrence.
>
> No request body or query parameters.
>
> ```text
> POST /v1/scraping-schedules/38e87bd0-3bed-43c6-9474-0bce5526a937/occurrences
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `201 Created` returns the new pending occurrence.
>
> - `id` (UUID): Identifier of the created occurrence.
> - `scheduleId` (UUID): Identifier of its parent schedule.
> - `status` (string): Initial occurrence state, `pending`.
>
> ```json
> {
>   "id": "ef8a2080-d79a-4a2d-8059-380c2cd36cf2",
>   "scheduleId": "38e87bd0-3bed-43c6-9474-0bce5526a937",
>   "status": "pending"
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> Errors use RFC 9457 Problem Details (`application/problem+json`).
> A conflict response has the standard `status` and stable `code` fields:
>
> ```json
> {
>   "status": 409,
>   "code": "schedule_occurrence_already_claimed"
> }
> ```
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `createScheduleOccurrence` grant.
> - **404 Not Found** (`scraping_schedule_not_found`): The schedule ID does not exist.
> - **409 Conflict** (`schedule_occurrence_already_claimed`): An occurrence already exists for the schedule's next-run timestamp.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The write limit of 60 requests per minute is exceeded.
>
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. POST schedule occurrence] --> B[2. Validate schedule UUID]
>     B --> C[3. Check access grant]
>     C --> D[4. Load schedule and derive occurrence key]
>     D --> E[5. Persist pending occurrence]
>     E --> F[6. Return occurrence with 201 Created]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D process;
>     class E,F outcome;
> ```
> </details>

</details>

### <a id="list-all-scraping-schedules"></a>List All Scraping Schedules

<details>
<summary>List All Scraping Schedules (GET /v1/scraping-schedules/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-schedules/` | GET | True (`listAllScrapingSchedules`) | Returns every scraping schedule, including disabled and soft-deleted rows, ordered by `id` ascending. |

> <details>
> <summary>Request body</summary>
>
> No request body and no query parameters.
>
> ```text
> GET /v1/scraping-schedules/
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns `items` (each with `id`, `name`, `frequency`, `intervalDays`, `nextRunAt`, `isEnabled`, `isDeleted`, `createdAt`, `updatedAt`) and `totalCount`.
>
> ```json
> {
>   "items": [],
>   "totalCount": 0
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `listAllScrapingSchedules` grant.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET all schedules] --> B[2. Check access grant]
>     B --> C[3. SELECT schedules ordered by id]
>     C --> D[4. Serialize items and totalCount]
>     D --> E[5. Return 200 OK]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D process;
>     class E outcome;
> ```
> </details>

</details>

### <a id="get-scraping-schedule"></a>Get Scraping Schedule

<details>
<summary>Get Scraping Schedule (GET /v1/scraping-schedules/{schedule_id})</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-schedules/{schedule_id}` | GET | True (`getScrapingSchedule`) | Returns one schedule by id, including its enabled and soft-deleted state. |

> <details>
> <summary>Request body</summary>
>
> - `schedule_id` (UUID, **Required**): Identifier of the schedule.
>
> No request body and no query parameters.
>
> ```text
> GET /v1/scraping-schedules/38e87bd0-3bed-43c6-9474-0bce5526a937
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns the schedule with `id`, `name`, `frequency`, `intervalDays`, `nextRunAt`, `isEnabled`, `isDeleted`, `createdAt`, and `updatedAt`.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `getScrapingSchedule` grant.
> - **404 Not Found** (`scraping_schedule_not_found`): The schedule ID does not exist.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET schedule by id] --> B[2. Validate UUID and check access]
>     B --> C[3. SELECT schedule]
>     C --> D[4. Return schedule or 404]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C process;
>     class D outcome;
> ```
> </details>

</details>

### <a id="run-scraping-schedule-now"></a>Run Scraping Schedule Now

<details>
<summary>Run Scraping Schedule Now (POST /v1/scraping-schedules/{schedule_id}:run-now)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-schedules/{schedule_id}:run-now` | POST | True, **admin only** (`runScrapingScheduleNow`) | Creates a manual parent execution for the schedule and enqueues it on the background worker (ARQ). Returns immediately with the accepted parent execution. A disabled schedule may be run; a soft-deleted one is refused. Requires `REDIS_URL` on the API process. |

> <details>
> <summary>Request body</summary>
>
> - `schedule_id` (UUID, **Required**): Identifier of the schedule to run now.
>
> No request body and no query parameters.
>
> ```text
> POST /v1/scraping-schedules/38e87bd0-3bed-43c6-9474-0bce5526a937:run-now
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `202 Accepted` returns the parent execution already persisted with status `discovering` and `triggerType` `manual`. Discovery and child jobs run asynchronously in the worker; poll `GET /v1/parent-executions/{parent_execution_id}` for progress.
>
> ```json
> {
>   "id": "4ce9c768-29a3-4f3d-b77c-61db0cb4c761",
>   "triggerType": "manual",
>   "status": "discovering",
>   "scheduleId": "38e87bd0-3bed-43c6-9474-0bce5526a937",
>   "occurrenceId": null,
>   "discoveryCompleted": false,
>   "totalCount": 0,
>   "succeededCount": 0,
>   "failedCount": 0,
>   "cancelledCount": 0
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller is not an admin; the operation is not granted to other roles.
> - **404 Not Found** (`scraping_schedule_not_found`): The schedule ID does not exist.
> - **409 Conflict** (`invalid_scraping_schedule_state`): The schedule is soft-deleted.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The write limit of 60 requests per minute is exceeded.
> - **503 Service Unavailable** (`service_unavailable`): The API process has no `REDIS_URL`, so the job cannot be queued.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. Admin POST :run-now] --> B[2. Check admin grant]
>     B --> C[3. Load schedule, reject deleted]
>     C --> D[4. INSERT manual parent execution]
>     D --> E[5. Commit request transaction]
>     E --> F[6. Queue execute_parent on Redis]
>     F --> G[7. Worker discovers and runs child jobs]
>     E --> H[8. Return 202 with parent execution]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D,E,F process;
>     class G,H outcome;
> ```
> </details>

</details>

### <a id="list-all-schedule-occurrences"></a>List All Schedule Occurrences

<details>
<summary>List All Schedule Occurrences (GET /v1/schedule-occurrences/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/schedule-occurrences/` | GET | True (`listAllScheduleOccurrences`) | Returns every schedule occurrence, ordered by `id` ascending. |

> <details>
> <summary>Request body</summary>
>
> No request body and no query parameters.
>
> ```text
> GET /v1/schedule-occurrences/
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns `items` (each with `id`, `scheduleId`, `occurrenceKey`, `dueAt`, `status`, `parentExecutionId`, `createdAt`) and `totalCount`.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `listAllScheduleOccurrences` grant.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET all occurrences] --> B[2. Check access grant]
>     B --> C[3. SELECT occurrences ordered by id]
>     C --> D[4. Serialize items and totalCount]
>     D --> E[5. Return 200 OK]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D process;
>     class E outcome;
> ```
> </details>

</details>

### <a id="get-schedule-occurrence"></a>Get Schedule Occurrence

<details>
<summary>Get Schedule Occurrence (GET /v1/schedule-occurrences/{occurrence_id})</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/schedule-occurrences/{occurrence_id}` | GET | True (`getScheduleOccurrence`) | Returns one schedule occurrence by id. |

> <details>
> <summary>Request body</summary>
>
> - `occurrence_id` (UUID, **Required**): Identifier of the schedule occurrence.
>
> No request body and no query parameters.
>
> ```text
> GET /v1/schedule-occurrences/ef8a2080-d79a-4a2d-8059-380c2cd36cf2
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns the occurrence with `id`, `scheduleId`, `occurrenceKey`, `dueAt`, `status`, `parentExecutionId`, and `createdAt`.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `getScheduleOccurrence` grant.
> - **404 Not Found** (`schedule_occurrence_not_found`): The occurrence ID does not exist.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET occurrence by id] --> B[2. Validate UUID and check access]
>     B --> C[3. SELECT occurrence]
>     C --> D[4. Return occurrence or 404]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C process;
>     class D outcome;
> ```
> </details>

</details>

### <a id="list-all-parent-executions"></a>List All Parent Executions

<details>
<summary>List All Parent Executions (GET /v1/parent-executions/)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/parent-executions/` | GET | True (`listAllParentExecutions`) | Returns every parent execution with its aggregate child-job summary, ordered by `id` ascending. |

> <details>
> <summary>Request body</summary>
>
> No request body and no query parameters.
>
> ```text
> GET /v1/parent-executions/
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns `items` (each with `id`, `triggerType`, `status`, `scheduleId`, `occurrenceId`, `discoveryCompleted`, `createdAt`, `startedAt`, `completedAt`, `totalCount`, `succeededCount`, `failedCount`, `cancelledCount`) and `totalCount`.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `listAllParentExecutions` grant.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET all parent executions] --> B[2. Check access grant]
>     B --> C[3. SELECT parents ordered by id]
>     C --> D[4. Serialize items and totalCount]
>     D --> E[5. Return 200 OK]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D process;
>     class E outcome;
> ```
> </details>

</details>

### <a id="get-parent-execution"></a>Get Parent Execution

<details>
<summary>Get Parent Execution (GET /v1/parent-executions/{parent_execution_id})</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/parent-executions/{parent_execution_id}` | GET | True (`getParentExecution`) | Returns one parent execution with its aggregate child-job summary. |

> <details>
> <summary>Request body</summary>
>
> - `parent_execution_id` (UUID, **Required**): Identifier of the parent execution.
>
> No request body and no query parameters.
>
> ```text
> GET /v1/parent-executions/4ce9c768-29a3-4f3d-b77c-61db0cb4c761
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns the parent execution with `id`, `triggerType`, `status`, `scheduleId`, `occurrenceId`, `discoveryCompleted`, timestamps, and succeeded/failed/cancelled counts.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `getParentExecution` grant.
> - **404 Not Found** (`parent_execution_not_found`): The parent execution ID does not exist.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET parent execution by id] --> B[2. Validate UUID and check access]
>     B --> C[3. SELECT parent execution]
>     C --> D[4. Return parent or 404]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C process;
>     class D outcome;
> ```
> </details>

</details>

### <a id="list-scraping-job-attempts"></a>List Scraping Job Attempts

<details>
<summary>List Scraping Job Attempts (GET /v1/scraping-jobs/{scraping_job_id}/attempts)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/v1/scraping-jobs/{scraping_job_id}/attempts` | GET | True (`listScrapingJobAttempts`) | Returns every attempt recorded for one scraping job after confirming the job exists. |

> <details>
> <summary>Request body</summary>
>
> - `scraping_job_id` (UUID, **Required**): Identifier of the scraping job.
>
> No request body and no query parameters.
>
> ```text
> GET /v1/scraping-jobs/6f1c9b2e-0d43-4c8a-9e57-2b7a1f6d3c90/attempts
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> `200 OK` returns `items` (each with `id`, `scrapingJobId`, `phase`, `attemptNumber`, `status`, `startedAt`, `finishedAt`, `nextRetryAt`, `errorCode`) and `totalCount`.
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - **401 Unauthorized** (`not_authenticated`): The request has no valid bearer token.
> - **403 Forbidden** (`access_denied`): The caller does not have the `listScrapingJobAttempts` grant.
> - **404 Not Found** (`scraping_job_not_found`): The scraping job ID does not exist.
> - **422 Unprocessable Entity** (`validation_failed`): The path parameter is not a valid UUID.
> - **429 Too Many Requests** (`rate_limited`): The read limit of 200 requests per minute is exceeded.
> </details>
>
> <details>
> <summary>Request flow</summary>
>
> ```mermaid
> flowchart LR
>     A[1. GET attempts for job] --> B[2. Validate UUID and check access]
>     B --> C[3. SELECT job or 404]
>     C --> D[4. SELECT attempts ordered by attempt number]
>     D --> E[5. Return items and totalCount]
>     classDef request fill:#dbeafe,stroke:#2563eb,color:#172554;
>     classDef process fill:#fef3c7,stroke:#d97706,color:#78350f;
>     classDef outcome fill:#dcfce7,stroke:#16a34a,color:#14532d;
>     class A request;
>     class B,C,D process;
>     class E outcome;
> ```
> </details>

</details>

## Health Endpoints

### <a id="liveness-probe"></a>Liveness Probe

<details>
<summary>Liveness Probe (GET /health/live)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/health/live` | GET | False | Process is up and the event loop responds. Never checks dependencies, so a database outage does not trigger restart storms. Use as the Kubernetes liveness probe. |

> <details>
> <summary>Request body</summary>
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "status": "alive"
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> None: liveness only fails if the process cannot respond at all (the probe times out).
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Health Endpoints]
>
>     Client -->|1. GET /health/live| Router
>     Router -->|2. 200 alive| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
> ```
>
> </div>
> </details>

</details>

---
### <a id="readiness-probe"></a>Readiness Probe

<details>
<summary>Readiness Probe (GET /health/ready)</summary>

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/health/ready` | GET | False | Ready for traffic: PostgreSQL reachable, Redis reachable when `REDIS_URL` is set, and not shutting down. Use as the readiness probe; failing removes the instance from load balancing. `GET /health` is a deprecated alias. |

> <details>
> <summary>Request body</summary>
>
> No request body.
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "status": "ready",
>   "database": "ok",
>   "redis": "ok"
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> **503 Service Unavailable** (A dependency is unreachable, or the instance is draining for shutdown):
> ```json
> {
>   "type": "https://errors.example.com/service_unavailable",
>   "title": "Service Unavailable",
>   "status": 503,
>   "detail": "Database connection failed",
>   "instance": "<request path>",
>   "code": "service_unavailable",
>   "request_id": "8c1b2f0e-5d7a-4c1e-9f3b-2a6d4e8c0b1a"
> }
> ```
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Client Frontend])
>     Router[Health Endpoints]
>     DB[(PostgreSQL)]
>
>     Client -->|1. GET /health/ready| Router
>     Router -->|2. SELECT 1 / Redis PING| DB
>     Router -->|3. 200 ready or 503| Client
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef repo fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class DB db
> ```
>
> </div>
> </details>

</details>

---

## Development Tools

### <a id="generate-code-graph"></a>Generate Code Graph

<details>
<summary>Generate Code Graph (POST /admin/code-graphs/generate)</summary>

Development only (`ENVIRONMENT=development` and the `codegraphs` dev dependency installed); hidden from `openapi.json`. Backs the **Graph** button that `/docs` adds to every operation. The generated viewer is served from `/code-graphs/index.html` (files in `services/identity/docs/code-graphs/`).

| URL | Method | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `/admin/code-graphs/generate` | POST | False | Resolves a Swagger operation to its route handler, traces its call graph statically with `codegraphs`, and returns a link to it in the viewer. A version prefix (`/v1`, `/v2`) is stripped when matching. |

> <details>
> <summary>Request body</summary>
>
> ```json
> {
>   "method": "POST",
>   "path": "/v1/auth/signup"
> }
> ```
> </details>
>
> <details>
> <summary>Response body</summary>
>
> ```json
> {
>   "url": "/code-graphs/index.html#post-auth-signup",
>   "label": "POST /auth/signup"
> }
> ```
> </details>
>
> <details>
> <summary>Error body</summary>
>
> - `404 endpoint_not_found`: no route decorator matches the method and path (e.g. routes defined in `app/main.py`); `detail` lists the closest matches.
> - `503 graphviz_not_found`: Graphviz's `dot` is not on `PATH`.
> - `422`: invalid method or missing path.
> </details>

> <details>
> <summary>Flow Diagram</summary>
>
> <div align="center">
>
> ```mermaid
> flowchart TD
>     Client([Swagger UI Graph button])
>     Router[Code Graph Route]
>     Codegraphs[codegraphs: load_modules, build_endpoint_flow, run]
>     Files[(docs/code-graphs)]
>
>     Client -->|1. POST /admin/code-graphs/generate| Router
>     Router -->|2. Resolve handler and trace| Codegraphs
>     Codegraphs -->|3. Write SVG + index.html| Files
>     Router -->|4. 200 url, label| Client
>     Client -->|5. Open /code-graphs/index.html#flow| Files
>
>     classDef client fill:#e1f5fe,stroke:#01579b,stroke-width:2px,color:#000
>     classDef route fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#000
>     classDef service fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#000
>     classDef db fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#000
>
>     class Client client
>     class Router route
>     class Codegraphs service
>     class Files db
> ```
>
> </div>
> </details>

</details>
