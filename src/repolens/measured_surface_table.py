"""What counts as a surface for each checklist question the inventory can answer.

A surface is found by code text (``needles``, matched against lowercased source)
or by a file path (``path_hit``). No surface means the question is out of scope.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Surface:
    needles: tuple[str, ...]
    absent: str
    present: str
    path_hit: Callable[[str], bool] | None = None
    regex: bool = False


# Generated output, docs, and tests are not part of the product surface.
_NOT_PRODUCT_DIRS = frozenset(
    {
        "docs",
        "doc",
        "reports",
        "htmlcov",
        "coverage",
        "site",
        "node_modules",
        "dist",
        "build",
        "tests",
        "test",
        "__tests__",
        "fixtures",
    }
)
_UI_SUFFIXES = (
    ".html",
    ".htm",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".jsx",
    ".tsx",
    ".vue",
    ".svelte",
    ".astro",
)
_I18N_DIRS = frozenset({"locales", "locale", "i18n", "l10n", "translations"})
_I18N_SUFFIXES = (".po", ".pot", ".mo", ".xlf", ".xliff", ".arb")
_DB_DIRS = frozenset({"migrations", "alembic"})
_PWA_NAMES = frozenset(
    {
        "sw.js",
        "sw.ts",
        "service-worker.js",
        "service-worker.ts",
        "serviceworker.js",
        "ngsw-config.json",
    }
)


def _product_parts(path: str) -> list[str] | None:
    parts = path.split("/")
    if any(part in _NOT_PRODUCT_DIRS for part in parts[:-1]):
        return None
    if parts[-1].startswith("test_"):
        return None
    return parts


def _ui_path(path: str) -> bool:
    return _product_parts(path) is not None and path.endswith(_UI_SUFFIXES)


def _i18n_path(path: str) -> bool:
    parts = _product_parts(path)
    if parts is None:
        return False
    return path.endswith(_I18N_SUFFIXES) or any(part in _I18N_DIRS for part in parts[:-1])


def _database_path(path: str) -> bool:
    parts = _product_parts(path)
    if parts is None:
        return False
    if path.endswith(".sql") or parts[-1] == "schema.prisma":
        return True
    return any(part in _DB_DIRS for part in parts[:-1])


def _pwa_path(path: str) -> bool:
    parts = _product_parts(path)
    if parts is None:
        return False
    return path.endswith(".webmanifest") or parts[-1] in _PWA_NAMES


_UI_NEEDLES = (
    "from 'react'",
    'from "react"',
    "react-dom",
    "@angular/core",
    "from 'vue'",
    'from "vue"',
    "document.getelementbyid",
    "document.queryselector",
)

SURFACES: dict[str, Surface] = {
    "sec.authn_authz": Surface(
        (
            r"\blogin\b",
            r"\boauth2\b",
            r"oauth\.",
            r"\bjwt\.",
            r"\brbac\b",
            r"\bauthenticate\b",
            r"\bauthorize\b",
            r"\bauthn\b",
            r"\bauthz\b",
        ),
        "Inventory has no login, token, or permission surface.",
        "Inventory has a login, token, or permission surface.",
        regex=True,
    ),
    "sec.upload_path": Surface(
        ("upload", "multipart", "zipfile", "tarfile", "extractall"),
        "Inventory has no upload or archive extract.",
        "Inventory has an upload or archive extract.",
    ),
    "sec.redos": Surface(
        (
            "re.compile(",
            "re.search(",
            "re.match(",
            "re.fullmatch(",
            "re.findall(",
            "re.finditer(",
            "re.sub(",
            "re.subn(",
            "re.split(",
            "regex.",
            "regexp(",
            "regexp.mustcompile",
            "regex::new",
            "pattern.compile(",
            "preg_match",
            ".test(",
            ".match(/",
            ".replace(/",
            ".split(/",
            "=~",
        ),
        "Inventory has no regular expressions.",
        "Inventory uses regular expressions.",
    ),
    "sec.transport_tls": Surface(
        (
            "import requests",
            "requests.",
            "httpx",
            "urllib",
            "aiohttp",
            "http.client",
            "import socket",
            "import ssl",
            "ssl.",
            "fetch(",
            "axios",
            "net/http",
            "reqwest",
            "okhttp",
            "httpclient",
            "grpc",
            "websocket",
            "boto3",
            "smtplib",
            "ftplib",
        ),
        "Inventory makes no network calls.",
        "Inventory makes network calls.",
    ),
    "sec.log_injection": Surface(
        (
            "import logging",
            "logging.",
            "getlogger",
            "logger.",
            "console.log",
            "console.error",
            "console.warn",
            "log.info(",
            "log.warn",
            "log.error(",
            "log.debug(",
            "slog.",
            "log.printf",
            "log.println",
            "winston",
            "pino",
            "log4j",
            "slf4j",
            "tracing::",
            "logrus",
        ),
        "Inventory has no logging calls.",
        "Inventory has logging calls.",
    ),
    "rel.concurrency": Surface(
        ("threading", "asyncio", "multiprocessing", "threadpool", "rlock", "semaphore"),
        "Inventory has no concurrent work.",
        "Inventory has concurrent work.",
    ),
    "rel.error_recovery": Surface(
        ("except", "timeout", "retry", "backoff"),
        "Inventory has no exception, timeout, or retry handling.",
        "Inventory has exception, timeout, or retry handling.",
    ),
    "arch.frontend": Surface(
        _UI_NEEDLES,
        "Inventory has no UI files (HTML, CSS, JSX, TSX, Vue, or Svelte).",
        "Inventory has UI files.",
        path_hit=_ui_path,
    ),
    "arch.a11y": Surface(
        _UI_NEEDLES,
        "Inventory has no UI files, so there is no screen to make accessible.",
        "",
        path_hit=_ui_path,
    ),
    "arch.pwa": Surface(
        ("navigator.serviceworker", "workbox"),
        "Inventory has no web app manifest or service worker.",
        "Inventory has a web app manifest or service worker.",
        path_hit=_pwa_path,
    ),
    "arch.i18n": Surface(
        (
            "import gettext",
            "from gettext",
            "gettext.",
            "i18next",
            "react-intl",
            "vue-i18n",
            "@angular/localize",
            "flask_babel",
            "django.utils.translation",
            "babel.support",
            "fluent.runtime",
        ),
        "Inventory has no translation files or translation library.",
        "Inventory has translation files or a translation library.",
        path_hit=_i18n_path,
    ),
    "arch.database": Surface(
        (
            "sqlite3",
            "sqlalchemy",
            "psycopg",
            "pymongo",
            "import redis",
            "from redis",
            "mysql",
            "asyncpg",
            "aiosqlite",
            "duckdb",
            "peewee",
            "django.db",
            "prisma",
            "typeorm",
            "mongoose",
            "sequelize",
            "knex",
            "database/sql",
            "gorm.io",
            "jdbc",
            "diesel::",
            "sqlx::",
            "dynamodb",
            "firestore",
        ),
        "Inventory has no database driver, ORM, SQL file, or migration.",
        "Inventory has a database driver, ORM, SQL file, or migration.",
        path_hit=_database_path,
    ),
}
