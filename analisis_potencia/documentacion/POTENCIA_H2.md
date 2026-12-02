# Potencia y sensibilidad de H2 (simulación Monte Carlo)

**Versión 2 · 2 de diciembre de 2026.** Esta versión reemplaza a la del 26 de noviembre, que evaluaba solo la LRT. Ahora se evalúa la **regla conjunta de decisión** del protocolo definitivo (`analisis_efecto_ikea/PROTOCOLO_ANALISIS.md`). Los resultados de la versión anterior se conservan en `resultados/h2/archivo_2026-11-26_solo_LRT/` y la nueva corrida los reproduce exactamente (sección 2).

**H2:** la diferencia de valoración entre constructores y observadores aumenta con la dificultad.

**En una línea:**
- Con 15 participantes por grupo (90 registros por grupo), la regla conjunta detecta con 80 % de probabilidad una interacción de alrededor de **1,15 veces la variabilidad de los precios dentro de cada persona**. Eso equivale a una prima adicional de **+19 %, +33 % o +58 %**, según esa variabilidad sea baja, media o alta.
- En todos los escenarios estudiados, incluidos los que violan los supuestos del modelo, la regla mantiene los **falsos positivos en 0,6–2,9 %**.

> Todo es simulado: no se lee ningún dato de participantes ni se usa ningún efecto observado. Cada persona aporta 6 registros correlacionados; **los registros nunca se tratan como observaciones independientes**.

---

## 1. Qué se simula

1. Se generan experimentos ficticios con la estructura real:
   - 2 grupos, 3 niveles y 2 joyas, con 6 respuestas por persona;
   - un nivel general de precios propio de cada persona (intercepto aleatorio, σu);
   - opcionalmente, diferencias personales en la reacción a la dificultad (σs);
   - variabilidad dentro de la persona (σe).
2. A cada experimento se le aplica el **mismo procedimiento** que se usará con los datos reales:
   - la **LRT** del modelo mixto original (χ², 2 gl);
   - el **contraste de tendencia**: Welch sobre sᵢ = media(N3) − media(N1);
   - la **regla conjunta**: H2 respaldada si la LRT tiene p < 0,05 Y el contraste tiene p < 0,05 con estimación > 0.
3. La **potencia** es el porcentaje de experimentos en que la regla respalda H2 cuando la interacción existe. Los **falsos positivos** son ese mismo porcentaje cuando la interacción no existe.

**Nivel nominal de la regla conjunta.** La regla solo puede respaldar H2 en una dirección (la brecha *crece*). Como exige un contraste bilateral con p < 0,05 y estimación positiva, su tasa nominal de falsos positivos es **≤ 2,5 %**: la mitad del 5 % bilateral. La LRT sola tiene un nominal de 5 %, pero no indica la dirección.

## 2. Verificaciones

| Verificación | Resultado |
|---|---|
| **Reproducibilidad tras reorganizar las carpetas** (misma semilla, 378 escenarios × 5.000 simulaciones) | La diferencia máxima con la versión anterior es **0,0000** en la LRT, la F y el contraste (`reproducibilidad_archivo_anterior.json`) |
| **Versión rápida frente a las funciones reales del análisis** (`modelo_mixto` y `contraste_tendencia`; 2.333 experimentos) | Diferencia máxima en χ²: 5×10⁻⁶. Diferencia máxima en la estimación: 5×10⁻⁶. **Las mismas decisiones en el 100 %**, tanto en la LRT como en la regla conjunta. 0 ajustes sin convergencia (`validacion_modelo_real.json`) |
| Tasas obtenidas con las funciones reales (n = 15, σe media) | Sin interacción: LRT 6,4 % [5,0–8,1], regla conjunta **0,9 %** [0,5–1,7]. Con σs = 0,10: LRT 9,0 % [7,4–10,9], regla **2,0 %** [1,3–3,1]. Con Δ = 0,20: LRT 49,5 %, regla 45,6 % |
| **Solución analítica** (t y F no centrales; `analitico_*.csv`) | Coincide con la simulación. Por ejemplo, para el escenario medio con Δ = 0,20: 31 por grupo con F y LRT (simulación: 31) y 26 con el contraste (simulación de la tendencia sola: 26) |

