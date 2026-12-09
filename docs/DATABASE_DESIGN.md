# Database Design and Schema

This document outlines the PostgreSQL schemas, table columns, and relationships for the application. Services own separate schemas and define their own audit and deletion behavior.

## Entity Relationship Diagram

Below is the Mermaid ER diagram representing the relationships between the database tables:

```mermaid
erDiagram
    users {
        uuid id PK "Primary Key (gen_random_uuid())"
        boolean is_active "Active status flag"
        boolean is_deleted "Soft-delete flag"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        varchar created_by "Username of creator"
        varchar updated_by "Username of modifier"
        int version "Optimistic-locking version"
        text email "Unique email address"
        text username "Unique username"
        text password "Hashed password"
        varchar role "RBAC role (user, admin)"
        int token_version "Bumped to revoke all access tokens"
        timestamptz email_verified_at "Email verification time (nullable)"
        int failed_login_attempts "Consecutive failed logins"
        timestamptz locked_until "Login lockout expiry (nullable)"
        text mfa_secret_encrypted "Encrypted TOTP seed (nullable)"
        timestamptz mfa_enabled_at "MFA activation time (nullable)"
    }

    refresh_tokens {
        uuid id PK "Primary Key (gen_random_uuid())"
        boolean is_active "Active status flag"
        boolean is_deleted "Soft-delete flag"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        varchar created_by "Username of creator"
        varchar updated_by "Username of modifier"
        int version "Optimistic-locking version"
        uuid user_id FK "Foreign Key to users.id"
        varchar token_hash "SHA-256 of the refresh token (unique)"
        uuid family_id "Shared by all rotations of one sign-in"
        timestamptz expires_at "Expiry"
        timestamptz revoked_at "Revocation/rotation time (nullable)"
        uuid replaced_by_id "Successor token id (nullable)"
        text user_agent "Client user agent (nullable)"
        varchar ip_address "Client IP (nullable)"
    }

    one_time_tokens {
        uuid id PK "Primary Key (gen_random_uuid())"
        boolean is_active "Active status flag"
        boolean is_deleted "Soft-delete flag"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        varchar created_by "Username of creator"
        varchar updated_by "Username of modifier"
        int version "Optimistic-locking version"
        uuid user_id FK "Foreign Key to users.id"
        varchar purpose "verify_email or reset_password"
        varchar token_hash "SHA-256 of the token (unique)"
        timestamptz expires_at "Expiry"
        timestamptz used_at "Consumption time (nullable)"
    }

    outbox_events {
        uuid id PK "Primary Key (gen_random_uuid())"
        boolean is_active "Active status flag"
        boolean is_deleted "Soft-delete flag"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        varchar created_by "Username of creator"
        varchar updated_by "Username of modifier"
        int version "Optimistic-locking version"
        varchar event_type "Handler key, e.g. email.send"
        jsonb payload "Event data"
        varchar status "pending, done or dead"
        int attempts "Delivery attempts so far"
        timestamptz available_at "Next delivery time (backoff)"
        timestamptz processed_at "Delivery time (nullable)"
        text last_error "Last failure (nullable)"
    }

    audit_logs {
        uuid id PK "Primary Key (gen_random_uuid())"
        boolean is_active "Active status flag"
        boolean is_deleted "Soft-delete flag"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        varchar created_by "Username of creator"
        varchar updated_by "Username of modifier"
        int version "Optimistic-locking version"
        uuid actor_id "Acting user (no FK: survives account deletion)"
        varchar action "e.g. auth.signin.failed"
        varchar resource_type "Affected resource type (nullable)"
        varchar resource_id "Affected resource id (nullable)"
        varchar outcome "success or failure"
        varchar ip_address "Client IP (nullable)"
        text user_agent "Client user agent (nullable)"
        varchar request_id "Correlation id (nullable)"
        jsonb details "Extra context, never secrets"
    }

    idempotency_keys {
        uuid id PK "Primary Key (gen_random_uuid())"
        varchar scope "user:<id> or ip:<address>"
        varchar key "Client Idempotency-Key"
        varchar request_hash "SHA-256 of method, path and body"
        varchar status "in_progress or completed"
        int response_status "Stored status code (nullable)"
        jsonb response_headers "Stored headers (nullable)"
        bytea response_body "Stored body (nullable)"
        timestamptz expires_at "Expiry (IDEMPOTENCY_TTL_HOURS)"
    }

    acquisition_sources {
        uuid id PK "Source ID"
        varchar name "Display name (up to 120 characters)"
        text name_key "Casefolded name (unique index)"
        text description "Optional description"
        boolean is_enabled "Available for scraping jobs"
        jsonb source_urls "Canonical HTTPS URLs"
        uuid created_by "Creator in identity service (no FK)"
        uuid updated_by "Last editor in identity service (no FK)"
        timestamptz created_at "Creation timestamp"
        timestamptz updated_at "Last update timestamp"
        int version "Update counter"
    }

    users ||--o{ refresh_tokens : "sessions"
    users ||--o{ one_time_tokens : "verification/reset links"
```

