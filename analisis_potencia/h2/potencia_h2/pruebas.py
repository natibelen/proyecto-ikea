"""Contrastes de H2 aplicados a muchos experimentos simulados a la vez.

1. ``lrt_mixto`` — EL procedimiento del análisis real: razón de verosimilitudes
   (ML) entre los modelos mixtos con y sin interacción grupo × dificultad, con
   intercepto aleatorio por participante; χ² con 2 gl.

   Implementación exacta y rápida: el diseño es balanceado (todas las personas
   tienen las mismas 6 condiciones) y las medias por persona de cada columna de
   efectos fijos pertenecen al espacio de las columnas, por lo que el estimador
   GLS de los efectos fijos coincide con el de MCO (Zyskind, 1967). La
   log-verosimilitud ML del modelo de intercepto aleatorio depende entonces solo
   de la suma de cuadrados entre personas (SSB) y dentro de personas (SSW):

       λ = σ_e² + 6σ_u²,   σ̂_e² = SSW / (n(6−1)),   λ̂ = SSB / n
       ℓ = −½ [N ln 2π + n ln λ̂ + n(6−1) ln σ̂_e² + N]

   con la restricción σ_u² ≥ 0 (si λ̂ < σ̂_e², ℓ se evalúa en el borde σ_u² = 0).
   ``validacion.py`` comprueba que coincide con statsmodels.

2. ``f_exacta`` — la misma comparación como prueba F intra sujeto (exacta bajo
   el modelo de intercepto aleatorio); sirve de referencia para el error tipo I.

3. ``tendencia`` — contraste focalizado y direccional de H2: para cada persona,
   s_i = media(nivel 3) − media(nivel 1); se comparan los s_i de ambos grupos con
   t de Welch. Al usar un valor por persona, no supone que todas reaccionen igual
   a la dificultad. Es la misma función que ``ikea_analisis.estadistica.contraste_tendencia``.

4. ``regla_conjunta`` — la regla de decisión del protocolo definitivo: H2 se
   respalda solo si la LRT tiene p < α Y el contraste de tendencia tiene p < α
   con estimación positiva.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .simulacion import M


def _sumas_cuadrados(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """SSB (×6) y SSW de los residuos MCO para cada experimento simulado."""
    n_suj, _, n_sims = y.shape
    yf = y.reshape(n_suj * M, n_sims)
    coef, *_ = np.linalg.lstsq(x, yf, rcond=None)
    r = (yf - x @ coef).reshape(n_suj, M, n_sims)
    rbar = r.mean(axis=1)
    ssb = M * (rbar ** 2).sum(axis=0)
    ssw = ((r - rbar[:, None, :]) ** 2).sum(axis=(0, 1))
    return ssb, ssw


def _loglik_ml(ssb: np.ndarray, ssw: np.ndarray, n_suj: int) -> np.ndarray:
    """Log-verosimilitud ML perfilada del modelo de intercepto aleatorio."""
    n = n_suj * M
    s2e = ssw / (n_suj * (M - 1))
    lam = ssb / n_suj
    interior = -0.5 * (n * np.log(2 * np.pi) + n_suj * np.log(lam) + n_suj * (M - 1) * np.log(s2e) + n)
    s2 = (ssb + ssw) / n
    borde = -0.5 * (n * np.log(2 * np.pi) + n * np.log(s2) + n)
    return np.where(lam >= s2e, interior, borde)


def lrt_mixto(y: np.ndarray, x_base: np.ndarray, x_completo: np.ndarray) -> dict:
    """Razón de verosimilitudes del análisis real (χ², 2 gl) y prueba F exacta."""
    n_suj = y.shape[0]
    ssb0, ssw0 = _sumas_cuadrados(y, x_base)
    ssb1, ssw1 = _sumas_cuadrados(y, x_completo)
    chi2 = np.maximum(0.0, 2.0 * (_loglik_ml(ssb1, ssw1, n_suj) - _loglik_ml(ssb0, ssw0, n_suj)))
    gl = x_completo.shape[1] - x_base.shape[1]
    gl_intra = n_suj * (M - 1) - 5  # nivel 2, nivel 3, collar y las 2 interacciones
    f = ((ssw0 - ssw1) / gl) / (ssw1 / gl_intra)
    return {
        "chi2": chi2,
        "p_lrt": stats.chi2.sf(chi2, gl),
        "p_f": stats.f.sf(f, gl, gl_intra),
    }


def brechas(y: np.ndarray, n_c: int | None = None) -> np.ndarray:
    """Brecha estimada construcción − observación en cada nivel (3 × n_sims)."""
    n_c = y.shape[0] // 2 if n_c is None else n_c
    por_nivel = y.reshape(y.shape[0], 3, 2, y.shape[2]).mean(axis=2)  # (n, 3, sims)
    return por_nivel[:n_c].mean(axis=0) - por_nivel[n_c:].mean(axis=0)


def tendencia(y: np.ndarray, n_c: int | None = None) -> dict:
    """Contraste de tendencia: t de Welch sobre s_i = media(nivel 3) − media(nivel 1)."""
    n_c = y.shape[0] // 2 if n_c is None else n_c
    s = y[:, 4:6, :].mean(axis=1) - y[:, 0:2, :].mean(axis=1)  # (n, sims)
    a, b = s[:n_c], s[n_c:]
    na, nb = a.shape[0], b.shape[0]
    va, vb = a.var(axis=0, ddof=1) / na, b.var(axis=0, ddof=1) / nb
    dif = a.mean(axis=0) - b.mean(axis=0)
    t = dif / np.sqrt(va + vb)
    gl = (va + vb) ** 2 / (va ** 2 / (na - 1) + vb ** 2 / (nb - 1))
    return {"dif": dif, "p_tend": 2 * stats.t.sf(np.abs(t), gl)}


def regla_conjunta(lrt: dict, ten: dict, alfa: float) -> np.ndarray:
    """Decisión del protocolo: LRT p < α  Y  contraste de tendencia p < α con estimación positiva."""
    return (lrt["p_lrt"] < alfa) & (ten["p_tend"] < alfa) & (ten["dif"] > 0)


def wilson(exitos: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """Intervalo de Wilson al 95 % para una proporción Monte Carlo."""
    if total == 0:
        return (np.nan, np.nan)
    p = exitos / total
    den = 1 + z ** 2 / total
    centro = (p + z ** 2 / (2 * total)) / den
    medio = z * np.sqrt(p * (1 - p) / total + z ** 2 / (4 * total ** 2)) / den
    return (centro - medio, centro + medio)
