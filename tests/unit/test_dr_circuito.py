"""DR por circuito: escolha do projetista nos pontos, respeitada na montagem dos circuitos e na planilha."""
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import circuitos, parametros
from freecad.Circuits.core.simbolos import ILUM, TUE, TUG
from tests.unit import test_identificacao as base


def ponto(circuito, tipo=TUG, dr=None):
    p = {"circuito": circuito, "potencia_va": 600, "fator_potencia": 1.0, "tensao": 127, "ligacao": "F+N",
         "tipo_circuito": tipo, "descricao": ""}
    return p if dr is None else dict(p, dr=dr)


def linha(*pontos, esquema="TN-S"):
    grupo = circuitos.agrupar(pontos)
    circuitos.distribuir_fases(grupo, 3)
    return circuitos.linha_planilha(grupo[0], parametros=parametros.ler({"esquema": esquema})), grupo[0]


class TestRegra(unittest.TestCase):
    def test_automatico_segue_a_regra(self):
        self.assertEqual(linha(ponto("1", TUG))[0]["DR"], "True")
        self.assertEqual(linha(ponto("1", ILUM, circuitos.DR_AUTO))[0]["DR"], "False")

    def test_com_dr_na_iluminacao(self):
        r, _ = linha(ponto("1", ILUM, circuitos.DR_COM))
        self.assertEqual((r["DR"], r["Corrente_DR"], r["_avisos"]), ("True", "30mA", []))

    def test_sem_dr_nas_tomadas_avisa(self):
        r, _ = linha(ponto("1", TUG, circuitos.DR_SEM))
        self.assertEqual((r["DR"], r["Corrente_DR"]), ("False", ""))
        self.assertTrue(any("sem DR" in a and "5410" in a for a in r["_avisos"]))

    def test_sem_dr_na_iluminacao_no_tn_nao_avisa(self):
        self.assertEqual(linha(ponto("1", ILUM, circuitos.DR_SEM))[0]["_avisos"], [])

    def test_sem_dr_no_tt_avisa(self):
        r, _ = linha(ponto("1", ILUM, circuitos.DR_SEM), esquema="TT")
        self.assertEqual(r["DR"], "False")
        self.assertTrue(any("TT" in a for a in r["_avisos"]))

    def test_uma_escolha_vale_para_o_circuito(self):
        # a tomada inserida depois fica no automático e não desfaz a escolha
        self.assertEqual(linha(ponto("1", TUG, circuitos.DR_SEM), ponto("1", TUG))[1]["dr"], circuitos.DR_SEM)

    def test_escolhas_contrarias_ficam_com_dr_e_avisam(self):
        _, c = linha(ponto("1", TUG, circuitos.DR_SEM), ponto("1", TUE, circuitos.DR_COM))
        self.assertEqual(c["dr"], circuitos.DR_COM)
        self.assertTrue(any("DR" in a for a in c["avisos"]))


class ObjetoComPropriedades(types.SimpleNamespace):
    def addProperty(self, tipo, nome, grupo="", dica=""):
        setattr(self, nome, "")


class EnumFalso(ObjetoComPropriedades):
    """Como o FreeCAD: gravar a lista define as opções; gravar um texto escolhe."""
    def __setattr__(self, nome, valor):
        super().__setattr__(nome, valor[0] if nome == "DR" and isinstance(valor, list) else valor)


def carga(nome, circuito="2", simbolo="tomada_baixa", quadro=""):
    return EnumFalso(Name=nome, Label=nome, Proxy=types.SimpleNamespace(Type="Ponto"), Simbolo=simbolo,
                     Circuito=circuito, Comando="", Quadro=quadro, Potencia=100.0)


class TestGravar(base.TestServico):
    def test_vale_para_todos_os_pontos_do_circuito_no_quadro(self):
        a, b, outro, outro_quadro = carga("A"), carga("B"), carga("C", "3"), carga("D", quadro="QD2")
        s = base.interruptor("S", "2")
        doc = self.documento(a, b, outro, outro_quadro, s)
        with mock.patch.object(self.servico.planilhas, "listar_quadros", return_value=[]):
            self.servico.definir_circuito(doc, [a], "2", None, circuitos.DR_SEM)
        self.assertEqual([getattr(o, "DR", None) for o in (a, b, outro, outro_quadro, s)],
                         [circuitos.DR_SEM, circuitos.DR_SEM, None, None, None])

    def test_quem_muda_de_circuito_segue_a_escolha_do_novo(self):
        a, b, c = carga("A", "2"), carga("B", "5"), carga("C", "7")
        a.DR, b.DR = circuitos.DR_SEM, circuitos.DR_COM
        doc = self.documento(a, b, c)
        with mock.patch.object(self.servico.planilhas, "listar_quadros", return_value=[]):
            self.servico.definir_circuito(doc, [a], "5")
            self.assertEqual(a.DR, circuitos.DR_COM)
            self.servico.definir_circuito(doc, [a], "7")
            self.assertEqual(a.DR, circuitos.DR_AUTO)

    def test_atualiza_a_linha_que_ja_esta_na_planilha(self):
        a = carga("A")
        quadro = types.SimpleNamespace(Name="QD1", Label="QD1")
        with mock.patch.object(self.servico.planilhas, "listar_quadros", return_value=[quadro]), \
                mock.patch.object(self.servico.planilhas, "gravar_dr") as gravar:
            self.servico.definir_circuito(self.documento(a), [a], "2", None, circuitos.DR_COM)
        gravar.assert_called_once()
        self.assertEqual(gravar.call_args[0][:3], (quadro, "2", True))


del base.TestServico  # os testes dela rodam no módulo de origem
if __name__ == "__main__":
    unittest.main()