---

## Tables and Columns Detail

### 1. Common Audit Columns (`BaseModel`)

Identity models that inherit from `BaseModel` include these columns automatically.

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | Primary Key, Default: `gen_random_uuid()` | Unique identifier for each record. UUIDv4 is used to prevent sequential enumeration attacks and ease replication. |
| `is_active` | `BOOLEAN` | Default: `true` | Indicates if the record is active. Used for temporary suspensions or visibility toggle without deleting. |
| `is_deleted` | `BOOLEAN` | Default: `false` | Soft-delete flag. Instead of hard-deleting records (which can break referential integrity/logs), we toggle this flag. |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | Default: `now()` | Audit timestamp recording when the record was inserted. Stores timezone info to maintain global consistency. |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | Default: `now()`, Auto-updates | Audit timestamp recording when the record was last modified. |
| `created_by` | `VARCHAR(100)` | Not Null | The username/identifier of the actor who created this record. Useful for multi-tenant and session auditing. |
| `updated_by` | `VARCHAR(100)` | Not Null | The username/identifier of the actor who last modified this record. |
| `version` | `INTEGER` | Not Null, default `1` | Optimistic-locking counter: every ORM update checks and increments it, so a concurrent update fails with 409 instead of being lost. Exposed to clients as the `ETag`. Core `UPDATE` statements must bump it explicitly. |

---

### 2. `users` Table

Stores user account profiles and credentials.

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `email` | `TEXT` | Unique, Not Null, Indexed | The user's primary email address. Used as an authentication credential and communication target. |
| `username` | `TEXT` | Unique, Not Null, Indexed | Publicly visible handle for the user. Used as reference for `created_by`/`updated_by` audit fields. |
| `password` | `TEXT` | Not Null | A secure bcrypt/argon2 hash of the user's password. Never stored in plain text. |
| `role` | `VARCHAR(32)` | Not Null, default `'user'` | RBAC role; the permissions of each role are defined in code (`app/modules/auth/permissions.py`) so changes are reviewed. |
| `token_version` | `INTEGER` | Not Null, default `0` | Embedded in every access token (`ver` claim). Incrementing it (password change/reset, sign-out everywhere) instantly invalidates all access tokens already issued. |
| `email_verified_at` | `TIMESTAMPTZ` | Nullable | When the user proved ownership of the email (verification link or password reset). `NULL` = unverified; `REQUIRE_VERIFIED_EMAIL` can block sign-in until set. |
| `failed_login_attempts` | `INTEGER` | Not Null, default `0` | Consecutive failed sign-ins; reset on success. Persisted even though the failing request returns 401. |
| `locked_until` | `TIMESTAMPTZ` | Nullable | Set for `LOGIN_LOCKOUT_MINUTES` after `LOGIN_MAX_FAILED_ATTEMPTS` failures to stop password guessing per account (complements per-IP rate limits). |
| `mfa_secret_encrypted` | `TEXT` | Nullable | TOTP seed encrypted with `FIELD_ENCRYPTION_KEY` (Fernet), so a database leak does not expose second factors. Present but inactive during enrolment. |
| `mfa_enabled_at` | `TIMESTAMPTZ` | Nullable | When TOTP MFA was activated; non-null means sign-in requires a code. |

- **Relationships:**
  - Has many `refresh_tokens` and `one_time_tokens` (1:N, cascading deletes).

---

### 3. `refresh_tokens` Table