## 3. Parámetros (`h2/potencia_h2/escenarios.py`)

Todo está en ln(precio). Una diferencia de 0,10 equivale a ~10,5 %.

| Parámetro | Valores | Significado |
|---|---|---|
| Δ | 0 a 0,70 | Cuánto mayor es la brecha constructor − observador en el nivel difícil que en el fácil. **Prima adicional** = 100·(e^Δ − 1). Por ejemplo, Δ = 0,20 → +22 % |
| σe | 0,15 / 0,25 / 0,40 | Inconsistencia de una persona entre valoraciones (±16 / ±28 / ±49 %). **Es lo que más determina la potencia.** No se conoce; son supuestos |
| σu | 0,70 | Diferencias entre personas en su nivel de precios. No afecta a H2: se cancela dentro de cada persona |
| σs | 0 / 0,10 (robustez: 0,20) | Diferencias personales en la reacción a la dificultad. El modelo mixto no las incluye |
| n por grupo | 10–100 | 15 = plan; 30 = capacidad del rango de números. Registros = 12 × n |
| Simulaciones | 5.000 por escenario, semilla 20261126 | El error Monte Carlo es ≤ ±1,4 puntos (IC de Wilson en todas las tablas) |

## 4. Falsos positivos: ¿se resolvió el problema?

**Sin interacción real** (tabla `error_tipo1.csv`; rangos que cubren los tres σe y todos los n):

| Estructura real de los datos | LRT sola (nominal 5 %) | F exacta | Tendencia bilateral (nominal 5 %) | **Regla conjunta (nominal ≤ 2,5 %)** |
|---|---|---|---|---|
| Todas las personas reaccionan igual (σs = 0) | 4,5–6,0 % (n = 15: 5,7–6,0) | 4,4–5,6 % | 4,5–5,8 % | **1,0–1,5 %** |
| Las personas reaccionan distinto (σs = 0,10) | **5,9–13,6 %** | 5,7–13,0 % | 4,3–5,8 % | **1,5–2,9 %** (límite superior del IC: 3,4 %) |

**Robustez:** supuestos que el modelo no cumple (tabla `robustez.csv`, figura `robustez_error_tipo1_n15.png`; n = 15 y 30, tres σe):

| Escenario | LRT sola | Regla conjunta |
|---|---|---|
| Supuestos cumplidos | 4,7–5,8 % | 1,1–1,3 % |
| Reacción individual distinta, σs = 0,10 | 6,3–13,1 % | 1,4–2,6 % |
| Reacción individual fuerte, σs = 0,20 | 9,0–22,0 % | 2,4–2,8 % |
| Residuos con colas pesadas (t₃) | 4,7–5,2 % | 0,8–1,3 % |
| Precios redondeados (1.000, 1.500, 850…) | 4,7–6,0 % | 1,2–1,7 % |
| Grupos desiguales (observadores = 2/3) | 5,0–6,0 % | 0,9–1,5 % |
| Observadores más variables (×1,6) y menos numerosos | 8,7–10,1 % | 1,6–1,9 % |
| Constructores más variables y más numerosos | 2,8–3,3 % | 0,6–0,9 % |
| Muestra muy pequeña (8 por grupo) | 5,8–6,2 % | 1,0–1,3 % |
| Combinado (σs 0,10 + t₃ + redondeo) | 6,5–12,3 % | 1,5–2,8 % |

**Lectura honesta:**
- **El problema de la LRT sola sigue existiendo.**
  - Es algo liberal con muestras pequeñas (~6 %).
  - Llega a 9–22 % cuando las personas reaccionan distinto a la dificultad o cuando el grupo más pequeño es el más variable.
  - Por eso la LRT **no** se usa sola para decidir.
- **La regla conjunta lo controla** en todos los escenarios estudiados: el máximo observado es 2,9 %, cerca de su nominal de 2,5 %.
  - La protección viene del contraste direccional. Como se calcula con un valor por persona y usa Welch, no depende de que todos reaccionen igual a la dificultad ni de que las varianzas sean iguales.
  - La regla no puede dar más falsos positivos que ese contraste, porque lo exige.
