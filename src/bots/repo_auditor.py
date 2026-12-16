"""Auditor pre-commit para BOT-GITHUB-05 y SUB-ORQ-AUDIT."""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_SUFFIXES = {".tmp", ".temp", ".bak", ".swp", ".swo", ".log", ".orig", ".pem", ".key"}
FORBIDDEN_NAMES = {".env", "Thumbs.db", ".DS_Store"}
IGNORE_DIRS = {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
VALID_EVIDENCE_TAGS = ("HECHO", "MODELO", "HIPOTESIS", "NO_CONFIRMADO")
VALID_OPEN_SCIENCE_STATES = ("VERIFICADO_LICENCIA_ABIERTA", "PENDIENTE_REVISION_LICENCIA")
FORBIDDEN_FULLTEXT_COLS = {"full_text", "texto_completo", "pdf_bytes", "body_text"}


def iter_repo_files(base: Path) -> list[Path]:
    files: list[Path] = []
    for path in base.rglob("*"):
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.is_file():
            files.append(path)
    return sorted(files)


def check_forbidden_files(files: list[Path]) -> list[str]:
    issues: list[str] = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        is_forbidden_env = path.name.startswith(".env.") and path.name != ".env.example"
        if path.name in FORBIDDEN_NAMES or is_forbidden_env or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            issues.append(f"[LIMPIEZA_REPO] Archivo prohibido detectado: {rel}")
    return issues


def check_exact_duplicates(files: list[Path]) -> list[str]:
    seen_hashes: dict[str, str] = {}
    issues: list[str] = []
    for path in files:
        if path.stat().st_size == 0:
            continue
        rel = path.relative_to(ROOT).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_hashes:
            issues.append(f"[LIMPIEZA_REPO] Duplicado exacto: {rel} == {seen_hashes[digest]}")
        else:
            seen_hashes[digest] = rel
    return issues


def check_parameters_csv(csv_path: Path) -> list[str]:
    issues: list[str] = []
    if not csv_path.exists():
        return ["[UNIDADES_SI] Falta data/parametros_simbolicos.csv"]

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))

    if len(rows) < 2:
        return ["[UNIDADES_SI] data/parametros_simbolicos.csv sin filas de parametros"]

    seen_vars: set[str] = set()
    for idx, cols in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in cols):
            continue
        if len(cols) < 6:
            issues.append(f"[UNIDADES_SI] Fila incompleta en parametros_simbolicos.csv:{idx}")
            continue
        var_name, _, unit, evidence, val, _ = [c.strip() for c in cols[:6]]
        if var_name in seen_vars:
            issues.append(f"[LIMPIEZA_REPO] Variable duplicada '{var_name}' en parametros_simbolicos.csv:{idx}")
        seen_vars.add(var_name)
        if not unit:
            issues.append(f"[UNIDADES_SI] Variable '{var_name}' sin unidad SI/adim (linea {idx})")
        if evidence not in VALID_EVIDENCE_TAGS:
            issues.append(f"[EVIDENCIA] Etiqueta invalida '{evidence}' en '{var_name}' (linea {idx})")
        if val == "NO_CONFIRMADO" and evidence != "NO_CONFIRMADO":
            issues.append(f"[EVIDENCIA] '{var_name}' tiene valor NO_CONFIRMADO pero etiqueta '{evidence}'")
    return issues


def check_open_science_csv(csv_path: Path) -> list[str]:
    """Valida data/fuentes_abiertas_verificadas.csv si existe (sin texto completo y con estado)."""
    if not csv_path.exists():
        return []
    issues: list[str] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return ["[EVIDENCIA] data/fuentes_abiertas_verificadas.csv sin cabecera"]
        forbidden_cols = FORBIDDEN_FULLTEXT_COLS.intersection(set(reader.fieldnames))
        if forbidden_cols:
            issues.append(
                f"[LIMPIEZA_REPO] Columnas de texto completo prohibidas en fuentes_abiertas_verificadas.csv: {sorted(forbidden_cols)}"
            )
        for idx, row in enumerate(reader, start=2):
            estado = (row.get("estado_verificacion") or "").strip()
            etiqueta = (row.get("etiqueta_evidencia") or "").strip()
            if estado not in VALID_OPEN_SCIENCE_STATES:
                issues.append(
                    f"[EVIDENCIA] estado_verificacion invalido '{estado}' en fuentes_abiertas_verificadas.csv:{idx}"
                )
            if etiqueta not in VALID_EVIDENCE_TAGS:
                issues.append(
                    f"[EVIDENCIA] etiqueta_evidencia invalida '{etiqueta}' en fuentes_abiertas_verificadas.csv:{idx}"
                )
    return issues


def check_markdown_tags(md_files: list[Path]) -> list[str]:
    issues: list[str] = []
    tag_pattern = re.compile(r"\[(HECHO|MODELO|HIPÓTESIS|HIPOTESIS|NO_CONFIRMADO(?::[^\]]+)?)\]")
    for path in md_files:
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel.startswith("docs/") and not tag_pattern.search(text):
            issues.append(f"[EVIDENCIA] Documento sin etiquetas de evidencia reconocidas: {rel}")
    return issues


def run_audit() -> tuple[str, list[str]]:
    files = iter_repo_files(ROOT)
    issues: list[str] = []
    issues.extend(check_forbidden_files(files))
    issues.extend(check_exact_duplicates(files))
    issues.extend(check_parameters_csv(ROOT / "data" / "parametros_simbolicos.csv"))
    issues.extend(check_open_science_csv(ROOT / "data" / "fuentes_abiertas_verificadas.csv"))
    issues.extend(check_markdown_tags([f for f in files if f.suffix.lower() == ".md"]))
    verdict = "PASS" if not issues else "BLOCK"
    return verdict, issues


if __name__ == "__main__":
    verdict, findings = run_audit()
    print(f"VEREDICTO_PRECOMMIT: {verdict}")
    for item in findings:
        print(f" - {item}")
    raise SystemExit(0 if verdict == "PASS" else 1)
