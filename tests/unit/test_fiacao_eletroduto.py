"""Simbologia da fiação nos eletrodutos: um grupo de marcas por circuito, com o número (core/fiacao_eletroduto.py)."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import fiacao_eletroduto as fe


def cabos(circuito, secao, funcoes):
    return [{"secao": secao, "funcao": f, "circuito": circuito} for f in funcoes]


TOMADA = cabos("C2", 2.5, ["fase", "neutro", "terra"])
LUZ = cabos("C1", 1.5, ["fase", "retorno", "retorno"])


def trecho(de, ate, condutores, dono="E1", **extra):
    comprimento = math.hypot(ate[0] - de[0], ate[1] - de[1]) / 1000.0
    return dict({"dono": dono, "tipo": "eletroduto", "comprimento": comprimento, "condutores": condutores,
                 "de": de, "ate": ate}, **extra)


def tracos(item, altura):
    """Os traços dos condutores do desenho: os segmentos com a altura inteira do traço."""
    h = altura * fe.ALTURA_TRACO
    return [s for s in item["segmentos"] if abs(math.hypot(s[2] - s[0], s[3] - s[1]) - h) < 1e-6]


class TestGrupos(unittest.TestCase):
    def test_um_grupo_por_circuito_com_o_numero_e_a_secao(self):
        self.assertEqual(
            fe.grupos(TOMADA + LUZ),
            [{"circuito": "C1", "condutores": ["F", "R", "R"], "comandos": ["", "", ""], "linhas": ["C1", "#1,5"]},
             {"circuito": "C2", "condutores": ["F", "N", "T"], "comandos": ["", "", ""], "linhas": ["C2", "#2,5"]}])

    def test_circuitos_em_ordem_numerica(self):
        condutores = cabos("C10", 2.5, ["fase"]) + cabos("C2", 2.5, ["fase"]) + cabos("QD2 C1", 2.5, ["fase"])
        self.assertEqual([g["circuito"] for g in fe.grupos(condutores)], ["C2", "C10", "QD2 C1"])

    def test_nao_escreve_o_quadro_so_o_numero(self):
        condutores = [dict(c, numero="C1") for c in cabos("QD2 C1", 2.5, ["fase"]) + cabos("QD1 C1", 2.5, ["fase"])]
        condutores += [dict(c, numero="C2") for c in cabos("QD1 C2", 2.5, ["fase"])]
        lista = fe.grupos(condutores)  # o C1 de cada quadro continua num grupo próprio
        self.assertEqual([g["circuito"] for g in lista], ["QD1 C1", "QD2 C1", "QD1 C2"])
        self.assertEqual([g["linhas"][0] for g in lista], ["C1", "C1", "C2"])

    def test_secoes_diferentes_do_mesmo_circuito_ficam_separadas(self):
        condutores = cabos("C1", 4, ["fase", "neutro"]) + cabos("C1", 1.5, ["retorno"])
        self.assertEqual([(g["condutores"], g["linhas"]) for g in fe.grupos(condutores)],
                         [(["R"], ["C1", "#1,5"]), (["F", "N"], ["C1", "#4"])])

    def test_sem_circuito_so_a_secao(self):
        self.assertEqual(fe.grupos(cabos("", 1.5, ["retorno"]))[0]["linhas"], ["#1,5"])

    def test_sem_condutores(self):
        self.assertEqual(fe.grupos([]), [])


class TestDesenhoNaLinha(unittest.TestCase):
    def test_marcas_cruzam_o_eletroduto_separadas_por_circuito(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA + LUZ)], altura=100)
        self.assertFalse(item["chamada"])
        linhas = tracos(item, 100)
        self.assertEqual(len(linhas), 6)  # 3 condutores de cada circuito
        for x1, y1, x2, y2 in linhas:  # perpendiculares ao eletroduto e centrados nele
            self.assertAlmostEqual(x1, x2)
            self.assertAlmostEqual(y1 + y2, 0.0)
        xs = sorted(s[0] for s in linhas)
        dentro, entre = xs[1] - xs[0], xs[3] - xs[2]
        self.assertGreater(entre, 2 * dentro)  # os circuitos não se confundem
        self.assertAlmostEqual((item["textos"][0]["x"]), (xs[0] + xs[2]) / 2)  # o número embaixo das marcas dele
        self.assertAlmostEqual((item["textos"][1]["x"]), (xs[3] + xs[5]) / 2)
        self.assertEqual([t["linhas"] for t in item["textos"]], [["C1", "#1,5"], ["C2", "#2,5"]])

    def test_no_meio_do_trecho_e_texto_do_lado_direito(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)], altura=100)
        texto = item["textos"][0]
        self.assertAlmostEqual(texto["x"], 2000.0)
        self.assertLess(texto["y"] + 100, -50)  # o topo do texto abaixo dos traços (o Ø fica em cima)
        self.assertEqual(texto["angulo"], 0.0)

    def test_marca_de_cada_funcao_e_a_da_simbologia(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)], altura=100)
        self.assertEqual(len(item["segmentos"]), 5)  # F: traço; N: traço e barra; T: traço e barra
        self.assertEqual(item["condutores"], "F+N+T")
        self.assertEqual(item["circuitos"], ["C2"])

    def test_desenhado_ao_contrario_fica_legivel(self):
        ida, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)])
        volta, = fe.desenhar([trecho((4000, 0), (0, 0), TOMADA)])
        self.assertEqual(ida["textos"], volta["textos"])
        self.assertEqual(ida["segmentos"], volta["segmentos"])

    def test_trecho_vertical_na_planta_le_de_baixo_para_cima(self):
        item, = fe.desenhar([trecho((0, 4000), (0, 0), TOMADA)], altura=100)
        self.assertEqual(item["textos"][0]["angulo"], 90.0)
        self.assertGreater(item["textos"][0]["x"], 50)  # à direita da linha
        for x1, y1, x2, y2 in tracos(item, 100):
            self.assertAlmostEqual(y1, y2)

    def test_um_desenho_por_conteudo_no_trecho_mais_longo(self):
        itens = fe.desenhar([trecho((0, 0), (1000, 0), TOMADA), trecho((1000, 0), (6000, 0), TOMADA),
                             trecho((6000, 0), (9000, 0), LUZ), trecho((0, 0), (0, 3000), [], dono="E2")])
        self.assertEqual([(i["circuitos"], round(i["textos"][0]["x"])) for i in itens], [(["C2"], 3500), (["C1"], 7500)])

    def test_eletrocalha_nao_tem_marcas(self):
        self.assertEqual(fe.desenhar([dict(trecho((0, 0), (4000, 0), TOMADA), tipo="bandeja")]), [])

    def test_foge_do_obstaculo_no_meio(self):
        meio = fe.retangulo(1900, -400, 2100, 400)
        item, = fe.desenhar([trecho((0, 0), (6000, 0), TOMADA), ], altura=100,
                            obstaculos={"": [fe.retangulo(2900, -400, 3100, 400)]})
        self.assertFalse(item["chamada"])
        self.assertGreater(abs(item["textos"][0]["x"] - 3000), 200)
        outro, = fe.desenhar([trecho((0, 0), (6000, 0), TOMADA, pavimento="1º Pavimento")], altura=100,
                             obstaculos={"Térreo": [meio]})
        self.assertAlmostEqual(outro["textos"][0]["x"], 3000)  # o obstáculo é de outro pavimento


class TestComandoDoRetorno(unittest.TestCase):
    """A letra do comando fica embaixo do traço de cada retorno."""

    DUPLO = cabos("C1", 1.5, ["fase", "neutro"]) + [
        {"secao": 1.5, "funcao": "retorno", "circuito": "C1", "comando": letra} for letra in ("b", "a")]

    def letras(self, item):
        return [t for t in item["textos"] if not t["linhas"][0].startswith(("C", "#"))]

    def test_grupo_traz_a_letra_de_cada_retorno_em_ordem(self):
        grupo, = fe.grupos(self.DUPLO)
        self.assertEqual((grupo["condutores"], grupo["comandos"]), (["F", "N", "R", "R"], ["", "", "a", "b"]))

    def test_letra_embaixo_do_traco_dela(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), self.DUPLO + TOMADA)], altura=100)
        xs = sorted(s[0] for s in tracos(item, 100))
        letras = self.letras(item)
        self.assertEqual([t["linhas"] for t in letras], [["a"], ["b"]])
        for letra, x in zip(letras, xs[2:4]):
            self.assertAlmostEqual(letra["x"], x)
            self.assertLess(letra["y"] + 100, -60)  # o topo da letra abaixo do pé do traço
        self.assertGreater(xs[3] - xs[2], 62)  # uma letra não encosta na outra
        numeros = [t for t in item["textos"] if t not in letras]
        self.assertEqual(len({round(t["y"], 6) for t in numeros}), 1)  # C1 e C2 na mesma altura
        self.assertLess(numeros[0]["y"] + 100, letras[0]["y"])  # embaixo das letras

    def test_textos_ficam_dentro_da_area(self):
        for ate in ((4000, 0), (500, 0), (0, 4000)):
            item, = fe.desenhar([trecho((0, 0), ate, self.DUPLO)], altura=100)
            xs, ys = [p[0] for p in item["area"]], [p[1] for p in item["area"]]
            for t in item["textos"]:
                for x, y in fe.caixa_do_texto(t["x"], t["y"], t["angulo"], t["linhas"], 100, centrado=True):
                    self.assertTrue(min(xs) - 1 <= x <= max(xs) + 1 and min(ys) - 1 <= y <= max(ys) + 1, (ate, t))

    def test_sem_comando_o_desenho_nao_muda(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), LUZ)], altura=100)
        self.assertEqual(self.letras(item), [])
        self.assertAlmostEqual(item["textos"][0]["y"], -180.0)

    def test_trechos_com_comandos_diferentes_nao_se_juntam(self):
        a, b = ([{"secao": 1.5, "funcao": "retorno", "circuito": "C1", "comando": letra}] for letra in "ab")
        itens = fe.desenhar([trecho((0, 0), (4000, 0), a), trecho((4000, 0), (8000, 0), b)], altura=100)
        self.assertEqual([self.letras(i)[0]["linhas"] for i in itens], [["a"], ["b"]])


class TestChamada(unittest.TestCase):
    CURTO = [trecho((0, 0), (500, 0), TOMADA + LUZ)]

    def test_trecho_curto_leva_a_fiacao_para_uma_chamada(self):
        item, = fe.desenhar(self.CURTO, altura=100)
        self.assertTrue(item["chamada"])
        inclinada, prateleira = item["segmentos"][:2]
        self.assertEqual(inclinada[:2], (250.0, 0.0))  # sai do meio do eletroduto
        self.assertEqual(inclinada[2:], prateleira[:2])
        self.assertAlmostEqual(prateleira[1], prateleira[3])  # horizontal
        for x1, y1, x2, y2 in tracos(item, 100):  # as marcas cruzam a prateleira, não o eletroduto
            self.assertAlmostEqual((y1 + y2) / 2, prateleira[1])
            self.assertTrue(min(prateleira[0], prateleira[2]) < x1 < max(prateleira[0], prateleira[2]))
        self.assertEqual([t["linhas"][0] for t in item["textos"]], ["C1", "C2"])  # da esquerda para a direita
        self.assertLess(item["textos"][0]["x"], item["textos"][1]["x"])

    def test_chamada_vai_para_o_lado_livre(self):
        parede = [fe.retangulo(-3000, 100, 3000, 3000)]
        embaixo, = fe.desenhar(self.CURTO, altura=100, obstaculos={"": parede})
        self.assertLess(embaixo["segmentos"][1][1], 0)
        em_cima, = fe.desenhar(self.CURTO, altura=100, obstaculos={"": [fe.retangulo(-3000, -3000, 3000, -100)]})
        self.assertGreater(em_cima["segmentos"][1][1], 0)

    def test_duas_chamadas_vizinhas_nao_se_cobrem(self):
        itens = fe.desenhar([trecho((0, 0), (500, 0), TOMADA + LUZ), trecho((0, 250), (500, 250), TOMADA + LUZ, dono="E2")],
                            altura=100)
        a, b = [i["area"] for i in itens]
        self.assertFalse(fe.cruzam(a, b))


class TestLugarEscolhido(unittest.TestCase):
    """A fiação que o usuário tirou da frente fica onde ele a pôs, ligada ao eletroduto."""

    TRECHO = trecho((0, 0), (4000, 0), TOMADA)

    def ajuste(self, lugar, **extra):
        item, = fe.desenhar([self.TRECHO])
        return dict({"dono": "E1", "pavimento": "", "de": item["de"], "ate": item["ate"], "lista": item["lista"],
                     "lugar": lugar}, **extra)

    def desenhado(self, lugar, base=None, **extra):
        item, = fe.desenhar([base or self.TRECHO], ajustes=[self.ajuste(lugar, **extra)])
        return item

    def test_automatica_diz_o_meio_das_marcas_e_nao_tem_lugar(self):
        item, = fe.desenhar([self.TRECHO])
        self.assertEqual((item["posicao"], item["lugar"]), ((2000.0, 0.0, 0.0), None))

    def test_fica_no_lugar_com_a_chamada_ate_o_eletroduto(self):
        item = self.desenhado((500.0, 1000.0, 0.0))
        self.assertEqual((item["posicao"], item["chamada"]), ((2500.0, 1000.0, 0.0), True))
        x, y, x2, y2 = item["segmentos"][0]
        self.assertEqual((y, y2), (0.0, 1000.0))  # do eletroduto à ponta da linha das marcas
        self.assertTrue(0 <= x <= 4000)

    def test_chamada_nao_encosta_no_simbolo_da_ponta(self):
        self.assertEqual(self.desenhado((-2500.0, 1000.0, 0.0))["segmentos"][0][0], 400.0)

    def test_linhas_do_texto_nao_se_encostam(self):
        item = self.desenhado((0.0, 1000.0, 0.0))
        ys = {round(y, 1) for p in fe.primitivas(item) for y in (p[2], p[4]) if y < -61}  # abaixo dos traços
        faixas = sorted(ys, reverse=True)
        self.assertGreater(max(a - b for a, b in zip(faixas, faixas[1:])), 14)

    def test_de_volta_em_cima_do_eletroduto_perde_a_chamada_e_segue_a_linha(self):
        item = self.desenhado((800.0, 60.0, 90.0))
        self.assertEqual((item["posicao"], item["chamada"]), ((2800.0, 0.0, 0.0), False))

    def test_acompanha_o_eletroduto_movido(self):
        item = self.desenhado((0.0, 1000.0, 0.0), base=trecho((0, 500), (4000, 500), TOMADA))
        self.assertEqual(item["posicao"], (2000.0, 1500.0, 0.0))

    def test_fica_no_lugar_quando_o_circuito_muda(self):
        item = self.desenhado((0.0, 1000.0, 0.0), base=trecho((0, 0), (4000, 0), LUZ))
        self.assertEqual((item["posicao"], item["textos"][0]["linhas"]), ((2000.0, 1000.0, 0.0), ["C1", "#1,5"]))

    def test_eletroduto_refeito_no_mesmo_lugar_tem_outro_nome(self):
        item = self.desenhado((0.0, 1000.0, 0.0), base=trecho((0, 0), (4000, 0), TOMADA, dono="E9"))
        self.assertEqual(item["posicao"], (2000.0, 1000.0, 0.0))

    def test_nao_vale_para_outro_eletroduto_nem_outro_pavimento(self):
        longe = trecho((0, 5000), (4000, 5000), TOMADA, dono="E9")
        self.assertIsNone(self.desenhado((0.0, 1000.0, 0.0), base=longe)["lugar"])
        self.assertIsNone(self.desenhado((0.0, 1000.0, 0.0), pavimento="1º")["lugar"])

    def test_dois_trechos_do_mesmo_eletroduto_cada_um_com_o_seu(self):
        trechos = [self.TRECHO, trecho((4000, 0), (4000, 5000), LUZ)]
        dois = [self.ajuste((0.0, 1000.0, 0.0)), dict(self.ajuste((900.0, 0.0, 0.0)), de=(4000, 0), ate=(4000, 5000),
                                                      lista=fe.grupos(LUZ))]
        posicoes = {i["circuitos"][0]: i["posicao"] for i in fe.desenhar(trechos, ajustes=list(reversed(dois)))}
        self.assertEqual(posicoes, {"C2": (2000.0, 1000.0, 0.0), "C1": (4900.0, 2500.0, 0.0)})

    def test_as_automaticas_desviam_da_escolhida(self):
        vizinho = trecho((0, 1000), (4000, 1000), LUZ, dono="E2")
        item = next(i for i in fe.desenhar([self.TRECHO, vizinho], ajustes=[self.ajuste((0.0, 1000.0, 0.0))])
                    if i["dono"] == "E2")
        escolhida = next(i for i in fe.desenhar([self.TRECHO], ajustes=[self.ajuste((0.0, 1000.0, 0.0))]))
        self.assertFalse(fe.cruzam(item["area"], escolhida["area"]))

    def test_texto_nunca_fica_de_cabeca_para_baixo(self):
        self.assertEqual([fe.angulo_legivel(a) for a in (0, 90, 180, 270, -90, 360, 135)], [0, 90, 0, 90, 90, 0, -45])

    def test_primitivas_em_volta_da_posicao(self):
        """O objeto gira e anda pelo meio das marcas; os textos saem em traços, no mesmo objeto."""
        perto = fe.primitivas(self.desenhado((0.0, 1000.0, 0.0)), chamada=False)
        longe = fe.primitivas(self.desenhado((3000.0, 2000.0, 90.0)), chamada=False)
        self.assertEqual([[round(v, 3) for v in p[1:]] for p in perto], [[round(v, 3) for v in p[1:]] for p in longe])
        xs = [v for p in perto for v in (p[1], p[3])]
        self.assertAlmostEqual(min(xs), -max(xs), delta=30)
        self.assertGreater(len(perto), 12)
        self.assertEqual(len(fe.primitivas(self.desenhado((0.0, 1000.0, 0.0)))), len(perto) + 2)

    def test_todas_as_letras_da_planta_tem_traco(self):
        from freecad.Circuits.core.simbolos import texto_em_tracos
        for letra in "C0123456789#,abc/":
            self.assertTrue(texto_em_tracos(letra, 1.0)[1], letra)
        self.assertNotEqual(texto_em_tracos("C", 1.0), texto_em_tracos("c", 1.0))


class TestGeometria(unittest.TestCase):
    def test_cruzam(self):
        a = fe.retangulo(0, 0, 10, 10)
        self.assertTrue(fe.cruzam(a, fe.retangulo(5, 5, 20, 20)))
        self.assertFalse(fe.cruzam(a, fe.retangulo(11, 0, 20, 10)))
        self.assertTrue(fe.cruzam(a, [(-5, 5), (15, 5)]))  # segmento que atravessa
        self.assertFalse(fe.cruzam(a, [(12, -5), (25, 12)]))  # caixas envolventes separadas
        self.assertFalse(fe.cruzam(a, [(8, 20), (20, 8)]))  # as caixas envolventes se tocam, o segmento não

    def test_caixa_do_texto_girado(self):
        reto = fe.caixa_do_texto(0, 0, 0, ["C1 · 100 VA", "#2,5"], 100)
        self.assertEqual(min(p[0] for p in reto), 0)
        self.assertGreater(max(p[0] for p in reto), 500)
        self.assertLess(min(p[1] for p in reto), -90)  # a segunda linha fica embaixo da primeira
        girado = fe.caixa_do_texto(0, 0, 90, ["Ø3/4\""], 100)
        self.assertGreater(max(p[1] for p in girado), 200)


if __name__ == "__main__":
    unittest.main()
