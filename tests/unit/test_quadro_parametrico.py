"""Quadro paramétrico: as propriedades do símbolo e a planilha do quadro (core/quadro_parametrico.py, observador)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import quadro, quadro_3d
from freecad.Circuits.core import quadro_parametrico as p


class TestRegras(unittest.TestCase):
    def test_valores_da_planilha_em_branco_sao_os_automaticos(self):
        v = p.valores({}, quadro_3d.configuracao(), 3)
        self.assertEqual(v["QuadroBarramento"], quadro.PENTE)
        self.assertEqual((v["QuadroFileiras"], v["QuadroLargura"], v["QuadroDisjuntorGeral"]), (0, 0.0, 0))
        self.assertEqual((v["QuadroReservas"], v["QuadroIDR"], v["QuadroDPS"]), (3, False, False))
        self.assertEqual(set(v), {e["propriedade"] for e in p.ENTRADAS})

    def test_ida_e_volta(self):
        base = p.valores({}, quadro_3d.configuracao(), 0)
        novo = dict(base, QuadroBarramento=quadro.ESPINHA, QuadroFileiras=4, QuadroLargura=600.0, QuadroPorta="Com visor",
                    QuadroIDR=True, QuadroDisjuntorGeral=63, QuadroReservas=5)
        m = p.mudancas(base, novo)
        self.assertEqual(m, {"config": {"fileiras": 4, "largura": 600.0, "porta": "Com visor"}, "reservas": 5,
                             "campos": {"tipo_barramento": quadro.ESPINHA, "IDR": "S",
                                        "corrente_nominal_disjuntor": "63"}})
        config = quadro_3d.configuracao(m["config"])
        self.assertEqual(p.valores(m["campos"], config, 5), novo)

    def test_voltar_ao_automatico_limpa_o_campo(self):
        antes = p.valores({"corrente_nominal_disjuntor": "63", "IDR": "S"}, quadro_3d.configuracao(), 0)
        m = p.mudancas(antes, dict(antes, QuadroDisjuntorGeral=0, QuadroIDR=False))
        self.assertEqual(m["campos"], {"corrente_nominal_disjuntor": "", "IDR": "N"})
        self.assertIsNone(m["reservas"])

    def test_nada_mudou(self):
        v = p.valores({"DPS": "sim"}, quadro_3d.configuracao(), 0)
        self.assertEqual(p.mudancas(v, dict(v)), {"config": {}, "campos": {}, "reservas": None})

    def test_valor_negativo_vale_automatico(self):
        v = p.valores({}, quadro_3d.configuracao(), 0)
        self.assertEqual(p.mudancas(v, dict(v, QuadroFileiras=-2, QuadroReservas=-1)),
                         {"config": {}, "campos": {}, "reservas": None})

    def test_assinatura_muda_com_o_circuito_e_com_a_montagem(self):
        c = [{"N_circuito": "1", "Disjuntor": "16"}]
        a = p.assinatura({"IDR": ""}, c, quadro_3d.configuracao())
        self.assertEqual(a, p.assinatura({"IDR": ""}, [dict(c[0])], quadro_3d.configuracao()))
        self.assertNotEqual(a, p.assinatura({"IDR": ""}, [dict(c[0], Disjuntor="20")], quadro_3d.configuracao()))
        self.assertNotEqual(a, p.assinatura({"IDR": ""}, c, quadro_3d.configuracao({"fileiras": 3})))


class Temporizador:
    def __init__(self):
        self.iniciado, self.funcao = 0, None
        self.timeout = types.SimpleNamespace(connect=lambda f: setattr(self, "funcao", f))

    def setSingleShot(self, valor):
        pass

    def start(self, ms):
        self.iniciado += 1


MODULO = "freecad.Circuits.UI.observador_quadros"


class TestObservador(unittest.TestCase):
    def setUp(self):
        falsos = {n: mock.MagicMock(name=n) for n in ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")}
        falsos["FreeCAD"].ParamGet.return_value.GetBool.return_value = True
        falsos["freecad.Circuits.qt"] = types.SimpleNamespace(QtCore=types.SimpleNamespace(QTimer=Temporizador),
                                                              QtWidgets=mock.MagicMock())
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        sys.modules.pop(MODULO, None)
        self.m = importlib.import_module(MODULO)
        self.servico = types.SimpleNamespace(
            ATUALIZANDO=False, PROPRIEDADES=p.PROPRIEDADES, atualizar=mock.Mock(),
            quadro_da_folha=lambda o: getattr(o, "folha", None), eh_simbolo=lambda o: getattr(o, "simbolo", False))
        self.m.quadro_parametrico = self.servico
        self.doc = types.SimpleNamespace(Name="D", getObject=lambda n: self.simbolo)
        self.m.App.getDocument.return_value = self.doc
        self.simbolo = types.SimpleNamespace(Name="Ponto", State=[], simbolo=True, Document=self.doc)
        self.obs = self.m.ObservadorQuadros()

    def tearDown(self):
        sys.modules.pop(MODULO, None)
        self.patch.stop()

    def test_propriedade_do_simbolo_vai_para_a_planilha(self):
        self.obs.slotChangedObject(self.simbolo, "QuadroFileiras")
        self.obs.temporizador.funcao()
        self.servico.atualizar.assert_called_once_with(self.doc, {"Ponto"}, set(), False)

    def test_celula_da_planilha_vai_para_o_simbolo(self):
        folha = types.SimpleNamespace(Name="Circ", State=[], folha="Quadro", Document=self.doc)
        self.obs.slotChangedObject(folha, "cells")
        self.obs.temporizador.funcao()
        self.servico.atualizar.assert_called_once_with(self.doc, set(), {"Quadro"}, False)

    def test_ao_desfazer_a_planilha_manda(self):
        self.obs.slotChangedObject(self.simbolo, "QuadroFileiras")
        self.obs.slotUndoDocument(self.doc)
        self.obs.temporizador.funcao()
        self.assertTrue(self.servico.atualizar.call_args.args[3])

    def test_quadro_de_projeto_antigo_ganha_as_propriedades_ao_ser_selecionado(self):
        self.servico.sem_propriedades = lambda o: True
        self.servico.sincronizar = mock.Mock()
        self.obs.addSelection("D", "Ponto", "", (0, 0, 0))
        self.servico.sincronizar.assert_not_called()  # não mexe no documento dentro do evento da seleção
        self.obs.temporizador.funcao()
        self.servico.sincronizar.assert_called_once_with(self.simbolo)
        self.servico.atualizar.assert_not_called()

    def test_ignora_o_resto(self):
        self.obs.slotChangedObject(self.simbolo, "Label")
        self.obs.slotChangedObject(types.SimpleNamespace(Name="X", State=[], Document=self.doc), "cells")
        self.obs.slotChangedObject(types.SimpleNamespace(Name="P", State=["Restore"], simbolo=True, Document=self.doc),
                                   "QuadroFileiras")
        self.servico.ATUALIZANDO = True
        self.obs.slotChangedObject(self.simbolo, "QuadroFileiras")
        self.assertEqual(self.obs.temporizador.iniciado, 0)

    def test_ignora_as_celulas_lidas_ao_abrir_o_arquivo(self):
        abrindo = types.SimpleNamespace(Name="D", Restoring=True)
        self.obs.slotChangedObject(types.SimpleNamespace(Name="Q", State=[], folha="Q", Document=abrindo), "cells")
        self.assertEqual(self.obs.temporizador.iniciado, 0)

    def test_espera_o_comando_acabar(self):
        self.obs.slotChangedObject(self.simbolo, "QuadroFileiras")
        with mock.patch.object(self.m.andamento, "rodando", return_value=True):
            self.obs.temporizador.funcao()
        self.servico.atualizar.assert_not_called()
        self.obs.temporizador.funcao()
        self.servico.atualizar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
