# Protocolo estadístico definitivo — Efecto IKEA digital

| | |
|---|---|
| **Versión** | 1.0 |
| **Fecha de fijación** | 2 de diciembre de 2026 |
| **Estado** | Fijado **antes** de ejecutar las pruebas inferenciales sobre los datos reales. A esta fecha, el código solo se ha ejecutado con datos sintéticos. |
| **Implementación** | `analizar.py` y el paquete `ikea_analisis/` (constante `PROTOCOLO` en `analizar.py`) |

Cualquier cambio posterior a este protocolo debe registrarse como una nueva versión, con su fecha y justificación, **indicando si se hizo antes o después de ver los resultados**. Los análisis que no figuran aquí se informarán como exploratorios.

---

## 1. Hipótesis (sin cambios)

- **H1:** los constructores asignan precios mayores que los observadores.
- **H2:** la diferencia de valoración entre constructores y observadores aumenta con la dificultad (nivel 1 < nivel 2 < nivel 3).

La dificultad está definida por diseño, según la complejidad de los patrones. No se valida estadísticamente.

## 2. Datos y unidad de análisis

- **Entrada:** uno o varios CSV exportados por la aplicación, con las columnas `participant_id`, `session_code`, `group`, `es_demo`, `order`, `object_type`, `difficulty`, `price_clp`, `build_time_s`, `response_time_s`, `errors`, `removals`, `completed` y `timestamp`. Son obligatorias `session_code`, `group`, `object_type`, `difficulty` y `price_clp`.
- **Estructura:**
  - Cada participante aporta 6 valoraciones: pulsera y collar en los niveles 1, 2 y 3.
  - Las 6 valoraciones de una persona **no son independientes**. Por eso H1 usa un valor por persona y H2 usa un modelo con intercepto aleatorio por persona y un contraste calculado con un valor por persona.
- **Escala:** todas las pruebas usan ln(precio), el logaritmo natural. Una diferencia *x* en logaritmo equivale a una diferencia de precios de 100·(eˣ − 1) %.
- **Fuera del análisis:**
  - El tiempo de respuesta (`response_time_s`): no aparece en los datos procesados, las tablas ni los gráficos.
  - Las variables conductuales (tiempo de construcción, errores, retiros): solo se describen (sección 9).

## 3. Validación y exclusión (`ikea_analisis/carga.py`)

Los CSV originales solo se leen; nunca se modifican. Cada registro original queda en **una sola** categoría, evaluadas en este orden:

1. **`excluido_demo`:** `es_demo = 1`. En modo `--demo` ocurre lo inverso: se ignoran los registros reales.
2. **`excluido_no_completado`:** la columna `completed` existe y no vale 1.
3. **`fila_invalida`:** algún campo no es válido:
   - `group` distinto de `construccion` u `observacion`;
   - `object_type` distinto de `pulsera` o `collar`;
   - `difficulty` distinta de 1, 2 o 3;
   - precio no numérico, no entero o fuera del rango 1–1.000.000 CLP;
   - código con formato inválido, o número fuera de los rangos 1–60.
4. **`fila_duplicada`:** copia exacta de un registro ya contado, por ejemplo por exportaciones acumuladas. La clave es: código, `participant_id`, grupo, joya, nivel y precio.
5. **`sesion_excluida`:** el registro es válido, pero se excluye su sesión completa. Motivos, en orden de prioridad:
   1. el número aparece con más de un `participant_id`;
   2. la sesión mezcla ambos grupos;
   3. el grupo no corresponde al rango del número (1–30 construcción; 31–60 observación);
   4. una joya tiene más de una valoración distinta;
   5. la sesión está incompleta: no tiene los 6 modelos válidos.
6. **`valido`:** el registro entra al análisis.

**Normalizaciones de formato:** se quitan espacios, se unifican mayúsculas y minúsculas, se quitan ceros a la izquierda (`05` → `5`) y se interpreta el punto de miles (`1.000` → 1000). Se registran registro por registro y no cambian ningún valor.