- **Lo que no se demostró:**
  - Estos escenarios son los que se probaron; no cubren todas las violaciones posibles.
  - En particular, no se simularon efectos de orden o anclaje que actúen distinto en cada grupo. Esos efectos se mezclarían con la interacción y ninguna prueba los separa, porque el orden de presentación es fijo.

## 5. Sensibilidad: qué interacción se puede detectar

**Prima adicional mínima detectable con 80 % de potencia** (tabla `sensibilidad_mde.csv`, figura `sensibilidad_mde_vs_n.png`; modelo correcto):

| n por grupo | Personas | Registros | Regla conjunta: σe 0,15 / 0,25 / 0,40 | LRT sola: σe 0,15 / 0,25 / 0,40 |
|---|---|---|---|---|
| 10 | 20 | 120 | +24 / +43 / +77 % | +23 / +41 / +74 % |
| **15** | **30** | **180** | **+19 / +33 / +58 %** | +19 / +32 / +57 % |
| 20 | 40 | 240 | +16 / +28 / +49 % | +16 / +28 / +48 % |
| 25 | 50 | 300 | +14 / +25 / +43 % | +14 / +25 / +42 % |
| **30** | **60** | **360** | **+13 / +22 / +38 %** | +13 / +22 / +37 % |
| 40 | 80 | 480 | +11 / +19 / +32 % | +11 / +19 / +32 % |
| 50 | 100 | 600 | +10 / +17 / +29 % | +10 / +17 / +28 % |
| 60 | 120 | 720 | +9 / +15 / +26 % | +9 / +15 / +26 % |

En unidades de σe: con 15 por grupo se detecta Δ ≈ **1,15 σe**, y con 30, Δ ≈ **0,81 σe**. La regla conjunta cuesta muy poca potencia frente a la LRT sola (≤ 1–3 puntos en el efecto detectable) y, a cambio, comprueba la dirección y controla los falsos positivos.

**Potencia y n necesario con la regla conjunta** (`principal.csv`, `n_requerido.csv`; σs = 0):

| Δ (prima adicional) | Potencia con 15 (σe 0,15 / 0,25 / 0,40) | Potencia con 30 | n por grupo para 80 % (personas totales = 2n; registros = 12n) |
|---|---|---|---|
| 0,10 (+11 %) | 33 / 13 / 6 % | 62 / 24 / 10 % | 46 / >100 / >100 |
| 0,15 (+16 %) | 68 / 27 / 10 % | 95 / 51 / 21 % | 20 / 55 / >100 |
| 0,20 (+22 %) | 91 / 45 / 19 % | 100 / 79 / 37 % | ≤15 / 32 / 79 |
| 0,25 (+28 %) | — | — | ≤15 / 21 / 52 |
| 0,30 (+35 %) | 100 / 83 / 41 % | 100 / 99 / 73 % | ≤15 / ≤15 / 36 |

Según el cálculo analítico (`analitico_n_requerido.csv`), los «>100» del escenario medio con Δ = 0,10 corresponden a unas **121 personas por grupo con la LRT y 100 con el contraste**. Es decir, unas 200–240 personas (1.200–1.450 registros). Ese es el origen de la cifra «más de 200 participantes»: son **personas**, y el cálculo ya usa las seis valoraciones de cada una.

**Potencia cuando se violan supuestos** (Δ = 0,20, σe media, n = 15; tabla `robustez.csv`):

| Escenario | Potencia de la regla conjunta |
|---|---|
| Referencia | 46 % |
| Colas pesadas | 51 % |
| Precios redondeados | 43 % |
| Grupos desiguales (15 + 10) | 36 % |
| σs = 0,10 | 36 % |
| σs = 0,20 | 21 % |
| Observadores más variables y menos numerosos | 21 % |
| 8 por grupo | 24 % |

Cuando las personas reaccionan distinto a la dificultad, la potencia real **baja**. La LRT sola parece más potente en esos escenarios, pero esa «potencia» está inflada por sus falsos positivos.

## 6. Patrones de interacción

Figura `patrones_interaccion_n30.png`. Δ = 0,20, σe media, 30 por grupo:

| Patrón real | LRT sola significativa | Regla conjunta: H2 respaldada | Regla + brechas ordenadas N1 < N2 < N3 |
|---|---|---|---|
| La brecha crece (H2) | 80 % | **79 %** | 73 % |
| La brecha se achica (contradice H2) | **80 %** | **0 %** | 0 % |
| Sube solo en el nivel medio (no es H2) | **91 %** | 2 % | 0 % |

La regla distingue H2 de los patrones que no la respaldan. Cuando H2 es verdadera con un crecimiento lineal, en ~6 de cada 100 experimentos las brechas *estimadas* no quedan ordenadas por puro ruido. En esos casos el protocolo informa un «respaldo parcial (extremos)».

## 7. Limitaciones

- **σe no se conoce.** Todas las cifras dependen de este supuesto. Con los datos reales se puede *describir* σe (componentes de varianza) para saber en qué escenario se está. **No se debe** calcular la «potencia observada» con el efecto estimado (Hoenig y Heisey, 2001).
- **Patrón lineal.** El crecimiento simulado es parejo: la mitad del aumento ocurre en el nivel medio. Otros patrones crecientes tienen otra potencia.
- **Orden fijo.** No se simularon efectos de orden ni de anclaje que difieran entre los grupos.
- **Grilla.** Los valores de «n necesario» se interpolan. «≤15» significa que basta con 15; «>100», que no se alcanzó dentro de la grilla. El cálculo analítico da el valor exacto bajo los supuestos.
- **Potencia con 15 por grupo:** H2 solo tiene potencia suficiente para interacciones grandes. Un resultado no significativo no será evidencia de que no exista una interacción.

## 8. Archivos

| Archivo (en `resultados/h2/`) | Contenido |
|---|---|
| `principal.csv` | Potencia de todas las pruebas por n × Δ × σe × σs, con IC de Wilson |
| `fina.csv`, `sensibilidad_mde.csv` | Curvas finas y efecto mínimo detectable para n = 10–60, con personas y registros totales |
| `n_requerido.csv` | n para 80 % (LRT, tendencia y regla conjunta), con personas, registros y ajuste por pérdida |
| `error_tipo1.csv` | Falsos positivos de cada prueba y de la regla conjunta |
| `robustez.csv` | Falsos positivos y potencia con supuestos violados |
| `patrones.csv` | Distinción entre patrones de interacción |
| `analitico_n_requerido.csv`, `analitico_mde.csv` | Cálculo analítico de control |
| `validacion_modelo_real.json` | Comparación con las funciones reales del análisis |
| `reproducibilidad_archivo_anterior.json` | Comparación con la corrida del 26-11-2026 |
| `parametros.json` | Parámetros exactos de la corrida |

Las figuras están en `figuras/h2/`.

## Referencias

- Arend, M. G., y Schäfer, T. (2019). Statistical power in two-level models: A tutorial based on Monte Carlo simulation. *Psychological Methods, 24*(1), 1–19.
- Barr, D. J., Levy, R., Scheepers, C., y Tily, H. J. (2013). Random effects structure for confirmatory hypothesis testing: Keep it maximal. *Journal of Memory and Language, 68*(3), 255–278.
- Hoenig, J. M., y Heisey, D. M. (2001). The abuse of power: The pervasive fallacy of power calculations for data analysis. *The American Statistician, 55*(1), 19–24.
- Kumle, L., Võ, M. L.-H., y Draschkow, D. (2021). Estimating power in (generalized) linear mixed models: An open introduction and tutorial in R. *Behavior Research Methods, 53*(6), 2528–2543.
- Lakens, D. (2022). Sample size justification. *Collabra: Psychology, 8*(1), 33267.
- Luke, S. G. (2017). Evaluating significance in linear mixed-effects models in R. *Behavior Research Methods, 49*(4), 1494–1502.
- Morris, T. P., White, I. R., y Crowther, M. J. (2019). Using simulation studies to evaluate statistical methods. *Statistics in Medicine, 38*(11), 2074–2102.
- Pinheiro, J. C., y Bates, D. M. (2000). *Mixed-effects models in S and S-PLUS*. Springer.
- Zyskind, G. (1967). On canonical forms, non-negative covariance matrices and best and simple least squares linear estimators in linear models. *The Annals of Mathematical Statistics, 38*(4), 1092–1109.
