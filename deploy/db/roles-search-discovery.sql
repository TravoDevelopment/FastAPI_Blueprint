-- Least-privilege roles for search-discovery (run once per environment as an admin role).
-- Same PostgreSQL server as the identity service, but its own schema: the service can neither read nor change
-- other services' tables. Alembic runs as search_discovery_owner; the API as search_discovery_rw.

CREATE ROLE search_discovery_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE search_discovery_rw LOGIN PASSWORD :'app_password';

GRANT CONNECT ON DATABASE app TO search_discovery_owner, search_discovery_rw;

CREATE SCHEMA IF NOT EXISTS search_discovery AUTHORIZATION search_discovery_owner;
REVOKE ALL ON SCHEMA search_discovery FROM PUBLIC;
GRANT USAGE ON SCHEMA search_discovery TO search_discovery_rw;

ALTER DEFAULT PRIVILEGES FOR ROLE search_discovery_owner IN SCHEMA search_discovery
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO search_discovery_rw;
ALTER DEFAULT PRIVILEGES FOR ROLE search_discovery_owner IN SCHEMA search_discovery
  GRANT USAGE, SELECT ON SEQUENCES TO search_discovery_rw;

-- Keep other services' schemas closed to these roles (public is the identity service's schema).
REVOKE ALL ON SCHEMA public FROM search_discovery_owner, search_discovery_rw;

-- Secret keys: DB_USERNAME=search_discovery_rw, MIGRATION_DB_USERNAME=search_discovery_owner.
