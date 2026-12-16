# Proyecto Cuántico-Multiescala

Marco científico y computacional que acopla **nanotecnología**, **metamateriales**, **química reactiva**, **biología/biosensado**, **mecánica cuántica** y **algoritmos híbridos** sobre escalas logarítmicas y variable compleja.

> **Modo de ejecución:** Simulación / híbrido (`QUANTUM_BACKEND_MODE=simulator`, `[NO_CONFIRMADO: QUANTUM_TARGET_BACKEND]`).  
> **Autoría y base conceptual:** Lázaro López Paz (El Prat de Llobregat, Barcelona, España) — Ecosistema Cuántico-Fractal (Protocolo Barcelona 2026).

## Criterio de Evidencia y Rigor Científico

Todo el contenido técnico, ecuaciones y parámetros de este repositorio se clasifica estrictamente en cuatro niveles:

* **`[HECHO]`**: principios físicos, matemáticos o resultados teóricos establecidos.
* **`[MODELO]`**: formulación matemática, simulación o arquitectura propuesta pendiente de validación experimental integrada.
* **`[HIPÓTESIS]`**: acoplamiento o desempeño esperado sujeto a verificación empírica.
* **`[NO_CONFIRMADO: <variable>]`**: parámetro físico, biológico o de hardware cuántico sin medición verificada asignada todavía.

## Arquitectura de Agentes y Bots

* **`ORQ-01`** (`SUB-ORQ-PLAN`, `SUB-ORQ-AUDIT`): coordinación, control de unidades SI y trazabilidad de evidencias.
* **`QMETA-02`** (`SUB-Q-CIRC`, `SUB-META-WAVE`): Hamiltonianos parametrizados $\hat{H}(\boldsymbol{\theta})$, mitigación ZNE, métricas OAM 6G/7G ($F_{\text{OAM}} > 0.95$, $\ge 16$ estados) y respuesta electromagnética compleja $\varepsilon(\omega), \mu(\omega)$.
* **`CHEMBIO-03`** (`SUB-CHEM-KIN`, `SUB-BIO-SENS`): reacción-difusión, catálisis y transducción logarítmica en biosensores.
* **`ALGMATH-04`** (`SUB-ALG-OPT`, `SUB-MATH-ANAL`): optimización híbrida cuántico-clásica, `maestro_multiescala`, regularización logarítmica y estabilidad espectral.
* **`BOT-GITHUB-05`** (`SUB-BOT-REPO`, `SUB-BOT-DOC`): higiene de archivos, ausencia de duplicados, auditoría de fuentes abiertas y validación pre-commit.

## Estructura del Repositorio

* `.github/workflows/`: integración continua automatizada (`ci.yml`).
* `docs/`: memoria técnica exportable a PDF, arquitectura del enjambre y registro de auditoría.
* `src/`: módulos de núcleo cuántico, modelos acoplados, algoritmos híbridos/multiescala y bots de auditoría/ingesta abierta.
* `data/`: tabla canónica de variables simbólicas, unidades SI y estado de confirmación.
* `tests/`: verificación automatizada de estructura, modelos físicos/OAM, `maestro_multiescala`, ingesta abierta y auditoría pre-commit.

## Validación Rápida Pre-Commit

```bash
python3 src/bots/repo_auditor.py
python3 -m unittest discover -s tests -v
# Opcional con pytest instalado:
PYTHONPATH=. pytest -q
```
