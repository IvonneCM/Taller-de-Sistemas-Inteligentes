"""Comprobaciones contra fuga de información. Uso: python verificar.py -v

El nombre no empieza por test_ a propósito: es un experimento y no debe
entrar en la suite ni en la CI del proyecto.
"""

import unittest
from pathlib import Path

import pandas as pd

import experimento as ex

PANEL = pd.read_csv(Path(__file__).resolve().parent / "datos" / "panel_mensual.csv", parse_dates=["mes"])


class SinFuga(unittest.TestCase):
    def test_variables_no_cambian_si_se_altera_el_mes_objetivo_y_el_futuro(self):
        limpio, cols = ex.construir(PANEL)
        for corte in ("2015-03-01", "2019-01-01", "2020-07-01"):
            t = pd.Timestamp(corte)
            roto = PANEL.copy()
            roto.loc[roto.mes >= t, ["casos", *ex.CLIMA]] = 99999
            alterado, _ = ex.construir(roto)
            pd.testing.assert_frame_equal(
                limpio.loc[limpio.mes <= t, cols], alterado.loc[alterado.mes <= t, cols])

    def test_canal_usa_exactamente_los_7_anios_anteriores(self):
        df = ex.con_canal(PANEL)
        m = df[(df.municipio == "IXIAMAS") & (df.mes.dt.month == 3)].set_index("mes")
        previos = m.casos.loc[pd.date_range("2013-03-01", periods=7, freq=pd.DateOffset(years=1))]
        self.assertAlmostEqual(m.canal_q3.loc["2020-03-01"], previos.quantile(0.75))

    def test_sin_historia_completa_no_hay_etiqueta(self):
        df = ex.con_canal(PANEL)
        self.assertTrue(df[df.mes.dt.year < 2012].brote.isna().all())
        self.assertTrue(df[df.mes.dt.year >= 2012].brote.notna().all())

    def test_desarrollo_y_prueba_no_se_solapan(self):
        datos, _ = ex.construir(PANEL)
        self.assertLess(max(ex.ANIOS_VALIDACION), 2019)
        self.assertEqual(ex.FIN_DESARROLLO, 2018)
        self.assertEqual(len(datos), 4 * 12 * 10)


if __name__ == "__main__":
    unittest.main()
