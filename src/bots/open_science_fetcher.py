"""Pipeline de consulta y trazabilidad de literatura científica abierta (OpenAlex CC0 y arXiv API).

Reglas de seguridad legal integradas:
- Solo almacena metadatos estructurados y URLs oficiales; nunca descarga ni copia textos completos.
- Marca `estado_verificacion = PENDIENTE_REVISION_LICENCIA` ante licencias vacías o ambiguas.
- Utiliza exclusivamente biblioteca estándar de Python (con soporte opcional automático para `certifi` en Windows).
"""

from __future__ import annotations

import csv
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_CSV = ROOT / "data" / "fuentes_abiertas_verificadas.csv"

CSV_COLUMNS = [
    "id_persistente",
    "fuente",
    "titulo",
    "autores",
    "anio",
    "licencia_detectada",
    "url_oficial",
    "estado_verificacion",
    "etiqueta_evidencia",
]

OPEN_LICENSES_EXACT_OR_PREFIX = (
    "cc0",
    "cc-by",
    "cc-by-sa",
    "cc-by-nc",
    "cc-by-nd",
    "cc-by-nc-sa",
    "cc-by-nc-nd",
    "public-domain",
    "mit",
    "apache-2.0",
    "bsd",
    "arxiv-nonexclusive-distrib",
)

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(value.split())


def _normalize_doi(raw_doi: str | None) -> str:
    if not raw_doi:
        return ""
    doi = raw_doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix) :]
    return doi.strip()


def _normalize_arxiv_id(raw_id: str | None) -> str:
    if not raw_id:
        return ""
    val = raw_id.strip()
    for prefix in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "arxiv:"):
        if val.lower().startswith(prefix):
            val = val[len(prefix) :]
    return val.strip()


def classify_license(raw_license: str | None) -> tuple[str, str, str]:
    """Evalúa la licencia detectada y aplica la regla de seguridad legal."""
    lic = _clean_text(raw_license).lower()
    if not lic or lic in {"unknown", "ambiguous", "none", "unspecified", "all-rights-reserved"}:
        return (
            lic if lic else "NO_ESPECIFICADA",
            "PENDIENTE_REVISION_LICENCIA",
            "NO_CONFIRMADO",
        )
    if any(lic == prefix or lic.startswith(prefix) or prefix in lic for prefix in OPEN_LICENSES_EXACT_OR_PREFIX):
        return (lic, "VERIFICADO_LICENCIA_ABIERTA", "HECHO")
    return (lic, "PENDIENTE_REVISION_LICENCIA", "NO_CONFIRMADO")


def _build_ssl_context() -> ssl.SSLContext:
    """Construye un contexto SSL usando `certifi` si está disponible en el entorno."""
    try:
        import certifi  # type: ignore[import-not-found]

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _http_get_text(
    url: str,
    user_agent: str,
    timeout_s: float = 15.0,
    max_retries: int = 3,
    backoff_s: float = 5.0,
) -> str:
    ctx = _build_ssl_context()
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": user_agent})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s, context=ctx) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 503} and attempt < max_retries:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait_s = float(retry_after) if retry_after and retry_after.isdigit() else backoff_s * (2 ** attempt)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"Error HTTP {exc.code} al consultar {url}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Error de red al consultar {url}: {exc.reason}") from exc
    raise RuntimeError(f"Se agotaron los reintentos al consultar {url}")


