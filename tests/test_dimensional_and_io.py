"""Pruebas de estructura, auditoría pre-commit, modelos físicos, ZNE y métricas OAM 6G/7G."""

from __future__ import annotations

import os
import unittest

from src.algorithms.hybrid_optimizer import run_hybrid_loop
from src.bots.repo_auditor import ROOT, run_audit
from src.chem_bio_meta.coupled_models import (
    B_AUREA_RAD_INV,
    GA_MELTING_K,
    aurea_spiral_radius,
    biosensor_log_signal,
    complex_permittivity_drude_lorentz,
    reaction_diffusion_1d_step,
)
from src.quantum_core.ansatz_hamiltonian import (
    get_quantum_runtime_config,
    simulate_expectation_ideal_vs_noisy_zne,
    validate_oam_6g_7g_metrics,
)


class TestDimensionalAndIO(unittest.TestCase):
    def test_required_root_files_exist(self) -> None:
        expected = [
            ROOT / "README.md",
            ROOT / ".gitignore",
            ROOT / ".env.example",
            ROOT / "LICENSE",
            ROOT / "CITATION.cff",
            ROOT / "pyproject.toml",
            ROOT / ".github" / "workflows" / "ci.yml",
            ROOT / "docs" / "documento_tecnico_base.md",
            ROOT / "docs" / "arquitectura_agentes.md",
            ROOT / "docs" / "auditoria_precommit.md",
            ROOT / "data" / "parametros_simbolicos.csv",
            ROOT / "src" / "bots" / "repo_auditor.py",
        ]
        missing = [p.relative_to(ROOT).as_posix() for p in expected if not p.exists()]
        self.assertEqual(missing, [], f"Faltan archivos esenciales: {missing}")

    def test_precommit_audit_passes(self) -> None:
        verdict, issues = run_audit()
        self.assertEqual(verdict, "PASS", f"Auditoria bloqueada: {issues}")

    def test_physical_and_zne_models(self) -> None:
        self.assertAlmostEqual(GA_MELTING_K, 302.91, places=2)
        self.assertGreater(aurea_spiral_radius(1e-6, 1.0), 1e-6)
        self.assertAlmostEqual(B_AUREA_RAD_INV, 0.30634896, places=5)

        eps = complex_permittivity_drude_lorentz(omega=2e14, omega_0=1e14, omega_p=5e13, gamma_d=1e12)
        self.assertIsInstance(eps, complex)
        self.assertGreater(eps.imag, 0.0)

        s_log = biosensor_log_signal(c_a=1e-3, c_ref=1e-4, epsilon_ruido=1e-6, kappa_gain=1.0)
        self.assertGreater(s_log, 0.0)

        nxt = reaction_diffusion_1d_step((1.0, 0.5, 0.0), d_eff=1e-9, reaction_rate=0.0, dx=1e-4, dt=1e-3)
        self.assertEqual(len(nxt), 3)

        zne_res = simulate_expectation_ideal_vs_noisy_zne(theta_angle=0.5, noise_rate=0.01, depth=2)
        self.assertGreater(float(zne_res["noisy_zne_mitigated"]), float(zne_res["noisy_raw_scale1"]))

    def test_oam_6g_7g_checklist_validation(self) -> None:
        ok_res = validate_oam_6g_7g_metrics(
            f_oam=0.97,
            n_orthogonal_states=16,
            phase_interferometry_verified=True,
            g=2.0e11,
            kappa=5.0e10,
            gamma=1.0e10,
        )
        self.assertTrue(ok_res["compliant"])
        self.assertEqual(ok_res["failed_checks"], [])

        fail_res = validate_oam_6g_7g_metrics(
            f_oam=0.92,
            n_orthogonal_states=8,
            phase_interferometry_verified=False,
            g=1.0e10,
            kappa=5.0e10,
            gamma=1.0e10,
        )
        self.assertFalse(fail_res["compliant"])
        self.assertEqual(len(fail_res["failed_checks"]), 4)

    def test_runtime_strict_mode_blocks_unconfirmed_hardware(self) -> None:
        prev_mode = os.environ.get("QUANTUM_BACKEND_MODE")
        prev_target = os.environ.get("QUANTUM_TARGET_BACKEND")
        prev_strict = os.environ.get("AUDIT_STRICT_MODE")
        try:
            os.environ["QUANTUM_BACKEND_MODE"] = "hardware"
            os.environ["QUANTUM_TARGET_BACKEND"] = "NO_CONFIRMADO"
            os.environ["AUDIT_STRICT_MODE"] = "true"
            with self.assertRaises(RuntimeError):
                get_quantum_runtime_config()
        finally:
            for k, v in (
                ("QUANTUM_BACKEND_MODE", prev_mode),
                ("QUANTUM_TARGET_BACKEND", prev_target),
                ("AUDIT_STRICT_MODE", prev_strict),
            ):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_hybrid_optimizer(self) -> None:
        demo_theta = {
            "g": 2.0e11,
            "kappa": 5.0e10,
            "gamma": 1.0e10,
            "F_OAM": 0.90,
            "nu": -0.42,
            "P_cons": 1.0e-3,
            "P_disp": 2.0e-3,
            "theta_ansatz": 0.5,
            "noise_rate": 0.01,
            "depth": 2,
        }
        out = run_hybrid_loop(demo_theta, max_iter=15)
        self.assertIn("J", out)
        self.assertEqual(len(out["history"]), 16)


if __name__ == "__main__":
    unittest.main()
