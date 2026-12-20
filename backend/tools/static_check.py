"""Static checks usable without installing anything:
 1. unused imports, 2. names used inside functions that are defined nowhere (typos), 3. import-smoke with stubbed third-party packages.
Usage (from backend/): python tools/static_check.py"""
import ast
import builtins
import pathlib
import symtable
import sys
import types
from unittest.mock import MagicMock

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = sorted(p for d in ("app", "scripts", "alembic", "tests", "tools") for p in (ROOT / d).rglob("*.py"))


def unused_imports(path: pathlib.Path) -> list[str]:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    if path.name == "__init__.py":
        return []
    imported: dict[str, int] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                imported[(a.asname or a.name).split(".")[0]] = n.lineno
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                imported[a.asname or a.name] = n.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
    lines = src.splitlines()
    return [f"{path.relative_to(ROOT)}:{ln} unused import '{name}'" for name, ln in imported.items()
            if name not in used and "noqa" not in lines[ln - 1] and name != "annotations"]


def undefined_names(path: pathlib.Path) -> list[str]:
    src = path.read_text(encoding="utf-8")
    top = symtable.symtable(src, str(path), "exec")
    defined = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    out: list[str] = []

    def walk(t):
        for ch in t.get_children():
            if ch.get_type() == "function" or ch.get_type() == "class":
                for s in ch.get_symbols():
                    n = s.get_name()
                    if s.is_global() and s.is_referenced() and n not in defined and not hasattr(builtins, n):
                        out.append(f"{path.relative_to(ROOT)}: '{n}' used in {ch.get_name()}() but not defined")
            walk(ch)

    walk(top)
    return out


def import_smoke() -> list[str]:
    """Import every app module with third-party packages replaced by light stubs, to catch import-time errors."""
    class _Base:
        def __init__(self, **kw): self.__dict__.update(kw)
        def __class_getitem__(cls, item): return cls
    def passthrough(*a, **k):
        return (lambda f: f) if not a or not callable(a[0]) else a[0]
    stubs = {}
    pyd = types.ModuleType("pydantic"); pyd.BaseModel = _Base; pyd.ConfigDict = dict; pyd.Field = lambda *a, **k: None
    pyd.HttpUrl = str; pyd.field_validator = passthrough; stubs["pydantic"] = pyd
    ps = types.ModuleType("pydantic_settings"); ps.BaseSettings = _Base; ps.SettingsConfigDict = dict; stubs["pydantic_settings"] = ps
    sao = types.ModuleType("sqlalchemy.orm")
    class Mapped:
        def __class_getitem__(cls, item): return cls
    sao.Mapped = Mapped; sao.mapped_column = lambda *a, **k: None; sao.DeclarativeBase = _Base
    sao.Session = _Base; sao.sessionmaker = lambda **k: MagicMock(); stubs["sqlalchemy.orm"] = sao
    sa = MagicMock(); sa.orm = sao; stubs["sqlalchemy"] = sa
    for name in ("fastapi", "fastapi.middleware.cors", "fastapi.responses", "fastapi.encoders", "httpx", "fitz", "docx", "docx.shared",
                 "firebase_admin", "alembic", "fastapi.middleware"):
        stubs[name] = MagicMock()
    sys.modules.update(stubs)
    sys.path.insert(0, str(ROOT))
    errors = []
    import importlib
    for p in FILES:
        rel = p.relative_to(ROOT)
        if rel.parts[0] != "app" or p.name == "__init__.py":
            continue
        mod = ".".join(rel.with_suffix("").parts)
        try:
            importlib.import_module(mod)
        except Exception as e:  # noqa: BLE001 - reporting tool
            errors.append(f"import {mod}: {type(e).__name__}: {e}")
    return errors


if __name__ == "__main__":
    problems = [m for p in FILES for m in unused_imports(p) + undefined_names(p)] + import_smoke()
    print("\n".join(problems) if problems else "static_check: no problems found")
    sys.exit(1 if problems else 0)
