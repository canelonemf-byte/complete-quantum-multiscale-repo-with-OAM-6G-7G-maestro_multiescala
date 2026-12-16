"""Bucle multiescala Maestro_Multiescala con validación SI, evidencia, residuos y exportación CSV."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

VALID_EVIDENCE = {"HECHO", "MODELO", "HIPOTESIS", "NO_CONFIRMADO"}


@dataclass(frozen=True)
class ParameterSpec:
    """Especificación de un parámetro o variable de estado."""

    name: str
    value: float | None
    unit: str
    evidence: str
    min_val: float | None = None
    max_val: float | None = None

    def validate(self) -> list[str]:
        issues: list[str] = []
        if not self.unit or not self.unit.strip():
            issues.append(f"[UNIDAD] '{self.name}' carece de unidad SI o '1'.")
        if self.evidence not in VALID_EVIDENCE:
            issues.append(f"[EVIDENCIA] '{self.name}' tiene etiqueta invalida '{self.evidence}'.")
        if self.value is None and self.evidence != "NO_CONFIRMADO":
            issues.append(f"[EVIDENCIA] '{self.name}' sin valor debe marcarse NO_CONFIRMADO.")
        if self.value is not None:
            if math.isnan(self.value) or math.isinf(self.value):
                issues.append(f"[VALOR] '{self.name}' no es finito.")
            if self.min_val is not None and self.value < self.min_val:
                issues.append(f"[RANGO] '{self.name}'={self.value} < min={self.min_val} [{self.unit}].")
            if self.max_val is not None and self.value > self.max_val:
                issues.append(f"[RANGO] '{self.name}'={self.value} > max={self.max_val} [{self.unit}].")
        return issues


@dataclass
class LoopConfig:
    """Tolerancias y límites del bucle de optimización/control."""

    max_iter: int = 50
    tol_x: float = 1e-6
    tol_j: float = 1e-6
    tol_cons: float = 1e-6
    lambda_log: float = 1e-3
    lambda_cons: float = 10.0


@dataclass
class StepRecord:
    """Registro de residuos y estado por iteración."""

    iteration: int
    theta: list[float]
    objective: float
    step_norm: float
    obj_delta: float
    cons_residual: float
    log_reg: float


@dataclass
class LoopResult:
    """Resultado consolidado del bucle multiescala."""

    converged: bool
    iterations: int
    theta_final: list[float]
    objective_final: float
    unconfirmed_vars: list[str] = field(default_factory=list)
    validation_issues: list[str] = field(default_factory=list)
    history: list[StepRecord] = field(default_factory=list)

    def to_csv(self, output_path: str | Path) -> Path:
        """Exporta el historial de iteraciones y variables NO_CONFIRMADO a CSV."""
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        unconfirmed_str = ";".join(self.unconfirmed_vars) if self.unconfirmed_vars else "NINGUNA"

        fieldnames = [
            "iteration",
            "converged_final",
            "objective",
            "step_norm",
            "obj_delta",
            "cons_residual",
            "log_reg",
            "theta",
            "unconfirmed_vars_si",
            "evidence_status",
        ]
        with dest.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for rec in self.history:
                writer.writerow(
                    {
                        "iteration": rec.iteration,
                        "converged_final": self.converged,
                        "objective": f"{rec.objective:.12e}",
                        "step_norm": f"{rec.step_norm:.12e}",
                        "obj_delta": f"{rec.obj_delta:.12e}",
                        "cons_residual": f"{rec.cons_residual:.12e}",
                        "log_reg": f"{rec.log_reg:.12e}",
                        "theta": ";".join(f"{v:.12e}" for v in rec.theta),
                        "unconfirmed_vars_si": unconfirmed_str,
                        "evidence_status": "MODELO/SIMULACION",
                    }
                )
        return dest


def validate_parameters(params: list[ParameterSpec]) -> tuple[list[str], list[str]]:
    """Valida unidades/rangos y devuelve (errores_criticos, variables_no_confirmadas)."""
    issues: list[str] = []
    unconfirmed: list[str] = []
    for p in params:
        issues.extend(p.validate())
        if p.evidence == "NO_CONFIRMADO" or p.value is None:
            unconfirmed.append(f"{p.name} [{p.unit}]")
    return issues, unconfirmed


def log_regularization(
    theta: list[float],
    theta_ref: list[float],
    lambda_log: float,
) -> float:
    """Calcula lambda_log * sum(ln(theta_m / theta_ref_m)^2) en variables positivas."""
    if len(theta) != len(theta_ref):
        raise ValueError("theta y theta_ref deben tener la misma longitud.")
    total = 0.0
    for val, ref in zip(theta, theta_ref):
        if val <= 0.0 or ref <= 0.0:
            raise ValueError("La regularizacion logaritmica requiere theta_m > 0 y theta_ref_m > 0.")
        ratio = val / ref
        total += math.log(ratio) ** 2
    return lambda_log * total


def maestro_multiescala(
    params: list[ParameterSpec],
    theta_init: list[float],
    theta_ref: list[float],
    eval_coupled_model: Callable[[list[float]], tuple[float, float, list[float]]],
    config: LoopConfig,
) -> LoopResult:
    """Ejecuta el bucle acoplado directo -> log/complejo -> objetivo -> actualización."""
    issues, unconfirmed = validate_parameters(params)
    if issues:
        return LoopResult(
            converged=False,
            iterations=0,
            theta_final=list(theta_init),
            objective_final=math.nan,
            unconfirmed_vars=unconfirmed,
            validation_issues=issues,
        )

    theta = list(theta_init)
    history: list[StepRecord] = []
    prev_obj: float | None = None
    converged = False

    for k in range(1, config.max_iter + 1):
        loss_obs, cons_res, grad_obs = eval_coupled_model(theta)
        r_log = log_regularization(theta, theta_ref, config.lambda_log)
        objective = loss_obs + r_log + config.lambda_cons * cons_res

        theta_next: list[float] = []
        lr = 0.05 / (1.0 + 0.005 * k)
        for th_m, ref_m, g_m in zip(theta, theta_ref, grad_obs):
            grad_log = 2.0 * config.lambda_log * math.log(th_m / ref_m) / th_m
            candidate = th_m - lr * (g_m + grad_log)
            theta_next.append(max(candidate, 1e-12))

        step_norm = math.sqrt(sum((a - b) ** 2 for a, b in zip(theta_next, theta)))
        obj_delta = abs(objective - prev_obj) if prev_obj is not None else math.inf

        history.append(
            StepRecord(
                iteration=k,
                theta=list(theta),
                objective=objective,
                step_norm=step_norm,
                obj_delta=obj_delta,
                cons_residual=cons_res,
                log_reg=r_log,
            )
        )

        if (
            prev_obj is not None
            and step_norm < config.tol_x
            and obj_delta < config.tol_j
            and cons_res <= config.tol_cons
        ):
            theta = theta_next
            converged = True
            break

        theta = theta_next
        prev_obj = objective

    final_loss, final_cons, _ = eval_coupled_model(theta)
    final_obj = (
        final_loss
        + log_regularization(theta, theta_ref, config.lambda_log)
        + config.lambda_cons * final_cons
    )

    return LoopResult(
        converged=converged,
        iterations=len(history),
        theta_final=theta,
        objective_final=final_obj,
        unconfirmed_vars=unconfirmed,
        validation_issues=[],
        history=history,
    )


if __name__ == "__main__":
    sample_params = [
        ParameterSpec("c_ref", None, "mol*m^-3", "NO_CONFIRMADO"),
        ParameterSpec("lambda_log", 1e-3, "1", "MODELO", min_val=0.0),
        ParameterSpec("lambda_cons", 10.0, "1", "MODELO", min_val=0.0),
    ]
    targets = [0.5, 1.2]

    def demo_model(th: list[float]) -> tuple[float, float, list[float]]:
        loss = 0.5 * sum((a - b) ** 2 for a, b in zip(th, targets))
        cons_res = abs(sum(th) - sum(targets)) * 1e-4
        grad = [(a - b) + 1e-4 * (sum(th) - sum(targets)) for a, b in zip(th, targets)]
        return loss, cons_res, grad

    res = maestro_multiescala(
        params=sample_params,
        theta_init=[1.0, 1.0],
        theta_ref=[1.0, 1.0],
        eval_coupled_model=demo_model,
        config=LoopConfig(max_iter=300, tol_x=1e-7, tol_j=1e-7, tol_cons=1e-6),
    )
    print(f"converged={res.converged}, iters={res.iterations}, obj={res.objective_final:.6e}")