One row per issued refresh token (one per device session, rotated on every refresh). See `docs/adr/0008-session-tokens.md`.

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `user_id` | `UUID` | FK (`users.id`), Not Null, Indexed | Owner of the session. Deletes cascade with the user. |
| `token_hash` | `VARCHAR(64)` | Unique, Not Null, Indexed | SHA-256 of the opaque token. The token itself is never stored, so a database leak cannot be replayed. |
| `family_id` | `UUID` | Not Null, Indexed | Identifies all tokens descending from one sign-in. Replaying a rotated token revokes the whole family (theft detection). |
| `expires_at` | `TIMESTAMPTZ` | Not Null | Absolute expiry (`REFRESH_TOKEN_EXPIRE_DAYS`). |
| `revoked_at` | `TIMESTAMPTZ` | Nullable | Set when rotated, signed out or revoked. A revoked token can never be used again. |
| `replaced_by_id` | `UUID` | Nullable | The token issued when this one was rotated (audit trail of the chain). |
| `user_agent` | `TEXT` | Nullable | Client user agent at issuance, to help users/support identify sessions. |
| `ip_address` | `VARCHAR(64)` | Nullable | Client IP at issuance (resolved via trusted proxies). |

- **Relationships:**
  - Belongs to one `user`.

---

### 4. `one_time_tokens` Table

Single-use, expiring tokens sent by email for email verification and password reset.

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `user_id` | `UUID` | FK (`users.id`), Not Null, Indexed | Account the link belongs to. Deletes cascade with the user. |
| `purpose` | `VARCHAR(32)` | Not Null | `verify_email` or `reset_password`; a token is only accepted for its purpose. |
| `token_hash` | `VARCHAR(64)` | Unique, Not Null, Indexed | SHA-256 of the token in the link; the raw token is never stored. |
| `expires_at` | `TIMESTAMPTZ` | Not Null | Short validity (`EMAIL_VERIFICATION_EXPIRE_HOURS` / `PASSWORD_RESET_EXPIRE_MINUTES`). |
| `used_at` | `TIMESTAMPTZ` | Nullable | Set on use (and on older tokens when a new one is issued), making links single-use. |

- **Relationships:**
  - Belongs to one `user`.

---

### 5. `outbox_events` Table

Transactional outbox: side effects and integration events written in the same transaction as the business change and delivered by the worker (see `docs/adr/0010-background-jobs-and-outbox.md`).

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `event_type` | `VARCHAR(100)` | Not Null | Selects the handler registered in the container (e.g. `email.send`). |
| `payload` | `JSONB` | Not Null | Everything the handler needs; must not require reading mutable state later. Avoid secrets. |
| `status` | `VARCHAR(16)` | Not Null, default `'pending'` | `pending` (due for delivery), `done` (delivered, purged after 7 days) or `dead` (dead-letter queue after `OUTBOX_MAX_ATTEMPTS`). |
| `attempts` | `INTEGER` | Not Null, default `0` | Failed delivery attempts; drives exponential backoff and dead-lettering. |
| `available_at` | `TIMESTAMPTZ` | Not Null, default `now()`, partial index where `status = 'pending'` | Earliest next delivery time. The partial index keeps relay polling cheap as delivered rows accumulate. |
| `processed_at` | `TIMESTAMPTZ` | Nullable | When the event was delivered. |
| `last_error` | `TEXT` | Nullable | Last failure message, for debugging dead letters. |

---

### 6. `audit_logs` Table

Append-only trail of security-relevant and administrative actions (see `docs/adr/0011-observability.md`). The application never updates or deletes rows.

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `actor_id` | `UUID` | Nullable, index (`actor_id`, `created_at`) | Who acted. Deliberately not a foreign key so the trail survives account deletion; `NULL` for anonymous attempts (e.g. sign-in with an unknown email). |
| `action` | `VARCHAR(100)` | Not Null, index (`action`, `created_at`) | Dotted event name such as `auth.signin.failed`, `auth.password.changed`, `user.deleted`. |
| `resource_type` | `VARCHAR(50)` | Nullable | Type of the affected resource, when there is one. |
| `resource_id` | `VARCHAR(100)` | Nullable | Identifier of the affected resource (string, so any id format fits). |
| `outcome` | `VARCHAR(16)` | Not Null | `success` or `failure`. Failures are persisted although the request fails. |
| `ip_address` | `VARCHAR(64)` | Nullable | Client IP resolved through trusted proxies. Personal data: covered by the retention policy. |
| `user_agent` | `TEXT` | Nullable | Client user agent (truncated to 500 characters). |
| `request_id` | `VARCHAR(128)` | Nullable | Correlation id to join with logs and traces. |
| `details` | `JSONB` | Not Null | Additional context (e.g. failure reason). Must never contain secrets or credentials. |

