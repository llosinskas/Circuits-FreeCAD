"""Folha GPU (protótipo): leitura das vistas do TechDraw (services/folha_gpu.py) sem o FreeCAD."""
import tempfile
import unittest
from types import SimpleNamespace as Obj

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.services import folha_gpu as servico

SVG = '<svg xmlns="http://www.w3.org/2000/svg"><g transform="scale(10)"><path d="M 0 0 L 100 0 L 100 50" stroke="#000" fill="none" stroke-width="1"/></g></svg>'
MODELO = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:freecad="http://x" width="420mm" height="297mm" '
          'viewBox="0 0 420 297"><text freecad:editable="Obra" x="1" y="2"><tspan> </tspan></text></svg>')
ARQUIVO = tempfile.NamedTemporaryFile("w", suffix=".svg", encoding="utf-8")
ARQUIVO.write(MODELO)
ARQUIVO.flush()


class Regua:
    vezes = 0

    def svg(self, texto):
        Regua.vezes += 1
        return 0.0, 0.0, 1000.0, 500.0, 1.0

    def letra(self, fonte):
        return 0.8, 0.2, 1.0, 0.7

    def largura(self, fonte, texto):
        return 0.5 * len(texto)

    def imagem(self, dados):
        return np.zeros((1, 1, 4), "u1")


def vista(tipo, nome, x=0.0, y=0.0, **extra):
    dados = dict(TypeId=f"TechDraw::{tipo}", Name=nome, Label=nome, X=x, Y=y, Scale=1.0, Rotation=0.0,
                 ViewObject=Obj(Visibility=True, LineWidth=0.7))
    return Obj(**{**dados, **extra})


def folha(*vistas):
    return Obj(Name="Page", Label="Folha 01", Views=list(vistas),
               Template=Obj(Name="T", TypeId="TechDraw::DrawSVGTemplate", Width=420.0, Height=297.0,
                            EditableTexts={"Obra": "Casa"}, PageResult=ARQUIVO.name))


def ler(*vistas, versao=("1", "1")):
    leitor = servico.Leitor(folha(*vistas), Regua(), versao)
    leitor.ler()
    return leitor


def formas(leitor, nome):
    return dict(leitor.itens)[leitor.nomes.index(nome)]


