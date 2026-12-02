"""Generación de datos sintéticos con la estructura exacta del experimento.

Cada participante aporta 6 observaciones (3 niveles × 2 objetos), en el orden
(nivel 1 pulsera, nivel 1 collar, nivel 2 pulsera, …). Las observaciones de una
misma persona comparten el intercepto aleatorio u_i (y la pendiente s_i), por lo
que NO son independientes. Los primeros ``n_c`` participantes son constructores.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

M = 6  # observaciones por participante
DIF = np.array([1, 1, 2, 2, 3, 3])
COLLAR = np.array([0, 1, 0, 1, 0, 1])


def matrices_disenio(n_c: int, n_o: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Matrices de efectos fijos de los modelos sin y con interacción.

    Equivalen a las fórmulas del análisis real:
    ``C(group) + C(difficulty) + C(object_type)`` y
    ``C(group) * C(difficulty) + C(object_type)``.

    Args:
        n_c: constructores (van primero); n_o: observadores (por defecto, igual a n_c).

    Returns:
        (X_base, X_completo), con filas ordenadas participante por participante.
    """
    n_o = n_c if n_o is None else n_o
    g = np.repeat(np.r_[np.ones(n_c), np.zeros(n_o)], M)
    d = np.tile(DIF, n_c + n_o)
    c = np.tile(COLLAR, n_c + n_o).astype(float)
    d2, d3 = (d == 2).astype(float), (d == 3).astype(float)
    base = np.column_stack([np.ones_like(g), g, d2, d3, c])
    completo = np.column_stack([base, g * d2, g * d3])
    return base, completo


def _redondear_precio(y: np.ndarray) -> np.ndarray:
    """Redondea precios a cifras «redondas» (paso = la mitad de la potencia de 10: 1.234 → 1.000; 870 → 850)."""
    p = np.exp(y)
    paso = 0.5 * 10.0 ** np.floor(np.log10(p))
    return np.log(np.maximum(paso, np.round(p / paso) * paso))


def simular(rng: np.random.Generator, n_por_grupo: int, delta: float, sigma_e: float,
            sigma_u: float, sigma_s: float, patron: tuple[float, float, float],
            n_sims: int, base: dict, n_obs: int | None = None, sigma_e_obs: float | None = None,
            residuo: str = "normal", redondeo: bool = False) -> np.ndarray:
    """Simula ``n_sims`` experimentos completos de forma vectorizada.

    Args:
        rng: generador aleatorio (semilla reproducible).
        n_por_grupo: constructores (y observadores, salvo que se indique ``n_obs``).
        delta: tamaño de la interacción Δ (log).
        sigma_e, sigma_u, sigma_s: desviaciones estándar residual, del intercepto
            aleatorio y de la pendiente aleatoria de dificultad.
        patron: pesos w_d de la interacción para los niveles 1, 2 y 3.
        n_sims: cantidad de experimentos simulados.
        base: efectos fijos (ver ``escenarios.BASE``).
        n_obs: observadores (grupos desiguales); por defecto igual a ``n_por_grupo``.
        sigma_e_obs: σ_e de los observadores (heterocedasticidad); por defecto igual a ``sigma_e``.
        residuo: "normal" o "t3" (t de Student con 3 gl reescalada a DE = σ_e: colas pesadas).
        redondeo: si True, los precios se redondean a cifras redondas antes del logaritmo.

    Returns:
        Arreglo (n_c + n_o, 6, n_sims) con ln(precio).

    Con los valores por defecto, la secuencia de números aleatorios es idéntica
    a la de la versión anterior (resultados reproducibles con la misma semilla).
    """
    n_c = n_por_grupo
    n_o = n_por_grupo if n_obs is None else n_obs
    n_suj = n_c + n_o
    grupo = np.r_[np.ones(n_c), np.zeros(n_o)]
    w = np.asarray(patron, dtype=float)[DIF - 1]
    media = (base["b0"] + np.asarray(base["dificultad"])[DIF - 1] + base["collar"] * COLLAR)[None, :] \
        + grupo[:, None] * (base["brecha_1"] + delta * w)[None, :]
    u = rng.normal(0.0, sigma_u, (n_suj, 1, n_sims))
    s = rng.normal(0.0, sigma_s, (n_suj, 1, n_sims)) if sigma_s > 0 else 0.0
    if residuo == "normal":
        z = rng.normal(0.0, 1.0, (n_suj, M, n_sims))
    elif residuo == "t3":
        z = rng.standard_t(3, (n_suj, M, n_sims)) / np.sqrt(3.0)  # varianza de t3 = 3
    else:
        raise ValueError(f"residuo desconocido: {residuo}")
    escala = np.where(grupo == 1, sigma_e, sigma_e if sigma_e_obs is None else sigma_e_obs)[:, None, None]
    y = media[:, :, None] + u + s * (DIF - 2)[None, :, None] + escala * z
    return _redondear_precio(y) if redondeo else y


def a_dataframe(y: np.ndarray, n_c: int) -> pd.DataFrame:
    """Convierte UN experimento simulado ((n_c + n_o) × 6) al formato del análisis real.

    Se usa solo para validar contra las funciones de ``ikea_analisis.estadistica``.
    """
    filas = []
    for i in range(y.shape[0]):
        grupo = "construccion" if i < n_c else "observacion"
        for j in range(M):
            filas.append({
                "participant": f"S{i:03d}", "group": grupo, "difficulty": int(DIF[j]),
                "object_type": "collar" if COLLAR[j] else "pulsera",
                "price_clp": float(np.exp(y[i, j])),
            })
    return pd.DataFrame(filas)
