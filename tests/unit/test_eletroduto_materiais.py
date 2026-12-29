"""Material do eletroduto (normal, reforçado, PEAD...) e o valor mais repetido, que vai para as notas."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import pecas_eletroduto as regras
from freecad.Circuits.core import quantitativos


def eletroduto(nome, diametro="3/4", tipo="Flexível", material="PVC", comprimento=3000.0, **extra):
    return dict({"nome": nome, "diametro": diametro, "tipo": tipo, "material": material,
                 "pontos": [(0.0, 0.0), (comprimento, 0.0)]}, **extra)


class TestMateriais(unittest.TestCase):
    def test_cada_tipo_tem_os_seus_materiais(self):
        flexiveis, rigidos = regras.materiais_do_tipo("Flexível"), regras.materiais_do_tipo("Rígido")
        self.assertEqual(flexiveis[:3], ["PVC", "PVC reforçado", "PEAD"])
        self.assertNotIn("PEAD", rigidos)
        self.assertEqual(regras.MATERIAIS[:2], ["PVC", "Aço galvanizado"])  # gravados nos projetos
        self.assertEqual(set(regras.MATERIAIS), set(flexiveis + rigidos))

    def test_nome_completo(self):
        self.assertEqual(regras.especificacao(eletroduto("A")), 'PVC flexível normal 3/4"')
        self.assertEqual(regras.especificacao(eletroduto("A", material="PVC reforçado")), 'PVC flexível reforçado 3/4"')
        self.assertEqual(regras.especificacao(eletroduto("A", "2", material="PEAD")), 'PEAD corrugado 2"')
        self.assertEqual(regras.especificacao(eletroduto("A", tipo="Rígido")), 'PVC rígido 3/4"')
        self.assertEqual(regras.especificacao(eletroduto("A", "1", "Rígido", "Aço galvanizado")), 'Aço galvanizado 1"')
        # material que não é do tipo (mudado à mão no editor de propriedades)
        self.assertEqual(regras.especificacao(eletroduto("A", tipo="Rígido", material="PEAD")), 'PEAD rígido 3/4"')

    def test_aviso_do_material_no_lugar(self):
        self.assertIn("reforçado", regras.aviso_do_material("Flexível", "PVC", regras.PISO))
        self.assertEqual(regras.aviso_do_material("Flexível", "PVC reforçado", regras.PISO), "")
        self.assertEqual(regras.aviso_do_material("Flexível", "PVC", regras.TETO), "")
        self.assertTrue(regras.aviso_do_material("Flexível", "PEAD", regras.APARENTE))


class TestValorMaisRepetido(unittest.TestCase):
    def test_o_que_mais_se_repete(self):
        lista = [eletroduto("A"), eletroduto("B"), eletroduto("C", "1", comprimento=50000.0)]
        self.assertEqual(regras.valor_mais_repetido(lista), ("3/4", "Flexível", "PVC"))
        self.assertIsNone(regras.valor_mais_repetido([]))

    def test_no_empate_vale_o_mais_comprido(self):
        lista = [eletroduto("A"), eletroduto("C", "1", comprimento=9000.0)]
        self.assertEqual(regras.valor_mais_repetido(lista)[0], "1")

    def test_lances_do_mesmo_eletroduto_contam_uma_vez(self):
        lista = [eletroduto("A", "1"), eletroduto("A", "1"), eletroduto("A", "1"), eletroduto("B"), eletroduto("C")]
        self.assertEqual(regras.valor_mais_repetido(lista)[0], "3/4")

    def test_rotulo_diz_o_material_so_de_quem_e_diferente(self):
        lista = [eletroduto("A"), eletroduto("B", "1"), eletroduto("C", material="PEAD"),
                 eletroduto("D", tipo="Rígido", rotulo_altura="+2,80")]
        padrao = ("3/4", "Flexível", "PVC")
        self.assertEqual([r[3] for r in regras.rotulos(lista, padrao=padrao)],
                         ['Ø3/4"', 'Ø1"', 'Ø3/4" PEAD', 'Ø3/4" PVC rígido +2,80'])
        self.assertEqual(regras.rotulos([eletroduto("A")], padrao=("3/4", "Flexível", "PEAD"))[0][3], 'Ø3/4" PVC normal')
        self.assertEqual(regras.rotulos([eletroduto("A", material="PEAD")])[0][3], 'Ø3/4"')  # sem comparar

    def test_nota(self):
        self.assertEqual(regras.nota_do_valor(("3/4", "Flexível", "PVC reforçado")),
                         'Eletrodutos sem indicação na planta: PVC flexível reforçado Ø3/4".')


class TestQuantitativo(unittest.TestCase):
    def test_vertical_leva_o_material_do_eletroduto_do_mesmo_diametro(self):
        horizontais = [('PEAD corrugado 1"', "1", "T"), ('PVC flexível normal 3/4"', "3/4", "T"),
                       ('PEAD corrugado 3/4"', "3/4", "T"), ('PVC rígido 3/4"', "3/4", "1º")]
        verticais = [{"diametro": "1", "pavimento": "T"}, {"diametro": "3/4", "pavimento": "T"},
                     {"diametro": "3/4", "pavimento": "1º"}, {"diametro": "2", "pavimento": "T"},
                     {"diametro": "1", "pavimento": "T", "especificacao": 'Alumínio 1"'}]
        feito = quantitativos.com_material(verticais, horizontais)
        self.assertEqual([v.get("especificacao") for v in feito],
                         ['PEAD corrugado 1"', None, 'PVC rígido 3/4"', None, 'Alumínio 1"'])

    def test_metros_separados_por_material(self):
        itens = quantitativos.montar(eletrodutos=[('PVC flexível normal 3/4"', 10000.0), ("3/4", 1000.0)],
                                     verticais=[{"diametro": "1", "comprimento": 1.0, "especificacao": 'PEAD corrugado 1"'}])
        especificacoes = [i["especificacao"] for i in itens]
        self.assertEqual(sorted(especificacoes), sorted([
            'PVC flexível normal 3/4" (inclui 10% de perdas)', '3/4" (inclui 10% de perdas)',
            'PEAD corrugado 1" verticais (inclui 10% de perdas)']))


class TestPadraoDoProjeto(unittest.TestCase):
    def test_piso_nasce_reforcado_e_o_teto_normal(self):
        from freecad.Circuits.core import parametros
        valores = parametros.ler({})
        self.assertEqual((valores["eletroduto_teto"], valores["eletroduto_piso"]), ("PVC", "PVC reforçado"))
        self.assertEqual(parametros.ler({"eletroduto_piso": "PVC"})["eletroduto_piso"], "PVC")


if __name__ == "__main__":
    unittest.main()
