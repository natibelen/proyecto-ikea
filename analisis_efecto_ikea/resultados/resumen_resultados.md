# Resultados del análisis — Efecto IKEA digital

- Procesamiento: 2026-12-11T03:13:41 · protocolo aplicado: `PROTOCOLO_ANALISIS.md (versión 1.0, 2026-12-02)`.
- Participantes válidos: **30** (construcción 15; observación 15); registros válidos: 180. Detalle de exclusiones en `auditoria/informe_auditoria.md`.

## H1 — ¿Los constructores asignan precios mayores?

| Medida | Valor |
|---|---|
| Media geométrica construcción / observación | 1552 / 2684 CLP |
| Diferencia porcentual (IC 95 %) | -42,2 % (-69,7 a +10,2 %) |
| t de Welch (gl) | -1,77 (20,4) |
| p bilateral | 0,092 |
| d de Cohen (IC 95 %) | -0,65 (-1,38 a 0,09) |
| g de Hedges (IC 95 %) | -0,63 (-1,34 a 0,09) |

**Decisión (regla del protocolo):** `sin_evidencia_suficiente`. No hay evidencia suficiente para H1 (p = 0,092); diferencia -42,2 % (IC 95 % -69,7 % a +10,2 %). Esto no demuestra que el efecto no exista: el IC indica qué tamaños siguen siendo compatibles con los datos.

## H2 — ¿La brecha aumenta con la dificultad?

- **LRT de la interacción** (modelo mixto original): χ²(2) = 2,44, p = 0,296.
- **Contraste de tendencia** (cambio N3 − N1 por persona, Welch): incremento proporcional de la brecha -4,5 % (IC 95 % -25,6 a +22,6 %), t(17,4) = -0,39, p = 0,703.
- Participantes con cambio positivo: construcción 8 de 15; observación 12 de 15.

| Nivel | Brecha construcción vs observación (IC 95 %, descriptivo) |
|---|---|
| 1 | -43,4 % (-70,7 a +9,3 %) |
| 2 | -36,8 % (-65,5 a +16,1 %) |
| 3 | -46,0 % (-73,5 a +10,1 %) |

**Decisión (regla conjunta del protocolo):** `sin_evidencia_suficiente`. Sin evidencia suficiente de que la brecha cambie con la dificultad (LRT p = 0,296; contraste -4,5 % (IC 95 % -25,6 % a +22,6 %), p = 0,703). No demuestra que no exista: el IC indica qué aumentos siguen siendo compatibles con los datos.

Componentes de varianza (ML): σu = 0,811 (entre participantes), σe = 0,283 (dentro de cada participante), ICC = 0,89.

_Signos del modelo:_ Referencias del modelo: construccion, dificultad 1 y collar. Los coeficientes de grupo e interacción están escritos como OBSERVACIÓN − CONSTRUCCIÓN. Brecha (construcción − observación) en log: nivel 1 = −β_obs; nivel k = −(β_obs + β_obs:k). Que la brecha crezca del nivel 1 al 3 equivale a β_obs:3 NEGATIVO. Prima adicional del nivel 3 frente al 1 = exp(−β_obs:3) − 1.

## Influencia de participantes (leave-one-out, descriptivo)

- H1: con todos -42,2 %; al quitar a una persona varía entre -49,3 % y -31,5 %. Participantes cuya exclusión cambia la conclusión: ninguno.
- H2 (contraste): con todos -4,5 %; rango -10,3 % a +2,8 %. Participantes cuya exclusión cambia la conclusión del contraste: ninguno.
- Nadie se excluye por este análisis; solo muestra cuánto dependen las estimaciones de cada persona.

## Cómo leer estos resultados

1. **Magnitud antes que significancia.** Leer cada efecto con su IC 95 %: el valor p no indica cuán grande es el efecto.
2. **No significativo no significa «sin efecto».** Los IC muestran qué tamaños siguen siendo compatibles con los datos.
3. **Potencia limitada.** Con muestras pequeñas solo se detectan efectos grandes (ver `analisis_potencia/`), y un resultado significativo tiende a sobrestimar el tamaño real del efecto.
4. **Variabilidad individual.** Revisar las figuras de puntos y trayectorias: un promedio puede ocultar que solo una parte de las personas sigue el patrón.
5. **Alcance.** Los resultados describen a esta muestra (estudiantes universitarios, joyas digitales, precios hipotéticos, orden fijo de presentación). La comparación entre grupos se apoya en la asignación por número de participante; no se generaliza automáticamente a otras personas, objetos o contextos.
6. **H2 progresiva.** La regla conjunta respalda un aumento entre los extremos; el orden N1 < N2 < N3 se revisa solo de forma descriptiva.

## Archivos

Figuras: `precios_pulseras.png`, `precios_collares.png`, `h1_valoraciones_individuales.png`, `h1_valoraciones_todas.png`, `h2_trayectorias_individuales.png`, `h2_cambio_individual.png`, `diferencia_porcentual_por_dificultad.png`, `influencia_leave_one_out.png`.
Tablas: `descriptivos.csv` (registros), `descriptivos_participantes.csv` (participantes), `precios_geometricos_por_nivel.csv`, `diferencias_porcentuales.csv` (brechas con IC), `valoraciones_por_participante.csv`, `leave_one_out.csv`, `conductual_constructores.csv`, `pruebas_estadisticas.json`.
