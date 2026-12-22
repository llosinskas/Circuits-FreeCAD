"""Disjuntor geral calculado, circuitos de reserva e o desenho deles no unifilar e no multifilar."""
import unittest

from freecad.Circuits.core import disjuntor_geral as dg
from freecad.Circuits.core import multifilar, quadro, quadro_3d, quadro_cargas
from freecad.Circuits.core import unifilar as u

H = 100.0
PROJETO = {"tensao_fn": 127.0, "tensao_ff": 220.0}


def c(numero, potencia, fases, disjuntor, corrente, destino="Tomadas"):
    return {"N_circuito": str(numero), "Destino": destino, "Potencia": str(potencia), "Tensao": "127",
            "Corrente": str(corrente), "Disjuntor": str(disjuntor), "Curva": "C", "Cabo": "2.5", "Neutro": "True",
            "Terra": "True", "DR": "False", "Grupo_DR": "", "Corrente_DR": "",
            **{f"Fase_{f}": str(f in fases) for f in "RST"}}


CIRCUITOS = [c(1, 1000, "R", 10, 7.9), c(2, 1800, "S", 20, 14.2), c(3, 5500, "ST", 32, 25, "Chuveiro")]


class TestDisjuntorGeral(unittest.TestCase):
    def test_em_branco_e_calculado(self):
        dados, avisos = dg.completar({"numero_fases": "3", "tensao": "127", "neutro": "True",
                                      "curto_circuito": "5"}, CIRCUITOS, PROJETO)
        self.assertEqual(avisos, [])
        self.assertEqual(dados["corrente_nominal_disjuntor"], "40")  # acima do disjuntor de 32 A
        self.assertEqual((dados["curva_disjuntor"], dados["corrente_curto_circuito"], dados["bitola"]), ("C", "6", "10"))
        self.assertEqual(u.texto_disjuntor_geral(dados), "C40A 6kA")
        self.assertEqual(dados["potencia_instalada"], "8.3")

    def test_fase_mais_carregada_manda(self):
        juntos = [c(n, 1270, "R", 16, 10) for n in range(1, 7)]
        dados = {"numero_fases": "3", "potencia_demanda": "7.62"}  # sem diversidade: 60 A na fase R
        self.assertAlmostEqual(dg.corrente_de_projeto(dados, juntos, PROJETO), 60.0)
        self.assertEqual(dg.completar(dados, juntos, PROJETO)[0]["corrente_nominal_disjuntor"], "63")

    def test_o_digitado_fica_e_avisa(self):
        dados, avisos = dg.completar({"numero_fases": "3", "corrente_nominal_disjuntor": "20", "curva_disjuntor": "B",
                                      "bitola": "1.5", "curto_circuito": "10", "corrente_curto_circuito": "6"},
                                     CIRCUITOS, PROJETO)
        self.assertEqual((dados["corrente_nominal_disjuntor"], dados["curva_disjuntor"], dados["bitola"]),
                         ("20", "B", "1.5"))
        texto = " ".join(avisos)
        for trecho in ("maior disjuntor de circuito (32 A)", "cabo de entrada de 1,5 mm²", "6 kA menor que o curto"):
            self.assertIn(trecho, texto)

    def test_fases_do_quadro(self):
        self.assertEqual(dg.fases_do_quadro({}, CIRCUITOS), 3)
        self.assertEqual(dg.fases_do_quadro({"numero_fases": ""}, CIRCUITOS[:1]), 1)
        _, avisos = dg.completar({"numero_fases": "1"}, CIRCUITOS, PROJETO)
        self.assertIn("circuitos 2, 3 usam outras", avisos[0])

    def test_tensao_de_linha_vira_de_fase(self):
        self.assertEqual(dg.tensao_de_fase({"tensao": "220"}, 3, PROJETO), 127.0)
        self.assertEqual(dg.tensao_de_fase({"tensao": "220"}, 1, PROJETO), 220.0)
        self.assertAlmostEqual(dg.tensao_de_fase({"tensao": "380"}, 3, PROJETO), 219.39, places=1)
        self.assertEqual(dg.tensao_de_fase({}, 3, PROJETO), 127.0)

    def test_so_com_a_demanda_e_sem_nada(self):
        dados, _ = dg.completar({"numero_fases": "3", "potencia_demanda": "20"}, [], PROJETO)
        self.assertEqual(dados["corrente_nominal_disjuntor"], "63")  # 20 kW / (3 · 127 V) = 52,5 A
        dados, avisos = dg.completar({}, [], PROJETO)
        self.assertEqual(u.texto_disjuntor_geral(dados), "")
        self.assertEqual(len(avisos), 1)

    def test_reserva_nao_conta(self):
        com = quadro_cargas.com_reservas(CIRCUITOS, 3)
        base = {"numero_fases": "3"}
        self.assertEqual(dg.completar(base, com, PROJETO), dg.completar(base, CIRCUITOS, PROJETO))

    def test_desenho(self):
        for fases in (1, 2, 3):
            forma = u.disjuntor_geral(H, fases)
            self.assertEqual(len(forma["linhas"]), fases)
            topo = u.Y_ENTRADA_QUADRO * H + 1.5 * H
            self.assertTrue(all(l[1] < topo < l[3] for l in forma["linhas"]))
            self.assertLess(max(l[3] for l in forma["linhas"]), 5 * H)  # não chega ao texto da proteção
        self.assertEqual(u.linhas_do_quadro({"potencia_demanda": "8", "material_quadro": " "}), ["Demanda: 8 kW"])


