# Informe de auditoría del procesamiento de datos

- Fecha de procesamiento: 2026-12-02T16:45:21
- Entrada: `..\datos` (modo **real**)
- Los CSV originales **no se modifican**: solo se leen. Los datos procesados se exportan por separado (`datos_consolidados.csv`).
- Ningún valor se elimina por ser extremo. El tiempo de respuesta (`response_time_s`) queda fuera de los datos procesados.

## 1. Resumen

| Concepto | Cantidad |
|---|---|
| Archivos CSV encontrados / leídos | 2 / 2 |
| Registros originales | 186 |
| Sesiones originales (códigos distintos, incluidas demos) | 31 |
| Identificadores `participant_id` distintos | 31 |
| Registros de demostración excluidos | 6 |
| Registros no completados excluidos | 0 |
| Registros con campos inválidos | 0 |
| Registros duplicados eliminados | 0 |
| Registros válidos de sesiones excluidas | 0 |
| Sesiones excluidas completas | 0 (incompletas: 0) |
| Registros con alguna normalización de formato | 0 |
| **Participantes válidos** | **30** (construcción 15; observación 15) |
| **Registros válidos** | **180** |

## 2. Archivos procesados

| archivo | estado | registros | detalle |
|---|---|---|---|
| Constructores.csv | leido | 96 |  |
| Observadores.csv | leido | 90 |  |


## 3. Destino de cada registro

Cada registro original se asigna a **una sola** categoría, evaluadas en este orden; así ninguna exclusión se cuenta dos veces. La suma coincide con los registros originales.

| Categoría | Significado | Registros |
|---|---|---|
| `excluido_demo` | Registro de demostración (o registro real ignorado en modo demo) | 6 |
| `excluido_no_completado` | La columna completed no indica una respuesta completada | 0 |
| `fila_invalida` | Uno o más campos inválidos | 0 |
| `fila_duplicada` | Copia exacta de un registro ya contado | 0 |
| `sesion_excluida` | Registro válido de una sesión excluida completa | 0 |
| `valido` | Incluido en el análisis | 180 |
| **Total** | | **186** |

Diferencia entre tipos de exclusión:
- **Fila duplicada:** se elimina una copia exacta; el registro original sigue contándose una vez.
- **Fila inválida:** se descarta solo ese registro; si con ello la sesión queda incompleta, la sesión se excluye (sección 6) y sus demás registros quedan como `sesion_excluida`.
- **Sesión excluida:** se excluyen todos los registros de esa sesión, aunque cada uno sea válido.
- **Normalización de formato:** no excluye nada; solo unifica el formato (sección 4).

## 4. Normalizaciones de formato aplicadas

Cambios de formato que no alteran el valor (espacios, mayúsculas, ceros a la izquierda, separador de miles). Cada cambio queda en la columna `normalizaciones` de `registros.csv`.

_Ninguna._

## 5. Registros descartados a nivel de fila

### 5.1 Campos inválidos

_Ninguno._

### 5.2 Duplicados exactos eliminados

_Ninguno._

### 5.3 No completados

_Ninguno._

### 5.4 Demostraciones

6 registro(s). Sesiones: DEMO-O.

## 6. Sesiones excluidas y motivos

Motivo principal (por prioridad): `numero_reutilizado` = El mismo número de participante aparece con más de un participant_id; `grupo_inconsistente` = La sesión mezcla registros de ambos grupos; `grupo_no_coincide_con_rango` = El grupo registrado no corresponde al rango del número; `valoraciones_contradictorias` = Una misma joya tiene más de una valoración distinta; `sesion_incompleta` = Faltan valoraciones válidas para completar los 6 modelos.

_Ninguno._

### Sesiones sin registros evaluables

_Ninguno._

## 7. Estado de todas las sesiones

| Estado | Significado | Sesiones |
|---|---|---|
| `incluida` | Incluida en el análisis | 30 |
| `excluida` | Excluida completa (motivo de sesión) | 0 |
| `demo` | Sesión de demostración | 1 |
| `ignorada_modo_demo` | Sesión real ignorada en modo demo | 0 |
| `sin_registros_evaluables` | Todos sus registros se descartaron a nivel de fila | 0 |

## 8. Valores extremos (informativo, NO excluidos)

Precios con |z modificado| > 3,5 sobre ln(precio) dentro del mismo tipo de joya (Iglewicz y Hoaglin, 1993). Se listan para revisar posibles errores de tipeo; **ninguno se elimina por su magnitud**. Su influencia se evalúa con el análisis *leave-one-out*.

| id_registro | session_code | group | object_type | difficulty | price_clp | z_modificado |
|---|---|---|---|---|---|---|
| Constructores.csv:47 | 1 | construccion | collar | 1 | 100.0 | -5.66 |
| Constructores.csv:48 | 1 | construccion | collar | 2 | 150.0 | -4.98 |
| Constructores.csv:49 | 1 | construccion | collar | 3 | 200.0 | -4.5 |
| Constructores.csv:59 | 16 | construccion | collar | 1 | 300.0 | -3.83 |
| Constructores.csv:61 | 16 | construccion | collar | 3 | 100.0 | -5.66 |
| Constructores.csv:44 | 1 | construccion | pulsera | 1 | 100.0 | -4.5 |
| Constructores.csv:45 | 1 | construccion | pulsera | 2 | 150.0 | -3.83 |
| Constructores.csv:58 | 16 | construccion | pulsera | 3 | 100.0 | -4.5 |


## 9. Datos finales

- Participantes válidos: **30** (construcción 15; observación 15).
- Registros válidos: **180** (6 por participante).
- Columnas fuera del análisis: `response_time_s`.

## 10. Avisos

_Ninguno._

Detalle completo: `registros.csv` (un registro por fila, con `id_registro` = archivo:línea), `sesiones.csv`, `valores_extremos.csv` y `resumen_auditoria.json`.
