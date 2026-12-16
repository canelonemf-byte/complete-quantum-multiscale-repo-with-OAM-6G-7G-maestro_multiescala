"""Bucle híbrido cuántico-clásico con regularización logarítmica y mitigación ZNE."""

from __future__ import annotations

import math
from typing import Dict, Tuple

from src.quantum_core.ansatz_hamiltonian import (
    quantum_cost_metric,
    simulate_expectation_ideal_vs_noisy_zne,
)


def log_regularization_term(
    theta_vec: Tuple[float, ...], theta_ref: Tuple[float, ...], lambda_log: float
) -> float:
    """[MODELO] Penalización logarítmica lambda_log * sum(ln(theta_m / theta_ref_m)^2)."""
    if lambda_log < 0.0:
        raise ValueError("lambda_log debe ser >= 0.")
    if len(theta_vec) != len(theta_ref):
        raise ValueError("theta_vec y theta_ref deben tener igual dimensión.")
    total = 0.0
    for val, ref in zip(theta_vec, theta_ref):
        if val <= 0.0 or ref <= 0.0:
            raise ValueError("Los parámetros para regularización logarítmica deben ser > 0.")
        total += math.log(val / ref) ** 2
    return lambda_log * total


def evaluate_objective(
    theta: Dict[str, float],
    weights: Tuple[float, float, float] = (0.4, 0.4, 0.2),
    lambda_log: float = 0.05,
) -> Dict[str, float | bool]:
    """[MODELO] Evalúa funcional J(theta) acoplado con término ZNE y regularización log."""
    q_res = quantum_cost_metric(theta)
    zne_res = simulate_expectation_ideal_vs_noisy_zne(
        theta_angle=theta.get("theta_ansatz", 0.5),
        noise_rate=theta.get("noise_rate", 0.01),
        depth=int(theta.get("depth", 2)),
    )
    w1, w2, w3 = weights
    energy_ratio = abs(theta["P_cons"] / max(theta["P_disp"], 1e-12))
    reg = log_regularization_term((theta["g"], theta["F_OAM"]), (2.0e11, 0.95), lambda_log)
    j_val = (
        w1 * float(q_res["oam_penalty"])
        - w2 * float(q_res["log_purcell_margin"])
        + w3 * energy_ratio
        + 0.1 * float(zne_res["noisy_zne_mitigated"])
        + reg
    )
    feasible = (
        bool(q_res["strong_coupling"])
        and theta["nu"] < 0.0
        and theta["P_cons"] <= theta["P_disp"]
    )
    return {
        "J": j_val,
        "feasible": feasible,
        "log_purcell": float(q_res["log_purcell_margin"]),
        "zne_expectation": float(zne_res["noisy_zne_mitigated"]),
    }


def run_hybrid_loop(
    theta_init: Dict[str, float],
    max_iter: int = 25,
    tol_x: float = 1e-6,
    tol_j: float = 1e-6,
    lr: float = 0.05,
) -> Dict[str, object]:
    """[MODELO] Optimización proyectada ilustrativa en modo simulación híbrida."""
    theta = dict(theta_init)
    prev_j = float(evaluate_objective(theta)["J"])
    history = [prev_j]

    for k in range(1, max_iter + 1):
        prev_f = theta["F_OAM"]
        prev_g = theta["g"]
        theta["F_OAM"] = min(0.99, theta["F_OAM"] + lr * 0.4)
        theta["g"] = theta["g"] * (1.0 + lr * 0.1)

        res = evaluate_objective(theta)
        curr_j = float(res["J"])
        history.append(curr_j)

        dx = math.hypot(theta["F_OAM"] - prev_f, (theta["g"] - prev_g) / max(prev_g, 1.0))
        dj = abs(curr_j - prev_j)
        prev_j = curr_j
        if dx < tol_x and dj < tol_j:
            return {"converged": True, "iters": k, "theta": theta, "J": curr_j, "history": history}

    return {"converged": False, "iters": max_iter, "theta": theta, "J": prev_j, "history": history}
