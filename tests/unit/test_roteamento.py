"""Rota dos cabos pela infraestrutura e ocupação dos eletrodutos no documento (services/roteamento.py)."""
import importlib
import math
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS_FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Sketcher", "Spreadsheet")
RECARREGAR = ("freecad.Circuits.services.roteamento", "freecad.Circuits.services.fiacao_planta",
              "freecad.Circuits.objects.ponto",
              "freecad.Circuits.services.rede",
              "freecad.Circuits.services.bandejas", "freecad.Circuits.services.eletrodutos",
              "freecad.Circuits.services.pavimentos", "freecad.Circuits.services.alinhamento",
              "freecad.Circuits.services.planilhas", "freecad.Circuits.services.tomadas",
              "freecad.Circuits.services.documento", "freecad.Circuits.services.estilo")


class Vetor:
    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z


class Giro:
    """Rotação em Z."""

    def __init__(self, _eixo=None, angulo=0.0):
        self.angulo = angulo
        self.Q = (0.0, 0.0, math.sin(math.radians(angulo / 2)), math.cos(math.radians(angulo / 2)))

    def multVec(self, v):
        a = math.radians(self.angulo)
        return Vetor(v.x * math.cos(a) - v.y * math.sin(a), v.x * math.sin(a) + v.y * math.cos(a), v.z)

    def toEuler(self):
        return self.angulo, 0.0, 0.0


class Lugar:
    def __init__(self, base=None, giro=None):
        self.Base, self.Rotation = base or Vetor(0, 0), giro or Giro()


class Identidade:
    def multVec(self, v):
        return v


class Documento:
    def __init__(self, *objetos):
        self.Objects = list(objetos)
        self.removidos, self.recomputado = [], 0

    def getObject(self, nome):
        return next((o for o in self.Objects if o.Name == nome), None)

    def removeObject(self, nome):
        self.removidos.append(nome)
        self.Objects = [o for o in self.Objects if o.Name != nome]

    def addObject(self, tipo, nome):
        self.criados = getattr(self, "criados", 0) + 1
        planilha = Planilha(nome if self.criados == 1 else f"{nome}{self.criados:03d}")
        self.Objects.append(planilha)
        return planilha

    def recompute(self):
        self.recomputado += 1

    HasPendingTransaction = False

    def openTransaction(self, nome):
        self.passos = getattr(self, "passos", []) + [nome]

    def commitTransaction(self):
        pass


class Planilha:
    def __init__(self, nome):
        self.Name = self.Label = nome
        self.celulas = {}

    def addProperty(self, tipo, nome, grupo, dica):
        setattr(self, nome, "")

    def set(self, celula, valor):
        self.celulas[celula] = valor


def eletroduto(nome, *pontos, diametro="1/2", tipo="Rígido"):
    obj = types.SimpleNamespace(Name=nome, Label=f"Eletroduto {nome}", Points=[Vetor(*p) for p in pontos],
                                Placement=Identidade(), Diametro=diametro, Altura3D=2800.0, Tipo=tipo)
    obj.getEnumerationsOfProperty = lambda prop: ["1/2", "3/4", "1", "1 1/4", "1 1/2", "2", "3", "4"]
    return obj


def ponto(nome, simbolo, x, y, altura, circuito="1", **extra):
    props = dict(Name=nome, Label=nome, Simbolo=simbolo, Altura3D=altura, Circuito=circuito, Comando="", Quadro="",
                 Ligacao="F+N", Descricao=nome, Planilha="", Proxy=types.SimpleNamespace(Type="Ponto"),
                 Placement=types.SimpleNamespace(Base=Vetor(x, y)))
    props.update(extra)
    return types.SimpleNamespace(**props)


