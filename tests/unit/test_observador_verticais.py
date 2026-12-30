"""Atualização automática das subidas e descidas ao editar um eletroduto (UI/observador_verticais.py)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")


class Temporizador:
    def __init__(self):
        self.iniciado, self.funcao = 0, None
        self.timeout = types.SimpleNamespace(connect=lambda f: setattr(self, "funcao", f))

    def setSingleShot(self, valor):
        pass

    def start(self, ms):
        self.iniciado += 1


class TestObservador(unittest.TestCase):
    def setUp(self):
        falsos = {n: mock.MagicMock(name=n) for n in MODULOS}
        falsos["FreeCAD"].ParamGet.return_value.GetBool.return_value = True
        qt = types.SimpleNamespace(QtCore=types.SimpleNamespace(QTimer=Temporizador), QtWidgets=mock.MagicMock())
        falsos["freecad.Circuits.qt"] = qt
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        for nome in ("freecad.Circuits.UI.observador_verticais",):
            sys.modules.pop(nome, None)
        self.m = importlib.import_module("freecad.Circuits.UI.observador_verticais")
        self.planta = types.SimpleNamespace(ATUALIZANDO=False, ULTIMA_ATUALIZACAO=0.0, GRAVANDO_INSTALACAO=False,
                                            atualizar_depois_de_editar=mock.Mock())
        self.m.eletrodutos_planta = self.planta
        self.m.rede = types.SimpleNamespace(eh_eletroduto=lambda obj: getattr(obj, "eletroduto", False))
        self.obs = self.m.ObservadorVerticais()
        self.eletroduto = types.SimpleNamespace(State=[], eletroduto=True, Document=types.SimpleNamespace(Name="D"))

    def tearDown(self):
        sys.modules.pop("freecad.Circuits.UI.observador_verticais", None)
        self.patch.stop()

    def test_altura_mudada_agenda_e_atualiza(self):
        self.obs.slotChangedObject(self.eletroduto, "AlturasTrechos")
        self.assertEqual(self.obs.temporizador.iniciado, 1)
        self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_called_once()

    def test_fiacao_movida_a_mao_so_refaz_a_chamada_dela(self):
        fiacao = self.m.fiacao_planta = types.SimpleNamespace(DESENHO="DesenhoFiacao", acompanhar=mock.Mock())
        obj = types.SimpleNamespace(State=[], Name="F1", DesenhoFiacao="{}", Document=types.SimpleNamespace(Name="D"))
        self.obs.slotChangedObject(obj, "Shape")
        self.assertEqual(self.obs.temporizador.iniciado, 0)
        self.obs.slotChangedObject(obj, "Placement")
        self.assertEqual(self.obs.temporizador.iniciado, 1)
        modulo = "freecad.Circuits.UI.dialogs.ComponentInserter"
        modo = types.SimpleNamespace(ComponentInsertionMode=types.SimpleNamespace(
            _active_instance=types.SimpleNamespace(obj=obj)))
        with mock.patch.dict(sys.modules, {modulo: modo}):
            self.obs.temporizador.funcao()  # ainda segue o cursor
            fiacao.acompanhar.assert_not_called()
            modo.ComponentInsertionMode._active_instance = None
            self.obs.temporizador.funcao()
        self.assertEqual(fiacao.acompanhar.call_args[0][1], {"F1"})
        self.planta.atualizar_depois_de_editar.assert_not_called()

    def test_ignora_o_que_o_desfazer_muda(self):
        """O passo automático também se desfaz: refazê-lo prenderia o Ctrl+Z e apagaria o Refazer."""
        self.eletroduto.Document.Transacting = True
        self.obs.slotChangedObject(self.eletroduto, "Altura3D")
        self.assertEqual(self.obs.temporizador.iniciado, 0)
        self.eletroduto.Document.Transacting = False
        self.obs.slotChangedObject(self.eletroduto, "Altura3D")
        self.assertEqual(self.obs.temporizador.iniciado, 1)

    def test_regravar_o_mesmo_valor_nao_e_mudanca(self):
        """Ao abrir o arquivo, o Draft regrava o Placement de cada linha: o projeto inteiro era refeito."""
        obj = self.eletroduto
        obj.Name, obj.Placement, obj.Altura3D = "Wire", (1, 2, 3), 2800.0
        self.obs.slotBeforeChangeObject(obj, "Placement")
        self.obs.slotChangedObject(obj, "Placement")
        self.assertEqual(self.obs.temporizador.iniciado, 0)
        self.obs.slotBeforeChangeObject(obj, "Altura3D")
        obj.Altura3D = 2700.0
        self.obs.slotChangedObject(obj, "Altura3D")
        self.assertEqual(self.obs.temporizador.iniciado, 1)

    def test_ignora_o_arquivo_sendo_aberto(self):
        self.eletroduto.Document.Restoring = True
        self.obs.slotChangedObject(self.eletroduto, "Points")
        self.assertEqual(self.obs.temporizador.iniciado, 0)

    def test_ignora_o_que_nao_interessa(self):
        self.obs.slotChangedObject(self.eletroduto, "Label")
        self.obs.slotChangedObject(types.SimpleNamespace(State=[], eletroduto=False), "Altura3D")
        self.obs.slotChangedObject(types.SimpleNamespace(State=["Restore"], eletroduto=True), "Altura3D")
        self.planta.ATUALIZANDO = True
        self.obs.slotChangedObject(self.eletroduto, "Altura3D")
        self.assertEqual(self.obs.temporizador.iniciado, 0)

    def test_nao_repete_o_que_o_comando_ja_atualizou(self):
        self.obs.slotChangedObject(self.eletroduto, "Points")
        self.planta.ULTIMA_ATUALIZACAO = self.obs.mudou_em + 1
        self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_not_called()

    def test_no_meio_de_um_comando_espera_ele_terminar(self):
        # o temporizador pode disparar dentro do comando: criar objetos processa os eventos da interface
        self.obs.slotChangedObject(self.eletroduto, "Altura3D")
        self.planta.ATUALIZANDO = True
        self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_not_called()
        self.assertEqual(self.obs.temporizador.iniciado, 2)
        self.planta.ATUALIZANDO = False
        self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_called_once()  # a mudança do usuário não se perde

    def test_com_um_comando_da_bancada_rodando_espera(self):
        with self.m.andamento.comando():
            self.obs.slotChangedObject(self.eletroduto, "Altura3D")  # a mudança conta
            self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_not_called()
        self.obs.temporizador.funcao()
        self.planta.atualizar_depois_de_editar.assert_called_once()

    def test_instalacao_trocada_a_mao_leva_a_altura_e_so_entao_refaz(self):
        self.eletroduto.Name = "Wire"
        alturas = {"Wire": [2800.0]}

        def aplicar_estilo(obj, pela_instalacao=False):
            self.assertTrue(pela_instalacao)
            self.assertTrue(self.planta.ATUALIZANDO)  # o que muda aqui não volta para o observador
            alturas[obj.Name] = [-50.0]

        self.planta.aplicar_estilo = mock.Mock(side_effect=aplicar_estilo)
        self.m.rede.alturas_do_eletroduto = lambda obj: list(alturas[obj.Name])
        doc = mock.MagicMock(getObject=lambda nome: self.eletroduto)
        self.m.App.getDocument = lambda nome: doc
        self.obs.slotChangedObject(self.eletroduto, "Instalacao")
        self.obs.temporizador.funcao()
        self.planta.aplicar_estilo.assert_called_once()
        self.assertFalse(self.planta.ATUALIZANDO)
        self.planta.atualizar_depois_de_editar.assert_called_once()  # a altura mudou: refaz 3D e símbolos
        # já na altura da instalação: só o estilo, sem refazer o resto
        self.planta.atualizar_depois_de_editar.reset_mock()
        self.planta.aplicar_estilo = mock.Mock()
        self.obs.slotChangedObject(self.eletroduto, "Instalacao")
        self.obs.temporizador.funcao()
        self.planta.aplicar_estilo.assert_called_once()
        self.planta.atualizar_depois_de_editar.assert_not_called()

    def test_instalacao_gravada_pela_bancada_nao_e_troca_a_mao(self):
        self.planta.GRAVANDO_INSTALACAO = True  # marcar, ou a instalação seguindo a altura
        self.obs.slotChangedObject(self.eletroduto, "Instalacao")
        self.assertEqual((self.obs.temporizador.iniciado, self.obs.instalacao), (0, set()))


if __name__ == "__main__":
    unittest.main()
