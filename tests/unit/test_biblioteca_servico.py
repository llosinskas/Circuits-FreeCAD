"""Biblioteca no documento (services/biblioteca.py): itens, miniaturas e a pasta Equipamentos do pavimento."""
import importlib
import os
import sys
import types
import unittest
from unittest import mock

from tests import ROOT

MODULOS = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")
RECARREGAR = ("freecad.Circuits.services.biblioteca", "freecad.Circuits.services.pavimentos",
              "freecad.Circuits.services.documento")
PASTA = os.path.join(ROOT, "freecad", "Circuits", "Componentes", "Eletrica")
ARQUIVOS = [os.path.join(r, f) for r, _, fs in os.walk(PASTA) for f in fs if f.endswith(".FCStd")]


class Objeto(types.SimpleNamespace):
    def addProperty(self, tipo, nome, grupo="", dica=""):
        setattr(self, nome, None)
        return self

    def addObject(self, obj):
        self.Group.append(obj)


class Documento:
    def __init__(self, arquivo=""):
        self.Objects, self.FileName = [], arquivo

    def addObject(self, tipo, nome):
        obj = Objeto(Name=nome, Label=nome, TypeId=tipo, Group=[],
                     Placement=types.SimpleNamespace(Base=None), ViewObject=types.SimpleNamespace())
        self.Objects.append(obj)
        return obj

    def recompute(self):
        pass


