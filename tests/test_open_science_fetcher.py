"""Pruebas unitarias offline para open_science_fetcher.py (sin llamadas de red)."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from src.bots.open_science_fetcher import (
    CSV_COLUMNS,
    deduplicate_records,
    export_verified_csv,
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
        self.assertEqual(len(oa_records), 2)
        self.assertEqual(len(ax_records), 2)

        merged = deduplicate_records(oa_records + ax_records)
        self.assertEqual(len(merged), 3)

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
                self.assertEqual(len(rows), 2)

            issues = check_open_science_csv(out_csv)
            self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