---

### 7. `idempotency_keys` Table

Responses of `POST`/`PATCH` requests sent with an `Idempotency-Key` header, so retries replay the original result instead of repeating the side effect (see `app/shared/idempotency.py`).

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `scope` | `VARCHAR(100)` | Not Null, unique with `key` | Owner of the key (`user:<id>` from the session, else `ip:<address>`), so clients cannot collide with or read each other's keys. |
| `key` | `VARCHAR(255)` | Not Null, unique with `scope` | The client-supplied `Idempotency-Key`. |
| `request_hash` | `VARCHAR(64)` | Not Null | SHA-256 of method, path and body; a retry with a different body is rejected (422). |
| `status` | `VARCHAR(16)` | Not Null | `in_progress` while the first request runs (concurrent retries get 409), then `completed`. 5xx results are not stored. |
| `response_status` | `INTEGER` | Nullable | Stored status code to replay. |
| `response_headers` | `JSONB` | Nullable | Stored `Content-Type`, `Location`, `ETag`. |
| `response_body` | `BYTEA` | Nullable | Stored body (up to 1 MiB). |
| `expires_at` | `TIMESTAMPTZ` | Not Null, Indexed | After `IDEMPOTENCY_TTL_HOURS` the key may be reused; expired rows are purged by the worker. |

---

### 8. `data_acquisition.acquisition_sources` Table

Stores Source Registry entries in the data-acquisition service schema (`DB_SCHEMA`, default `data_acquisition`).

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | Primary Key | Application-assigned source identifier. |
| `name` | `VARCHAR(120)` | Not Null | Display name with original casing. |
| `name_key` | `TEXT` | Not Null, unique index `ix_acquisition_sources_name_key` | Unicode-casefolded display name for uniqueness and literal substring filtering. Casefolding can expand a valid display name beyond 120 characters. |
| `description` | `TEXT` | Nullable | Optional summary of the source. |
| `is_enabled` | `BOOLEAN` | Not Null, Indexed | Whether the source may be used for scraping jobs. |
| `source_urls` | `JSONB` | Not Null | List of canonical HTTPS URLs for the source. |
| `created_by` | `UUID` | Not Null | Identity-service actor who created the source; no cross-service foreign key. |
| `updated_by` | `UUID` | Not Null | Identity-service actor who last updated the source; no cross-service foreign key. |
| `created_at` | `TIMESTAMPTZ` | Not Null, Default: `now()` | Insertion timestamp. |
| `updated_at` | `TIMESTAMPTZ` | Not Null, Default: `now()` | Last modification timestamp, updated by the ORM. |
| `version` | `INTEGER` | Not Null | Application-managed update counter. |
## Data Acquisition Service (`data_acquisition` schema)

The Data Acquisition service owns the following PostgreSQL tables. Its `AuditColumnsMixin` supplies `id`,
`created_at`, `updated_at`, and `version`; unlike the Identity service's models, these tables do not inherit
`is_active`, `is_deleted`, `created_by`, or `updated_by` unless those fields are defined below.

### Entity Relationship Diagram

```mermaid
erDiagram
    scraping_schedules {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        int version
        varchar name
        varchar frequency
        int interval_days
        timestamptz next_run_at
        boolean is_enabled
        boolean is_deleted
    }

    parent_executions {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        int version
        varchar trigger_type
        varchar status
        uuid schedule_id FK
        uuid occurrence_id FK
        boolean discovery_completed
        timestamptz started_at
        timestamptz completed_at
        int total_count
        int succeeded_count
        int failed_count
        int cancelled_count
    }

    scraping_jobs {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        int version
        uuid parent_execution_id FK
        int sequence
        uuid destination_id
        varchar place_name
        uuid category_id
        varchar facility_category_name
        varchar status
        text result_reference
        int retry_max_attempts
        int retry_delay_seconds
    }

    job_attempts {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        int version
        uuid scraping_job_id FK
        varchar phase
        int attempt_number
        varchar status
        timestamptz started_at
        timestamptz finished_at
        timestamptz next_retry_at
        text error_code
    }

    schedule_occurrences {
        uuid id PK
        timestamptz created_at
        timestamptz updated_at
        int version
        uuid schedule_id FK
        text occurrence_key
        timestamptz due_at
        varchar status
        uuid parent_execution_id FK
    }

    scraping_schedules ||--o{ parent_executions : schedules
    scraping_schedules ||--o{ schedule_occurrences : generates
    parent_executions ||--o{ scraping_jobs : contains
    scraping_jobs ||--o{ job_attempts : records
    parent_executions o|--o{ schedule_occurrences : claims
    schedule_occurrences o|--o{ parent_executions : triggers
```

