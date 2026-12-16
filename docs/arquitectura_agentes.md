# Arquitectura de Agentes, Subagentes y Bots

`[MODELO]` El flujo de desarrollo y verificación del repositorio opera mediante cinco roles coordinados:

* **`ORQ-01`** (`SUB-ORQ-PLAN`, `SUB-ORQ-AUDIT`): coordinación general, control dimensional SI y trazabilidad de evidencias (`[HECHO]`, `[MODELO]`, `[HIPÓTESIS]`, `[NO_CONFIRMADO]`).
* **`QMETA-02`** (`SUB-Q-CIRC`, `SUB-META-WAVE`): definición de Hamiltonianos parametrizados $\hat{H}(\boldsymbol{\theta})$, mitigación ZNE, métricas OAM 6G/7G ($F_{\text{OAM}} > 0.95$, $N_{\text{OAM}} \ge 16$) y respuesta compleja $\varepsilon(\omega), \mu(\omega)$.
* **`CHEMBIO-03`** (`SUB-CHEM-KIN`, `SUB-BIO-SENS`): modelos de reacción-difusión 1D/3D, cinética de Arrhenius y transducción logarítmica $S_{\log}$.
* **`ALGMATH-04`** (`SUB-ALG-OPT`, `SUB-MATH-ANAL`): bucle `maestro_multiescala`, optimización híbrida y regularización logarítmica.
* **`BOT-GITHUB-05`** (`SUB-BOT-REPO`, `SUB-BOT-DOC`): auditoría pre-commit, detección de duplicados SHA-256, ingesta de fuentes abiertas (OpenAlex CC0 / arXiv) y CI en GitHub Actions.