**Valores extremos:**
- **No se excluye ningún valor por su magnitud.**
- Los precios con |z modificado| > 3,5 sobre ln(precio), calculado dentro de cada tipo de joya, solo se informan, para revisar posibles errores de tipeo.
- Un precio solo se corregiría o excluiría si hubiera constancia de un error de registro. Eso exigiría una nueva versión de este protocolo.

**Auditoría:** cada ejecución escribe `auditoria/informe_auditoria.md` y, con el detalle, `registros.csv`, `sesiones.csv`, `valores_extremos.csv` y `resumen_auditoria.json`.

## 4. Variables por participante

Para el participante *i*:

- media_logᵢ = promedio de sus 6 ln(precio). Es la variable de H1.
- log_nₖ,ᵢ = [ln(pulsera nivel k) + ln(collar nivel k)] / 2, para k = 1, 2, 3.
- sᵢ = log_n₃,ᵢ − log_n₁,ᵢ: cambio individual entre el nivel fácil y el difícil. Es la variable del contraste de H2.

## 5. Descriptivos

- **Por registro** (`descriptivos.csv`): para cada combinación grupo × joya × nivel, n de participantes y de registros, media, mediana, DE, mínimo, máximo y media geométrica, en CLP.
- **Por participante** (`descriptivos_participantes.csv`): precio geométrico de cada persona, exp(media_logᵢ), resumido por grupo.
- **Por nivel** (`precios_geometricos_por_nivel.csv`): media geométrica por grupo y nivel, combinando pulsera y collar.

## 6. H1: constructores frente a observadores

**Prueba:** t de Welch **bilateral** sobre media_logᵢ.

- Diferencia: D = m_C − m_O.
- Error estándar: EE = √(s_C²/n_C + s_O²/n_O).
- Estadístico: t = D / EE.
- Grados de libertad (Welch–Satterthwaite): gl = EE⁴ / [ (s_C²/n_C)²/(n_C − 1) + (s_O²/n_O)²/(n_O − 1) ].
- IC 95 % de D: D ± t₀,₉₇₅(gl)·EE.

**Diferencia porcentual:** 100·(e^D − 1), con IC 95 % = 100·(e^(límite) − 1).

**Tamaño del efecto:**

| Medida | Fórmula |
|---|---|
| d de Cohen | d = D / s_p, con s_p² = [(n_C − 1)s_C² + (n_O − 1)s_O²] / (n_C + n_O − 2) |
| g de Hedges | g = J·d, con J = Γ(ν/2) / [√(ν/2)·Γ((ν − 1)/2)] y ν = n_C + n_O − 2 (≈ 1 − 3/(4ν − 1)) |
| IC 95 % de d | inversión de la t no central: t_obs = d·√(n_C·n_O/(n_C + n_O)), gl = ν; se buscan λ_inf y λ_sup con P(T ≤ t_obs \| λ) = 0,975 y 0,025, y d = λ / √(n_C·n_O/(n_C + n_O)) (Steiger y Fouladi, 1997) |
| IC 95 % de g | J × IC(d) |

**Coherencia de las varianzas:**
- El valor p y el IC de la diferencia no suponen varianzas iguales (Welch).
- d y g usan la DE conjunta. Con grupos del mismo tamaño, esa DE es la misma que la DE promedio √((s_C² + s_O²)/2).
- Se informa la razón de varianzas. Si los grupos quedan desiguales y la razón se aleja mucho de 1, d y g deben leerse como aproximados.

**Regla de decisión H1:**

| Resultado | Código |
|---|---|
| p < 0,05 y D > 0 | `respaldo` |
| p < 0,05 y D < 0 | `direccion_opuesta` |
| En otro caso | `sin_evidencia_suficiente` (no demuestra que el efecto no exista) |

## 7. H2: la brecha según la dificultad

### 7.1 Prueba original (se mantiene)

Modelo lineal mixto de ln(precio), ajustado por máxima verosimilitud (ML, `reml=False`) con intercepto aleatorio por participante:

