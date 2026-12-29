"""Folhas no documento (services/folhas.py), com o FreeCAD e o TechDraw simulados."""
import importlib
import json
import os
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import folhas as regras

MODULOS_FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "TechDraw", "Spreadsheet", "Sketcher")
RECARREGAR = ("freecad.Circuits.services.folhas", "freecad.Circuits.services.pavimentos",
              "freecad.Circuits.services.parametros", "freecad.Circuits.services.eletrodutos_planta",
              "freecad.Circuits.services.identificacao", "freecad.Circuits.services.notas",
              "freecad.Circuits.services.legenda", "freecad.Circuits.services.eletrodutos",
              "freecad.Circuits.services.rede", "freecad.Circuits.services.bandejas",
              "freecad.Circuits.services.planilhas", "freecad.Circuits.services.alinhamento",
              "freecad.Circuits.services.tomadas", "freecad.Circuits.objects.ponto", "freecad.Circuits.objects.switch")


class ParametrosFalsos:
    """A planilha Parâmetros do projeto, só com os textos (``services.parametros``)."""

    def __init__(self):
        self.valores = {}
        self.folha = None

    def planilha(self, doc, criar=False):
        return self.folha

    def completar(self, doc):
        return None

    def textos(self, doc):
        return dict(self.valores)

    def gravar(self, doc, valores):
        self.valores.update(valores)
        return list(valores)


class Vetor:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class Objeto(types.SimpleNamespace):
    def addProperty(self, tipo, nome, grupo="", dica=""):
        setattr(self, nome, "")
        return self


class Documento:
    def __init__(self):
        self.Name, self.Objects, self.Label, self.removidos = "Doc", [], "Casa Silva", []
        self.CreatedBy = "Projetista"

    def getObject(self, nome):
        return next((o for o in self.Objects if o.Name == nome), None)

    def removeObject(self, nome):
        self.removidos.append(nome)
        self.Objects = [o for o in self.Objects if o.Name != nome]

    def addObject(self, tipo, nome):
        obj = Objeto(Name=f"{nome}{len(self.Objects)}", Label=nome, TypeId=tipo, InList=[], X=0.0, Y=0.0, Scale=1.0)
        if tipo == "TechDraw::DrawPage":
            obj.Views = []

            def add_view(vista, folha=obj):
                folha.Views.append(vista)
                vista.InList = [folha]

            obj.addView = add_view
            obj.removeView = obj.Views.remove
        if tipo == "TechDraw::DrawViewClip":
            obj.Views = []
            obj.addView = obj.Views.append
        if tipo == "TechDraw::DrawSVGTemplate":
            obj.EditableTexts = {chave: "" for chave in regras.campos_do_carimbo()}
        self.Objects.append(obj)
        return obj

    def recompute(self):
        pass


def grupo(nome, *filhos, **extra):
    return Objeto(Name=nome, Label=nome, TypeId="App::DocumentObjectGroup", Group=list(filhos), InList=[], **extra)


def desenho(nome, svg):
    obj = Objeto(Name=nome, Label=nome, TypeId="Part::FeaturePython", InList=[], svg=svg)
    obj.ViewObject = types.SimpleNamespace(Visibility=True)
    return obj


def planilha_falsa(nome, linhas):
    """Quatro colunas (330, 330, 70, 100 px) com o cabeçalho em negrito na linha 1 e ``linhas`` linhas."""
    obj = Objeto(Name=nome, Label=nome.replace("_", " "), TypeId="Spreadsheet::Sheet", InList=[], linhas=linhas)
    obj.getUsedCells = lambda: ["A1", f"D{obj.linhas}"]
    obj.getColumnWidth = lambda c: {"A": 330, "B": 330, "C": 70, "D": 100}[c]
    obj.getRowHeight = lambda n: 30
    obj.get = lambda c: 12.5 if c[0] == "D" and c != "D1" else f"texto {c}"
    obj.getStyle = lambda c: {"bold"} if c[1:] == "1" else None
    obj.getBackground = lambda c: (0.8, 0.9, 1.0, 1.0) if c[1:] == "1" else None
    obj.getAlignment = lambda c: None
    return obj


