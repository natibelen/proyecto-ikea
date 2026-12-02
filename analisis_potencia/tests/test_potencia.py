"""Pruebas del análisis de potencia (simulado; no usa datos reales).

Ejecutar desde analisis_potencia/:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "h2"))
sys.path.insert(0, str(RAIZ.parent / "analisis_efecto_ikea"))

from potencia_h2 import analitico as A  # noqa: E402
from potencia_h2 import escenarios as E  # noqa: E402
from potencia_h2.pruebas import lrt_mixto, regla_conjunta, tendencia  # noqa: E402
from potencia_h2.simulacion import a_dataframe, matrices_disenio, simular  # noqa: E402

warnings.filterwarnings("ignore")


class TestSimulacion(unittest.TestCase):
    def test_formas_y_grupos_desiguales(self):
        rng = np.random.default_rng(1)
        y = simular(rng, 15, 0.2, 0.25, 0.7, 0.0, (0, 0.5, 1), 50, E.BASE, n_obs=10)
        self.assertEqual(y.shape, (25, 6, 50))
        xb, xc = matrices_disenio(15, 10)
        self.assertEqual(xb.shape, (150, 5))
        self.assertEqual(xc.shape, (150, 7))

    def test_redondeo_y_colas_pesadas(self):
        rng = np.random.default_rng(2)
        y = simular(rng, 20, 0.0, 0.25, 0.7, 0.0, (0, 0.5, 1), 20, E.BASE, redondeo=True)
        p = np.exp(y)
        paso = 0.5 * 10.0 ** np.floor(np.log10(p))
        self.assertTrue(np.allclose(p / paso, np.round(p / paso), atol=1e-6))
        z = simular(np.random.default_rng(3), 200, 0.0, 0.25, 0.0, 0.0, (0, 0, 0), 50, E.BASE, residuo="t3")
        resid = z - z.mean(axis=(0, 2), keepdims=True)
        self.assertAlmostEqual(float(resid[:200].std()), 0.25, delta=0.03)   # DE reescalada a σe

    def test_misma_semilla_mismos_datos(self):
        a = simular(np.random.default_rng([5, 1]), 15, 0.2, 0.25, 0.7, 0.1, (0, 0.5, 1), 10, E.BASE)
        b = simular(np.random.default_rng([5, 1]), 15, 0.2, 0.25, 0.7, 0.1, (0, 0.5, 1), 10, E.BASE)
        self.assertTrue(np.array_equal(a, b))


class TestPruebasVsAnalisisReal(unittest.TestCase):
    """La versión rápida debe coincidir con las funciones que se aplicarán a los datos reales."""

    def test_lrt_tendencia_y_regla_coinciden(self):
        from ikea_analisis.estadistica import contraste_tendencia, modelo_mixto
        rng = np.random.default_rng(7)
        for n_c, n_o in ((8, 8), (10, 7)):
            y = simular(rng, n_c, 0.2, 0.25, 0.7, 0.05, (0, 0.5, 1), 3, E.BASE, n_obs=n_o)
            xb, xc = matrices_disenio(n_c, n_o)
            rap, ten = lrt_mixto(y, xb, xc), tendencia(y, n_c)
            conj = regla_conjunta(rap, ten, 0.05)
            for k in range(3):
                datos = a_dataframe(y[:, :, k], n_c)
                r, t = modelo_mixto(datos), contraste_tendencia(datos)
                self.assertAlmostEqual(r["chi2_interaccion"], rap["chi2"][k], places=3)
                self.assertAlmostEqual(t["estimacion_log"], ten["dif"][k], places=4)
                self.assertAlmostEqual(t["p_bilateral"], ten["p_tend"][k], places=6)
                real = (r["p_interaccion"] < 0.05) and (t["p_bilateral"] < 0.05) and (t["estimacion_log"] > 0)
                self.assertEqual(real, bool(conj[k]))

    def test_regla_conjunta_logica(self):
        lrt = {"p_lrt": np.array([0.01, 0.01, 0.20, 0.01])}
        ten = {"p_tend": np.array([0.01, 0.01, 0.01, 0.20]), "dif": np.array([0.1, -0.1, 0.1, 0.1])}
        self.assertEqual(regla_conjunta(lrt, ten, 0.05).tolist(), [True, False, False, False])


class TestAnaliticoVsSimulacion(unittest.TestCase):
    def test_contraste_y_f(self):
        rng = np.random.default_rng(11)
        y = simular(rng, 15, 0.2, 0.25, 0.7, 0.0, (0, 0.5, 1), 4000, E.BASE)
        ten = tendencia(y)
        sim = float(np.mean((ten["p_tend"] < 0.05) & (ten["dif"] > 0)))
        self.assertAlmostEqual(sim, A.potencia_contraste(15, 15, 0.2, 0.25), delta=0.03)
        xb, xc = matrices_disenio(15)
        f = float(np.mean(lrt_mixto(y, xb, xc)["p_f"] < 0.05))
        self.assertAlmostEqual(f, A.potencia_f(15, 15, 0.2, 0.25), delta=0.03)


class TestScripts(unittest.TestCase):
    """Los scripts reorganizados se ejecutan desde cualquier carpeta y generan sus salidas."""

    def test_potencia_h1(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(RAIZ / "h1" / "potencia_h1.py"), "--output", f"{tmp}/r",
                                "--figuras", f"{tmp}/f", "--sims", "2000"], capture_output=True, text=True, cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            sens = pd.read_csv(f"{tmp}/r/sensibilidad_d_minima.csv", encoding="utf-8-sig")
            self.assertAlmostEqual(float(sens.loc[sens.n_por_grupo == 15, "d_minima_80"].iloc[0]), 1.06, places=2)
            self.assertTrue(Path(f"{tmp}/f/sensibilidad_h1.png").exists())

    def test_simular_potencia_h2_rapido(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, str(RAIZ / "h2" / "simular_potencia_h2.py"), "--sims", "60",
                                "--validacion", "0", "--procesos", "1", "--output", f"{tmp}/r", "--figuras", f"{tmp}/f"],
                               capture_output=True, text=True, cwd=tmp)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            for f in ("principal", "fina", "patrones", "robustez", "n_requerido", "sensibilidad_mde", "error_tipo1",
                      "analitico_mde", "analitico_n_requerido"):
                self.assertTrue(Path(f"{tmp}/r/{f}.csv").exists(), f)
            for f in ("sensibilidad_mde_vs_n", "robustez_error_tipo1_n15", "potencia_vs_n_conjunta"):
                self.assertTrue(Path(f"{tmp}/f/{f}.png").exists(), f)
            t1 = pd.read_csv(f"{tmp}/r/error_tipo1.csv", encoding="utf-8-sig")
            self.assertIn("tipo1_conjunta", t1.columns)
            mde = pd.read_csv(f"{tmp}/r/sensibilidad_mde.csv", encoding="utf-8-sig")
            self.assertTrue({"participantes_totales", "registros_totales"}.issubset(mde.columns))
            self.assertTrue((mde.registros_totales == 12 * mde.n_por_grupo).all())


if __name__ == "__main__":
    unittest.main()
