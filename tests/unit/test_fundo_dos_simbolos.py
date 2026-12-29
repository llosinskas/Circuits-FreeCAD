"""Fundo branco dos símbolos, que encobre a linha do eletroduto (core/simbolos.fundos)."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import caixa_combinada, simbolos


def limites(fundo):
    if fundo[0] == "circulo":
        return simbolos.limites_de([fundo])
    xs, ys = zip(*fundo[1])
    return min(xs), min(ys), max(xs), max(ys)


class TestFundos(unittest.TestCase):
    def test_tomada_so_o_triangulo(self):
        for simbolo in ("tomada_baixa", "tomada_media", "tomada_alta"):
            fundos = simbolos.fundos(simbolos.geometria(simbolo, 200))
            self.assertEqual([(f[0], len(f[1])) for f in fundos], [("poligono", 3)], simbolo)

    def test_retangulos_e_circulos(self):
        self.assertEqual(simbolos.fundos(simbolos.geometria("chuveiro", 200)), [("circulo", 0, 0, 100.0)])
        quadro = simbolos.fundos(simbolos.geometria("quadro_medicao", 200))  # o medidor fica dentro
        self.assertEqual([limites(f) for f in quadro], [(-90.0, -60.0, 90.0, 60.0)])

    def test_meia_lua_da_cigarra(self):
        fundos = simbolos.fundos(simbolos.geometria("cigarra", 200))
        self.assertEqual(len(fundos), 1)
        x0, y0, x1, y1 = limites(fundos[0])
        self.assertAlmostEqual(x0, 0.0)
        self.assertAlmostEqual(x1, 90.0)

    def test_linha_que_prende_a_parede_fica_sem_fundo(self):
        fundos = simbolos.fundos(simbolos.geometria("botao_campainha", 200))
        self.assertEqual([round(limites(f)[0], 6) for f in fundos], [40.0])
        interruptor = simbolos.fundos(simbolos.geometria_interruptor("Paralelo", 200, 2, "Linha"))
        self.assertEqual([f[0] for f in interruptor], ["circulo"])

    def test_so_os_desenhos_abertos_ficam_sem_fundo(self):
        sem = {s for s in simbolos.CATALOGO if not simbolos.fundos(simbolos.geometria(s))}
        self.assertEqual(sem, {"haste_aterramento", "suporte_cabo"})

    def test_tomadas_da_mesma_caixa(self):
        self.assertEqual(len(simbolos.fundos(caixa_combinada.geometria_tomadas("tomada_media", 200, 3))), 3)


if __name__ == "__main__":
    unittest.main()