def parse_openalex_works(payload: dict[str, Any]) -> list[dict[str, str]]:
    """Convierte la respuesta JSON de OpenAlex en registros de metadatos normalizados."""
    records: list[dict[str, str]] = []
    for work in payload.get("results", []):
        doi_norm = _normalize_doi(work.get("doi"))
        openalex_id = _clean_text(work.get("id"))
        id_persistente = f"doi:{doi_norm}" if doi_norm else openalex_id

        primary_loc = work.get("primary_location") or {}
        raw_license = primary_loc.get("license")
        lic_clean, estado_verif, etiqueta = classify_license(raw_license)

        authors_list = [
            _clean_text((auth.get("author") or {}).get("display_name"))
            for auth in work.get("authorships", [])
        ]
        autores = "; ".join(a for a in authors_list if a)

        url_oficial = _clean_text(primary_loc.get("landing_page_url")) or (
            f"https://doi.org/{doi_norm}" if doi_norm else openalex_id
        )

        records.append(
            {
                "id_persistente": id_persistente,
                "fuente": "OpenAlex",
                "titulo": _clean_text(work.get("title")),
                "autores": autores,
                "anio": str(work.get("publication_year") or ""),
                "licencia_detectada": lic_clean,
                "url_oficial": url_oficial,
                "estado_verificacion": estado_verif,
                "etiqueta_evidencia": etiqueta,
            }
        )
    return records


def parse_arxiv_atom(xml_text: str) -> list[dict[str, str]]:
    """Convierte el feed Atom XML de arXiv en registros de metadatos normalizados."""
    root = ET.fromstring(xml_text)
    records: list[dict[str, str]] = []

    for entry in root.findall("atom:entry", ATOM_NS):
        raw_entry_id = _clean_text(entry.findtext("atom:id", default="", namespaces=ATOM_NS))
        arxiv_id = _normalize_arxiv_id(raw_entry_id)
        raw_doi = _clean_text(entry.findtext("arxiv:doi", default="", namespaces=ATOM_NS))
        doi_norm = _normalize_doi(raw_doi)

        id_persistente = f"doi:{doi_norm}" if doi_norm else f"arxiv:{arxiv_id}"

        authors = [
            _clean_text(a.findtext("atom:name", default="", namespaces=ATOM_NS))
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        published = _clean_text(entry.findtext("atom:published", default="", namespaces=ATOM_NS))
        anio = published[:4] if len(published) >= 4 else ""

        license_href = ""
        for link in entry.findall("atom:link", ATOM_NS):
            if link.attrib.get("rel") == "license":
                license_href = link.attrib.get("href", "")
                break

        lic_clean, estado_verif, etiqueta = classify_license(license_href)
        url_oficial = raw_entry_id or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else "")

        records.append(
            {
                "id_persistente": id_persistente,
                "fuente": "arXiv",
                "titulo": _clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS)),
                "autores": "; ".join(a for a in authors if a),
                "anio": anio,
                "licencia_detectada": lic_clean,
                "url_oficial": url_oficial,
                "estado_verificacion": estado_verif,
                "etiqueta_evidencia": etiqueta,
            }
        )
    return records


def build_openalex_url(
    query: str,
    per_page: int = 10,
    mailto: str | None = None,
    is_oa: bool = True,
) -> str:
    """Construye la URL de consulta de OpenAlex priorizando acceso abierto (`is_oa:true`)."""
    params: dict[str, str | int] = {"search": query, "per-page": per_page}
    if is_oa:
        params["filter"] = "is_oa:true"
    if mailto:
        params["mailto"] = mailto
    return f"https://api.openalex.org/works?{urllib.parse.urlencode(params)}"


def fetch_openalex(
    query: str,
    per_page: int = 10,
    mailto: str | None = None,
    is_oa: bool = True,
    rate_limit_s: float = 0.25,
    timeout_s: float = 15.0,
) -> list[dict[str, str]]:
    """Consulta metadatos en OpenAlex API (CC0) respetando límite de tasa."""
    url = build_openalex_url(query=query, per_page=per_page, mailto=mailto, is_oa=is_oa)
    raw_json = _http_get_text(url, user_agent="proyecto-cuantico-multiescala/0.1", timeout_s=timeout_s)
    time.sleep(rate_limit_s)
    return parse_openalex_works(json.loads(raw_json))


