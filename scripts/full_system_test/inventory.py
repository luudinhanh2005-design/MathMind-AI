"""Static inventory for MathMind-AI full-system test.

Produces reports/full_system_test/data/api_inventory.json and inventory_summary.md.
Read-only: imports the app (no server start), inspects routes/models/frontend sources.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import app.models  # noqa: F401,E402
from app.db.database import Base  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402

OUT = ROOT / "reports" / "full_system_test" / "data"
OUT.mkdir(parents=True, exist_ok=True)


def _dependency_names(dependant) -> list[str]:
    names: list[str] = []

    def walk(dep) -> None:
        call = getattr(dep, "call", None)
        if call is not None:
            name = getattr(call, "__name__", str(call))
            if name not in names:
                names.append(name)
        for child in getattr(dep, "dependencies", []) or []:
            walk(child)

    walk(dependant)
    return names


routes = []
for route in fastapi_app.routes:
    methods = sorted(getattr(route, "methods", []) or [])
    if not methods or not getattr(route, "path", ""):
        continue
    endpoint = getattr(route, "endpoint", None)
    routes.append(
        {
            "path": route.path,
            "methods": methods,
            "name": getattr(route, "name", ""),
            "module": getattr(endpoint, "__module__", ""),
            "endpoint": getattr(endpoint, "__name__", ""),
            "dependencies": _dependency_names(getattr(route, "dependant", None))
            if getattr(route, "dependant", None)
            else [],
        }
    )
routes.sort(key=lambda item: (item["path"], item["methods"]))

tables = {}
for name, table in sorted(Base.metadata.tables.items()):
    tables[name] = {
        "columns": [
            {
                "name": col.name,
                "type": str(col.type),
                "nullable": bool(col.nullable),
                "primary_key": bool(col.primary_key),
                "unique": bool(col.unique),
                "foreign_keys": [str(fk.target_fullname) for fk in col.foreign_keys],
            }
            for col in table.columns
        ],
        "indexes": [
            {"name": idx.name, "columns": [c.name for c in idx.columns], "unique": bool(idx.unique)}
            for idx in table.indexes
        ],
        "foreign_keys": [
            {"columns": [fk.parent.name], "target": fk.target_fullname}
            for fk in table.foreign_keys
        ],
    }

# Frontend routes from App.tsx (static parse)
app_tsx = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
frontend_routes = re.findall(r'<Route\s+path="([^"]+)"', app_tsx)

# Frontend API calls
api_pattern = re.compile(r'["\'`](/api/[^"\'`$\s]+)["\'`]')
frontend_calls: dict[str, set[str]] = {}
for path in (ROOT / "frontend" / "src").rglob("*"):
    if path.suffix not in {".ts", ".tsx"}:
        continue
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        continue
    for match in api_pattern.finditer(text):
        value = match.group(1)
        frontend_calls.setdefault(value, set()).add(str(path.relative_to(ROOT)))

# Test references
test_refs: dict[str, set[str]] = {}
for path in (ROOT / "tests").glob("test_*.py"):
    text = path.read_text(encoding="utf-8", errors="replace")
    for match in api_pattern.finditer(text):
        test_refs.setdefault(match.group(1), set()).add(path.name)
    # also f-string-ish literal prefixes with params
    for match in re.finditer(r'["\'](/api/[a-z0-9_\-/{}]+)', text):
        test_refs.setdefault(match.group(1), set()).add(path.name)

normalized_tests = set()
for ref in test_refs:
    normalized_tests.add(re.sub(r"\{[^}]+\}", "{id}", ref).rstrip("/"))

payload = {
    "route_count": len(routes),
    "routes": routes,
    "table_count": len(tables),
    "tables": tables,
    "frontend_routes": sorted(set(frontend_routes)),
    "frontend_api_calls": {k: sorted(v) for k, v in sorted(frontend_calls.items())},
    "test_api_refs": {k: sorted(v) for k, v in sorted(test_refs.items())},
}
(OUT / "api_inventory.json").write_text(
    json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
)

# Coverage guess: an endpoint is "referenced" if any test ref path prefix matches
def covered(path: str) -> bool:
    simple = re.sub(r"\{[^}]+\}", "", path).rstrip("/")
    for ref in test_refs:
        ref_simple = re.sub(r"\{[^}]+\}", "", ref).rstrip("/")
        if ref_simple == simple or ref_simple.startswith(simple + "/") or simple.startswith(ref_simple + "/"):
            return True
    return False


lines = [
    "# Inventory (static)",
    "",
    f"- FastAPI routes: **{len(routes)}**",
    f"- DB tables: **{len(tables)}**",
    f"- Frontend routes: **{len(set(frontend_routes))}**",
    f"- Distinct frontend API paths: **{len(frontend_calls)}**",
    "",
    "## API endpoints",
    "",
    "| Method | Path | Module | Dependencies | Referenced in tests |",
    "|---|---|---|---|---|",
]
for route in routes:
    lines.append(
        "| {methods} | `{path}` | {module} | {deps} | {cov} |".format(
            methods=",".join(route["methods"]),
            path=route["path"],
            module=route["module"].replace("app.api.", ""),
            deps=", ".join(route["dependencies"]) or "-",
            cov="yes" if covered(route["path"]) else "no",
        )
    )
lines += ["", "## Frontend routes", ""]
for item in sorted(set(frontend_routes)):
    lines.append(f"- `{item}`")
lines += ["", "## DB tables", ""]
for name, meta in tables.items():
    lines.append(f"- `{name}`: {len(meta['columns'])} columns, {len(meta['foreign_keys'])} FKs")

(OUT / "inventory_summary.md").write_text("\n".join(lines), encoding="utf-8")
print(f"routes={len(routes)} tables={len(tables)} frontend_routes={len(set(frontend_routes))}")
