import re
from pathlib import Path
from typing import Optional, Dict, Any, List

ECOSYSTEM_SIGNATURES: List[Dict[str, str]] = [
    {
        "ecosystem": "node",
        "name": "Node.js / TypeScript (NestJS, Express, Fastify)",
        "manifest": "package.json",
        "version_file": "package.json",
        "format": "json",
        "field": "version",
        "src_ext": ".ts",
        "src_dir": "src",
        "test_pattern": "tests/unit/{slug}.spec.ts",
    },
    {
        "ecosystem": "python",
        "name": "Python (FastAPI, Django, Flask)",
        "manifest": "pyproject.toml",
        "version_file": "pyproject.toml",
        "format": "toml",
        "field": "version",
        "src_ext": ".py",
        "src_dir": "src",
        "test_pattern": "tests/unit/test_{slug_snake}.py",
    },
    {
        "ecosystem": "python_legacy",
        "name": "Python (setup.py / setup.cfg)",
        "manifest": "setup.cfg",
        "version_file": "setup.cfg",
        "format": "cfg",
        "field": "version",
        "src_ext": ".py",
        "src_dir": "src",
        "test_pattern": "tests/unit/test_{slug_snake}.py",
    },
    {
        "ecosystem": "java_maven",
        "name": "Java / Spring Boot (Maven)",
        "manifest": "pom.xml",
        "version_file": "pom.xml",
        "format": "xml",
        "field": "version",
        "src_ext": ".java",
        "src_dir": "src/main/java",
        "test_pattern": "src/test/java/{slug_pascal}Test.java",
    },
    {
        "ecosystem": "kotlin_gradle",
        "name": "Kotlin / Spring / Ktor (Gradle Kotlin DSL)",
        "manifest": "build.gradle.kts",
        "version_file": "build.gradle.kts",
        "format": "gradle",
        "field": "version",
        "src_ext": ".kt",
        "src_dir": "src/main/kotlin",
        "test_pattern": "src/test/kotlin/{slug_pascal}Test.kt",
    },
    {
        "ecosystem": "java_gradle",
        "name": "Java / Kotlin (Gradle)",
        "manifest": "build.gradle",
        "version_file": "build.gradle",
        "format": "gradle",
        "field": "version",
        "src_ext": ".java",
        "src_dir": "src/main/java",
        "test_pattern": "src/test/java/{slug_pascal}Test.java",
    },
    {
        "ecosystem": "rust",
        "name": "Rust (Actix, Axum)",
        "manifest": "Cargo.toml",
        "version_file": "Cargo.toml",
        "format": "toml",
        "field": "version",
        "src_ext": ".rs",
        "src_dir": "src",
        "test_pattern": "tests/{slug_snake}_test.rs",
    },
    {
        "ecosystem": "go",
        "name": "Go (Gin, Echo, Fiber)",
        "manifest": "go.mod",
        "version_file": "VERSION",
        "format": "plain",
        "field": "version",
        "src_ext": ".go",
        "src_dir": "internal",
        "test_pattern": "internal/{slug_snake}_test.go",
    },
    {
        "ecosystem": "dotnet",
        "name": ".NET / ASP.NET Core",
        "manifest": "app.csproj",
        "version_file": "app.csproj",
        "format": "xml",
        "field": "Version",
        "src_ext": ".cs",
        "src_dir": "src",
        "test_pattern": "tests/{slug_pascal}Tests.cs",
    },
]

IGNORED_SCAFFOLD_ENTRIES = {
    ".git",
    ".spec",
    "docs",
    "graphify-out",
    ".gitignore",
    ".graphifyignore",
    ".githooks",
    ".agents",
    ".gemini",
    ".cursor",
    ".claude",
    ".windsurf",
    ".grok",
    "CLAUDE.md",
    ".windsurfrules",
}

_SCAN_SKIP_DIRS = {
    ".git",
    ".spec",
    "docs",
    "graphify-out",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
    "target",
    "bin",
    "obj",
    ".gradle",
    ".mvn",
    ".idea",
    ".vscode",
    ".agents",
    ".gemini",
    ".cursor",
    ".claude",
    ".windsurf",
    ".grok",
    ".githooks",
}

_SOURCE_EXTS = {".py", ".ts", ".js", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".cs"}
_DOMAIN_DIR_NAMES = {
    "modules",
    "controllers",
    "services",
    "repositories",
    "domain",
    "routes",
    "handlers",
    "entities",
    "use_cases",
    "use-cases",
    "routers",
    "api",
    "models",
    "schemas",
    "application",
    "infrastructure",
}
_BOILERPLATE_TEST_NAMES = {
    "test_main.py",
    "test_app.py",
    "app.controller.spec.ts",
    "app.e2e-spec.ts",
    "unittest1.cs",
    "demoapplicationtests.java",
    "applicationtests.java",
}


