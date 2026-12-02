#!/usr/bin/env python3
"""Análisis de potencia y sensibilidad por simulación Monte Carlo para H2.

H2: la diferencia de valoración entre constructores y observadores aumenta con la
dificultad. Se evalúa el procedimiento de decisión del protocolo definitivo:

    regla conjunta = LRT de la interacción (modelo mixto original, p < 0,05)
                     Y contraste de tendencia (Welch sobre N3 − N1, p < 0,05, estimación > 0)

y, como referencia, la LRT sola (prueba original), la F exacta y el contraste solo.

NO usa datos reales: todo se simula, con semilla fija. Cada persona aporta 6
registros correlacionados; los registros nunca se tratan como independientes.

Uso (desde cualquier carpeta):
    python simular_potencia_h2.py                         # completo (5.000 simulaciones por escenario)
    python simular_potencia_h2.py --sims 500 --validacion 50   # versión rápida
    python simular_potencia_h2.py --solo-graficos          # rehace tablas derivadas y figuras sin simular
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from potencia_h2 import analitico as A
from potencia_h2 import escenarios as E
from potencia_h2 import graficos as G
from potencia_h2.pruebas import brechas, lrt_mixto, regla_conjunta, tendencia, wilson
from potencia_h2.simulacion import matrices_disenio, simular
from potencia_h2.validacion import comparar

RAIZ = Path(__file__).resolve().parents[1]               # analisis_potencia/
SALIDA = RAIZ / "resultados" / "h2"
FIGURAS = RAIZ / "figuras" / "h2"
ARCHIVO_ANTERIOR = SALIDA / "archivo_2026-11-26_solo_LRT"
METRICAS = ["potencia_lrt", "potencia_f", "potencia_tendencia", "tendencia_signo_contrario", "potencia_conjunta",
            "conjunta_y_brechas_ordenadas", "lrt_y_brecha_3_mayor_1", "lrt_y_brecha_monotona", "tendencia_bilateral"]


def evaluar_celda(tarea: tuple) -> dict:
    """Simula una combinación de parámetros y resume las tasas de rechazo.

    ``tarea`` = (semilla, ids, n, delta, sigma_e, sigma_s, patron, n_sims, alfa, extra), donde
    ``extra`` admite n_obs, sigma_e_obs, residuo y redondeo (escenarios de robustez).
    """
    semilla, ids, n, delta, sigma_e, sigma_s, patron, n_sims, alfa, extra = tarea
    rng = np.random.default_rng([semilla, *ids])
    n_obs = extra.get("n_obs", n)
    y = simular(rng, n, delta, sigma_e, E.SIGMA_U, sigma_s, patron, n_sims, E.BASE, n_obs=n_obs,
                sigma_e_obs=extra.get("sigma_e_obs"), residuo=extra.get("residuo", "normal"),
                redondeo=extra.get("redondeo", False))
    xb, xc = matrices_disenio(n, n_obs)
    lrt = lrt_mixto(y, xb, xc)
    ten = tendencia(y, n)
    b = brechas(y, n)
    sig_lrt = lrt["p_lrt"] < alfa
    sig_ten = ten["p_tend"] < alfa
    conj = regla_conjunta(lrt, ten, alfa)
    ordenadas = (b[0] < b[1]) & (b[1] < b[2])
    fila = {"n_por_grupo": n, "n_constructores": n, "n_observadores": n_obs, "delta": delta,
            "prima_adicional_pct": round(100 * math.expm1(delta), 1), "sigma_e": sigma_e, "sigma_s": sigma_s,
            "simulaciones": n_sims}
    mascaras = {
        "potencia_lrt": sig_lrt,                                    # prueba original sola
        "potencia_f": lrt["p_f"] < alfa,                            # F exacta (referencia)
        "potencia_tendencia": sig_ten & (ten["dif"] > 0),           # contraste solo, dirección predicha
        "tendencia_signo_contrario": sig_ten & (ten["dif"] < 0),
        "potencia_conjunta": conj,                                  # DECISIÓN DE H2 (protocolo)
        "conjunta_y_brechas_ordenadas": conj & ordenadas,          # además N1 < N2 < N3 descriptivo
        "lrt_y_brecha_3_mayor_1": sig_lrt & (b[2] > b[0]),
        "lrt_y_brecha_monotona": sig_lrt & ordenadas,
        "tendencia_bilateral": sig_ten,                             # para error tipo I bilateral
    }
    for nombre, m in mascaras.items():
        k = int(m.sum())
        lo, hi = wilson(k, n_sims)
        fila[nombre], fila[nombre + "_ic_inf"], fila[nombre + "_ic_sup"] = k / n_sims, lo, hi
    return fila


def _ejecutar(tareas: list[tuple], procesos: int) -> list[dict]:
    if procesos <= 1:
        return [evaluar_celda(t) for t in tareas]
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        return list(ex.map(evaluar_celda, tareas, chunksize=4))


def correr(semilla: int, n_sims: int, alfa: float, procesos: int) -> dict[str, pd.DataFrame]:
    """Ejecuta las grillas de simulación (los identificadores de semilla de las tres primeras
    grillas son los mismos de la versión anterior, de modo que sus resultados se reproducen)."""
    se_items = list(E.SIGMA_E.items())
    ss_items = list(E.SIGMA_S.items())
    crec = E.PATRONES["creciente"]
    t_pr, m_pr, t_fi, m_fi, t_pa, m_pa, t_ro, m_ro = [], [], [], [], [], [], [], []
    for i_e, (ne, se) in enumerate(se_items):
        for i_s, (ns, ss) in enumerate(ss_items):
            for i_n, n in enumerate(E.N_POR_GRUPO):
                for i_d, d in enumerate(E.DELTAS):
                    t_pr.append((semilla, (1, i_e, i_s, i_n, i_d), n, d, se, ss, crec, n_sims, alfa, {}))
                    m_pr.append({"escenario_e": ne, "escenario_s": ns, "patron": "creciente"})
        for i_n, n in enumerate(E.N_SENSIBILIDAD):
            for i_d, d in enumerate(E.DELTAS_FINOS):
                # ids de la grilla fina: los n = 15 y 30 conservan su posición anterior (0 y 1).
                pos_n = {15: 0, 30: 1}.get(n, 10 + i_n)
                t_fi.append((semilla, (2, i_e, pos_n, i_d), n, d, se, 0.0, crec, n_sims, alfa, {}))
                m_fi.append({"escenario_e": ne, "patron": "creciente"})
        for i_r, (nombre, (param, desc)) in enumerate(E.ROBUSTEZ.items()):
            for n in param.get("n", E.N_ROBUSTEZ):
                for i_d, d in enumerate(E.DELTAS_ROBUSTEZ):
                    extra = {"residuo": param.get("residuo", "normal"), "redondeo": param.get("redondeo", False)}
                    if "factor_n_obs" in param:
                        extra["n_obs"] = int(round(n * param["factor_n_obs"]))
                    if "sigma_e_obs_factor" in param:
                        extra["sigma_e_obs"] = se * param["sigma_e_obs_factor"]
                    t_ro.append((semilla, (4, i_e, i_r, n, i_d), n, d, se, param.get("sigma_s", 0.0), crec, n_sims, alfa, extra))
                    m_ro.append({"escenario_e": ne, "escenario": nombre, "descripcion": desc})
    for i_p, (np_, w) in enumerate(E.PATRONES.items()):
        for i_n, n in enumerate(E.N_PATRONES):
            t_pa.append((semilla, (3, i_p, i_n), n, E.DELTA_PATRONES, E.SIGMA_E["medio"], 0.0, w, n_sims, alfa, {}))
            m_pa.append({"escenario_e": "medio", "patron": np_})
    salida = {}
    for nombre, tareas, meta in (("principal", t_pr, m_pr), ("fina", t_fi, m_fi), ("patrones", t_pa, m_pa), ("robustez", t_ro, m_ro)):
        t0 = time.time()
        filas = _ejecutar(tareas, procesos)
        salida[nombre] = pd.DataFrame([{**m, **f} for m, f in zip(meta, filas)])
        print(f"  grilla {nombre}: {len(tareas)} escenarios en {time.time() - t0:.0f} s")
    return salida


def _cruce(x: np.ndarray, p: np.ndarray, objetivo: float) -> float:
    """Primer x donde la curva de potencia alcanza el objetivo (interpolación lineal)."""
    for k in range(len(x)):
        if p[k] >= objetivo:
            if k == 0:
                return float(x[0])
            return float(x[k - 1] + (objetivo - p[k - 1]) * (x[k] - x[k - 1]) / (p[k] - p[k - 1]))
    return float("nan")


PRUEBAS = (("lrt", "potencia_lrt"), ("tendencia", "potencia_tendencia"), ("conjunta", "potencia_conjunta"))


def derivar(t: dict[str, pd.DataFrame], objetivo: float) -> dict[str, pd.DataFrame]:
    """Tablas de n requerido, sensibilidad (efecto mínimo detectable) y error tipo I."""
    reg = E.REGISTROS_POR_PARTICIPANTE
    pr = t["principal"]
    req = []
    for (ne, ss, d), g in pr[pr.delta > 0].groupby(["escenario_e", "sigma_s", "delta"]):
        g = g.sort_values("n_por_grupo")
        for prueba, col in PRUEBAS:
            n_int = _cruce(g.n_por_grupo.to_numpy(), g[col].to_numpy(), objetivo)
            fila = {"escenario_e": ne, "sigma_e": E.SIGMA_E[ne], "sigma_s": ss, "delta": d,
                    "prima_adicional_pct": round(100 * math.expm1(d), 1), "prueba": prueba,
                    "potencia_con_15": float(g.loc[g.n_por_grupo == 15, col].iloc[0]),
                    "potencia_con_30": float(g.loc[g.n_por_grupo == 30, col].iloc[0]),
                    "n_interpolado": math.ceil(n_int) if np.isfinite(n_int) else float("nan")}
            fila["n_requerido_texto"] = ("≤15" if fila["potencia_con_15"] >= objetivo else
                                         str(fila["n_interpolado"]) if np.isfinite(n_int) else f">{max(E.N_POR_GRUPO)}")
            fila["participantes_totales"] = 2 * fila["n_interpolado"] if np.isfinite(n_int) else float("nan")
            fila["registros_totales"] = reg * fila["participantes_totales"] if np.isfinite(n_int) else float("nan")
            for tasa in E.TASAS_PERDIDA:
                fila[f"reclutar_por_grupo_con_{int(tasa * 100)}pct_perdida"] = (
                    math.ceil(fila["n_interpolado"] / (1 - tasa)) if np.isfinite(n_int) else float("nan"))
            req.append(fila)
    mde = []
    for (ne, n), g in t["fina"].groupby(["escenario_e", "n_por_grupo"]):
        g = g.sort_values("delta")
        for prueba, col in PRUEBAS:
            x = _cruce(g.delta.to_numpy(), g[col].to_numpy(), objetivo)
            ok = np.isfinite(x)
            mde.append({"escenario_e": ne, "sigma_e": E.SIGMA_E[ne], "n_por_grupo": n, "participantes_totales": 2 * n,
                        "registros_totales": 2 * n * reg, "prueba": prueba,
                        "delta_minimo": round(x, 3) if ok else float("nan"),
                        "prima_adicional_minima_pct": round(100 * math.expm1(x), 1) if ok else float("nan"),
                        "delta_minimo_en_unidades_de_sigma_e": round(x / E.SIGMA_E[ne], 2) if ok else float("nan")})
    nulo = pr[pr.delta == 0].copy()
    t1 = pd.DataFrame({"escenario_e": nulo.escenario_e, "sigma_e": nulo.sigma_e, "sigma_s": nulo.sigma_s,
                       "n_por_grupo": nulo.n_por_grupo, "simulaciones": nulo.simulaciones})
    for nombre, col in (("lrt", "potencia_lrt"), ("f", "potencia_f"), ("tendencia", "tendencia_bilateral"),
                        ("tendencia_direccional", "potencia_tendencia"), ("conjunta", "potencia_conjunta")):
        for suf in ("", "_ic_inf", "_ic_sup"):
            t1[f"tipo1_{nombre}{suf}"] = nulo[col + suf].to_numpy()
    return {"n_requerido": pd.DataFrame(req), "sensibilidad_mde": pd.DataFrame(mde), "error_tipo1": t1.reset_index(drop=True)}


def comparar_con_archivo(principal: pd.DataFrame, archivo: Path) -> dict:
    """Comprueba que la reorganización reproduce los resultados anteriores (misma semilla)."""
    previo = archivo / "principal.csv"
    if not previo.exists():
        return {"estado": "sin_archivo_anterior"}
    viejo = pd.read_csv(previo, encoding="utf-8-sig")
    clave = ["escenario_e", "sigma_s", "n_por_grupo", "delta"]
    u = principal.merge(viejo, on=clave, suffixes=("", "_anterior"))
    if u.empty:
        return {"estado": "sin_filas_comunes"}
    out = {"estado": "ok", "filas_comparadas": int(len(u))}
    for col in ("potencia_lrt", "potencia_f", "potencia_tendencia"):
        out[f"max_dif_abs_{col}"] = float(np.abs(u[col] - u[col + "_anterior"]).max())
    out["simulaciones_actuales"] = int(principal.simulaciones.iloc[0])
    out["simulaciones_anteriores"] = int(viejo.simulaciones.iloc[0])
    return out


def dibujar(t: dict[str, pd.DataFrame], d: dict[str, pd.DataFrame], figuras: Path) -> list[str]:
    """Genera todas las figuras a partir de las tablas de resultados."""
    figuras.mkdir(parents=True, exist_ok=True)
    t1 = d["error_tipo1"]
    fina = t["fina"]
    return [
        G.mde_vs_n(d["sensibilidad_mde"], figuras, E.REGISTROS_POR_PARTICIPANTE),
        G.sensibilidad(fina[fina.n_por_grupo.isin([E.N_PLAN, E.N_CAPACIDAD])], d["sensibilidad_mde"], figuras),
        G.potencia_vs_n(t["principal"], "conjunta", "Potencia de la regla conjunta de H2 (decisión del protocolo)", figuras),
        G.potencia_vs_n(t["principal"], "lrt", "Potencia de la LRT sola (prueba original de H2)", figuras),
        G.potencia_vs_n(t["principal"], "tendencia", "Potencia del contraste de tendencia solo (brecha creciente)", figuras),
        G.n_requerido(d["n_requerido"], figuras),
        G.patrones(t["patrones"], 30, figuras),
        G.error_tipo1(t1[t1.escenario_e == "medio"], 15, figuras),
        G.robustez(t["robustez"], 15, figuras),
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description="Potencia y sensibilidad por simulación para H2 (grupo × dificultad)")
    ap.add_argument("--sims", type=int, default=5000, help="Simulaciones por escenario (por defecto 5000)")
    ap.add_argument("--validacion", type=int, default=1000,
                    help="Experimentos analizados con las funciones reales (statsmodels) por escenario de validación; 0 = omitir")
    ap.add_argument("--semilla", type=int, default=E.SEMILLA)
    ap.add_argument("--output", default=str(SALIDA), help="Carpeta de tablas (por defecto analisis_potencia/resultados/h2)")
    ap.add_argument("--figuras", default=str(FIGURAS), help="Carpeta de figuras (por defecto analisis_potencia/figuras/h2)")
    ap.add_argument("--procesos", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--solo-graficos", action="store_true",
                    help="Recalcula tablas derivadas y figuras desde las simulaciones guardadas, sin simular")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    salida, figuras = Path(a.output), Path(a.figuras)
    salida.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    guardar = lambda nombre, tab: tab.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig", float_format="%.4f")  # noqa: E731

    if a.solo_graficos:
        t = {n: pd.read_csv(salida / f"{n}.csv", encoding="utf-8-sig") for n in ("principal", "fina", "patrones", "robustez")}
        d = derivar(t, E.POTENCIA_OBJETIVO)
        for nombre, tab in d.items():
            guardar(nombre, tab)
        for f in dibujar(t, d, figuras):
            print("Figura:", f)
        return 0

    print(f"Simulando ({a.sims} por escenario, semilla {a.semilla}, {a.procesos} procesos)…")
    t = correr(a.semilla, a.sims, E.ALFA, a.procesos)
    d = derivar(t, E.POTENCIA_OBJETIVO)
    for nombre, tab in {**t, **d}.items():
        guardar(nombre, tab)
    an = A.tablas(E.SIGMA_E, [x for x in E.DELTAS if x > 0] + [0.40], E.N_SENSIBILIDAD, E.REGISTROS_POR_PARTICIPANTE)
    for nombre, tab in an.items():
        guardar(nombre, tab)
    repro = comparar_con_archivo(t["principal"], ARCHIVO_ANTERIOR)
    (salida / "reproducibilidad_archivo_anterior.json").write_text(json.dumps(repro, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Comparación con la versión anterior:", repro)

    val = []
    if a.validacion > 0:
        print(f"Validando contra las funciones reales del análisis, {a.validacion} experimentos por escenario…")
        se = E.SIGMA_E["medio"]
        crec = E.PATRONES["creciente"]
        for delta, ss, k in ((0.0, 0.0, a.validacion), (0.0, E.SIGMA_S["con"], a.validacion),
                             (0.20, 0.0, max(50, a.validacion // 3))):
            r = comparar(a.semilla, 15, delta, se, E.SIGMA_U, ss, crec, k, E.BASE, procesos=a.procesos)
            lo, hi = wilson(r["rechazos_modelo_real"], r["ajustes_validos"])
            r["tasa_rechazo_lrt_real"], r["tasa_rechazo_lrt_ic95"] = r["rechazos_modelo_real"] / max(1, r["ajustes_validos"]), [lo, hi]
            lo, hi = wilson(r["respaldos_regla_conjunta_real"], r["ajustes_validos"])
            r["tasa_regla_conjunta_real"], r["tasa_regla_conjunta_ic95"] = r["respaldos_regla_conjunta_real"] / max(1, r["ajustes_validos"]), [lo, hi]
            val.append(r)
            print(f"  Δ={delta}, σs={ss}: no convergentes={r['ajustes_no_convergentes']}, máx |Δχ²|={r['max_dif_abs_chi2']:.2e}, "
                  f"decisiones LRT iguales={r['decisiones_iguales_pct']:.1f} %, regla conjunta iguales={r['decisiones_regla_conjunta_iguales_pct']:.1f} %, "
                  f"LRT real={100 * r['tasa_rechazo_lrt_real']:.1f} %, regla conjunta real={100 * r['tasa_regla_conjunta_real']:.1f} %")
        (salida / "validacion_modelo_real.json").write_text(json.dumps(val, indent=2, ensure_ascii=False), encoding="utf-8")

    figs = dibujar(t, d, figuras)
    parametros = {
        "semilla": a.semilla, "simulaciones_por_escenario": a.sims, "alfa": E.ALFA,
        "potencia_objetivo": E.POTENCIA_OBJETIVO, "n_por_grupo": E.N_POR_GRUPO, "deltas": E.DELTAS,
        "n_sensibilidad": E.N_SENSIBILIDAD, "deltas_finos": E.DELTAS_FINOS, "sigma_e": E.SIGMA_E,
        "sigma_u": E.SIGMA_U, "sigma_s": E.SIGMA_S, "efectos_fijos": E.BASE, "patrones": E.PATRONES,
        "delta_patrones": E.DELTA_PATRONES, "tasas_perdida": E.TASAS_PERDIDA,
        "robustez": {k: {"parametros": v[0], "descripcion": v[1]} for k, v in E.ROBUSTEZ.items()},
        "n_robustez": E.N_ROBUSTEZ, "deltas_robustez": E.DELTAS_ROBUSTEZ,
        "regla_de_decision": "LRT p < 0,05 Y contraste de tendencia p < 0,05 con estimación > 0",
        "registros_por_participante": E.REGISTROS_POR_PARTICIPANTE, "figuras": figs,
        "segundos": round(time.time() - t0, 1),
    }
    (salida / "parametros.json").write_text(json.dumps(parametros, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Listo en {time.time() - t0:.0f} s. Tablas en {salida.resolve()}; figuras en {figuras.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
