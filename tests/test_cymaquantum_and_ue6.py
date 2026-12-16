"""Pruebas unitarias para el modelo CymaQuantum Resonator y validador de fidelidad UE6 (> 99.9 %)."""

from __future__ import annotations

import unittest

from src.chem_bio_meta.ue6_fidelity_validator import validate_point_cloud_fidelity
from src.quantum_core.cymaquantum_resonator import (
    DIATONIC_RATIOS,
    diatonic_notch_transmission,
    fractal_cavity_effective_kappa,
    inverse_purcell_suppression,
    sweep_fractal_decoherence,
)


class TestCymaQuantumAndUE6(unittest.TestCase):
    def test_diatonic_notch_attenuation_and_passband(self) -> None:
        f0 = 1.0e9  # 1 GHz simbolico para prueba
        for ratio_name, (p, q) in DIATONIC_RATIOS.items():
            f_notch = f0 * (p / q)
            t_notch = diatonic_notch_transmission(f_notch, f0_hz=f0, q_notch=30.0)
            self.assertLess(t_notch, 1e-6, f"Debe atenuar en ratio {ratio_name}")

        # Frecuencia fuera de los armónicos diatónicos (ej. 1.5 * f0)
        t_pass = diatonic_notch_transmission(1.5 * f0, f0_hz=f0, q_notch=30.0)
        self.assertGreater(t_pass, 0.95)

        with self.assertRaises(ValueError):
            diatonic_notch_transmission(-1.0, f0_hz=f0)

    def test_fractal_sweep_crosses_into_strong_coupling_and_suppresses_decoherence(self) -> None:
        # Orden 0: kappa_base > g (sin acoplamiento fuerte); al subir el orden fractal, kappa_eff < g
        traj = sweep_fractal_decoherence(
            g=1.0e11,
            kappa_base=2.0e11,
            gamma_intrinsic=1.0e10,
            max_fractal_order=5,
            confinement_gain=0.60,
        )
        self.assertEqual(len(traj), 6)
        self.assertFalse(traj[0]["strong_coupling"])
        self.assertTrue(traj[-1]["strong_coupling"])

        kappas = [float(step["kappa_eff"]) for step in traj]
        suppressions = [float(step["decoherence_suppression_db"]) for step in traj]
        self.assertEqual(kappas, sorted(kappas, reverse=True))
        self.assertEqual(suppressions, sorted(suppressions))
        self.assertGreater(suppressions[-1], suppressions[0])

        with self.assertRaises(ValueError):
            fractal_cavity_effective_kappa(1e10, fractal_order=-1)
        with self.assertRaises(ValueError):
            inverse_purcell_suppression(0.0, 1e10, 1e9)

    def test_ue6_point_cloud_fidelity_threshold(self) -> None:
        # 1001 puntos simulados vs fabricados dentro de tolerancia (100% > 99.9%)
        ue6 = [(i * 1e-6, 0.0, 0.0) for i in range(1001)]
        fab_ok = [(i * 1e-6, 5e-9, 0.0) for i in range(1001)]
        res_ok = validate_point_cloud_fidelity(ue6, fab_ok, tolerance_m=1e-8)
        self.assertTrue(res_ok["compliant"])
        self.assertGreater(float(res_ok["fidelity_pct"]), 99.9)
        self.assertEqual(res_ok["evidence_tag"], "MODELO/SIMULACION")

        # 1 punto fuera de 1000 => 99.900% exacto (no supera estrictamente > 99.9%)
        ue6_1000 = [(i * 1e-6, 0.0, 0.0) for i in range(1000)]
        fab_border = [(i * 1e-6, 5e-9, 0.0) for i in range(999)] + [(999 * 1e-6, 5e-7, 0.0)]
        res_fail = validate_point_cloud_fidelity(ue6_1000, fab_border, tolerance_m=1e-8)
        self.assertFalse(res_fail["compliant"])
        self.assertEqual(res_fail["points_within_tolerance"], 999)

        with self.assertRaises(ValueError):
            validate_point_cloud_fidelity([], fab_ok, tolerance_m=1e-8)
        with self.assertRaises(ValueError):
            validate_point_cloud_fidelity(ue6_1000, fab_ok, tolerance_m=0.0)


if __name__ == "__main__":
    unittest.main()
