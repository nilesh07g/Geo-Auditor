import unittest
from unittest.mock import patch

import config
import database
from database import normalize_database_url
from db_models import AuditRecord
from sqlalchemy.dialects.postgresql import JSONB


class DatabaseConfigTests(unittest.TestCase):
    def test_cors_origins_default_to_known_development_and_production_origins(self):
        with patch("config.os.getenv", return_value=None):
            origins = config.get_cors_origins()

        self.assertIn("https://geo-auditor-frontend.vercel.app", origins)
        self.assertIn("http://localhost:5173", origins)

    def test_cors_origins_can_be_configured_as_exact_comma_separated_origins(self):
        with patch(
            "config.os.getenv",
            return_value=(
                " https://frontend-preview.vercel.app/ , "
                "http://localhost:5173 "
            ),
        ):
            origins = config.get_cors_origins()

        self.assertEqual(
            origins,
            [
                "https://frontend-preview.vercel.app",
                "http://localhost:5173",
            ],
        )

    def test_normalizes_supabase_postgresql_url_for_asyncpg(self):
        self.assertEqual(
            normalize_database_url("postgresql://user:password@host:5432/database"),
            "postgresql+asyncpg://user:password@host:5432/database?prepared_statement_cache_size=0",
        )

    def test_normalizes_legacy_postgres_url_for_asyncpg(self):
        self.assertEqual(
            normalize_database_url("postgres://user:password@host:5432/database"),
            "postgresql+asyncpg://user:password@host:5432/database?prepared_statement_cache_size=0",
        )

    def test_preserves_an_asyncpg_url(self):
        url = "postgresql+asyncpg://user:password@host:5432/database"
        self.assertEqual(
            normalize_database_url(url),
            f"{url}?prepared_statement_cache_size=0",
        )

    def test_removes_sslmode_url_option_and_preserves_other_options(self):
        url = normalize_database_url(
            "postgresql://user:password@host:5432/database"
            "?sslmode=require&application_name=geo-auditor"
        )

        self.assertIn("application_name=geo-auditor", url)
        self.assertIn("prepared_statement_cache_size=0", url)
        self.assertNotIn("sslmode", url)

    def test_engine_uses_serverless_safe_pool_and_asyncpg_options(self):
        database.get_engine.cache_clear()
        try:
            with (
                patch.object(database.settings, "DATABASE_URL", "postgresql://user:pass@host/db"),
                patch.object(database.settings, "DATABASE_POOL_SIZE", 1),
                patch.object(database.settings, "DATABASE_MAX_OVERFLOW", 0),
                patch("database.create_async_engine") as create_engine,
            ):
                database.get_engine()

            engine_options = create_engine.call_args.kwargs
            self.assertEqual(engine_options["pool_size"], 1)
            self.assertEqual(engine_options["max_overflow"], 0)
            self.assertEqual(
                engine_options["connect_args"],
                {"statement_cache_size": 0, "ssl": "require"},
            )
        finally:
            database.get_engine.cache_clear()

    def test_rejects_empty_or_non_postgresql_urls(self):
        for url in ("", "mysql://user:password@host/database"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_database_url(url)

    def test_audit_table_is_application_owned_and_references_supabase_auth(self):
        table = AuditRecord.__table__

        self.assertEqual(table.schema, "public")
        self.assertEqual(table.name, "audits")
        self.assertIn(
            "auth.users.id",
            {foreign_key.target_fullname for foreign_key in table.foreign_keys},
        )
        self.assertIsInstance(table.columns["report"].type, JSONB)
        self.assertIn(
            ("user_id", "audited_at"),
            {
                tuple(column.name for column in index.columns)
                for index in table.indexes
            },
        )


if __name__ == "__main__":
    unittest.main()
