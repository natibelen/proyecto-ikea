"""Gráficos PNG del análisis experimental (descriptivos, H1, H2, variabilidad e influencia).

Estética común: construcción en azul y observación en naranja en todas las figuras,
precios en CLP sobre eje logarítmico (las diferencias proporcionales se ven iguales
en cualquier rango de precios), cambios y brechas en % sobre escala log-razón
(+50 % y −33 % quedan a la misma distancia de 0). No se grafica el tiempo de respuesta.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # Genera imágenes sin abrir ventanas de gráficos.
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter  # noqa: E402
from scipy import stats  # noqa: E402

TINTA, TINTA2, GRILLA, EJE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COLOR = {"construccion": "#257de0", "observacion": "#f47230"}
NOMBRE = {"construccion": "Construcción", "observacion": "Observación"}
ORDEN = ("construccion", "observacion")
NIVELES = {1: "Fácil", 2: "Medio", 3: "Difícil"}

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "font.size": 10,
    "text.color": TINTA, "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "axes.edgecolor": EJE, "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlecolor": TINTA, "legend.frameon": False,
    "savefig.dpi": 160, "savefig.bbox": "tight", "figure.facecolor": "white",
})


def _clp(x: float, _=None) -> str:
    """Etiqueta en pesos chilenos con punto de miles."""
    return f"${x:,.0f}".replace(",", ".") if x >= 1 else f"${x:.2f}".replace(".", ",")


def _pct_log(v: float, _=None) -> str:
    """Etiqueta en % para un valor en escala log-razón."""
    return f"{100 * np.expm1(v):+.0f} %".replace("+0 %", "0 %")


def _eje_clp(ax) -> None:
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
    ax.yaxis.set_major_formatter(FuncFormatter(_clp))
    ax.yaxis.set_minor_formatter(NullFormatter())


def _eje_pct(ax, valores) -> None:
    """Eje en escala log-razón con marcas en porcentajes legibles."""
    pcts = np.array([-75, -50, -33, -20, -10, 0, 10, 25, 50, 100, 200, 400])
    pos = np.log1p(pcts / 100)
    lo, hi = np.nanmin(valores), np.nanmax(valores)
    margen = max(0.08, 0.1 * (hi - lo))
    ax.set_ylim(min(lo, 0) - margen, max(hi, 0) + margen)
    ymin, ymax = ax.get_ylim()
    sel = (pos >= ymin) & (pos <= ymax)
    ax.set_yticks(pos[sel], [f"{p:+d} %".replace("+0 %", "0 %") for p in pcts[sel]])
    ax.axhline(0, color=TINTA2, linewidth=1, linestyle="--")


def _media_ic(x: np.ndarray) -> tuple[float, float, float]:
    """Media e IC 95 % t de una muestra (en la escala recibida)."""
    x = np.asarray(x, float)
    m = float(x.mean())
    if len(x) < 2:
        return m, np.nan, np.nan
    h = float(stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)))
    return m, m - h, m + h


def _jitter(n: int, semilla: int, ancho: float = 0.12) -> np.ndarray:
    return np.random.default_rng(semilla).uniform(-ancho, ancho, n)


def _guardar(fig, salida: Path, nombre: str) -> str:
    fig.savefig(salida / nombre)
    plt.close(fig)
    return nombre


def precios_por_joya(datos: pd.DataFrame, salida: Path) -> list[str]:
    """Precio promedio (CLP) por nivel, grupo y tipo de joya (descriptivo original)."""
    tabla = datos.groupby(["object_type", "group", "difficulty"])["price_clp"].mean()
    nombres = []
    for tipo, archivo in (("pulsera", "precios_pulseras.png"), ("collar", "precios_collares.png")):
        fig, ax = plt.subplots(figsize=(7, 4))
        for grupo in ORDEN:
            valores = [float(tabla.get((tipo, grupo, k), np.nan)) for k in NIVELES]
            ax.plot(list(NIVELES), valores, marker="o", color=COLOR[grupo], linewidth=2, label=NOMBRE[grupo])
        ax.set_xticks(list(NIVELES), list(NIVELES.values()))
        ax.set_xlabel("Nivel de dificultad")
        ax.set_ylabel("Precio promedio (CLP)")
        ax.yaxis.set_major_formatter(FuncFormatter(_clp))
        ax.set_title(f"Precio promedio asignado: {'pulseras' if tipo == 'pulsera' else 'collares'} (media aritmética)", loc="left")
        ax.legend()
        fig.tight_layout()
        nombres.append(_guardar(fig, salida, archivo))
    return nombres


def h1_individuales(pp: pd.DataFrame, salida: Path) -> str:
    """H1: un punto por participante (precio geométrico de sus 6 joyas) con media geométrica e IC 95 %."""
    fig, ax = plt.subplots(figsize=(6.5, 4.6))
    for k, grupo in enumerate(ORDEN):
        sub = pp[pp.group == grupo]
        if sub.empty:
            continue
        ax.scatter(k + _jitter(len(sub), 11 + k), sub["precio_geometrico_clp"], s=36, color=COLOR[grupo],
                   alpha=0.6, edgecolor="white", linewidth=0.8, zorder=3)
        m, lo, hi = _media_ic(sub["media_log"])
        ax.errorbar([k + 0.32], [np.exp(m)], yerr=[[np.exp(m) - np.exp(lo)], [np.exp(hi) - np.exp(m)]] if np.isfinite(lo) else None,
                    fmt="o", color=TINTA, markersize=7, capsize=4, linewidth=1.5, zorder=4)
        ax.annotate(f"{_clp(np.exp(m))}", (k + 0.32, np.exp(m)), textcoords="offset points", xytext=(8, -3), fontsize=8, color=TINTA)
    _eje_clp(ax)
    ax.set_xticks([0, 1], [f"{NOMBRE[g]}\n(n = {int((pp.group == g).sum())})" for g in ORDEN])
    ax.set_xlim(-0.5, 1.75)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Precio geométrico de las 6 joyas (CLP, escala log)")
    ax.set_title("H1: valoración de cada participante por grupo", loc="left")
    fig.text(0.01, -0.02, "Puntos: participantes. Negro: media geométrica del grupo con IC 95 % (t sobre el promedio de ln precio).",
             color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "h1_valoraciones_individuales.png")


def h1_todas_valoraciones(datos: pd.DataFrame, pp: pd.DataFrame, salida: Path) -> str:
    """H1: un punto por valoración (6 por persona) con la misma media geométrica e IC 95 % por persona.

    El IC se calcula sobre el promedio de ln precio de cada persona, igual que en H1,
    porque las 6 valoraciones de una misma persona no son independientes.
    """
    fig, ax = plt.subplots(figsize=(6.5, 4.6))
    for k, grupo in enumerate(ORDEN):
        sub = datos[datos.group == grupo]
        if sub.empty:
            continue
        ax.scatter(k + _jitter(len(sub), 21 + k, ancho=0.18), sub["price_clp"], s=18, color=COLOR[grupo],
                   alpha=0.45, edgecolor="white", linewidth=0.5, zorder=3)
        m, lo, hi = _media_ic(pp.loc[pp.group == grupo, "media_log"])
        ax.errorbar([k + 0.36], [np.exp(m)], yerr=[[np.exp(m) - np.exp(lo)], [np.exp(hi) - np.exp(m)]] if np.isfinite(lo) else None,
                    fmt="o", color=TINTA, markersize=7, capsize=4, linewidth=1.5, zorder=4)
        ax.annotate(f"{_clp(np.exp(m))}", (k + 0.36, np.exp(m)), textcoords="offset points", xytext=(8, -3), fontsize=8, color=TINTA)
    _eje_clp(ax)
    etiquetas = [f"{NOMBRE[g]}\n({int((datos.group == g).sum())} valoraciones, {int((pp.group == g).sum())} personas)"
                 for g in ORDEN]
    ax.set_xticks([0, 1], etiquetas)
    ax.set_xlim(-0.5, 1.8)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Precio asignado (CLP, escala log)")
    ax.set_title("H1: todas las valoraciones por grupo", loc="left")
    fig.text(0.01, -0.02, "Puntos: cada valoración (6 por persona). Negro: media geométrica del grupo con IC 95 % calculado\n"
             "por persona, porque las 6 valoraciones de una persona no son independientes.", color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "h1_valoraciones_todas.png")


def h2_trayectorias(pp: pd.DataFrame, salida: Path) -> str:
    """H2: trayectoria de cada participante a través de los tres niveles, un panel por grupo."""
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, grupo in zip(ejes, ORDEN):
        sub = pp[pp.group == grupo]
        for _, r in sub.iterrows():
            ax.plot(list(NIVELES), [r[f"precio_geometrico_n{k}_clp"] for k in NIVELES], color=COLOR[grupo],
                    alpha=0.3, linewidth=1)
        if len(sub):
            est = [_media_ic(sub[f"log_n{k}"]) for k in NIVELES]
            m = np.exp([e[0] for e in est])
            ax.plot(list(NIVELES), m, color=TINTA, linewidth=2.5, marker="o", markersize=6, zorder=4, label="Media geométrica (IC 95 %)")
            if all(np.isfinite(e[1]) for e in est):
                ax.errorbar(list(NIVELES), m, yerr=[m - np.exp([e[1] for e in est]), np.exp([e[2] for e in est]) - m],
                            fmt="none", ecolor=TINTA, capsize=4, linewidth=1.5, zorder=4)
        _eje_clp(ax)
        ax.set_xticks(list(NIVELES), list(NIVELES.values()))
        ax.set_xlabel("Nivel de dificultad")
        ax.set_title(f"{NOMBRE[grupo]} (n = {len(sub)})", loc="left", color=COLOR[grupo])
    ejes[0].set_ylabel("Precio geométrico pulsera + collar (CLP, log)")
    ejes[0].legend(loc="upper left", fontsize=8)
    fig.suptitle("H2: valoraciones de cada participante a través de los niveles", x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.text(0.01, -0.02, "Líneas finas: un participante (media geométrica de su pulsera y su collar en cada nivel).", color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "h2_trayectorias_individuales.png")


def h2_cambio_individual(pp: pd.DataFrame, tendencia: dict, salida: Path) -> str:
    """H2: cambio individual entre el nivel fácil y el difícil, por grupo, con media e IC 95 %."""
    fig, ax = plt.subplots(figsize=(6.8, 4.6))
    for k, grupo in enumerate(ORDEN):
        sub = pp[pp.group == grupo]
        if sub.empty:
            continue
        ax.scatter(k + _jitter(len(sub), 21 + k), sub["cambio_n3_n1"], s=36, color=COLOR[grupo], alpha=0.6,
                   edgecolor="white", linewidth=0.8, zorder=3)
        m, lo, hi = _media_ic(sub["cambio_n3_n1"])
        ax.errorbar([k + 0.32], [m], yerr=[[m - lo], [hi - m]] if np.isfinite(lo) else None, fmt="o", color=TINTA,
                    markersize=7, capsize=4, linewidth=1.5, zorder=4)
        ax.annotate(_pct_log(m), (k + 0.32, m), textcoords="offset points", xytext=(8, -3), fontsize=8, color=TINTA)
    _eje_pct(ax, pp["cambio_n3_n1"].to_numpy())
    pos = {g: int((pp[pp.group == g]["cambio_n3_n1"] > 0).sum()) for g in ORDEN}
    ax.set_xticks([0, 1], [f"{NOMBRE[g]}\n{pos[g]} de {int((pp.group == g).sum())} con cambio > 0" for g in ORDEN])
    ax.set_xlim(-0.5, 1.75)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Cambio de precio: difícil frente a fácil")
    titulo = "H2: cambio individual entre el nivel fácil y el difícil"
    ax.set_title(titulo, loc="left")
    nota = "Puntos: participantes (promedio pulsera y collar). Negro: media con IC 95 %."
    if tendencia.get("estado") == "ok":
        cifras = (f"{tendencia['incremento_proporcional_brecha_pct']:+.1f} % (IC 95 % {tendencia['ic95_pct'][0]:+.1f} a "
                  f"{tendencia['ic95_pct'][1]:+.1f} %)").replace(".", ",")
        nota += "\nDiferencia entre grupos (contraste de tendencia): " + cifras
    fig.text(0.01, -0.05, nota, color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "h2_cambio_individual.png")


def brechas_por_nivel(brechas: pd.DataFrame, salida: Path) -> str:
    """Brecha construcción − observación por nivel con IC 95 % (descriptivo, no son pruebas por nivel)."""
    fig, ax = plt.subplots(figsize=(7, 4.2))
    b = brechas.sort_values("difficulty")
    y = b["brecha_log"].to_numpy()
    lo = np.log1p(b["ic95_pct_inferior"].to_numpy() / 100)
    hi = np.log1p(b["ic95_pct_superior"].to_numpy() / 100)
    ax.plot(b["difficulty"], y, color=COLOR["construccion"], linewidth=1.5, alpha=0.5)
    ax.errorbar(b["difficulty"], y, yerr=[y - lo, hi - y], fmt="o", color=COLOR["construccion"], markersize=8,
                capsize=5, linewidth=1.5)
    for x, v in zip(b["difficulty"], y):
        ax.annotate(_pct_log(v), (x, v), textcoords="offset points", xytext=(12, -3), fontsize=9, color=TINTA)
    _eje_pct(ax, np.r_[y, lo, hi])
    ax.set_xticks(list(NIVELES), list(NIVELES.values()))
    ax.set_xlim(0.6, 3.5)
    ax.set_xlabel("Nivel de dificultad")
    ax.set_ylabel("Construcción frente a observación")
    ax.set_title("Brecha de valoración entre grupos por nivel (IC 95 %)", loc="left")
    fig.text(0.01, -0.03, "Razón de precios geométricos (pulsera y collar). Los IC describen la incertidumbre de cada brecha; "
             "no son pruebas por nivel.", color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "diferencia_porcentual_por_dificultad.png")


def influencia(loo: pd.DataFrame, resumen: dict, salida: Path) -> str:
    """Leave-one-out: estimación de H1 y del contraste de H2 al quitar a cada participante."""
    fig, ejes = plt.subplots(1, 2, figsize=(11, max(3.5, 0.16 * len(loo) + 1.5)), sharey=True)
    orden = loo.sort_values(["grupo", "participante_excluido"], key=lambda c: c.astype(str).str.zfill(4)).reset_index(drop=True)
    ypos = np.arange(len(orden))
    for ax, col, total, titulo in ((ejes[0], "h1_diferencia_pct", resumen["h1_estimacion_completa_pct"], "H1: diferencia entre grupos"),
                                   (ejes[1], "h2_incremento_pct", resumen["h2_estimacion_completa_pct"], "H2: incremento de la brecha (N3 vs N1)")):
        cambia = orden["h1_cambia_conclusion" if col.startswith("h1") else "h2_contraste_cambia_conclusion"]
        colores = [COLOR[g] for g in orden["grupo"]]
        ax.scatter(orden[col], ypos, c=colores, s=28, zorder=3, edgecolor=np.where(cambia, TINTA, "white"), linewidth=1.2)
        ax.axvline(total, color=TINTA, linewidth=1.5)
        ax.axvline(0, color=TINTA2, linewidth=1, linestyle="--")
        ax.set_title(titulo + "\n" + f"línea negra = con todos ({total:+.1f} %)".replace(".", ","), loc="left")
        ax.set_xlabel("Estimación al quitar a ese participante (%)")
    ejes[0].set_yticks(ypos, [f"{p} ({NOMBRE[g][:3].lower()}.)" for p, g in zip(orden["participante_excluido"], orden["grupo"])], fontsize=7)
    ejes[0].set_ylabel("Participante excluido")
    fig.suptitle("Influencia de cada participante (leave-one-out; descriptivo, no se excluye a nadie)", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.text(0.01, -0.01, "Azul: constructor excluido; naranja: observador excluido. Borde negro: al quitarlo cambia la "
             "conclusión (p < 0,05 y estimación positiva).", color=TINTA2, fontsize=8)
    fig.tight_layout()
    return _guardar(fig, salida, "influencia_leave_one_out.png")


def crear_graficos(datos: pd.DataFrame, pp: pd.DataFrame, brechas: pd.DataFrame, tendencia: dict,
                   loo: pd.DataFrame | None, resumen_loo: dict | None, salida: Path) -> list[str]:
    """Genera todas las figuras del análisis experimental.

    Returns:
        Nombres de los archivos PNG generados.
    """
    salida.mkdir(parents=True, exist_ok=True)
    nombres = precios_por_joya(datos, salida)
    nombres.append(h1_individuales(pp, salida))
    nombres.append(h1_todas_valoraciones(datos, pp, salida))
    nombres.append(h2_trayectorias(pp, salida))
    nombres.append(h2_cambio_individual(pp, tendencia, salida))
    if brechas["brecha_log"].notna().all():
        nombres.append(brechas_por_nivel(brechas, salida))
    if loo is not None and len(loo) and resumen_loo and resumen_loo.get("estado") == "ok":
        nombres.append(influencia(loo, resumen_loo, salida))
    return nombres
