"""Análisis estadístico de las valoraciones monetarias del experimento IKEA.

Se analizan las seis joyas de cada participante conjuntamente. Para comparar
precios de distinta magnitud (pulseras y collares), las pruebas inferenciales
utilizan el logaritmo natural del precio, que conserva las diferencias relativas.

H1: t de Welch bilateral sobre el promedio de los seis logaritmos por participante;
    d de Cohen y g de Hedges con IC 95 %; diferencia porcentual con IC 95 %.
H2: modelo lineal mixto de log(precio) con interacción grupo × dificultad,
    ajustado por tipo de joya e intercepto aleatorio de participante (LRT, 2 gl),
    complementado con el contraste direccional de tendencia (Welch sobre el
    cambio individual nivel 3 − nivel 1) y la regla conjunta de decisión.

Las fórmulas están documentadas en PROTOCOLO_ANALISIS.md.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy import optimize, special, stats

GRUPOS = ("observacion", "construccion")


def _pc(x: float, dec: int = 1) -> str:
    """Porcentaje con signo y coma decimal (p. ej. «+12,3 %»)."""
    return f"{x:+.{dec}f} %".replace(".", ",")


def _num(x: float, dec: int = 3) -> str:
    return f"{x:.{dec}f}".replace(".", ",")
ALFA = 0.05
NIVELES = (1, 2, 3)


# ---------------------------------------------------------------------------
# Tablas por participante y descriptivos
# ---------------------------------------------------------------------------

def por_participante(datos: pd.DataFrame) -> pd.DataFrame:
    """Una fila por participante con las cantidades que usan H1 y H2 (escala log).

    Columnas:
        media_log      promedio de los 6 ln(precio) (variable de H1).
        log_n1..log_n3 promedio de ln(pulsera) y ln(collar) en cada nivel.
        cambio_n3_n1   log_n3 − log_n1 (variable del contraste de tendencia de H2).
        precio_geometrico_clp = exp(media_log); cambio_n3_n1_pct = 100·(exp(cambio) − 1).
    """
    t = datos.assign(log_precio=np.log(datos["price_clp"]))
    media = t.groupby(["participant", "group"])["log_precio"].mean().rename("media_log")
    niveles = t.pivot_table(index=["participant", "group"], columns="difficulty", values="log_precio", aggfunc="mean")
    niveles.columns = [f"log_n{int(c)}" for c in niveles.columns]
    pp = pd.concat([media, niveles], axis=1).reset_index()
    pp["cambio_n3_n1"] = pp["log_n3"] - pp["log_n1"]
    pp["precio_geometrico_clp"] = np.exp(pp["media_log"])
    for k in NIVELES:
        pp[f"precio_geometrico_n{k}_clp"] = np.exp(pp[f"log_n{k}"])
    pp["cambio_n3_n1_pct"] = 100 * np.expm1(pp["cambio_n3_n1"])
    return pp


def descriptivos(datos: pd.DataFrame) -> pd.DataFrame:
    """Descriptivos de precios originales (CLP) por grupo, joya y nivel.

    Unidad: registro. En cada celda grupo × joya × nivel hay exactamente un
    registro por participante, por lo que n_registros = n_participantes.
    No mezcla directamente los precios de collares y pulseras.
    """
    g = datos.groupby(["group", "object_type", "difficulty"])
    tabla = g["price_clp"].agg(n_registros="count", media="mean", mediana="median", desviacion="std",
                               minimo="min", maximo="max").reset_index()
    tabla.insert(3, "n_participantes", g["participant"].nunique().to_numpy())
    tabla["media_geometrica"] = g["price_clp"].apply(lambda x: float(np.exp(np.log(x).mean()))).to_numpy()
    tabla.insert(0, "unidad", "registro")
    return tabla.round(2)


def descriptivos_participantes(pp: pd.DataFrame) -> pd.DataFrame:
    """Descriptivos por grupo calculados sobre participantes (un valor por persona).

    El valor de cada persona es su precio geométrico promedio de las 6 joyas
    (exp de la media de sus log-precios), la misma variable de H1.
    """
    filas = []
    for grupo, sub in pp.groupby("group"):
        x = sub["precio_geometrico_clp"]
        filas.append({"unidad": "participante", "group": grupo, "n_participantes": len(sub),
                      "n_registros": 6 * len(sub), "media": x.mean(), "mediana": x.median(),
                      "desviacion": x.std(ddof=1), "minimo": x.min(), "maximo": x.max(),
                      "media_geometrica": float(np.exp(sub["media_log"].mean())),
                      "de_log": float(sub["media_log"].std(ddof=1))})
    return pd.DataFrame(filas).round(4)


def resumen_por_nivel(datos: pd.DataFrame) -> pd.DataFrame:
    """Precio geométrico por grupo y nivel (unidad: participante).

    Para cada nivel, cada persona aporta el promedio de los logaritmos de
    pulsera y collar; la exponencial de la media de grupo es el precio geométrico.
    """
    trabajo = datos.assign(log_precio=np.log(datos["price_clp"]))
    por_persona = (
        trabajo.groupby(["participant", "group", "difficulty"], as_index=False)
        ["log_precio"].mean()
    )
    tabla = (
        por_persona.groupby(["group", "difficulty"])["log_precio"]
        .agg(n_participantes="count", media_log="mean")
        .reset_index()
    )
    tabla["precio_geometrico_clp"] = np.exp(tabla["media_log"])
    return tabla.drop(columns="media_log")


def brecha_por_nivel(resumen: pd.DataFrame) -> pd.DataFrame:
    """Diferencia porcentual constructor/observador por nivel (estimación puntual).

    Returns:
        Tres filas con precios geométricos por grupo y ``(constructor / observador − 1) × 100``.
    """
    tabla = resumen.pivot(index="difficulty", columns="group", values="precio_geometrico_clp")
    tabla = tabla.reindex(columns=list(GRUPOS))
    tabla["diferencia_porcentual"] = (tabla["construccion"] / tabla["observacion"] - 1) * 100
    return tabla.reset_index().round(2)


# ---------------------------------------------------------------------------
# Welch y tamaños del efecto
# ---------------------------------------------------------------------------

def _welch_basico(c: np.ndarray, o: np.ndarray) -> dict | None:
    """Diferencia de medias (c − o), error estándar, gl de Welch–Satterthwaite, t, p e IC 95 %."""
    c, o = np.asarray(c, float), np.asarray(o, float)
    if min(len(c), len(o)) < 2:
        return None
    vc, vo = c.var(ddof=1) / len(c), o.var(ddof=1) / len(o)
    ee2 = vc + vo
    if not np.isfinite(ee2) or ee2 <= 0:
        return None
    dif = float(c.mean() - o.mean())
    gl = ee2 ** 2 / (vc ** 2 / (len(c) - 1) + vo ** 2 / (len(o) - 1))
    ee = float(np.sqrt(ee2))
    t = dif / ee
    margen = float(stats.t.ppf(1 - ALFA / 2, gl) * ee)
    return {"dif": dif, "ee": ee, "gl": float(gl), "t": float(t), "p": float(2 * stats.t.sf(abs(t), gl)),
            "ic": (dif - margen, dif + margen)}


def factor_hedges(gl: float) -> float:
    """Factor exacto de corrección de Hedges: J = Γ(gl/2) / (√(gl/2) · Γ((gl−1)/2))."""
    return float(np.exp(special.gammaln(gl / 2) - 0.5 * np.log(gl / 2) - special.gammaln((gl - 1) / 2)))


def ic_d_no_central(d: float, n1: int, n2: int, nivel: float = 0.95) -> tuple[float, float]:
    """IC de la d de Cohen invirtiendo la distribución t no central (Steiger y Fouladi, 1997).

    t_obs = d·√(n1·n2/(n1+n2)) con gl = n1 + n2 − 2; se buscan los parámetros de
    no centralidad λ tales que P(T ≤ t_obs | λ) = 1 − α/2 y α/2, y se reconvierten a d.
    """
    gl = n1 + n2 - 2
    k = np.sqrt(n1 * n2 / (n1 + n2))
    t_obs = d * k
    a = (1 - nivel) / 2

    def raiz(prob: float) -> float:
        f = lambda lam: stats.nct.cdf(t_obs, gl, lam) - prob  # noqa: E731
        lo, hi = t_obs - 10, t_obs + 10
        while f(lo) < 0:
            lo -= 10
        while f(hi) > 0:
            hi += 10
        return optimize.brentq(f, lo, hi, xtol=1e-10)

    return float(raiz(1 - a) / k), float(raiz(a) / k)


def _welch(construccion: np.ndarray, observacion: np.ndarray) -> dict:
    """Welch bilateral, d de Cohen y g de Hedges (con IC 95 %) para dos muestras independientes.

    Args:
        construccion: Un promedio logarítmico por constructor.
        observacion: Un promedio logarítmico por observador.

    Returns:
        Estadísticos, tamaños del efecto e IC. Si faltan participantes o variación,
        devuelve ``estado='no_ejecutado'``.
    """
    c = np.asarray(construccion, dtype=float)
    o = np.asarray(observacion, dtype=float)
    if min(len(c), len(o)) < 2:
        return {"estado": "no_ejecutado", "motivo": "Se necesitan al menos 2 participantes por grupo."}
    w = _welch_basico(c, o)
    if w is None:
        return {"estado": "no_ejecutado", "motivo": "Varianza insuficiente para calcular Welch."}

    n1, n2 = len(c), len(o)
    var_c, var_o = float(c.var(ddof=1)), float(o.var(ddof=1))
    gl_conj = n1 + n2 - 2
    var_conjunta = ((n1 - 1) * var_c + (n2 - 1) * var_o) / gl_conj
    d = d_ic = g = g_ic = None
    j = factor_hedges(gl_conj) if gl_conj > 1 else None
    if var_conjunta > 0 and j is not None:
        d = w["dif"] / np.sqrt(var_conjunta)
        d_ic = ic_d_no_central(d, n1, n2)
        g, g_ic = j * d, (j * d_ic[0], j * d_ic[1])
    return {
        "estado": "ok",
        "n_construccion": n1,
        "n_observacion": n2,
        "t": round(w["t"], 5),
        "grados_libertad": round(w["gl"], 4),
        "p_bilateral": w["p"],
        "media_geometrica_construccion_clp": round(float(np.exp(c.mean())), 2),
        "media_geometrica_observacion_clp": round(float(np.exp(o.mean())), 2),
        "diferencia_logaritmica": round(w["dif"], 5),
        "error_estandar_log": round(w["ee"], 5),
        "ic95_diferencia_logaritmica": [round(w["ic"][0], 5), round(w["ic"][1], 5)],
        "diferencia_porcentual": round(float(100 * np.expm1(w["dif"])), 2),
        "ic95_porcentaje_inferior": round(float(100 * np.expm1(w["ic"][0])), 2),
        "ic95_porcentaje_superior": round(float(100 * np.expm1(w["ic"][1])), 2),
        "cohen_d": round(float(d), 4) if d is not None else None,
        "cohen_d_ic95": [round(x, 4) for x in d_ic] if d_ic else None,
        "hedges_g": round(float(g), 4) if g is not None else None,
        "hedges_g_ic95": [round(x, 4) for x in g_ic] if g_ic else None,
        "factor_hedges_J": round(j, 5) if j else None,
        "de_conjunta_log": round(float(np.sqrt(var_conjunta)), 5),
        "de_construccion_log": round(float(np.sqrt(var_c)), 5),
        "de_observacion_log": round(float(np.sqrt(var_o)), 5),
        "razon_varianzas": round(var_c / var_o, 4) if var_o > 0 else None,
        "nota_metodos": ("p e IC de la diferencia: Welch (no supone varianzas iguales). d y g usan la DE conjunta; "
                         "con grupos de igual tamaño coincide con la DE promedio √((s1²+s2²)/2). IC de d por "
                         "inversión de la t no central (gl = n1+n2−2); g = J·d y su IC = J·IC(d)."),
    }


def decision_h1(h1: dict) -> dict:
    """Regla de decisión de H1 (fijada en PROTOCOLO_ANALISIS.md)."""
    if h1.get("estado") != "ok":
        return {"codigo": "no_ejecutado", "texto": "H1 no se pudo evaluar: " + h1.get("motivo", "")}
    p, dif = h1["p_bilateral"], h1["diferencia_logaritmica"]
    pct = f"{_pc(h1['diferencia_porcentual'])} (IC 95 % {_pc(h1['ic95_porcentaje_inferior'])} a {_pc(h1['ic95_porcentaje_superior'])})"
    if p < ALFA and dif > 0:
        return {"codigo": "respaldo", "texto": f"Los datos respaldan H1 en esta muestra: los constructores asignaron precios mayores, {pct}. "
                                               "El tamaño del efecto es incierto; ver el IC."}
    if p < ALFA:
        return {"codigo": "direccion_opuesta", "texto": f"Diferencia significativa en dirección opuesta a H1: {pct}."}
    return {"codigo": "sin_evidencia_suficiente",
            "texto": f"No hay evidencia suficiente para H1 (p = {_num(p)}); diferencia {pct}. Esto no demuestra "
                     "que el efecto no exista: el IC indica qué tamaños siguen siendo compatibles con los datos."}


def contraste_h1(datos: pd.DataFrame) -> dict:
    """H1: Welch sobre ``mean(log(precio))`` de las seis joyas de cada participante.

    Cada persona tiene el mismo peso; las 6 valoraciones de una persona no se
    tratan como observaciones independientes.
    """
    pp = por_participante(datos)
    c = pp.loc[pp["group"] == "construccion", "media_log"].to_numpy()
    o = pp.loc[pp["group"] == "observacion", "media_log"].to_numpy()
    return _welch(c, o)


# ---------------------------------------------------------------------------
# H2: modelo mixto (original) y complementos
# ---------------------------------------------------------------------------

def _ajustar_modelo(formula: str, datos: pd.DataFrame):
    """Ajusta por máxima verosimilitud un modelo mixto de intercepto aleatorio.

    Raises:
        RuntimeError: Si ninguno de los optimizadores consigue un ajuste.
    """
    import statsmodels.formula.api as smf

    modelo = smf.mixedlm(formula, data=datos, groups=datos["participant"])
    errores = []
    for metodo in ("lbfgs", "powell", "bfgs"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ajuste = modelo.fit(reml=False, method=metodo, maxiter=800, disp=False)
            if ajuste.converged and np.isfinite(ajuste.llf):
                return ajuste
            errores.append(f"{metodo}: no convergió")
        except Exception as exc:
            errores.append(f"{metodo}: {exc}")
    raise RuntimeError("; ".join(errores))


OBS = "C(group)[T.observacion]"
INTER = "C(group)[T.observacion]:C(difficulty)[T.{k}]"
NOTA_SIGNOS = (
    "Referencias del modelo: construccion, dificultad 1 y collar. Los coeficientes de grupo e interacción "
    "están escritos como OBSERVACIÓN − CONSTRUCCIÓN. Brecha (construcción − observación) en log: "
    "nivel 1 = −β_obs; nivel k = −(β_obs + β_obs:k). Que la brecha crezca del nivel 1 al 3 equivale a "
    "β_obs:3 NEGATIVO. Prima adicional del nivel 3 frente al 1 = exp(−β_obs:3) − 1."
)


def modelo_mixto(datos: pd.DataFrame) -> dict:
    """H2 (prueba original): LRT de la interacción grupo × dificultad en las seis joyas.

    Compara por razón de verosimilitudes (ML) los modelos mixtos sin y con
    interacción, ambos con tipo de joya e intercepto aleatorio por participante.
    La LRT detecta si la brecha cambia con la dificultad; por sí sola no
    establece la dirección (ver ``contraste_tendencia`` y ``decision_h2``).

    Returns:
        χ², gl, p de interacción, coeficientes con EE e IC de Wald, brechas
        implicadas por el modelo y componentes de varianza.
    """
    conteos = datos.groupby("group")["participant"].nunique()
    if any(conteos.get(grupo, 0) < 3 for grupo in GRUPOS):
        return {"estado": "no_ejecutado", "motivo": "Se necesitan al menos 3 participantes por grupo."}

    trabajo = datos.assign(log_precio=np.log(datos["price_clp"]))
    formula_base = "log_precio ~ C(group) + C(difficulty) + C(object_type)"
    formula_interaccion = "log_precio ~ C(group) * C(difficulty) + C(object_type)"
    try:
        base = _ajustar_modelo(formula_base, trabajo)
        completo = _ajustar_modelo(formula_interaccion, trabajo)
    except Exception as exc:
        return {"estado": "no_ejecutado", "motivo": str(exc)[:300]}
    chi2 = max(0.0, float(2 * (completo.llf - base.llf)))
    grados = int(len(completo.fe_params) - len(base.fe_params))
    p = float(stats.chi2.sf(chi2, grados))
    fe = completo.fe_params
    nombres = list(fe.index)
    bse = pd.Series(np.asarray(completo.bse.loc[nombres], dtype=float), index=nombres)
    z = stats.norm.ppf(1 - ALFA / 2)
    coef = {k: round(float(v), 5) for k, v in fe.items()}
    falta = [n for n in (OBS, INTER.format(k=2), INTER.format(k=3)) if n not in fe.index]
    if falta:
        return {"estado": "no_ejecutado", "motivo": f"Coeficientes esperados ausentes: {falta}"}
    brechas = {f"nivel_{k}": -float(fe[OBS] + (fe[INTER.format(k=k)] if k > 1 else 0.0)) for k in NIVELES}
    var_u = float(completo.cov_re.iloc[0, 0])
    var_e = float(completo.scale)
    return {
        "estado": "ok",
        "n_participantes": int(trabajo["participant"].nunique()),
        "n_registros": int(len(trabajo)),
        "formula_sin_interaccion": formula_base,
        "formula_con_interaccion": formula_interaccion,
        "metodo": "ML (reml=False), intercepto aleatorio por participante",
        "chi2_interaccion": round(chi2, 5),
        "grados_libertad": grados,
        "p_interaccion": p,
        "coeficientes": coef,
        "errores_estandar": {k: round(float(bse[k]), 5) for k in nombres},
        "ic95_wald": {k: [round(float(fe[k] - z * bse[k]), 5), round(float(fe[k] + z * bse[k]), 5)] for k in nombres},
        "brechas_log_implicadas_por_el_modelo": {k: round(v, 5) for k, v in brechas.items()},
        "brechas_pct_implicadas_por_el_modelo": {k: round(float(100 * np.expm1(v)), 2) for k, v in brechas.items()},
        "componentes_varianza": {
            "varianza_entre_participantes_sigma_u2": round(var_u, 6),
            "varianza_residual_sigma_e2": round(var_e, 6),
            "de_entre_participantes_sigma_u": round(float(np.sqrt(max(var_u, 0))), 5),
            "de_residual_sigma_e": round(float(np.sqrt(var_e)), 5),
            "icc": round(var_u / (var_u + var_e), 4) if var_u + var_e > 0 else None,
            "nota": "Estimaciones ML del modelo con interacción (levemente sesgadas hacia abajo con muestras pequeñas).",
        },
        "nota_signos": NOTA_SIGNOS,
    }


def contraste_tendencia(datos: pd.DataFrame) -> dict:
    """Contraste direccional de H2: Welch sobre el cambio individual nivel 3 − nivel 1.

    Para cada persona, s_i = media(ln precio, nivel 3) − media(ln precio, nivel 1),
    promediando pulsera y collar. Estimación = media(s | construcción) − media(s | observación)
    = aumento de la brecha entre el nivel fácil y el difícil (log). En este diseño
    balanceado coincide con −β_obs:3 del modelo mixto; su error estándar usa la
    variación real de s_i (no supone que todos reaccionen igual a la dificultad).
    """
    pp = por_participante(datos)
    c = pp.loc[pp["group"] == "construccion", "cambio_n3_n1"].to_numpy()
    o = pp.loc[pp["group"] == "observacion", "cambio_n3_n1"].to_numpy()
    w = _welch_basico(c, o)
    if w is None:
        return {"estado": "no_ejecutado", "motivo": "Se necesitan al menos 2 participantes por grupo con variación."}
    return {
        "estado": "ok",
        "n_construccion": len(c), "n_observacion": len(o),
        "cambio_medio_construccion_log": round(float(c.mean()), 5),
        "cambio_medio_observacion_log": round(float(o.mean()), 5),
        "cambio_medio_construccion_pct": round(float(100 * np.expm1(c.mean())), 2),
        "cambio_medio_observacion_pct": round(float(100 * np.expm1(o.mean())), 2),
        "estimacion_log": round(w["dif"], 5),
        "error_estandar_log": round(w["ee"], 5),
        "ic95_log": [round(w["ic"][0], 5), round(w["ic"][1], 5)],
        "incremento_proporcional_brecha_pct": round(float(100 * np.expm1(w["dif"])), 2),
        "ic95_pct": [round(float(100 * np.expm1(w["ic"][0])), 2), round(float(100 * np.expm1(w["ic"][1])), 2)],
        "t": round(w["t"], 5), "grados_libertad": round(w["gl"], 4), "p_bilateral": w["p"],
        "construccion_con_cambio_positivo": f"{int((c > 0).sum())} de {len(c)}",
        "observacion_con_cambio_positivo": f"{int((o > 0).sum())} de {len(o)}",
        "interpretacion_estimacion": ("Cuánto mayor (en proporción) es la prima de los constructores en el nivel "
                                      "difícil que en el fácil: exp(estimación) − 1."),
    }


def brechas_por_nivel_ic(datos: pd.DataFrame) -> pd.DataFrame:
    """Brecha construcción − observación en cada nivel, con IC 95 % de Welch (descriptivo).

    Unidad: participante (promedio de ln pulsera y ln collar en el nivel). Los IC
    describen la incertidumbre de cada brecha; NO son pruebas por nivel.
    """
    pp = por_participante(datos)
    filas = []
    for k in NIVELES:
        c = pp.loc[pp["group"] == "construccion", f"log_n{k}"].to_numpy()
        o = pp.loc[pp["group"] == "observacion", f"log_n{k}"].to_numpy()
        w = _welch_basico(c, o)
        fila = {"difficulty": k, "n_construccion": len(c), "n_observacion": len(o),
                "precio_geometrico_construccion_clp": float(np.exp(c.mean())) if len(c) else np.nan,
                "precio_geometrico_observacion_clp": float(np.exp(o.mean())) if len(o) else np.nan}
        if w is None:
            fila.update(brecha_log=np.nan, diferencia_porcentual=np.nan, ic95_pct_inferior=np.nan, ic95_pct_superior=np.nan)
        else:
            fila.update(brecha_log=w["dif"], diferencia_porcentual=100 * np.expm1(w["dif"]),
                        ic95_pct_inferior=100 * np.expm1(w["ic"][0]), ic95_pct_superior=100 * np.expm1(w["ic"][1]))
        filas.append(fila)
    return pd.DataFrame(filas).round(4)


def decision_h2(lrt: dict, tendencia: dict, brechas: pd.DataFrame) -> dict:
    """Regla conjunta de H2 (fijada en PROTOCOLO_ANALISIS.md) y revisión descriptiva N1 < N2 < N3.

    Regla: H2 se respalda solo si (a) la LRT tiene p < 0,05 y (b) el contraste de
    tendencia tiene p < 0,05 con estimación positiva. Si se cumple pero las brechas
    estimadas no siguen N1 < N2 < N3, el respaldo es solo parcial (aumento entre extremos).
    """
    if lrt.get("estado") != "ok" or tendencia.get("estado") != "ok":
        return {"codigo": "no_ejecutado", "regla_conjunta_cumplida": None,
                "texto": "H2 no se pudo evaluar con la regla conjunta (faltan participantes o el ajuste no convergió)."}
    b = brechas.set_index("difficulty")["brecha_log"]
    progresivo = bool(b[1] < b[2] < b[3])
    lrt_sig = lrt["p_interaccion"] < ALFA
    ten_sig = tendencia["p_bilateral"] < ALFA
    ten_pos = tendencia["estimacion_log"] > 0
    cumple = lrt_sig and ten_sig and ten_pos
    inc = (f"{_pc(tendencia['incremento_proporcional_brecha_pct'])} (IC 95 % {_pc(tendencia['ic95_pct'][0])} a "
           f"{_pc(tendencia['ic95_pct'][1])})")
    pct = brechas.set_index("difficulty")["diferencia_porcentual"]
    orden = ", ".join(f"N{k} {_pc(pct[k])}" for k in NIVELES)
    if cumple and progresivo:
        codigo = "respaldo"
        texto = (f"Los datos respaldan H2 en esta muestra: la brecha es mayor en el nivel difícil que en el fácil, {inc}, "
                 f"y las brechas estimadas siguen el orden N1 < N2 < N3 ({orden}). El orden es descriptivo: "
                 "los incrementos entre niveles consecutivos no se contrastaron por separado.")
    elif cumple:
        codigo = "respaldo_parcial_extremos"
        texto = (f"Respaldo parcial: la brecha es mayor en el nivel difícil que en el fácil, {inc}, pero las brechas "
                 f"estimadas no siguen N1 < N2 < N3 ({orden}). No se afirma un crecimiento progresivo ni respaldo completo de H2.")
    elif lrt_sig:
        codigo = "cambio_no_predicho"
        texto = ("La brecha cambia con la dificultad (LRT significativa), pero no de la forma que predice H2 "
                 f"(contraste de tendencia: {inc}, p = {_num(tendencia['p_bilateral'])}). Describir el patrón observado.")
    elif ten_sig and ten_pos:
        codigo = "no_concluyente"
        texto = (f"Resultado no concluyente: el contraste de tendencia sugiere una brecha creciente ({inc}), "
                 f"pero la LRT no es significativa (p = {_num(lrt['p_interaccion'])}); la regla conjunta no se cumple.")
    else:
        codigo = "sin_evidencia_suficiente"
        texto = (f"Sin evidencia suficiente de que la brecha cambie con la dificultad (LRT p = {_num(lrt['p_interaccion'])}; "
                 f"contraste {inc}, p = {_num(tendencia['p_bilateral'])}). No demuestra que no exista: el IC indica qué "
                 "aumentos siguen siendo compatibles con los datos.")
    return {"codigo": codigo, "regla_conjunta_cumplida": bool(cumple), "lrt_significativa": bool(lrt_sig),
            "tendencia_significativa": bool(ten_sig), "tendencia_positiva": bool(ten_pos),
            "brechas_ordenadas_n1_n2_n3": progresivo, "texto": texto}


# ---------------------------------------------------------------------------
# Variabilidad individual e influencia
# ---------------------------------------------------------------------------

def leave_one_out(datos: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Influencia de cada participante: H1 y contraste de H2 recalculados sin él.

    Solo describe cuánto dependen las estimaciones de cada persona. NO se usa para
    excluir a nadie de los resultados definitivos.
    """
    pp = por_participante(datos)
    completo_h1 = _welch_basico(pp.loc[pp.group == "construccion", "media_log"], pp.loc[pp.group == "observacion", "media_log"])
    completo_h2 = _welch_basico(pp.loc[pp.group == "construccion", "cambio_n3_n1"], pp.loc[pp.group == "observacion", "cambio_n3_n1"])
    if completo_h1 is None or completo_h2 is None or pp.groupby("group").size().min() < 3:
        return pd.DataFrame(), {"estado": "no_ejecutado", "motivo": "Se necesitan al menos 3 participantes por grupo."}

    def criterio(w):
        """Mismo criterio direccional que las reglas de decisión: p < 0,05 y estimación positiva."""
        return w is not None and w["p"] < ALFA and w["dif"] > 0

    def ordenar(lista):
        return sorted(lista, key=lambda c: str(c).zfill(4) if str(c).isdigit() else "~" + str(c))

    filas = []
    for _, r in pp.iterrows():
        resto = pp[pp["participant"] != r["participant"]]
        w1 = _welch_basico(resto.loc[resto.group == "construccion", "media_log"], resto.loc[resto.group == "observacion", "media_log"])
        w2 = _welch_basico(resto.loc[resto.group == "construccion", "cambio_n3_n1"], resto.loc[resto.group == "observacion", "cambio_n3_n1"])
        filas.append({
            "participante_excluido": r["participant"], "grupo": r["group"],
            "h1_diferencia_pct": 100 * np.expm1(w1["dif"]) if w1 else np.nan,
            "h1_p": w1["p"] if w1 else np.nan,
            "h1_cambia_conclusion": criterio(w1) != criterio(completo_h1),
            "h2_incremento_pct": 100 * np.expm1(w2["dif"]) if w2 else np.nan,
            "h2_p": w2["p"] if w2 else np.nan,
            "h2_contraste_cambia_conclusion": criterio(w2) != criterio(completo_h2),
        })
    tabla = pd.DataFrame(filas)
    resumen = {
        "estado": "ok",
        "nota": "Descriptivo. No se usa para excluir participantes.",
        "h1_estimacion_completa_pct": round(float(100 * np.expm1(completo_h1["dif"])), 2),
        "h1_rango_pct": [round(float(tabla.h1_diferencia_pct.min()), 2), round(float(tabla.h1_diferencia_pct.max()), 2)],
        "h1_participantes_que_cambian_conclusion": ordenar(tabla.loc[tabla.h1_cambia_conclusion, "participante_excluido"].tolist()),
        "h2_estimacion_completa_pct": round(float(100 * np.expm1(completo_h2["dif"])), 2),
        "h2_rango_pct": [round(float(tabla.h2_incremento_pct.min()), 2), round(float(tabla.h2_incremento_pct.max()), 2)],
        "h2_participantes_que_cambian_conclusion_del_contraste": ordenar(tabla.loc[tabla.h2_contraste_cambia_conclusion, "participante_excluido"].tolist()),
    }
    return tabla.round(4), resumen


