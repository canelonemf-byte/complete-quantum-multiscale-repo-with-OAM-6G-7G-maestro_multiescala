"""Caracterización experimental de acoplamiento fuerte (g, kappa, gamma), Purcell inverso y metrología OAM.

Basado en las fuentes abiertas integradas en el proyecto:
- Cavity QED with molecular defects coupled to a photonic crystal cavity (arXiv:2506.01917v1)
- Cavity QED Coupling Lab — AMO Toolkit
- Quantum nature of a strongly-coupled single quantum dot-cavity system (arXiv:quant-ph/0610034)
- Inverse Purcell Suppression of Decoherence in Majorana Qubits via Environmental Engineering (arXiv:2511.00561)
- All-on-chip reconfigurable generation of scalar and vectorial OAM beams (PMC12209453)
"""

from __future__ import annotations

import math
from typing import Dict, Sequence


def cavity_transmission_spectrum(
    delta_c: float,
    delta_0: float,
    g: float,
    kappa: float,
    gamma_prime: float,
    gamma_pure_dephasing: float = 0.0,
) -> float:
    """[MODELO] Espectro de transmisión normalizado T(omega) de una cavidad acoplada a un emisor.

    Implementa la Ecuación (1) de arXiv:2506.01917v1:
        T(omega) = |(kappa/2) / (i*Delta_c - kappa/2 + g^2 / (i*Delta_0 - gamma/2))|^2
    con gamma = gamma_prime + 2 * gamma_pure_dephasing (en rad/s o Hz consistentes).
    """
    if g < 0.0 or kappa <= 0.0 or gamma_prime < 0.0 or gamma_pure_dephasing < 0.0:
        raise ValueError("kappa > 0 y g, gamma_prime, gamma_pure_dephasing >= 0 requeridos.")

    gamma_total = gamma_prime + 2.0 * gamma_pure_dephasing
    if gamma_total <= 0.0:
        raise ValueError("La tasa total de decoherencia gamma debe ser > 0.")

    emitter_term = (g * g) / (1j * delta_0 - 0.5 * gamma_total)
    denom = 1j * delta_c - 0.5 * kappa + emitter_term
    if abs(denom) == 0.0:
        raise ZeroDivisionError("Denominador nulo en espectro de transmisión.")
    amp = (0.5 * kappa) / denom
    return abs(amp) ** 2


def evaluate_cavity_qed_observables(
    g: float,
    kappa: float,
    gamma_prime: float,
    gamma_pure_dephasing: float = 0.0,
) -> Dict[str, float | bool]:
    """[MODELO] Calcula cooperatividad C = 4g^2/(kappa*gamma), desdoblamiento de Rabi 2g y régimen."""
    if g <= 0.0 or kappa <= 0.0 or gamma_prime < 0.0 or gamma_pure_dephasing < 0.0:
        raise ValueError("g > 0, kappa > 0 y tasas de decoherencia >= 0 requeridas.")

    gamma_total = gamma_prime + 2.0 * gamma_pure_dephasing
    if gamma_total <= 0.0:
        raise ValueError("gamma_total = gamma_prime + 2*gamma* debe ser > 0.")

    cooperativity = (4.0 * g * g) / (kappa * gamma_total)
    strong_coupling = g > kappa and g > gamma_total
    t_on_resonance = cavity_transmission_spectrum(
        delta_c=0.0,
        delta_0=0.0,
        g=g,
        kappa=kappa,
        gamma_prime=gamma_prime,
        gamma_pure_dephasing=gamma_pure_dephasing,
    )
    t_rabi_plus = cavity_transmission_spectrum(
        delta_c=g,
        delta_0=g,
        g=g,
        kappa=kappa,
        gamma_prime=gamma_prime,
        gamma_pure_dephasing=gamma_pure_dephasing,
    )

    return {
        "gamma_total": gamma_total,
        "cooperativity": cooperativity,
        "strong_coupling": strong_coupling,
        "vacuum_rabi_splitting": 2.0 * g,
        "transmission_on_resonance": t_on_resonance,
        "transmission_at_rabi_peak": t_rabi_plus,
    }


def photon_antibunching_check(g2_zero: float, threshold: float = 0.5) -> Dict[str, float | bool]:
    """[MODELO] Verifica antibunching de fotones g^(2)(0) < threshold (arXiv:quant-ph/0610034)."""
    if g2_zero < 0.0 or not math.isfinite(g2_zero):
        raise ValueError("g2_zero debe ser finito y >= 0.")
    if not (0.0 < threshold <= 1.0):
        raise ValueError("threshold debe estar en (0, 1].")
    return {
        "g2_zero": g2_zero,
        "threshold": threshold,
        "quantum_nonlinearity_confirmed": g2_zero < threshold,
    }


def inverse_purcell_spectral_shaping(
    omega: float,
    omega_c: float,
    rho_0: float,
    alpha: float,
    epsilon_splitting: float,
) -> Dict[str, float]:
    """[MODELO] Ingeniería espectral del entorno por Efecto Purcell Inverso (arXiv:2511.00561).

    Para omega < omega_c y alpha > 0:
        rho_eng(omega) = rho_0 * (omega / omega_c)^alpha
        factor_supresion_desfase = (epsilon_splitting / omega_c)^alpha
    """
    if omega <= 0.0 or omega_c <= 0.0 or rho_0 <= 0.0 or epsilon_splitting <= 0.0:
        raise ValueError("omega, omega_c, rho_0 y epsilon_splitting deben ser positivos.")
    if alpha <= 0.0:
        raise ValueError("alpha debe ser > 0 para suprimir la densidad de estados a baja frecuencia.")

    ratio = min(omega / omega_c, 1.0)
    rho_eng = rho_0 * (ratio ** alpha)
    eps_ratio = min(epsilon_splitting / omega_c, 1.0)
    dephasing_suppression_factor = eps_ratio ** alpha
    suppression_db = -10.0 * math.log10(max(dephasing_suppression_factor, 1e-30))

    return {
        "rho_engineered": rho_eng,
        "dephasing_suppression_factor": dephasing_suppression_factor,
        "suppression_db": suppression_db,
    }


def validate_oam_crosstalk_and_ber(
    crosstalk_matrix_db: Sequence[Sequence[float]],
    ber: float,
    max_crosstalk_db: float = -14.2,
    max_ber: float = 1e-3,
) -> Dict[str, float | bool | list[str]]:
    """[MODELO]/[HIPÓTESIS] Valida matriz de diafonía intermodal OAM (< -14.2 dB) y BER (PMC12209453)."""
    n = len(crosstalk_matrix_db)
    if n < 2:
        raise ValueError("La matriz de crosstalk OAM requiere al menos 2 modos.")
    for row in crosstalk_matrix_db:
        if len(row) != n:
            raise ValueError("La matriz de crosstalk OAM debe ser cuadrada.")
    if ber < 0.0 or not math.isfinite(ber):
        raise ValueError("BER debe ser finito y >= 0.")

    off_diag = [
        crosstalk_matrix_db[i][j]
        for i in range(n)
        for j in range(n)
        if i != j
    ]
    worst_crosstalk = max(off_diag)
    failures: list[str] = []
    if worst_crosstalk > max_crosstalk_db:
        failures.append(f"Crosstalk={worst_crosstalk:.2f} dB > {max_crosstalk_db:.2f} dB")
    if ber > max_ber:
        failures.append(f"BER={ber:.3e} > {max_ber:.3e}")

    return {
        "n_modes_evaluated": float(n),
        "worst_crosstalk_db": worst_crosstalk,
        "ber": ber,
        "compliant": len(failures) == 0,
        "failed_checks": failures,
    }
