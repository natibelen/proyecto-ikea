"""Datos sintéticos con el formato exacto de la aplicación, para las pruebas.

Nada de este módulo usa datos reales de participantes.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNAS = ["participant_id", "session_code", "group", "es_demo", "order", "object_type", "difficulty",
            "price_clp", "build_time_s", "response_time_s", "errors", "removals", "completed", "timestamp"]
ORDEN = [("pulsera", 1), ("pulsera", 2), ("pulsera", 3), ("collar", 1), ("collar", 2), ("collar", 3)]


def sesion(numero: str | int, grupo: str, precios: list, pid: str | None = None, demo: int = 0,
           rng: np.random.Generator | None = None) -> list[dict]:
    """Seis filas de una sesión en el orden de la app (pulsera 1-2-3, collar 1-2-3)."""
    rng = rng or np.random.default_rng(0)
    pid = pid or f"P{numero}X"
    t0 = datetime(2026, 11, 20, 15, 0, tzinfo=timezone.utc)
    filas = []
    for k, ((tipo, nivel), precio) in enumerate(zip(ORDEN, precios)):
        constr = grupo == "construccion"
        filas.append({
            "participant_id": pid, "session_code": str(numero), "group": grupo, "es_demo": demo, "order": k + 1,
            "object_type": tipo, "difficulty": nivel, "price_clp": precio,
            "build_time_s": round(float(15 + 10 * nivel + rng.normal(0, 3)), 2) if constr else "",
            "response_time_s": round(float(rng.uniform(2, 9)), 2),
            "errors": int(rng.poisson(0.3 * nivel)) if constr else "",
            "removals": int(rng.poisson(0.2 * nivel)) if constr else "",
            "completed": 1, "timestamp": (t0 + timedelta(seconds=40 * k)).isoformat().replace("+00:00", "Z"),
        })
    return filas


def experimento(rng: np.random.Generator, n_c: int, n_o: int, h1_log: float = 0.0,
                brecha_extra: tuple[float, float, float] = (0.0, 0.0, 0.0), sigma_u: float = 0.5,
                sigma_e: float = 0.15, redondear: bool = True) -> pd.DataFrame:
    """Experimento completo con efectos conocidos (escala log).

    Constructores: ln(precio) = base + h1_log + brecha_extra[nivel] + u_i + e.
    Observadores:  ln(precio) = base + u_i + e.
    """
    base = {("pulsera", d): np.log(1000) + 0.15 * (d - 1) for d in (1, 2, 3)}
    base.update({("collar", d): np.log(1000) + 0.40 + 0.15 * (d - 1) for d in (1, 2, 3)})
    filas = []
    for i in range(n_c + n_o):
        constr = i < n_c
        numero = i + 1 if constr else 31 + (i - n_c)
        u = rng.normal(0, sigma_u)
        precios = []
        for tipo, nivel in ORDEN:
            m = base[(tipo, nivel)] + u + rng.normal(0, sigma_e)
            if constr:
                m += h1_log + brecha_extra[nivel - 1]
            p = float(np.exp(m))
            precios.append(int(max(1, round(p))) if redondear else p)
        filas += sesion(numero, "construccion" if constr else "observacion", precios, pid=f"S{numero:02d}", rng=rng)
    return pd.DataFrame(filas, columns=COLUMNAS)


def escribir(df: pd.DataFrame | list, ruta: Path) -> Path:
    """Escribe un CSV como lo descarga la app (UTF-8 con BOM)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(df, columns=COLUMNAS).to_csv(ruta, index=False, encoding="utf-8-sig")
    return ruta


def caso_desordenado(carpeta: Path) -> dict:
    """Escribe tres CSV con todos los problemas que la auditoría debe detectar.

    Returns:
        Resultado esperado de la validación.
    """
    rng = np.random.default_rng(7)
    p = [1000, 1100, 1200, 1500, 1600, 1700]
    s1, s2, s31 = sesion(1, "construccion", p), sesion(2, "construccion", p), sesion(31, "observacion", p)
    demo = sesion("DEMO-C", "construccion", p, pid="PDEMO", demo=1)
    # Computador 1, primera exportación.
    escribir(s1 + s2 + s31 + demo, carpeta / "pc1_exportacion1.csv")
    # Computador 1, exportación acumulada: repite todo (duplicados) y agrega más sesiones.
    s3 = sesion(3, "construccion", p)
    s32 = sesion(32, "observacion", p)[:4]                                # incompleta
    escribir(s1 + s2 + s31 + demo + s3 + s32, carpeta / "pc1_exportacion2.csv")
    # Computador 2.
    s5 = sesion("05", "Construccion ", ["1.000", 1100, 1200, 1500, 1600, 1700])  # normalizaciones
    s33 = sesion(33, "observacion", p)
    s33[2]["price_clp"] = "abc"                                           # precio inválido → incompleta
    s4 = sesion(4, "observacion", p)                                      # grupo no coincide con el rango
    s34a = sesion(34, "observacion", p, pid="PA")
    s34b = sesion(34, "observacion", [900, 950, 990, 1400, 1450, 1500], pid="PB")  # número reutilizado
    s6 = sesion(6, "construccion", p)
    s6[5]["completed"] = 0                                                # no completado → incompleta
    s35 = sesion(35, "observacion", [1000, 1100, 1200, 1500, 1600, 900000])  # extremo: se conserva
    s99 = sesion(99, "observacion", p)[:1]                                # número fuera de rango
    s7 = sesion(7, "construccion", p)
    s7_extra = dict(s7[0], price_clp=5000, order=7)                       # contradictoria
    escribir(s5 + s33 + s4 + s34a + s34b + s6 + s35 + s99 + s7 + [s7_extra], carpeta / "pc2.csv")
    return {
        "registros_originales": 24 + 34 + 50,
        "validos_construccion": {"1", "2", "3", "5"},
        "validos_observacion": {"31", "35"},
        "duplicados": 18,       # la 2.ª exportación repite 18 registros reales (las demos se cuentan como demo)
        "demo": 12,
        "invalidos": 2,         # precio 'abc' (sesión 33) y número 99
        "no_completados": 1,    # sesión 6
        "excluidas": {"32": "sesion_incompleta", "33": "sesion_incompleta", "4": "grupo_no_coincide_con_rango",
                      "34": "numero_reutilizado", "6": "sesion_incompleta", "7": "valoraciones_contradictorias"},
    }
