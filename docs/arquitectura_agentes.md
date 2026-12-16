# Arquitectura de Agentes, Subagentes y Bots

`[MODELO]` El flujo de desarrollo y verificación del repositorio opera mediante cinco roles coordinados y automatizados mediante `python -m src.bots.auto_pipeline`:

* **`ORQ-01`** (`SUB-ORQ-PLAN`, `SUB-ORQ-AUDIT`): coordinación general en `src/bots/auto_pipeline.py`, control dimensional SI y trazabilidad de evidencias (`[HECHO]`, `[MODELO]`, `[HIPÓTESIS]`, `[NO_CONFIRMADO]`).
* **`QMETA-02`** (`SUB-Q-CIRC`, `SUB-META-WAVE`): definición de Hamiltonianos parametrizados $\hat{H}(\boldsymbol{\theta})$, mitigación ZNE, modelo numérico del CymaQuantum Resonator (ratios `1:1`, `2:3`, `3:4` y cavidad fractal de Sierpinski), espectroscopia cQED ($T(\omega)$, $2g$, $g^{(2)}(0) < 0.5$), ingeniería espectral del efecto Purcell inverso, métricas OAM 6G/7G ($F_{\text{OAM}} > 0.95$, $N_{\text{OAM}} \ge 16$, *crosstalk* $< -14.2\ \text{dB}$) y respuesta compleja $\varepsilon(\omega), \mu(\omega)$.
* **`CHEMBIO-03`** (`SUB-CHEM-KIN`, `SUB-BIO-SENS`): modelos de reacción-difusión 1D/3D, cinética de Arrhenius, transducción logarítmica $S_{\log}$ y validación de fidelidad geométrica en nubes de puntos UE6 ($> 99.9\ \%$).
* **`ALGMATH-04`** (`SUB-ALG-OPT`, `SUB-MATH-ANAL`): bucle `maestro_multiescala`, optimización híbrida, regularización logarítmica y exportación CSV.
* **`BOT-GITHUB-05`** (`SUB-BOT-REPO`, `SUB-BOT-DOC`): auditoría pre-commit (`repo_auditor.py`), detección de duplicados SHA-256, ingesta de fuentes abiertas (OpenAlex CC0 / arXiv) y CI en GitHub Actions.