class TestBibliotecaNoDocumento(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in MODULOS})
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
            pai, _, filho = nome.rpartition(".")
            if pai in sys.modules and hasattr(sys.modules[pai], filho):
                delattr(sys.modules[pai], filho)
        sys.modules["FreeCAD"].Vector = lambda x=0, y=0, z=0: (x, y, z)
        self.s = importlib.import_module("freecad.Circuits.services.biblioteca")
        self.equipamentos = Objeto(Name="Pasta_equipamentos", Group=[])
        self.pav = mock.patch.multiple(self.s.pavimentos, pasta=mock.DEFAULT, elevacao=mock.DEFAULT)
        falsos = self.pav.start()
        falsos["pasta"].return_value = self.equipamentos
        falsos["elevacao"].return_value = 3000.0
        self.pasta = falsos["pasta"]

    def tearDown(self):
        self.pav.stop()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_itens_com_exemplos_e_arquivos(self):
        itens = self.s.listar_itens(PASTA)
        self.assertTrue(any(i["exemplo"] for i in itens))
        arquivos = [i for i in itens if not i["exemplo"]]
        self.assertEqual(len(arquivos), len(ARQUIVOS))
        self.assertTrue(all(os.path.exists(i["caminho"]) for i in arquivos))
        tomada = next(i for i in arquivos if os.path.basename(i["caminho"]) == "Tomada.FCStd")
        self.assertEqual((tomada["pasta"], tomada["categoria"]), ("Tomadas", "Tomadas"))
        self.assertIn("Tomadas/Tomada.FCStd", self.s.listar_modelos())

    def test_miniatura_prefere_a_previa_png(self):
        tomada = os.path.join(PASTA, "Tomadas", "Tomada.FCStd")
        self.assertEqual(self.s.previa(tomada), os.path.join(PASTA, "Tomadas", "Tomada.png"))
        with open(self.s.previa(tomada), "rb") as arquivo:
            self.assertEqual(self.s.miniatura(tomada), arquivo.read())
        self.assertTrue(self.s.miniatura_do_fcstd(tomada).startswith(b"\x89PNG"))
        self.assertIsNone(self.s.miniatura(os.path.join(PASTA, "nao_existe.FCStd")))
        com_previa = [f for f in ARQUIVOS if self.s.previa(f)]
        self.assertGreater(len(com_previa), len(ARQUIVOS) - 5)  # as que não têm forma ficam com a miniatura

    def test_reparar_links_pelo_nome_do_arquivo(self):
        antigo = os.path.join(PASTA, "Tomada.FCStd")  # antes das pastas por categoria
        quebrado = Objeto(Name="Tomada_Pad", Label="Pad001", TypeId="App::Link", LinkedObject=None)  # rótulo trocado
        parte = Objeto(Name="Comp", Label="Tomada", TypeId="App::Part", Group=[quebrado],
                       componente_biblioteca=antigo)
        exemplo = Objeto(Name="Ex", Label="Motor", TypeId="App::Part", Group=[], componente_biblioteca="exemplo:motor_3cv")
        doc = Documento()
        doc.Objects += [parte, exemplo]
        alvo = Objeto(Name="Pad", Label="Pad")
        origem = types.SimpleNamespace(Objects=[Objeto(Name="Body", Label="Body"), Objeto(Name="Pad001", Label="Pad001"),
                                                alvo])
        app = sys.modules["FreeCAD"]
        app.listDocuments.return_value = {}
        app.openDocument.return_value = origem
        self.assertEqual(self.s.componentes_quebrados(doc), [parte])
        religados, faltando = self.s.reparar_links(doc, [PASTA])
        self.assertEqual((religados, faltando), (["Tomada"], []))
        self.assertIs(quebrado.LinkedObject, alvo)
        self.assertEqual(parte.componente_biblioteca, os.path.join(PASTA, "Tomadas", "Tomada.FCStd"))
        self.assertEqual(self.s.componentes_quebrados(doc), [])
        # pelo nome interno gravado no link novo
        quebrado.LinkedObject, quebrado.objeto_biblioteca = None, "Body"
        parte.componente_biblioteca = antigo
        self.s.reparar_links(doc, [PASTA])
        self.assertEqual(quebrado.LinkedObject.Name, "Body")
        # arquivo que não existe em pasta nenhuma
        parte.componente_biblioteca = os.path.join(PASTA, "Sumiu.FCStd")
        self.assertEqual(self.s.reparar_links(doc, [PASTA]), ([], ["Sumiu.FCStd"]))

    def test_exemplo_vira_pasta_no_equipamentos_do_pavimento(self):
        doc, pav = Documento(), Objeto(Label="Térreo")
        parte = self.s.inserir(doc, "exemplo:motor_3cv", pavimento=pav)
        self.assertEqual(parte.TypeId, "App::Part")
        self.assertEqual(parte.componente_biblioteca, "exemplo:motor_3cv")
        self.pasta.assert_called_once_with(doc, pav, "equipamentos")
        self.assertEqual(self.equipamentos.Group, [parte])
        self.assertEqual(parte.Placement.Base, (0, 0, 3000.0))  # no piso do pavimento
        corpo = parte.Group[0]
        self.assertEqual((corpo.TypeId, corpo.Potencia), ("Part::Feature", 2600.0))

    def test_copia_do_arquivo_poe_as_raizes_na_pasta(self):
        doc, pav = Documento(), Objeto(Label="Térreo")
        filho = Objeto(Name="Corpo", Group=[])
        grupo = Objeto(Name="Grupo", Group=[filho])

        self.s.Part.getShape.return_value.isNull.return_value = False  # todos com forma

        def mesclar(caminho):
            doc.Objects += [grupo, filho]
        doc.mergeProject = mesclar
        parte = self.s.inserir(doc, os.path.join(PASTA, "Tomadas", "Tomada.FCStd"), self.s.COPIA, pav)
        self.assertEqual(parte.Label, "Tomada")
        self.assertEqual(parte.Group, [grupo])  # o filho continua dentro do grupo
        self.assertEqual(self.equipamentos.Group, [parte])

    def test_componente_salvo_sem_forma_ganha_o_corpo_uma_vez(self):
        doc = Documento("/p.FCStd")
        parte = doc.addObject("App::Part", "P")
        parte.componente_biblioteca = "/lib/Interruptor_2botoes.FCStd"
        vazio, simbolo = doc.addObject("App::Link", "Vazio"), doc.addObject("App::Link", "Simbolo")
        parte.Group = [vazio, simbolo]
        vazio.Placement.Base = types.SimpleNamespace(x=0.0, y=0.0, z=1200.0)
        caixa = types.SimpleNamespace(XMin=0, YMin=278, ZMin=1208, XMax=80, YMax=364, ZMax=1208)
        formas = {"Vazio": types.SimpleNamespace(isNull=lambda: True),
                  "Simbolo": types.SimpleNamespace(isNull=lambda: False, BoundBox=caixa)}
        self.s.Part.getShape = lambda o: formas[o.Name]
        del vazio.Group, simbolo.Group
        self.assertEqual(self.s.completar_corpos(doc), ["P"])
        corpo = parte.Group[-1]
        self.assertEqual((corpo.TypeId, corpo.Placement.Base), ("Part::Feature", (40.0, 364, 1200.0)))
        parte.Group.remove(corpo)  # apagado pelo usuário: não volta
        self.assertEqual(self.s.completar_corpos(doc), [])

    def test_link_exige_projeto_salvo(self):
        with self.assertRaisesRegex(RuntimeError, "salve o projeto"):
            self.s.inserir(Documento(), os.path.join(PASTA, "Tomadas", "Tomada.FCStd"), self.s.LINK, Objeto(Label="T"))


if __name__ == "__main__":
    unittest.main()