class TestLeitor(unittest.TestCase):
    def test_simbolo_centrado_na_escala(self):
        leitor = ler(vista("DrawViewSymbol", "V", 200, 100, Symbol=SVG, Scale=0.5))
        linha, = formas(leitor, "V")
        # 1000 unidades de 0,1 mm em 1:2 são 50 mm
        self.assertTrue(np.allclose(linha["linhas"][0][0], [(175, 112.5), (225, 112.5), (225, 87.5)]))
        self.assertAlmostEqual(linha["largura"], 0.5)
        self.assertTrue(np.allclose(leitor.caixas[1], (175, 87.5, 225, 112.5)))

    def test_unidade_do_simbolo_no_freecad_1_0_e_da_planilha(self):
        for tipo, versao in (("DrawViewSymbol", ("1", "0")), ("DrawViewSpreadsheet", ("1", "1"))):
            leitor = ler(vista(tipo, "V", Symbol=SVG), versao=versao)
            x0, _, x1, _ = leitor.caixas[1]
            self.assertAlmostEqual(x1 - x0, 1000 * 25.4 / 96)

    def test_carimbo_com_os_textos_da_folha(self):
        leitor = ler()
        self.assertEqual(leitor.tamanho, (420, 297))
        self.assertEqual([f["texto"] for f in leitor.itens[0][1]], ["Casa"])

    def test_titulo(self):
        leitor = ler(vista("DrawViewAnnotation", "T", 100, 50, Text=["PLANTA", "ESCALA 1:50"], TextSize=3.5, Font="osifont",
                           LineSpace=100, TextStyle="Bold", TextColor=(1.0, 0.0, 0.0, 0.0)))
        um, dois = formas(leitor, "T")
        self.assertEqual((um["texto"], um["ancora"], um["fonte"], um["cor"]),
                         ("PLANTA", "start", "osifont|negrito", (1, 0, 0, 1)))
        # o TextSize é a altura das maiúsculas; o bloco fica no centro, com as linhas à esquerda
        self.assertAlmostEqual(um["altura"], 5.0)
        self.assertAlmostEqual(um["matriz"][4], 100 - 0.5 * 11 * 5 / 2)
        self.assertEqual(um["matriz"][4], dois["matriz"][4])
        self.assertAlmostEqual(leitor.caixas[1][2] - leitor.caixas[1][0], 0.5 * 11 * 5)
        self.assertGreater(um["matriz"][5], 50)
        self.assertLess(dois["matriz"][5], 50)

    def test_detalhe_recortado_e_so_uma_vez(self):
        dentro = vista("DrawViewSymbol", "D", 10, 0, Symbol=SVG)
        clip = vista("DrawViewClip", "C", 100, 100, Width=40.0, Height=20.0, ShowFrame=True, Views=[dentro])
        leitor = ler(clip, dentro)
        self.assertEqual([n for n in leitor.nomes if n], ["C"])
        moldura = formas(leitor, "C")[-1]
        self.assertEqual(len(moldura["linhas"][0][0]), 5)
        for forma in formas(leitor, "C"):
            for pontos, _ in forma["linhas"]:
                self.assertTrue(all(80 <= x <= 120 and 90 <= y <= 110 for x, y in pontos))

    def test_vista_escondida(self):
        leitor = ler(vista("DrawViewSymbol", "V", Symbol=SVG, ViewObject=Obj(Visibility=False)))
        self.assertEqual(leitor.caixas, {})

    def test_vista_do_techdraw_pelas_arestas(self):
        aresta = Obj(discretize=lambda **k: [Obj(x=-10, y=5), Obj(x=10, y=5)])
        leitor = ler(vista("DrawViewPart", "P", 50, 60, getVisibleEdges=lambda: [aresta]))
        linha, = formas(leitor, "P")
        self.assertEqual(linha["linhas"][0][0], [(40, 55), (60, 55)])  # o TechDraw dá o Y para baixo
        self.assertEqual(linha["largura"], 0.7)
        vazia = ler(vista("DrawViewPart", "P", getVisibleEdges=lambda: []))
        self.assertTrue(vazia.pendentes)

    def test_o_que_nao_e_mostrado(self):
        leitor = ler(vista("DrawViewDimension", "Cota"))
        self.assertEqual(leitor.nao_mostradas, ["Cota"])

    def test_le_de_novo_so_o_que_mudou(self):
        a, b = vista("DrawViewSymbol", "A", Symbol=SVG), vista("DrawViewSymbol", "B", Symbol=SVG)
        leitor = ler(a, b)
        Regua.vezes = 0
        b.X = 30.0
        leitor.ler()
        self.assertEqual(Regua.vezes, 1)
        self.assertAlmostEqual((leitor.caixas[2][0] + leitor.caixas[2][2]) / 2, 30)

    def test_a_vista_com_defeito_nao_derruba_a_folha(self):
        leitor = ler(vista("DrawViewSymbol", "V", Symbol=SVG, Scale="x"), vista("DrawViewSymbol", "B", Symbol=SVG))
        self.assertEqual(leitor.nao_mostradas, ["V"])
        self.assertIn("B", leitor.nomes)


class TestAjudantes(unittest.TestCase):
    def test_pagina_da_selecao(self):
        v = vista("DrawViewSymbol", "V")
        a, b = folha(), folha(v)
        for p in (a, b):
            p.TypeId = "TechDraw::DrawPage"
        doc = Obj(Objects=[a, v, b])
        self.assertIs(servico.folha_da_selecao(doc, [v]), b)
        self.assertIs(servico.folha_da_selecao(doc, [b]), b)
        self.assertIs(servico.folha_da_selecao(doc, []), a)
        self.assertIsNone(servico.folha_da_selecao(Obj(Objects=[v]), []))

    def test_imagem_sobre_o_papel(self):
        pixels = np.array([[[0, 0, 0, 255], [0, 0, 0, 0], [0, 0, 0, 51]]], "u1")
        self.assertEqual(servico.sem_transparencia(pixels).tolist(),
                         [[[0, 0, 0, 255], [255, 255, 255, 0], [204, 204, 204, 255]]])

    def test_cada_texto_uma_vez(self):
        t = {"tipo": "texto", "fonte": "sans", "texto": "A"}
        self.assertEqual(servico.textos_usados([(0, [t, t]), (1, [{"tipo": "area"}, t])]), [{"fonte": "sans", "linhas": ["A"]}])


if __name__ == "__main__":
    unittest.main()
