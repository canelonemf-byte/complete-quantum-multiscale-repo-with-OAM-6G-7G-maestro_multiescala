"""Pruebas unitarias y end-to-end para caracterización cQED/OAM y orquestador automático ORQ-01."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.bots.auto_pipeline import run_automated_pipeline
from src.quantum_core.cqed_experimental import (
    cavity_transmission_spectrum,
    evaluate_cavity_qed_observables,
    inverse_purcell_spectral_shaping,
    photon_antibunching_check,
    validate_oam_crosstalk_and_ber,
)


class TestCQEDAndAutoPipeline(unittest.TestCase):
    def test_cqed_transmission_and_strong_coupling_observables(self) -> None:
        # En resonancia con g > (kappa, gamma), el emisor abre una antiresonancia profunda
        obs = evaluate_cavity_qed_observables(
            g=2.0e11,
            kappa=3.0e10,
            gamma_prime=8.0e9,
            gamma_pure_dephasing=1.0e9,
        )
        self.assertTrue(obs["strong_coupling"])
        self.assertGreater(float(obs["cooperativity"]), 100.0)
        self.assertAlmostEqual(float(obs["vacuum_rabi_splitting"]), 4.0e11)
        self.assertLess(float(obs["transmission_on_resonance"]), float(obs["transmission_at_rabi_peak"]))

        t_empty_res = cavity_transmission_spectrum(
            delta_c=0.0,
            delta_0=0.0,
            g=0.0,
            kappa=3.0e10,
            gamma_prime=1.0e10,
        )
        self.assertAlmostEqual(t_empty_res, 1.0)

    def test_antibunching_and_inverse_purcell_spectral_shaping(self) -> None:
        ab_ok = photon_antibunching_check(0.15)
        self.assertTrue(ab_ok["quantum_nonlinearity_confirmed"])
        ab_fail = photon_antibunching_check(0.95)
        self.assertFalse(ab_fail["quantum_nonlinearity_confirmed"])

        shaping = inverse_purcell_spectral_shaping(
            omega=1.0e9,
            omega_c=1.0e11,
            rho_0=1.0,
            alpha=2.0,
            epsilon_splitting=2.0e9,
        )
        self.assertLess(shaping["rho_engineered"], 1.0)
        self.assertGreater(shaping["suppression_db"], 20.0)

    def test_oam_crosstalk_and_ber_validation(self) -> None:
        ok = validate_oam_crosstalk_and_ber(
            crosstalk_matrix_db=[
                [0.0, -16.5, -19.0],
                [-16.2, 0.0, -15.4],
                [-19.1, -15.8, 0.0],
            ],
            ber=1.0e-4,
        )
        self.assertTrue(ok["compliant"])
        self.assertEqual(ok["failed_checks"], [])

        bad = validate_oam_crosstalk_and_ber(
            crosstalk_matrix_db=[
                [0.0, -10.5],
                [-10.5, 0.0],
            ],
            ber=5.0e-3,
        )
        self.assertFalse(bad["compliant"])
        self.assertEqual(len(bad["failed_checks"]), 2)

    def test_end_to_end_automated_multi_agent_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            report = run_automated_pipeline(output_dir=out_dir)
            self.assertEqual(report["overall_status"], "PASS")
            for agent_name in ("BOT-GITHUB-05", "QMETA-02", "CHEMBIO-03", "ALGMATH-04"):
                self.assertTrue(report["agents"][agent_name]["pass"], f"Fallo en {agent_name}")

            report_file = out_dir / "auto_pipeline_report.json"
            csv_file = out_dir / "sim_maestro_output.csv"
            self.assertTrue(report_file.exists())
            self.assertTrue(csv_file.exists())

            parsed = json.loads(report_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["overall_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
