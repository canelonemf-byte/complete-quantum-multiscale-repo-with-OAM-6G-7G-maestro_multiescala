"""Pruebas unitarias y de integración para maestro_multiescala (SI, evidencia, log_reg, CSV y reacción-difusión)."""

from __future__ import annotations

import csv
import math
import tempfile
import unittest
from pathlib import Path

from src.algorithms.maestro_multiescala import (
    LoopConfig,
    ParameterSpec,
    log_regularization,
    maestro_multiescala,
    validate_parameters,
)


def _quadratic_coupled_model(targets: list[float]):
    """Modelo acoplado de prueba: devuelve (loss_obs, cons_residual, grad_theta)."""

    def _eval(theta: list[float]) -> tuple[float, float, list[float]]:
        diff_sum = sum(theta) - sum(targets)
        loss_obs = 0.5 * sum((a - b) ** 2 for a, b in zip(theta, targets))
        cons_res = abs(diff_sum) * 1e-3
        grad_theta = [(a - b) + 1e-3 * diff_sum for a, b in zip(theta, targets)]
        return loss_obs, cons_res, grad_theta

    return _eval


def _dummy_model(theta: list[float]) -> tuple[float, float, list[float]]:
    loss = 0.5 * sum((a - 0.5) ** 2 for a in theta)
    cons_res = abs(sum(theta) - 1.0) * 1e-3
    grad = [(a - 0.5) + 1e-3 for a in theta]
    return loss, cons_res, grad


