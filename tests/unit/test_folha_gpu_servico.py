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
    vezes = cenas = 0

    def __init__(self, cena=None):
        self._cena = cena or {}

    def cena(self, folha):
        Regua.cenas += 1
        return self._cena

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


def ler(*vistas, versao=("1", "1"), cena=None):
    leitor = servico.Leitor(folha(*vistas), Regua(cena), versao)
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

    COTA = ('<svg xmlns="http://www.w3.org/2000/svg"><path d="M 900 -2000 L 1100 -2000" stroke="#000" fill="none" '
            'stroke-width="3.5"/><text x="950" y="-2010" font-size="50">45</text></svg>')

    def test_cota_vem_da_cena_do_techdraw(self):
        cota = vista("DrawViewDimension", "Cota", 5, 5, ViewObject=Obj(Visibility=True))
        leitor = ler(cota, cena={"Cota": [{"svg": self.COTA, "recorte": None, "arestas": False, "solta": False}]})
        linha, texto = formas(leitor, "Cota")
        # a cena usa décimos de milímetro, com o Y para baixo a partir do canto de baixo da folha
        self.assertTrue(np.allclose(linha["linhas"][0][0], [(90, 200), (110, 200)]))
        self.assertAlmostEqual(linha["largura"], 0.35)
        self.assertEqual(texto["texto"], "45")
        self.assertEqual(leitor.nao_mostradas, [])

    def test_projecao_pela_cena_com_a_hachura_cortada_na_face(self):
        aresta = Obj(discretize=lambda **k: [Obj(x=-10, y=5), Obj(x=10, y=5)])
        face = [(950, -2100), (1000, -2100), (1000, -1900), (950, -1900), (950, -2100)]
        leitor = ler(vista("DrawViewPart", "P", 50, 60, getVisibleEdges=lambda: [aresta]),
                     cena={"P": [{"svg": self.COTA, "recorte": [face], "arestas": False, "solta": False}]})
        linha = formas(leitor, "P")[0]
        self.assertTrue(np.allclose(linha["linhas"][0][0], [(95, 200), (100, 200)]))
        self.assertFalse(leitor.pendentes)

    def test_cota_ainda_solta_vai_para_a_vista_cotada(self):
        peca = vista("DrawViewPart", "P", 30, 40)
        parte = {"svg": self.COTA, "recorte": None, "arestas": False, "solta": True}
        for dono in ({"References2D": [(peca, ("Edge0",))]}, {"SourceView": peca}):
            leitor = ler(vista("DrawViewDimension", "Cota", **dono), cena={"Cota": [parte]})
            self.assertTrue(np.allclose(formas(leitor, "Cota")[0]["linhas"][0][0], [(120, 240), (140, 240)]))

    def test_espessura_das_arestas_e_a_da_vista(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg"><path d="M 0 0 L 9 0" stroke="#000" fill="none" stroke-width="2"/>'
               '<path d="M 0 0 L 9 0" stroke="#000" fill="none" stroke-width="1" stroke-dasharray="4,2"/></svg>')
        peca = vista("DrawViewPart", "P", getVisibleEdges=lambda: [1])
        leitor = ler(peca, cena={"P": [{"svg": svg, "recorte": None, "arestas": True, "solta": False}]})
        cheia, oculta = formas(leitor, "P")
        self.assertAlmostEqual(cheia["largura"], 0.7)
        self.assertAlmostEqual(oculta["largura"], 0.35)
        self.assertTrue(np.allclose(oculta["traco"], (1.4, 0.7)))

    def test_traco_da_cota_com_a_pagina_nunca_aberta(self):
        svg = self.COTA.replace("3.5", "1").replace("<text", '<path d="M 0 0 L 9 0" stroke="#000" stroke-width="3.5"/><text')
        parte = {"svg": svg, "recorte": None, "arestas": False, "solta": False}
        leitor = ler(vista("DrawViewDimension", "Cota", ViewObject=Obj(Visibility=True, LineWidth=0.35)), cena={"Cota": [parte]})
        self.assertAlmostEqual(formas(leitor, "Cota")[0]["largura"], 0.35)

    def test_projecao_sem_a_cena_continua_pelas_arestas(self):
        aresta = Obj(discretize=lambda **k: [Obj(x=-10, y=5), Obj(x=10, y=5)])
        leitor = ler(vista("DrawViewPart", "P", 50, 60, getVisibleEdges=lambda: [aresta]), cena={"P": []})
        self.assertEqual(len(formas(leitor, "P")), 1)

    def test_cota_por_cima_da_vista_dela(self):
        peca = vista("DrawViewPart", "P", getVisibleEdges=lambda: [])
        parte = [{"svg": self.COTA, "recorte": None, "arestas": False, "solta": False}]
        leitor = ler(vista("DrawViewDimension", "Cota"), peca, cena={"P": parte, "Cota": parte})
        self.assertEqual(leitor.nomes, [None, "P", "Cota"])

    def test_cena_so_quando_precisa(self):
        Regua.cenas = 0
        ler(vista("DrawViewSymbol", "V", Symbol=SVG))
        self.assertEqual(Regua.cenas, 0)
        ler(vista("DrawViewDimension", "Cota"))
        self.assertEqual(Regua.cenas, 1)

    def test_o_que_a_janela_acompanha(self):
        peca = vista("DrawViewPart", "P")
        pagina = folha(peca, vista("DrawViewDimension", "Cota"))
        hachura = Obj(TypeId="TechDraw::DrawHatch", Name="H", Source=(peca, ["Face0"]))
        outra = Obj(TypeId="TechDraw::DrawGeomHatch", Name="G", Source=(vista("DrawViewPart", "Q"), ["Face0"]))
        self.assertTrue(servico.acompanha(pagina, hachura, "HatchPattern"))
        self.assertFalse(servico.acompanha(pagina, outra, "ScalePattern"))
        self.assertTrue(servico.acompanha(pagina, pagina.Views[1], "FormatSpec"))
        self.assertFalse(servico.acompanha(pagina, vista("DrawViewPart", "Z"), "X"))
        self.assertTrue(servico.acompanha(pagina, pagina.Template, "EditableTexts"))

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
