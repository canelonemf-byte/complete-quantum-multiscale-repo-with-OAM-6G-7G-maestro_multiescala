"""Pruebas unitarias offline para open_science_fetcher.py (sin llamadas de red)."""

from __future__ import annotations

import csv
import io
import tempfile
import unittest
import urllib.error
from unittest.mock import patch
from pathlib import Path

from src.bots.open_science_fetcher import (
    CSV_COLUMNS,
    _http_get_text,
    build_openalex_url,
    deduplicate_records,
    export_verified_csv,
    filter_verified_records,
    parse_arxiv_atom,
    parse_openalex_works,
)
from src.bots.repo_auditor import check_open_science_csv

MOCK_OPENALEX_PAYLOAD = {
    "results": [
        {
            "id": "W1",
            "doi": "10.1000/qmeta.2026.01",
            "title": "Fractal Photonic Cavities for Quantum Sensing",
            "publication_year": 2026,
            "primary_location": {
                "license": "cc-by",
                "landing_page_url": "doi:10.1000/qmeta.2026.01",
            },
            "authorships": [
                {"author": {"display_name": "A. Researcher"}},
                {"author": {"display_name": "B. Scientist"}},
            ],
        },
        {
            "id": "W2",
            "doi": "10.1000/ambiguous.2025",
            "title": "Restricted Access Biosensor Study",
            "publication_year": 2025,
            "primary_location": {
                "license": None,
                "landing_page_url": "doi:10.1000/ambiguous.2025",
            },
            "authorships": [{"author": {"display_name": "C. Author"}}],
        },
        {
            "id": "W3",
            "doi": "10.1000/ncnd.2025",
            "title": "Non-Commercial OAM Metasurface Study",
            "publication_year": 2025,
            "primary_location": {
                "license": "cc-by-nc-nd",
                "landing_page_url": "doi:10.1000/ncnd.2025",
            },
            "authorships": [{"author": {"display_name": "E. Engineer"}}],
        },
    ]
}

MOCK_ARXIV_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>arxiv:2601.00001v1</id>
    <published>2026-01-15T00:00:00Z</published>
    <title>Fractal Photonic Cavities for Quantum Sensing</title>
    <author><name>A. Researcher</name></author>
    <arxiv:doi>10.1000/qmeta.2026.01</arxiv:doi>
  </entry>
  <entry>
    <id>arxiv:2602.00002v1</id>
    <published>2026-02-10T00:00:00Z</published>
    <title>Auxetic Vitrimer Kinetics in Logarithmic Scale</title>
    <author><name>D. Chemist</name></author>
    <link rel="license" href="cc-by-4.0" />
  </entry>
</feed>
"""


class TestOpenScienceFetcher(unittest.TestCase):
    def test_parse_dedup_and_license_rules(self) -> None:
        oa_records = parse_openalex_works(MOCK_OPENALEX_PAYLOAD)
        ax_records = parse_arxiv_atom(MOCK_ARXIV_ATOM)
        self.assertEqual(len(oa_records), 3)
        self.assertEqual(len(ax_records), 2)

        merged = deduplicate_records(oa_records + ax_records)
        self.assertEqual(len(merged), 4)

        by_id = {r["id_persistente"]: r for r in merged}
        self.assertEqual(
            by_id["doi:10.1000/qmeta.2026.01"]["estado_verificacion"],
            "VERIFICADO_LICENCIA_ABIERTA",
        )
        self.assertEqual(
            by_id["doi:10.1000/ambiguous.2025"]["estado_verificacion"],
            "PENDIENTE_REVISION_LICENCIA",
        )
        self.assertEqual(
            by_id["doi:10.1000/ambiguous.2025"]["etiqueta_evidencia"],
            "NO_CONFIRMADO",
        )
        self.assertEqual(
            by_id["arxiv:2602.00002v1"]["estado_verificacion"],
            "VERIFICADO_LICENCIA_ABIERTA",
        )

    def test_build_openalex_url_oa_filter_and_filter_verified(self) -> None:
        url_oa = build_openalex_url("6G OAM metasurface", per_page=5, is_oa=True)
        self.assertIn("filter=is_oa%3Atrue", url_oa)
        url_all = build_openalex_url("6G OAM metasurface", per_page=5, is_oa=False)
        self.assertNotIn("is_oa", url_all)

        oa_records = parse_openalex_works(MOCK_OPENALEX_PAYLOAD)
        verified_all = filter_verified_records(oa_records, exclude_restricted_cc=False)
        self.assertEqual(len(verified_all), 2)
        verified_permissive = filter_verified_records(oa_records, exclude_restricted_cc=True)
        self.assertEqual(len(verified_permissive), 1)
        self.assertEqual(verified_permissive[0]["id_persistente"], "doi:10.1000/qmeta.2026.01")

    def test_export_csv_and_auditor_check(self) -> None:
        records = deduplicate_records(parse_openalex_works(MOCK_OPENALEX_PAYLOAD))
        with tempfile.TemporaryDirectory() as tmpdir:
            out_csv = Path(tmpdir) / "fuentes_abiertas_verificadas.csv"
            export_verified_csv(records, out_csv)
            self.assertTrue(out_csv.exists())
            with out_csv.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                self.assertEqual(reader.fieldnames, CSV_COLUMNS)
                rows = list(reader)
                self.assertEqual(len(rows), 3)

            issues = check_open_science_csv(out_csv)
            self.assertEqual(issues, [])


    def test_http_get_text_retries_on_429(self) -> None:
        class _DummyResp:
            def __init__(self, body: bytes) -> None:
                self._body = body

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_DummyResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        err_429 = urllib.error.HTTPError(
            url="https://export.arxiv.org/api/query",
            code=429,
            msg="Too Many Requests",
            hdrs={"Retry-After": "1"},  # type: ignore[arg-type]
            fp=io.BytesIO(b""),
        )
        with patch("urllib.request.urlopen", side_effect=[err_429, _DummyResp(b"OK_BODY")]), patch("time.sleep") as m_sleep:
            out = _http_get_text("https://export.arxiv.org/api/query", user_agent="test/0.1", max_retries=2, backoff_s=1.0)
        self.assertEqual(out, "OK_BODY")
        m_sleep.assert_called_once_with(1.0)

if __name__ == "__main__":
    unittest.main()
