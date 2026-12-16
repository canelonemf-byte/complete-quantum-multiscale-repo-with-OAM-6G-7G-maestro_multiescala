"""Modelos acoplados químico-biológicos y de metamateriales en escala log y dominio complejo.

Atribución base: Protocolo Barcelona 2026 (Lázaro López Paz).
"""

from __future__ import annotations

import math
from typing import Tuple

PHI: float = (1.0 + math.sqrt(5.0)) / 2.0
B_AUREA_RAD_INV: float = math.log(PHI) / (math.pi / 2.0)  # [HECHO] rad^-1
GA_MELTING_K: float = 302.91  # [HECHO] 29.76 C normalizado a Kelvin
R_GAS_J_MOL_K: float = 8.314462618  # [HECHO] constante universal de los gases
C_LIGHT_M_S: float = 2.99792458e8  # [HECHO] velocidad de la luz en el vacío


def auxetic_poisson_ratio(delta_eps_trans: float, delta_eps_axial: float) -> float:
    """[MODELO] Coeficiente de Poisson auxético nu = -delta_eps_trans / delta_eps_axial."""
    if delta_eps_axial == 0.0:
        raise ValueError("delta_eps_axial no puede ser cero.")
    return -delta_eps_trans / delta_eps_axial


def arrhenius_log_rate(k0: float, ea_j_mol: float, temp_k: float) -> float:
    """[MODELO] Tasa cinética logarítmica ln(k) = ln(k0) - Ea / (R * T)."""
    if k0 <= 0.0 or temp_k <= 0.0:
        raise ValueError("k0 (s^-1) y temp_k (K) deben ser positivos.")
    return math.log(k0) - ea_j_mol / (R_GAS_J_MOL_K * temp_k)


def biosensor_log_signal(
    c_a: float, c_ref: float, epsilon_ruido: float, kappa_gain: float = 1.0
) -> float:
    """[MODELO] Transducción biosensora S_log = kappa_gain * log10(1 + c_a / (c_ref + eps))."""
    if c_a < 0.0 or (c_ref + epsilon_ruido) <= 0.0:
        raise ValueError("c_a >= 0 y (c_ref + epsilon_ruido) > 0 requeridos.")
    return kappa_gain * math.log10(1.0 + c_a / (c_ref + epsilon_ruido))


def complex_permittivity_drude_lorentz(
    omega: float, omega_0: float, omega_p: float, gamma_d: float, eps_inf: float = 1.0
) -> complex:
    """[MODELO] Permitividad compleja efectiva eps_eff(omega) en dominio de frecuencia."""
    denom = (omega_0**2 - omega**2) - 1j * gamma_d * omega
    if denom == 0:
        raise ZeroDivisionError("Polo resonante sin amortiguamiento.")
    return eps_inf + (omega_p**2) / denom


def aurea_spiral_radius(a_m: float, theta_rad: float) -> float:
    """[HECHO]/[MODELO] Radio de espiral logarítmica r = a * exp(b * theta) (m)."""
    if a_m <= 0.0:
        raise ValueError("El radio base a_m debe ser positivo en metros.")
    return a_m * math.exp(B_AUREA_RAD_INV * theta_rad)


def julia_step(z: complex, c: complex) -> complex:
    """[HECHO]/[MODELO] Iteración fractal de Julia z_{n+1} = z_n^2 + c."""
    return z * z + c


def reaction_diffusion_1d_step(
    conc: Tuple[float, ...], d_eff: float, reaction_rate: float, dx: float, dt: float
) -> Tuple[float, ...]:
    """[MODELO] Paso explícito 1D de reacción-difusión dC/dt = D*d2C/dx2 + R."""
    if d_eff < 0.0 or dx <= 0.0 or dt <= 0.0:
        raise ValueError("d_eff >= 0, dx > 0, dt > 0 requeridos.")
    cfl = d_eff * dt / (dx * dx)
    if cfl > 0.5:
        raise ValueError(f"Inestabilidad CFL={cfl:.3f} > 0.5; reduzca dt.")
    n = len(conc)
    if n < 3:
        return conc
    out = list(conc)
    for i in range(1, n - 1):
        lap = (conc[i + 1] - 2.0 * conc[i] + conc[i - 1]) / (dx * dx)
        out[i] = conc[i] + dt * (d_eff * lap + reaction_rate)
    return tuple(out)
