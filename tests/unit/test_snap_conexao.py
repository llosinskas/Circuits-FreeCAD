"""Snap especial de ligação: a linha do Draft prende na caixa do símbolo (UI/snap_conexao.py)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)


RECARREGAR = ("freecad.Circuits.UI.snap_conexao", "freecad.Circuits.services.bandejas",
              "freecad.Circuits.services.pavimentos")


class Vetor:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z

    def __eq__(self, outro):
        return isinstance(outro, Vetor) and (self.x, self.y, self.z) == (outro.x, outro.y, outro.z)

    def __repr__(self):
        return f"Vetor({self.x}, {self.y}, {self.z})"


class Colocacao:
    def __init__(self, x, y):
        self.Base = Vetor(x, y)

    def multVec(self, p):
        return Vetor(self.Base.x + p.x, self.Base.y + p.y, p.z)


class Snapper:
    def __init__(self, documento):
        self.snapInfo, self.tracker, self.trackLine, self.selectMode = None, mock.Mock(), None, False
        self.mk = {"special": "marca especial"}
        self.cursor, self.spoint, self.running, self.lastSnappedObject = None, None, True, None
        self.chamadas_originais = 0
        self.radius = 60.0  # o raio de snap do Draft (snapRange, em pixels) em mm no zoom atual
        self.documento = documento
        self.active_snaps, self.alvo = ["Lock", "Near", "Endpoint"], None

    def isEnabled(self, nome):
        return "Lock" in self.active_snaps and nome in self.active_snaps

    def save_snap_state(self):
        self.gravados = list(self.active_snaps)

    def snapToSpecials(self, obj, lastpoint=None, eline=None):
        return ["especial do Draft"]

    def snapToObject(self, lastpoint, active, constrain, eline, point):
        self.chamadas_originais += 1
        if self.alvo is not None:
            self.especiais = self.snapToSpecials(self.alvo)
        return "ponto do Draft"

    def snap(self, screenpos, lastpoint=None, active=True, constrain=False, noTracker=False):
        self.snapInfo = self.sob_o_cursor[0]
        return self.snapToObject(lastpoint, active, constrain, None, None)

    def toWP(self, p):
        return p

    def cstr(self, lastpoint, constrain, p):
        return p

    def setCursor(self, nome):
        self.cursor = nome

    def setArchDims(self, a, b):
        pass


class TestSnapConexao(unittest.TestCase):
    def setUp(self):
        self.app = mock.MagicMock(name="FreeCAD")
        self.app.Vector = Vetor
        self.app.ParamGet.return_value.GetBool.return_value = True
        self.app.ParamGet.return_value.GetInt.return_value = 8
        self.patch = mock.patch.dict(sys.modules, {"FreeCAD": self.app, "FreeCADGui": mock.MagicMock(),
                                                   "Draft": mock.MagicMock(), "Part": mock.MagicMock()})
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.m = importlib.import_module("freecad.Circuits.UI.snap_conexao")
        self.tomada = types.SimpleNamespace(Name="T1", Proxy=types.SimpleNamespace(Type="Ponto"),
                                            SnapPoints=[Vetor()], Placement=Colocacao(1000, 2000))
        self.linha = types.SimpleNamespace(Name="Wire", Proxy=types.SimpleNamespace(Type="Wire"),
                                           Placement=Colocacao(0, 0))
        objetos = {"T1": self.tomada, "Wire": self.linha}
        self.calha = types.SimpleNamespace(Name="Calha", Proxy=types.SimpleNamespace(Type="Wire"),
                                           TipoBandeja="eletrocalha_perfurada", Points=[Vetor(0, 5000), Vetor(8000, 5000)],
                                           Placement=Colocacao(0, 0), Largura=300.0, Aba=50.0, AlturaBandeja=2800.0)
        self.contorno = types.SimpleNamespace(Name="Contorno", contorno_bandejas_de="Térreo",
                                              Document=types.SimpleNamespace(Objects=[self.calha]))
        objetos.update(Calha=self.calha, Contorno=self.contorno)
        self.app.ActiveDocument.getObject.side_effect = objetos.get
        self.snapper = Snapper(None)
        self.assertTrue(self.m.instalar(self.snapper))

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def cursor_sobre(self, nome, x, y):
        self.snapper.snapInfo = {"Object": nome, "x": x, "y": y, "z": 0.0, "Component": "Edge3"}

    def test_cursor_perto_da_ligacao_prende_na_caixa(self):
        self.cursor_sobre("T1", 1030, 2040)
        ponto = self.snapper.snapToObject(None, True, False, None, None)
        self.assertEqual(ponto, Vetor(1000, 2000, 0))
        self.assertEqual((self.snapper.cursor, self.snapper.chamadas_originais), ("special", 0))
        self.snapper.tracker.setMarker.assert_called_once_with("marca especial")
        self.assertIs(self.snapper.lastSnappedObject, self.tomada)

    def test_cursor_sobre_o_simbolo_longe_da_ligacao_nao_puxa(self):
        self.cursor_sobre("T1", 1120, 2080)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")
        self.assertEqual(self.snapper.snapToSpecials(self.tomada, None, None), [])  # nem pelo especial do Draft
        self.snapper.radius = 200.0  # zoom afastado: os mesmos pixels são mais mm
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), Vetor(1000, 2000, 0))

    def test_outros_objetos_e_snap_passivo_seguem_o_draft(self):
        self.cursor_sobre("Wire", 10, 0)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")
        self.cursor_sobre("T1", 1010, 2000)
        self.assertEqual(self.snapper.snapToObject(None, False, False, None, None), "ponto do Draft")

    def _pilha(self, *itens):
        """O que está sob o cursor, do mais perto da câmera ao mais longe."""
        infos = [{"Object": nome, "x": x, "y": y, "z": z, "Component": "Edge1"} for nome, x, y, z in itens]
        self.snapper.sob_o_cursor = infos
        self.vista = mock.Mock()
        self.vista.getObjectsInfo.return_value = infos
        self.vista.getPointOnViewport.side_effect = lambda p: (300 + (p.x - 1000) / 10, 200 + (p.y - 2000) / 10)
        self.m._vista = lambda: self.vista

    def test_parede_por_cima_nao_esconde_o_simbolo(self):
        self._pilha(("Wire", 1010, 2000, 2800), ("Wire", 1010, 2000, 0), ("T1", 1010, 2000, 2))
        self.assertEqual(self.snapper.snap([300, 200]), Vetor(1000, 2000, 0))
        self.vista.getObjectsInfo.assert_called_once_with((300, 200))
        self.assertIs(self.snapper.lastSnappedObject, self.tomada)
        self.assertEqual(self.snapper.snap((310, 200)), "ponto do Draft")  # além do raio

    def test_parede_por_cima_na_vista_inclinada_vale_o_ponto_no_simbolo(self):
        self._pilha(("Wire", 4000, 5000, 2800), ("T1", 1010, 2000, 2))
        self.assertEqual(self.snapper.snap((300, 200)), Vetor(1000, 2000, 0))

    def test_distancia_na_tela_e_nao_do_traco_sob_o_cursor(self):
        """O FreeCAD devolve o ponto de um traço do símbolo, que pode ser a outra ponta dele."""
        self._pilha(("T1", 1120, 1950, 2))
        self.assertEqual(self.snapper.snap((305, 204)), Vetor(1000, 2000, 0))
        self._pilha(("T1", 1000, 2000, 2))
        self.assertEqual(self.snapper.snap((306, 206)), "ponto do Draft")

    def test_entre_os_encobertos_o_simbolo_mais_perto_e_antes_da_eletrocalha(self):
        self.linha.Proxy.Type, self.linha.SnapPoints, self.linha.Placement = "Switch", [Vetor()], Colocacao(1050, 2000)
        self._pilha(("Parede", 1010, 2000, 2800), ("Calha", 3000, 5100, 5), ("Wire", 1010, 2000, 2), ("T1", 1010, 2000, 2))
        self.assertEqual(self.snapper.snap((300, 200)), Vetor(1000, 2000, 0))
        self._pilha(("Parede", 3000, 5100, 2800), ("Calha", 3000, 5100, 5))
        self.assertEqual(self.snapper.snap((300, 200)), Vetor(3000, 5150, 0))

    def test_encoberto_respeita_os_botoes(self):
        self._preferencias(SnapSimbolos=False)
        self._pilha(("Wire", 1010, 2000, 2800), ("T1", 1010, 2000, 2))
        self.assertEqual(self.snapper.snap((300, 200)), "ponto do Draft")
        self._preferencias(SnapConexao=False)
        self.snapper.snap((300, 200))
        self.assertEqual(self.vista.getObjectsInfo.call_count, 1)  # desligado, nem procura

    def test_preferencia_desliga(self):
        self.app.ParamGet.return_value.GetBool.return_value = False
        self.cursor_sobre("T1", 1010, 2000)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")

    def test_o_cadeado_desliga_tambem_os_componentes(self):
        self.snapper.active_snaps.remove("Lock")
        self.cursor_sobre("T1", 1010, 2000)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")

    def _preferencias(self, **valores):
        self.app.ParamGet.return_value.GetBool.side_effect = lambda nome, padrao: valores.get(nome, padrao)

    def test_so_simbolos_ou_so_eletrocalhas(self):
        self._preferencias(SnapEletrocalhas=False)
        self.cursor_sobre("Calha", 3000, 5100)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")
        self.cursor_sobre("T1", 1010, 2000)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), Vetor(1000, 2000, 0))
        self._preferencias(SnapSimbolos=False)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")

    def test_escolher_os_tipos_liga_e_desliga_o_botao(self):
        gravar = self.app.ParamGet.return_value.SetBool
        self.m.ligar_tipos(True, False)
        self.assertEqual([c.args for c in gravar.mock_calls],
                         [("SnapSimbolos", True), ("SnapEletrocalhas", False), ("SnapConexao", True)])
        gravar.reset_mock()
        self.m.ligar_tipos(False, False)  # nenhum: desliga o botão, que ao voltar liga os dois
        self.assertEqual([c.args for c in gravar.mock_calls],
                         [("SnapSimbolos", True), ("SnapEletrocalhas", True), ("SnapConexao", False)])

    def test_com_o_proximo_desligado_nada_prende_alem_do_raio(self):
        """O Draft prenderia na extremidade a qualquer distância; o ponto livre entra como candidato no raio."""
        self.snapper.alvo = self.linha
        self.cursor_sobre("Wire", 10, 20)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")
        self.assertEqual(self.snapper.especiais, ["especial do Draft"])  # Próximo ligado: ele já segura o ponto
        self.snapper.active_snaps.remove("Near")
        self.snapper.tracker.reset_mock()
        self.snapper.snapToObject(None, True, False, None, "ponto do Draft")
        self.assertEqual(self.snapper.especiais,
                         ["especial do Draft", [Vetor(10, 20, 60.0), "passive", "ponto do Draft"]])
        self.snapper.tracker.off.assert_called_once_with()  # ponto livre: sem marcador

    def test_raio_em_pixels_e_o_do_draft(self):
        self.app.ParamGet.return_value.GetInt.return_value = 12
        self.assertEqual(self.m.raio_px(), 12)
        self.app.ParamGet.assert_called_with("User parameter:BaseApp/Preferences/Mod/Draft")
        self.app.ParamGet.return_value.GetInt.assert_called_with("snapRange", 8)
        self.m.mudar_raio(99)
        self.app.ParamGet.return_value.SetInt.assert_called_with("snapRange", self.m.RAIO_MAXIMO)

    def test_mudar_os_snaps_do_draft_grava_e_acerta_os_botoes(self):
        acao = mock.Mock()
        self.m.Gui.Command.get.return_value.getAction.return_value = [acao]
        self.m.ligar_draft({"Endpoint": False, "Midpoint": True}, self.snapper)
        self.assertEqual(sorted(self.snapper.gravados), ["Lock", "Midpoint", "Near"])
        self.assertEqual([c.args for c in acao.setChecked.mock_calls], [(False,), (True,)])

    def test_o_especial_do_draft_ignora_so_os_simbolos(self):
        self.app.ParamGet.return_value.GetBool.return_value = False
        self.assertEqual(self.snapper.snapToSpecials(self.tomada, None, None), [])
        self.assertEqual(self.snapper.snapToSpecials(self.linha), ["especial do Draft"])

    def test_ligar_grava_a_preferencia(self):
        self.m.ligar(False)
        self.app.ParamGet.return_value.SetBool.assert_called_once_with("SnapConexao", False)

    def test_sobre_a_eletrocalha_prende_na_borda_do_lado_do_cursor(self):
        self.cursor_sobre("Calha", 3000, 5100)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), Vetor(3000, 5150, 0))
        self.cursor_sobre("Calha", 3000, 4900)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), Vetor(3000, 4850, 0))
        self.assertEqual(self.snapper.cursor, "special")

    def test_no_centro_da_eletrocalha_nao_puxa_para_a_borda(self):
        self.cursor_sobre("Calha", 3000, 5010)  # a 140 mm da borda, com o raio em 60 mm
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")
        self.cursor_sobre("Contorno", 3000, 5230)  # fora, a 80 mm da borda
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")

    def test_contorno_em_linha_dupla_acha_a_eletrocalha(self):
        self.cursor_sobre("Contorno", 6000, 5148)
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), Vetor(6000, 5150, 0))
        self.cursor_sobre("Contorno", 6000, 9000)  # longe de todas: segue o Draft
        self.assertEqual(self.snapper.snapToObject(None, True, False, None, None), "ponto do Draft")

    def test_tomada_antiga_em_sketch_e_instalar_uma_vez(self):
        sketch = types.SimpleNamespace(tipo="tomada", Placement=Colocacao(5, 6))
        self.assertEqual(self.m.pontos_de_ligacao(sketch), [Vetor(5, 6)])
        self.assertFalse(self.m.instalar(self.snapper))  # já instalado


if __name__ == "__main__":
    unittest.main()
