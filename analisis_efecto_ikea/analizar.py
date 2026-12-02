#!/usr/bin/env python3
"""Ejecuta el análisis estadístico a partir de uno o varios CSV del juego.

Ejemplos:
    python analizar.py --input datos --output resultados --solo-auditoria   # solo validación y auditoría
    python analizar.py --input datos --output resultados                    # análisis completo (H1 y H2)
    python analizar.py --input datos --output resultados_demo --demo        # sesiones de demostración

El protocolo aplicado (reglas de decisión fijadas antes del análisis) está en
PROTOCOLO_ANALISIS.md. El análisis de potencia es independiente: ../analisis_potencia/.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ikea_analisis.auditoria import escribir_auditoria
from ikea_analisis.carga import leer_csv
from ikea_analisis.estadistica import (
    brechas_por_nivel_ic, conductual_constructores, contraste_h1, contraste_tendencia,
    decision_h1, decision_h2, descriptivos, descriptivos_participantes, leave_one_out, modelo_mixto,
    por_participante, resumen_por_nivel,
)
from ikea_analisis.exportar import guardar_datos_procesados, guardar_resultados, resumen_markdown
from ikea_analisis.graficos import crear_graficos

PROTOCOLO = "PROTOCOLO_ANALISIS.md (versión 1.0, 2026-12-02)"


def main(argv: list[str] | None = None) -> int:
    """Lee los datos, escribe la auditoría y, salvo ``--solo-auditoria``, ejecuta H1 y H2.

    Returns:
        0 si el procesamiento terminó; 1 si no quedó ninguna sesión válida.
    """
    parser = argparse.ArgumentParser(description="Análisis de precios: efecto IKEA digital")
    parser.add_argument("--input", required=True, help="CSV individual o carpeta de archivos CSV")
    parser.add_argument("--output", default="resultados", help="Carpeta para guardar resultados")
    parser.add_argument("--demo", action="store_true", help="Leer las sesiones de demostración en vez de las reales")
    parser.add_argument("--solo-auditoria", action="store_true",
                        help="Solo valida los datos y escribe la auditoría y los datos procesados (sin descriptivos por grupo ni pruebas)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    salida = Path(args.output)
    datos, auditoria = leer_csv(args.input, modo_demo=args.demo)
    escribir_auditoria(salida / "auditoria", auditoria)
    print(f"Archivos leídos: {auditoria['archivos_leidos']} de {auditoria['archivos_encontrados']}")
    print(f"Registros originales: {auditoria['registros_originales']}; válidos: {auditoria['registros_validos']}")
    print(f"Participantes válidos: {auditoria['participantes_validos']} "
          f"(construcción: {auditoria['participantes_construccion']}; observación: {auditoria['participantes_observacion']})")
    for aviso in auditoria["avisos"]:
        print("AVISO:", aviso)
    print(f"Auditoría: {(salida / 'auditoria' / 'informe_auditoria.md').resolve()}")
    if datos.empty:
        return 1
    pp = por_participante(datos)
    guardar_datos_procesados(salida, datos, pp)
    if args.solo_auditoria:
        print("Modo --solo-auditoria: no se calcularon descriptivos por grupo ni pruebas.")
        return 0

    niveles = resumen_por_nivel(datos)
    brechas = brechas_por_nivel_ic(datos)
    h1 = contraste_h1(datos)
    h2 = modelo_mixto(datos)
    tendencia = contraste_tendencia(datos)
    loo, resumen_loo = leave_one_out(datos)
    pruebas = {
        "protocolo": PROTOCOLO,
        "H1_welch_hedges": h1,
        "H1_decision": decision_h1(h1),
        "H2_modelo_mixto": h2,
        "H2_contraste_tendencia": tendencia,
        "H2_brechas_por_nivel": brechas.to_dict(orient="records"),
        "H2_decision": decision_h2(h2, tendencia, brechas),
        "influencia_leave_one_out": resumen_loo,
    }
    tablas = {
        "descriptivos": descriptivos(datos),
        "descriptivos_participantes": descriptivos_participantes(pp),
        "precios_geometricos_por_nivel": niveles.round(2),
        "diferencias_porcentuales": brechas,
        "leave_one_out": loo,
        "conductual_constructores": conductual_constructores(datos),
    }
    guardar_resultados(salida, tablas, pruebas)
    figuras = crear_graficos(datos, pp, brechas, tendencia, loo, resumen_loo, salida)
    resumen_markdown(salida, auditoria, pruebas, brechas, figuras, PROTOCOLO)
    print(f"H1: {pruebas['H1_decision']['codigo']} | H2: {pruebas['H2_decision']['codigo']}")
    print(f"Resultados guardados en: {salida.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
