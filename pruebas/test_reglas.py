"""Pruebas automaticas del nucleo (no necesitan camara, microfono ni YOLO).

Ejecutar desde la raiz del proyecto:
    python -m unittest pruebas.test_reglas -v

Sirven para que, al cambiar cualquier cosa del motor, se vea al instante si se rompio una regla.
"""
import os
import tempfile
import unittest

from minisoc.anotaciones import Anotaciones
from minisoc.barrido import POR_DEFECTO, BarridoParametros, EscenarioGrabado
from minisoc.detector_audio import DetectorAudioSimulado
from minisoc.detector_visual import DetectorVisualSimulado
from minisoc.evento import Alerta, Evento, Severidad
from minisoc.fusion import MotorCorrelacion
from minisoc.metricas import Metricas
from minisoc.nucleo import MiniSOC
from minisoc.registro import Registro
from minisoc.respuesta import Respuesta
from minisoc.simulacion import Escenario


def persona(t, n=1):
    return Evento(t, "camara", "persona", 0.9, {"n_personas": n})


def sonido(t):
    return Evento(t, "microfono", "sonido_anomalo", 0.8)


def correr(motor, eventos, hasta, paso=0.5):
    """Alimenta el motor como lo hace MiniSOC: un paso cada 0,5 s. Devuelve [(t, severidad, regla)]."""
    por_paso = {}
    for e in eventos:
        por_paso.setdefault(round(e.t / paso), []).append(e)
    salida, i = [], 0
    while i * paso <= hasta:
        for a in motor.procesar(por_paso.get(i, []), i * paso):
            salida.append((a.t, a.severidad, a.regla))
        i += 1
    return salida


class PruebasReglas(unittest.TestCase):
    def test_r4_una_persona_es_baja(self):
        r = correr(MotorCorrelacion(), [persona(1.0)], 3)
        self.assertEqual([(s, g) for _, s, g in r], [(Severidad.BAJA, "R4")])

    def test_r2_dos_personas_es_media(self):
        r = correr(MotorCorrelacion(), [persona(1.0, 2)], 3)
        self.assertEqual([(s, g) for _, s, g in r], [(Severidad.MEDIA, "R2")])

    def test_r3_sonido_persistente_sin_persona_es_media(self):
        r = correr(MotorCorrelacion(), [sonido(1.0), sonido(1.5)], 4)
        self.assertEqual([(s, g) for _, s, g in r], [(Severidad.MEDIA, "R3")])

    def test_r1_persona_mas_sonido_es_alta(self):
        r = correr(MotorCorrelacion(), [persona(1.0), persona(1.5), sonido(2.0), sonido(2.5)], 5)
        self.assertEqual([(s, g) for _, s, g in r], [(Severidad.BAJA, "R4"), (Severidad.ALTA, "R1")])

    def test_sonido_aislado_no_alerta(self):
        """Un pico de una sola muestra es ruido: el filtro de persistencia lo ignora."""
        self.assertEqual(correr(MotorCorrelacion(), [sonido(5.0)], 10), [])

    def test_sin_filtro_el_sonido_aislado_si_alerta(self):
        r = correr(MotorCorrelacion(min_persistencia=1), [sonido(5.0)], 10)
        self.assertEqual([(s, g) for _, s, g in r], [(Severidad.MEDIA, "R3")])

    def test_dos_sonidos_muy_separados_no_cuentan_como_persistentes(self):
        self.assertEqual(correr(MotorCorrelacion(), [sonido(1.0), sonido(4.0)], 10), [])

    def test_no_repite_alerta_mientras_el_nivel_no_sube(self):
        eventos = [persona(t) for t in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0)]
        self.assertEqual(len(correr(MotorCorrelacion(), eventos, 6)), 1)

    def test_enfriamiento_evita_repetir_la_misma_severidad(self):
        """La persona sale y vuelve a los 3 s: es la misma severidad BAJA dentro de los 5 s de enfriamiento."""
        r = correr(MotorCorrelacion(), [persona(0.0), persona(3.0)], 4.5)
        self.assertEqual(len(r), 1)

    def test_pasado_el_enfriamiento_si_vuelve_a_alertar(self):
        r = correr(MotorCorrelacion(), [persona(0.0), persona(6.0)], 8)
        self.assertEqual(len(r), 2)

    def test_la_presencia_caduca_tras_la_ventana_de_persona(self):
        """Una persona vista hace mas de 2 s ya no cuenta, asi que el sonido solo da R3 (no R1)."""
        r = correr(MotorCorrelacion(), [persona(0.0), sonido(5.0), sonido(5.5)], 8)
        self.assertIn(("R3"), [g for _, _, g in r])
        self.assertNotIn("R1", [g for _, _, g in r])