def get_ecosystem_signature(ecosystem_key: str) -> Dict[str, str]:
    """Retorna una copia de la firma para un ecosistema backend válido."""
    for sig in ECOSYSTEM_SIGNATURES:
        if sig["ecosystem"] == ecosystem_key:
            return dict(sig)
    valid = ", ".join(sig["ecosystem"] for sig in ECOSYSTEM_SIGNATURES)
    raise ValueError(f"Ecosistema desconocido '{ecosystem_key}'. Opciones válidas: {valid}")


def _is_test_file(low_name: str, rel_posix_low: str) -> bool:
    if rel_posix_low.startswith(("tests/", "test/", "__tests__/", "spec/")):
        return True
    if "/test/" in rel_posix_low or "/tests/" in rel_posix_low or "/__tests__/" in rel_posix_low:
        return True
    return bool(
        re.search(r"(^test_.*\.py$|_test\.(py|go|rs)$|\.(spec|test)\.[a-z]+$|tests?\.(java|kt|cs)$)", low_name)
    )


def _is_fresh_scaffold(project_root: Path) -> bool:
    """Determina si el proyecto corresponde a un scaffold inicial mínimo sin módulos de dominio."""
    source_files = 0
    boilerplate_tests = 0

    for item in project_root.rglob("*"):
        if any(part in _SCAN_SKIP_DIRS for part in item.parts) or not item.is_file():
            continue

        rel_path = item.relative_to(project_root)
        rel_parts = rel_path.parts
        rel_low = rel_path.as_posix().lower()
        low_name = item.name.lower()

        # Ignorar configuraciones en raíz
        if len(rel_parts) == 1 and (low_name == "setup.py" or ".config." in low_name):
            continue

        if _is_test_file(low_name, rel_low):
            if low_name in _BOILERPLATE_TEST_NAMES and boilerplate_tests == 0:
                boilerplate_tests += 1
                continue
            return False

        if item.suffix.lower() not in _SOURCE_EXTS:
            continue

        # Excluir paquetes __init__.py vacíos o puramente declarativos de 0 bytes
        if low_name == "__init__.py" and item.stat().st_size == 0:
            continue

        dir_parts_low = [p.lower() for p in rel_parts[:-1]]
        if any(seg in _DOMAIN_DIR_NAMES for seg in dir_parts_low):
            return False

        # Subcarpetas personalizadas no boilerplate dentro de src/, app/ o internal/ (ej. src/orders/orders.controller.ts)
        if (
            len(rel_parts) >= 3
            and rel_parts[0].lower() in ("src", "app", "internal")
            and rel_parts[1].lower() not in ("main", "test", "app", "core")
        ):
            return False

        source_files += 1
        if source_files > 2:
            return False

    return True


def detect_ecosystem(project_root: Path) -> Dict[str, Any]:
    """
    Detecta si el proyecto es Greenfield (vacío o scaffold inicial) o Brownfield (existente).
    Identifica el ecosistema, extensiones de código y archivo manifiesto de versión.
    """
    project_root = Path(project_root).resolve()

    existing_files = [
        f for f in project_root.iterdir() if f.name not in IGNORED_SCAFFOLD_ENTRIES
    ]
    if not existing_files:
        return {
            "mode": "greenfield",
            "project_state": "empty",
            "is_fresh_scaffold": False,
            "detected": None,
            "message": "Directorio vacío o nuevo proyecto. Modo Greenfield activado.",
        }

    for sig in ECOSYSTEM_SIGNATURES:
        if sig["ecosystem"] == "dotnet":
            continue
        manifest_path = project_root / sig["manifest"]
        if manifest_path.exists() and manifest_path.is_file():
            version_path = project_root / sig["version_file"]
            fresh = _is_fresh_scaffold(project_root)
            return {
                "mode": "brownfield",
                "project_state": "scaffold" if fresh else "brownfield",
                "is_fresh_scaffold": fresh,
                "detected": dict(sig),
                "manifest_path": manifest_path,
                "version_path": version_path,
                "message": f"Ecosistema detectado: {sig['name']} ({sig['manifest']})",
            }

    csproj_files = sorted(project_root.glob("*.csproj"))
    if csproj_files:
        csproj = csproj_files[0]
        fresh = _is_fresh_scaffold(project_root)
        dotnet_sig = get_ecosystem_signature("dotnet")
        dotnet_sig["manifest"] = csproj.name
        dotnet_sig["version_file"] = csproj.name
        return {
            "mode": "brownfield",
            "project_state": "scaffold" if fresh else "brownfield",
            "is_fresh_scaffold": fresh,
            "detected": dotnet_sig,
            "manifest_path": csproj,
            "version_path": csproj,
            "message": f"Ecosistema detectado: {dotnet_sig['name']} ({csproj.name})",
        }

    return {
        "mode": "brownfield",
        "project_state": "brownfield",
        "is_fresh_scaffold": False,
        "detected": None,
        "message": "Proyecto existente detectado (ecosistema personalizado).",
    }