- Sin interacción: `log_precio ~ C(group) + C(difficulty) + C(object_type)`
- Con interacción: `log_precio ~ C(group) * C(difficulty) + C(object_type)`

La **LRT** es χ² = 2·(ℓ₁ − ℓ₀), con 2 gl.

**Signos:** las categorías de referencia son construcción, nivel 1 y collar. Por eso los coeficientes de grupo y de interacción expresan **observación − construcción**:

- brecha₁ = −β_obs
- brechaₖ = −(β_obs + β_obs:k)
- Que la brecha crezca del nivel 1 al 3 equivale a **β_obs:3 < 0**.

Se informan:
- coeficientes con EE e IC de Wald;
- las brechas que implica el modelo;
- los componentes de varianza σu² (entre personas) y σe² (dentro de cada persona), y ICC = σu²/(σu² + σe²).

### 7.2 Contraste direccional de tendencia

- Prueba: t de Welch bilateral sobre sᵢ.
- Estimación: Δ̂ = s̄_C − s̄_O, que es cuánto aumenta la brecha entre el nivel 1 y el 3, en logaritmo.
- **Incremento proporcional de la brecha:** 100·(e^Δ̂ − 1), con IC 95 % de Welch.
- En el diseño balanceado, Δ̂ coincide con −β_obs:3 del modelo mixto. Su error estándar, en cambio, se calcula con la variación real de los sᵢ, por lo que no supone que todas las personas reaccionen igual a la dificultad.
- Con tres niveles equiespaciados, los pesos de este contraste lineal son (−1, 0, +1): el nivel 2 recibe peso 0, como en cualquier contraste lineal de tendencia.

### 7.3 Regla conjunta de decisión H2

> **H2 se respalda solo si (a) la LRT tiene p < 0,05 Y (b) el contraste de tendencia tiene p < 0,05 con Δ̂ > 0.**

**Revisión descriptiva de la progresividad:** se comprueba si las brechas estimadas siguen N1 < N2 < N3. **No se agregan pruebas por nivel.**

| Situación | Código | Cómo se informa |
|---|---|---|
| Regla cumplida y brechas ordenadas | `respaldo` | «Los datos respaldan H2 en esta muestra». El orden es descriptivo: los incrementos entre niveles consecutivos no se contrastaron. |
| Regla cumplida, brechas no ordenadas | `respaldo_parcial_extremos` | Aumento entre los extremos. **No** se afirma un crecimiento progresivo ni un respaldo completo de H2. |
| LRT significativa, contraste no significativo o negativo | `cambio_no_predicho` | La brecha cambia, pero no como predice H2. Se describe el patrón. |
| LRT no significativa, contraste significativo y positivo | `no_concluyente` | La regla no se cumple. |
| Ninguna significativa | `sin_evidencia_suficiente` | Se informa el IC del incremento; no se concluye que no exista. |

**Por qué se usa la regla conjunta:**
- La LRT sola no indica la dirección: también es significativa si la brecha se achica.
- Además, con muestras pequeñas o con diferencias individuales en la reacción a la dificultad, la LRT produce más falsos positivos de lo nominal.
- Como la regla exige además el contraste direccional, que se calcula con un valor por persona, sus falsos positivos no superan ~2,5 % (una sola dirección). La verificación por simulación está en `../analisis_potencia/`.

### 7.4 Brechas por nivel (descriptivo)

Para cada nivel k se calcula la diferencia de medias de log_nₖ (construcción − observación) con su IC 95 % de Welch, expresada en %. Estos IC describen la incertidumbre de cada brecha; **no son pruebas por nivel**. Que una brecha sea significativa en un nivel y no en otro no demuestra una interacción (Gelman y Stern, 2006).

## 8. Variabilidad individual e influencia (descriptivo)

