"""TASK-049: pruebas del AutoML (Optuna) sobre el baseline, sin base de datos."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.features import generar_features

HAY_DEPENDENCIAS = all(
    importlib.util.find_spec(nombre) is not None
    for nombre in ("xgboost", "sklearn", "optuna")
)

if HAY_DEPENDENCIAS:
    from app.ml import automl, entrenamiento


def panel_aleatorio(municipios=8, semanas=16, semilla=7) -> pd.DataFrame:
    """Panel sintetico con ambas clases en cada horizonte."""
    rng = np.random.default_rng(semilla)
    filas = []
    for m in range(municipios):
        for semana in range(1, semanas + 1):
            casos = float(rng.integers(0, 4))
            filas.append(
                {
                    "municipio": f"M{m}",
                    "enfermedad": "dengue",
                    "anio": 2026,
                    "semana_epidemiologica": semana,
                    "casos_dengue": casos,
                    "temperatura_media": 20.0 + rng.normal(),
                    "humedad_media": 60.0 + rng.normal(),
                    "precipitacion_total_mm": float(rng.integers(0, 30)),
                    "casos_dengue_t_mas_3": (
                        float(rng.integers(0, 3))
                        if semana <= semanas - 3
                        else np.nan
                    ),
                    "casos_dengue_t_mas_4": (
                        float(rng.integers(0, 3))
                        if semana <= semanas - 4
                        else np.nan
                    ),
                }
            )
    return pd.DataFrame(filas)


@unittest.skipUnless(HAY_DEPENDENCIAS, "Faltan xgboost, scikit-learn u optuna.")
class TestDivisionDeOrigenes(unittest.TestCase):
    def setUp(self):
        self.datos = generar_features(panel_aleatorio())

    def test_busqueda_y_reserva_son_disjuntas_y_cronologicas(self):
        particiones = entrenamiento.particiones_walk_forward(self.datos, 3)
        busqueda, reserva = automl.dividir_origenes(particiones)
        self.assertEqual(len(busqueda) + len(reserva), len(particiones))
        self.assertGreaterEqual(len(reserva), 1)
        origenes_b = {p.origen for p in busqueda}
        origenes_r = {p.origen for p in reserva}
        self.assertFalse(origenes_b & origenes_r)
        self.assertLess(max(origenes_b), min(origenes_r))

    def test_cuatro_origenes_dan_dos_y_dos(self):
        falsos = [
            entrenamiento.Particion(
                origen=pd.Timestamp("2026-01-05") + pd.Timedelta(weeks=i),
                train=pd.Index([0]),
                test=pd.Index([1]),
            )
            for i in range(4)
        ]
        busqueda, reserva = automl.dividir_origenes(falsos)
        self.assertEqual((len(busqueda), len(reserva)), (2, 2))

    def test_dos_origenes_dan_uno_y_uno(self):
        falsos = [
            entrenamiento.Particion(
                origen=pd.Timestamp("2026-01-05") + pd.Timedelta(weeks=i),
                train=pd.Index([0]),
                test=pd.Index([1]),
            )
            for i in range(2)
        ]
        busqueda, reserva = automl.dividir_origenes(falsos)
        self.assertEqual((len(busqueda), len(reserva)), (1, 1))

    def test_un_solo_origen_no_se_puede_dividir(self):
        uno = [
            entrenamiento.Particion(
                origen=pd.Timestamp("2026-01-05"),
                train=pd.Index([0]),
                test=pd.Index([1]),
            )
        ]
        with self.assertRaises(ValueError):
            automl.dividir_origenes(uno)


@unittest.skipUnless(HAY_DEPENDENCIAS, "Faltan xgboost, scikit-learn u optuna.")
class TestUmbral(unittest.TestCase):
    def test_separable_elige_umbral_que_separa(self):
        y = np.array([0, 0, 0, 0, 1, 1, 1, 1])
        p = np.array([0.1, 0.2, 0.15, 0.3, 0.7, 0.8, 0.75, 0.9])
        umbral = automl.elegir_umbral(y, p)
        self.assertGreater(umbral, 0.3)
        self.assertLessEqual(umbral, 0.7)

    def test_empate_prefiere_el_cercano_a_0_5(self):
        y = np.array([0, 0, 1, 1])
        p = np.array([0.1, 0.2, 0.8, 0.9])
        self.assertEqual(automl.elegir_umbral(y, p), 0.5)

    def test_una_sola_clase_devuelve_0_5(self):
        self.assertEqual(
            automl.elegir_umbral(np.zeros(5), np.linspace(0.1, 0.9, 5)), 0.5
        )


@unittest.skipUnless(HAY_DEPENDENCIAS, "Faltan xgboost, scikit-learn u optuna.")
class TestDecisionPromocion(unittest.TestCase):
    V1 = {"roc_auc": 0.60, "pr_auc": 0.40, "balanced_accuracy": 0.55}
    REGLA = {"balanced_accuracy": 0.60}

    def v2(self, **cambios):
        base = {
            "positivos": 20,
            "roc_auc": 0.70,
            "pr_auc": 0.50,
            "balanced_accuracy": 0.70,
        }
        base.update(cambios)
        return base

    def test_promueve_si_cumple_todo(self):
        d = automl.decidir_promocion(self.V1, self.v2(), self.REGLA)
        self.assertTrue(d["promover"])

    def test_no_promueve_si_no_supera_a_v1(self):
        d = automl.decidir_promocion(
            self.V1, self.v2(roc_auc=0.61), self.REGLA
        )
        self.assertFalse(d["promover"])
        self.assertFalse(d["criterios"]["roc_auc_supera_v1"])

    def test_no_promueve_si_no_supera_a_la_regla(self):
        d = automl.decidir_promocion(
            self.V1, self.v2(balanced_accuracy=0.61), self.REGLA
        )
        self.assertFalse(d["promover"])

    def test_reserva_con_pocos_positivos_no_es_concluyente(self):
        d = automl.decidir_promocion(
            self.V1, self.v2(positivos=1), self.REGLA
        )
        self.assertFalse(d["promover"])
        self.assertFalse(d["criterios"]["reserva_con_positivos_suficientes"])

    def test_metrica_indefinida_no_cuenta(self):
        d = automl.decidir_promocion(
            self.V1, self.v2(roc_auc=None), self.REGLA
        )
        self.assertFalse(d["promover"])


@unittest.skipUnless(HAY_DEPENDENCIAS, "Faltan xgboost, scikit-learn u optuna.")
class TestEjecutarAutoml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = generar_features(panel_aleatorio())
        cls.directorio = tempfile.TemporaryDirectory()
        cls.metadata = automl.ejecutar_automl(
            cls.datos,
            3,
            n_trials=3,
            guardar=True,
            directorio=Path(cls.directorio.name),
        )

    @classmethod
    def tearDownClass(cls):
        cls.directorio.cleanup()

    def test_reserva_y_busqueda_no_se_solapan(self):
        a = self.metadata["automl"]
        self.assertFalse(
            set(a["origenes_busqueda"]) & set(a["origenes_reserva"])
        )
        self.assertLess(
            max(a["origenes_busqueda"]), min(a["origenes_reserva"])
        )

    def test_metadata_es_json_y_trae_trazabilidad(self):
        texto = json.dumps(self.metadata, allow_nan=False)
        self.assertIn("TASK-049", texto)
        self.assertEqual(self.metadata["version"], "v2")
        self.assertEqual(self.metadata["automl"]["n_trials"], 3)
        self.assertEqual(len(self.metadata["automl"]["trials"]), 3)
        self.assertFalse(self.metadata["es_definicion_de_brote"])
        self.assertEqual(
            self.metadata["promovido"], self.metadata["decision"]["promover"]
        )

    def test_hiperparametros_dentro_del_espacio(self):
        h = self.metadata["hiperparametros"]
        self.assertTrue(1 <= h["max_depth"] <= 4)
        self.assertTrue(50 <= h["n_estimators"] <= 300)
        self.assertTrue(0.01 <= h["learning_rate"] <= 0.2)
        self.assertEqual(h["objective"], "binary:logistic")

    def test_umbral_es_candidato(self):
        self.assertIn(
            self.metadata["umbral_probabilidad"], automl.UMBRALES_CANDIDATOS
        )

    def test_artefacto_v2_es_compatible_con_el_pipeline(self):
        """cargar_artefacto/predecir_probabilidad (y por tanto SHAP) lo leen."""
        artefacto = entrenamiento.cargar_artefacto(
            3, version="v2", directorio=Path(self.directorio.name)
        )
        self.assertEqual(artefacto.features, list(self.datos.features.columns))
        proba = entrenamiento.predecir_probabilidad(
            artefacto, self.datos.features.head(5)
        )
        self.assertEqual(len(proba), 5)
        self.assertTrue(((proba >= 0) & (proba <= 1)).all())

    def test_es_reproducible_con_la_misma_semilla(self):
        otra = automl.ejecutar_automl(self.datos, 3, n_trials=3)
        self.assertEqual(
            otra["hiperparametros"], self.metadata["hiperparametros"]
        )
        self.assertEqual(
            otra["umbral_probabilidad"], self.metadata["umbral_probabilidad"]
        )


if __name__ == "__main__":
    unittest.main()
