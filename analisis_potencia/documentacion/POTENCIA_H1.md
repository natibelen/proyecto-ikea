# Potencia y sensibilidad de H1

**Versión 1 · 2 de diciembre de 2026.** Se reproducen y documentan los cálculos de H1 que antes estaban solo en el contexto de la presentación. Las cifras de entonces (d = 1,06 / 0,91 / 0,74 con 15 / 20 / 30 por grupo) se confirman.

**H1:** los constructores asignan precios mayores que los observadores. Se prueba con **t de Welch bilateral sobre un valor por persona**: el promedio de sus seis ln(precio).

## 1. Unidad del cálculo: personas, no registros

Las seis valoraciones de una persona comparten su nivel general de precios, por lo que están muy correlacionadas.
- Con los supuestos de la simulación de H2 (σu = 0,70; σe = 0,15–0,40), la correlación intraclase es **ICC = 0,75–0,96**.
- El **efecto de diseño** es 1 + (6 − 1)·ICC = 4,8–5,8 (Kish, 1965). Es decir, **las seis valoraciones equivalen a solo 1,04–1,26 observaciones independientes** (`resultados/h1/efecto_de_diseno.csv`).

Por eso H1 se calcula por personas. Si se usaran 180 registros como si fueran independientes, la potencia se sobrestimaría muchísimo: eso es **pseudorreplicación** (Hurlbert, 1984; Aarts et al., 2014).

## 2. Método

- Potencia exacta de la t para dos muestras (t no central, gl = 2n − 2, α = 0,05 bilateral, grupos iguales).
- **Verificación con Welch por simulación** (20.000 réplicas, varianzas iguales; `verificacion_welch.json`):

| n por grupo | d | Fórmula | Welch simulada |
|---|---|---|---|
| 15 | 1,06 | 80,0 % | 79,9 % |
| 15 | 0,80 | 56,2 % | 56,6 % |
| 30 | 0,74 | 80,5 % | 80,7 % |
| 30 | 0,50 | 47,8 % | 47,5 % |

## 3. Resultados (`resultados/h1/`, figura `figuras/h1/sensibilidad_h1.png`)

**d mínima detectable (80 %) y su equivalencia en precios.** La d de H1 se calcula con la DE de los promedios por persona, que domina σu. Por eso el mismo d corresponde a diferencias de precio distintas según cuán heterogénea sea la muestra:

| n por grupo | Personas | Registros | d mínima | DE entre personas 0,40 | 0,70 | 1,00 |
|---|---|---|---|---|---|---|
| 10 | 20 | 120 | 1,33 | +70 % | +153 % | +276 % |
| **15** | **30** | **180** | **1,06** | **+53 %** | **+110 %** | **+189 %** |
| 20 | 40 | 240 | 0,91 | +44 % | +89 % | +148 % |
| **30** | **60** | **360** | **0,74** | **+34 %** | **+67 %** | **+109 %** |
| 50 | 100 | 600 | 0,57 | +25 % | +49 % | +76 % |
| 100 | 200 | 1.200 | 0,40 | +17 % | +32 % | +49 % |

**n necesario por grupo (80 %):**

| d | 0,3 | 0,4 | 0,5 | 0,6 | 0,8 | 1,0 | 1,2 |
|---|---|---|---|---|---|---|---|
| n por grupo | 176 | 100 | 64 | 45 | 26 | 17 | 12 |

**Potencia con d = 0,8:** 56 % con 15 por grupo y 86 % con 30 (`potencia_n15_n20_n30.csv`).

## 4. Lectura

- Con 15 por grupo, H1 solo detecta con buena probabilidad **diferencias grandes**: más de +50 % incluso si las personas son bastante parecidas en su forma de poner precios.
- La limitación viene de que H1 compara **personas distintas**: la variabilidad entre personas no se cancela, a diferencia de H2.
- **No** se calculará la potencia «observada» con el efecto de los datos reales (Hoenig y Heisey, 2001). Los resultados se interpretarán con la diferencia porcentual, g de Hedges y sus IC 95 %.

## 5. Limitaciones

- La DE entre personas no se conoce; se muestran tres supuestos.
- Si las varianzas difieren mucho entre grupos, Welch pierde algo de potencia frente a estas cifras.
- La potencia es bilateral: un efecto en la dirección contraria no cuenta como éxito.

## Referencias

- Aarts, E., Verhage, M., Veenvliet, J. V., Dolan, C. V., y van der Sluis, S. (2014). A solution to dependency: Using multilevel analysis to accommodate nested data. *Nature Neuroscience, 17*(4), 491–496.
- Hoenig, J. M., y Heisey, D. M. (2001). The abuse of power. *The American Statistician, 55*(1), 19–24.
- Hurlbert, S. H. (1984). Pseudoreplication and the design of ecological field experiments. *Ecological Monographs, 54*(2), 187–211.
- Kish, L. (1965). *Survey sampling*. Wiley.
- Lakens, D. (2022). Sample size justification. *Collabra: Psychology, 8*(1), 33267.
