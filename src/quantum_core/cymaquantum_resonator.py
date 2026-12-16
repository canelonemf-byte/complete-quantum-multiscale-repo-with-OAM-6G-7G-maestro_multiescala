"""Modelo numérico del CymaQuantum Resonator (acoplamiento fuerte, ratios diatónicos y supresión fractal).

Basado en CymaQuantum_Resonator_Blueprint.pdf y Dossier Técnico (Protocolo Barcelona 2026):
- Condición de acoplamiento fuerte (Efecto Purcell Inverso): g > max(kappa, gamma)
- Ratios diatónicos en muescas binarias de nitruro de silicio: 1:1, 2:3 y 3:4
- Confinamiento fractal de Sierpinski para reducir kappa_eff y suprimir decoherencia.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from src.quantum_core.ansatz_hamiltonian import purcell_margin_log

# [HECHO] Ratios musicales diatónicos declarados en CymaQuantum_Resonator_Blueprint.pdf
DIATONIC_RATIOS: Dict[str, Tuple[int, int]] = {
    "unisono": (1, 1),
    "quinta": (2, 3),
    "cuarta": (3, 4),
}


def diatonic_notch_transmission(
    freq_hz: float,
    f0_hz: float,
    q_notch: float = 25.0,
    ratios: Dict[str, Tuple[int, int]] | None = None,
) -> float:
    """[MODELO] Calcula la transmisión acústica/mecánica T(f) en (0, 1] tras el filtro diatónico.

    Cada muesca binaria sintonizada en f_r = f0_hz * (p / q) introduce una banda de rechazo
    lorentziana parametrizada por el factor de calidad q_notch > 0.
    """
    if freq_hz <= 0.0 or f0_hz <= 0.0 or q_notch <= 0.0:
        raise ValueError("freq_hz (Hz), f0_hz (Hz) y q_notch deben ser positivos.")

    active_ratios = ratios if ratios is not None else DIATONIC_RATIOS
    transmission = 1.0
    for p, q in active_ratios.values():
        if p <= 0 or q <= 0:
            raise ValueError("Los ratios diatónicos deben ser enteros positivos.")
        f_res = f0_hz * (p / q)
        detuning_norm = q_notch * ((freq_hz - f_res) / f_res)
        notch_attenuation = (detuning_norm ** 2) / (1.0 + detuning_norm ** 2)
        transmission *= notch_attenuation
    return transmission


def fractal_cavity_effective_kappa(
    kappa_base: float,
    fractal_order: int,
    confinement_gain: float = 0.65,
) -> float:
    """[MODELO] Tasa de decaimiento efectiva kappa_eff(n) en cavidad fractal de Sierpinski.

    Un incremento del orden fractal n >= 0 reduce kappa_eff mediante confinamiento
    sub-longitud de onda: kappa_eff = kappa_base * (confinement_gain ** n).
    """
    if kappa_base <= 0.0:
        raise ValueError("kappa_base debe ser positivo en s^-1.")
    if fractal_order < 0:
        raise ValueError("fractal_order debe ser >= 0.")
    if not (0.0 < confinement_gain < 1.0):
        raise ValueError("confinement_gain debe estar en (0, 1).")
    return kappa_base * (confinement_gain ** fractal_order)


def inverse_purcell_suppression(
    g: float,
    kappa_eff: float,
    gamma_intrinsic: float,
    detuning: float = 0.0,
) -> Dict[str, float | bool]:
    """[MODELO] Evalúa el régimen de acoplamiento fuerte y la supresión de decoherencia.

    Parámetros en rad/s (o s^-1). Devuelve margen logarítmico de Purcell,
    cooperatividad adimensional, tasa efectiva suprimida y atenuación en dB.
    """
    if g <= 0.0 or kappa_eff <= 0.0 or gamma_intrinsic <= 0.0:
        raise ValueError("g, kappa_eff y gamma_intrinsic deben ser positivos en s^-1.")

    margin = purcell_margin_log(g, kappa_eff, gamma_intrinsic)
    cooperativity = (4.0 * g * g) / (kappa_eff * gamma_intrinsic)
    suppression_ratio = 1.0 + (g * g) / (kappa_eff * kappa_eff + detuning * detuning)
    gamma_eff = gamma_intrinsic / suppression_ratio
    suppression_db = 10.0 * math.log10(gamma_intrinsic / gamma_eff)

    return {
        "strong_coupling": margin > 0.0,
        "purcell_margin_log": margin,
        "cooperativity": cooperativity,
        "kappa_eff": kappa_eff,
        "gamma_eff": gamma_eff,
        "decoherence_suppression_db": suppression_db,
    }


def sweep_fractal_decoherence(
    g: float,
    kappa_base: float,
    gamma_intrinsic: float,
    max_fractal_order: int = 5,
    confinement_gain: float = 0.65,
    detuning: float = 0.0,
) -> List[Dict[str, float | int | bool]]:
    """[MODELO] Simula la supresión de decoherencia al escalar el orden fractal n = 0..max."""
    if max_fractal_order < 0:
        raise ValueError("max_fractal_order debe ser >= 0.")

    trajectory: List[Dict[str, float | int | bool]] = []
    for n in range(max_fractal_order + 1):
        kappa_n = fractal_cavity_effective_kappa(
            kappa_base=kappa_base,
            fractal_order=n,
            confinement_gain=confinement_gain,
        )
        metrics = inverse_purcell_suppression(
            g=g,
            kappa_eff=kappa_n,
            gamma_intrinsic=gamma_intrinsic,
            detuning=detuning,
        )
        trajectory.append({"fractal_order": n, **metrics})
    return trajectory