**Figuras:**
- `h1_valoraciones_individuales.png`: un punto por persona, con la media geométrica y su IC.
- `h2_trayectorias_individuales.png`: una línea por persona a través de los tres niveles.
- `h2_cambio_individual.png`: el cambio sᵢ de cada persona, con la media y su IC.
- `diferencia_porcentual_por_dificultad.png`: la brecha por nivel con su IC.

**Leave-one-out:** se recalculan la diferencia de H1 y el contraste de H2 quitando a una persona cada vez. Se informa el rango de estimaciones y qué personas, al quitarlas, cambian la conclusión (p < 0,05 con estimación positiva). **No se usa para excluir a nadie.**

## 9. Medidas conductuales (secundarias, descriptivas)

Una sola tabla, `conductual_constructores.csv`, solo para constructores, por nivel:
- mediana y cuartiles del tiempo de construcción;
- media de errores y de retiros, y porcentaje de registros con al menos uno.

No incluye pruebas ni correlaciones con el precio. No valida la dificultad: más tiempo no implica necesariamente más esfuerzo, y el orden fijo mezcla el nivel con la práctica.

## 10. Lo que no se hará

- Calcular la potencia «observada» con los efectos estimados.
- Cambiar a pruebas unilaterales u otras pruebas después de ver los datos.
- Hacer pruebas de significancia por nivel para sostener H2.
- Excluir valores extremos o participantes influyentes sin un error documentado.
- Correlacionar las medidas conductuales con los precios.
- Agregar covariables o hipótesis.

## 11. Criterios de interpretación

1. Informar **dirección, magnitud (en %) e IC 95 %** junto al valor p. La magnitud se lee en el IC, no en el valor p.
2. Un resultado no significativo es **ausencia de evidencia**, no evidencia de ausencia: el IC muestra qué efectos siguen siendo compatibles con los datos.
3. **Potencia limitada.** Con unos 15 por grupo solo se detectan efectos grandes (ver `../analisis_potencia/README.md`). Un resultado significativo con poca potencia tiende a **sobrestimar** el efecto (Gelman y Carlin, 2014).
4. Cada conclusión de grupo se acompaña de lo que muestran las figuras individuales y el leave-one-out.
5. **Alcance:** las conclusiones valen para esta muestra (estudiantes universitarios de 18 a 35 años, joyas digitales, precios hipotéticos sin pago real y orden de presentación fijo). La comparación causal se limita a la manipulación construir/observar, y no se generaliza automáticamente.
6. Pueden mencionarse brevemente factores no medidos, como las preferencias estéticas o la familiaridad con la joyería, sin analizarlos.

## Referencias

- Gelman, A., y Carlin, J. (2014). Beyond power calculations: Assessing Type S and Type M errors. *Perspectives on Psychological Science, 9*(6), 641–651.
- Gelman, A., y Stern, H. (2006). The difference between "significant" and "not significant" is not itself statistically significant. *The American Statistician, 60*(4), 328–331.
- Hedges, L. V. (1981). Distribution theory for Glass's estimator of effect size and related estimators. *Journal of Educational Statistics, 6*(2), 107–128.
- Iglewicz, B., y Hoaglin, D. C. (1993). *How to detect and handle outliers*. ASQC Quality Press.
- Steiger, J. H., y Fouladi, R. T. (1997). Noncentrality interval estimation and the evaluation of statistical models. En L. L. Harlow, S. A. Mulaik y J. H. Steiger (Eds.), *What if there were no significance tests?* (pp. 221–257). Erlbaum.
- Delacre, M., Lakens, D., y Leys, C. (2017). Why psychologists should by default use Welch's t-test instead of Student's t-test. *International Review of Social Psychology, 30*(1), 92–101.
- Barr, D. J., Levy, R., Scheepers, C., y Tily, H. J. (2013). Random effects structure for confirmatory hypothesis testing: Keep it maximal. *Journal of Memory and Language, 68*(3), 255–278.
- Abelson, R. P., y Prentice, D. A. (1997). Contrast tests of interaction hypotheses. *Psychological Methods, 2*(4), 315–328.
