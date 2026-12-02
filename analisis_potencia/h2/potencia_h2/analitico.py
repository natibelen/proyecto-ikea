"""Cálculo analítico (sin simulación) de la potencia de H2, como comprobación cruzada.

En este diseño balanceado dentro de cada persona, ambas pruebas tienen distribución
conocida bajo el modelo de intercepto aleatorio con residuos normales:

* Contraste de tendencia (1 gl): cada persona aporta s_i = media(N3) − media(N1),
  con Var(s_i) = σe²/2 + σe²/2 = σe² (2 valoraciones por nivel). La diferencia de
  medias entre grupos tiene EE = σe·√(1/n_c + 1/n_o) y la prueba t sigue una t no
  central con λ = Δ / EE (se usa gl = n_c + n_o − 2; Welch da resultados casi iguales).
* Prueba global de la interacción (2 gl): F intra-sujeto con gl (2, 5N − 5) y no
  centralidad λ = Σ n_g · Σ_k (efecto de interacción_gk)² / (σe²/2). Es la versión F
  exacta de la LRT; la LRT con χ² es levemente más liberal con muestras pequeñas.

La regla conjunta (LRT y contraste a la vez) no tiene fórmula cerrada simple: su
potencia se obtiene solo por simulación.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import optimize, stats

PATRON = np.array([0.0, 0.5, 1.0])


def potencia_contraste(n_c: int, n_o: int, delta: float, sigma_e: float, alfa: float = 0.05) -> float:
    """Potencia del contraste de tendencia (bilateral, éxito en la dirección predicha)."""
    gl = n_c + n_o - 2
    lam = delta / (sigma_e * np.sqrt(1 / n_c + 1 / n_o))
    return float(stats.nct.sf(stats.t.ppf(1 - alfa / 2, gl), gl, lam))


def potencia_f(n_c: int, n_o: int, delta: float, sigma_e: float, alfa: float = 0.05,
               patron: np.ndarray = PATRON) -> float:
    """Potencia de la F intra-sujeto de la interacción (2 gl) para un patrón de brecha."""
    n = np.array([n_c, n_o], float)
    efecto_grupo = np.array([1.0, 0.0])                    # la brecha la tienen los constructores
    celdas = np.outer(efecto_grupo, delta * np.asarray(patron, float))
    # Componente de interacción (doble centrado ponderado por n en grupos, sin ponderar en niveles).
    media_g = celdas.mean(axis=1, keepdims=True)
    media_k = (n[:, None] * celdas).sum(axis=0, keepdims=True) / n.sum()
    gran = (n[:, None] * celdas).sum() / (3 * n.sum())
    inter = celdas - media_g - media_k + gran
    lam = float((n[:, None] * inter ** 2).sum() / (sigma_e ** 2 / 2))
    gl1, gl2 = 2, int(5 * n.sum() - 5)
    return float(stats.ncf.sf(stats.f.ppf(1 - alfa, gl1, gl2), gl1, gl2, lam))


def n_requerido(funcion, delta: float, sigma_e: float, objetivo: float = 0.80, n_max: int = 5000) -> int | None:
    """Menor n por grupo (grupos iguales) que alcanza la potencia objetivo."""
    for n in range(3, n_max + 1):
        if funcion(n, n, delta, sigma_e) >= objetivo:
            return n
    return None


def delta_minimo(funcion, n: int, sigma_e: float, objetivo: float = 0.80) -> float:
    """Menor Δ detectable con la potencia objetivo y n por grupo."""
    return float(optimize.brentq(lambda d: funcion(n, n, d, sigma_e) - objetivo, 1e-6, 10 * sigma_e))


def tablas(sigmas: dict[str, float], deltas: list[float], ns: list[int], registros: int = 6) -> dict[str, pd.DataFrame]:
    """Tablas analíticas de n requerido (por Δ) y de efecto mínimo detectable (por n)."""
    req, mde = [], []
    for nombre, se in sigmas.items():
        for d in deltas:
            if d <= 0:
                continue
            for prueba, f in (("lrt_F", potencia_f), ("tendencia", potencia_contraste)):
                n = n_requerido(f, d, se)
                req.append({"escenario_e": nombre, "sigma_e": se, "delta": d, "prima_adicional_pct": round(100 * np.expm1(d), 1),
                            "prueba": prueba, "n_por_grupo": n, "participantes_totales": 2 * n if n else None,
                            "registros_totales": 2 * n * registros if n else None})
        for n in ns:
            for prueba, f in (("lrt_F", potencia_f), ("tendencia", potencia_contraste)):
                x = delta_minimo(f, n, se)
                mde.append({"escenario_e": nombre, "sigma_e": se, "n_por_grupo": n, "participantes_totales": 2 * n,
                            "registros_totales": 2 * n * registros, "prueba": prueba, "delta_minimo": round(x, 4),
                            "prima_adicional_minima_pct": round(100 * np.expm1(x), 1),
                            "delta_minimo_en_unidades_de_sigma_e": round(x / se, 3)})
    return {"analitico_n_requerido": pd.DataFrame(req), "analitico_mde": pd.DataFrame(mde)}
