"""Validación contra el procedimiento REAL del análisis experimental.

Para cada experimento simulado se ejecutan las mismas funciones que se aplicarán a
los datos reales — ``ikea_analisis.estadistica.modelo_mixto`` (LRT, statsmodels) y
``ikea_analisis.estadistica.contraste_tendencia`` (Welch) — y se comparan sus
decisiones con las de la versión rápida vectorizada (``pruebas``), incluida la
regla conjunta de H2. También se registran los ajustes que no convergen.
"""
from __future__ import annotations

import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .pruebas import lrt_mixto, regla_conjunta, tendencia
from .simulacion import a_dataframe, matrices_disenio, simular

# analisis_potencia/h2/potencia_h2/validacion.py → raíz del repositorio = parents[3]
ANALISIS_EXPERIMENTAL = Path(__file__).resolve().parents[3] / "analisis_efecto_ikea"


def _importar_analisis_real():
    """Importa las funciones del análisis experimental (carpeta hermana del repositorio)."""
    if str(ANALISIS_EXPERIMENTAL) not in sys.path:
        sys.path.insert(0, str(ANALISIS_EXPERIMENTAL))
    from ikea_analisis.estadistica import contraste_tendencia, modelo_mixto
    return modelo_mixto, contraste_tendencia


def _ajustar_uno(args: tuple) -> tuple[float, float, float, float, str]:
    """Aplica el análisis real a un experimento. Devuelve (χ², p LRT, estimación y p del contraste, estado)."""
    y, n_c = args
    warnings.filterwarnings("ignore")
    modelo_mixto, contraste_tendencia = _importar_analisis_real()
    datos = a_dataframe(y, n_c)
    r = modelo_mixto(datos)
    t = contraste_tendencia(datos)
    if r.get("estado") != "ok":
        return (np.nan, np.nan, np.nan, np.nan, r.get("motivo", "no_ejecutado")[:120])
    return (r["chi2_interaccion"], r["p_interaccion"], t["estimacion_log"], t["p_bilateral"], "ok")


def comparar(semilla: int, n_por_grupo: int, delta: float, sigma_e: float, sigma_u: float,
             sigma_s: float, patron: tuple, n_sims: int, base: dict, procesos: int | None = None,
             alfa: float = 0.05) -> dict:
    """Ejecuta el análisis real y la versión rápida sobre los mismos datos simulados."""
    rng = np.random.default_rng([semilla, 999, n_por_grupo, int(delta * 1000), int(sigma_s * 1000)])
    y = simular(rng, n_por_grupo, delta, sigma_e, sigma_u, sigma_s, patron, n_sims, base)
    xb, xc = matrices_disenio(n_por_grupo)
    rapido = lrt_mixto(y, xb, xc)
    ten = tendencia(y)
    conj_rapida = regla_conjunta(rapido, ten, alfa)
    procesos = procesos or max(1, min(8, (os.cpu_count() or 2) - 1))
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        reales = list(ex.map(_ajustar_uno, [(y[:, :, k], n_por_grupo) for k in range(n_sims)], chunksize=8))
    chi2_real, p_real, est_real, pt_real = (np.array([r[i] for r in reales], dtype=float) for i in range(4))
    fallos = [r[4] for r in reales if r[4] != "ok"]
    ok = ~np.isnan(chi2_real)
    dif = np.abs(chi2_real[ok] - rapido["chi2"][ok])
    conj_real = (p_real < alfa) & (pt_real < alfa) & (est_real > 0)
    return {
        "n_por_grupo": n_por_grupo, "delta": delta, "sigma_e": sigma_e, "sigma_s": sigma_s,
        "simulaciones": n_sims,
        "ajustes_no_convergentes": len(fallos),
        "motivos_no_convergencia": sorted(set(fallos))[:5],
        "max_dif_abs_chi2": float(dif.max()) if ok.any() else None,
        "mediana_dif_abs_chi2": float(np.median(dif)) if ok.any() else None,
        "max_dif_abs_estimacion_tendencia": float(np.nanmax(np.abs(est_real[ok] - ten["dif"][ok]))) if ok.any() else None,
        "decisiones_iguales_pct": float(100 * np.mean((p_real[ok] < alfa) == (rapido["p_lrt"][ok] < alfa))) if ok.any() else None,
        "decisiones_regla_conjunta_iguales_pct": float(100 * np.mean(conj_real[ok] == conj_rapida[ok])) if ok.any() else None,
        "rechazos_modelo_real": int(np.sum(p_real[ok] < alfa)),
        "rechazos_version_rapida": int(np.sum(rapido["p_lrt"][ok] < alfa)),
        "respaldos_regla_conjunta_real": int(np.sum(conj_real[ok])),
        "ajustes_validos": int(ok.sum()),
    }
