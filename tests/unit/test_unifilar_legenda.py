"""Legenda do diagrama unifilar (``core.unifilar.itens_usados``, ``simbolo_da_legenda`` e ``legenda``)."""
import unittest

from freecad.Circuits.core import unifilar as u

H = 100.0


def _circuito(fases="R", neutro="", terra="", dr="", grupo=""):
    return {"N_circuito": "1", "Fase_R": "S" if "R" in fases else "", "Fase_S": "S" if "S" in fases else "",
            "Fase_T": "S" if "T" in fases else "", "Neutro": neutro, "Terra": terra, "DR": dr, "Grupo_DR": grupo,
            "Disjuntor": "16", "Curva": "C", "Cabo": "2.5", "Potencia": "1000", "Destino": "Tomadas"}


class TestItensUsados(unittest.TestCase):
    def test_sem_diagrama_nada(self):
        self.assertEqual(u.itens_usados([]), [])

    def test_quadro_simples(self):
        dados = {"numero_fases": "1", "neutro": "True", "terra": "True", "DPS": "False"}
        chaves = u.itens_usados([(dados, [_circuito()])])
        self.assertEqual(chaves, ["disjuntor_1", "barramento", "barras", "fase", "neutro", "terra", "circuito"])

    def test_componentes_do_quadro_e_dos_circuitos(self):
        dados = {"numero_fases": "3", "neutro": "True", "terra": "True", "DPS": "True", "IDR": "S",
                 "corrente_nominal_disjuntor": "63"}
        circuitos = [_circuito("RS", neutro="N", dr="S"), _circuito("ST", grupo="DR1"), _circuito("RST", neutro="N")]
        chaves = u.itens_usados([(dados, circuitos)])
        for chave in ("disjuntor_2", "disjuntor_3", "dr", "dr_grupo", "idr", "dps"):
            self.assertIn(chave, chaves)
        self.assertNotIn("disjuntor_1", chaves)
        self.assertEqual(chaves, [c for c in u.CHAVES_LEGENDA if c in chaves])  # na ordem da legenda

    def test_circuito_do_grupo_nao_conta_dr_proprio(self):
        chaves = u.itens_usados([({"numero_fases": "1"}, [_circuito(dr="S", grupo="DR1")])])
        self.assertIn("dr_grupo", chaves)
        self.assertNotIn("dr", chaves)

    def test_medidor_nao_existe_e_reserva_entra(self):
        self.assertNotIn("medidor", u.CHAVES_LEGENDA)
        reserva = dict(_circuito(""), Destino="Reserva", Potencia="", Disjuntor="")
        chaves = u.itens_usados([({"numero_fases": "3"}, [reserva])])
        self.assertEqual(chaves, ["disjuntor_1", "disjuntor_3", "barramento", "fase", "reserva"])

    def test_gerador(self):
        chaves = u.itens_usados([], gerador=True)
        self.assertEqual(chaves, ["disjuntor_3", "gerador", "contator", "intertravamento", "qta"])


class TestDesenho(unittest.TestCase):
    def test_todos_os_simbolos_desenham(self):
        for chave in u.CHAVES_LEGENDA:
            forma = u.simbolo_da_legenda(chave, H)
            self.assertTrue(forma["linhas"] or forma["circulos"], chave)
            xs = [x for l in forma["linhas"] for x in (l[0], l[2])] + [c[0] + c[2] for c in forma["circulos"]]
            self.assertLess(max(xs), u.X_DESCRICAO_LEGENDA * H, chave)  # não invade a descrição
            self.assertGreaterEqual(min(xs), -1e-9, chave)

    def test_polos_do_disjuntor(self):
        for polos in (1, 2, 3):
            forma = u.simbolo_da_legenda(f"disjuntor_{polos}", H)
            verticais = [l for l in forma["linhas"] if l[0] == l[2]]
            self.assertEqual(len(verticais), polos)

    def test_chave_desconhecida(self):
        with self.assertRaises(KeyError):
            u.simbolo_da_legenda("lampada", H)

    def test_marca_do_condutor_igual_ao_circuito(self):
        t = u.ALTURA_TRACO * H
        self.assertEqual(len(u.marca_do_condutor(0, t, "F")), 1)
        self.assertEqual(u.marca_do_condutor(0, t, "N")[1], (-t / 3, t / 2, 0, t / 2))
        self.assertEqual(u.marca_do_condutor(0, t, "T")[1], (-t / 3, t / 2, t / 3, t / 2))


class TestLegenda(unittest.TestCase):
    def _linhas_dos_itens(self, forma):
        return [t for t in forma["textos"] if t[2] in dict(u.LEGENDA).values()]

    def test_um_texto_por_item_de_cima_para_baixo(self):
        forma = u.legenda(u.CHAVES_LEGENDA, H)
        descricoes = self._linhas_dos_itens(forma)
        self.assertEqual([t[2] for t in descricoes], [d for _, d in u.LEGENDA])
        ys = [t[1] for t in descricoes]
        self.assertEqual(ys, sorted(ys, reverse=True))
        self.assertTrue(all(a - b >= u.ALTURA_TEXTO_LEGENDA * H for a, b in zip(ys, ys[1:])))

    def test_tudo_dentro_do_retangulo(self):
        forma = u.legenda(u.CHAVES_LEGENDA, H)
        largura, altura = forma["largura"], forma["altura"]
        for x1, y1, x2, y2 in forma["linhas"]:
            for x, y in ((x1, y1), (x2, y2)):
                self.assertTrue(-1e-6 <= x <= largura + 1e-6 and -altura - 1e-6 <= y <= 1e-6)
        for x, y, texto, alt in forma["textos"]:
            self.assertTrue(0 < x and x + len(texto) * 0.6 * alt <= largura + 1e-6, texto)
            self.assertTrue(-altura < y < 0, texto)

    def test_simbolos_nao_se_sobrepoem_entre_linhas(self):
        faixas = []
        y = 0.0
        forma = u.legenda(u.CHAVES_LEGENDA, H, exemplo=False)
        textos = self._linhas_dos_itens(forma)
        for (chave, _), (_, y_texto, _, alt) in zip(u.LEGENDA, textos):
            simbolo = u.simbolo_da_legenda(chave, H)
            baixo, cima = u._faixa_vertical(simbolo)
            linha = y_texto + alt / 2
            faixas.append((linha + baixo, linha + cima))
        for (b1, _), (_, c2) in zip(faixas, faixas[1:]):
            self.assertGreater(b1, c2)

    def test_leitura_do_exemplo_so_com_circuito(self):
        com = u.legenda(["disjuntor_1", "circuito"], H)
        sem = u.legenda(["disjuntor_1"], H)
        textos = [t[2] for t in com["textos"]]
        self.assertIn("Leitura de um circuito", textos)
        for frase in u.LEITURA_DO_EXEMPLO:
            self.assertIn(frase, textos)
        self.assertNotIn("Leitura de um circuito", [t[2] for t in sem["textos"]])
        self.assertGreater(com["altura"], sem["altura"])

    def test_titulo(self):
        forma = u.legenda(["fase"], H)
        self.assertEqual(forma["textos"][0][2], u.TITULO_LEGENDA)


if __name__ == "__main__":
    unittest.main()
