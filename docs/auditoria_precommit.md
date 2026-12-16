# Registro de Auditoría Pre-Commit (`SUB-ORQ-AUDIT` + `BOT-GITHUB-05`)

`[MODELO]` Cada revisión previa a `git commit` evalúa 4 bloques obligatorios: `UNIDADES_SI`, `EVIDENCIA`, `ECUACIONES` y `LIMPIEZA_REPO`.

| Bloque | Archivo / Variable | Estado | Acción / Observación |
|---|---|---|---|
| `UNIDADES_SI` | `data/parametros_simbolicos.csv` | `OK` | 30 variables declaran unidad SI o `1` (adimensional), sin duplicados. |
| `EVIDENCIA` | `docs/*.md`, `README.md`, `data/*.csv` | `OK` | Uso estricto de `[HECHO]`, `[MODELO]`, `[HIPÓTESIS]`, `[NO_CONFIRMADO]`. |
| `ECUACIONES` | `docs/documento_tecnico_base.md` | `OK` | Delimitadores LaTeX válidos, ZNE, Lindblad, reacción-difusión y OAM 6G/7G. |
| `LIMPIEZA_REPO` | Árbol completo | `OK` | Sin archivos temporales, sin `.env` real, sin duplicados exactos y fuentes abiertas verificadas. |

* **Veredicto actual:** `PASS`
* **Comando de verificación:** `python3 src/bots/repo_auditor.py` y `python3 -m unittest discover -s tests -v`
* **Parámetros pendientes de validación experimental/hardware:** `[NO_CONFIRMADO: QUANTUM_TARGET_BACKEND]`, `[NO_CONFIRMADO: MAX_QUBITS]`, `[NO_CONFIRMADO: SHOTS_PER_EVAL]`, `[NO_CONFIRMADO: n_q]`, `[NO_CONFIRMADO: LOD]`, `[NO_CONFIRMADO: T_2]`, `[NO_CONFIRMADO: k_r]`, `[NO_CONFIRMADO: T_loc]`, `[NO_CONFIRMADO: c_a]`, `[NO_CONFIRMADO: \gamma_k]`.
