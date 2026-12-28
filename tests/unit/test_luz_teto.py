"""Luz de teto: círculo com a potência, o circuito e o comando dentro."""
import math
import unittest

from freecad.Circuits.core import simbolos


def pontos(linhas):
    return [p for _, x1, y1, x2, y2 in linhas for p in ((x1, y1), (x2, y2))]


class TestTextoEmTracos(unittest.TestCase):
    def test_todas_as_letras_e_numeros_tem_desenho_dentro_da_altura(self):
        for letra in "0123456789abcdefghijklmnopqrstuvwxyz,.-":
            with self.subTest(letra):
                largura, linhas = simbolos.texto_em_tracos(letra, 10.0)
                self.assertTrue(linhas)
                for x, y in pontos(linhas):
                    self.assertTrue(-1e-6 <= x <= largura + 1e-6 and -2.5 <= y <= 10.0 + 1e-6, (letra, x, y))

    def test_caracteres_diferentes_tem_desenhos_diferentes(self):
        desenhos = {str(simbolos.texto_em_tracos(c, 1.0)) for c in "0123456789abcdefghijklmnopqrstuvwxyz"}
        self.assertEqual(len(desenhos), 36)

    def test_maiuscula_sem_desenho_usa_a_minuscula_e_o_desconhecido_e_ignorado(self):
        self.assertEqual(simbolos.texto_em_tracos("1A", 1.0), simbolos.texto_em_tracos("1a", 1.0))
        self.assertEqual(simbolos.texto_em_tracos("§", 1.0), (0.0, []))


class TestGeometriaDaLuz(unittest.TestCase):
    def partes(self, *args, **kwargs):
        circulo, *linhas = simbolos.geometria_luz(400.0, *args, **kwargs)
        self.assertEqual(circulo, ("circulo", 0, 0, 200.0))
        return linhas

    def test_tudo_dentro_do_circulo(self):
        for dados in (("100", "1", "a"), ("1000", "12", "aa"), ("12", "105", "m"), ("60", "", "w"), ("100", "8", "")):
            for angulo in (0, 90, 45, 180):
                with self.subTest(dados=dados, angulo=angulo):
                    for x, y in pontos(self.partes(*dados, angulo=angulo)):
                        self.assertLessEqual(math.hypot(x, y), 200.0 + 1e-6)

    def test_potencia_em_cima_circuito_a_esquerda_e_comando_a_direita(self):
        so_linhas = self.partes("", "", "")
        self.assertEqual(so_linhas, [("linha", -200.0, 0.0, 200.0, 0.0)])
        cima = pontos(self.partes("100", "", "")[1:])
        self.assertTrue(all(y > 0 for _, y in cima))
        self.assertAlmostEqual(min(x for x, _ in cima) + max(x for x, _ in cima), 0.0)
        embaixo = self.partes("", "1", "a")
        self.assertEqual(embaixo[1][1:3], (0.0, 0.0))  # a linha que separa o circuito do comando
        textos = pontos(embaixo[2:])
        self.assertTrue(all(y < 0 for _, y in textos))
        self.assertTrue(min(x for x, _ in textos) < 0 < max(x for x, _ in textos))

    def test_sem_comando_o_circuito_fica_no_meio_sem_a_divisao(self):
        linhas = pontos(self.partes("", "11", "")[1:])
        self.assertAlmostEqual(min(x for x, _ in linhas) + max(x for x, _ in linhas), 0.0, delta=15.0)

    def test_o_desenho_fica_de_pe_com_o_simbolo_girado(self):
        reto, girado = self.partes("100", "1", "a"), self.partes("100", "1", "a", angulo=90)
        for (x, y), (gx, gy) in zip(pontos(reto), pontos(girado)):
            self.assertAlmostEqual(-gy, x)  # girar +90 graus leva (gx, gy) a (-gy, gx)
            self.assertAlmostEqual(gx, y)

    def test_texto_da_potencia(self):
        self.assertEqual([simbolos.texto_da_potencia(v) for v in (100.0, 12.5, 0, 9.999)], ["100", "12,5", "", "10"])

    def test_so_as_luminarias_sao_ampliadas(self):
        luzes = {s for s, dados in simbolos.CATALOGO.items() if dados["categoria"] == simbolos.ILUMINACAO}
        self.assertEqual(set(simbolos.LUZES), luzes)
        self.assertEqual({simbolos.ampliacao(s) for s in luzes}, {2.0})
        self.assertEqual({simbolos.ampliacao(s) for s in simbolos.CATALOGO if s not in luzes}, {1.0})


class TestOutrasLuminarias(unittest.TestCase):
    """O mesmo círculo com os dados, dentro do contorno de cada tipo."""

    def dentro(self, simbolo, *dados, angulo=0.0):
        """Traços que não são do contorno, a partir do centro do círculo."""
        com = simbolos.geometria_luz(400.0, *dados, angulo=angulo, simbolo=simbolo)
        cx, cy = com[0][1:3]
        fora = len(simbolos.geometria_luz(400.0, angulo=angulo, simbolo=simbolo))
        return [(t, x1 - cx, y1 - cy, x2 - cx, y2 - cy) for t, x1, y1, x2, y2 in com[fora:]]

    def test_cada_uma_tem_um_contorno_diferente(self):
        self.assertEqual(len({str(simbolos.geometria_luz(400.0, simbolo=s)) for s in simbolos.LUZES}), 5)

    def test_os_dados_sao_os_mesmos_e_ficam_de_pe(self):
        referencia = pontos(self.dentro("luz_teto", "100", "12", "a"))
        self.assertTrue(referencia)
        for simbolo in simbolos.LUZES:
            girado = pontos(self.dentro(simbolo, "100", "12", "a", angulo=90))
            for (x, y), (gx, gy) in zip(referencia, girado):
                self.assertAlmostEqual(-gy, x)
                self.assertAlmostEqual(gx, y)

    def test_a_arandela_encosta_na_parede(self):
        desenho = simbolos.geometria_luz(400.0, simbolo="arandela")
        xmin, ymin, xmax, ymax = simbolos.limites_de(desenho)
        self.assertEqual(ymin, 0.0)  # todo do lado do ambiente (+y)
        self.assertEqual(desenho[0], ("circulo", 0.0, simbolos.centro_da_luz("arandela", 400.0)[1], 200.0))
        self.assertGreater(simbolos.centro_da_luz("arandela", 400.0)[1], 200.0)
        self.assertEqual(simbolos.centro_da_luz("embutida", 400.0), (0.0, 0.0))

    def test_o_contorno_nao_entra_no_circulo(self):
        for simbolo in simbolos.LUZES:
            circulo, *linhas = simbolos.geometria_luz(400.0, simbolo=simbolo)
            contorno = [l for l in linhas if l[1:] not in ((-200.0, circulo[2], 200.0, circulo[2]),)]
            for _, x1, y1, x2, y2 in contorno:
                for i in range(21):
                    x, y = x1 + (x2 - x1) * i / 20, y1 + (y2 - y1) * i / 20
                    self.assertGreaterEqual(math.hypot(x - circulo[1], y - circulo[2]), 200.0 - 1e-6, simbolo)

    def test_borda_direita_para_a_fiacao(self):
        self.assertEqual(simbolos.borda_da_luz("luz_teto", 400.0), 200.0)
        self.assertGreater(simbolos.borda_da_luz("fluorescente", 400.0), 300.0)
        self.assertAlmostEqual(simbolos.borda_da_luz("fluorescente", 400.0, 90.0), 200.0)


if __name__ == "__main__":
    unittest.main()
