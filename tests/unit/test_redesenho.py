"""Redesenho só do que mudou (services/redesenho.py)."""
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.services import redesenho


class Lugar:
    def __init__(self, x):
        self.Base = types.SimpleNamespace(x=x, y=0.0, z=0.0)
        self.Rotation = types.SimpleNamespace(Q=(0.0, 0.0, 0.0, 1.0))


def objeto(nome, x=0.0, **props):
    obj = types.SimpleNamespace(Name=nome, Placement=Lugar(x), **props)
    obj.addProperty = lambda tipo, prop, grupo, dica: setattr(obj, prop, "")
    return obj


class TestRedesenho(unittest.TestCase):
    def setUp(self):
        self.a, self.b = objeto("A"), objeto("B", Text=["C1"])
        redesenho.marcar(self.a, "tubo", [1.0, 2.0])
        redesenho.marcar(self.b, "texto", "C1")
        self.doc = types.SimpleNamespace(Objects=[self.a, self.b], removidos=[])
        self.doc.removeObject = self.doc.removidos.append

    def test_fica_o_igual_e_sai_o_que_mudou(self):
        r = redesenho.Redesenho(self.doc, [self.a, self.b])
        self.assertIs(r.igual("tubo", [1.0000001, 2.0]), self.a)  # a conta refeita não dá o mesmo último algarismo
        self.assertIsNone(r.igual("texto", "C2"))
        r.apagar_o_resto()
        self.assertEqual(self.doc.removidos, ["B"])

    def test_cada_desenho_serve_uma_vez(self):
        r = redesenho.Redesenho(self.doc, [self.a])
        self.assertIs(r.igual("tubo", [1.0, 2.0]), self.a)
        self.assertIsNone(r.igual("tubo", [1.0, 2.0]))

    def test_movido_ou_reescrito_a_mao_volta_a_ser_feito(self):
        self.a.Placement = Lugar(50.0)
        self.b.Text = ["outro"]
        r = redesenho.Redesenho(self.doc, [self.a, self.b])
        self.assertIsNone(r.igual("tubo", [1.0, 2.0]))
        self.assertIsNone(r.igual("texto", "C1"))
        r.apagar_o_resto()
        self.assertEqual(sorted(self.doc.removidos), ["A", "B"])

    def test_desenho_de_projeto_antigo_e_refeito(self):
        r = redesenho.Redesenho(self.doc, [objeto("Velho")])
        self.assertIsNone(r.igual("tubo", [1.0, 2.0]))
        r.apagar_o_resto()
        self.assertEqual(self.doc.removidos, ["Velho"])

    def test_o_draft_nao_seleciona_o_que_a_bancada_cria(self):
        def original(obj=None):
            return "selecionou"
        gui_utils = types.ModuleType("draftutils.gui_utils")
        gui_utils.select = original
        with mock.patch.dict(sys.modules, {"draftutils": types.ModuleType("draftutils"),
                                           "draftutils.gui_utils": gui_utils}):
            with self.assertRaises(ValueError):
                with redesenho.sem_selecionar():
                    self.assertIsNone(gui_utils.select("x"))
                    raise ValueError
            self.assertIs(gui_utils.select, original)

    def test_recalculos_do_meio_ficam_para_o_fim(self):
        """Cada recálculo refaz o nível do BIM inteiro: a atualização de um eletroduto fazia seis."""
        self.doc.recompute = mock.Mock()
        redesenho.recalcular(self.doc)
        self.assertEqual(self.doc.recompute.call_count, 1)
        with redesenho.recalculo_unico(self.doc):
            redesenho.recalcular(self.doc)
            with redesenho.recalculo_unico(self.doc):
                redesenho.recalcular(self.doc)
            self.assertEqual(self.doc.recompute.call_count, 1)
        self.assertEqual(self.doc.recompute.call_count, 2)

    def test_escondido_aparece_no_botao_e_continua_escondido_na_atualizacao(self):
        self.a.ViewObject = types.SimpleNamespace(Visibility=False)
        with redesenho.sem_mostrar():
            redesenho.Redesenho(self.doc, [self.a]).igual("tubo", [1.0, 2.0])
        self.assertFalse(self.a.ViewObject.Visibility)
        redesenho.Redesenho(self.doc, [self.a]).igual("tubo", [1.0, 2.0])
        self.assertTrue(self.a.ViewObject.Visibility)

    def test_sem_o_modulo_do_draft_segue(self):
        with redesenho.sem_selecionar():
            pass


if __name__ == "__main__":
    unittest.main()
