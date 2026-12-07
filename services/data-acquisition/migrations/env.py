
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from sqlalchemy.schema import CreateSchema

from app.core.config import config as app_config
from app.models import Base

config = context.config

# Escape "%" because ConfigParser treats it as interpolation.
# Database passwords may contain "%" characters.
config.set_main_option(
    "sqlalchemy.url",
    app_config.database_url.replace("%", "%%"),
)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Registry of all module models.
target_metadata = Base.metadata

# This service manages only its own PostgreSQL schema.
SCHEMA = app_config.DB_SCHEMA


def run_migrations_offline() -> None:
    """Run migrations in offline mode."""

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table_schema=SCHEMA,
        include_schemas=True,
        include_name=lambda name, type_, _parent: (
            type_ != "schema" or name == SCHEMA
        ),
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Configure and execute migrations using the database connection."""

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        version_table_schema=SCHEMA,
        include_schemas=True,
        include_name=lambda name, type_, _parent: (
            type_ != "schema" or name == SCHEMA
        ),
    )

    with context.begin_transaction():
        # Create the service schema only if it does not already exist.
        connection.execute(
            CreateSchema(SCHEMA, if_not_exists=True)
        )

        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations."""

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={
            "server_settings": {
                "search_path": SCHEMA,
                "timezone": "UTC",
            }
        },
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in online mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
