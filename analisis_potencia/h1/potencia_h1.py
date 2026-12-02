#!/usr/bin/env python3
"""Análisis de potencia y sensibilidad para H1 (constructores vs observadores).

H1 se prueba con t de Welch bilateral sobre UN valor por participante: el promedio
de sus seis ln(precio). Por eso la unidad del cálculo son las personas, no los
registros: las seis valoraciones de una persona están fuertemente correlacionadas
(comparten su nivel general de precios) y no equivalen a seis observaciones.

Cálculos (sin datos reales):
1. Potencia exacta de la t para dos muestras con la distribución t no central
   (α = 0,05 bilateral; grupos iguales; gl = 2n − 2). Con varianzas iguales,
   Welch da prácticamente la misma potencia; se verifica por simulación.
2. d mínima detectable (80 %) para cada n, y n necesario para cada d.
3. Traducción de d a diferencia porcentual de precios: Δlog = d · DE_entre, donde
   DE_entre = √(σu² + σe²/6) es la DE de los promedios por persona. Como esa DE
   no se conoce, se muestran tres escenarios.
4. Efecto de diseño: cuántas «observaciones independientes» equivalen a las seis
   valoraciones de una persona, 1 + (6 − 1)·ICC (Kish, 1965).

Uso:
    python potencia_h1.py                 # escribe en analisis_potencia/resultados/h1 y figuras/h1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import optimize, stats  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
ALFA, OBJETIVO, REGISTROS = 0.05, 0.80, 6
SEMILLA = 20261202
N_GRILLA = [10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100]
D_GRILLA = [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2]
# DE entre personas de su promedio de ln(precio). 0,70 es el supuesto de la simulación de H2.
DE_ENTRE = {"0,40 (personas parecidas)": 0.40, "0,70 (supuesto de H2)": 0.70, "1,00 (muy heterogéneas)": 1.00}
SIGMA_U, SIGMA_E = 0.70, {"bajo": 0.15, "medio": 0.25, "alto": 0.40}
CATEG = ["#257de0", "#f47230", "#00b894"]
TINTA, TINTA2 = "#191919", "#666666"


def potencia(n: int, d: float, alfa: float = ALFA) -> float:
    """Potencia de la t bilateral con n por grupo y tamaño d (éxito en la dirección de H1)."""
    gl = 2 * n - 2
    return float(stats.nct.sf(stats.t.ppf(1 - alfa / 2, gl), gl, d * np.sqrt(n / 2)))


def d_minima(n: int) -> float:
    return float(optimize.brentq(lambda d: potencia(n, d) - OBJETIVO, 0.01, 5))


def n_necesario(d: float) -> int:
    n = 2
    while potencia(n, d) < OBJETIVO:
        n += 1
    return n


def verificar_welch(n: int, d: float, sims: int, rng: np.random.Generator) -> dict:
    """Potencia de Welch por simulación (varianzas iguales) para comparar con la fórmula."""
    a = rng.normal(d, 1, (sims, n))
    b = rng.normal(0, 1, (sims, n))
    r = stats.ttest_ind(a, b, axis=1, equal_var=False)
    p = float(np.mean((r.pvalue < ALFA) & (r.statistic > 0)))
    return {"n_por_grupo": n, "d": d, "potencia_formula": round(potencia(n, d), 4), "potencia_welch_simulada": round(p, 4),
            "simulaciones": sims}


def main() -> int:
    ap = argparse.ArgumentParser(description="Potencia y sensibilidad de H1")
    ap.add_argument("--output", default=str(RAIZ / "resultados" / "h1"))
    ap.add_argument("--figuras", default=str(RAIZ / "figuras" / "h1"))
    ap.add_argument("--sims", type=int, default=20000, help="Simulaciones para verificar Welch")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    salida, figuras = Path(a.output), Path(a.figuras)
    salida.mkdir(parents=True, exist_ok=True)
    figuras.mkdir(parents=True, exist_ok=True)

    sens = []
    for n in N_GRILLA:
        d = d_minima(n)
        fila = {"n_por_grupo": n, "participantes_totales": 2 * n, "registros_totales": 2 * n * REGISTROS,
                "d_minima_80": round(d, 3)}
        for nombre, de in DE_ENTRE.items():
            fila[f"diferencia_minima_pct_DE_{de:.2f}"] = round(100 * np.expm1(d * de), 1)
        sens.append(fila)
    sens = pd.DataFrame(sens)
    req = pd.DataFrame([{"d": d, "n_por_grupo": n_necesario(d), "participantes_totales": 2 * n_necesario(d),
                         "registros_totales": 2 * n_necesario(d) * REGISTROS,
                         **{f"diferencia_pct_DE_{de:.2f}": round(100 * np.expm1(d * de), 1) for de in DE_ENTRE.values()}}
                        for d in D_GRILLA])
    pot = pd.DataFrame([{"d": d, "potencia_n15": round(potencia(15, d), 3), "potencia_n20": round(potencia(20, d), 3),
                         "potencia_n30": round(potencia(30, d), 3)} for d in D_GRILLA])
    diseno = []
    for nombre, se in SIGMA_E.items():
        icc = SIGMA_U ** 2 / (SIGMA_U ** 2 + se ** 2)
        ed = 1 + (REGISTROS - 1) * icc
        diseno.append({"escenario_sigma_e": nombre, "sigma_u": SIGMA_U, "sigma_e": se, "icc": round(icc, 3),
                       "efecto_de_diseno": round(ed, 2), "observaciones_efectivas_por_persona": round(REGISTROS / ed, 2),
                       "de_promedio_por_persona": round(float(np.sqrt(SIGMA_U ** 2 + se ** 2 / REGISTROS)), 3)})
    diseno = pd.DataFrame(diseno)
    rng = np.random.default_rng(SEMILLA)
    verif = [verificar_welch(n, d, a.sims, rng) for n, d in ((15, 1.06), (15, 0.8), (30, 0.74), (30, 0.5))]

    for nombre, tab in (("sensibilidad_d_minima", sens), ("n_necesario", req), ("potencia_n15_n20_n30", pot),
                        ("efecto_de_diseno", diseno)):
        tab.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    (salida / "verificacion_welch.json").write_text(json.dumps(verif, indent=2, ensure_ascii=False), encoding="utf-8")

    # Figura: diferencia mínima detectable (%) según n, para tres supuestos de heterogeneidad.
    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": "#e7e7e7",
                         "savefig.bbox": "tight", "savefig.dpi": 180})
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    for color, (nombre, de) in zip(CATEG, DE_ENTRE.items()):
        col = f"diferencia_minima_pct_DE_{de:.2f}"
        ax.plot(sens.n_por_grupo, sens[col], color=color, linewidth=2, marker="o", markersize=4, label=f"DE entre personas = {nombre}")
        v15 = float(sens.loc[sens.n_por_grupo == 15, col].iloc[0])
        ax.annotate(f"+{v15:.0f} %", (15, v15), textcoords="offset points", xytext=(6, 4), fontsize=8, color=TINTA)
    for x in (15, 30):
        ax.axvline(x, color=TINTA2, linestyle=":", linewidth=1)
    marcas = [15, 30, 50, 80, 100]
    ax.set_xticks(marcas, [f"{n}\n{2 * n} pers.\n{12 * n} reg." for n in marcas], fontsize=8)
    ax.set_xlabel("Participantes por grupo (debajo: total de personas y de registros)", color=TINTA2)
    ax.set_ylabel("Diferencia mínima detectable (constructores vs observadores)", color=TINTA2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"+{v:.0f} %" if v > 0 else "0 %"))
    ax.set_ylim(0, None)
    ax.legend(fontsize=9, frameon=False)
    ax.set_title("Sensibilidad de H1: diferencia de precios detectable con 80 % de potencia", loc="left", fontweight="bold")
    fig.text(0.01, -0.05, "t de Welch sobre un valor por persona (promedio de sus 6 ln precios). La misma d corresponde a "
             "diferencias de precio\ndistintas según cuánto varían las personas en su nivel general de precios.", color=TINTA2, fontsize=8)
    fig.tight_layout()
    fig.savefig(figuras / "sensibilidad_h1.png")
    plt.close(fig)

    print(sens.to_string(index=False))
    print(json.dumps(verif, indent=1))
    print(f"Tablas en {salida.resolve()}; figura en {figuras.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
