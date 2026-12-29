"""Interruptor e tomadas na mesma caixa: desenho, módulos, posição em comum, contagem e fiação; e a cigarra."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import bim, quantitativos, simbolos, tracado
from freecad.Circuits.core import caixa_combinada as c

FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Sketcher", "Spreadsheet")
RECARREGAR = ("freecad.Circuits.objects.ponto", "freecad.Circuits.objects.switch")


class TestDesenho(unittest.TestCase):
    def test_um_a_frente_do_outro_na_mesma_linha(self):
        interruptor = simbolos.geometria_interruptor("Simples", fixacao="Linha", raio=80, linha=40)
        for quantidade in (1, 2, 3):
            tomadas = c.geometria_tomadas("tomada_baixa", 200.0, quantidade)
            fim = c.comprimento_das_tomadas(200.0, quantidade)
            self.assertAlmostEqual(simbolos.limites_de(tomadas)[2], fim)
            self.assertGreaterEqual(simbolos.limites_de(tomadas)[0], 0)  # nada dentro da parede
            na_frente = c.interruptor_na_frente(interruptor, fim)
            self.assertAlmostEqual(simbolos.limites_de(na_frente)[0], fim)  # a linha dele sai da ponta da tomada
            self.assertEqual(next(p for p in na_frente if p[0] == "circulo")[2], 0)
            hastes = sorted((p[1], p[3]) for p in tomadas if p[0] == "linha" and p[2] == p[4] == 0)
            self.assertEqual(len(hastes), quantidade)
            pontas = [c.comprimento_das_tomadas(200.0, n) for n in range(1, quantidade)]
            for ponta, (inicio, _fim) in zip(pontas, hastes[1:]):
                self.assertAlmostEqual(inicio, ponta)  # a haste não risca o triângulo de trás

    def test_uma_tomada_continua_igual(self):
        self.assertEqual(c.geometria_tomadas("tomada_alta", 200.0, 1), simbolos.geometria("tomada_alta", 200.0))

    def test_item_da_legenda(self):
        _chave, primitivas, texto = c.item_de_legenda(200.0)
        self.assertGreaterEqual(simbolos.limites_de(primitivas)[0], 0)
        self.assertIn("mesma caixa", texto)


class TestCaixa(unittest.TestCase):
    def test_modulos(self):
        self.assertEqual([c.caixa(1, 1), c.caixa(1, 2), c.caixa(2, 2), c.caixa(3, 3)], ["4x2", "4x2", "4x4", "4x4"])
        self.assertEqual([c.largura_da_caixa(2, 1), c.largura_da_caixa(3, 1)], [60.0, 100.0])
        self.assertIsNone(c.erro(3, 3))
        self.assertIn("6 módulos", c.erro(4, 3))

    def test_descricao(self):
        self.assertEqual(c.descricao("Simples", 1, 1), "Interruptor simples + 1 tomada")
        self.assertEqual(c.descricao("Paralelo", 2, 2), "Interruptor paralelo, 2 seções + 2 tomadas")


class TestCigarra(unittest.TestCase):
    def test_cigarra_e_um_ponto_comandado_por_botao(self):
        dados = simbolos.CATALOGO["cigarra"]
        self.assertEqual((dados["categoria"], dados["tipo_circuito"]), (simbolos.ENERGIA, simbolos.ILUM))
        self.assertNotEqual(simbolos.geometria("cigarra"), simbolos.geometria("campainha"))
        formas = simbolos.geometria("cigarra", 200)
        self.assertIn(("linha", 0, -100.0, 0, 100.0), formas)  # a base, na parede
        self.assertEqual({p[4:] for p in formas if p[0] == "arco"}, {(-90, 90)})  # virada para o ambiente
        self.assertEqual(simbolos.posicao_da_caixa("cigarra"), "parede")
        self.assertEqual(quantitativos.caixa_do_simbolo("cigarra"), "4x2")
        r = bim.classe("ponto", {"simbolo": "cigarra", "descricao": "Cigarra"})
        self.assertEqual(r["IfcType"], "Alarm")


class TestCampainha(unittest.TestCase):
    def test_apoiada_na_parede_virada_para_o_ambiente(self):
        formas = simbolos.geometria("campainha", 200)
        self.assertIn(("linha", 0, -100.0, 0, 100.0), formas)  # a base, na parede
        self.assertEqual([p[4:] for p in formas if p[0] == "arco"], [(-90, 90)])
        badalo = next(p for p in formas if p[0] == "circulo")
        self.assertGreaterEqual(badalo[1] - badalo[3], 90.0 - 1e-6)  # na frente da cúpula
        self.assertEqual(simbolos.posicao_da_caixa("campainha"), "parede")


class TestTextosDoSinal(unittest.TestCase):
    """O texto e a fiação da campainha, da cigarra e do botão ficam no ambiente, nas quatro paredes."""

    def test_nada_cai_na_parede_nem_em_cima_do_simbolo(self):
        largura_texto, altura_texto, t, h, fios = 700.0, 90.0, 200.0, 100.0, 3
        for simbolo in simbolos.SINAIS:
            meia, alcance = simbolos.SINAIS[simbolo]["meia_largura"] * t, simbolos.SINAIS[simbolo]["alcance"] * t
            for ux, uy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                (tx, ty, lado), (fx, fy) = simbolos.textos_do_sinal(simbolo, ux, uy, t, h, fios)
                x0 = tx if lado == "Left" else tx - largura_texto
                texto = (x0, ty, x0 + largura_texto, ty + altura_texto)
                fiacao = (fx, fy - h / 2, fx + h / 2 * (fios + 1), fy + h / 2)
                cantos = [(ux * a - uy * b, uy * a + ux * b) for a in (0, alcance) for b in (-meia, meia)]
                desenho = (min(c[0] for c in cantos), min(c[1] for c in cantos),
                           max(c[0] for c in cantos), max(c[1] for c in cantos))
                with self.subTest(simbolo=simbolo, direcao=(ux, uy)):
                    for c in (texto, fiacao):  # todos os cantos na frente da parede
                        self.assertTrue(all(x * ux + y * uy > 0 for x in (c[0], c[2]) for y in (c[1], c[3])), c)
                    for a, b in ((texto, fiacao), (texto, desenho), (fiacao, desenho)):
                        separados = a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]
                        self.assertTrue(separados, (a, b))

    def test_outros_simbolos_seguem_a_regra_de_antes(self):
        self.assertIsNone(simbolos.textos_do_sinal("tomada_baixa", 1, 0, 200, 100, 3))


class TestBotaoDaCampainha(unittest.TestCase):
    def test_linha_de_fixacao_como_a_dos_interruptores(self):
        formas = simbolos.geometria("botao_campainha", 200)
        self.assertIn(("linha", 0, 0, 40.0, 0), formas)  # a mesma linha do interruptor padrão
        self.assertGreaterEqual(simbolos.limites_de(formas)[0], 0)
        self.assertEqual(simbolos.posicao_da_caixa("botao_campainha"), "parede")


class TestFiacaoAutomatica(unittest.TestCase):
    def test_um_eletroduto_so_para_a_caixa(self):
        def caixa(id_, x, y, tipo, altura, tipo_circuito="TUG", **k):
            return dict({"id": id_, "x": x, "y": y, "tipo": tipo, "altura": altura, "tipo_circuito": tipo_circuito,
                         "comando": "", "quadro": ""}, **k)
        caixas = [caixa("QD", 0, 0, "quadro", 1500, refs={"QD"}), caixa("L", 3000, 3000, "ponto", 2700, "ILUM", comando="a"),
                  caixa("S", 1000, 0, "interruptor", 1200, comando="a"), caixa("T", 1000, 0, "ponto", 1200, na_caixa="S")]
        trechos = tracado.tracar(caixas)["trechos"]
        self.assertEqual({(t["de"], t["ate"]) for t in trechos}, {("QD", "L"), ("L", "S")})


def lugar(x, y=0.0, z=0.0, giro=0.0):
    return types.SimpleNamespace(Base=types.SimpleNamespace(x=x, y=y, z=z), Rotation=types.SimpleNamespace(Q=(0, 0, giro, 1)))


class TestObjetos(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {nome: mock.MagicMock(name=nome) for nome in FREECAD})
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.ponto, self.switch = (importlib.import_module(nome) for nome in RECARREGAR)
        self.caixa = types.SimpleNamespace(Name="S", Placement=lugar(1), Altura3D=1100.0, CotaPiso=3000.0, purgeTouched=lambda: None,
                                           Proxy=types.SimpleNamespace(Type="Switch", execute=lambda obj: None))
        self.tomada = types.SimpleNamespace(Name="T", NaCaixaDe=self.caixa, QtdTomadas=2, Placement=lugar(1), PosicaoCaixa=lugar(1),
                                            Altura3D=300.0, CotaPiso=0.0, Proxy=types.SimpleNamespace(Type="Ponto"))
        self.caixa.InList = [self.tomada, self.tomada]

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_a_tomada_segue_a_caixa(self):
        self.caixa.Placement = lugar(5, 6, 3000)
        self.ponto.acompanhar_caixa(self.tomada)
        self.assertEqual((self.tomada.Placement.Base.x, self.tomada.Altura3D, self.tomada.CotaPiso), (5, 1100.0, 3000.0))
        self.assertEqual(self.tomada.PosicaoCaixa.Base.x, 5)

    def test_mover_so_a_tomada_leva_a_caixa(self):
        def redesenhar(obj):  # fora do recálculo, gravar a forma põe o objeto na origem
            obj.Placement = lugar(0)
        self.caixa.Proxy.execute = redesenhar
        self.tomada.Placement = lugar(9)
        self.ponto.acompanhar_caixa(self.tomada)
        self.assertEqual((self.caixa.Placement.Base.x, self.tomada.Placement.Base.x, self.tomada.PosicaoCaixa.Base.x), (9, 9, 9))

    def test_tomadas_da_caixa_e_principais(self):
        self.assertEqual(c.tomadas_da_caixa(self.caixa), [self.tomada])
        self.assertEqual(c.quantas_tomadas(self.caixa), 2)
        solta = types.SimpleNamespace(Name="X", Proxy=types.SimpleNamespace(Type="Ponto"))
        self.assertEqual(c.principais([self.tomada, solta, self.caixa]), [self.caixa, solta])
        self.assertIsNone(c.caixa_de(mock.MagicMock()))


if __name__ == "__main__":
    unittest.main()
