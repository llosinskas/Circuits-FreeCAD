"""Exaustor de teto (banheiro): símbolo próprio, carga de iluminação comandável, caixa no teto e quantitativo."""
import unittest

from freecad.Circuits.core import bim, quantitativos, simbolos, tracado


class TestExaustor(unittest.TestCase):
    def test_ponto_no_teto_comandado_por_interruptor(self):
        dados = simbolos.CATALOGO["exaustor"]
        self.assertEqual((dados["categoria"], dados["tipo_circuito"]), (simbolos.ENERGIA, simbolos.ILUM))
        self.assertEqual((dados["potencia_va"], dados["ligacao"], dados["altura_mm"]), (30, "F+N", 2800))
        self.assertNotIn(dados["categoria"], simbolos.SEM_CARGA)
        self.assertEqual(simbolos.posicao_da_caixa("exaustor"), "centro")

    def test_desenho_proprio_e_com_fundo(self):
        formas = simbolos.geometria("exaustor", 200)
        self.assertNotEqual(formas, simbolos.geometria("ventilador", 200))
        self.assertTrue(simbolos.fundos(formas))
        for forma in formas:
            if forma[0] == "linha":
                self.assertLessEqual(max(abs(v) for v in forma[1:]), 100.0 + 1e-6)

    def test_caixa_octogonal_ifc_e_papel_na_fiacao(self):
        self.assertEqual(quantitativos.caixa_do_simbolo("exaustor"), quantitativos.caixa_do_simbolo("ventilador"))
        self.assertEqual(bim.classe("ponto", {"simbolo": "exaustor", "descricao": "Exaustor"})["IfcType"],
                         bim.classe("ponto", {"simbolo": "ventilador", "descricao": "Ventilador"})["IfcType"])
        self.assertEqual(tracado.papel({"tipo": "ponto", "tipo_circuito": "ILUM", "altura": 2800}), tracado.LUZ)


if __name__ == "__main__":
    unittest.main()
