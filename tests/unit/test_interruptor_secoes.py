"""Interruptor de uma ou mais seções: cortes do círculo, fixação pela linha e uma letra por seção."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

from freecad.Circuits.core import bim, identificacao, rede, revisao, simbolos, tracado


class TestSimbolo(unittest.TestCase):
    def cortes(self, secoes, **k):
        uma = len(simbolos.geometria_interruptor("Simples", 200, **k))
        return simbolos.geometria_interruptor("Simples", 200, secoes, **k)[uma:]

    def test_um_corte_por_secao(self):
        self.assertEqual(self.cortes(1), [])
        self.assertEqual(self.cortes(2), [("linha", 0, -80.0, 0, 80.0)])  # cortado ao meio
        for secoes in (3, 4, 5, 6):
            cortes = self.cortes(secoes)
            self.assertEqual(len(cortes), secoes)
            for _, x1, y1, x2, y2 in cortes:
                self.assertEqual((x1, y1), (0, 0))
                self.assertAlmostEqual(math.hypot(x2, y2), 80.0)
                self.assertGreater(abs(math.degrees(math.atan2(y2, x2))), 20)  # não continua a linha do símbolo

    def test_fixado_pela_linha(self):
        formas = simbolos.geometria_interruptor("Simples", 200, 2, "Linha")
        self.assertEqual(formas, [("circulo", 120.0, 0, 80.0), ("linha", 40.0, 0, 0.0, 0),
                                  ("linha", 120.0, -80.0, 120.0, 80.0)])
        self.assertEqual(simbolos.limites_de(formas), (0.0, -80.0, 200.0, 80.0))  # todo do lado do ambiente

    def test_sigla_do_tipo_sempre_de_pe(self):
        for tipo, linhas in (("Simples", 9), ("Paralelo", 6), ("Intermediário", 7)):
            for angulo in (0, 90, 180, 270):
                sigla = simbolos.sigla_interruptor(tipo, 200, "Linha", angulo)
                self.assertEqual(len(sigla), linhas)
                a = math.radians(angulo)
                na_planta = [("linha", x1 * math.cos(a) - y1 * math.sin(a), x1 * math.sin(a) + y1 * math.cos(a),
                              x2 * math.cos(a) - y2 * math.sin(a), x2 * math.sin(a) + y2 * math.cos(a))
                             for _, x1, y1, x2, y2 in sigla]
                x1, y1, x2, y2 = simbolos.limites_de(na_planta)
                self.assertAlmostEqual(y2 - y1, 60.0)  # altura da letra, na vertical da planta
                self.assertGreater(simbolos.limites_de(sigla)[0], 200.0)  # depois do círculo
        self.assertLess(simbolos.limites_de(simbolos.sigla_interruptor("Paralelo", 200))[2], -80.0)

    def test_caixa(self):
        self.assertEqual([simbolos.caixa_do_interruptor(n) for n in (1, 3, 4)], ["4x2", "4x2", "4x4"])


class TestLetras(unittest.TestCase):
    def test_letras(self):
        self.assertEqual(identificacao.letras_do_comando(" A, b;c "), ["a", "b", "c"])
        self.assertEqual(identificacao.letras_do_comando(""), [])
        self.assertEqual(identificacao.proximo_comando(["a,b", "d"]), "c")

    def test_uma_secao_por_grupo_de_luzes(self):
        ligar = identificacao.ligar_secoes
        self.assertEqual(ligar([("", 2)], [""], ["a"]), ("b", ["b"]))
        self.assertEqual(ligar([("b", 2)], [""], ["a", "b"]), ("c", ["b,c"]))
        self.assertEqual(ligar([("b,c", 2)], ["c", ""], ["a", "b"]), ("c", ["b,c"]))  # mais uma luz no grupo c
        self.assertEqual(ligar([("b,c", 2)], [""], ["a", "b"]), ("c", ["b,c"]))  # a seção c estava sem luz
        with self.assertRaises(ValueError):
            ligar([("b,c", 2)], [""], ["b", "c"])

    def test_passa_luzes_para_a_tecla_escolhida(self):
        ligar = identificacao.ligar_tecla
        # as luzes estavam todas na tecla a: metade vai para a tecla livre, com letra nova
        self.assertEqual(ligar([("a", 2)], 1, ["a"], ["a", "c"], []), ("b", ["a,b"], False))
        self.assertEqual(ligar([("a,b", 2)], 0, ["b"], ["a", "b"], []), ("a", ["a,b"], False))
        self.assertEqual(ligar([("a,b", 2)], 1, [""], ["a", "b"], []), ("b", ["a,b"], False))
        # a tecla livre junto com o outro paralelo, que já tem letra
        self.assertEqual(ligar([("a", 2), ("d", 1)], 1, ["d"], ["a"], []), ("d", ["a,d", "d"], False))

    def test_troca_as_luzes_da_tecla(self):
        ligar = identificacao.ligar_tecla
        # ninguém mais usa a letra: ela fica, e as luzes antigas são soltas
        self.assertEqual(ligar([("a,b", 2)], 0, [""], ["a", "b"], ["c"], trocar=True), ("a", ["a,b"], True))
        # a letra é de outro interruptor: a tecla ganha uma nova e as luzes dele não mudam
        self.assertEqual(ligar([("a,b", 2)], 0, [""], ["a", "b"], ["a"], trocar=True), ("c", ["c,b"], False))

    def test_outro_interruptor_sem_tecla_livre(self):
        with self.assertRaises(ValueError):
            identificacao.ligar_tecla([("a", 2), ("d,e", 2)], 0, [""], ["d", "e"], [])

    def test_tecla_sugerida(self):
        sugerir = identificacao.tecla_sugerida
        self.assertEqual(sugerir("", 2, [""], []), 0)
        self.assertEqual(sugerir("a", 2, [""], ["a"]), 1)  # o segundo grupo
        self.assertEqual(sugerir("a", 2, ["a", "a"], ["a"]), 1)  # separar luzes que estavam juntas
        self.assertEqual(sugerir("a", 2, ["a", "a"], []), 0)  # o grupo inteiro, de novo
        self.assertEqual(sugerir("a,b", 2, ["b", ""], ["a"]), 1)  # mais uma luz no grupo b
        self.assertEqual(sugerir("a,b", 2, [""], ["a"]), 1)  # a tecla b está sem luz
        self.assertIsNone(sugerir("a,b", 2, [""], ["a", "b"]))  # nenhuma livre

    @staticmethod
    def _renumerar(*itens):
        """itens: (id, letras, secoes ou None na luz, x, circuito, pavimento, compartilha)."""
        chaves = ("id", "letras", "secoes", "x", "circuito", "pavimento", "compartilha")
        return identificacao.renumerar([dict(zip(chaves, i), y=0.0, cota=i[5]) for i in itens])

    def test_renumera_letras_repetidas(self):
        # dois cômodos iguais, copiados: cada luz fica com o interruptor mais perto
        novo = self._renumerar(("S1", ["a"], 1, 0, "1", 0, False), ("L1", ["a"], None, 100, "1", 0, False),
                               ("S2", ["a"], 1, 5000, "1", 0, False), ("L2", ["a"], None, 5100, "1", 0, False))
        self.assertEqual(novo, {"S1": ["a"], "L1": ["a"], "S2": ["b"], "L2": ["b"]})

    def test_renumera_pelo_circuito_antes_da_distancia(self):
        novo = self._renumerar(("S1", ["a"], 1, 0, "1", 0, False), ("S2", ["a"], 1, 5000, "2", 0, False),
                               ("L2", ["a"], None, 100, "2", 0, False))
        self.assertEqual(novo, {"S1": ["a"], "S2": ["b"], "L2": ["b"]})

    def test_separa_com_a_luz_selecionada(self):
        # L1 está mais perto do S2, mas foi selecionada com o S1; o S2 e a L2 não mudam
        chaves = ("id", "letras", "secoes", "x")
        itens = [dict(zip(chaves, i), y=0.0, cota=0.0, circuito="1", pavimento="", compartilha=False)
                 for i in (("S1", ["a"], 1, 0), ("S2", ["a"], 1, 5000), ("L1", ["a"], 0, 4900), ("L2", ["a"], 0, 5100))]
        self.assertEqual(identificacao.separar_teclas(itens, {"S1", "L1"}), {"S1": ["b"], "L1": ["b"]})
        self.assertEqual(identificacao.separar_teclas(itens, {"L1"}), {})

    def test_renumera_em_sequencia_com_todas_as_teclas(self):
        novo = self._renumerar(("S1", ["f"], 2, 0, "1", 0, False), ("L1", ["f"], None, 10, "1", 0, False),
                               ("S2", ["k"], 1, 50, "1", 3000, False), ("L3", ["z"], None, 10, "1", 0, False),
                               ("L4", [], None, 10, "1", 0, False))
        self.assertEqual(novo, {"S1": ["a", "b"], "L1": ["a"], "S2": ["c"], "L3": ["d"], "L4": []})

    def test_renumera_paralelos_juntos(self):
        par = [("P1", ["c"], 1, 0, "1", 0, True), ("P2", ["c"], 1, 9000, "1", 3000, True)]
        self.assertEqual(self._renumerar(*par), {"P1": ["a"], "P2": ["a"]})  # a escada, um em cada pavimento
        # pavimentos copiados, cada um com o seu par
        novo = self._renumerar(*[(f"P{z}{i}", ["c"], 1, i, "1", z, True) for z in (0, 3000) for i in (0, 1)])
        self.assertEqual(novo, {"P00": ["a"], "P01": ["a"], "P30000": ["b"], "P30001": ["b"]})

    def test_paralelo_na_mesma_caixa(self):
        self.assertEqual(identificacao.ligar_secoes([("a", 2), ("a", 1)], [""], ["a"]), ("b", ["a,b", "b"]))

    def test_uma_secao_como_antes(self):
        self.assertEqual(identificacao.ligar_secoes([("a", 1)], [""], ["a"]), ("b", ["b"]))

    def test_condutores(self):
        def c(tipo, secoes):
            return identificacao.condutores_no_ponto("interruptor", tipo_interruptor=tipo, secoes=secoes)
        self.assertEqual([c("Simples", 1), c("Simples", 3), c("Paralelo", 2), c("Intermediário", 2)],
                         ["F+R", "F+3R", "F+4R", "8R"])


def caixa(nome, x, tipo, **k):
    return dict({"id": nome, "nome": nome, "x": float(x), "y": 0.0, "altura": 0.0, "tipo": tipo, "circuito": "",
                 "comando": "", "quadro": "", "fases": 1, "tipo_circuito": "ILUM", "pavimento": ""}, **k)


class TestUsos(unittest.TestCase):
    def test_um_retorno_por_secao(self):
        caixas = [caixa("QD", 0, "quadro", refs={"QD"}), caixa("S", 1000, "interruptor", circuito="1", comando="a,b"),
                  caixa("L1", 3000, "ponto", circuito="1", comando="a"),
                  caixa("L2", 5000, "ponto", circuito="1", comando="b")]
        caminho = {"pontos": [(0, 0), (1000, 0), (3000, 0), (5000, 0)], "altura": 0.0, "diametro": "3/4"}
        info = lambda *a: {"secao": 1.5, "fases": 1, "neutro": True, "terra": True}  # noqa: E731
        self.assertAlmostEqual(rede.analisar([caminho], caixas, info)["fios"][(1.5, "retorno")],
                               2.0 + 4.0 + 2 * 0.6)  # folga de 0,3 m em cada ponta

    def test_fiacao_automatica_liga_a_uma_das_luzes(self):
        caixas = [caixa("QD", 0, "quadro", refs={"QD"}, altura=1500.0),
                  caixa("L1", 3000, "ponto", comando="c", altura=2800.0),
                  caixa("L2", 5000, "ponto", comando="b", altura=2800.0),
                  caixa("S", 2900, "interruptor", comando="a,b", altura=1200.0)]
        trechos = tracado.tracar(caixas)["trechos"]
        self.assertEqual([t["de"] for t in trechos if t["ate"] == "S"], ["L2"])

    def test_revisao(self):
        def c(nome, **k):
            return dict({"nome": nome, "pavimento": "T", "comando": ""}, **k)
        s, l1 = c("S", interruptor=True, comando="a,b", secoes=3), c("L1", luz=True, comando="a")
        revisao.verificar([s, l1])
        self.assertEqual(l1["verificacao"], "")
        self.assertEqual(s["verificacao"], "2 de 3 seções com comando; comando b sem luz no pavimento")

    def test_bim(self):
        dados = bim.do_interruptor({"tipo": "Simples", "secoes": 2})
        self.assertIn("NumberOfGangs", str(dados))
        self.assertIn(("Pset_SwitchingDeviceTypeCommon", "NumberOfGangs", "IfcCountMeasure", 2), dados["propriedades"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
