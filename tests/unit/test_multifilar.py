"""Diagrama multifilar na vertical (core.multifilar)."""
import itertools
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import multifilar as m

H = 10.0
QUADRO = {"numero_fases": "3", "neutro": "True", "terra": "True", "indentificacao_painel": "QD1", "origem": "QM",
          "tensao": "220", "curva_disjuntor": "C", "corrente_nominal_disjuntor": "63"}


def circuito(n, fases, dr="False", neutro="True", potencia="1000", descricao=None):
    return {"N_circuito": n, "Destino": descricao or f"Circuito {n}", "Potencia": potencia,
            "Fase_R": str("R" in fases), "Fase_S": str("S" in fases), "Fase_T": str("T" in fases), "DR": dr,
            "Neutro": neutro, "Terra": "True", "Cabo": "2.5", "Disjuntor": "16", "Curva": "C", "Corrente_DR": "30"}


def emendas(forma, barras):
    """Pares de barramentos que o desenho emenda: condutores deles na mesma altura, um por cima do outro."""
    xs = {round(i * m.PASSO_BARRA * H, 6): nome for i, nome in enumerate(barras)}
    saidas = []  # (barramento, trecho de condutor que sai do ponto de ligação dele)
    trechos = [l for l in forma["linhas"] if l[1] == l[3]]
    for x, y, raio in forma["circulos"]:
        if raio == m.RAIO_LIGACAO * H:
            saidas += [(xs[round(x, 6)], t) for t in trechos if t[1] == y and min(abs(t[0] - x), abs(t[2] - x)) < 1e-6]
    return {tuple(sorted((a, b))) for (a, p), (b, q) in itertools.combinations(saidas, 2)
            if a != b and abs(p[1] - q[1]) < 0.25 * H and max(p[0], q[0]) < min(p[2], q[2]) - 1e-6}


def textos(forma):
    return [t[2] for t in forma["textos"]]


