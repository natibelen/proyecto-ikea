# Análisis experimental — Efecto IKEA digital

Análisis de las valoraciones monetarias (H1 y H2) a partir de los CSV exportados por la aplicación. El **protocolo estadístico definitivo**, fechado y con las reglas de decisión, está en [`PROTOCOLO_ANALISIS.md`](PROTOCOLO_ANALISIS.md). El análisis de potencia está en una carpeta aparte: [`../analisis_potencia/`](../analisis_potencia/README.md).

## Ejecución

```bash
python -m pip install -r requirements.txt

# 1) Solo validación y auditoría (sin descriptivos por grupo ni pruebas): para revisar los datos primero
python analizar.py --input ../datos --output resultados --solo-auditoria

# 2) Análisis completo (H1, H2, variabilidad individual, figuras)
python analizar.py --input ../datos --output resultados

# Sesiones de demostración de la app (DEMO-C / DEMO-O)
python analizar.py --input datos --output resultados_demo --demo

# Pruebas automáticas con datos sintéticos
python -m unittest discover -s tests -v
```

Deja los CSV exportados por la aplicación en la carpeta de entrada. Si hay columnas adicionales, no se usan.

**Datos del experimento:** los CSV reales están en `../datos/` (`Constructores.csv` y `Observadores.csv`), en la raíz del repositorio, y los resultados obtenidos con ellos en `resultados/`. Usa siempre `--input ../datos`: la carpeta `analisis_efecto_ikea/datos/` contiene solo un archivo de prueba (no son datos reales) y no debe mezclarse con los datos reales.

## Estructura y responsabilidad de cada módulo

```text
analisis_efecto_ikea/
├── analizar.py                 punto de entrada: coordina carga → auditoría → estadística → exportación → figuras
├── PROTOCOLO_ANALISIS.md       protocolo definitivo (v1.0, 2026-12-02): reglas de decisión y fórmulas
├── requirements.txt
├── ikea_analisis/
│   ├── carga.py                lectura de los CSV, normalización, validación, exclusiones y tablas de auditoría
│   ├── auditoria.py            informe de auditoría (Markdown + CSV + JSON)
│   ├── estadistica.py          descriptivos, H1 (Welch, d, g, IC), H2 (modelo mixto, contraste, regla conjunta),
│   │                           brechas con IC, leave-one-out, tabla conductual
│   ├── graficos.py             figuras PNG
│   └── exportar.py             datos procesados, tablas, JSON y resumen de resultados en Markdown
├── tests/
│   ├── sinteticos.py           generador de datos sintéticos con el formato de la app
│   └── test_analisis.py        pruebas de carga, auditoría, fórmulas, efectos conocidos, muestras pequeñas y flujo completo
├── datos/                      archivo CSV de prueba (no son datos reales)
└── resultados/                 resultados del análisis con los datos reales (../datos)
```

## Formato de entrada

Son las columnas que genera la app: `participant_id, session_code, group, es_demo, order, object_type, difficulty, price_clp, build_time_s, response_time_s, errors, removals, completed, timestamp`. Son obligatorias `session_code`, `group`, `object_type`, `difficulty` y `price_clp`. La carpeta de entrada puede tener **uno o varios CSV**, incluso de varios computadores.

- **Números de participante:** del `1` al `30`, construcción; del `31` al `60`, observación. Están definidos en `RANGOS` de `carga.py` y deben coincidir con `GRUPOS` en `proyecto/js/config.js`. También se aceptan los códigos antiguos `C01`/`O01`.

## Validación y criterios de exclusión

Los CSV originales **solo se leen**. Cada registro termina en **una** categoría, así ninguna exclusión se cuenta dos veces:

| Categoría | Cuándo |
|---|---|
| `excluido_demo` | `es_demo = 1` (en modo `--demo`, los registros reales) |
| `excluido_no_completado` | `completed` distinto de 1 |
| `fila_invalida` | grupo, joya o dificultad inválidos; precio no numérico, no entero o fuera de 1–1.000.000; código con formato inválido o fuera de 1–60 |
| `fila_duplicada` | copia exacta de un registro ya contado (mismo código, `participant_id`, grupo, joya, nivel y precio) |
| `sesion_excluida` | la sesión completa se excluye: número usado por más de un `participant_id`, grupos mezclados, grupo que no coincide con el rango del número, valoraciones contradictorias o sesión incompleta (menos de 6 modelos válidos) |
| `valido` | entra al análisis |

**Además:**
- **Normalizaciones de formato:** espacios, mayúsculas, `05` → `5`, `1.000` → 1000. Se registran registro por registro y no son correcciones silenciosas.
- **Valores extremos:** **no se elimina ningún valor por su magnitud.** Los precios inusuales se listan en la auditoría (|z modificado| > 3,5 dentro de cada joya) y su influencia se ve en el análisis leave-one-out.
- **Tiempo de respuesta:** queda fuera de los datos procesados, del análisis y de los gráficos.