def fetch_arxiv(
    query: str,
    max_results: int = 10,
    rate_limit_s: float = 3.0,
    timeout_s: float = 15.0,
) -> list[dict[str, str]]:
    """Consulta metadatos en arXiv API respetando el intervalo recomendado (3 s)."""
    params = {"search_query": f"all:{query}", "start": 0, "max_results": max_results}
    url = f"https://export.arxiv.org/api/query?{urllib.parse.urlencode(params)}"
    raw_xml = _http_get_text(url, user_agent="proyecto-cuantico-multiescala/0.1", timeout_s=timeout_s)
    time.sleep(rate_limit_s)
    return parse_arxiv_atom(raw_xml)


def _dedup_key(record: dict[str, str]) -> str:
    pid = record.get("id_persistente", "").strip().lower()
    if pid:
        return pid
    return f"title:{_clean_text(record.get('titulo', '')).lower()}"


def deduplicate_records(records: list[dict[str, str]]) -> list[dict[str, str]]:
    """Deduplica por DOI o arXiv ID, priorizando registros con licencia verificada."""
    unique: dict[str, dict[str, str]] = {}
    for rec in records:
        key = _dedup_key(rec)
        if key not in unique:
            unique[key] = rec
            continue
        existing = unique[key]
        if (
            existing.get("estado_verificacion") == "PENDIENTE_REVISION_LICENCIA"
            and rec.get("estado_verificacion") == "VERIFICADO_LICENCIA_ABIERTA"
        ):
            unique[key] = rec
    return list(unique.values())


def filter_verified_records(
    records: list[dict[str, str]],
    exclude_restricted_cc: bool = False,
) -> list[dict[str, str]]:
    """Filtra únicamente registros con `VERIFICADO_LICENCIA_ABIERTA`.

    Si `exclude_restricted_cc=True`, excluye también variantes CC con `-nc` o `-nd`.
    """
    verified: list[dict[str, str]] = []
    for rec in records:
        if rec.get("estado_verificacion") != "VERIFICADO_LICENCIA_ABIERTA":
            continue
        lic = rec.get("licencia_detectada", "").lower()
        if exclude_restricted_cc and ("-nc" in lic or "-nd" in lic):
            continue
        verified.append(rec)
    return verified


def export_verified_csv(records: list[dict[str, str]], output_path: Path = DEFAULT_OUTPUT_CSV) -> Path:
    """Exporta metadatos deduplicados a CSV con las columnas obligatorias."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for rec in records:
            writer.writerow({col: rec.get(col, "") for col in CSV_COLUMNS})
    return output_path


def run_pipeline(
    keywords: list[str],
    per_source_limit: int = 5,
    mailto: str | None = None,
    is_oa: bool = True,
    include_arxiv: bool = True,
    output_csv: Path = DEFAULT_OUTPUT_CSV,
) -> list[dict[str, str]]:
    """Ejecuta consultas combinadas en OpenAlex y arXiv, deduplica y exporta CSV."""
    collected: list[dict[str, str]] = []
    for kw in keywords:
        collected.extend(fetch_openalex(kw, per_page=per_source_limit, mailto=mailto, is_oa=is_oa))
        if include_arxiv:
            try:
                collected.extend(fetch_arxiv(kw, max_results=per_source_limit))
            except RuntimeError as exc:
                print(f"[AVISO] arXiv omitido para '{kw}': {exc}")
    deduped = deduplicate_records(collected)
    export_verified_csv(deduped, output_csv)
    return deduped


if __name__ == "__main__":
    default_keywords = [
        "metamaterials quantum photonics",
        "orbital angular momentum 6G metasurface",
        "zero noise extrapolation variational quantum",
        "reaction diffusion biosensing",
    ]
    results = run_pipeline(default_keywords, per_source_limit=5, is_oa=True)
    verified = filter_verified_records(results)
    print(
        f"Registros exportados (deduplicados): {len(results)} "
        f"| Verificados abiertos: {len(verified)} -> {DEFAULT_OUTPUT_CSV}"
    )
