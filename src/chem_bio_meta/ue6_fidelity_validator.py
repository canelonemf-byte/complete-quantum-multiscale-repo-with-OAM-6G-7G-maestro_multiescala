"""Validador de fidelidad geométrica (> 99.9 %) para nubes de puntos UE6 vs. fabricación 4D.

Basado en la checklist de ingeniería de CymaQuantum_Resonator_Blueprint.pdf y Dossier Técnico:
- Exportación de nubes de puntos desde Unreal Engine 6 (Nanite/Niagara) a CAD (STEP/IGES).
- Criterio de aceptación: coincidencia superior al 99.9 % dentro de la tolerancia de fabricación.
"""

from __future__ import annotations

import math
from typing import Dict, Sequence, Tuple

Point3D = Tuple[float, float, float]


def _euclidean_distance(p: Point3D, q: Point3D) -> float:
    dx = p[0] - q[0]
    dy = p[1] - q[1]
    dz = p[2] - q[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def validate_point_cloud_fidelity(
    ue6_points: Sequence[Point3D],
    fabricated_points: Sequence[Point3D],
    tolerance_m: float,
    min_fidelity: float = 0.999,
) -> Dict[str, float | int | bool | str]:
    """[MODELO]/[HIPÓTESIS] Compara una nube de puntos simulada en UE6 frente a la pieza fabricada.

    Para cada punto de `ue6_points` (coordenadas en metros, SI), calcula la distancia euclídea
    mínima a `fabricated_points` y verifica que la fracción dentro de `tolerance_m` supere
    `min_fidelity` (por defecto > 0.999, equivalente al 99.9 %).
    """
    if not ue6_points or not fabricated_points:
        raise ValueError("Las nubes de puntos UE6 y fabricada no pueden estar vacías.")
    if tolerance_m <= 0.0 or not math.isfinite(tolerance_m):
        raise ValueError("tolerance_m debe ser finito y positivo (m).")
    if not (0.0 < min_fidelity <= 1.0):
        raise ValueError("min_fidelity debe estar en (0, 1].")

    min_dists: list[float] = []
    within_tol = 0
    for p in ue6_points:
        if len(p) != 3 or not all(math.isfinite(c) for c in p):
            raise ValueError("Cada punto UE6 debe ser una tupla 3D finita (x, y, z) en metros.")
        best_d = math.inf
        for q in fabricated_points:
            if len(q) != 3 or not all(math.isfinite(c) for c in q):
                raise ValueError("Cada punto fabricado debe ser una tupla 3D finita (x, y, z) en metros.")
            d = _euclidean_distance(p, q)
            if d < best_d:
                best_d = d
        min_dists.append(best_d)
        if best_d <= tolerance_m:
            within_tol += 1

    total = len(ue6_points)
    fidelity_ratio = within_tol / total
    mean_dev = sum(min_dists) / total
    rmse = math.sqrt(sum(d * d for d in min_dists) / total)
    max_dev = max(min_dists)

    return {
        "total_points": total,
        "points_within_tolerance": within_tol,
        "tolerance_m": tolerance_m,
        "fidelity_ratio": fidelity_ratio,
        "fidelity_pct": fidelity_ratio * 100.0,
        "min_required_pct": min_fidelity * 100.0,
        "mean_deviation_m": mean_dev,
        "rmse_m": rmse,
        "max_deviation_m": max_dev,
        "compliant": fidelity_ratio > min_fidelity,
        "evidence_tag": "MODELO/SIMULACION",
    }