class TestMultifilar(unittest.TestCase):
    def test_barramentos_pelos_dados_do_quadro(self):
        self.assertEqual(m.barramentos(QUADRO), ["R", "S", "T", "N", "PE"])
        self.assertEqual(m.barramentos({"numero_fases": "2", "neutro": "False", "terra": "True"}), ["R", "S", "PE"])

    def test_condutores_do_circuito(self):
        barras = m.barramentos(QUADRO)
        self.assertEqual(m.condutores(circuito("1", "R"), barras), ["R", "N", "PE"])
        self.assertEqual(m.condutores(circuito("2", "RT", neutro="False"), barras), ["R", "T", "PE"])
        self.assertEqual(m.condutores(circuito("3", "RST", neutro="False"), m.barramentos({"numero_fases": "2"})),
                         ["R", "S", "PE"])  # a fase T não existe num quadro bifásico

    def test_barramentos_na_vertical_e_circuitos_na_horizontal(self):
        forma = m.geometria(QUADRO, [circuito("1", "R"), circuito("2", "R")], H)
        barras = [l for l in forma["linhas"] if l[0] == l[2] and l[1] == 0.0 and l[3] < 0]
        self.assertEqual(sorted(l[0] for l in barras), [i * m.PASSO_BARRA * H for i in range(5)])
        y = -m.X_PRIMEIRO * H
        x_ultima = 4 * m.PASSO_BARRA * H
        depois_do_polo = (m.X_DISJUNTOR + m.RAIO_POLO * 2) * H + 0.08 * H
        # C2 à direita, meio passo abaixo: fase R depois do polo até o retângulo
        y_direita = y - m.PASSO_CONDUTOR * H / 2
        self.assertIn((x_ultima + depois_do_polo, y_direita, x_ultima + m.X_FIM * H, y_direita), forma["linhas"])
        # C1 à esquerda, espelhado: do retângulo até o polo
        self.assertIn((-m.X_FIM * H, y, -depois_do_polo, y), forma["linhas"])

    def test_circuitos_alternados_entre_a_esquerda_e_a_direita(self):
        self.assertEqual([m.lado_do_circuito(i) for i in range(4)], [m.ESQUERDA, m.DIREITA, m.ESQUERDA, m.DIREITA])
        forma = m.geometria(QUADRO, [circuito(str(n), "R") for n in (1, 2, 3, 4)], H)
        x_ultima = 4 * m.PASSO_BARRA * H
        esquerda, direita = [c for c in forma["cargas"] if c[2] <= 0], [c for c in forma["cargas"] if c[0] >= x_ultima]
        self.assertEqual((len(esquerda), len(direita)), (2, 2))
        self.assertEqual({c[2] for c in esquerda}, {-m.X_FIM * H})  # espelho: mesma distância dos barramentos
        self.assertEqual({c[0] for c in direita}, {x_ultima + m.X_FIM * H})
        for c1, c2 in zip(esquerda, direita):  # C1 e C2 frente a frente, C2 meio passo abaixo...
            self.assertAlmostEqual(c1[1] - c2[1], m.PASSO_CONDUTOR * H / 2)
        self.assertLess(esquerda[1][1], esquerda[0][3])  # ...e C3 embaixo de C1
        self.assertAlmostEqual(forma["esquerda"], -(m.X_FIM + m.LARGURA_CARGA) * H)
        numeros = {t[2]: t[0] for t in forma["textos"] if t[2] in ("C1", "C2", "C3", "C4")}
        self.assertTrue(numeros["C1"] < 0 and numeros["C3"] < 0 and numeros["C2"] > x_ultima and numeros["C4"] > x_ultima)

    def test_condutores_dos_dois_lados_nao_se_emendam(self):
        barras = m.barramentos(QUADRO)
        monofasico, bifasico = circuito("1", "R"), circuito("2", "RS", neutro="False")
        for circuitos in ([monofasico, bifasico], [bifasico, monofasico]):  # o N de um lado e a fase S do outro
            self.assertEqual(emendas(m.geometria(QUADRO, circuitos, H), barras), set())
        reserva = {"N_circuito": "9", "Destino": "Reserva"}
        tipos = [circuito("1", "R"), circuito("1", "T"), circuito("1", "ST", neutro="False"),
                 circuito("1", "RST", neutro="False"), circuito("1", "RST"), reserva]
        for circuitos in itertools.product(tipos, repeat=5):  # lados com alturas diferentes
            self.assertEqual(emendas(m.geometria(QUADRO, circuitos, H), barras), set())

    def test_um_polo_por_fase_e_ligacao_em_cada_barramento(self):
        forma = m.geometria(QUADRO, [circuito("1", "R"), circuito("2", "RST", neutro="False")], H)
        self.assertEqual(len([a for a in forma["arcos"] if a[3] == 0.0]), 4)  # 1 + 3 polos dos circuitos
        self.assertEqual(len([a for a in forma["arcos"] if a[3] == -90.0]), 3)  # disjuntor geral tripolar
        ligacoes = [c for c in forma["circulos"] if c[2] == m.RAIO_LIGACAO * H]
        self.assertEqual(len(ligacoes), 3 + 4)  # R, N, PE do primeiro; R, S, T, PE do segundo

    def test_dr_interrompe_fases_e_neutro_mas_nao_o_terra(self):
        forma = m.geometria(QUADRO, [circuito("1", "R", dr="True"), circuito("2", "R", dr="True")], H)
        y = -m.X_PRIMEIRO * H
        for x_entrada, y in ((4 * m.PASSO_BARRA * H + (m.X_DR - m.LARGURA_DR / 2) * H,
                              y - m.PASSO_CONDUTOR * H / 2),  # C2, à direita
                             (-(m.X_DR + m.LARGURA_DR / 2) * H, y)):  # C1, à esquerda (vem do retângulo)
            cortados = {l[1] for l in forma["linhas"]  # trechos de condutor que param na entrada do DR
                        if l[1] == l[3] and l[2] > l[0] and abs(l[2] - x_entrada) < 1e-6}
            self.assertEqual(cortados, {y, y - m.PASSO_CONDUTOR * H})  # R e N, não o PE
        self.assertIn("DR", textos(forma))
        self.assertIn("30mA", textos(forma))

    def test_circuito_de_grupo_mostra_o_dr_do_grupo(self):
        forma = m.geometria(QUADRO, [dict(circuito("1", "R"), Grupo_DR="DR1"), dict(circuito("2", "S"), Grupo_DR="DR1")],
                            H)
        self.assertEqual(textos(forma).count("DR1"), 2)  # o mesmo DR passa pelos dois
        self.assertEqual(textos(forma).count("30mA"), 2)
        self.assertNotIn("DR", textos(forma))

    def test_idr_na_entrada_abraca_fases_e_neutro(self):
        sem = m.geometria(QUADRO, [circuito("1", "R")], H)
        com = m.geometria(dict(QUADRO, IDR="True"), [circuito("1", "R")], H)
        self.assertIn("IDR 4P 63 A, 30mA", textos(com))  # disjuntor geral de 63 A
        x_pe = 4 * m.PASSO_BARRA * H
        topo = m.Y_IDR_TOPO * H
        barras = {i * m.PASSO_BARRA * H for i in range(5)}
        cortadas = {l[0] for l in com["linhas"] if l[0] == l[2] and l[0] in barras and abs(l[3] - topo) < 1e-6}
        self.assertEqual(cortadas, {i * m.PASSO_BARRA * H for i in range(4)})  # R, S, T, N; o PE passa
        self.assertNotIn(x_pe, cortadas)
        self.assertEqual(len(com["linhas"]) - len(sem["linhas"]), 4 + 4)  # um trecho a mais por condutor e 4 lados

    def test_cada_circuito_termina_num_retangulo_com_numero_e_descricao(self):
        forma = m.geometria(QUADRO, [circuito("1", "R"), circuito("2", "R"),
                                     circuito("3", "RST", descricao="Motor da bomba de recalque")], H)
        self.assertEqual(len(forma["cargas"]), 3)
        forma["cargas"] = [forma["cargas"][0], forma["cargas"][2]]  # C1 e C3, do mesmo lado
        x1, topo, x2, base = forma["cargas"][1]
        self.assertGreater(x2 - x1, m.LARGURA_CARGA * H)  # alargado para a descrição
        dentro = [t for t in forma["textos"] if x1 < t[0] < x2 and base < t[1] < topo]
        self.assertEqual([t[2] for t in dentro], ["C3", "Motor da bomba de recalque"])
        self.assertLess(forma["cargas"][1][1], forma["cargas"][0][3])  # um embaixo do outro

    def test_textos_do_circuito_e_do_quadro(self):
        forma = m.geometria(QUADRO, [circuito("1", "R")], H)
        for esperado in ("C1", "C16A", "#2,5 mm² · 1000 W", "Circuito 1", "C63A", "de QM",
                         "Multifilar QD1 · 220 V", "PE", "N"):
            self.assertIn(esperado, textos(forma))

    def test_circuitos_um_embaixo_do_outro(self):
        um = m.geometria(QUADRO, [circuito("1", "R")], H)
        dois = m.geometria(QUADRO, [circuito("1", "R"), circuito("2", "R")], H)
        tres = m.geometria(QUADRO, [circuito("1", "R"), circuito("2", "R"), circuito("3", "R")], H)
        # o 2º vai para o outro lado, meio passo abaixo
        self.assertAlmostEqual(dois["altura"] - um["altura"], m.PASSO_CONDUTOR * H / 2)
        self.assertAlmostEqual(tres["altura"] - um["altura"], m.altura_do_circuito(3, H))
        for n in range(1, 6):  # passos inteiros, para os dois lados não saírem das linhas deles
            passos = m.altura_do_circuito(n, H) / (m.PASSO_CONDUTOR * H)
            self.assertAlmostEqual(passos, round(passos))


if __name__ == "__main__":
    unittest.main()