def _simulate_reaction_diffusion_1d(
    k_rate: float,
    diffusivity: float = 1e-9,
    n_cells: int = 8,
    dx: float = 1e-4,
    dt: float = 1e-3,
    n_steps: int = 20,
) -> list[float]:
    """Discretización 1D de dc/dt = D * d^2c/dx^2 - k * c (SI: m, s, mol*m^-3)."""
    c = [1.0 if i < n_cells // 2 else 0.2 for i in range(n_cells)]
    r_diff = diffusivity * dt / (dx * dx)
    if r_diff > 0.45:
        raise ValueError("Paso temporal dt excede limite de estabilidad de difusion 1D.")
    if k_rate * dt > 0.5:
        raise ValueError("Tasa reactiva k_rate * dt excede limite explicito de estabilidad.")

    for _ in range(n_steps):
        c_next = list(c)
        for i in range(1, n_cells - 1):
            laplacian = c[i - 1] - 2.0 * c[i] + c[i + 1]
            c_next[i] = max(0.0, c[i] + r_diff * laplacian - dt * k_rate * c[i])
        c_next[0] = c_next[1]
        c_next[-1] = c_next[-2]
        c = c_next
    return c


class TestMaestroMultiescala(unittest.TestCase):
    def test_si_unit_validation_blocks_missing_or_invalid_units(self) -> None:
        params = [
            ParameterSpec("bad_unit", 1.0, "", "MODELO"),
            ParameterSpec("whitespace_unit", 2.0, "   ", "HECHO"),
            ParameterSpec("valid_dimless", 0.5, "1", "MODELO"),
        ]
        issues, unconfirmed = validate_parameters(params)
        self.assertEqual(len(issues), 2)
        self.assertTrue(any("[UNIDAD]" in msg and "bad_unit" in msg for msg in issues))
        self.assertTrue(any("[UNIDAD]" in msg and "whitespace_unit" in msg for msg in issues))
        self.assertEqual(unconfirmed, [])

        res = maestro_multiescala(
            params=params,
            theta_init=[1.0],
            theta_ref=[1.0],
            eval_coupled_model=_quadratic_coupled_model([1.0]),
            config=LoopConfig(max_iter=10),
        )
        self.assertFalse(res.converged)
        self.assertEqual(res.iterations, 0)
        self.assertTrue(math.isnan(res.objective_final))
        self.assertEqual(len(res.validation_issues), 2)

    def test_no_confirmed_tag_tracks_symbolic_variable_without_blocking(self) -> None:
        params = [
            ParameterSpec("k_r", None, "s^-1", "NO_CONFIRMADO"),
            ParameterSpec("T_loc", None, "K", "NO_CONFIRMADO"),
            ParameterSpec("lambda_log", 1e-3, "1", "MODELO", min_val=0.0),
        ]
        issues, unconfirmed = validate_parameters(params)
        self.assertEqual(issues, [])
        self.assertEqual(unconfirmed, ["k_r [s^-1]", "T_loc [K]"])

        res = maestro_multiescala(
            params=params,
            theta_init=[1.0, 1.0],
            theta_ref=[1.0, 1.0],
            eval_coupled_model=_quadratic_coupled_model([0.8, 1.2]),
            config=LoopConfig(max_iter=400, tol_x=1e-6, tol_j=1e-6, tol_cons=1e-5),
        )
        self.assertEqual(res.validation_issues, [])
        self.assertEqual(res.unconfirmed_vars, ["k_r [s^-1]", "T_loc [K]"])
        self.assertTrue(res.converged)

    def test_invalid_evidence_tag_or_none_without_no_confirmed_fails(self) -> None:
        bad_tag_param = ParameterSpec("alpha", 1.0, "1", "INVENTADO")
        none_without_tag = ParameterSpec("beta", None, "mol*m^-3", "MODELO")

        issues, _ = validate_parameters([bad_tag_param, none_without_tag])
        self.assertEqual(len(issues), 2)
        self.assertTrue(any("[EVIDENCIA]" in msg and "alpha" in msg for msg in issues))
        self.assertTrue(any("[EVIDENCIA]" in msg and "beta" in msg for msg in issues))

    def test_log_regularization_values_and_domain_checks(self) -> None:
        self.assertAlmostEqual(log_regularization([1.5, 2.5], [1.5, 2.5], lambda_log=5.0), 0.0, places=9)
        reg = log_regularization([math.e, 1.0 / math.e], [1.0, 1.0], lambda_log=2.0)
        self.assertAlmostEqual(reg, 4.0, places=9)

        with self.assertRaisesRegex(ValueError, "theta_m > 0"):
            log_regularization([0.0, 1.0], [1.0, 1.0], lambda_log=1.0)
        with self.assertRaisesRegex(ValueError, "misma longitud"):
            log_regularization([1.0, 2.0], [1.0], lambda_log=1.0)

    def test_convergence_and_residual_tracking(self) -> None:
        params = [ParameterSpec("lambda_log", 1e-4, "1", "MODELO", min_val=0.0)]
        targets = [0.6, 1.4]
        cfg = LoopConfig(
            max_iter=500,
            tol_x=1e-7,
            tol_j=1e-7,
            tol_cons=1e-6,
            lambda_log=1e-4,
            lambda_cons=10.0,
        )
        res = maestro_multiescala(
            params=params,
            theta_init=[1.0, 1.0],
            theta_ref=[1.0, 1.0],
            eval_coupled_model=_quadratic_coupled_model(targets),
            config=cfg,
        )
        self.assertTrue(res.converged)
        self.assertGreater(res.iterations, 1)
        self.assertEqual(len(res.history), res.iterations)

        last = res.history[-1]
        self.assertLess(last.step_norm, cfg.tol_x)
        self.assertLess(last.obj_delta, cfg.tol_j)
        self.assertLessEqual(last.cons_residual, cfg.tol_cons)
        self.assertAlmostEqual(res.theta_final[0], targets[0], delta=1e-3)
        self.assertAlmostEqual(res.theta_final[1], targets[1], delta=1e-3)

    def test_out_of_range_and_non_finite_values_are_blocked(self) -> None:
        params = [
            ParameterSpec("below_min", -0.1, "1", "MODELO", min_val=0.0, max_val=10.0),
            ParameterSpec("above_max", 15.0, "K", "MODELO", min_val=200.0, max_val=350.0),
            ParameterSpec("nan_val", math.nan, "s^-1", "MODELO"),
            ParameterSpec("inf_val", math.inf, "mol*m^-3", "MODELO"),
        ]
        issues, _ = validate_parameters(params)
        self.assertEqual(len(issues), 4)
        self.assertTrue(any("[RANGO]" in m and "below_min" in m for m in issues))
        self.assertTrue(any("[RANGO]" in m and "above_max" in m for m in issues))
        self.assertTrue(any("[VALOR]" in m and "nan_val" in m for m in issues))
        self.assertTrue(any("[VALOR]" in m and "inf_val" in m for m in issues))

        res = maestro_multiescala(
            params=params,
            theta_init=[1.0],
            theta_ref=[1.0],
            eval_coupled_model=_dummy_model,
            config=LoopConfig(max_iter=5),
        )
        self.assertFalse(res.converged)
        self.assertEqual(res.iterations, 0)
        self.assertTrue(math.isnan(res.objective_final))

    def test_non_convergence_when_max_iter_is_too_small(self) -> None:
        params = [ParameterSpec("lambda_log", 1e-4, "1", "MODELO", min_val=0.0)]
        res = maestro_multiescala(
            params=params,
            theta_init=[1.0, 1.0],
            theta_ref=[1.0, 1.0],
            eval_coupled_model=_dummy_model,
            config=LoopConfig(max_iter=2, tol_x=1e-9, tol_j=1e-9, tol_cons=1e-9),
        )
        self.assertFalse(res.converged)
        self.assertEqual(res.iterations, 2)
        self.assertEqual(len(res.history), 2)

    def test_to_csv_exports_history_and_unconfirmed_vars(self) -> None:
        params = [
            ParameterSpec("k_r", None, "s^-1", "NO_CONFIRMADO"),
            ParameterSpec("lambda_log", 1e-3, "1", "MODELO", min_val=0.0),
        ]
        res = maestro_multiescala(
            params=params,
            theta_init=[1.0],
            theta_ref=[1.0],
            eval_coupled_model=_dummy_model,
            config=LoopConfig(max_iter=5),
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_file = res.to_csv(Path(tmpdir) / "historial_maestro.csv")
            self.assertTrue(csv_file.exists())
            with csv_file.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), res.iterations)
            self.assertEqual(rows[0]["unconfirmed_vars_si"], "k_r [s^-1]")
            self.assertIn("objective", rows[0])
            self.assertIn("cons_residual", rows[0])

    def test_integration_reaction_diffusion_and_log10_transduction(self) -> None:
        params = [
            ParameterSpec("D_eff", 1e-9, "m^2*s^-1", "MODELO", min_val=0.0),
            ParameterSpec("c_ref", 1e-3, "mol*m^-3", "MODELO", min_val=1e-12),
            ParameterSpec("T_loc", None, "K", "NO_CONFIRMADO"),
        ]
        kappa = 1.0
        eps_noise = 1e-6
        c_ref = 1e-3
        target_s_log = 2.0

        def coupled_eval(theta: list[float]) -> tuple[float, float, list[float]]:
            k_val = max(theta[0], 1e-6)
            conc_profile = _simulate_reaction_diffusion_1d(k_rate=k_val)
            c_mean = sum(conc_profile) / len(conc_profile)
            s_log = kappa * math.log10(1.0 + c_mean / (c_ref + eps_noise))
            loss_obs = 0.5 * (s_log - target_s_log) ** 2

            eps_fd = 1e-5
            c_plus = sum(_simulate_reaction_diffusion_1d(k_rate=k_val + eps_fd)) / len(conc_profile)
            c_minus = sum(_simulate_reaction_diffusion_1d(k_rate=max(k_val - eps_fd, 1e-7))) / len(conc_profile)
            s_plus = kappa * math.log10(1.0 + c_plus / (c_ref + eps_noise))
            s_minus = kappa * math.log10(1.0 + c_minus / (c_ref + eps_noise))
            ds_dk = (s_plus - s_minus) / (2.0 * eps_fd)
            grad_k = (s_log - target_s_log) * ds_dk

            cons_res = max(0.0, max(conc_profile) - 1.0)
            return loss_obs, cons_res, [grad_k]

        res = maestro_multiescala(
            params=params,
            theta_init=[5.0],
            theta_ref=[5.0],
            eval_coupled_model=coupled_eval,
            config=LoopConfig(
                max_iter=150,
                tol_x=1e-6,
                tol_j=1e-7,
                tol_cons=1e-6,
                lambda_log=1e-4,
                lambda_cons=10.0,
            ),
        )

        self.assertEqual(res.unconfirmed_vars, ["T_loc [K]"])
        self.assertGreater(len(res.history), 0)
        self.assertLessEqual(res.history[-1].cons_residual, 1e-6)
        self.assertTrue(math.isfinite(res.objective_final))


if __name__ == "__main__":
    unittest.main()
