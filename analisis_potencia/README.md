# Análisis de potencia y sensibilidad — Efecto IKEA digital

Esta carpeta está **separada del análisis de los datos experimentales** (`../analisis_efecto_ikea/`):
- no lee datos de participantes;
- no forma parte de `analizar.py`;
- se ejecuta solo cuando se quiere recalcular.

Los resultados se presentan como un **análisis de sensibilidad**: qué efectos se pueden detectar con la muestra disponible y bajo qué supuestos (Lakens, 2022).

## Resumen

**Unidad de cálculo: personas.** Cada persona aporta 6 registros correlacionados, y los registros nunca se tratan como observaciones independientes. Las tablas indican siempre el n por grupo, las personas totales (2n) y los registros (12n).

| | 15 por grupo (30 personas, 180 registros) | 30 por grupo (60 personas, 360 registros) |
|---|---|---|
| **H1** (Welch, un valor por persona) | d ≥ 1,06 → +53 % / +110 % / +189 %¹ | d ≥ 0,74 → +34 % / +67 % / +109 %¹ |
| **H2** (regla conjunta: LRT y contraste de tendencia) | Δ ≥ 1,15 σe → +19 % / +33 % / +58 %² | Δ ≥ 0,81 σe → +13 % / +22 % / +38 %² |
| **Falsos positivos de la regla conjunta de H2** | 0,6–2,9 % en todos los escenarios estudiados (nominal ≤ 2,5 %) | ídem |

¹ Diferencia de precios entre grupos si la DE entre personas es 0,40 / 0,70 / 1,00.
² Prima adicional de los constructores en el nivel difícil frente al fácil, con variabilidad dentro de la persona σe = 0,15 / 0,25 / 0,40.

**Origen de la cifra «más de 200 participantes» para H2.** Corresponde a una interacción pequeña (+11 %) con variabilidad media: unas 100–121 **personas** por grupo, es decir, 200–240 personas o 1.200–1.450 registros. El cálculo ya aprovecha las seis valoraciones de cada persona.

## Estructura

```text
analisis_potencia/
├── README.md                      este archivo
├── h1/potencia_h1.py              H1: t no central + verificación de Welch por simulación + efecto de diseño
├── h2/
│   ├── simular_potencia_h2.py     H2: simulación Monte Carlo (regla conjunta, LRT, contraste, robustez)
│   └── potencia_h2/               paquete de la simulación
│       ├── escenarios.py          parámetros y su justificación (σe, σu, σs, Δ, n, robustez)
│       ├── simulacion.py          datos sintéticos: 6 registros correlacionados por persona
│       ├── pruebas.py             LRT exacta rápida, F, contraste de tendencia, regla conjunta, IC de Wilson
│       ├── analitico.py           comprobación analítica (t y F no centrales)
│       ├── validacion.py          comparación con las funciones REALES de ../analisis_efecto_ikea
│       └── graficos.py            figuras
├── resultados/
│   ├── h1/                        tablas de H1
│   └── h2/                        tablas de H2 (+ archivo_2026-11-26_solo_LRT/: corrida anterior, conservada)
├── figuras/h1/, figuras/h2/       figuras PNG
├── documentacion/
│   ├── POTENCIA_H1.md             explicación y resultados de H1
│   └── POTENCIA_H2.md             explicación, supuestos, resultados y limitaciones de H2
└── tests/test_potencia.py         pruebas automáticas
```

## Cómo ejecutar

Usa las mismas dependencias que el análisis experimental (`../analisis_efecto_ikea/requirements.txt`). Los scripts funcionan desde cualquier carpeta:

```bash
python analisis_potencia/h1/potencia_h1.py                               # H1 (segundos)
python analisis_potencia/h2/simular_potencia_h2.py                       # H2 completo: 5.000 simulaciones por escenario (~5 min con 8 procesos)
python analisis_potencia/h2/simular_potencia_h2.py --sims 500 --validacion 50   # H2 rápido
python analisis_potencia/h2/simular_potencia_h2.py --solo-graficos       # rehace tablas derivadas y figuras sin simular
cd analisis_potencia && python -m unittest discover -s tests -v         # pruebas
```

La simulación de H2 usa una semilla fija (20261126): con los mismos parámetros, los resultados son idénticos. La validación importa `ikea_analisis.estadistica` desde `../analisis_efecto_ikea/` para comprobar que se simula exactamente el procedimiento real.

## Limitaciones

- Los resultados dependen de supuestos que no se conocen: σe para H2 y la DE entre personas para H1. Por eso se muestran rangos.
- Se simuló un crecimiento lineal de la brecha. No se simularon efectos de orden o anclaje que difieran entre los grupos.
- **No** se calcula potencia «observada» con los efectos de los datos reales. Con los datos reales solo puede describirse σe para ubicar el escenario.

## Referencia

Lakens, D. (2022). Sample size justification. *Collabra: Psychology, 8*(1), 33267.
