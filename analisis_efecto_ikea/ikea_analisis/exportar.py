"""Exportación de datos procesados, tablas, resultados numéricos y resumen en Markdown."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from .carga import COLUMNAS_FUERA_DEL_ANALISIS

COLUMNAS_PROCESADAS = ["participant_id", "session_code", "group", "es_demo", "order", "object_type", "difficulty",
                       "price_clp", "build_time_s", "errors", "removals", "completed", "timestamp",
                       "archivo_origen", "fila_csv", "id_registro"]
assert not set(COLUMNAS_FUERA_DEL_ANALISIS) & set(COLUMNAS_PROCESADAS)


def _limpiar_json(x):
    """Convierte NaN/inf a None y tipos de numpy/pandas a tipos nativos para JSON."""
    if isinstance(x, dict):
        return {str(k): _limpiar_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_limpiar_json(v) for v in x]
    if hasattr(x, "item") and not isinstance(x, (str, bytes)):
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def guardar_datos_procesados(salida: Path, datos: pd.DataFrame, pp: pd.DataFrame | None = None) -> list[str]:
    """Datos procesados (registros válidos) y tabla por participante. Los CSV originales no se tocan."""
    salida.mkdir(parents=True, exist_ok=True)
    # Solo las columnas estándar de la app (más la trazabilidad archivo:línea); otras columnas no se exportan.
    columnas = [c for c in COLUMNAS_PROCESADAS if c in datos.columns]
    datos[columnas].to_csv(salida / "datos_consolidados.csv", index=False, encoding="utf-8-sig")
    nombres = ["datos_consolidados.csv"]
    if pp is not None:
        pp.round(6).to_csv(salida / "valoraciones_por_participante.csv", index=False, encoding="utf-8-sig")
        nombres.append("valoraciones_por_participante.csv")
    return nombres


def guardar_resultados(salida: Path, tablas: dict[str, pd.DataFrame], pruebas: dict) -> list[str]:
    """Guarda las tablas CSV y el JSON con todos los resultados numéricos.

    Args:
        salida: Carpeta de resultados.
        tablas: {nombre_archivo_sin_extension: tabla}.
        pruebas: Resultados de H1, H2, decisiones e influencia.
    """
    salida.mkdir(parents=True, exist_ok=True)
    nombres = []
    for nombre, tabla in tablas.items():
        if tabla is None or tabla.empty:
            continue
        tabla.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8-sig")
        nombres.append(f"{nombre}.csv")
    (salida / "pruebas_estadisticas.json").write_text(
        json.dumps(_limpiar_json(pruebas), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    nombres.append("pruebas_estadisticas.json")
    return nombres


def _f(x, dec: int = 2, signo: bool = False) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    s = f"{x:+.{dec}f}" if signo else f"{x:.{dec}f}"
    return s.replace(".", ",")


def _p(p) -> str:
    if p is None:
        return "—"
    return "< 0,001" if p < 0.001 else _f(p, 3)


def resumen_markdown(salida: Path, auditoria: dict, pruebas: dict, brechas: pd.DataFrame,
                     figuras: list[str], protocolo: str) -> str:
    """Resumen legible de resultados con las advertencias de interpretación del protocolo."""
    h1, d1 = pruebas["H1_welch_hedges"], pruebas["H1_decision"]
    lrt, ten, d2 = pruebas["H2_modelo_mixto"], pruebas["H2_contraste_tendencia"], pruebas["H2_decision"]
    loo = pruebas.get("influencia_leave_one_out", {})
    a = auditoria
    md = ["# Resultados del análisis — Efecto IKEA digital\n",
          f"- Procesamiento: {a['fecha_procesamiento']} · protocolo aplicado: `{protocolo}`.",
          f"- Participantes válidos: **{a['participantes_validos']}** (construcción {a['participantes_construccion']}; "
          f"observación {a['participantes_observacion']}); registros válidos: {a['registros_validos']}. "
          "Detalle de exclusiones en `auditoria/informe_auditoria.md`.\n",
          "## H1 — ¿Los constructores asignan precios mayores?\n"]
    if h1.get("estado") == "ok":
        md += ["| Medida | Valor |", "|---|---|",
               f"| Media geométrica construcción / observación | {_f(h1['media_geometrica_construccion_clp'], 0)} / {_f(h1['media_geometrica_observacion_clp'], 0)} CLP |",
               f"| Diferencia porcentual (IC 95 %) | {_f(h1['diferencia_porcentual'], 1, True)} % ({_f(h1['ic95_porcentaje_inferior'], 1, True)} a {_f(h1['ic95_porcentaje_superior'], 1, True)} %) |",
               f"| t de Welch (gl) | {_f(h1['t'], 2)} ({_f(h1['grados_libertad'], 1)}) |",
               f"| p bilateral | {_p(h1['p_bilateral'])} |",
               f"| d de Cohen (IC 95 %) | {_f(h1['cohen_d'])} ({_f(h1['cohen_d_ic95'][0])} a {_f(h1['cohen_d_ic95'][1])}) |",
               f"| g de Hedges (IC 95 %) | {_f(h1['hedges_g'])} ({_f(h1['hedges_g_ic95'][0])} a {_f(h1['hedges_g_ic95'][1])}) |", ""]
    md += [f"**Decisión (regla del protocolo):** `{d1['codigo']}`. {d1['texto']}\n",
           "## H2 — ¿La brecha aumenta con la dificultad?\n"]
    if lrt.get("estado") == "ok":
        md.append(f"- **LRT de la interacción** (modelo mixto original): χ²({lrt['grados_libertad']}) = {_f(lrt['chi2_interaccion'], 2)}, "
                  f"p = {_p(lrt['p_interaccion'])}.")
    else:
        md.append(f"- LRT: no ejecutada ({lrt.get('motivo', '')}).")
    if ten.get("estado") == "ok":
        md.append(f"- **Contraste de tendencia** (cambio N3 − N1 por persona, Welch): incremento proporcional de la brecha "
                  f"{_f(ten['incremento_proporcional_brecha_pct'], 1, True)} % (IC 95 % {_f(ten['ic95_pct'][0], 1, True)} a "
                  f"{_f(ten['ic95_pct'][1], 1, True)} %), t({_f(ten['grados_libertad'], 1)}) = {_f(ten['t'], 2)}, p = {_p(ten['p_bilateral'])}.")
        md.append(f"- Participantes con cambio positivo: construcción {ten['construccion_con_cambio_positivo']}; "
                  f"observación {ten['observacion_con_cambio_positivo']}.")
    md += ["", "| Nivel | Brecha construcción vs observación (IC 95 %, descriptivo) |", "|---|---|"]
    for _, r in brechas.iterrows():
        md.append(f"| {int(r.difficulty)} | {_f(r.diferencia_porcentual, 1, True)} % ({_f(r.ic95_pct_inferior, 1, True)} a {_f(r.ic95_pct_superior, 1, True)} %) |")
    md += ["", f"**Decisión (regla conjunta del protocolo):** `{d2['codigo']}`. {d2['texto']}\n"]
    if lrt.get("estado") == "ok":
        cv = lrt["componentes_varianza"]
        md += [f"Componentes de varianza (ML): σu = {_f(cv['de_entre_participantes_sigma_u'], 3)} (entre participantes), "
               f"σe = {_f(cv['de_residual_sigma_e'], 3)} (dentro de cada participante), ICC = {_f(cv['icc'], 2)}.\n",
               f"_Signos del modelo:_ {lrt['nota_signos']}\n"]
    md.append("## Influencia de participantes (leave-one-out, descriptivo)\n")
    if loo.get("estado") == "ok":
        md += [f"- H1: con todos {_f(loo['h1_estimacion_completa_pct'], 1, True)} %; al quitar a una persona varía entre "
               f"{_f(loo['h1_rango_pct'][0], 1, True)} % y {_f(loo['h1_rango_pct'][1], 1, True)} %. Participantes cuya exclusión cambia "
               f"la conclusión: {', '.join(map(str, loo['h1_participantes_que_cambian_conclusion'])) or 'ninguno'}.",
               f"- H2 (contraste): con todos {_f(loo['h2_estimacion_completa_pct'], 1, True)} %; rango {_f(loo['h2_rango_pct'][0], 1, True)} % a "
               f"{_f(loo['h2_rango_pct'][1], 1, True)} %. Participantes cuya exclusión cambia la conclusión del contraste: "
               f"{', '.join(map(str, loo['h2_participantes_que_cambian_conclusion_del_contraste'])) or 'ninguno'}.",
               "- Nadie se excluye por este análisis; solo muestra cuánto dependen las estimaciones de cada persona.\n"]
    else:
        md.append(f"No ejecutado: {loo.get('motivo', '')}\n")
    md += ["## Cómo leer estos resultados\n",
           "1. **Magnitud antes que significancia.** Leer cada efecto con su IC 95 %: el valor p no indica cuán grande es el efecto.",
           "2. **No significativo no significa «sin efecto».** Los IC muestran qué tamaños siguen siendo compatibles con los datos.",
           "3. **Potencia limitada.** Con muestras pequeñas solo se detectan efectos grandes (ver `analisis_potencia/`), y un resultado "
           "significativo tiende a sobrestimar el tamaño real del efecto.",
           "4. **Variabilidad individual.** Revisar las figuras de puntos y trayectorias: un promedio puede ocultar que solo una parte de las personas sigue el patrón.",
           "5. **Alcance.** Los resultados describen a esta muestra (estudiantes universitarios, joyas digitales, precios hipotéticos, orden fijo de "
           "presentación). La comparación entre grupos se apoya en la asignación por número de participante; no se generaliza "
           "automáticamente a otras personas, objetos o contextos.",
           "6. **H2 progresiva.** La regla conjunta respalda un aumento entre los extremos; el orden N1 < N2 < N3 se revisa solo de forma descriptiva.\n",
           "## Archivos\n", "Figuras: " + ", ".join(f"`{f}`" for f in figuras) + ".",
           "Tablas: `descriptivos.csv` (registros), `descriptivos_participantes.csv` (participantes), `precios_geometricos_por_nivel.csv`, "
           "`diferencias_porcentuales.csv` (brechas con IC), `valoraciones_por_participante.csv`, `leave_one_out.csv`, "
           "`conductual_constructores.csv`, `pruebas_estadisticas.json`.\n"]
    (salida / "resumen_resultados.md").write_text("\n".join(md), encoding="utf-8")
    return "resumen_resultados.md"
