"""Esconder e mostrar todos os 3D da bancada (``services.visibilidade_3d``), sem o FreeCAD."""
import importlib
import os
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULO = "freecad.Circuits.services.visibilidade_3d"


class Vista:
    def __init__(self, visivel=True):
        self.Visibility = visivel

    def addProperty(self, tipo, nome, *_):
        setattr(self, nome, False)

    def setEditorMode(self, *_):
        pass


def forma(solidos=1):
    return types.SimpleNamespace(isNull=lambda: False, Solids=[object()] * solidos)


def objeto(nome, solidos=1, visivel=True, tipo="Part::Feature", **props):
    if "Group" not in props:
        props.setdefault("Shape", forma(solidos))
    return types.SimpleNamespace(Name=nome, TypeId=tipo, ViewObject=Vista(visivel), **props)


def proxy(tipo):
    return types.SimpleNamespace(Type=tipo)


class TestVisibilidade3D(unittest.TestCase):
    def setUp(self):
        falsos = {nome: mock.MagicMock(name=nome) for nome in ("FreeCAD", "Part")}
        falsos["Part"].getShape = lambda obj: obj.Shape
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        sys.modules.pop(MODULO, None)
        self.v = importlib.import_module(MODULO)

    def tearDown(self):
        sys.modules.pop(MODULO, None)
        self.patch.stop()

    def _projeto(self):
        self.tomada = objeto("Ponto", 0, Proxy=proxy("Ponto"))
        self.caixa = objeto("Ponto_3D")
        self.tubo = objeto("Wire_3D")
        self.descida = objeto("Descida_3D001", descida_3d="x")
        self.parede = objeto("Wall", Proxy=proxy("Wall"))
        return types.SimpleNamespace(Objects=[self.tomada, self.caixa, self.tubo, self.descida, self.parede])

    def _visiveis(self, doc):
        return [o.Name for o in doc.Objects if o.ViewObject.Visibility]

    def test_esconde_os_3d_e_deixa_simbolos_e_paredes(self):
        doc = self._projeto()
        self.assertEqual(self.v.alternar(doc), ("escondidos", 3))
        self.assertEqual(self._visiveis(doc), ["Ponto", "Wall"])

    def test_o_segundo_clique_mostra_de_novo_menos_o_que_ja_estava_escondido(self):
        doc = self._projeto()
        self.tubo.ViewObject.Visibility = False
        self.assertEqual(self.v.alternar(doc), ("escondidos", 2))
        self.assertEqual(self.v.alternar(doc), ("mostrados", 2))
        self.assertFalse(self.tubo.ViewObject.Visibility)
        self.assertTrue(self.caixa.ViewObject.Visibility)

    def test_todos_escondidos_a_mao_sao_mostrados(self):
        doc = self._projeto()
        for o in (self.caixa, self.tubo, self.descida):
            o.ViewObject.Visibility = False
        self.assertEqual(self.v.alternar(doc), ("mostrados", 3))

    def test_3d_novo_com_os_outros_escondidos_e_escondido_tambem(self):
        doc = self._projeto()
        self.v.alternar(doc)
        doc.Objects.append(objeto("Ponto001_3D"))
        self.assertEqual(self.v.alternar(doc), ("escondidos", 1))
        self.assertEqual(self.v.alternar(doc), ("mostrados", 4))

    def test_quadro_escondido_a_mao_pelo_conjunto_e_mostrado(self):
        peca = objeto("Peca", peca_quadro="disjuntor")
        conjunto = objeto("Ponto_3D", tipo="App::Part", visivel=False, Group=[peca], quadro_3d_de="Ponto")
        doc = types.SimpleNamespace(Objects=[peca, conjunto])
        self.assertEqual(self.v.alternar(doc), ("mostrados", 1))
        self.assertTrue(conjunto.ViewObject.Visibility)

    def test_projeto_sem_3d(self):
        self.assertEqual(self.v.alternar(types.SimpleNamespace(Objects=[objeto("Wall")])), ("", 0))

    def test_todas_as_marcas_da_bancada(self):
        com = [objeto("Saida_3D001", saida_3d="a"), objeto("Conexoes", conexoes_3d_de="T"),
               objeto("Prumada001", prumada_3d="a"), objeto("Suportes_0_3D001", suportes_de="T"),
               objeto("Cabo", condutor_spda_3d="W"), objeto("Busway_3D001", prumada_busway_de="W"),
               objeto("Peca", peca_quadro="disjuntor")]
        com += [objeto(t, Proxy=proxy(t)) for t in ("ColunaMedicao", "Prumada", "SubidaVertical", "SPDA")]
        sem = [objeto("Suportes_0", 0, suportes_de="T"), objeto("Vertical", 0, prumada_busway_de="W"),
               objeto("Pagina", tipo="TechDraw::DrawViewPart")]
        self.assertEqual([o.Name for o in self.v.listar(types.SimpleNamespace(Objects=com + sem))],
                         [o.Name for o in com])

    def test_do_componente_da_biblioteca_so_o_corpo(self):
        simbolo, corpo = objeto("simbolo", 0, tipo="App::Link"), objeto("corpo", tipo="App::Link")
        grupo = objeto("Grupo", tipo="App::DocumentObjectGroup", Group=[simbolo, corpo])
        parte = objeto("Parte", tipo="App::Part", Group=[grupo], componente_biblioteca="tomada.FCStd")
        doc = types.SimpleNamespace(Objects=[simbolo, corpo, grupo, parte])
        self.assertEqual(self.v.alternar(doc), ("escondidos", 1))
        self.assertEqual(self._visiveis(doc), ["simbolo", "Grupo", "Parte"])

    def test_solido_escondido_no_arquivo_da_biblioteca_nao_aparece(self):
        base = objeto("base", visivel=False)
        parte = objeto("Parte", tipo="App::Part", Group=[base], componente_biblioteca="x.FCStd")
        doc = types.SimpleNamespace(Objects=[base, parte])
        self.assertEqual(self.v.alternar(doc), ("", 0))
        self.assertFalse(base.ViewObject.Visibility)

    def test_a_tomada_antiga_volta_no_lugar_da_caixa(self):
        ponto = lambda x, y: types.SimpleNamespace(Base=types.SimpleNamespace(x=x, y=y, z=0))  # noqa: E731
        antiga = objeto("Sketch", 0, visivel=False, tipo="Sketcher::SketchObject", Placement=ponto(1000, 500))
        antiga.tipo = "tomada"
        outra = objeto("Sketch001", 0, visivel=False, tipo="Sketcher::SketchObject", Placement=ponto(0, 0))
        outra.tipo = "tomada"
        caixa = objeto("tomada", tipo="Part::Box", Placement=ponto(985, 490))
        doc = types.SimpleNamespace(Objects=[antiga, outra, caixa])
        self.v.alternar(doc)
        self.assertEqual(self._visiveis(doc), ["Sketch"])

    def test_atualizacao_automatica_mantem_escondido_o_que_refez(self):
        doc = self._projeto()
        self.v.alternar(doc)
        with self.v.manter(doc):
            doc.Objects.remove(self.tubo)
            doc.Objects.append(objeto("Wire_3D"))
        self.assertEqual(self._visiveis(doc), ["Ponto", "Wall"])
        self.assertEqual(self.v.alternar(doc), ("mostrados", 3))
        with self.v.manter(doc):
            doc.Objects.append(objeto("Wire001_3D"))
        self.assertIn("Wire001_3D", self._visiveis(doc))  # com os 3D à mostra, o novo aparece

    def test_mostrar_traz_so_os_que_o_botao_escondeu(self):
        doc = self._projeto()
        self.tubo.ViewObject.Visibility = False
        self.assertEqual(self.v.mostrar(doc), 0)
        self.v.alternar(doc)
        self.assertTrue(self.v.escondido_pelo_botao(self.caixa))
        self.assertFalse(self.v.escondido_pelo_botao(self.tubo))
        self.assertEqual(self.v.mostrar(doc), 2)
        self.assertFalse(self.v.escondido_pelo_botao(self.caixa))


class TestQuemUsa(unittest.TestCase):
    """O corte e as atualizações automáticas respeitam o que o botão escondeu."""

    def _fonte(self, caminho):
        with open(os.path.join(ROOT, "freecad", "Circuits", caminho), encoding="utf-8") as arquivo:
            return arquivo.read()

    def test_ligacoes(self):
        self.assertIn("escondido_pelo_botao(obj)", self._fonte("services/folhas.py"))
        for servico in ("eletrodutos_planta", "quadro_parametrico"):
            self.assertIn("visibilidade_3d.manter(doc)", self._fonte(f"services/{servico}.py"))
        self.assertIn("visibilidade_3d.mostrar(doc)", self._fonte("commands/generate_3d.py"))


if __name__ == "__main__":
    unittest.main()
