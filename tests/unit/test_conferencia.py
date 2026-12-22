"""Conferência dos circuitos: elementos do mesmo circuito ligados por linhas a partir do quadro."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import conferencia


def elemento(nome, x, y, circuito="1", quadro="", tipo="ponto", comando="", pavimento="Térreo", potencia=100.0, raio=100.0):
    return {"id": nome, "nome": nome, "x": x, "y": y, "circuito": circuito, "quadro": quadro, "tipo": tipo,
            "comando": comando, "pavimento": pavimento, "potencia": potencia, "raio": raio}


def quadro(nome, x=0.0, y=0.0, pavimento="Térreo", refs=()):
    return {"id": nome, "nome": nome, "x": x, "y": y, "pavimento": pavimento, "raio": 150.0, "refs": {nome, *refs}}


def membros(circuitos):
    return {c["chave"]: [m["nome"] for m in c["membros"]] for c in circuitos}


class TestAgrupar(unittest.TestCase):
    def test_junta_pelo_numero_e_separa_os_sem_circuito(self):
        circuitos, sem, _ = conferencia.agrupar(
            [elemento("T1", 0, 0, "2"), elemento("L1", 1, 0, "1"), elemento("T2", 2, 0, "2"), elemento("X", 3, 0, " ")],
            [quadro("QD1")])
        self.assertEqual(membros(circuitos), {("QD1", "1"): ["L1"], ("QD1", "2"): ["T1", "T2"]})
        self.assertEqual([e["nome"] for e in sem], ["X"])

    def test_ordem_dos_circuitos_e_numerica(self):
        circuitos, _, _ = conferencia.agrupar([elemento(n, 0, 0, n) for n in ("10", "2", "QF1", "1")], [])
        self.assertEqual([c["numero"] for c in circuitos], ["1", "2", "10", "QF1"])

    def test_mesmo_numero_em_dois_quadros_sao_dois_circuitos(self):
        circuitos, _, sem_quadro = conferencia.agrupar(
            [elemento("A", 0, 0, "1", "QD1"), elemento("B", 9000, 0, "1", "Quadro 2")],
            [quadro("QD1"), quadro("QD2", 9000, refs=("Quadro 2",))])
        self.assertEqual(membros(circuitos), {("QD1", "1"): ["A"], ("QD2", "1"): ["B"]})
        self.assertEqual(sem_quadro, [])

    def test_ponto_sem_quadro_vai_para_o_mais_perto_do_pavimento_e_e_avisado(self):
        quadros = [quadro("QD1"), quadro("QD2", 9000), quadro("QD3", 8000, pavimento="1º Pavimento")]
        circuitos, _, sem_quadro = conferencia.agrupar([elemento("A", 8000, 0)], quadros)
        self.assertEqual(membros(circuitos), {("QD2", "1"): ["A"]})
        self.assertEqual([e["nome"] for e in sem_quadro], ["A"])

    def test_interruptor_segue_a_luz_que_ele_comanda(self):
        quadros = [quadro("QD1"), quadro("QD2", 9000)]
        elementos = [elemento("L1", 1000, 0, "1", "QD1", comando="a"), elemento("L2", 8000, 0, "1", "QD2", comando="b"),
                     elemento("S1", 7500, 0, "1", tipo="interruptor", comando="a", potencia=None)]
        circuitos, _, sem_quadro = conferencia.agrupar(elementos, quadros)
        self.assertEqual(membros(circuitos), {("QD1", "1"): ["L1", "S1"], ("QD2", "1"): ["L2"]})
        self.assertEqual(sem_quadro, [])  # o interruptor não tem a propriedade Quadro: não é pendência

    def test_interruptor_sem_luz_do_comando_vai_ao_circuito_de_mesmo_numero_mais_perto(self):
        quadros = [quadro("QD1"), quadro("QD2", 9000)]
        elementos = [elemento("L1", 1000, 0, "3", "QD1"), elemento("L2", 8000, 0, "4", "QD2"),
                     elemento("S1", 8500, 0, "3", tipo="interruptor")]
        self.assertEqual(membros(conferencia.agrupar(elementos, quadros)[0])[("QD1", "3")], ["L1", "S1"])

    def test_quadro_que_nao_esta_na_planta_fica_com_o_nome_informado(self):
        circuitos, _, _ = conferencia.agrupar([elemento("A", 0, 0, "1", "QD9")], [quadro("QD1")])
        self.assertEqual([(c["chave"], c["origem"]) for c in circuitos], [(("QD9", "1"), None)])

    def test_quadro_alimentado_por_circuito_nao_e_origem_dele_mesmo(self):
        quadros = [quadro("QGBT"), quadro("QD1", 5000)]
        circuitos, _, _ = conferencia.agrupar([elemento("QD1", 5000, 0, "7", tipo="quadro")], quadros)
        self.assertEqual(membros(circuitos), {("QGBT", "7"): ["QD1"]})


class TestLinhas(unittest.TestCase):
    def test_arvore_comeca_no_primeiro_e_liga_todos_pelo_mais_perto(self):
        self.assertEqual(conferencia.arvore([(0, 0), (5000, 0), (1000, 0), (5000, 900)]), [(0, 2), (2, 1), (1, 3)])
        self.assertEqual(conferencia.arvore([(0, 0)]), [])

    def test_arco_vai_de_borda_a_borda_dos_aneis_com_flecha(self):
        (x1, y1), (xm, ym), (x2, y2) = conferencia.arco((0, 0), 100, (1000, 0), 200, 0.1)
        self.assertAlmostEqual(math.hypot(x1, y1), 100, delta=1)
        self.assertAlmostEqual(math.hypot(x2 - 1000, y2), 200, delta=1)
        self.assertAlmostEqual(ym, 100, delta=1)
        self.assertTrue(0 < x1 < xm < x2 < 1000)

    def test_aneis_que_se_tocam_nao_tem_linha(self):
        self.assertIsNone(conferencia.arco((0, 0), 100, (150, 0), 100, 0.1))


class TestTracar(unittest.TestCase):
    def tracar(self, elementos, quadros, **opcoes):
        circuitos, sem, _ = conferencia.agrupar(elementos, quadros)
        return conferencia.tracar(circuitos, sem, **opcoes)

    def test_linhas_do_quadro_aos_elementos(self):
        item, = self.tracar([elemento("A", 1000, 0), elemento("B", 3000, 0, potencia=600.0),
                             elemento("S", 3000, 2000, tipo="interruptor", potencia=None)], [quadro("QD1")])
        self.assertEqual((item["chave"], item["pavimento"]), (("QD1", "1"), "Térreo"))
        self.assertEqual(len(item["arcos"]), 3)
        self.assertEqual(len(item["aneis"]), 3)  # o quadro não ganha anel: é de todos os circuitos
        self.assertEqual(item["textos"][0][2], "C1 · 2 pontos · 700 VA")

    def test_cada_circuito_tem_a_sua_cor_e_depois_o_seu_traco(self):
        quantidade = len(conferencia.CORES) + 2
        itens = self.tracar([elemento(f"E{i}", i * 1000, 0, str(i)) for i in range(1, quantidade + 1)], [quadro("QD1")])
        self.assertEqual(len({(i["cor"], i["traco"]) for i in itens}), quantidade)
        self.assertEqual((itens[0]["traco"], itens[-1]["traco"]), ("Solid", "Dashed"))
        self.assertNotIn(conferencia.COR_SEM_CIRCUITO, conferencia.CORES)

    def test_a_cor_e_a_mesma_quando_so_alguns_circuitos_sao_mostrados(self):
        elementos = [elemento("A", 1000, 0, "1"), elemento("B", 2000, 0, "2")]
        todos = {i["chave"]: i["cor"] for i in self.tracar(elementos, [quadro("QD1")])}
        so_um, = self.tracar(elementos, [quadro("QD1")], chaves={("QD1", "2")})
        self.assertEqual(so_um["cor"], todos[("QD1", "2")])

    def test_um_desenho_por_pavimento_dizendo_de_onde_vem_o_quadro(self):
        itens = self.tracar([elemento("A", 1000, 0), elemento("B", 1000, 0, pavimento="1º Pavimento"),
                             elemento("C", 4000, 0, pavimento="1º Pavimento")], [quadro("QD1")])
        terreo, primeiro = sorted(itens, key=lambda i: i["pavimento"], reverse=True)
        self.assertEqual((len(terreo["arcos"]), len(primeiro["arcos"])), (1, 1))
        self.assertEqual(primeiro["textos"][0][2], "C1 · 2 pontos · 200 VA · quadro no pavimento Térreo")
        self.assertEqual([i["pavimento"] for i in self.tracar(
            [elemento("A", 1000, 0), elemento("B", 1, 0, pavimento="1º Pavimento")], [quadro("QD1")],
            pavimentos={"Térreo"})], ["Térreo"])

    def test_sigla_do_quadro_so_com_mais_de_um_quadro(self):
        itens = self.tracar([elemento("A", 1000, 0, "1", "QD1"), elemento("B", 8000, 0, "1", "QD2")],
                            [quadro("QD1"), quadro("QD2", 9000)])
        self.assertEqual([i["textos"][0][2] for i in itens], ["QD1 · C1 · 1 ponto · 100 VA", "QD2 · C1 · 1 ponto · 100 VA"])

    def test_sem_circuito_so_o_anel_vermelho(self):
        itens = self.tracar([elemento("A", 1000, 0), elemento("X", 5000, 0, ""), elemento("Y", 7000, 0, "")],
                            [quadro("QD1")])
        sem = itens[-1]
        self.assertEqual((sem["chave"], sem["cor"], sem["arcos"], len(sem["aneis"])),
                         (None, conferencia.COR_SEM_CIRCUITO, [], 2))
        self.assertEqual([t for _, _, t in sem["textos"]], ["sem circuito"] * 2)
        self.assertEqual(len(self.tracar([elemento("A", 1, 0), elemento("X", 5, 0, "")], [], chaves={("", "1")})), 1)

    def test_textos_nao_se_sobrepoem_nem_caem_nos_elementos(self):
        elementos = [elemento(f"E{i}", 4000, i * 700, str(1 + i % 3)) for i in range(9)]
        itens = self.tracar(elementos, [quadro("QD1", 0, 2800)], altura_texto=140.0)
        caixas = [conferencia.caixa_do_texto(*t, 140.0) for i in itens for t in i["textos"]]
        for i, a in enumerate(caixas):
            for b in caixas[i + 1:]:
                self.assertFalse(conferencia.sobrepoem(a, b), (a, b))
            for e in elementos:
                self.assertFalse(conferencia.sobrepoem(a, (e["x"] - 50, e["y"] - 50, e["x"] + 50, e["y"] + 50)))


    def test_textos_ficam_ao_lado_das_linhas_de_todos_os_circuitos(self):
        elementos = [elemento("A", 6000, 0, "1"), elemento("B", 6000, 3000, "2"), elemento("C", 0, 5000, "3")]
        itens = self.tracar(elementos, [quadro("QD1")], altura_texto=140.0)
        pontos = [p for i in itens for a in i["arcos"] for p in conferencia.amostras(a, 50)]
        self.assertEqual(len(pontos), 3 * 50)
        for item in itens:
            x1, y1, x2, y2 = conferencia.caixa_do_texto(*item["textos"][0], 140.0)
            self.assertFalse([p for p in pontos if x1 < p[0] < x2 and y1 < p[1] < y2], item["textos"])


class TestPendencias(unittest.TestCase):
    def pendencias(self, elementos, quadros, planilha=None):
        return conferencia.pendencias(*conferencia.agrupar(elementos, quadros), len(quadros), planilha or {})

    def test_planta_certa_nao_tem_pendencia(self):
        self.assertEqual(self.pendencias([elemento("A", 0, 0)], [quadro("QD1")], {"QD1": ["1"]}), [])

    def test_sem_circuito_com_os_nomes(self):
        texto, = self.pendencias([elemento("A", 0, 0), elemento("X", 0, 0, ""), elemento("Y", 0, 0, "")], [quadro("QD1")])
        self.assertEqual(texto, "2 elementos sem circuito (círculo vermelho): X, Y.")

    def test_lista_longa_e_cortada(self):
        texto, = self.pendencias([elemento(f"X{i}", 0, 0, "") for i in range(12)], [quadro("QD1")])
        self.assertTrue(texto.endswith("X7 e mais 4."), texto)

    def test_circuito_so_na_planta_ou_so_na_planilha(self):
        textos = self.pendencias([elemento("A", 0, 0, "1"), elemento("B", 0, 0, "3")], [quadro("QD1")], {"QD1": ["1", "2"]})
        self.assertEqual(textos, ["QD1: C3 está na planta e não está na planilha de circuitos (clique em Montar circuitos).",
                                  "QD1: C2 está na planilha de circuitos e não tem elemento na planta."])

    def test_planilha_ainda_vazia_nao_e_pendencia(self):
        self.assertEqual(self.pendencias([elemento("A", 0, 0)], [quadro("QD1")], {"QD1": []}), [])

    def test_circuito_so_com_interruptor(self):
        texto, = self.pendencias([elemento("S", 0, 0, "4", tipo="interruptor")], [quadro("QD1")])
        self.assertEqual(texto, "QD1: C4 só tem interruptor, sem nenhum ponto de carga.")

    def test_quadros(self):
        textos = self.pendencias([elemento("A", 0, 0), elemento("B", 0, 0, "1", "QD9")], [quadro("QD1"), quadro("QD2", 9)])
        self.assertEqual(textos, ["O quadro QD9, informado nos elementos, não está na planta.",
                                  "1 elemento sem quadro definido, ligado ao quadro mais perto: A."])
        self.assertEqual(self.pendencias([elemento("A", 0, 0)], []), ["Nenhum quadro de distribuição na planta: "
                                                                      "as linhas ligam só os elementos."])


if __name__ == "__main__":
    unittest.main(verbosity=2)
