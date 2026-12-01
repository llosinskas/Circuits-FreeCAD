"""Símbolos ABNT dos diagramas e marcas dos condutores (core.simbolos_diagrama)."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import simbolos_diagrama as sd


def comprimento(l):
    return math.hypot(l[2] - l[0], l[3] - l[1])


class TestContatos(unittest.TestCase):
    def test_disjuntor_e_contato_aberto_com_x_no_fixo(self):
        f = sd.disjuntor(0.0, 0.0, 100.0)
        movel, cruz1, cruz2 = f["linhas"]
        self.assertEqual(movel[:2], (0.0, 0.0))
        self.assertAlmostEqual(math.degrees(math.atan2(movel[3], movel[2])), sd.INCLINACAO_CONTATO)
        for linha in (cruz1, cruz2):  # o × centrado no contato fixo (100, 0)
            self.assertAlmostEqual((linha[0] + linha[2]) / 2, 100.0)
            self.assertAlmostEqual((linha[1] + linha[3]) / 2, 0.0)
        self.assertEqual(f["fim"], (100.0, 0.0))

    def test_qualificativos_das_funcoes(self):
        self.assertEqual(len(sd.contato(0, 0, 100, sd.INTERRUPTOR)["circulos"]), 1)  # o
        self.assertEqual(sd.contato(0, 0, 100, sd.INTERRUPTOR)["fim"][0], 100 + 2 * sd.QUALIFICATIVO * 100)
        self.assertEqual(len(sd.contato(0, 0, 100, sd.SECCIONADOR)["linhas"]), 2)  # traço
        self.assertEqual(len(sd.contato(0, 0, 100, sd.CONTATOR)["arcos"]), 1)  # meia-lua
        with self.assertRaises(ValueError):
            sd.contato(0, 0, 100, "fusivel")

    def test_contato_vertical_desce(self):
        f = sd.disjuntor(0.0, 0.0, 100.0, vertical=True)
        self.assertEqual(f["fim"], (0.0, -100.0))
        self.assertGreater(f["linhas"][0][2], 0)  # abre para o lado

    def test_dr_com_toroide_atravessado_e_ligacao_tracejada(self):
        f = sd.interruptor_dr(0.0, 0.0, 100.0, 80.0)
        tx, ty, r = f["toroide"]
        self.assertEqual(ty, 0.0)
        self.assertGreater(tx, 80.0)
        self.assertEqual(f["fim"], (tx + r, 0.0))
        tracos = [l for l in f["linhas"] if comprimento(l) <= 0.15 * 100 + 1e-6]
        self.assertGreater(len(tracos), 5)  # a ligação mecânica é tracejada
        self.assertIn((tx, ty, r), f["circulos"])
        vertical = sd.interruptor_dr(0.0, 0.0, 100.0, 80.0, vertical=True)
        self.assertLess(vertical["fim"][1], -80.0)


class TestOutros(unittest.TestCase):
    def test_terra_tres_tracos_decrescentes(self):
        linhas = sd.terra(0, 0, 100)["linhas"]
        self.assertEqual(len(linhas), 3)
        self.assertTrue(comprimento(linhas[0]) > comprimento(linhas[1]) > comprimento(linhas[2]))

    def test_dps_ate_a_terra_com_seta(self):
        f = sd.dps(0, 0, 100)
        self.assertEqual(f["linhas"][0], (0, 0, 0, -40.0))
        self.assertEqual(min(min(l[1], l[3]) for l in f["linhas"]), -200.0 - 30.0)  # termina no símbolo de terra

    def test_medidor_em_serie(self):
        f = sd.medidor(10, 0, 100)
        self.assertEqual((f["inicio"], f["fim"]), ((10, 0), (170.0, 0)))
        self.assertEqual(len(f["linhas"]), 4)


class TestCondutores(unittest.TestCase):
    def test_marcas_iguais_a_planta(self):
        f = sd.marcas_condutores(0.0, 0.0, ["T", "F", "N", "F"], 100.0)
        tracos = [l for l in f["linhas"] if abs(comprimento(l) - 100.0) < 1e-6]
        self.assertEqual([round((l[0] + l[2]) / 2, 6) for l in tracos], [0.0, 50.0, 100.0, 150.0])  # F F N T
        self.assertEqual(len(f["circulos"]), 1)  # o neutro (o terceiro)
        self.assertAlmostEqual(f["circulos"][0][0], 100.0 + 50.0 * math.cos(math.radians(60)) + 10.0 * math.cos(
            math.radians(60)))
        self.assertEqual(f["fim"], 150.0)
        self.assertEqual(sd.lista_do_circuito(2, False, True), ["F", "F", "T"])

    def test_legenda_tem_os_simbolos(self):
        itens = sd.itens_de_legenda(100)
        self.assertEqual(len({c for c, _, _ in itens}), 6)
        for _, primitivas, _ in itens:
            self.assertTrue(primitivas)
            self.assertTrue(all(p[0] in ("linha", "circulo", "arco") for p in primitivas))
        contator = next(p for c, p, _ in itens if c == "diagrama_contator")
        self.assertEqual([p[0] for p in contator].count("arco"), 1)


if __name__ == "__main__":
    unittest.main()