class TestReservas(unittest.TestCase):
    def test_quantidade_pedida(self):
        linhas = quadro_cargas.com_reservas(CIRCUITOS, 4)
        self.assertEqual([l["N_circuito"] for l in linhas if quadro.eh_reserva(l)], ["4", "5", "6", "7"])
        self.assertEqual(len(quadro_cargas.com_reservas(linhas, 4)), 7)  # repetir não duplica
        self.assertEqual(quadro_cargas.com_reservas(CIRCUITOS, 0), CIRCUITOS)

    def test_retirar_so_as_vazias_do_fim(self):
        linhas = quadro_cargas.com_reservas(CIRCUITOS, 4)
        self.assertEqual(quadro_cargas.reservas_a_retirar(linhas, 2), ["6", "7"])
        self.assertEqual(quadro_cargas.reservas_a_retirar(linhas, 4), [])
        linhas[-1]["Disjuntor"] = "20"  # preenchida pelo usuário
        self.assertEqual(quadro_cargas.reservas_a_retirar(linhas, 0), ["4", "5", "6"])

    def test_modulos_livres(self):
        self.assertEqual(quadro.espacos_de_reserva(CIRCUITOS), 2)  # NBR 5410
        self.assertEqual(quadro.espacos_de_reserva(quadro_cargas.com_reservas(CIRCUITOS, 5)), 5)
        self.assertEqual(quadro_3d.dispositivos({"numero_fases": "3"}, quadro_cargas.com_reservas(CIRCUITOS, 5))[1], 5)

    def test_unifilar_reserva_no_fim_sem_condutores(self):
        linhas = quadro_cargas.com_reservas(CIRCUITOS, 1)
        linhas.append(c(9, 500, "R", 10, 4))
        self.assertEqual([l["N_circuito"] for l in u.ordem_do_desenho(linhas)], ["1", "2", "3", "9", "4"])
        forma = u.geometria_reserva(H)
        self.assertEqual(max(l[2] for l in forma["linhas"]), u.X_FIM_RESERVA * H)
        self.assertEqual(len(forma["linhas"]), 3)  # chegada, saída livre e um polo

    def test_multifilar_reserva_sem_fase_e_so_o_espaco(self):
        dados = {"numero_fases": "3", "neutro": "True", "terra": "True"}
        antes = multifilar.geometria(dados, CIRCUITOS, H)
        depois = multifilar.geometria(dados, quadro_cargas.com_reservas(CIRCUITOS, 1), H)
        self.assertEqual(len(depois["cargas"]), 4)
        self.assertEqual(len(depois["arcos"]), len(antes["arcos"]))  # sem disjuntor
        self.assertIn("Reserva", [t[2] for t in depois["textos"]])


if __name__ == "__main__":
    unittest.main()
