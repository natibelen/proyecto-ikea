"""Figuras del análisis de potencia de H2 (PNG para el informe y la presentación).

Paleta validada (modo claro, superficie blanca):
- Rampa ordinal azul de 5 pasos para el tamaño del efecto Δ (más oscuro = mayor).
- Categórica de 3 colores (azul, naranja, aqua) para escenarios o pruebas,
  siempre con etiqueta directa o leyenda (dos de ellos tienen contraste < 3:1).
Convención: línea continua = regla conjunta (decisión de H2); discontinua = LRT sola.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

TINTA, TINTA2, GRILLA, EJE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
RAMPA = ["#84b9f3", "#519ced", "#257de0", "#1757ac", "#0e3d7e"]
CATEG = ["#257de0", "#f47230", "#00b894"]
DELTAS_GRAFICO = [0.05, 0.10, 0.15, 0.20, 0.30]
NOMBRE_SE = {"bajo": "σe = 0,15 (baja)", "medio": "σe = 0,25 (media)", "alto": "σe = 0,40 (alta)"}
NOMBRE_PRUEBA = {"lrt": "LRT sola (prueba original)", "tendencia": "contraste de tendencia",
                 "conjunta": "regla conjunta (decisión de H2)"}

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "font.size": 10,
    "text.color": TINTA, "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "axes.edgecolor": EJE, "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlecolor": TINTA, "legend.frameon": False,
    "figure.dpi": 100, "savefig.dpi": 180, "savefig.bbox": "tight", "figure.facecolor": "white",
})


def _pct(delta: float) -> str:
    return f"+{100 * np.expm1(delta):.0f} %"


def _coma(x: float, dec: int = 2) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


COMA = matplotlib.ticker.FuncFormatter(lambda x, _: _coma(x, 1))
PORC = matplotlib.ticker.FuncFormatter(lambda v, _: f"{100 * v:.0f} %")


def _guias(ax, n_plan: int | None = 15) -> None:
    ax.axhline(0.80, color=TINTA2, linestyle="--", linewidth=1)
    ax.set_ylim(0, 1.02)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0], ["0 %", "20 %", "40 %", "60 %", "80 %", "100 %"])
    if n_plan:
        ax.axvline(n_plan, color=TINTA2, linestyle=":", linewidth=1)


def _guardar(fig, salida: Path, nombre: str) -> str:
    fig.savefig(salida / nombre)
    plt.close(fig)
    return nombre


def potencia_vs_n(tabla: pd.DataFrame, prueba: str, titulo: str, salida: Path) -> str:
    """Potencia según n por grupo; un panel por escenario de σ_e, una línea por Δ."""
    col = {"lrt": "potencia_lrt", "tendencia": "potencia_tendencia", "conjunta": "potencia_conjunta"}[prueba]
    fig, ejes = plt.subplots(1, 3, figsize=(12, 3.9), sharey=True)
    for ax, (clave, nombre) in zip(ejes, NOMBRE_SE.items()):
        sub = tabla[(tabla.escenario_e == clave) & (tabla.sigma_s == 0) & (tabla.patron == "creciente")]
        for color, delta in zip(RAMPA, DELTAS_GRAFICO):
            d = sub[np.isclose(sub.delta, delta)].sort_values("n_por_grupo")
            ax.fill_between(d.n_por_grupo, d[col + "_ic_inf"], d[col + "_ic_sup"], color=color, alpha=0.18, linewidth=0)
            ax.plot(d.n_por_grupo, d[col], color=color, linewidth=2, marker="o", markersize=4,
                    label=f"Δ = {_coma(delta)} ({_pct(delta)})")
        _guias(ax)
        ax.set_title(nombre)
        ax.set_xlabel("Participantes por grupo")
        ax.set_xticks([15, 30, 50, 80, 100], ["15\n(plan)", "30", "50", "80", "100"])
    ejes[0].set_ylabel("Potencia")
    ejes[0].text(101, 0.815, "80 %", color=TINTA2, fontsize=8, ha="right", va="bottom")
    h, l = ejes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.06), fontsize=9,
               title="Δ = aumento de la brecha entre el nivel fácil y el difícil (escala log; % = prima adicional)", title_fontsize=9)
    fig.suptitle(titulo, x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    return _guardar(fig, salida, f"potencia_vs_n_{prueba}.png")


def sensibilidad(tabla: pd.DataFrame, mde: pd.DataFrame, salida: Path, ns: tuple[int, ...] = (15, 30)) -> str:
    """Potencia según Δ con n = 15 y n = 30 por grupo: regla conjunta (continua) y LRT sola (discontinua)."""
    fig, ejes = plt.subplots(1, len(ns), figsize=(10, 3.9), sharey=True)
    for ax, n in zip(np.atleast_1d(ejes), ns):
        for color, (clave, nombre) in zip(CATEG, NOMBRE_SE.items()):
            d = tabla[(tabla.n_por_grupo == n) & (tabla.escenario_e == clave)].sort_values("delta")
            ax.fill_between(d.delta, d.potencia_conjunta_ic_inf, d.potencia_conjunta_ic_sup, color=color, alpha=0.18, linewidth=0)
            ax.plot(d.delta, d.potencia_conjunta, color=color, linewidth=2, label=nombre)
            ax.plot(d.delta, d.potencia_lrt, color=color, linewidth=1.2, linestyle="--")
            m = mde[(mde.n_por_grupo == n) & (mde.escenario_e == clave) & (mde.prueba == "conjunta")]
            if len(m) and np.isfinite(m.delta_minimo.iloc[0]):
                x = m.delta_minimo.iloc[0]
                ax.plot([x], [0.8], marker="o", markersize=8, color=color, markeredgecolor="white", markeredgewidth=2, zorder=5)
                ax.annotate(_coma(x), (x, 0.8), textcoords="offset points", xytext=(4, -14), fontsize=8, color=TINTA)
        _guias(ax, None)
        ax.set_xlim(0, 0.6)
        ax.set_title(f"{n} participantes por grupo" + (" (plan)" if n == 15 else " (capacidad máxima)" if n == 30 else ""))
        ax.set_xlabel("Tamaño de la interacción Δ (log)")
        ax.xaxis.set_major_formatter(COMA)
        sec = ax.secondary_xaxis("top", functions=(lambda x: 100 * np.expm1(x), lambda p: np.log1p(p / 100)))
        sec.set_xlabel("Prima adicional en el nivel difícil (%)", color=TINTA2, fontsize=8)
        sec.tick_params(colors=TINTA2, labelsize=8)
    ejes[0].set_ylabel("Potencia")
    h, l = ejes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.05), fontsize=9,
               title="Variabilidad dentro de la persona · continua = regla conjunta (decisión de H2) · discontinua = LRT sola",
               title_fontsize=9)
    fig.suptitle("¿Qué tamaño de interacción podemos detectar? (punto = 80 % de potencia con la regla conjunta)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.08, 1, 0.97))
    return _guardar(fig, salida, "sensibilidad_n15_n30.png")


def mde_vs_n(mde: pd.DataFrame, salida: Path, registros: int = 6) -> str:
    """Análisis de sensibilidad: prima adicional mínima detectable (80 %) según n por grupo."""
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for color, (clave, nombre) in zip(CATEG, NOMBRE_SE.items()):
        for prueba, estilo, ancho in (("conjunta", "-", 2.2), ("lrt", "--", 1.2)):
            d = mde[(mde.escenario_e == clave) & (mde.prueba == prueba)].sort_values("n_por_grupo")
            d = d[np.isfinite(d.prima_adicional_minima_pct)]
            ax.plot(d.n_por_grupo, d.prima_adicional_minima_pct, color=color, linestyle=estilo, linewidth=ancho,
                    marker="o" if prueba == "conjunta" else None, markersize=4,
                    label=nombre if prueba == "conjunta" else None)
            fila = d[d.n_por_grupo == 15]
            if prueba == "conjunta" and len(fila):
                v = fila.prima_adicional_minima_pct.iloc[0]
                ax.annotate(f"+{v:.0f} %", (15, v), textcoords="offset points", xytext=(6, 4), fontsize=8, color=TINTA)
    for x in (15, 30):
        ax.axvline(x, color=TINTA2, linestyle=":", linewidth=1)
    ns = sorted(mde.n_por_grupo.unique())
    ax.set_xticks(ns, [f"{n}\n{2 * n} pers.\n{2 * n * registros} reg." for n in ns], fontsize=8)
    ax.set_xlabel("Participantes por grupo (debajo: total de personas y de registros)")
    ax.set_ylabel("Prima adicional mínima detectable")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"+{v:.0f} %" if v > 0 else "0 %"))
    ax.set_ylim(0, None)
    ax.legend(loc="upper right", fontsize=9, title="continua = regla conjunta · discontinua = LRT sola", title_fontsize=8)
    ax.set_title("Sensibilidad de H2: interacción detectable con 80 % de potencia", loc="left")
    fig.text(0.01, -0.04, "Prima adicional: cuánto mayor es, en proporción, la ventaja de los constructores en el nivel difícil que en el fácil.\n"
             "Simulación Monte Carlo con 6 registros por persona; los registros de una persona no se tratan como independientes.",
             color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "sensibilidad_mde_vs_n.png")


def n_requerido(req: pd.DataFrame, salida: Path) -> str:
    """Participantes por grupo necesarios para 80 % según Δ (regla conjunta; LRT sola discontinua)."""
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for color, (clave, nombre) in zip(CATEG, NOMBRE_SE.items()):
        for prueba, estilo, ancho in (("lrt", "--", 1.2), ("conjunta", "-", 2)):
            d = req[(req.escenario_e == clave) & (req.sigma_s == 0) & (req.prueba == prueba)].sort_values("delta")
            d = d[np.isfinite(d.n_interpolado)]
            ax.plot(d.delta, d.n_interpolado, color=color, linewidth=ancho, linestyle=estilo,
                    marker="o" if prueba == "conjunta" else None, markersize=5, label=nombre if prueba == "conjunta" else None)
    ax.axhline(15, color=TINTA2, linestyle=":", linewidth=1)
    ax.axhline(30, color=TINTA2, linestyle=":", linewidth=1)
    ax.text(0.302, 15.5, "plan: 15", color=TINTA2, fontsize=8, ha="right", va="bottom")
    ax.text(0.302, 30.5, "capacidad: 30", color=TINTA2, fontsize=8, ha="right", va="bottom")
    ax.set_xlabel("Tamaño de la interacción Δ (log)")
    ax.set_ylabel("Participantes por grupo para 80 %")
    ax.set_ylim(0, 105)
    ax.set_xticks([0.05, 0.10, 0.15, 0.20, 0.25, 0.30], ["0,05", "0,10", "0,15", "0,20", "0,25", "0,30"])
    ax.legend(loc="upper right", fontsize=9)
    ax.set_title("¿Cuántos participantes por grupo harían falta? (H2)", loc="left")
    fig.text(0.01, -0.05, "Continua: regla conjunta (decisión de H2); discontinua: LRT sola. Un punto en 15 significa «15 o menos»\n"
             "(la grilla empieza en 15). Sin punto: más de 100 por grupo. Total de personas = 2 × n; registros = 12 × n.",
             color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "n_requerido_80.png")


def patrones(tab: pd.DataFrame, n: int, salida: Path) -> str:
    """¿Distingue el procedimiento un aumento de la brecha de otros patrones?"""
    d = tab[tab.n_por_grupo == n].set_index("patron").loc[["creciente", "decreciente", "solo_medio"]]
    etiquetas = ["La brecha crece\n(lo que afirma H2)", "La brecha se achica\n(contradice H2)", "Sube solo en el nivel medio\n(no es H2)"]
    x = np.arange(3)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    series = [("potencia_lrt", "LRT sola significativa"),
              ("potencia_tendencia", "Contraste de tendencia: brecha creciente significativa"),
              ("potencia_conjunta", "Regla conjunta: H2 respaldada")]
    for k, (col, nombre) in enumerate(series):
        pos = x + (k - 1) * 0.27
        barras = ax.bar(pos, d[col], width=0.25, color=CATEG[k], label=nombre, edgecolor="white", linewidth=2)
        for b, v in zip(barras, d[col]):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{100 * v:.0f} %", ha="center", fontsize=8, color=TINTA)
    ax.set_xticks(x, etiquetas)
    ax.set_ylim(0, 1.1)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.set_ylabel("% de experimentos simulados")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, fontsize=9)
    ax.set_title(f"Mismo tamaño de interacción, distinto patrón (n = {n} por grupo)", loc="left")
    fig.tight_layout()
    return _guardar(fig, salida, f"patrones_interaccion_n{n}.png")


def error_tipo1(tab: pd.DataFrame, n: int, salida: Path) -> str:
    """Tasa de falsos positivos sin interacción real, por prueba y por estructura aleatoria."""
    d = tab[tab.n_por_grupo == n]
    pruebas = [("lrt", "LRT sola\n(nominal 5 %)"), ("f", "F exacta\n(nominal 5 %)"),
               ("tendencia", "Tendencia bilateral\n(nominal 5 %)"), ("conjunta", "Regla conjunta\n(nominal ≤ 2,5 %)")]
    x = np.arange(len(pruebas))
    fig, ax = plt.subplots(figsize=(9, 4))
    for k, (ss, nombre) in enumerate([(0.0, "Todas las personas reaccionan igual a la dificultad"),
                                     (0.10, "Las personas difieren en su reacción (σs = 0,10)")]):
        fila = d[np.isclose(d.sigma_s, ss)]
        vals = [fila[f"tipo1_{p}"].iloc[0] for p, _ in pruebas]
        inf = [fila[f"tipo1_{p}_ic_inf"].iloc[0] for p, _ in pruebas]
        sup = [fila[f"tipo1_{p}_ic_sup"].iloc[0] for p, _ in pruebas]
        pos = x + (k - 0.5) * 0.36
        ax.bar(pos, vals, width=0.34, color=CATEG[k], label=nombre, edgecolor="white", linewidth=2)
        ax.errorbar(pos, vals, yerr=[np.subtract(vals, inf), np.subtract(sup, vals)], fmt="none", ecolor=TINTA2, capsize=3, linewidth=1)
        for p, v, s in zip(pos, vals, sup):
            ax.text(p, s + 0.004, _coma(100 * v, 1) + " %", ha="center", fontsize=8, color=TINTA)
    ax.axhline(0.05, color=TINTA2, linestyle="--", linewidth=1)
    ax.axhline(0.025, color=TINTA2, linestyle=":", linewidth=1)
    ax.set_xticks(x, [p[1] for p in pruebas])
    ax.set_ylabel("Falsos positivos (sin interacción real)")
    ax.yaxis.set_major_formatter(PORC)
    ax.set_ylim(0, max(0.12, ax.get_ylim()[1] + 0.01))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, fontsize=9)
    ax.set_title(f"Control del error tipo I (n = {n} por grupo, σe media)", loc="left")
    fig.tight_layout()
    return _guardar(fig, salida, f"error_tipo1_n{n}.png")


def robustez(tab: pd.DataFrame, n: int, salida: Path) -> str:
    """Falsos positivos de la LRT sola y de la regla conjunta cuando se violan supuestos (Δ = 0)."""
    escenarios = list(dict.fromkeys(tab.escenario))
    fig, ejes = plt.subplots(1, 3, figsize=(13, 0.45 * len(escenarios) + 1.9), sharey=True, sharex=True)
    y = np.arange(len(escenarios))
    for ax, (clave, nombre) in zip(ejes, NOMBRE_SE.items()):
        sub = tab[(tab.delta == 0) & (tab.escenario_e == clave)]
        for k, (col, etiqueta) in enumerate((("potencia_lrt", "LRT sola (nominal 5 %)"),
                                              ("potencia_conjunta", "Regla conjunta (nominal ≤ 2,5 %)"))):
            vals, inf, sup = [], [], []
            for e in escenarios:
                fila = sub[sub.escenario == e]
                if (fila.n_constructores == n).any():
                    fila = fila[fila.n_constructores == n]
                vals.append(fila[col].iloc[0])
                inf.append(fila[col + "_ic_inf"].iloc[0])
                sup.append(fila[col + "_ic_sup"].iloc[0])
            pos = y + (k - 0.5) * 0.38
            ax.barh(pos, vals, height=0.36, color=CATEG[k], label=etiqueta, edgecolor="white", linewidth=1.5)
            ax.errorbar(vals, pos, xerr=[np.subtract(vals, inf), np.subtract(sup, vals)], fmt="none", ecolor=TINTA2,
                        capsize=2, linewidth=0.8)
            for p_, v_, s_ in zip(pos, vals, sup):
                ax.text(s_ + 0.003, p_, _coma(100 * v_, 1) + " %", va="center", fontsize=7, color=TINTA)
        ax.axvline(0.05, color=TINTA2, linestyle="--", linewidth=1)
        ax.axvline(0.025, color=TINTA2, linestyle=":", linewidth=1)
        ax.set_title(nombre)
        ax.xaxis.set_major_formatter(PORC)
        ax.set_xlabel("Falsos positivos (sin interacción real)")
        ax.grid(axis="y", visible=False)
    ejes[0].set_yticks(y, [tab[tab.escenario == e].descripcion.iloc[0] for e in escenarios], fontsize=8)
    ejes[0].invert_yaxis()
    h, l = ejes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.02), fontsize=9)
    fig.suptitle(f"Robustez del control de falsos positivos ({n} constructores; líneas en 5 % y 2,5 %)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    return _guardar(fig, salida, f"robustez_error_tipo1_n{n}.png")
