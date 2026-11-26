"""Map repo-relative paths to grimp module names.

Grimp puts ``root / "src"`` on ``sys.path`` when that directory exists, so
``src/repolens/foo.py`` is module ``repolens.foo``.
"""

from __future__ import annotations

from pathlib import Path


def path_to_module(root: Path, relative: str) -> str | None:
    rel = relative.replace("\\", "/").lstrip("./")
    if not rel.endswith(".py"):
        return None
    if (root / "src").is_dir() and rel.startswith("src/"):
        rel = rel[4:]
    if rel.endswith("/__init__.py"):
        rel = rel[: -len("/__init__.py")]
    elif rel == "__init__.py":
        return None
    else:
        rel = rel[:-3]
    if not rel or any(part.startswith(".") for part in rel.split("/")):
        return None
    return rel.replace("/", ".")


def module_to_path(root: Path, module: str) -> str | None:
    if not module or any(part.startswith(".") for part in module.split(".")):
        return None
    rel = module.replace(".", "/")
    candidates = []
    if (root / "src").is_dir():
        candidates.append(f"src/{rel}.py")
        candidates.append(f"src/{rel}/__init__.py")
    candidates.append(f"{rel}.py")
    candidates.append(f"{rel}/__init__.py")
    for candidate in candidates:
        if (root / candidate).is_file():
            return candidate
    return None
