"""Carga, validación y auditoría de los CSV generados por la aplicación web (carpeta proyecto/).

Reglas: dos grupos independientes, 6 modelos por participante (3 pulseras,
3 collares), una respuesta monetaria por modelo.

Códigos de sesión:
    * Número de participante 1–30 → construcción; 31–60 → observación.
    * Formato antiguo C01…/O01… (aceptado por compatibilidad).
    * DEMO-C / DEMO-O para sesiones de prueba.

Cada registro original termina en UNA sola categoría (sin doble conteo), evaluadas en este orden:

    1. ``excluido_demo``            sesión de demostración (o registro real en modo --demo).
    2. ``excluido_no_completado``   la columna ``completed`` no indica 1.
    3. ``fila_invalida``            algún campo no válido (grupo, joya, dificultad, precio o código).
    4. ``fila_duplicada``           copia exacta de otro registro ya contado (exportaciones acumuladas).
    5. ``sesion_excluida``          el registro es válido, pero su sesión completa se excluye.
    6. ``valido``                   entra al análisis.

Los CSV originales nunca se modifican: solo se leen.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

MODELOS = {(tipo, nivel) for tipo in ("pulsera", "collar") for nivel in (1, 2, 3)}
REQUERIDAS = {"session_code", "group", "object_type", "difficulty", "price_clp"}
# Debe coincidir con GRUPOS en proyecto/js/config.js.
RANGOS = {"construccion": (1, 30), "observacion": (31, 60)}
PATRON_REAL = r"^(?:\d{1,2}|[CO]\d{2,3})$"
PATRON_DEMO = r"^DEMO-[CO]$"
PRECIO_MIN, PRECIO_MAX = 1, 1_000_000
VERDADERO = {"1", "1.0", "true", "si", "sí"}
# El tiempo de respuesta queda fuera del análisis: no se incluye en los datos procesados.
COLUMNAS_FUERA_DEL_ANALISIS = ("response_time_s",)
CONDUCTUALES = ("build_time_s", "errors", "removals")

DISPOSICIONES = {
    "excluido_demo": "Registro de demostración (o registro real ignorado en modo demo)",
    "excluido_no_completado": "La columna completed no indica una respuesta completada",
    "fila_invalida": "Uno o más campos inválidos",
    "fila_duplicada": "Copia exacta de un registro ya contado",
    "sesion_excluida": "Registro válido de una sesión excluida completa",
    "valido": "Incluido en el análisis",
}
# Orden de prioridad del motivo principal de exclusión de una sesión.
MOTIVOS_SESION = {
    "numero_reutilizado": "El mismo número de participante aparece con más de un participant_id",
    "grupo_inconsistente": "La sesión mezcla registros de ambos grupos",
    "grupo_no_coincide_con_rango": "El grupo registrado no corresponde al rango del número",
    "valoraciones_contradictorias": "Una misma joya tiene más de una valoración distinta",
    "sesion_incompleta": "Faltan valoraciones válidas para completar los 6 modelos",
}


def _normalizar_codigo(codigo: str) -> str:
    """Quita ceros a la izquierda de los números de participante ("05" → "5")."""
    return str(int(codigo)) if codigo.isdigit() else codigo


def grupo_esperado(codigo: str) -> str | None:
    """Grupo experimental que corresponde a un código de sesión.

    Args:
        codigo: Número de participante (1–60), código antiguo C01/O01 o DEMO-C/DEMO-O.

    Returns:
        "construccion", "observacion" o None si el código no corresponde a ningún grupo.
    """
    codigo = str(codigo)
    if codigo.isdigit():
        n = int(codigo)
        for grupo, (desde, hasta) in RANGOS.items():
            if desde <= n <= hasta:
                return grupo
        return None
    if codigo.startswith(("C", "DEMO-C")):
        return "construccion"
    if codigo.startswith(("O", "DEMO-O")):
        return "observacion"
    return None


def _orden_codigo(codigo: str) -> str:
    """Clave de orden: números de participante en orden numérico, luego códigos de texto."""
    codigo = str(codigo)
    return codigo.zfill(4) if codigo.isdigit() else "~" + codigo


def _numero_precio(serie: pd.Series) -> pd.Series:
    """Convierte textos de precios CLP a números ("1.000" → 1000); lo no interpretable queda NaN."""
    return pd.to_numeric(
        serie.astype(str).str.strip().str.replace(r"(?<=\d)\.(?=\d{3}(?:\D|$))", "", regex=True),
        errors="coerce",
    )


def _texto_num(x: float) -> str:
    """Representación canónica de un número para comparar con el texto original."""
    return str(int(x)) if np.isfinite(x) and float(x).is_integer() else str(x)


def _leer_archivos(archivos: list[Path], raiz: Path) -> tuple[list[pd.DataFrame], list[dict]]:
    """Lee cada CSV como texto (sin convertir nada) y registra su estado."""
    partes, info = [], []
    for archivo in archivos:
        nombre = str(archivo.relative_to(raiz)) if raiz.is_dir() else archivo.name
        try:
            tabla = pd.read_csv(archivo, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        except Exception as exc:  # archivo ilegible: se informa y se continúa
            info.append({"archivo": nombre, "estado": "error_lectura", "registros": 0, "detalle": str(exc)[:200]})
            continue
        faltan = sorted(REQUERIDAS - set(tabla.columns))
        if faltan:
            info.append({"archivo": nombre, "estado": "columnas_faltantes", "registros": len(tabla),
                         "detalle": "Faltan columnas: " + ", ".join(faltan)})
            continue
        tabla = tabla.copy()
        tabla["archivo_origen"] = nombre
        tabla["fila_csv"] = np.arange(len(tabla)) + 2  # línea del archivo (la 1 es el encabezado)
        partes.append(tabla)
        info.append({"archivo": nombre, "estado": "leido", "registros": len(tabla), "detalle": ""})
    return partes, info


def _normalizar(bruto: pd.DataFrame) -> pd.DataFrame:
    """Normaliza formatos y deja constancia de cada cambio en la columna ``normalizaciones``."""
    cambios = [[] for _ in range(len(bruto))]

    def anotar(mascara: pd.Series, texto) -> None:
        for i in np.flatnonzero(mascara.to_numpy()):
            cambios[i].append(texto(i))

    orig = {c: bruto[c].astype(str) for c in ("session_code", "group", "object_type", "difficulty", "price_clp")}

    codigo = orig["session_code"].str.strip().str.upper().map(_normalizar_codigo)
    anotar(codigo != orig["session_code"], lambda i: f"session_code '{orig['session_code'].iat[i]}' → '{codigo.iat[i]}'")
    bruto["session_code"] = codigo

    for col in ("group", "object_type"):
        nuevo = orig[col].str.strip().str.lower()
        anotar(nuevo != orig[col], lambda i, c=col, n=nuevo: f"{c} '{orig[c].iat[i]}' → '{n.iat[i]}'")
        bruto[col] = nuevo

    dif = pd.to_numeric(orig["difficulty"].str.strip(), errors="coerce")
    cambio_dif = dif.notna() & (dif.map(_texto_num) != orig["difficulty"])
    anotar(cambio_dif, lambda i: f"difficulty '{orig['difficulty'].iat[i]}' → {_texto_num(dif.iat[i])}")
    bruto["difficulty"] = dif

    precio = _numero_precio(orig["price_clp"])
    cambio_precio = precio.notna() & (precio.map(_texto_num) != orig["price_clp"])
    anotar(cambio_precio, lambda i: f"price_clp '{orig['price_clp'].iat[i]}' → {_texto_num(precio.iat[i])}")
    bruto["price_clp"] = precio

    if "participant_id" in bruto:
        pid = bruto["participant_id"].astype(str)
        nuevo = pid.str.strip()
        anotar(nuevo != pid, lambda i: f"participant_id '{pid.iat[i]}' → '{nuevo.iat[i]}'")
        bruto["participant_id"] = nuevo
    else:
        bruto["participant_id"] = ""

    for col in CONDUCTUALES:
        if col not in bruto:
            bruto[col] = ""
        texto = bruto[col].astype(str).str.strip()
        num = pd.to_numeric(texto, errors="coerce")
        anotar((texto != "") & num.isna(), lambda i, c=col, t=texto: f"{c} '{t.iat[i]}' no numérico → vacío")
        bruto[col] = num

    bruto["normalizaciones"] = ["; ".join(c) for c in cambios]
    return bruto


def _motivos_fila(bruto: pd.DataFrame, modo_demo: bool) -> pd.Series:
    """Lista de problemas de cada registro (texto vacío si el registro es válido)."""
    patron = PATRON_DEMO if modo_demo else PATRON_REAL
    formato_ok = bruto["session_code"].str.match(patron, na=False)
    en_rango = bruto["session_code"].map(lambda c: grupo_esperado(c) is not None)
    p = bruto["price_clp"]
    reglas = [
        (~bruto["group"].isin(["construccion", "observacion"]), lambda r: f"group inválido ('{r.group}')"),
        (~bruto["object_type"].isin(["pulsera", "collar"]), lambda r: f"object_type inválido ('{r.object_type}')"),
        (~bruto["difficulty"].isin([1, 2, 3]), lambda r: f"difficulty inválida ('{r.difficulty_original}')"),
        (p.isna(), lambda r: f"price_clp no numérico ('{r.price_original}')"),
        (p.notna() & (p % 1 != 0), lambda r: f"price_clp no entero ({r.price_clp})"),
        (p.notna() & ~p.between(PRECIO_MIN, PRECIO_MAX),
         lambda r: f"price_clp fuera de rango {PRECIO_MIN}–{PRECIO_MAX:,} ({_texto_num(r.price_clp)})".replace(",", ".")),
        (~formato_ok, lambda r: f"session_code con formato inválido para este modo ('{r.session_code}')"),
        (formato_ok & ~en_rango, lambda r: f"número de participante fuera de los rangos 1–60 ('{r.session_code}')"),
    ]
    motivos = [[] for _ in range(len(bruto))]
    filas = list(bruto.itertuples(index=False))
    for mascara, texto in reglas:
        for i in np.flatnonzero(mascara.to_numpy()):
            motivos[i].append(texto(filas[i]))
    return pd.Series(["; ".join(m) for m in motivos], index=bruto.index)


def _evaluar_sesion(bloque: pd.DataFrame, previas: pd.DataFrame) -> list[tuple[str, str]]:
    """Motivos de exclusión de una sesión (lista vacía si la sesión es válida).

    Args:
        bloque: registros válidos y no duplicados de la sesión.
        previas: todos los registros de la sesión descartados antes (para explicar faltantes).
    """
    codigo = str(bloque["session_code"].iloc[0])
    motivos = []
    pids = sorted({p for p in bloque["participant_id"] if p})
    if len(pids) > 1:
        motivos.append(("numero_reutilizado", f"participant_id distintos: {', '.join(pids)}"))
    grupos = sorted(bloque["group"].unique())
    if len(grupos) > 1:
        motivos.append(("grupo_inconsistente", f"grupos registrados: {', '.join(grupos)}"))
    elif grupos[0] != grupo_esperado(codigo):
        motivos.append(("grupo_no_coincide_con_rango",
                        f"registrado '{grupos[0]}', esperado '{grupo_esperado(codigo)}' según el número"))
    conteo = bloque.groupby(["object_type", "difficulty"]).size()
    repetidos = [f"{t} nivel {int(d)}" for (t, d), k in conteo.items() if k > 1]
    if repetidos:
        motivos.append(("valoraciones_contradictorias", "más de un precio para: " + ", ".join(repetidos)))
    presentes = {(t, int(d)) for t, d in conteo.index}
    faltan = sorted(MODELOS - presentes, key=lambda m: (m[0] != "pulsera", m[1]))
    if faltan:
        detalle = "faltan: " + ", ".join(f"{t} nivel {d}" for t, d in faltan)
        if len(previas):
            resumen = previas["disposicion"].value_counts()
            detalle += " (registros de esta sesión descartados antes: " + ", ".join(
                f"{k} {v}" for v, k in resumen.items()) + ")"
        motivos.append(("sesion_incompleta", detalle))
    return motivos


def _valores_extremos(limpio: pd.DataFrame, umbral: float = 3.5) -> pd.DataFrame:
    """Identifica (sin excluir) precios muy alejados del resto de la misma joya.

    Usa el puntaje z modificado sobre ln(precio) por tipo de joya:
    z = 0,6745 · (x − mediana) / MAD, con |z| > 3,5 (Iglewicz y Hoaglin, 1993).
    Es solo informativo: ningún registro se elimina por su magnitud.
    """
    filas = []
    for tipo, sub in limpio.groupby("object_type"):
        x = np.log(sub["price_clp"])
        mad = float(np.median(np.abs(x - np.median(x))))
        if mad == 0:
            continue
        z = 0.6745 * (x - np.median(x)) / mad
        marcados = sub.loc[np.abs(z) > umbral]
        for idx, r in marcados.iterrows():
            filas.append({"id_registro": r.id_registro, "session_code": r.session_code, "group": r.group,
                          "object_type": tipo, "difficulty": int(r.difficulty), "price_clp": r.price_clp,
                          "z_modificado": round(float(z.loc[idx]), 2)})
    return pd.DataFrame(filas, columns=["id_registro", "session_code", "group", "object_type",
                                        "difficulty", "price_clp", "z_modificado"])


def leer_csv(entrada: str | Path, modo_demo: bool = False) -> tuple[pd.DataFrame, dict]:
    """Une todos los CSV de una carpeta, valida sesiones completas y documenta cada decisión.

    Args:
        entrada: Ruta a un CSV o carpeta con uno o más archivos CSV.
        modo_demo: Si es True, procesa solo códigos DEMO-C y DEMO-O;
            si es False, procesa únicamente sesiones reales (números 1–60
            o códigos antiguos C01/O01).

    Returns:
        ``(datos, auditoria)``. ``datos`` tiene seis valoraciones por participante
        válido (puede quedar vacío). ``auditoria`` contiene los conteos, los avisos
        y dos tablas: ``tabla_registros`` (destino de cada registro original) y
        ``tabla_sesiones`` (estado de cada sesión).

    Raises:
        FileNotFoundError: Si no existe la ruta de entrada.
        ValueError: Si no hay archivos CSV o ninguno tiene las columnas requeridas.
    """
    ruta = Path(entrada)
    if not ruta.exists():
        raise FileNotFoundError(f"No existe la ruta: {ruta}")
    archivos = sorted(ruta.rglob("*.csv")) if ruta.is_dir() else [ruta]
    if not archivos:
        raise ValueError(f"No se encontraron archivos CSV en {ruta}")
    partes, info_archivos = _leer_archivos(archivos, ruta)
    if not partes:
        raise ValueError("Ningún archivo posee las columnas requeridas por la aplicación.")

    bruto = pd.concat(partes, ignore_index=True)
    bruto["id_registro"] = bruto["archivo_origen"] + ":" + bruto["fila_csv"].astype(str)
    bruto["session_code_original"] = bruto["session_code"]
    bruto["difficulty_original"] = bruto["difficulty"]
    bruto["price_original"] = bruto["price_clp"]
    for col in ("es_demo", "completed"):
        if col not in bruto:
            bruto[col] = ""
    pid_original = bruto["participant_id"].astype(str).str.strip() if "participant_id" in bruto else pd.Series("", index=bruto.index)
    bruto = _normalizar(bruto)
    bruto["disposicion"] = ""
    bruto["motivo"] = ""
    bruto["detalle"] = ""

    def asignar(mascara: pd.Series, disposicion: str, motivo: str = "", detalle=None) -> None:
        libre = mascara & (bruto["disposicion"] == "")
        bruto.loc[libre, "disposicion"] = disposicion
        bruto.loc[libre, "motivo"] = motivo or disposicion
        if detalle is not None:
            bruto.loc[libre, "detalle"] = detalle[libre] if isinstance(detalle, pd.Series) else detalle

    # 1. Demos (o registros reales en modo demo).
    es_demo = bruto["es_demo"].astype(str).str.strip().str.lower().isin(VERDADERO)
    if modo_demo:
        asignar(~es_demo, "excluido_demo", "registro_real_en_modo_demo", "modo --demo: solo se analizan demos")
    else:
        asignar(es_demo, "excluido_demo", "sesion_demo", "es_demo = 1")
    # 2. Respuestas no completadas (solo si la columna existe y tiene valor).
    completado = bruto["completed"].astype(str).str.strip().str.lower()
    asignar((completado != "") & ~completado.isin(VERDADERO), "excluido_no_completado", "no_completado",
            "completed = " + completado)
    # 3. Campos inválidos.
    motivos = _motivos_fila(bruto, modo_demo)
    asignar(motivos != "", "fila_invalida", "campos_invalidos", motivos)
    # 4. Duplicados exactos (exportaciones acumuladas de un mismo navegador). La clave incluye
    #    participant_id: dos personas con el mismo número NO son un duplicado (ver paso 5).
    pendientes = bruto["disposicion"] == ""
    clave = ["session_code", "participant_id", "group", "object_type", "difficulty", "price_clp"]
    sub = bruto.loc[pendientes, clave]
    dup = sub.duplicated(keep="first")
    primero = sub.groupby(clave, dropna=False).ngroup()
    id_primero = bruto.loc[pendientes].groupby(primero)["id_registro"].transform("first")
    detalle_dup = pd.Series("", index=bruto.index)
    detalle_dup.loc[dup[dup].index] = "copia exacta de " + id_primero.loc[dup[dup].index]
    marca_dup = pd.Series(False, index=bruto.index)
    marca_dup.loc[dup[dup].index] = True
    asignar(marca_dup, "fila_duplicada", "duplicado_exacto", detalle_dup)

    # 5. Sesiones completas.
    pendientes = bruto["disposicion"] == ""
    filas_sesiones = []
    for codigo, bloque in bruto.loc[pendientes].groupby("session_code", sort=False):
        previas = bruto.loc[(bruto["session_code"] == codigo) & ~pendientes]
        motivos_s = _evaluar_sesion(bloque, previas)
        if motivos_s:
            principal = motivos_s[0][0]
            detalle = " | ".join(f"{m}: {d}" for m, d in motivos_s)
            bruto.loc[bloque.index, ["disposicion", "motivo", "detalle"]] = ["sesion_excluida", principal, detalle]
    asignar(bruto["disposicion"] == "", "valido", "valido", "")

    # Tabla por sesión: cada sesión en un único estado.
    for codigo, bloque in bruto.groupby("session_code", sort=False, dropna=False):
        disp = bloque["disposicion"].value_counts()
        if disp.get("valido", 0):
            estado, motivo, detalle = "incluida", "", ""
        elif disp.get("sesion_excluida", 0):
            fila = bloque.loc[bloque["disposicion"] == "sesion_excluida"].iloc[0]
            estado, motivo, detalle = "excluida", fila["motivo"], fila["detalle"]
        elif set(disp.index) == {"excluido_demo"}:
            estado, motivo, detalle = ("ignorada_modo_demo" if modo_demo else "demo"), "", ""
        else:
            estado = "sin_registros_evaluables"
            motivo = "todos sus registros se descartaron a nivel de fila"
            detalle = ", ".join(f"{k} {v}" for k, v in disp.items())
        grupos = sorted(g for g in bloque["group"].unique() if g in RANGOS)
        filas_sesiones.append({
            "session_code": codigo,
            "participant_ids": ", ".join(sorted({p for p in bloque["participant_id"] if p})),
            "grupo_registrado": ", ".join(grupos), "grupo_esperado": grupo_esperado(codigo) or "",
            "registros_originales": len(bloque),
            **{f"registros_{k}": int(disp.get(k, 0)) for k in DISPOSICIONES},
            "estado": estado, "motivo_principal": motivo, "detalle": detalle,
            "archivos": ", ".join(sorted(bloque["archivo_origen"].unique())),
        })
    sesiones = pd.DataFrame(filas_sesiones)
    sesiones = sesiones.sort_values("session_code", key=lambda c: c.map(_orden_codigo)).reset_index(drop=True)

    # Datos procesados (solo registros válidos, sin columnas fuera del análisis).
    limpio = bruto.loc[bruto["disposicion"] == "valido"].copy()
    limpio["difficulty"] = limpio["difficulty"].astype(int)
    limpio["price_clp"] = limpio["price_clp"].astype(float)
    limpio["participant"] = limpio["session_code"]
    limpio["nivel"] = limpio["difficulty"].map({1: "Fácil", 2: "Medio", 3: "Difícil"})
    auxiliares = ["session_code_original", "difficulty_original", "price_original", "disposicion",
                  "motivo", "detalle", *COLUMNAS_FUERA_DEL_ANALISIS]
    limpio = limpio.drop(columns=[c for c in auxiliares if c in limpio])
    limpio = limpio.sort_values(
        ["session_code", "object_type", "difficulty"],
        key=lambda col: col.map(_orden_codigo) if col.name == "session_code" else col,
    ).reset_index(drop=True)

    registros = bruto[["id_registro", "archivo_origen", "fila_csv", "participant_id", "session_code_original",
                       "session_code", "group", "object_type", "difficulty_original", "price_original",
                       "disposicion", "motivo", "detalle", "normalizaciones"]].copy()
    registros.insert(3, "participant_id_original", pid_original.values)
    extremos = _valores_extremos(limpio) if len(limpio) else _valores_extremos(limpio.assign(price_clp=[]))

    avisos = []
    conteo_disp = registros["disposicion"].value_counts()
    if conteo_disp.get("fila_invalida", 0):
        avisos.append(f"{conteo_disp['fila_invalida']} registro(s) con campos inválidos (ver auditoría).")
    reutilizados = sesiones.loc[sesiones["motivo_principal"] == "numero_reutilizado", "session_code"].tolist()
    if reutilizados and not modo_demo:
        avisos.append("Número(s) de participante usados por más de una persona, excluidos: " + ", ".join(map(str, reutilizados)))
    excluidas = sesiones.loc[sesiones["estado"] == "excluida", "session_code"].tolist()
    if excluidas:
        avisos.append(f"Sesiones excluidas ({len(excluidas)}): " + ", ".join(map(str, excluidas)))
    for a in info_archivos:
        if a["estado"] != "leido":
            avisos.append(f"Archivo ignorado ({a['estado']}): {a['archivo']}. {a['detalle']}")
    if limpio.empty:
        avisos.append("No quedó ninguna sesión completa y válida.")

    n_norm = registros["normalizaciones"].str.len().gt(0)
    tipos_norm = {}
    for texto in registros.loc[n_norm, "normalizaciones"]:
        for parte in texto.split("; "):
            campo = parte.split(" ")[0]
            tipos_norm[campo] = tipos_norm.get(campo, 0) + 1
    auditoria = {
        "fecha_procesamiento": datetime.now().isoformat(timespec="seconds"),
        "entrada": str(ruta),
        "modo": "demo" if modo_demo else "real",
        "archivos": info_archivos,
        "archivos_encontrados": len(archivos),
        "archivos_leidos": len(partes),
        "registros_originales": int(len(bruto)),
        "participant_ids_originales": int(registros.loc[registros["participant_id"] != "", "participant_id"].nunique()),
        "sesiones_originales": int(len(sesiones)),
        "registros_por_disposicion": {k: int(conteo_disp.get(k, 0)) for k in DISPOSICIONES},
        "sesiones_por_estado": {k: int(v) for k, v in sesiones["estado"].value_counts().items()},
        "sesiones_excluidas_por_motivo": {k: int(v) for k, v in
                                          sesiones.loc[sesiones["estado"] == "excluida", "motivo_principal"].value_counts().items()},
        "sesiones_incompletas": int(((sesiones["estado"] == "excluida") & (sesiones["motivo_principal"] == "sesion_incompleta")).sum()),
        "registros_con_normalizaciones": int(n_norm.sum()),
        "normalizaciones_por_campo": tipos_norm,
        "valores_extremos_informativos": int(len(extremos)),
        "participantes_validos": int(limpio["participant"].nunique()) if len(limpio) else 0,
        "participantes_construccion": int(limpio.loc[limpio.group == "construccion", "participant"].nunique()) if len(limpio) else 0,
        "participantes_observacion": int(limpio.loc[limpio.group == "observacion", "participant"].nunique()) if len(limpio) else 0,
        "registros_validos": int(len(limpio)),
        "columnas_excluidas_del_analisis": list(COLUMNAS_FUERA_DEL_ANALISIS),
        "avisos": avisos,
        "tabla_registros": registros,
        "tabla_sesiones": sesiones,
        "tabla_extremos": extremos,
    }
    assert sum(auditoria["registros_por_disposicion"].values()) == auditoria["registros_originales"]
    return limpio, auditoria