### Shared Data Acquisition Audit Columns

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | Primary Key | Stable identifier for domain entities and their references. |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | Not Null, default `now()` | Records when the row was first persisted, preserving UTC-aware domain timestamps where supplied. |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | Not Null, default `now()`, updated on ORM changes | Tracks persistence updates for operational diagnostics and ordering. |
| `version` | `INTEGER` | Not Null, default `1` in the ORM | Supports the shared platform audit/version convention; repository updates increment it. |

### `scraping_schedules`

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `name` | `VARCHAR(120)` | Not Null | Human-readable schedule name used by operators. |
| `frequency` | `VARCHAR(24)` | Not Null | Persisted schedule frequency value, currently `weekly`. |
| `interval_days` | `INTEGER` | Not Null, greater than `0` | Stores the configured cadence interval. |
| `next_run_at` | `TIMESTAMPTZ` | Not Null, indexed with `is_enabled` | Determines when the due-schedule query may select this schedule. |
| `is_enabled` | `BOOLEAN` | Not Null, default `false` | Stops or permits future schedule processing without removing its history. |
| `is_deleted` | `BOOLEAN` | Not Null, default `false` | Soft-deletion flag; deleted schedules are excluded from due queries while retaining audit history. |

### `parent_executions`

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `trigger_type` | `VARCHAR(24)` | Not Null | Records whether the parent run was `manual` or `scheduled`. |
| `status` | `VARCHAR(32)` | Not Null, indexed | Stores discovery and aggregate execution state. |
| `schedule_id` | `UUID` | Nullable FK to `scraping_schedules.id`, `ON DELETE SET NULL`, indexed | Links scheduled runs to their schedule while retaining execution history if a schedule is removed. |
| `occurrence_id` | `UUID` | Nullable FK to `schedule_occurrences.id`, `ON DELETE SET NULL` | Records the occurrence that initiated the run, when applicable. |
| `gn_identifiers` | `JSONB` | Not Null, default `'[]'::jsonb` | Mandatory GN division identifiers scoping scheduled/manual runs. |
| `discovery_completed` | `BOOLEAN` | Not Null, default `false` | Distinguishes discovery in progress from the child-job execution phase. |
| `started_at` | `TIMESTAMPTZ` | Nullable | Captures when execution started. |
| `completed_at` | `TIMESTAMPTZ` | Nullable | Captures terminal completion time for duration and operational reporting. |
| `total_count` | `INTEGER` | Not Null, default `0`, nonnegative | Number of child jobs discovered for the execution. |
| `succeeded_count` | `INTEGER` | Not Null, default `0`, nonnegative | Number of successful child jobs in the latest summary. |
| `failed_count` | `INTEGER` | Not Null, default `0`, nonnegative | Number of failed child jobs in the latest summary. |
| `cancelled_count` | `INTEGER` | Not Null, default `0`, nonnegative | Number of cancelled child jobs in the latest summary. |

