"""Os símbolos 2D acompanham a cota do piso (CotaPiso); a altura de montagem não os move."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS_FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Sketcher", "Spreadsheet")
RECARREGAR = ("freecad.Circuits.objects.ponto", "freecad.Circuits.objects.switch")


def simbolo(z=0.0, cota_piso=3000.0, altura=2000.0, estado=(), criando=False):
    return types.SimpleNamespace(
        CotaPiso=cota_piso, Altura3D=altura, State=list(estado), Proxy=types.SimpleNamespace(_criando=criando),
        Placement=types.SimpleNamespace(Base=types.SimpleNamespace(x=10.0, y=20.0, z=z)),
    )


class TestAcompanharCota(unittest.TestCase):
    def setUp(self):
        falsos = {nome: mock.MagicMock(name=nome) for nome in MODULOS_FREECAD}
        falsos["FreeCAD"].Vector = lambda x, y, z: types.SimpleNamespace(x=x, y=y, z=z)
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.ponto = importlib.import_module("freecad.Circuits.objects.ponto")
        self.switch = importlib.import_module("freecad.Circuits.objects.switch")

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_mudar_a_altura_nao_move_o_simbolo(self):
        fp = simbolo()
        self.ponto.acompanhar_cota(fp, "Altura3D")
        self.assertEqual(fp.Placement.Base.z, 0.0)

    def test_mudar_a_cota_do_piso_move_o_simbolo(self):
        fp = simbolo(cota_piso=6000.0, altura=300.0)
        self.ponto.acompanhar_cota(fp, "CotaPiso")
        self.assertEqual((fp.Placement.Base.x, fp.Placement.Base.y, fp.Placement.Base.z), (10.0, 20.0, 6000.0))

    def test_outras_propriedades_nao_movem(self):
        fp = simbolo()
        self.ponto.acompanhar_cota(fp, "Potencia")
        self.assertEqual(fp.Placement.Base.z, 0.0)

    def test_nao_move_ao_abrir_o_arquivo_nem_ao_criar_propriedades(self):
        for fp in (simbolo(estado=["Restore"]), simbolo(criando=True)):
            self.ponto.acompanhar_cota(fp, "CotaPiso")
            self.assertEqual(fp.Placement.Base.z, 0.0)

    def test_switch_usa_a_mesma_regra(self):
        fp = simbolo(cota_piso=3000.0, altura=1200.0)
        self.switch.Switch.onChanged(None, fp, "CotaPiso")
        self.assertEqual(fp.Placement.Base.z, 3000.0)

    def test_cor_do_tipo_e_cor_escolhida_pelo_usuario(self):
        preto, rosa = (0.1, 0.1, 0.1, 0.0), (0.9, 0.2, 0.6, 0.0)

        def quadro(cor, **props):
            return types.SimpleNamespace(Simbolo="quadro_distribuicao", Tensao="220V", CorPorTensao=True,
                                         CorAutomatica=True, ViewObject=types.SimpleNamespace(LineColor=cor), **props)
        for pintar in (self.ponto.pintar_pela_tensao, self.switch.pintar_interruptor):
            antigo, pintado = quadro(preto), quadro(rosa)
            pintar(antigo, ao_abrir=True)
            pintar(pintado, ao_abrir=True)
            self.assertNotEqual(antigo.ViewObject.LineColor, preto)
            self.assertEqual(pintado.ViewObject.LineColor, rosa)  # projeto antigo com a cor do usuário
            pintar(pintado)
            self.assertEqual(pintado.ViewObject.LineColor, antigo.ViewObject.LineColor)

    def test_altura_e_tomada_ficam_de_acordo(self):
        proxy = self.ponto.PontoEletrico.__new__(self.ponto.PontoEletrico)

        class Falso:  # como o FreeCAD: avisa o Proxy antes e depois de cada mudança
            State = ()

            def __setattr__(self, nome, valor):
                proxy.onBeforeChange(self, nome)
                object.__setattr__(self, nome, valor)
                proxy.onChanged(self, nome)

        def tomada(**props):
            obj = Falso()
            dados = dict(Simbolo="tomada_baixa", Altura3D=300.0, Label="Tomada baixa002", Descricao="Tomada baixa")
            for nome, valor in {**dados, **props}.items():
                object.__setattr__(obj, nome, valor)
            return obj

        obj = tomada()
        obj.Altura3D = 1100.0
        self.assertEqual((obj.Simbolo, obj.Label, obj.Descricao), ("tomada_media", "Tomada média", "Tomada média"))
        self.assertEqual(obj.Altura3D, 1100.0)
        obj.Simbolo = "tomada_alta"  # escolhida à mão: vai para a altura usual
        self.assertEqual(obj.Altura3D, 2000.0)
        obj.Simbolo = "tomada_piso"
        self.assertEqual(obj.Altura3D, 0.0)
        obj.Altura3D = 50.0  # a de piso não muda de tipo
        self.assertEqual(obj.Simbolo, "tomada_piso")
        meu = tomada(Label="Geladeira", Descricao="Geladeira")
        meu.Altura3D = 2200.0
        self.assertEqual((meu.Simbolo, meu.Label, meu.Descricao), ("tomada_alta", "Geladeira", "Geladeira"))
        antigo = tomada(State=("Restore",))
        antigo.Altura3D = 2000.0
        self.assertEqual(antigo.Simbolo, "tomada_baixa")  # abrir o arquivo não muda nada


if __name__ == "__main__":
    unittest.main(verbosity=2)