class TestRoteamento(unittest.TestCase):
    def setUp(self):
        falsos = {nome: mock.MagicMock(name=nome) for nome in MODULOS_FREECAD}
        falsos["FreeCAD"].Vector, falsos["FreeCAD"].Rotation, falsos["FreeCAD"].Placement = Vetor, Giro, Lugar
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        importlib.import_module("freecad.Circuits.services.fiacao_planta")  # o do pacote pode ser o de outro teste
        self.s = importlib.import_module("freecad.Circuits.services.roteamento")
        # quadro em (0, 0); seis circuitos de tomada pelo mesmo eletroduto E1 até a caixa do fim
        self.quadro = ponto("QD", "quadro_distribuicao", 0, 0, 1500, circuito="", Descricao="QD1")
        self.tomadas = [ponto(f"T{n}", "tomada_baixa", 3000, 0, 300, circuito=str(n)) for n in range(1, 7)]
        self.e1 = eletroduto("E1", (0, 0), (3000, 0))
        self.doc = Documento(self.quadro, *self.tomadas, self.e1)
        simbolos = [self.quadro] + self.tomadas
        self.patches = [mock.patch.object(self.s.rede, "listar_simbolos", return_value=simbolos),
                        mock.patch.object(self.s.rede.pavimentos, "pavimento_do_objeto", return_value=None),
                        mock.patch.object(self.s.bandejas, "listar", return_value=[])]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_seis_circuitos_nao_cabem_no_meia_polegada(self):
        dados = self.s.ocupacao(self.doc)
        e1 = dados["eletrodutos"][0]
        self.assertEqual((e1["objeto"], e1["cabos"], e1["pequeno"]), ("E1", 18, True))  # 6 × F+N+T
        self.assertEqual(e1["minimo"], "1")
        self.assertEqual(len(dados["rotas"]), 6)
        self.assertTrue(dados["avisos"])

    def test_aplicar_so_aumenta(self):
        trocados = self.s.aplicar_diametros(self.doc, self.s.ocupacao(self.doc))
        self.assertEqual(trocados, [("Eletroduto E1", "1/2", "1")])
        self.assertEqual(self.e1.Diametro, "1")
        self.assertEqual(self.s.aplicar_diametros(self.doc, self.s.ocupacao(self.doc)), [])

    def test_planilha_recriada(self):
        primeira = self.s.gravar_planilha(self.doc, self.s.ocupacao(self.doc))
        self.assertEqual(primeira.celulas["A1"], "'Infraestrutura")
        self.assertEqual(primeira.celulas["A2"], "'Eletroduto E1")
        self.assertEqual(primeira.celulas["K2"], "'aumentar para 1")
        self.s.gravar_planilha(self.doc, self.s.ocupacao(self.doc))
        self.assertEqual(self.doc.removidos, [primeira.Name])

    def _textos(self):
        criados = []

        def texto(linhas, placement=None, height=None):
            obj = types.SimpleNamespace(Name=f"Text{len(criados)}", Label="", Text=linhas, Placement=placement,
                                        ViewObject=types.SimpleNamespace(Justification="Left"))
            obj.addProperty = lambda tipo, nome, grupo, dica: setattr(obj, nome, "")
            criados.append(obj)
            self.doc.Objects.append(obj)
            return obj

        self.s.fiacao_planta.Draft.make_text.side_effect = texto
        return criados

    def _marcas(self):
        return [o for o in self.doc.Objects if hasattr(o, "Condutores")]

    def test_fiacao_no_eletroduto_num_objeto_so(self):
        """Os traços, os números e a chamada andam juntos."""
        textos = self._textos()
        self.assertEqual(self.s.identificar_fios(self.doc), 1)
        desenho, = self._marcas()
        self.assertEqual((desenho.fios_trecho, desenho.Condutores), ("E1", "6F+6N+6T"))
        self.assertEqual(desenho.Label, "Fiação C1 C2 C3 C4 C5 C6 Eletroduto E1")
        self.assertEqual(textos, [])

    def test_repetir_a_fiacao_sem_mudanca_mantem_os_desenhos(self):
        self.s.identificar_fios(self.doc)
        antes = list(self.doc.Objects)
        self.assertEqual(self.s.identificar_fios(self.doc), 1)
        self.assertEqual((self.doc.Objects, self.doc.removidos), (antes, []))

    def test_circuito_mudado_troca_o_desenho(self):
        self.s.identificar_fios(self.doc)
        antigo, = self._marcas()
        self.tomadas[5].Circuito = "9"
        self.s.identificar_fios(self.doc)
        self.assertEqual(self.doc.removidos, [antigo.Name])
        self.assertIn("C9", self._marcas()[0].Label)

    def test_atualizar_so_refaz_a_fiacao_que_existe(self):
        self.assertEqual((self.s.atualizar_fios(self.doc), self._marcas()), (0, []))
        self.s.identificar_fios(self.doc)
        self.tomadas[0].Circuito = "9"
        self.assertEqual(self.s.atualizar_fios(self.doc), 1)
        self.assertIn("C9", self._marcas()[0].Label)

    def _na_planta(self, obj):
        return obj.Placement.Base.x, obj.Placement.Base.y, obj.Placement.Rotation.angulo

    def test_fiacao_movida_pelo_usuario_fica_onde_ele_pos(self):
        self.s.identificar_fios(self.doc)
        desenho, = self._marcas()
        desenho.Placement = Lugar(Vetor(2000, 1500))
        self.s.identificar_fios(self.doc)
        self.assertEqual(self._na_planta(self._marcas()[0]), (2000, 1500, 0))
        self.tomadas[5].Circuito = "9"  # e continua quando os fios mudam
        self.s.identificar_fios(self.doc)
        self.assertEqual(self._na_planta(self._marcas()[0]), (2000, 1500, 0))
        self.assertIn("C9", self._marcas()[0].Label)

    def test_movida_a_mao_ganha_a_chamada_sem_refazer_as_outras(self):
        fp = self.s.fiacao_planta
        self.s.identificar_fios(self.doc)
        desenho, = self._marcas()
        self.assertEqual(fp.acompanhar(self.doc, [desenho.Name]), 0)
        desenho.Placement = Lugar(Vetor(2000, 1500))
        self.assertEqual(fp.acompanhar(self.doc, [desenho.Name, "Apagado"]), 1)
        self.assertEqual((self._marcas(), fp.dados(desenho)["chamada"]), ([desenho], True))
        self.assertEqual(fp.acompanhar(self.doc, [desenho.Name]), 0)  # o lugar agora é o dela
        self.s.identificar_fios(self.doc)
        self.assertEqual(self._marcas(), [desenho])  # refeita na planta, é a mesma

    def test_soltar_volta_ao_automatico(self):
        fp = self.s.fiacao_planta
        self.s.identificar_fios(self.doc)
        automatica = self._na_planta(self._marcas()[0])
        fp.por_no_lugar(self._marcas()[0], 2000, 1500, 90)
        self.assertEqual(self._na_planta(self._marcas()[0]), (2000, 1500, 90))
        fp.soltar(self._marcas()[0])
        self.s.identificar_fios(self.doc)
        self.assertEqual(self._na_planta(self._marcas()[0]), automatica)

    def test_acha_a_fiacao_sob_o_clique(self):
        fp = self.s.fiacao_planta
        self.s.identificar_fios(self.doc)
        desenho, = self._marcas()
        fp.por_no_lugar(desenho, 2000, 1500, 0)
        self.assertIs(fp.no_ponto(self.doc, 2000, 1450), desenho)
        self.assertIsNone(fp.no_ponto(self.doc, 2000, 2500))
        self.assertIs(fp.no_ponto(self.doc, 2000, 1600, tolerancia=100), desenho)
        desenho.ViewObject = types.SimpleNamespace(Visibility=False)
        self.assertIsNone(fp.no_ponto(self.doc, 2000, 1450))

    def test_eletrocalha_continua_com_o_texto_e_guarda_o_lugar(self):
        textos = self._textos()
        resultado = {"trechos": [{"dono": "B1", "tipo": "bandeja", "comprimento": 3.0, "de": (0, 0), "ate": (3000, 0),
                                  "condutores": [{"secao": 2.5, "funcao": "fase", "circuito": "C1"}]}]}
        self.assertEqual(self.s.identificar_fios(self.doc, resultado), 1)
        self.assertEqual((textos[0].Text, self._marcas()), (["C1 · 1 cabo"], []))
        textos[0].Placement = Lugar(Vetor(500, 900))
        self.s.identificar_fios(self.doc, resultado)
        self.assertEqual(self._na_planta(textos[-1]), (500, 900, 0))
        self.assertEqual(self.s.identificar_fios(self.doc, resultado), 1)
        self.assertEqual(len(textos), 2)

    def test_identificacao_dos_pontos_e_obstaculo(self):
        texto = types.SimpleNamespace(Name="Id1", Text=["C1 · 100 VA", "#2,5 F+N+T"], identificacao_de="T1",
                                      Placement=types.SimpleNamespace(Base=Vetor(1000, 500), Rotation=None),
                                      ViewObject=types.SimpleNamespace(FontSize=90.0))
        self.doc.Objects.append(texto)
        poligonos = self.s._obstaculos(self.doc)[""]
        self.assertTrue(any(min(x for x, _ in p) == 1000 and max(y for _, y in p) == 590 for p in poligonos))
        self.assertEqual(len(poligonos), 8)  # o quadro, as seis tomadas e o texto

    def test_paredes_do_pavimento_sao_obstaculo(self):
        def aresta(a, b):
            return types.SimpleNamespace(Vertexes=[types.SimpleNamespace(Point=Vetor(*p)) for p in (a, b)])
        terreo = types.SimpleNamespace(Label="Térreo")
        paredes = types.SimpleNamespace(planta_das_paredes=lambda doc, pav: [
            types.SimpleNamespace(Edges=[aresta((0, 0), (5000, 0)), aresta((0, 150), (5000, 150))])])
        with mock.patch.dict(sys.modules, {"freecad.Circuits.services.ambientes_paredes": paredes}):
            segmentos = self.s._paredes(self.doc, terreo)
        self.assertEqual(segmentos, [[(0, 0), (5000, 0)], [(0, 150), (5000, 150)]])

    def test_rotas_pela_selecao(self):
        todas = self.s.rotas_dos_objetos(self.doc, [])
        self.assertEqual(len(todas), 6)
        self.assertEqual(todas[0]["objetos"], ["E1"])
        so_t2 = self.s.rotas_dos_objetos(self.doc, [self.tomadas[1]])
        self.assertEqual([r["circuito"] for r in so_t2], ["2"])
        self.assertEqual(len(self.s.rotas_dos_objetos(self.doc, [self.e1])), 6)  # quem passa no eletroduto
        self.assertEqual(len(self.s.rotas_dos_objetos(self.doc, [self.quadro])), 6)  # todos do quadro
        texto = self.s.descrever(self.doc, so_t2[0])
        self.assertIn("QD → Eletroduto E1 → T2", texto)


if __name__ == "__main__":
    unittest.main()