## Métodos estadísticos (resumen; fórmulas completas en el protocolo)

Todas las pruebas usan **ln(precio)**.

- **Descriptivos:**
  - por registro (grupo × joya × nivel): n, media, mediana, DE, mínimo, máximo y media geométrica;
  - por participante (precio geométrico de las 6 joyas);
  - precios geométricos por grupo y nivel.
- **H1:** t de Welch bilateral sobre el promedio de los 6 ln(precio) de cada persona. Se informan:
  - la diferencia porcentual con IC 95 %;
  - la d de Cohen (DE conjunta) y la g de Hedges (corrección exacta J), con IC 95 % por la t no central.
  - **Regla:** respaldo si p < 0,05 y la diferencia es positiva.
- **H2, prueba original:** modelo lineal mixto `log_precio ~ C(group) * C(difficulty) + C(object_type)` con intercepto aleatorio por participante, ajustado por ML. La LRT (χ², 2 gl) lo compara con el modelo sin interacción. Se informan también:
  - los coeficientes con EE e IC de Wald;
  - las brechas que implica el modelo;
  - σu², σe² e ICC;
  - la nota de signos: los coeficientes expresan **observación − construcción**, así que una brecha creciente equivale a β de `observacion:nivel 3` **negativo**.
- **H2, contraste direccional:**
  - sᵢ = media ln(nivel 3) − media ln(nivel 1) por persona;
  - comparación con Welch entre grupos;
  - incremento proporcional de la brecha = 100·(e^estimación − 1), con IC 95 %.
- **H2, regla conjunta:** respaldo solo si la LRT tiene p < 0,05 **y** el contraste tiene p < 0,05 con estimación positiva. Además se revisa **descriptivamente** si las brechas siguen N1 < N2 < N3. Si no lo hacen, el resultado es «respaldo parcial (extremos)». No hay pruebas por nivel.
- **Brechas por nivel:** diferencia construcción − observación en cada nivel, con IC 95 % de Welch. Son descriptivas.
- **Variabilidad individual:** gráficos de puntos, trayectorias y cambio individual, y **leave-one-out** de H1 y del contraste de H2. El leave-one-out es descriptivo y no excluye a nadie.
- **Medidas conductuales:** una tabla descriptiva solo de constructores (tiempo de construcción, errores, retiros) por nivel. No incluye pruebas ni correlaciones con el precio.

## Archivos generados

| Archivo | Contenido |
|---|---|
| `auditoria/informe_auditoria.md` | Informe legible: archivos, destino de cada registro, normalizaciones, filas inválidas, duplicados, sesiones excluidas y motivos, valores extremos y conteos finales |
| `auditoria/registros.csv` | Una fila por registro original, con `id_registro` (archivo:línea), destino, motivo, detalle y normalizaciones |
| `auditoria/sesiones.csv` | Estado de cada sesión y motivo de exclusión |
| `auditoria/valores_extremos.csv`, `auditoria/resumen_auditoria.json` | Valores inusuales (no excluidos) y conteos estructurados |
| `datos_consolidados.csv` | Registros válidos procesados, con las columnas estándar de la app (sin `response_time_s`) |
| `valoraciones_por_participante.csv` | Variables por persona: media_log, log por nivel, cambio N3 − N1 |
| `descriptivos.csv` / `descriptivos_participantes.csv` | Descriptivos por registro / por participante |
| `precios_geometricos_por_nivel.csv`, `diferencias_porcentuales.csv` | Precios geométricos por nivel; brechas por nivel con IC 95 % |
| `leave_one_out.csv`, `conductual_constructores.csv` | Influencia de cada participante; tabla conductual |
| `pruebas_estadisticas.json` | Todos los resultados numéricos y las decisiones de H1 y H2 |
| `resumen_resultados.md` | Resumen legible con las decisiones y las advertencias de interpretación |
| `h1_valoraciones_individuales.png` | Un punto por participante, con la media geométrica e IC por grupo |
| `h1_valoraciones_todas.png` | Un punto por valoración (6 por persona), con la misma media geométrica e IC por persona |
| `h2_trayectorias_individuales.png` | Trayectoria de cada participante en los 3 niveles, por grupo |
| `h2_cambio_individual.png` | Cambio individual entre el nivel fácil y el difícil, por grupo |
| `diferencia_porcentual_por_dificultad.png` | Brecha por nivel con IC 95 % |
| `influencia_leave_one_out.png` | Estimaciones al quitar a cada participante |
| `precios_pulseras.png`, `precios_collares.png` | Precio promedio por nivel y grupo (descriptivo) |

Con muy pocos participantes, las pruebas quedan como `no_ejecutado`:
- H1 necesita al menos 2 por grupo;
- H2 necesita al menos 3 por grupo;
- el leave-one-out necesita al menos 3 por grupo.

Los resultados deben interpretarse con los criterios de la sección 11 del protocolo.
