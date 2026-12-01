"""Ambientes pelas paredes, como o Room do Revit (core.ambientes_paredes)."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import ambientes_paredes as r

# duas salas lado a lado, dentro de paredes de 150 mm (eixos em 0, 3000 e 5000)
SALA = {"pontos": [(75, 75), (2925, 75), (2925, 2925), (75, 2925)], "furos": [], "area": 8.1225}
QUARTO = {"pontos": [(3075, 75), (4925, 75), (4925, 2925), (3075, 2925)], "furos": [], "area": 5.2725}
PILAR = [(1400, 1400), (1600, 1400), (1600, 1600), (1400, 1600)]


class TestRegiaoNoPonto(unittest.TestCase):
    def test_acha_a_regiao_sob_o_cursor(self):
        regioes = [SALA, QUARTO]
        self.assertEqual(r.regiao_no_ponto(regioes, (1000, 1000)), 0)
        self.assertEqual(r.regiao_no_ponto(regioes, (4000, 1000)), 1)
        self.assertIsNone(r.regiao_no_ponto(regioes, (3000, 1000)))  # em cima da parede
        self.assertIsNone(r.regiao_no_ponto(regioes, (-500, 1000)))  # fora do edifício

    def test_furo_do_pilar_nao_e_do_ambiente(self):
        com_pilar = dict(SALA, furos=[PILAR], area=None)
        self.assertIsNone(r.regiao_no_ponto([com_pilar], (1500, 1500)))
        self.assertEqual(r.regiao_no_ponto([com_pilar], (1000, 1000)), 0)
        self.assertAlmostEqual(r.area_da_regiao(com_pilar), 8.1225 - 0.04)

    def test_a_menor_quando_uma_esta_dentro_da_outra(self):
        grande = {"pontos": [(0, 0), (10000, 0), (10000, 10000), (0, 10000)], "furos": [], "area": 100.0}
        self.assertEqual(r.regiao_no_ponto([grande, SALA], (1000, 1000)), 1)

    def test_ponto_interno_foge_do_pilar(self):
        centro = r.ponto_interno(SALA["pontos"])  # sem furo: o centro
        self.assertAlmostEqual(centro[0], 1500.0)
        pilar_no_centro = [(1350, 1350), (1650, 1350), (1650, 1650), (1350, 1650)]
        x, y = r.ponto_interno(SALA["pontos"], [pilar_no_centro])
        self.assertTrue(r.contem(dict(SALA, furos=[pilar_no_centro]), (x, y)))
        self.assertGreaterEqual(r._folga((x, y), [pilar_no_centro]), r.FOLGA_DO_FURO_MM)
        # o ambiente com um pilar no centro continua achado na região dele
        self.assertEqual(r.regiao_do_ambiente([dict(SALA, furos=[pilar_no_centro]), QUARTO], SALA["pontos"]), 0)

    def test_regiao_de_um_ambiente_existente(self):
        self.assertEqual(r.regiao_do_ambiente([SALA, QUARTO], QUARTO["pontos"]), 1)


class TestFiltrar(unittest.TestCase):
    def test_tira_as_frestas_entre_paredes(self):
        fresta = {"pontos": [(0, 0), (3000, 0), (3000, 50), (0, 50)], "furos": [], "area": 0.15}
        self.assertEqual(r.filtrar([SALA, fresta, QUARTO]), [SALA, QUARTO])
        self.assertEqual(r.filtrar([fresta], area_minima=0.1), [fresta])


class TestNomes(unittest.TestCase):
    def test_proximo_nome_sem_repetir(self):
        self.assertEqual(r.proximo_nome("Dormitório", ["Sala"]), "Dormitório")
        self.assertEqual(r.proximo_nome("Dormitório", ["Dormitório", "Dormitório 2"]), "Dormitório 3")
        self.assertEqual(r.proximo_nome("", []), r.NOME_PADRAO)
        self.assertEqual(r.numerar(["Ambiente"] * 3, ["Ambiente"]), ["Ambiente 2", "Ambiente 3", "Ambiente 4"])

    def test_nomes_sugeridos_dao_tipos_da_norma(self):
        from freecad.Circuits.core import ambientes
        tipos = {n: ambientes.tipo_pelo_nome(n) for n in r.NOMES_SUGERIDOS}
        self.assertEqual((tipos["Suíte"], tipos["Lavabo"], tipos["Área de serviço"]),
                         ("Dormitório", "Banheiro", "Área de serviço"))

    def test_etiqueta_com_nome_e_area(self):
        self.assertEqual(r.etiqueta("Sala", 8.1225), ["Sala", "8,12 m²"])

    def test_aviso_quando_dois_ambientes_ficam_na_mesma_regiao(self):
        texto = r.aviso_varios(["Sala", "Cozinha"])
        self.assertIn("Sala, Cozinha", texto)
        self.assertIn("Separador de ambiente", texto)

    def test_resumo(self):
        self.assertIn("2 região(ões)", r.resumo([SALA, QUARTO], [0]))
        self.assertIn("1 livre", r.resumo([SALA, QUARTO], [0]))
        self.assertIn("Nenhuma", r.resumo([], []))


if __name__ == "__main__":
    unittest.main()
