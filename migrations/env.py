"""Alembic environment for the ATLAS core engine.

The database URL is resolved from the ATLAS settings (``ATLAS_DATABASE_URL``)
so that migrations always target the same database as the application. The
value in ``alembic.ini`` is only used as a fallback.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from atlas.core.config import get_settings
from atlas.core.db.base import SQLModel

# The Alembic Config object, which provides access to the values within the
# .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Model metadata used for '--autogenerate' support.
target_metadata = SQLModel.metadata


def _database_url() -> str:
    """Resolve the database URL from the environment, falling back to alembic.ini."""
    url = os.getenv("ATLAS_DATABASE_URL", "").strip()
    if url:
        return url
    try:
        return get_settings().database_url
    except RuntimeError:
        return config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine, though an
    Engine is acceptable here as well. By skipping the Engine creation we
    don't even need a DBAPI to be available.
    """
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against a live connection."""
    section = config.get_section(config.config_ini_section, {}) or {}
    section["sqlalchemy.url"] = _database_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
