"""Parámetros de la simulación de potencia para H2 y su justificación.

Todo está en la escala del análisis: ln(precio en CLP). Una diferencia de 0,10
en logaritmo equivale a un precio ~10,5 % mayor (exp(0,10) − 1).

Modelo generador (participante i, nivel d ∈ {1,2,3}, objeto o ∈ {pulsera, collar}):

    ln(precio_ido) = b0 + b_d + b_collar·[o = collar]
                     + G_i · (brecha_1 + Δ · w_d)        ← efecto del grupo por nivel
                     + u_i + s_i · (d − 2) + e_ido

    G_i  = 1 si construye, 0 si observa.
    u_i  ~ N(0, σ_u²)  nivel general de precios de cada persona (intercepto aleatorio).
    s_i  ~ N(0, σ_s²)  sensibilidad personal a la dificultad (pendiente aleatoria);
                       el modelo de análisis NO la incluye, por eso se usa para
                       evaluar la robustez del error tipo I.
    e    ~ N(0, σ_e²)  variabilidad residual dentro de la persona.
    w_d  patrón de la interacción; para H2 «la brecha crece»: w = (0, ½, 1).

    Δ es el tamaño del efecto de interacción: cuánto más grande es la brecha
    constructor − observador en el nivel difícil que en el fácil (en log).
"""
from __future__ import annotations

import numpy as np

SEMILLA = 20261126
ALFA = 0.05
POTENCIA_OBJETIVO = 0.80

# Tamaños por grupo. 15 = muestra planificada; 30 = capacidad del rango de números.
N_POR_GRUPO = [15, 20, 25, 30, 40, 50, 60, 80, 100]

# Tamaño de la interacción Δ (log). 0 = sin interacción (error tipo I).
# Equivalencias: 0,05 ≈ +5 %, 0,10 ≈ +11 %, 0,15 ≈ +16 %, 0,20 ≈ +22 %,
# 0,25 ≈ +28 %, 0,30 ≈ +35 % de prima adicional de los constructores en el
# nivel difícil respecto del fácil.
DELTAS = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30]

# Grilla fina para el efecto mínimo detectable (análisis de sensibilidad).
# Llega hasta 0,70 para que n pequeños con σ_e alto también tengan un cruce del 80 %.
DELTAS_FINOS = [round(x, 3) for x in np.arange(0.0, 0.7001, 0.025)]
N_SENSIBILIDAD = [10, 15, 20, 25, 30, 40, 50, 60]
N_PLAN, N_CAPACIDAD = 15, 30

# Variabilidad residual dentro de la persona (σ_e, log). Es el parámetro que más
# determina la potencia de una interacción intra sujeto. Escenarios:
#   bajo  0,15: la persona es muy consistente entre accesorios similares
#               (±16 % alrededor de lo que el diseño predice);
#   medio 0,25: consistencia moderada (±28 %);
#   alto  0,40: precios poco consistentes o «redondeados» a cifras como
#               500 / 1.000 / 2.000 (±49 %).
SIGMA_E = {"bajo": 0.15, "medio": 0.25, "alto": 0.40}

# Variabilidad entre personas en su nivel general de precio (σ_u, log).
# 0,70 implica que una persona «+1 DE» paga ~2 veces lo que la persona promedio.
# Con intercepto aleatorio y diseño balanceado no afecta la prueba de la
# interacción (se cancela dentro de cada persona); se fija en un valor amplio.
SIGMA_U = 0.70

# Pendiente aleatoria de dificultad (σ_s, log por nivel). 0 = el modelo de
# análisis es correcto. 0,10 = las personas difieren en cuánto suben (o bajan)
# sus precios con la dificultad: entre nivel 1 y 3 esa diferencia personal tiene
# DE 0,20 (~±22 %). Sirve para comprobar el error tipo I si el modelo se queda corto.
SIGMA_S = {"sin": 0.0, "con": 0.10}

# Efectos fijos que no influyen en la prueba de interacción (diseño balanceado),
# pero dan datos realistas: precio base ~1.000 CLP, los diseños más complejos
# valen algo más para todos, los collares más que las pulseras, y una brecha
# de H1 en el nivel fácil.
BASE = {
    "b0": float(np.log(1000.0)),
    "dificultad": (0.0, 0.15, 0.30),
    "collar": 0.40,
    "brecha_1": 0.20,
}

# Patrones de interacción para verificar que el procedimiento distingue H2
# («la brecha crece») de otros patrones que NO la respaldan.
PATRONES = {
    "creciente": (0.0, 0.5, 1.0),    # H2: brecha fácil < medio < difícil
    "decreciente": (1.0, 0.5, 0.0),  # la brecha se achica con la dificultad
    "solo_medio": (0.0, 1.0, 0.0),   # la brecha aumenta solo en el nivel medio
}
DELTA_PATRONES = 0.20
N_PATRONES = [15, 30, 50]

# Tasa de pérdida (sesiones incompletas o inválidas) para el ajuste por mortalidad.
TASAS_PERDIDA = [0.10, 0.20]

# Registros por participante (para expresar cada n también en registros).
REGISTROS_POR_PARTICIPANTE = 6

# Escenarios de robustez de la regla conjunta: supuestos que el modelo de análisis
# NO cumple. Se evalúan con Δ = 0 (falsos positivos) y Δ = 0,20 (potencia), con los
# tres valores de σ_e. Claves admitidas: sigma_s, factor_n_obs (n_obs = round(n·f)),
# sigma_e_obs_factor (σ_e de observadores = σ_e·f; constructores conservan σ_e),
# residuo ("normal" | "t3"), redondeo (bool), n (lista de n por grupo que reemplaza N_ROBUSTEZ).
N_ROBUSTEZ = [15, 30]
DELTAS_ROBUSTEZ = [0.0, 0.20]
ROBUSTEZ = {
    "referencia": ({}, "Supuestos del modelo cumplidos"),
    "pendiente_0.10": ({"sigma_s": 0.10}, "Las personas difieren en su reacción a la dificultad (σs = 0,10)"),
    "pendiente_0.20": ({"sigma_s": 0.20}, "Diferencias individuales fuertes en la reacción (σs = 0,20)"),
    "colas_pesadas_t3": ({"residuo": "t3"}, "Residuos con colas pesadas (t de Student, 3 gl)"),
    "precios_redondeados": ({"redondeo": True}, "Precios redondeados a cifras redondas (1.000, 1.500, 850…)"),
    "n_desiguales": ({"factor_n_obs": 2 / 3}, "Grupos desiguales (observadores = 2/3 de los constructores)"),
    "hetero_obs_mas_variables": ({"sigma_e_obs_factor": 1.6, "factor_n_obs": 2 / 3},
                                 "Observadores más variables (σe ×1,6) y menos numerosos (2/3)"),
    "hetero_constr_mas_variables": ({"sigma_e_obs_factor": 1 / 1.6, "factor_n_obs": 2 / 3},
                                    "Constructores más variables (σe ×1,6) y más numerosos"),
    "n_muy_pequeno": ({"n": [8]}, "Muestra muy pequeña (8 por grupo)"),
    "combinado": ({"sigma_s": 0.10, "residuo": "t3", "redondeo": True},
                  "Combinado: pendiente 0,10 + colas pesadas + redondeo"),
}