### `scraping_jobs`

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `parent_execution_id` | `UUID` | Not Null FK to `parent_executions.id`, `ON DELETE CASCADE`, indexed | Associates each child job with the execution whose discovery created it. |
| `sequence` | `INTEGER` | Not Null, at least `1`, unique with `parent_execution_id` | Discovery order within one parent execution; later jobs cannot begin until earlier jobs are terminal. |
| `destination_id` | `UUID` | Not Null | Identifies the discovered destination owned outside this module; intentionally no cross-service foreign key is used. |
| `place_name` | `VARCHAR(160)` | Not Null | Stores the destination name captured by the discovery snapshot. |
| `latitude` | `FLOAT` | Not Null, default `0` | Destination latitude captured by the discovery snapshot; used as the facility-discovery center. |
| `longitude` | `FLOAT` | Not Null, default `0` | Destination longitude captured by the discovery snapshot; used as the facility-discovery center. |
| `category_id` | `UUID` | Nullable (legacy rows) / Not Null for new jobs | Identifies the facility category owned outside this module; intentionally no cross-service foreign key is used. |
| `category_code` | `VARCHAR(100)` | Not Null, default `''` | Discovery facility category code (e.g. `ACCOMMODATION_FACILITIES`) passed to `discover_facilities`. |
| `facility_category_name` | `VARCHAR(160)` | Not Null | Stores the facility category name captured by the discovery snapshot. |
| `radius_meters` | `INTEGER` | Not Null, default `1000` | Facility-discovery search radius for this child job. |
| `status` | `VARCHAR(32)` | Not Null, indexed | Stores the job lifecycle state, including retryable and terminal outcomes. |
| `result_reference` | `TEXT` | Nullable | Points to the produced scrape result without storing the result payload in the job row. |
| `retry_max_attempts` | `INTEGER` | Not Null, default `3`, at least `1` | Persists the domain retry-policy limit used to bound attempts. |
| `retry_delay_seconds` | `INTEGER` | Not Null, default `60`, nonnegative | Persists the retry-policy delay used to calculate the next retry time. |

### `job_attempts`

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `scraping_job_id` | `UUID` | Not Null FK to `scraping_jobs.id`, `ON DELETE CASCADE`, indexed | Associates attempt history with its child scraping job. |
| `phase` | `VARCHAR(24)` | Not Null | Distinguishes scraper attempts from review attempts. |
| `attempt_number` | `INTEGER` | Not Null, at least `1`, unique with `scraping_job_id` | Orders retries and prevents duplicate attempt numbers for one job. |
| `status` | `VARCHAR(32)` | Not Null | Records running, successful, retryable-failure, or permanent-failure state. |
| `started_at` | `TIMESTAMPTZ` | Nullable | Records when the attempt began. |
| `finished_at` | `TIMESTAMPTZ` | Nullable | Records when the attempt reached an outcome. |
| `next_retry_at` | `TIMESTAMPTZ` | Nullable, indexed | Records the scheduled retry time when the attempt failed retryably. |
| `error_code` | `TEXT` | Nullable | Preserves the failure code for diagnostics and retry decisions. |

### `schedule_occurrences`

| Column | Type | Constraints | Description & Comment |
| :--- | :--- | :--- | :--- |
| `schedule_id` | `UUID` | Not Null FK to `scraping_schedules.id`, `ON DELETE CASCADE`, indexed | Associates the occurrence with the schedule that generated it. |
| `occurrence_key` | `TEXT` | Not Null, unique with `schedule_id` | Provides an idempotency key so the same schedule slot cannot be persisted twice. |
| `due_at` | `TIMESTAMPTZ` | Not Null | Stores the scheduled time represented by this occurrence. |
| `status` | `VARCHAR(24)` | Not Null, indexed (`ix_schedule_occurrences_status_due_at` with `due_at`) | Persists pending, claimed, processing, completed, or failed state. |
| `parent_execution_id` | `UUID` | Nullable FK to `parent_executions.id`, `ON DELETE SET NULL`, indexed | Links an occurrence to its claimed execution while preserving the occurrence if that execution is removed. |

### Phase 3 Index & Constraint Notes (`data_acquisition` schema)

- **Query indexes verified with `EXPLAIN ANALYZE`:** `ix_schedule_occurrences_status_due_at` on `schedule_occurrences(status, due_at)`, `ix_parent_executions_status` on `parent_executions(status)`, `ix_scraping_jobs_status` on `scraping_jobs(status)`, and `ix_job_attempts_next_retry_at` on `job_attempts(next_retry_at)` are already present and used by the scheduler/retry queries; no additional index migration is required.
- **Duplicate prevention constraints:** `facilities` enforces `uq_facilities_name_coords` (`name_key`, `latitude`, `longitude`), `destination_facilities` enforces its composite primary key (`destination_id`, `facility_id`), and `source_references` enforces partial unique indexes `uq_source_references_dest_url` and `uq_source_references_fac_url`. Expected concurrent duplicates are handled idempotently using nested savepoints (`begin_nested()`) or `ON CONFLICT DO NOTHING`.
