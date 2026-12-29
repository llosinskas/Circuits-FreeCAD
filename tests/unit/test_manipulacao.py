"""Mover e girar os objetos selecionados na Vista GPU (``services.manipulacao``), com posições simuladas."""
import contextlib
import importlib
import math
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULO = "freecad.Circuits.services.manipulacao"
ALINHAMENTO = "freecad.Circuits.services.alinhamento"


class Vetor:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __add__(self, outro):
        return Vetor(self.x + outro.x, self.y + outro.y, self.z + outro.z)


class Giro:
    """Rotação em volta do Z."""

    def __init__(self, _eixo=None, graus=0.0):
        self.graus = graus

    def multiply(self, outro):
        return Giro(None, self.graus + outro.graus)

    def aplicar(self, v):
        c, s = math.cos(math.radians(self.graus)), math.sin(math.radians(self.graus))
        return Vetor(c * v.x - s * v.y, s * v.x + c * v.y, v.z)


class Posicao:
    def __init__(self, base=None, giro=None):
        self.Base, self.Rotation = base or Vetor(), giro or Giro()

    def multiply(self, outro):
        return Posicao(self.Base + self.Rotation.aplicar(outro.Base), self.Rotation.multiply(outro.Rotation))

    def inverse(self):
        volta = Giro(None, -self.Rotation.graus)
        return Posicao(volta.aplicar(Vetor(-self.Base.x, -self.Base.y, -self.Base.z)), volta)


class Objeto:
    def __init__(self, nome, base=(0, 0, 0), graus=0.0, pai=None, modo=(), **props):
        self.Name, self.Placement, self._pai, self._modo = nome, Posicao(Vetor(*base), Giro(None, graus)), pai, modo
        self.__dict__.update(props)

    def getEditorMode(self, _nome):  # noqa: N802
        return list(self._modo)

    def getParentGeoFeatureGroup(self):  # noqa: N802
        return self._pai

    def getGlobalPlacement(self):  # noqa: N802
        return self._pai.getGlobalPlacement().multiply(self.Placement) if self._pai else self.Placement


class TestManipulacao(unittest.TestCase):
    def setUp(self):
        self.passos = []

        @contextlib.contextmanager
        def transacao(_doc, nome):
            self.passos.append(nome)
            yield

        freecad = types.SimpleNamespace(Vector=Vetor, Rotation=Giro, Placement=Posicao)
        falsa = types.SimpleNamespace(transacao=transacao)
        self.patch = mock.patch.dict(sys.modules, {
            "FreeCAD": freecad, "freecad.Circuits.services.transacao": falsa})
        self.patch.start()
        sys.modules.pop(MODULO, None)
        self.m = importlib.import_module(MODULO)
        self.doc = mock.Mock()

    def tearDown(self):
        sys.modules.pop(MODULO, None)
        self.patch.stop()

    def _base(self, obj):
        base = self.m.base_global(obj)
        return round(base.x, 6), round(base.y, 6), round(base.z, 6)

    def test_move_em_planta_num_passo_do_desfazer_sem_mudar_a_cota(self):
        a, b = Objeto("A", (100, 0, 3000)), Objeto("B", (0, 50, 0))
        self.assertEqual(self.m.mover(self.doc, [a, b], 10, 20), 2)
        self.assertEqual((self._base(a), self._base(b)), ((110, 20, 3000), (10, 70, 0)))
        self.assertEqual(self.passos, ["Mover"])

    def test_gira_em_volta_do_proprio_ponto(self):
        a = Objeto("A", (100, 0, 0), graus=30)
        self.m.mover(self.doc, [a], 0, 0, 90)
        self.assertEqual((self._base(a), a.Placement.Rotation.graus), ((100, 0, 0), 120))

    def test_objeto_dentro_de_peca_girada_anda_no_sentido_do_cursor(self):
        peca = Objeto("Peca", (1000, 0, 0), graus=90)
        a = Objeto("A", (100, 0, 0), pai=peca)
        antes = self._base(a)
        self.m.mover(self.doc, [a], 10, 0)
        self.assertEqual(self._base(a), (antes[0] + 10, antes[1], antes[2]))
        self.assertEqual(self._base(peca), (1000, 0, 0))

    def test_caminho_da_selecao_passa_pelas_pecas_que_contem_o_objeto(self):
        # sem ele, o FreeCAD 1.0 e o 26.3 atribuem a face ao link da peça, e não à peça
        fora = Objeto("Fora")
        peca = Objeto("Peca", pai=fora)
        a = Objeto("A", pai=peca)
        self.assertEqual(self.m.caminho(a, "Face1"), (fora, "Peca.A.Face1"))
        self.assertEqual(self.m.caminho(a, ""), (fora, "Peca.A."))
        self.assertEqual(self.m.caminho(fora, "Edge2"), (fora, "Edge2"))
        self.assertEqual(self.m.caminho(fora), (fora, ""))

    def test_quem_vai_junto_com_a_peca_nao_anda_duas_vezes(self):
        peca = Objeto("Peca")
        filho = Objeto("Filho", (5, 0, 0), pai=Objeto("Meio", pai=peca))
        self.assertEqual(self.m.moveis([peca, filho]), [peca])

    def test_presos_e_so_leitura_ficam(self):
        presos = [Objeto("Face", AttachmentSupport=["x"]), Objeto("Antigo", Support=["x"]),
                  Objeto("Travado", modo=("ReadOnly",)), types.SimpleNamespace(Name="Folha")]
        self.assertEqual(self.m.moveis(presos), [])


class TestExcetoVarios(unittest.TestCase):
    """O snap não oferece os próprios objetos que estão sendo movidos."""

    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in (
            "FreeCAD", "Part", "Draft", "Sketcher")})
        self.patch.start()
        sys.modules.pop(ALINHAMENTO, None)
        self.a = importlib.import_module(ALINHAMENTO)

    def tearDown(self):
        sys.modules.pop(ALINHAMENTO, None)
        self.patch.stop()

    def test_exceto_aceita_nenhum_um_ou_varios(self):
        a, b, c = (Objeto(n, (x, 0, 0)) for n, x in (("A", 1), ("B", 2), ("C", 3)))
        with mock.patch.object(self.a, "listar_simbolos", return_value=[a, b, c]):
            xs = [[x for x, _ in self.a.posicoes_dos_simbolos(None, e)] for e in (None, a, [a, c])]
        self.assertEqual(xs, [[1, 2, 3], [2, 3], [2]])


if __name__ == "__main__":
    unittest.main()
