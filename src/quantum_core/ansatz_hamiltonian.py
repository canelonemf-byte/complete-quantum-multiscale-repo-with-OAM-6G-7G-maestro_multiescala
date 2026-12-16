"""Definición simbólica/numérica de H(theta), ansatz HEA, mitigación ZNE y métricas OAM 6G/7G.

Separa explícitamente:
- Simulación ideal (gamma_k = 0, T_2 -> inf)
- Simulación con ruido + extrapolación a ruido cero (ZNE)
- Hardware real ([NO_CONFIRMADO: QUANTUM_TARGET_BACKEND])
"""

from __future__ import annotations

import math
import os
from typing import Dict, Iterable, Tuple


def get_quantum_runtime_config() -> Dict[str, str]:
    """Lee variables de entorno simbólicas sin exponer secretos."""
    mode = os.getenv("QUANTUM_BACKEND_MODE", "simulator").strip() or "simulator"
    target = os.getenv("QUANTUM_TARGET_BACKEND", "NO_CONFIRMADO").strip() or "NO_CONFIRMADO"
    strict = os.getenv("AUDIT_STRICT_MODE", "true").strip().lower() == "true"

    if strict and mode != "simulator" and target in {"", "NO_CONFIRMADO"}:
        raise RuntimeError(
            "[EVIDENCIA] AUDIT_STRICT_MODE=true bloquea ejecución fuera de simulador "
            "sin QUANTUM_TARGET_BACKEND confirmado."
        )
    return {
        "QUANTUM_BACKEND_MODE": mode,
        "QUANTUM_TARGET_BACKEND": target,
        "AUDIT_STRICT_MODE": str(strict).lower(),
    }


def hamiltonian_effective_2x2(
    omega_c: float, omega_e: float, g: float
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """[MODELO] Matriz efectiva Jaynes-Cummings de 1 excitación (rad/s)."""
    return ((omega_c, g), (g, omega_e))


def purcell_margin_log(g: float, kappa: float, gamma: float) -> float:
    """[MODELO] Margen logarítmico de acoplamiento fuerte ln(g / max(kappa, gamma))."""
    denom = max(kappa, gamma)
    if denom <= 0.0 or g <= 0.0:
        raise ValueError("g, kappa y gamma deben ser positivos en s^-1.")
    return math.log(g / denom)


def zne_linear_extrapolation(scales: Iterable[float], expectations: Iterable[float]) -> float:
    """[MODELO] Extrapolación lineal a ruido cero (alpha -> 0) mediante mínimos cuadrados."""
    xs = list(scales)
    ys = list(expectations)
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Se requieren al menos 2 pares (escala, expectativa) para ZNE.")
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0.0:
        raise ValueError("Las escalas ZNE deben ser distintas.")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    return mean_y - slope * mean_x


def simulate_expectation_ideal_vs_noisy_zne(
    theta_angle: float,
    noise_rate: float,
    depth: int,
    scales: Tuple[float, ...] = (1.0, 3.0, 5.0),
    hardware_backend: str = "[NO_CONFIRMADO: QUANTUM_TARGET_BACKEND]",
) -> Dict[str, float | str]:
    """[MODELO] Evalúa <Z> en simulación ideal vs. ruidosa con mitigación ZNE."""
    if noise_rate < 0.0 or depth < 1:
        raise ValueError("noise_rate >= 0 y depth >= 1 requeridos.")
    runtime = get_quantum_runtime_config()
    ideal = math.cos(theta_angle)
    noisy_by_scale = [ideal * math.exp(-alpha * noise_rate * depth) for alpha in scales]
    zne_est = zne_linear_extrapolation(scales, noisy_by_scale)
    return {
        "mode": runtime["QUANTUM_BACKEND_MODE"],
        "hardware_backend": hardware_backend,
        "ideal_expectation": ideal,
        "noisy_raw_scale1": noisy_by_scale[0],
        "noisy_zne_mitigated": zne_est,
    }


def validate_oam_6g_7g_metrics(
    f_oam: float,
    n_orthogonal_states: int,
    phase_interferometry_verified: bool,
    g: float,
    kappa: float,
    gamma: float,
) -> Dict[str, float | bool | list[str]]:
    """[MODELO]/[HIPÓTESIS] Verifica la checklist de ingeniería OAM para redes 6G/7G.

    Criterios de las fuentes (CymaQuantum Resonator):
    - Pureza modal F_OAM > 0.95 (95 %)
    - Capacidad de multiplexación >= 16 estados ortogonales
    - Validación experimental mediante interferometría de fase
    - Acoplamiento fuerte (Efecto Purcell Inverso): g > max(kappa, gamma)
    """
    if not (0.0 <= f_oam <= 1.0):
        raise ValueError("F_OAM debe estar en [0, 1].")
    margin = purcell_margin_log(g, kappa, gamma)

    failed: list[str] = []
    if f_oam <= 0.95:
        failed.append(f"F_OAM={f_oam:.4f} <= 0.95")
    if n_orthogonal_states < 16:
        failed.append(f"N_OAM={n_orthogonal_states} < 16")
    if not phase_interferometry_verified:
        failed.append("Interferometría de fase no verificada")
    if margin <= 0.0:
        failed.append(f"Margen Purcell log={margin:.4f} <= 0 (requiere g > max(kappa, gamma))")

    return {
        "compliant": len(failed) == 0,
        "f_oam": f_oam,
        "n_orthogonal_states": n_orthogonal_states,
        "phase_interferometry_verified": phase_interferometry_verified,
        "log_purcell_margin": margin,
        "failed_checks": failed,
    }


def quantum_cost_metric(
    theta: Dict[str, float], backend: str = "[NO_CONFIRMADO: QUANTUM_TARGET_BACKEND]"
) -> Dict[str, float | bool | str]:
    """[MODELO] Evalúa acoplamiento fuerte y penalización modal OAM en simulación."""
    margin = purcell_margin_log(theta["g"], theta["kappa"], theta["gamma"])
    f_oam = theta["F_OAM"]
    if not (0.0 <= f_oam <= 1.0):
        raise ValueError("F_OAM debe estar en [0, 1].")
    return {
        "backend": backend,
        "log_purcell_margin": margin,
        "strong_coupling": margin > 0.0,
        "oam_penalty": 1.0 - f_oam,
    }