def conductual_constructores(datos: pd.DataFrame) -> pd.DataFrame:
    """Tabla descriptiva secundaria (solo constructores): tiempo de construcción, errores y retiros por nivel.

    Sin pruebas inferenciales ni correlaciones con el precio. No valida la dificultad
    ni mide esfuerzo. El tiempo de respuesta no se usa.
    """
    sub = datos[datos["group"] == "construccion"]
    if sub.empty or not {"build_time_s", "errors", "removals"}.issubset(sub.columns):
        return pd.DataFrame()
    filas = []
    for k, g in sub.groupby("difficulty"):
        t, e, r = (pd.to_numeric(g[c], errors="coerce") for c in ("build_time_s", "errors", "removals"))
        filas.append({
            "difficulty": int(k), "n_participantes": g["participant"].nunique(), "n_registros": len(g),
            "tiempo_construccion_mediana_s": t.median(), "tiempo_q1_s": t.quantile(0.25), "tiempo_q3_s": t.quantile(0.75),
            "errores_media": e.mean(), "pct_registros_con_errores": 100 * (e > 0).mean(),
            "retiros_media": r.mean(), "pct_registros_con_retiros": 100 * (r > 0).mean(),
            "registros_sin_dato": int(t.isna().sum()),
        })
    return pd.DataFrame(filas).round(2)
