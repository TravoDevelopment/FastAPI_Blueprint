-- Least-privilege roles for user-profile (run once per environment as an admin role).
-- Same PostgreSQL server as the identity service, but its own schema: the service can neither read nor change
-- other services' tables. Alembic runs as user_profile_owner; the API as user_profile_rw.

CREATE ROLE user_profile_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE user_profile_rw LOGIN PASSWORD :'app_password';

GRANT CONNECT ON DATABASE app TO user_profile_owner, user_profile_rw;

CREATE SCHEMA IF NOT EXISTS user_profile AUTHORIZATION user_profile_owner;
REVOKE ALL ON SCHEMA user_profile FROM PUBLIC;
GRANT USAGE ON SCHEMA user_profile TO user_profile_rw;

ALTER DEFAULT PRIVILEGES FOR ROLE user_profile_owner IN SCHEMA user_profile
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO user_profile_rw;
ALTER DEFAULT PRIVILEGES FOR ROLE user_profile_owner IN SCHEMA user_profile
  GRANT USAGE, SELECT ON SEQUENCES TO user_profile_rw;

-- Keep other services' schemas closed to these roles (public is the identity service's schema).
REVOKE ALL ON SCHEMA public FROM user_profile_owner, user_profile_rw;

-- Secret keys: DB_USERNAME=user_profile_rw, MIGRATION_DB_USERNAME=user_profile_owner.
