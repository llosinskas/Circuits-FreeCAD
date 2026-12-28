"""Conferência dos circuitos no documento: seleção, desenho, atualização e limpeza (FreeCAD simulado)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

# pivy também: o Python do FreeCAD tem o de verdade, que derruba o processo sem o FreeCAD aberto
MODULOS_FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Sketcher", "Spreadsheet", "pivy")
SERVICOS = tuple(f"freecad.Circuits.services.{n}" for n in (
    "conferencia", "identificacao", "circuitos", "rede", "alinhamento", "planilhas", "tomadas", "documento", "pavimentos"))


def ponto(nome, x, circuito="1", simbolo="tomada_baixa", quadro="", visivel=True, **props):
    base = types.SimpleNamespace(x=float(x), y=0.0, z=0.0)
    return types.SimpleNamespace(
        Name=nome, Label=nome, Simbolo=simbolo, Circuito=circuito, Quadro=quadro, Comando="", Potencia=600.0,
        Tamanho=200.0, Altura3D=300.0, Ligacao="F+N", Descricao=nome, Planilha="", Pavimento="",
        Proxy=types.SimpleNamespace(Type="Ponto"), Placement=types.SimpleNamespace(Base=base),
        ViewObject=types.SimpleNamespace(Visibility=visivel), **props)


class Documento:
    """Documento mínimo: guarda os objetos criados, com ``addProperty`` e grupos."""

    def __init__(self, *objetos):
        self.Objects = list(objetos)
        self.transacoes = []

    def getObject(self, nome):
        return next((o for o in self.Objects if o.Name == nome), None)

    def addObject(self, tipo, nome):
        obj = types.SimpleNamespace(Name=f"{nome}{len(self.Objects)}", Label=nome, TypeId=tipo, Group=[],
                                    ViewObject=mock.MagicMock())
        obj.addProperty = lambda tipo, nome, *a: setattr(obj, nome, "")
        obj.setEditorMode = lambda *a: None
        obj.addObject = lambda filho: obj.Group.append(filho)
        self.Objects.append(obj)
        return obj

    def removeObject(self, nome):
        self.Objects = [o for o in self.Objects if o.Name != nome]

    def recompute(self):
        pass


class TestConferencia(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in MODULOS_FREECAD})
        self.patch.start()
        for nome in SERVICOS:
            sys.modules.pop(nome, None)
        self.servico = importlib.import_module("freecad.Circuits.services.conferencia")
        self.servico.planilhas.listar_quadros = lambda doc: []
        self.servico.pavimentos.pavimento_do_objeto = lambda doc, obj: None

        def texto(linhas, placement=None, height=0):
            obj = self.doc.addObject("App::FeaturePython", "Texto")
            obj.Text = linhas
            return obj
        self.servico.Draft.make_text = texto
        self.quadro = ponto("QD1", 0, "", "quadro_distribuicao")
        self.doc = Documento(self.quadro, ponto("T1", 3000), ponto("T2", 6000, "2"), ponto("X", 9000, ""))

    def tearDown(self):
        for nome in SERVICOS:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def linhas(self):
        return [o for o in self.doc.Objects if o.TypeId == "Part::Feature"] if all(
            hasattr(o, "TypeId") for o in self.doc.Objects) else [
            o for o in self.doc.Objects if getattr(o, "TypeId", "") == "Part::Feature"]

    def textos(self):
        return sorted(o.Text[0] for o in self.doc.Objects if hasattr(o, "Text"))

    def test_conferir_desenha_um_objeto_por_circuito_e_um_dos_sem_circuito(self):
        resultado = self.servico.conferir(self.doc)
        self.assertEqual([o.Label for o in self.linhas()], ["C1", "C2", "Sem circuito"])
        self.assertEqual(self.textos(), ["C1 · 1 ponto · 600 VA", "C2 · 1 ponto · 600 VA", "sem circuito"])
        self.assertEqual((resultado["quantidade"], resultado["circuitos"]), (2, "C1, C2"))
        self.assertEqual(resultado["pendencias"], ["1 elemento sem circuito (círculo vermelho): X."])
        self.assertTrue(self.servico.existe(self.doc))

    def test_repetir_substitui_e_remover_apaga_tudo(self):
        self.servico.conferir(self.doc)
        self.servico.conferir(self.doc)
        self.assertEqual(len(self.linhas()), 3)
        self.assertTrue(self.servico.remover(self.doc))
        self.assertEqual([o.Name for o in self.doc.Objects], ["QD1", "T1", "T2", "X"])
        self.assertFalse(self.servico.existe(self.doc))
        self.assertFalse(self.servico.remover(self.doc))

    def test_selecao_de_um_ponto_mostra_so_o_circuito_dele(self):
        filtro = self.servico.filtro_da_selecao(self.doc, [self.doc.getObject("T2")])
        self.assertEqual(filtro, {"chaves": [["QD1", "2"]], "pavimentos": []})
        resultado = self.servico.conferir(self.doc, filtro)
        self.assertEqual([o.Label for o in self.linhas()], ["C2"])
        self.assertEqual((resultado["circuitos"], resultado["pendencias"]), ("C2", []))

    def test_selecao_do_quadro_mostra_os_circuitos_dele_e_da_linha_o_circuito_dela(self):
        self.assertEqual(self.servico.filtro_da_selecao(self.doc, [self.quadro])["chaves"], [["QD1", "1"], ["QD1", "2"]])
        self.servico.conferir(self.doc)
        self.assertEqual(self.servico.filtro_da_selecao(self.doc, [self.linhas()[1]])["chaves"], [["QD1", "2"]])

    def test_quadros_pela_sigla_e_pelo_nome_se_a_sigla_se_repete(self):
        self.quadro.Label = "Quadro001"
        self.quadro.Descricao = "QD1"
        outro = ponto("Quadro002", 9500, "", "quadro_distribuicao")
        outro.Descricao = "QD2"
        self.doc.Objects.append(outro)
        self.doc.getObject("T2").Quadro = "QD2"
        self.doc.getObject("T1").Quadro = "QD1"
        self.assertEqual(self.servico.conferir(self.doc)["circuitos"], "QD1: C1; QD2: C2")
        self.assertIn("QD1 C1", [o.Label for o in self.linhas()])
        self.quadro.Descricao = outro.Descricao = "QD"  # os dois com a sigla que o símbolo traz
        self.doc.getObject("T2").Quadro = "Quadro002"
        self.doc.getObject("T1").Quadro = "Quadro001"
        self.assertEqual(self.servico.conferir(self.doc)["circuitos"], "Quadro001: C1; Quadro002: C2")

    def test_selecao_sem_nada_eletrico_e_como_nenhuma(self):
        parede = types.SimpleNamespace(Name="Wall", Label="Parede")
        self.assertIsNone(self.servico.filtro_da_selecao(self.doc, [parede]))
        self.assertIsNone(self.servico.filtro_da_selecao(self.doc, [self.doc.getObject("X")]))

    def test_atualizar_so_com_a_conferencia_desenhada_e_com_o_mesmo_filtro(self):
        self.servico.atualizar(self.doc)
        self.assertEqual(self.linhas(), [])
        self.servico.conferir(self.doc, {"chaves": [["QD1", "1"]], "pavimentos": []})
        self.doc.getObject("X").Circuito = "1"
        self.servico.atualizar(self.doc)
        self.assertEqual(self.textos(), ["C1 · 2 pontos · 1200 VA"])

    def test_definir_circuito_refaz_as_linhas(self):
        self.servico.conferir(self.doc)
        identificacao = importlib.import_module("freecad.Circuits.services.identificacao")
        identificacao.atualizar_anotacao(self.doc)
        self.doc.getObject("X").Circuito = "2"
        identificacao.atualizar_anotacao(self.doc)
        self.assertEqual(self.textos(), ["C1 · 1 ponto · 600 VA", "C2 · 2 pontos · 1200 VA"])

    def test_definir_circuito_refaz_a_fiacao_dos_eletrodutos(self):
        identificacao = importlib.import_module("freecad.Circuits.services.identificacao")
        roteamento = mock.Mock()
        with mock.patch.dict(sys.modules, {"freecad.Circuits.services.roteamento": roteamento}):
            identificacao.atualizar_anotacao(self.doc)
        roteamento.atualizar_fios.assert_called_once_with(self.doc)

    def test_pavimento_escondido_nao_e_desenhado(self):
        pavs = {n: types.SimpleNamespace(Label=n, ViewObject=types.SimpleNamespace(Visibility=True))
                for n in ("Térreo", "Superior")}
        self.servico.pavimentos.pavimento_do_objeto = lambda doc, obj: pavs["Superior" if obj.Name == "T2" else "Térreo"]
        self.doc.getObject("T2").ViewObject.Visibility = False
        resultado = self.servico.conferir(self.doc)
        self.assertEqual([o.Label for o in self.linhas()], ["C1 - Térreo", "Sem circuito - Térreo"])
        self.assertEqual(resultado["escondidos"], ["Superior"])

    def test_pavimento_selecionado_so_tem_as_pendencias_dele(self):
        self.doc.Objects.append(ponto("Y", 1000, ""))
        pavs = {n: types.SimpleNamespace(Name=n, Label=n, AlturaPavimento=3000.0) for n in ("Térreo", "Superior")}
        self.servico.pavimentos.pavimento_do_objeto = lambda doc, obj: pavs["Superior" if obj.Name == "Y" else "Térreo"]
        filtro = self.servico.filtro_da_selecao(self.doc, [pavs["Superior"]])
        self.assertEqual(filtro, {"chaves": [], "pavimentos": ["Superior"]})
        resultado = self.servico.conferir(self.doc, filtro)
        self.assertEqual(([o.Label for o in self.linhas()], resultado["pendencias"]),
                         (["Sem circuito - Superior"], ["1 elemento sem circuito (círculo vermelho): Y."]))

    def test_reservas_da_planilha_nao_sao_pendencia(self):
        planilha = types.SimpleNamespace(Name="Quadro", Label="Quadro QD1")
        self.quadro.Planilha = "Quadro"
        self.doc.Objects.append(planilha)
        self.servico.planilhas.ler_circuitos = lambda quadro: [
            {"N_circuito": "1", "Destino": "Tomadas"}, {"N_circuito": "2", "Destino": "x"},
            {"N_circuito": "3", "Destino": "Reserva"}, {"N_circuito": "4", "Destino": "Chuveiro"}]
        self.doc.removeObject("X")
        self.assertEqual(self.servico.conferir(self.doc)["pendencias"],
                         ["QD1: C4 está na planilha de circuitos e não tem elemento na planta."])

    def test_planta_vazia(self):
        self.doc = Documento(self.quadro)
        resultado = self.servico.conferir(self.doc)
        self.assertEqual((resultado["elementos"], resultado["desenhou"], self.servico.existe(self.doc)), (0, False, False))

    def test_pavimento_sem_elementos_nao_desenha_nada(self):
        resultado = self.servico.conferir(self.doc, {"chaves": [], "pavimentos": ["Cobertura"]})
        self.assertEqual((resultado["elementos"], resultado["desenhou"], self.servico.existe(self.doc)), (4 - 1, False, False))


    def test_anotacao_e_refeita_dentro_do_mesmo_passo_do_desfazer(self):
        # FreeCAD 26.3: apagar um objeto fora da transação abre um passo "Delete" só dele
        identificacao = self.servico.identificacao
        passos = []
        self.doc.openTransaction = lambda nome: passos.append("abre")
        self.doc.commitTransaction = lambda: passos.append("fecha")
        self.doc.abortTransaction = lambda: passos.append("desfaz")
        self.doc.recompute = lambda: None
        with mock.patch.object(identificacao, "atualizar_anotacao", lambda doc: passos.append("anota")):
            identificacao.definir_circuito(self.doc, [self.doc.getObject("X")], "2")
            self.assertEqual(passos, ["abre", "anota", "fecha"])
            passos.clear()
            self.doc.Objects.append(ponto("L", 0, "3", "luz_teto"))
            interruptor = types.SimpleNamespace(Name="S", Label="S", Comando="", Circuito="", Secoes=1,
                                                Proxy=types.SimpleNamespace(Type="Switch"))
            self.doc.Objects.append(interruptor)
            identificacao.ligar_interruptor(self.doc, [interruptor, self.doc.getObject("L")])
            self.assertEqual(passos, ["abre", "anota", "fecha"])


if __name__ == "__main__":
    unittest.main(verbosity=2)