class PruebasRespuesta(unittest.TestCase):
    def test_playbooks_por_severidad(self):
        r = Respuesta()
        self.assertEqual(r.ejecutar(Alerta(0, Severidad.BAJA, "R4", "x")), ["registrar"])
        self.assertEqual(r.ejecutar(Alerta(0, Severidad.MEDIA, "R3", "x")), ["registrar", "notificar"])
        self.assertEqual(r.ejecutar(Alerta(0, Severidad.ALTA, "R1", "x")),
                         ["registrar", "notificar", "alarma_sonora", "guardar_captura"])

    def test_info_no_ejecuta_acciones(self):
        self.assertEqual(Respuesta().ejecutar(Alerta(0, Severidad.INFO, "-", "x")), [])


class PruebasMetricas(unittest.TestCase):
    INCIDENTES = [(10.0, 20.0, "ALTA")]

    def test_detecta_y_calcula_mttd(self):
        r = Metricas(self.INCIDENTES).evaluar([Alerta(12.0, Severidad.ALTA, "R1", "x")])
        self.assertEqual((r["detectados"], r["falsas_alarmas"], r["mttd_s"]), (1, 0, 2.0))

    def test_alerta_de_menor_severidad_no_detecta_incidente_alta(self):
        r = Metricas(self.INCIDENTES).evaluar([Alerta(12.0, Severidad.MEDIA, "R3", "x")])
        self.assertEqual(r["detectados"], 0)

    def test_alerta_fuera_del_incidente_es_falsa_alarma(self):
        r = Metricas(self.INCIDENTES).evaluar([Alerta(40.0, Severidad.MEDIA, "R3", "x")])
        self.assertEqual(r["falsas_alarmas"], 1)

    def test_baja_nunca_cuenta_como_falsa_alarma(self):
        r = Metricas([]).evaluar([Alerta(5.0, Severidad.BAJA, "R4", "x")])
        self.assertEqual(r["falsas_alarmas"], 0)

    def test_sin_incidentes_recall_y_mttd_no_aplican(self):
        r = Metricas([]).evaluar([])
        self.assertIsNone(r["recall"])
        self.assertIsNone(r["mttd_s"])

    def test_tolerancia_al_final_del_incidente(self):
        r = Metricas(self.INCIDENTES, tolerancia=2.0).evaluar([Alerta(21.5, Severidad.ALTA, "R1", "x")])
        self.assertEqual(r["detectados"], 1)


class PruebasAnotaciones(unittest.TestCase):
    def _cargar(self, texto):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "a.json")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto)
            return Anotaciones.cargar(ruta)

    def test_carga_valida(self):
        a = self._cargar('{"duracion": 60, "incidentes": [{"inicio": 5, "fin": 9, "severidad": "alta"}]}')
        self.assertEqual(a.incidentes, [(5.0, 9.0, "ALTA")])

    def test_fin_debe_ser_mayor_que_inicio(self):
        with self.assertRaises(ValueError):
            self._cargar('{"incidentes": [{"inicio": 9, "fin": 5, "severidad": "ALTA"}]}')

    def test_severidad_baja_no_es_valida_como_incidente(self):
        with self.assertRaises(ValueError):
            self._cargar('{"incidentes": [{"inicio": 1, "fin": 5, "severidad": "BAJA"}]}')


class PruebasIntegracion(unittest.TestCase):
    """Guarda de regresion: el escenario simulado debe seguir dando el resultado conocido."""

    @classmethod
    def setUpClass(cls):
        cls.esc = Escenario(80)
        cls.soc = MiniSOC([DetectorVisualSimulado(cls.esc), DetectorAudioSimulado(cls.esc)],
                          MotorCorrelacion(), Respuesta(), Registro())
        cls.soc.ejecutar(cls.esc.duracion)

    def test_simulado_detecta_los_3_incidentes_sin_falsas_alarmas(self):
        r = Metricas(self.esc.incidentes).evaluar(self.soc.alertas)
        self.assertEqual((r["detectados"], r["incidentes_total"], r["falsas_alarmas"]), (3, 3, 0))

    def test_barrido_con_parametros_por_defecto_reproduce_la_corrida_real(self):
        """Si el barrido re-ejecuta el motor bien, con los valores por defecto debe dar lo mismo que el sistema."""
        esc = EscenarioGrabado("sim", self.soc.eventos, self.esc.incidentes, self.esc.duracion)
        r = BarridoParametros([esc], simulado=True).evaluar(POR_DEFECTO)
        real = Metricas(self.esc.incidentes).evaluar(self.soc.alertas)
        self.assertEqual((r["detectados"], r["falsas_alarmas"]), (real["detectados"], real["falsas_alarmas"]))
        self.assertAlmostEqual(r["mttd_s"], real["mttd_s"])


if __name__ == "__main__":
    unittest.main()