class TestFolhasServico(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        falsos = {nome: mock.MagicMock(name=nome) for nome in MODULOS_FREECAD}
        falsos["FreeCAD"].Vector = Vetor
        falsos["FreeCAD"].getUserAppDataDir.return_value = self.pasta.name
        falsos["Draft"].get_svg.side_effect = lambda obj, **_: obj.svg
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.s = importlib.import_module("freecad.Circuits.services.folhas")
        self.parametros = ParametrosFalsos()
        self.s.servico_parametros = self.parametros
        self.doc = Documento()
        # planta: tomada e eletroduto; a subpasta 3D não pode entrar
        self.tomada = desenho("T1", '<circle cx="1000" cy="-1000" r="100"/>')
        self.eletroduto = desenho("E1", '<path d="M 0,0 L 10000,-6000"/>')
        caixa_3d = desenho("T1_3D", '<path d="M -90000,0 L 0,0"/>')
        self.pav = grupo("Terreo", grupo("Tomadas", self.tomada, grupo("Tomadas3D", caixa_3d, pasta_3d="tomadas")),
                         grupo("Eletrodutos", self.eletroduto))
        self.doc.Objects += [self.pav, self.tomada, self.eletroduto, caixa_3d]

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()
        self.pasta.cleanup()

    def test_o_que_tem_fundo_e_desenhado_por_ultimo(self):
        """O SVG segue a ordem dos objetos: o eletroduto não pode passar por cima do texto da luz de teto."""
        def objeto(nome, **props):
            return types.SimpleNamespace(Name=nome, TypeId="Part::FeaturePython", **props)
        luz, tomada, eletroduto = objeto("L", Simbolo="arandela"), objeto("T", Simbolo="tomada_baixa"), objeto("E")
        with mock.patch.object(self.s, "_eh_3d_da_bancada", return_value=False), \
                mock.patch.object(self.s, "_eh_grupo", return_value=False), \
                mock.patch.object(self.s, "_visivel", return_value=True):
            self.assertEqual([o.Name for o in self.s.objetos_2d([luz, tomada, eletroduto])], ["E", "T", "L"])

    def test_textos_por_cima_dos_simbolos_e_linhas_por_baixo(self):
        def objeto(nome, **props):
            return types.SimpleNamespace(Name=nome, TypeId="Part::FeaturePython", **props)
        tipo = lambda t: types.SimpleNamespace(Type=t)  # noqa: E731
        lista = [objeto("Texto", Text=["C1"]), objeto("Fios", Condutores="F"), objeto("S", Proxy=tipo("Switch")),
                 objeto("TUG", tipo="tomada"), objeto("Antiga", Proxy=tipo("Outlet")), objeto("Linha", Proxy=tipo("Wire"))]
        with mock.patch.object(self.s, "_eh_3d_da_bancada", return_value=False), \
                mock.patch.object(self.s, "_eh_grupo", return_value=False), \
                mock.patch.object(self.s, "_visivel", return_value=True):
            self.assertEqual([o.Name for o in self.s.objetos_2d(lista)], ["Linha", "S", "TUG", "Antiga", "Texto", "Fios"])

    def test_vista_das_notas_sai_quando_o_quadro_de_notas_some(self):
        quadro = desenho("Notas_projeto", '<path d="M 0,0 L 1000,-600"/>')
        self.doc.Objects.append(quadro)
        folha = self.s.nova_folha(self.doc, "A1")
        self.s.inserir(self.doc, folha, [self.pav, quadro])
        self.s.organizar(self.doc, folha)
        with mock.patch.object(self.s, "_preparar_planta"):
            self.s.atualizar(self.doc)
            self.assertEqual(len(self.s._vistas(folha)), 2)
            self.doc.Objects.remove(quadro)
            self.s.atualizar(self.doc)
        self.assertEqual([self.s._info(v)["fontes"] for v in self.s._vistas(folha)], [["Terreo"]])

    def test_diametro_que_esta_nas_notas_nao_sai_na_folha(self):
        with mock.patch.object(self.s.eletrodutos_planta, "rotulos_nas_notas", return_value={"E1"}):
            folha = self.s.nova_folha(self.doc, "A1")
            vista = self.s.inserir(self.doc, folha, [self.pav])[0]
            self.s.organizar(self.doc, folha)
        self.assertIn("<circle", vista.Symbol)
        self.assertNotIn("10000,-6000", vista.Symbol)

    def test_nova_folha_com_carimbo_e_numeracao(self):
        primeira = self.s.nova_folha(self.doc, "A1", "Planta baixa")
        textos = primeira.Template.EditableTexts
        self.assertEqual((textos["Projeto"], textos["Titulo"], textos["Folha"]), ("Casa Silva", "Planta baixa", "01/01"))
        self.assertTrue(primeira.Template.Template.endswith("Circuits_A1.svg"))
        textos["Responsavel"] = "Eng. Fulano"
        segunda = self.s.nova_folha(self.doc, "A3", "Diagramas")
        self.assertEqual(segunda.Template.EditableTexts["Responsavel"], "Eng. Fulano")  # copiado da anterior
        self.assertEqual(primeira.Template.EditableTexts["Folha"], "01/02")
        self.assertEqual(segunda.Template.EditableTexts["Folha"], "02/02")
        self.assertIs(self.s.folha_ativa(self.doc), segunda)
        self.assertIs(self.s.folha_ativa(self.doc, [primeira]), primeira)

    def test_carimbo_parametrico(self):
        primeira = self.s.nova_folha(self.doc, "A1", "Planta baixa")
        segunda = self.s.nova_folha(self.doc, "A3", "Diagramas")
        self.assertEqual(primeira.CarimboTitulo, "Planta baixa")
        self.assertEqual(segunda.CarimboRevisao, "00")
        # mudar a fonte (parâmetros do projeto) muda o carimbo de todas as folhas
        self.parametros.valores.update(obra="Rua A, 10", cliente="Ana", projeto="Residência Ana")
        segunda.CarimboRevisao = "01"
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 2)
        for folha in (primeira, segunda):
            textos = folha.Template.EditableTexts
            self.assertEqual((textos["Obra"], textos["Cliente"], textos["Projeto"]),
                             ("Rua A, 10", "Ana", "Residência Ana"))
        self.assertEqual(segunda.Template.EditableTexts["Revisao"], "01")
        self.assertEqual(primeira.Template.EditableTexts["Revisao"], "00")
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 0)  # nada mudou: não regrava
        # editar o campo na folha leva o texto para a fonte e para as outras folhas
        primeira.Template.EditableTexts = dict(primeira.Template.EditableTexts, Cliente="Ana Souza",
                                               Titulo="Planta - térreo", Folha="99/99")
        no_projeto, na_folha = self.s.sincronizar_do_carimbo(self.doc, primeira)
        self.assertEqual((no_projeto, na_folha), ({"cliente": "Ana Souza"}, {"CarimboTitulo": "Planta - térreo"}))
        self.assertEqual(segunda.Template.EditableTexts["Cliente"], "Ana Souza")
        self.assertEqual(primeira.Template.EditableTexts["Folha"], "01/02")  # a numeração é automática
        # apagar uma folha renumera as outras
        self.doc.Objects.remove(primeira)
        self.s.atualizar_carimbos(self.doc)
        self.assertEqual(segunda.Template.EditableTexts["Folha"], "01/01")

    @staticmethod
    def _ler(caminho):
        with open(caminho, encoding="utf-8") as arquivo:
            return arquivo.read()

    def test_logotipo_no_carimbo(self):
        folha = self.s.nova_folha(self.doc, "A1", "Planta baixa")
        self.assertNotIn("<image", self._ler(folha.Template.Template))
        # folha de antes do quadro do logotipo (marca sem a versão, mesmo arquivo): ganha o modelo novo
        folha.Template.cores_do_carimbo = "#F5C400|#43A047"
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 1)
        self.assertEqual(folha.Template.cores_do_carimbo, "2|#F5C400|#43A047")
        self.assertIn("LOGOTIPO", self._ler(folha.Template.Template))
        imagem = os.path.join(self.pasta.name, "logo.png")
        with open(imagem, "wb") as arquivo:
            arquivo.write(b"\x89PNG\r\n\x1a\n" + b"\x01" * 40)
        self.parametros.folha = Objeto()
        self.parametros.valores["logo"] = imagem
        folha.Template.EditableTexts = dict(folha.Template.EditableTexts, Escala="1:50")
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 1)
        modelo = folha.Template
        self.assertRegex(os.path.basename(modelo.Template), r"^Circuits_A1_logo[0-9a-f]{10}\.svg$")
        self.assertIn("data:image/png;base64,", self._ler(modelo.Template))
        self.assertIn("|logo ", modelo.cores_do_carimbo)
        self.assertEqual(modelo.EditableTexts["Escala"], "1:50")  # os textos ficam
        self.assertTrue(self.parametros.folha.LogoCarimbo.startswith("image/png;"))  # guardado no projeto
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 0)
        # o arquivo sumiu (projeto em outro computador): vale o guardado, a folha não muda
        os.remove(imagem)
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 0)
        # sem logotipo no parâmetro: o quadro volta vazio
        self.parametros.valores["logo"] = ""
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 1)
        self.assertTrue(folha.Template.Template.endswith("Circuits_A1.svg"))

    def test_faixa_de_disciplina_e_fase(self):
        folha = self.s.nova_folha(self.doc, "A1", "Planta baixa")
        textos = folha.Template.EditableTexts
        self.assertEqual((textos["Disciplina"], textos["Fase"]), ("ELÉTRICO", "PROJETO EXECUTIVO"))
        self.assertEqual(folha.Template.cores_do_carimbo, "2|#F5C400|#43A047")
        folha.Template.EditableTexts = dict(folha.Template.EditableTexts, Escala="1:50")
        # outra disciplina no projeto: o modelo da folha vira o das cores novas, sem perder a escala
        self.parametros.valores.update(disciplina="hidraulica", fase="as built")
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 1)
        modelo = folha.Template
        self.assertTrue(modelo.Template.endswith("Circuits_A1_1565C0_B71C1C.svg"))
        with open(modelo.Template, encoding="utf-8") as arquivo:
            self.assertIn("fill:#1565C0", arquivo.read())
        self.assertEqual((modelo.EditableTexts["Disciplina"], modelo.EditableTexts["Fase"],
                          modelo.EditableTexts["Escala"]), ("HIDRÁULICO", "AS BUILT", "1:50"))
        self.assertEqual(self.s.atualizar_carimbos(self.doc), 0)
        # a fase só desta folha
        folha.CarimboFase = "Pré-projeto"
        self.s.atualizar_carimbos(self.doc)
        self.assertEqual(modelo.EditableTexts["Fase"], "PRÉ-PROJETO")
        self.assertTrue(modelo.Template.endswith("Circuits_A1_1565C0_9FA8DA.svg"))
        # editada na folha: com a fase própria volta para a folha; a disciplina, para o projeto
        modelo.EditableTexts = dict(modelo.EditableTexts, Fase="para execução", Disciplina="Gás")
        no_projeto, na_folha = self.s.sincronizar_do_carimbo(self.doc, folha)
        self.assertEqual((no_projeto, na_folha), ({"disciplina": "Gás"}, {"CarimboFase": "Para execução"}))
        self.assertEqual(modelo.EditableTexts["Fase"], "PARA EXECUÇÃO")

    def test_carimbo_antigo_vai_para_os_parametros(self):
        antiga = self.s.nova_folha(self.doc, "A1")
        self.parametros.valores.clear()
        for prop in self.s.regras.CARIMBO_DA_FOLHA.values():
            delattr(antiga, prop)  # folha de antes do carimbo paramétrico
        antiga.Template.EditableTexts = dict(antiga.Template.EditableTexts, Obra="Av. B", Titulo="Elétrica")
        self.s.atualizar_carimbos(self.doc)
        self.assertEqual(self.parametros.valores["obra"], "Av. B")
        self.assertEqual(antiga.CarimboTitulo, "Elétrica")

    def test_planta_sem_o_3d_arrumada_na_escala(self):
        with mock.patch.object(self.s.pavimentos, "eh_pavimento", return_value=True):
            folha = self.s.nova_folha(self.doc, "A1")
            vista, = self.s.inserir(self.doc, folha, [self.pav])
        self.assertEqual(vista.Label, "Planta baixa - Terreo")
        resultado = self.s.organizar(self.doc, folha)
        self.assertTrue(resultado["cabe"])
        self.assertEqual(resultado["escala"], 20)  # 10 × 6 m num A1
        self.assertNotIn("-90000", vista.Symbol)  # a caixa 3D ficou de fora
        self.assertIn('cx="1000"', vista.Symbol)
        self.assertAlmostEqual(vista.Scale, 1 / 20)
        info = json.loads(vista.vista_circuits)
        self.assertEqual(info["limites"], [0.0, -6000.0, 10000.0, 0.0])
        titulo = next(v for v in folha.Views if getattr(v, "titulo_de", "") == vista.Name)
        self.assertEqual(titulo.Text, ["PLANTA BAIXA - TERREO", "ESCALA 1:20"])
        self.assertEqual(folha.Template.EditableTexts["Escala"], "1:20")

    def test_texto_de_duas_linhas_nao_sai_sobreposto(self):
        texto = desenho("Text", "<text>C1</text>")
        texto.ViewObject.FontSize = 100.0
        texto.ViewObject.LineSpacing = 1.0
        self.s.svg_do_objeto(texto, 1 / 50)
        medidas = self.s.Draft.get_svg.call_args.kwargs
        self.assertAlmostEqual(medidas["fontsize"], 4.0)  # o Draft divide por 2: 2 mm no papel
        self.assertAlmostEqual(medidas["linespacing"], 2.2)  # a 2ª linha 2,2 mm abaixo da 1ª

    def test_atualizar_mantem_o_lugar_do_desenho(self):
        folha = self.s.nova_folha(self.doc, "A1")
        vista, = self.s.inserir(self.doc, folha, [self.pav])
        self.s.organizar(self.doc, folha)
        vista.X += 30  # o usuário arrastou a vista
        x, y = vista.X, vista.Y
        self.eletroduto.svg = '<path d="M 0,0 L 12000,-6000"/>'  # o projeto cresceu
        self.assertEqual(self.s.atualizar(self.doc), 1)
        self.assertEqual((vista.X, vista.Y), (x, y))  # o TechDraw centra o desenho no X, Y
        self.assertIn("12000", vista.Symbol)
        self.assertEqual(json.loads(vista.vista_circuits)["limites"], [0.0, -6000.0, 12000.0, 0.0])

    def test_planilha_vira_tabela(self):
        planilha = planilha_falsa("Circuitos_QD1", 14)
        folha = self.s.nova_folha(self.doc, "A3")
        tabela, = self.s.inserir(self.doc, folha, [planilha])
        self.assertEqual((tabela.TypeId, tabela.CellEnd), ("TechDraw::DrawViewSpreadsheet", "D14"))
        self.s.organizar(self.doc, folha)
        self.assertEqual(tabela.Scale, 1.0)
        # fonte legível, não a osifont padrão (símbolos no lugar das minúsculas em algumas instalações)
        self.assertEqual(tabela.Font, regras.fonte_das_tabelas(sys.platform))
        tabela.Font = "osifont"  # tabela de antes: Atualizar folhas troca a fonte
        self.s.atualizar(self.doc)
        self.assertNotEqual(tabela.Font, "osifont")

    def _quantitativo(self, linhas):
        planilha = planilha_falsa("Quantitativos", linhas)
        self.doc.Objects.append(planilha)
        return planilha

    def _tabelas(self):
        return [(f, v) for f in self.s.listar_folhas(self.doc) for v in f.Views if hasattr(v, "vista_circuits")]

    def test_tabela_comprida_se_divide_em_colunas_e_folhas(self):
        planilha = self._quantitativo(100)
        folha = self.s.nova_folha(self.doc, "A1", "Quantitativos")
        vista, = self.s.inserir(self.doc, folha, [planilha])  # três colunas numa A1
        self.assertTrue(self.s.organizar(self.doc, folha)["cabe"])
        self.assertEqual((vista.TypeId, vista.Scale), ("TechDraw::DrawViewSymbol", 1.0))
        self.assertEqual(vista.Symbol.count(">texto A1<"), 2)  # o cabeçalho em cada coluna
        self.assertEqual(vista.Symbol.count(">12,5<"), 99)
        self.assertIn("#cce6ff", vista.Symbol)

    def test_o_que_nao_cabe_vai_para_outras_folhas(self):
        planilha = self._quantitativo(100)
        folha = self.s.nova_folha(self.doc, "A3", "Quantitativos")
        self.s.inserir(self.doc, folha, [planilha])
        self.s.organizar(self.doc, folha)
        tabelas = self._tabelas()
        self.assertGreater(len(tabelas), 1)
        self.assertEqual(len({f.Name for f, _ in tabelas}), len(tabelas))
        self.assertEqual(sum(v.Symbol.count(">12,5<") for _, v in tabelas), 99)
        self.assertEqual(tabelas[0][1].Label, f"Quantitativos (1/{len(tabelas)})")

    def test_tabela_comprida_nao_entra_na_folha_com_outra_vista(self):
        planilha = self._quantitativo(100)
        folha = self.s.nova_folha(self.doc, "A1", "Planta")
        self.s.inserir(self.doc, folha, [self.pav, planilha])
        self.assertEqual([len(self.s._vistas(f)) for f in self.s.listar_folhas(self.doc)], [1, 1])
        self.assertEqual(self.s.listar_folhas(self.doc)[1].Label, "Folha 02 - Quantitativos")

    def test_atualizar_acompanha_a_planilha(self):
        planilha = self._quantitativo(30)
        folha = self.s.nova_folha(self.doc, "A1", "Quantitativos")
        self.s.inserir(self.doc, folha, [planilha])
        self.s.organizar(self.doc, folha)
        self.assertEqual(self._tabelas()[0][1].CellEnd, "D30")
        for linhas, folhas_ in ((40, 1), (100, 1), (800, 3), (100, 1)):
            planilha.linhas = linhas
            self.s.atualizar(self.doc)
            tabelas = self._tabelas()
            self.assertEqual(len(tabelas), folhas_, linhas)
            self.assertEqual(len(self.s.listar_folhas(self.doc)), folhas_)
            if hasattr(tabelas[0][1], "Symbol"):
                self.assertEqual(sum(v.Symbol.count(">12,5<") for _, v in tabelas), linhas - 1)
            else:
                self.assertEqual(tabelas[0][1].CellEnd, f"D{linhas}")
        self.assertEqual(tabelas[0][1].Label, "Quantitativos")

    def test_detalhe_recorta_a_planta(self):
        regiao = desenho("Circulo", '<circle cx="1000" cy="-1000" r="500"/>')
        regiao.Shape = types.SimpleNamespace(BoundBox=types.SimpleNamespace(XMin=500, YMin=-1500, XMax=1500, YMax=-500,
                                                                            ZMin=0.0))
        self.pav.Group[0].Group.append(regiao)
        regiao.InList = [self.pav.Group[0]]
        self.doc.Objects.append(regiao)
        folha = self.s.nova_folha(self.doc, "A3")
        with mock.patch.object(self.s.pavimentos, "pavimento_do_objeto", return_value=self.pav), \
                mock.patch.object(self.s.pavimentos, "guardar_junto"):
            clip = self.s.inserir_detalhe(self.doc, folha, regiao)
        self.assertEqual((regiao.regiao_de_detalhe, clip.TypeId), ("D1", "TechDraw::DrawViewClip"))
        resultado = self.s.organizar(self.doc, folha)
        fator = next(v["fator"] for v in resultado["vistas"] if v["nome"] == clip.Name)
        self.assertEqual((clip.Width, clip.Height), (1000 * fator, 1000 * fator))  # a caixa da região, ampliada
        dentro = clip.Views[0]
        self.assertEqual(dentro.Scale, fator)
        # planta de (0, -6000) a (10000, 0): centro (5000, -3000); região centrada em (1000, -1000)
        self.assertEqual((dentro.X, dentro.Y), (4000 * fator, -2000 * fator))

    def _contar(self):
        self.convertidos, original = [], self.s.Draft.get_svg.side_effect
        self.s.Draft.get_svg.side_effect = lambda obj, **k: (self.convertidos.append(obj.Name), original(obj, **k))[1]

    def test_arrumar_de_novo_converte_cada_desenho_uma_vez(self):
        folha = self.s.nova_folha(self.doc, "A1")
        self.s.inserir(self.doc, folha, [self.pav])
        self.s.organizar(self.doc, folha)
        self._contar()
        self.s.organizar(self.doc, folha)  # a escala não muda: mede e desenha com a mesma conversão
        self.assertEqual(sorted(self.convertidos), ["E1", "T1"])

    def test_em_lote_desliga_o_alinhamento_automatico_do_techdraw_e_o_devolve(self):
        class Preferencias:
            valores = {"SnapViews": True}

            def GetBool(self, nome, padrao):
                return self.valores.get(nome, padrao)

            def SetBool(self, nome, valor):
                self.valores[nome] = valor

        prefs, vistos = Preferencias(), []
        with mock.patch.object(self.s, "_preferencias_do_techdraw", lambda: prefs):
            with self.assertRaises(ValueError), self.s.em_lote(self.doc):
                with self.s.em_lote(self.doc):
                    pass
                vistos.append(prefs.valores["SnapViews"])
                raise ValueError
        self.assertEqual((vistos, prefs.valores["SnapViews"]), ([False], True))

    def test_lote_guarda_as_conversoes_e_recomputa_uma_vez(self):
        folha = self.s.nova_folha(self.doc, "A1")
        self.s.inserir(self.doc, folha, [self.pav])
        self.s.organizar(self.doc, folha)
        self._contar()
        with mock.patch.object(self.doc, "recompute") as recompute:
            with self.s.em_lote(self.doc):
                self.s.organizar(self.doc, folha)
                with self.s.em_lote(self.doc):  # um dentro do outro
                    self.s.organizar(self.doc, folha)
                recompute.assert_not_called()
            recompute.assert_called_once()
        self.assertEqual(len(self.convertidos), 2)
        self.s.organizar(self.doc, folha)  # fora do lote, lê o modelo de novo
        self.assertEqual(len(self.convertidos), 4)

    def test_ver_se_cabe_nao_desenha(self):
        folha = self.s.nova_folha(self.doc, "A1")
        vista = self.s.inserir(self.doc, folha, [self.pav])[0]
        self._contar()
        with self.s.em_lote(self.doc):
            self.assertTrue(self.s.cabe(self.doc, folha))
            self.assertFalse(hasattr(vista, "Symbol"))
            outra = self.s.inserir(self.doc, folha, [self.pav])[0]
            self.assertTrue(self.s.cabe(self.doc, folha))
            self.assertEqual(len(self.convertidos), 2)  # o tamanho não depende da escala: medido uma vez
        self.s.organizar(self.doc, folha)
        self.assertTrue(vista.Symbol and outra.Symbol)

    def test_nao_regrava_o_que_nao_mudou(self):
        folha = self.s.nova_folha(self.doc, "A1")
        vista = self.s.inserir(self.doc, folha, [self.pav])[0]
        self.s.organizar(self.doc, folha)
        gravadas = []

        class Vigiada(type(vista)):
            def __setattr__(self, nome, valor):
                gravadas.append(nome)
                super().__setattr__(nome, valor)

        vista.__class__ = Vigiada
        self.s.atualizar(self.doc)
        self.s.organizar(self.doc, folha)
        self.assertEqual(gravadas, [])  # gravar igual faz o TechDraw refazer a vista
        self.eletroduto.svg = '<path d="M 0,0 L 10000,-5000"/>'
        self.s.atualizar(self.doc)
        self.assertIn("Symbol", gravadas)

    def _folha_com_corte(self, do_techdraw=False):
        self.s.App.ParamGet.return_value.GetBool.return_value = do_techdraw
        forma = types.SimpleNamespace(isNull=lambda: False, Solids=[1],
                                      isSame=lambda outra: False,
                                      BoundBox=types.SimpleNamespace(XMin=0, YMin=0, ZMin=0, XMax=8000, YMax=5000,
                                                                     ZMax=3000))
        parede = Objeto(Name="Parede", Label="Parede", TypeId="Part::Feature", InList=[], Shape=forma,
                        ViewObject=types.SimpleNamespace(Visibility=True))
        self.linha = Objeto(Name="Linha", Label="Linha", TypeId="Part::Part2DObjectPython", InList=[],
                            Points=[Vetor(0, 2500), Vetor(8000, 2500)],
                            Placement=types.SimpleNamespace(multVec=lambda p: p))
        self.doc.Objects += [parede, self.linha]
        folha = self.s.nova_folha(self.doc, "A1")
        with mock.patch.object(self.s.pavimentos, "guardar_junto"):
            return folha, self.s.inserir_corte(self.doc, folha, self.linha)

    GEOMETRIA = ([[(-8000, 0), (0, 0)]], [[[(-8000, 0), (-7850, 0), (-7850, 3000), (-8000, 3000)]]])

    def test_corte_como_desenho(self):
        with mock.patch.object(self.s, "geometria_do_corte", return_value=self.GEOMETRIA) as geometria:
            folha, corte = self._folha_com_corte()
            self.assertEqual((corte.TypeId, corte.Label), ("TechDraw::DrawViewSymbol", "Corte A-A"))
            self.assertEqual(self.s.organizar(self.doc, folha)["escala"], 20)  # 8 × 3 m
            self.assertIn("evenodd", corte.Symbol)
            self.assertFalse([o for o in self.doc.Objects if hasattr(o, "base_dos_cortes")])
            self.s.organizar(self.doc, folha)
            self.s.atualizar(self.doc)
            geometria.assert_called_once()  # o 3D não mudou: vale o corte já calculado
            self.doc.getObject("Parede").Shape = types.SimpleNamespace(**vars(self.doc.getObject("Parede").Shape))
            self.s.atualizar(self.doc)
            self.assertEqual(geometria.call_count, 2)
            # a linha apagada não perde o corte: vale o lugar guardado
            self.doc.removeObject("Linha")
            self.s.atualizar(self.doc)
            self.assertEqual(geometria.call_args.args[1:], ((0, 2500), (8000, 2500)))

    def test_corte_antigo_do_techdraw_vira_desenho_ao_atualizar(self):
        folha, antigo = self._folha_com_corte(do_techdraw=True)
        self.s.organizar(self.doc, folha)
        antigo.X = 333.0
        titulo = next(v for v in folha.Views if getattr(v, "titulo_de", "") == antigo.Name)
        self.s.App.ParamGet.return_value.GetBool.return_value = False
        folha.removeView = folha.Views.remove
        antigo.InList = [folha]
        with mock.patch.object(self.s, "geometria_do_corte", return_value=self.GEOMETRIA), \
                mock.patch.object(self.s.pavimentos, "guardar_junto"):
            self.s.atualizar(self.doc)
        cortes = [v for v in self.s._vistas(folha)]
        self.assertEqual([(v.TypeId, v.Label, v.X, v.Scale) for v in cortes],
                         [("TechDraw::DrawViewSymbol", "Corte A-A", 333.0, 0.05)])
        self.assertEqual([v for v in folha.Views if getattr(v, "titulo_de", "") == cortes[0].Name], [titulo])
        self.assertFalse([o for o in self.doc.Objects if o.TypeId == "TechDraw::DrawViewSection"
                          or hasattr(o, "base_dos_cortes")])

    def test_corte_antigo_com_cota_fica(self):
        folha, antigo = self._folha_com_corte(do_techdraw=True)
        self.s.App.ParamGet.return_value.GetBool.return_value = False
        antigo.InList = [folha, Objeto(Name="Cota", TypeId="TechDraw::DrawViewDimension")]
        self.s.atualizar(self.doc)
        self.assertIn(antigo, folha.Views)

    def test_corte_pela_linha_da_planta(self):
        forma = types.SimpleNamespace(isNull=lambda: False, Solids=[1],
                                      BoundBox=types.SimpleNamespace(XMin=0, YMin=0, ZMin=0, XMax=8000, YMax=5000,
                                                                     ZMax=3000))
        parede = Objeto(Name="Parede", Label="Parede", TypeId="Part::Feature", InList=[], Shape=forma,
                        ViewObject=types.SimpleNamespace(Visibility=True))
        linha = Objeto(Name="Linha", Label="Linha", TypeId="Part::Part2DObjectPython", InList=[],
                       Points=[Vetor(0, 2500), Vetor(8000, 2500)],
                       Placement=types.SimpleNamespace(multVec=lambda p: p))
        self.doc.Objects += [parede, linha]
        folha = self.s.nova_folha(self.doc, "A1")
        with mock.patch.object(self.s.pavimentos, "guardar_junto"):
            corte = self.s.inserir_corte(self.doc, folha, linha)
        self.assertEqual((linha.linha_de_corte, corte.SectionSymbol, corte.Label), ("A", "A", "Corte A-A"))
        self.assertTrue(corte.BaseView.base_dos_cortes)
        self.assertEqual((corte.SectionNormal.x, corte.SectionNormal.y), (-0.0, 1.0))
        self.assertEqual(corte.SectionOrigin.z, 1500.0)
        self.assertEqual(self.s.Draft.make_wire.call_count, 4)  # duas setas, cada uma com haste e ponta
        resultado = self.s.organizar(self.doc, folha)
        self.assertEqual(resultado["escala"], 20)  # 8 × 3 m

    # --- espessura das linhas ---------------------------------------------------------------------

    def _planta(self, formato="A1"):
        """Folha com a planta de um desenho de linha 0,35 mm (dada no SVG em 1, para ler o multiplicador)."""
        self.eletroduto.svg = '<path d="M 0,0 L 10000,-6000" stroke-width="1"/>'
        folha = self.s.nova_folha(self.doc, formato, "Planta baixa")
        vista = self.s.inserir(self.doc, folha, [self.pav])[0]
        self.s.organizar(self.doc, folha)
        return folha, vista

    def _traco(self, vista):
        return float(re.search(r'stroke-width="([^"]*)"', vista.Symbol).group(1))

    def test_folha_e_desenho_nascem_com_a_propriedade_da_espessura(self):
        folha, vista = self._planta()
        self.assertEqual((float(folha.EspessuraLinha or 0), float(vista.EspessuraLinha or 0)), (0.0, 0.0))
        self.assertEqual(self._traco(vista), 1.0)

    def test_mudar_a_espessura_redesenha_sem_ler_o_modelo_nem_mover(self):
        folha, vista = self._planta()
        lugar = (vista.X, vista.Y, vista.Scale)
        self.eletroduto.svg = "mudou"
        folha.EspessuraLinha = 0.7
        self.assertEqual(self.s.aplicar_espessuras(self.doc), 1)
        self.assertAlmostEqual(self._traco(vista), 2.0)
        self.assertEqual((vista.X, vista.Y, vista.Scale), lugar)
        self.assertEqual(self.s.aplicar_espessuras(self.doc), 0)  # nada mudou
        vista.EspessuraLinha = 0.175  # a do desenho ganha da folha
        self.s.aplicar_espessuras(self.doc)
        self.assertAlmostEqual(self._traco(vista), 0.5)
        vista.EspessuraLinha = folha.EspessuraLinha = 0
        self.parametros.valores["espessura_linha"] = "1,05"
        self.s.aplicar_espessuras(self.doc)
        self.assertAlmostEqual(self._traco(vista), 3.0)

    def test_atualizar_e_arrumar_mantem_a_espessura(self):
        folha, vista = self._planta()
        vista.EspessuraLinha = 0.7
        self.s.atualizar(self.doc)
        self.assertAlmostEqual(self._traco(vista), 2.0)
        self.s.atualizar(self.doc)
        self.s.organizar(self.doc, folha)
        self.assertAlmostEqual(self._traco(vista), 2.0)

    def test_projeto_antigo_ganha_a_propriedade_ao_atualizar(self):
        folha, vista = self._planta()
        del folha.EspessuraLinha, vista.EspessuraLinha
        self.s.atualizar(self.doc)
        self.assertTrue(hasattr(folha, "EspessuraLinha") and hasattr(vista, "EspessuraLinha"))

    def test_espessura_do_desenho_dentro_do_recorte_do_detalhe(self):
        self.eletroduto.svg = '<path d="M 0,0 L 10000,-6000" stroke-width="1"/>'
        folha = self.s.nova_folha(self.doc, "A1", "Planta baixa")
        regiao = desenho("R", "")
        regiao.Shape = types.SimpleNamespace(BoundBox=types.SimpleNamespace(XMin=0, YMin=0, XMax=900, YMax=900))
        self.doc.Objects.append(regiao)
        with mock.patch.object(self.s, "_pavimento_ou_documento", return_value=[self.pav]), \
                mock.patch.object(self.s, "_limites_xy", return_value=(0, 0, 900, 900)):
            recorte = self.s.inserir_detalhe(self.doc, folha, regiao)
            recorte = recorte[0] if isinstance(recorte, (list, tuple)) else recorte
            self.s.organizar(self.doc, folha)
        recorte.EspessuraLinha = 0.7
        self.assertEqual(self.s.aplicar_espessuras(self.doc), 1)
        self.assertAlmostEqual(self._traco(recorte.Views[0]), 2.0)

    def test_tabela_inteira_usa_a_espessura_do_techdraw(self):
        folha = self.s.nova_folha(self.doc, "A1", "Quantitativos")
        planilha = planilha_falsa("Quantitativo", 5)
        self.doc.Objects.append(planilha)
        vista = self.s.inserir(self.doc, folha, [planilha])[0]
        folha.EspessuraLinha = 0.7
        self.s.aplicar_espessuras(self.doc)
        self.assertAlmostEqual(vista.LineWidth, 0.7)

    def test_refazer_as_folhas_mantem_as_espessuras_escolhidas(self):
        folha, vista = self._planta()
        folha.conteudo_folha = "planta:Terreo"
        folha.EspessuraLinha, vista.EspessuraLinha = 0.5, 0.7
        with self.s.mantendo_espessuras(self.doc):
            for obj in (folha, vista):
                self.doc.removeObject(obj.Name)
            nova, outra = self._planta()
            nova.conteudo_folha = "planta:Terreo"
        self.assertEqual((float(nova.EspessuraLinha), float(outra.EspessuraLinha)), (0.5, 0.7))
        self.assertAlmostEqual(self._traco(outra), 2.0)


if __name__ == "__main__":
    unittest.main()
