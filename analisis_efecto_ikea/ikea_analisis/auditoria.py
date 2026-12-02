"""Informe de auditoría del procesamiento de datos (Markdown + CSV + JSON).

Archivos generados en ``<salida>/auditoria/``:
    informe_auditoria.md     — informe legible para las investigadoras.
    registros.csv            — destino de CADA registro original (una fila por registro).
    sesiones.csv             — estado de cada sesión y motivo de exclusión.
    valores_extremos.csv     — precios inusuales (solo informativo: no se excluyen).
    resumen_auditoria.json   — conteos estructurados.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .carga import DISPOSICIONES, MOTIVOS_SESION

ESTADOS_SESION = {
    "incluida": "Incluida en el análisis",
    "excluida": "Excluida completa (motivo de sesión)",
    "demo": "Sesión de demostración",
    "ignorada_modo_demo": "Sesión real ignorada en modo demo",
    "sin_registros_evaluables": "Todos sus registros se descartaron a nivel de fila",
}


def _tabla_md(df: pd.DataFrame, max_filas: int = 40) -> str:
    """Tabla Markdown simple (sin dependencias externas)."""
    if df.empty:
        return "_Ninguno._\n"
    vista = df.head(max_filas).astype(str).apply(lambda c: c.str.replace("|", "/", regex=False))
    lineas = ["| " + " | ".join(vista.columns) + " |", "|" + "---|" * len(vista.columns)]
    lineas += ["| " + " | ".join(fila) + " |" for fila in vista.to_numpy()]
    extra = f"\n_… y {len(df) - max_filas} más (ver CSV)._\n" if len(df) > max_filas else "\n"
    return "\n".join(lineas) + "\n" + extra


def escribir_auditoria(carpeta: Path, auditoria: dict) -> list[str]:
    """Escribe el informe de auditoría en Markdown y las tablas detalladas.

    Args:
        carpeta: Carpeta de destino (se crea si no existe).
        auditoria: Diccionario devuelto por ``carga.leer_csv``.

    Returns:
        Nombres de los archivos escritos.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    reg: pd.DataFrame = auditoria["tabla_registros"]
    ses: pd.DataFrame = auditoria["tabla_sesiones"]
    ext: pd.DataFrame = auditoria["tabla_extremos"]
    reg.to_csv(carpeta / "registros.csv", index=False, encoding="utf-8-sig")
    ses.to_csv(carpeta / "sesiones.csv", index=False, encoding="utf-8-sig")
    ext.to_csv(carpeta / "valores_extremos.csv", index=False, encoding="utf-8-sig")
    resumen = {k: v for k, v in auditoria.items() if not k.startswith("tabla_")}
    (carpeta / "resumen_auditoria.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    a = auditoria
    disp = a["registros_por_disposicion"]
    md = [f"# Informe de auditoría del procesamiento de datos\n",
          f"- Fecha de procesamiento: {a['fecha_procesamiento']}",
          f"- Entrada: `{a['entrada']}` (modo **{a['modo']}**)",
          "- Los CSV originales **no se modifican**: solo se leen. Los datos procesados se exportan por separado "
          "(`datos_consolidados.csv`).",
          "- Ningún valor se elimina por ser extremo. El tiempo de respuesta (`response_time_s`) queda fuera de los datos procesados.\n",
          "## 1. Resumen\n",
          "| Concepto | Cantidad |", "|---|---|",
          f"| Archivos CSV encontrados / leídos | {a['archivos_encontrados']} / {a['archivos_leidos']} |",
          f"| Registros originales | {a['registros_originales']} |",
          f"| Sesiones originales (códigos distintos, incluidas demos) | {a['sesiones_originales']} |",
          f"| Identificadores `participant_id` distintos | {a['participant_ids_originales']} |",
          f"| Registros de demostración excluidos | {disp['excluido_demo']} |",
          f"| Registros no completados excluidos | {disp['excluido_no_completado']} |",
          f"| Registros con campos inválidos | {disp['fila_invalida']} |",
          f"| Registros duplicados eliminados | {disp['fila_duplicada']} |",
          f"| Registros válidos de sesiones excluidas | {disp['sesion_excluida']} |",
          f"| Sesiones excluidas completas | {a['sesiones_por_estado'].get('excluida', 0)} "
          f"(incompletas: {a['sesiones_incompletas']}) |",
          f"| Registros con alguna normalización de formato | {a['registros_con_normalizaciones']} |",
          f"| **Participantes válidos** | **{a['participantes_validos']}** "
          f"(construcción {a['participantes_construccion']}; observación {a['participantes_observacion']}) |",
          f"| **Registros válidos** | **{a['registros_validos']}** |\n",
          "## 2. Archivos procesados\n",
          _tabla_md(pd.DataFrame(a["archivos"])),
          "## 3. Destino de cada registro\n",
          "Cada registro original se asigna a **una sola** categoría, evaluadas en este orden; así ninguna "
          "exclusión se cuenta dos veces. La suma coincide con los registros originales.\n",
          "| Categoría | Significado | Registros |", "|---|---|---|"]
    md += [f"| `{k}` | {v} | {disp[k]} |" for k, v in DISPOSICIONES.items()]
    md += [f"| **Total** | | **{sum(disp.values())}** |\n",
           "Diferencia entre tipos de exclusión:",
           "- **Fila duplicada:** se elimina una copia exacta; el registro original sigue contándose una vez.",
           "- **Fila inválida:** se descarta solo ese registro; si con ello la sesión queda incompleta, la sesión "
           "se excluye (sección 6) y sus demás registros quedan como `sesion_excluida`.",
           "- **Sesión excluida:** se excluyen todos los registros de esa sesión, aunque cada uno sea válido.",
           "- **Normalización de formato:** no excluye nada; solo unifica el formato (sección 4).\n",
           "## 4. Normalizaciones de formato aplicadas\n",
           "Cambios de formato que no alteran el valor (espacios, mayúsculas, ceros a la izquierda, separador "
           "de miles). Cada cambio queda en la columna `normalizaciones` de `registros.csv`.\n"]
    if a["normalizaciones_por_campo"]:
        md += ["| Campo | Registros |", "|---|---|"] + [f"| `{k}` | {v} |" for k, v in a["normalizaciones_por_campo"].items()]
        md.append("")
        md.append(_tabla_md(reg.loc[reg["normalizaciones"] != "", ["id_registro", "session_code", "normalizaciones"]], 20))
    else:
        md.append("_Ninguna._\n")
    md += ["## 5. Registros descartados a nivel de fila\n",
           "### 5.1 Campos inválidos\n",
           _tabla_md(reg.loc[reg["disposicion"] == "fila_invalida", ["id_registro", "participant_id", "session_code_original", "detalle"]]),
           "### 5.2 Duplicados exactos eliminados\n",
           _tabla_md(reg.loc[reg["disposicion"] == "fila_duplicada", ["id_registro", "participant_id", "session_code", "detalle"]]),
           "### 5.3 No completados\n",
           _tabla_md(reg.loc[reg["disposicion"] == "excluido_no_completado", ["id_registro", "participant_id", "session_code", "detalle"]]),
           "### 5.4 Demostraciones\n",
           f"{disp['excluido_demo']} registro(s). Sesiones: "
           + (", ".join(ses.loc[ses["estado"].isin(["demo", "ignorada_modo_demo"]), "session_code"].astype(str)) or "ninguna") + ".\n",
           "## 6. Sesiones excluidas y motivos\n",
           "Motivo principal (por prioridad): " + "; ".join(f"`{k}` = {v}" for k, v in MOTIVOS_SESION.items()) + ".\n"]
    excl = ses.loc[ses["estado"] == "excluida", ["session_code", "participant_ids", "motivo_principal", "detalle"]]
    md.append(_tabla_md(excl))
    if a["sesiones_excluidas_por_motivo"]:
        md += ["| Motivo principal | Sesiones |", "|---|---|"] + [f"| `{k}` | {v} |" for k, v in a["sesiones_excluidas_por_motivo"].items()] + [""]
    sin = ses.loc[ses["estado"] == "sin_registros_evaluables", ["session_code", "participant_ids", "detalle"]]
    md += ["### Sesiones sin registros evaluables\n", _tabla_md(sin),
           "## 7. Estado de todas las sesiones\n",
           "| Estado | Significado | Sesiones |", "|---|---|---|"]
    md += [f"| `{k}` | {v} | {a['sesiones_por_estado'].get(k, 0)} |" for k, v in ESTADOS_SESION.items()]
    md += ["", "## 8. Valores extremos (informativo, NO excluidos)\n",
           "Precios con |z modificado| > 3,5 sobre ln(precio) dentro del mismo tipo de joya (Iglewicz y Hoaglin, 1993). "
           "Se listan para revisar posibles errores de tipeo; **ninguno se elimina por su magnitud**. Su influencia "
           "se evalúa con el análisis *leave-one-out*.\n",
           _tabla_md(ext),
           "## 9. Datos finales\n",
           f"- Participantes válidos: **{a['participantes_validos']}** (construcción {a['participantes_construccion']}; "
           f"observación {a['participantes_observacion']}).",
           f"- Registros válidos: **{a['registros_validos']}** (6 por participante).",
           "- Columnas fuera del análisis: " + ", ".join(f"`{c}`" for c in a["columnas_excluidas_del_analisis"]) + ".\n",
           "## 10. Avisos\n"]
    md += [f"- {x}" for x in a["avisos"]] or ["_Ninguno._"]
    md.append("\nDetalle completo: `registros.csv` (un registro por fila, con `id_registro` = archivo:línea), "
              "`sesiones.csv`, `valores_extremos.csv` y `resumen_auditoria.json`.\n")
    (carpeta / "informe_auditoria.md").write_text("\n".join(md), encoding="utf-8")
    return ["informe_auditoria.md", "registros.csv", "sesiones.csv", "valores_extremos.csv", "resumen_auditoria.json"]
