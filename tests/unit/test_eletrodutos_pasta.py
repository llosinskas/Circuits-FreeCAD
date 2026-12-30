"""Eletrodutos 3D: as linhas entram na pasta Eletrodutos do pavimento antes de gerar o tubo."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")
RECARREGAR = ("freecad.Circuits.services.eletrodutos", "freecad.Circuits.services.pavimentos",
              "freecad.Circuits.services.tomadas", "freecad.Circuits.services.documento")


class TestGerarTubos(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in MODULOS})
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.servico = importlib.import_module("freecad.Circuits.services.eletrodutos")

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_linha_solta_vai_para_o_pavimento_de_insercao(self):
        solta = types.SimpleNamespace(Name="Wire", Points=[], Proxy=types.SimpleNamespace(Type="Wire"))
        guardada = types.SimpleNamespace(Name="Wire001", Points=[], Proxy=types.SimpleNamespace(Type="Wire"))
        doc, nivel = mock.MagicMock(), object()
        with mock.patch.object(self.servico, "_preparar_caminho"), \
                mock.patch.object(self.servico, "_gerar_tubo", return_value=True), \
                mock.patch.object(self.servico.pavimentos, "pavimento_do_objeto",
                                  side_effect=lambda d, o: None if o is solta else object()), \
                mock.patch.object(self.servico.pavimentos, "pavimento_para_insercao", return_value=nivel), \
                mock.patch.object(self.servico.pavimentos, "arquivar") as arquivar:
            self.assertEqual(self.servico.gerar_tubos(doc, [solta, guardada]), 2)
        arquivar.assert_called_once_with(doc, solta, nivel)


    def test_preparar_nao_regrava_o_que_ja_esta_certo(self):
        """Regravar o mesmo raio marca a linha para recalcular: todos os eletrodutos eram refeitos."""
        gravados = []

        class Linha(types.SimpleNamespace):
            def __setattr__(self, nome, valor):
                gravados.append(nome)
                super().__setattr__(nome, valor)

        fio = Linha(FilletRadius=30, Diametro="3/4", Tipo="Rígido", Cor="Amarelo", Altura3D=2800.0,
                    Proxy=types.SimpleNamespace(Type="Wire"))
        self.servico._preparar_caminho(fio)
        gravados.clear()
        self.servico._preparar_caminho(fio)
        self.assertEqual(gravados, [])

    def test_descida_ate_a_caixa_so_com_o_tubo_3d(self):
        descida = {"x": 0.0, "y": 0.0, "de": 450.0, "ate": 2800.0, "diametro": "3/4", "tipo": "Rígido",
                   "raio": 80.0, "caixa": "T1", "lado": "cima",
                   "bracos": [{"nome": "Wire", "curva": True, "altura": 2800.0, "ux": 1.0, "uy": 0.0}]}
        doc = mock.MagicMock()
        doc.Objects = []
        doc.getObject.return_value = None  # sem tubo 3D do eletroduto
        with mock.patch.object(self.servico, "solidos_da_descida", return_value=[]):
            self.assertEqual(self.servico.gerar_descidas(doc, [("", descida)]), 0)
            doc.getObject.side_effect = lambda nome: object() if nome == "Wire_3D" else None
            self.assertEqual(self.servico.gerar_descidas(doc, [("", descida)]), 1)
            # o tubo do Draft Wire já desce até a caixa (core.tubos_eletroduto): nada a acrescentar
            fio = types.SimpleNamespace(Points=[1, 2], Closed=False, Proxy=types.SimpleNamespace(Type="Wire"))
            doc.getObject.side_effect = lambda nome: fio
            self.assertEqual(self.servico.gerar_descidas(doc, [("", descida)]), 0)
        criada = doc.addObject.return_value
        self.assertTrue(criada.descida_3d.endswith(":cima"))

    def test_rigido_tambem_faz_a_curva_em_arco_no_3d(self):
        linha = types.SimpleNamespace(Diametro="3/4", Tipo="Rígido", Altura3D=2800.0, Cor="Amarelo", FilletRadius=0.0)
        self.servico._preparar_caminho(linha)
        raio_tubo = self.servico.DIAMETROS_EXTERNOS["3/4"] / 2
        self.assertAlmostEqual(linha.FilletRadius, raio_tubo * self.servico.FATOR_RAIO_CURVA_RIGIDO)
        linha.Tipo = "Flexível"
        self.servico._preparar_caminho(linha)
        self.assertAlmostEqual(linha.FilletRadius, raio_tubo * self.servico.FATOR_RAIO_CURVA_FLEXIVEL)


if __name__ == "__main__":
    unittest.main()
