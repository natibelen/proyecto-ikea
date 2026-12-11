"""Pruebas del análisis experimental con datos SINTÉTICOS (nunca con datos reales).

Ejecutar desde analisis_efecto_ikea/:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))

import sinteticos as S  # noqa: E402
from ikea_analisis import estadistica as est  # noqa: E402
from ikea_analisis.auditoria import escribir_auditoria  # noqa: E402
from ikea_analisis.carga import leer_csv  # noqa: E402

warnings.filterwarnings("ignore")


def _hash(carpeta: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(carpeta.glob("*.csv"))}


def _datos(rng_semilla: int, n_c: int, n_o: int, **kw) -> pd.DataFrame:
    """Experimento sintético ya validado por leer_csv (mismo camino que los datos reales)."""
    tmp = Path(tempfile.mkdtemp())
    try:
        S.escribir(S.experimento(np.random.default_rng(rng_semilla), n_c, n_o, **kw), tmp / "exp.csv")
        datos, _ = leer_csv(tmp)
        return datos
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class TestCargaYAuditoria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.esperado = S.caso_desordenado(cls.tmp / "datos")
        cls.hash_antes = _hash(cls.tmp / "datos")
        cls.datos, cls.aud = leer_csv(cls.tmp / "datos")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_conteos_por_destino(self):
        d = self.aud["registros_por_disposicion"]
        self.assertEqual(self.aud["registros_originales"], self.esperado["registros_originales"])
        self.assertEqual(d["excluido_demo"], self.esperado["demo"])
        self.assertEqual(d["fila_duplicada"], self.esperado["duplicados"])
        self.assertEqual(d["fila_invalida"], self.esperado["invalidos"])
        self.assertEqual(d["excluido_no_completado"], self.esperado["no_completados"])
        self.assertEqual(sum(d.values()), self.aud["registros_originales"])  # sin doble conteo

    def test_un_destino_por_registro(self):
        reg = self.aud["tabla_registros"]
        self.assertEqual(len(reg), self.aud["registros_originales"])
        self.assertTrue(reg["id_registro"].is_unique)
        self.assertFalse((reg["disposicion"] == "").any())

    def test_sesiones_excluidas_y_motivos(self):
        ses = self.aud["tabla_sesiones"].set_index("session_code")
        for codigo, motivo in self.esperado["excluidas"].items():
            self.assertEqual(ses.loc[codigo, "estado"], "excluida", codigo)
            self.assertEqual(ses.loc[codigo, "motivo_principal"], motivo, codigo)
        self.assertEqual(ses.loc["99", "estado"], "sin_registros_evaluables")
        self.assertEqual(ses.loc["DEMO-C", "estado"], "demo")
        self.assertEqual(self.aud["sesiones_incompletas"], 3)

    def test_participantes_validos(self):
        g = self.datos.groupby("group")["participant"].unique()
        self.assertEqual(set(g["construccion"]), self.esperado["validos_construccion"])
        self.assertEqual(set(g["observacion"]), self.esperado["validos_observacion"])
        self.assertEqual(self.aud["registros_validos"], 6 * 6)
        self.assertTrue((self.datos.groupby("participant").size() == 6).all())

    def test_normalizaciones_registradas_no_silenciosas(self):
        reg = self.aud["tabla_registros"]
        s5 = reg[reg["session_code_original"] == "05"]
        self.assertTrue(s5["normalizaciones"].str.contains("session_code '05' → '5'").all())
        self.assertTrue(s5["normalizaciones"].str.contains("price_clp '1.000' → 1000").any())
        p = self.datos[(self.datos.participant == "5") & (self.datos.object_type == "pulsera") & (self.datos.difficulty == 1)]
        self.assertEqual(float(p["price_clp"].iloc[0]), 1000.0)
        self.assertEqual(self.aud["normalizaciones_por_campo"].get("price_clp"), 1)

    def test_extremo_se_conserva_y_se_informa(self):
        self.assertIn(900000.0, self.datos["price_clp"].tolist())
        ext = self.aud["tabla_extremos"]
        self.assertIn("35", ext["session_code"].tolist())

    def test_tiempo_de_respuesta_fuera_del_analisis(self):
        self.assertNotIn("response_time_s", self.datos.columns)

    def test_originales_no_se_modifican(self):
        escribir_auditoria(self.tmp / "out" / "auditoria", self.aud)
        self.assertEqual(_hash(self.tmp / "datos"), self.hash_antes)

    def test_informe_auditoria(self):
        carpeta = self.tmp / "out2" / "auditoria"
        archivos = escribir_auditoria(carpeta, self.aud)
        for a in archivos:
            self.assertTrue((carpeta / a).exists(), a)
        md = (carpeta / "informe_auditoria.md").read_text(encoding="utf-8")
        for texto in ("Destino de cada registro", "Sesiones excluidas y motivos", "numero_reutilizado",
                      "copia exacta de pc1_exportacion1.csv:2", "price_clp no numérico ('abc')", "**Total** | | **108**"):
            self.assertIn(texto, md)
        reg = pd.read_csv(carpeta / "registros.csv", encoding="utf-8-sig", dtype=str)
        self.assertEqual(len(reg), 108)
        js = json.loads((carpeta / "resumen_auditoria.json").read_text(encoding="utf-8"))
        self.assertEqual(js["registros_por_disposicion"]["valido"], 36)

    def test_mismo_numero_mismo_precio_no_es_duplicado(self):
        """Corrección P7: dos personas con el mismo número y precios idénticos no se cuentan como duplicado."""
        tmp = self.tmp / "p7"
        p = [1000, 1100, 1200, 1500, 1600, 1700]
        S.escribir(S.sesion(36, "observacion", p, pid="PX") + S.sesion(36, "observacion", p, pid="PY")
                   + S.sesion(37, "observacion", p) + S.sesion(1, "construccion", p) + S.sesion(2, "construccion", p), tmp / "a.csv")
        datos, aud = leer_csv(tmp)
        self.assertEqual(aud["registros_por_disposicion"]["fila_duplicada"], 0)
        ses = aud["tabla_sesiones"].set_index("session_code")
        self.assertEqual(ses.loc["36", "motivo_principal"], "numero_reutilizado")
        self.assertNotIn("36", set(datos["participant"]))

    def test_modo_demo(self):
        datos, aud = leer_csv(self.tmp / "datos", modo_demo=True)
        self.assertEqual(set(datos["participant"]), {"DEMO-C"})
        reg = aud["tabla_registros"]
        self.assertTrue((reg.loc[reg.disposicion == "excluido_demo", "motivo"] == "registro_real_en_modo_demo").all())


class TestFormulas(unittest.TestCase):
    def test_factor_hedges(self):
        for gl in (10, 28, 58):
            self.assertAlmostEqual(est.factor_hedges(gl), 1 - 3 / (4 * gl - 1), places=3)

    def test_ic_d_no_central(self):
        d, n1, n2 = 0.8, 15, 15
        lo, hi = est.ic_d_no_central(d, n1, n2)
        k, gl = np.sqrt(n1 * n2 / (n1 + n2)), n1 + n2 - 2
        self.assertAlmostEqual(stats.nct.cdf(d * k, gl, lo * k), 0.975, places=6)
        self.assertAlmostEqual(stats.nct.cdf(d * k, gl, hi * k), 0.025, places=6)
        self.assertLess(lo, d)
        self.assertGreater(hi, d)

    def test_welch_coincide_con_scipy_y_coherencia_de(self):
        rng = np.random.default_rng(1)
        c, o = rng.normal(0.4, 0.6, 15), rng.normal(0, 0.9, 15)
        r = est._welch(c, o)
        ref = stats.ttest_ind(c, o, equal_var=False)
        self.assertAlmostEqual(r["t"], ref.statistic, places=4)
        self.assertAlmostEqual(r["p_bilateral"], ref.pvalue, places=8)
        # Con n iguales, la DE conjunta es la DE promedio √((s1² + s2²)/2).
        self.assertAlmostEqual(r["de_conjunta_log"], np.sqrt((c.var(ddof=1) + o.var(ddof=1)) / 2), places=4)
        self.assertAlmostEqual(r["hedges_g"], r["cohen_d"] * r["factor_hedges_J"], places=3)
        self.assertLess(abs(r["hedges_g"]), abs(r["cohen_d"]))
        # IC de la diferencia porcentual = exp(IC log) − 1.
        self.assertAlmostEqual(r["ic95_porcentaje_inferior"], round(100 * np.expm1(r["ic95_diferencia_logaritmica"][0]), 2), places=1)


class TestEfectosConocidos(unittest.TestCase):
    def test_h1_detecta_efecto_conocido(self):
        datos = _datos(11, 40, 40, h1_log=0.4, sigma_u=0.3)
        h1 = est.contraste_h1(datos)
        self.assertLess(h1["p_bilateral"], 0.05)
        self.assertEqual(est.decision_h1(h1)["codigo"], "respaldo")
        self.assertLess(h1["ic95_porcentaje_inferior"], 100 * np.expm1(0.4))
        self.assertGreater(h1["ic95_porcentaje_superior"], 100 * np.expm1(0.4))

    def test_h1_sin_efecto(self):
        h1 = est.contraste_h1(_datos(12, 15, 15, h1_log=0.0))
        self.assertNotEqual(est.decision_h1(h1)["codigo"], "respaldo")
        self.assertIn("no demuestra", est.decision_h1(h1)["texto"])

    def _h2(self, semilla, extra, n=30, sigma_e=0.08):
        datos = _datos(semilla, n, n, h1_log=0.2, brecha_extra=extra, sigma_u=0.4, sigma_e=sigma_e)
        lrt, ten, br = est.modelo_mixto(datos), est.contraste_tendencia(datos), est.brechas_por_nivel_ic(datos)
        return datos, lrt, ten, br, est.decision_h2(lrt, ten, br)

    def test_h2_creciente(self):
        _, lrt, ten, br, dec = self._h2(21, (0.0, 0.15, 0.30))
        self.assertEqual(dec["codigo"], "respaldo")
        self.assertAlmostEqual(ten["estimacion_log"], 0.30, delta=0.06)
        # Signos: β de observacion:nivel 3 es NEGATIVO cuando la brecha crece.
        self.assertLess(lrt["coeficientes"]["C(group)[T.observacion]:C(difficulty)[T.3]"], 0)

    def test_h2_decreciente_no_respalda(self):
        _, lrt, ten, _, dec = self._h2(22, (0.30, 0.15, 0.0))
        self.assertLess(lrt["p_interaccion"], 0.05)          # la LRT sola sí sería significativa
        self.assertLess(ten["estimacion_log"], 0)
        self.assertEqual(dec["codigo"], "cambio_no_predicho")
        self.assertFalse(dec["regla_conjunta_cumplida"])

    def test_h2_solo_nivel_medio_no_respalda(self):
        _, lrt, _, _, dec = self._h2(23, (0.0, 0.30, 0.0))
        self.assertLess(lrt["p_interaccion"], 0.05)
        self.assertFalse(dec["regla_conjunta_cumplida"])

    def test_h2_extremos_sin_progresion(self):
        _, _, _, br, dec = self._h2(24, (0.0, 0.45, 0.30), n=40)
        self.assertTrue(dec["regla_conjunta_cumplida"])
        self.assertFalse(dec["brechas_ordenadas_n1_n2_n3"])
        self.assertEqual(dec["codigo"], "respaldo_parcial_extremos")
        self.assertIn("No se afirma un crecimiento progresivo", dec["texto"])

    def test_h2_sin_interaccion(self):
        _, _, _, _, dec = self._h2(25, (0.0, 0.0, 0.0), n=15, sigma_e=0.25)
        self.assertNotIn(dec["codigo"], ("respaldo", "respaldo_parcial_extremos"))

    def test_signos_y_equivalencias(self):
        _, lrt, ten, br, _ = self._h2(26, (0.0, 0.1, 0.2), n=15, sigma_e=0.2)
        bm = lrt["brechas_log_implicadas_por_el_modelo"]
        for k in (1, 2, 3):   # diseño balanceado: el modelo reproduce las brechas descriptivas
            self.assertAlmostEqual(bm[f"nivel_{k}"], float(br.loc[br.difficulty == k, "brecha_log"].iloc[0]), places=3)
        self.assertAlmostEqual(-lrt["coeficientes"]["C(group)[T.observacion]:C(difficulty)[T.3]"], ten["estimacion_log"], places=3)
        cv = lrt["componentes_varianza"]
        self.assertTrue(0 < cv["icc"] < 1)


class TestMuestrasPequenasYExtremos(unittest.TestCase):
    def test_un_participante_por_grupo(self):
        datos = _datos(31, 1, 1)
        self.assertEqual(est.contraste_h1(datos)["estado"], "no_ejecutado")
        self.assertEqual(est.modelo_mixto(datos)["estado"], "no_ejecutado")
        tabla, res = est.leave_one_out(datos)
        self.assertEqual(res["estado"], "no_ejecutado")
        self.assertEqual(est.decision_h2(est.modelo_mixto(datos), est.contraste_tendencia(datos),
                                         est.brechas_por_nivel_ic(datos))["codigo"], "no_ejecutado")

    def test_dos_por_grupo(self):
        datos = _datos(32, 2, 2)
        h1 = est.contraste_h1(datos)
        self.assertEqual(h1["estado"], "ok")
        self.assertIsNotNone(h1["hedges_g_ic95"])
        self.assertEqual(est.modelo_mixto(datos)["estado"], "no_ejecutado")

    def test_valor_extremo_no_se_elimina_y_se_ve_su_influencia(self):
        df = S.experimento(np.random.default_rng(33), 12, 12, h1_log=0.2)
        df.loc[df.session_code == "1", "price_clp"] = 1_000_000   # un constructor con precios extremos
        tmp = Path(tempfile.mkdtemp())
        S.escribir(df, tmp / "x.csv")
        datos, aud = leer_csv(tmp)
        shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(aud["participantes_validos"], 24)
        tabla, res = est.leave_one_out(datos)
        self.assertEqual(datos["participant"].nunique(), 24)            # LOO no excluye a nadie
        fila = tabla.set_index("participante_excluido").loc["1"]
        cambio = abs(fila["h1_diferencia_pct"] - res["h1_estimacion_completa_pct"])
        otros = (tabla.set_index("participante_excluido").drop("1")["h1_diferencia_pct"] - res["h1_estimacion_completa_pct"]).abs()
        self.assertGreater(cambio, otros.max())                          # el extremo es el más influyente

    def test_conductual_solo_constructores(self):
        datos = _datos(34, 6, 6)
        tab = est.conductual_constructores(datos)
        self.assertEqual(list(tab["difficulty"]), [1, 2, 3])
        self.assertTrue((tab["n_participantes"] == 6).all())
        self.assertTrue((tab["n_registros"] == 12).all())
        self.assertFalse(any("respuesta" in c or "response" in c for c in tab.columns))


class TestFlujoCompleto(unittest.TestCase):
    def test_analizar_genera_todo(self):
        import analizar
        tmp = Path(tempfile.mkdtemp())
        try:
            S.escribir(S.experimento(np.random.default_rng(41), 15, 15, h1_log=0.3, brecha_extra=(0, 0.1, 0.2)), tmp / "d" / "a.csv")
            antes = _hash(tmp / "d")
            self.assertEqual(analizar.main(["--input", str(tmp / "d"), "--output", str(tmp / "r")]), 0)
            esperados = ["auditoria/informe_auditoria.md", "auditoria/registros.csv", "auditoria/sesiones.csv",
                         "datos_consolidados.csv", "valoraciones_por_participante.csv", "descriptivos.csv",
                         "descriptivos_participantes.csv", "precios_geometricos_por_nivel.csv", "diferencias_porcentuales.csv",
                         "leave_one_out.csv", "conductual_constructores.csv", "pruebas_estadisticas.json",
                         "resumen_resultados.md", "h1_valoraciones_individuales.png", "h1_valoraciones_todas.png", "h2_trayectorias_individuales.png",
                         "h2_cambio_individual.png", "diferencia_porcentual_por_dificultad.png", "influencia_leave_one_out.png",
                         "precios_pulseras.png", "precios_collares.png"]
            for f in esperados:
                self.assertTrue((tmp / "r" / f).exists(), f)
            js = json.loads((tmp / "r" / "pruebas_estadisticas.json").read_text(encoding="utf-8"))
            for clave in ("H1_welch_hedges", "H1_decision", "H2_modelo_mixto", "H2_contraste_tendencia", "H2_decision"):
                self.assertIn(clave, js)
            cons = pd.read_csv(tmp / "r" / "datos_consolidados.csv", encoding="utf-8-sig")
            self.assertNotIn("response_time_s", cons.columns)
            self.assertEqual(_hash(tmp / "d"), antes)
            # Modo solo auditoría: sin pruebas.
            self.assertEqual(analizar.main(["--input", str(tmp / "d"), "--output", str(tmp / "r2"), "--solo-auditoria"]), 0)
            self.assertTrue((tmp / "r2" / "auditoria" / "informe_auditoria.md").exists())
            self.assertFalse((tmp / "r2" / "pruebas_estadisticas.json").exists())
            self.assertFalse((tmp / "r2" / "descriptivos.csv").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_sin_sesiones_validas_escribe_auditoria(self):
        import analizar
        tmp = Path(tempfile.mkdtemp())
        try:
            S.escribir(S.sesion(1, "construccion", [1, 2, 3, 4, 5, 6])[:3], tmp / "d" / "a.csv")
            self.assertEqual(analizar.main(["--input", str(tmp / "d"), "--output", str(tmp / "r")]), 1)
            self.assertTrue((tmp / "r" / "auditoria" / "informe_auditoria.md").exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
