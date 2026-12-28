"""Tabela comprida dividida em colunas e folhas (``core.tabelas_folha``)."""
import re
import unittest

from freecad.Circuits.core import folhas, tabelas_folha as t


def celula(texto, negrito=False, **extra):
    return dict({"texto": texto, "negrito": negrito, "fundo": "", "alinhamento": "esquerda"}, **extra)


def linha(*textos, negrito=False, altura=6.0):
    return {"altura": altura, "celulas": [celula(x, negrito and bool(x)) for x in textos]}


def quantitativo(por_grupo=60, grupos=3):
    linhas = [linha("Quantitativo de materiais - Casa", "", "", "", negrito=True), linha("", "", "", ""),
              linha("Quantitativo total", "", "", "", negrito=True),
              linha("Item", "Especificação", "Un.", "Qtd.", negrito=True)]
    for g in range(grupos):
        linhas.append(linha(f"Grupo {g}", "", "", "", negrito=True))
        linhas += [linha(f"Item {g}.{i}", "especificação", "un", str(i)) for i in range(por_grupo)]
    return {"larguras": [87.0, 87.0, 18.5, 26.5], "linhas": linhas}


def sem_textos(svg):
    return folhas.limites_do_svg(re.sub(r"<text.*?</text>", "", svg))


def textos(tabela, coluna):
    return [t.texto_da_linha(tabela, n, continua) for n, continua in coluna]


class TestDivisao(unittest.TestCase):
    def test_toda_linha_aparece_uma_vez_na_ordem(self):
        tabela = quantitativo()
        for formato in folhas.FORMATOS:
            paginas = t.dividir(tabela, formato)
            linhas = [n for p in paginas for coluna in p for n, continua in coluna if not continua]
            cheias = [n for n, l in enumerate(tabela["linhas"]) if l["celulas"][0]["texto"]]
            self.assertEqual([n for n in linhas if n in cheias], cheias, formato)

    def test_colunas_lado_a_lado_e_outra_folha(self):
        tabela = quantitativo()
        self.assertEqual([len(p) for p in t.dividir(tabela, "A1")], [3])
        self.assertGreater(len(t.dividir(tabela, "A3")), 1)
        self.assertEqual({len(p) for p in t.dividir(tabela, "A3")[:-1]}, {2})  # um pouco menor, com duas colunas
        self.assertEqual(t.arranjo(tabela, "A1")["reducao"], 1.0)  # menor não usaria menos folhas
        self.assertTrue(all(len(p) == 1 for p in t.dividir(tabela, "A4")))

    def test_cada_pagina_cabe_na_folha_sem_invadir_o_carimbo(self):
        for tabela in (quantitativo(), quantitativo(300, 5)):
            for formato in folhas.FORMATOS:
                k = t.arranjo(tabela, formato)["reducao"]
                for pagina in t.dividir(tabela, formato):
                    x0, y0, x1, y1 = sem_textos(t.svg(tabela, pagina, k))
                    for a, b in zip(t.limites(tabela, pagina, k), (x0, y0, x1, y1)):
                        self.assertAlmostEqual(a, b, places=2)
                    vista = {"nome": "T", "largura": x1 - x0, "altura": y1 - y0, "tipo": "tabela"}
                    self.assertTrue(folhas.organizar([vista], formato)["cabe"], formato)

    def test_cabecalho_e_grupo_se_repetem_na_continuacao(self):
        tabela = quantitativo()
        colunas = [c for p in t.dividir(tabela, "A1") for c in p]
        self.assertEqual(textos(tabela, colunas[1])[:2], ["Item", "Grupo 1 (continuação)"])
        self.assertRegex(textos(tabela, colunas[1])[2], r"^Item 1\.")

    def test_titulo_nao_fica_sozinho_no_fim_da_coluna(self):
        for por_grupo in range(20, 45):
            tabela = quantitativo(por_grupo, 6)
            for pagina in t.dividir(tabela, "A3"):
                for coluna in pagina:
                    self.assertEqual(t.tipo_da_linha(tabela["linhas"][coluna[-1][0]]), "normal")

    def test_coluna_que_comeca_num_grupo_so_repete_o_cabecalho(self):
        tabela = quantitativo(30, 8)
        for pagina in t.dividir(tabela, "A3"):
            for coluna in pagina:
                nomes = textos(tabela, coluna)
                for a, b in zip(nomes, nomes[1:]):
                    self.assertFalse(a.endswith("(continuação)") and b.startswith("Grupo"), nomes[:4])

    def test_secao_com_cabecalho_proprio_nao_repete_o_anterior(self):
        tabela = quantitativo(40, 1)
        tabela["linhas"] += [linha("Térreo", "", "", "", negrito=True), linha("Item", "Esp", "Un", "Qtd", negrito=True),
                             linha("Tomada", "", "un", "3")]
        n = next(i for i, l in enumerate(tabela["linhas"]) if l["celulas"][0]["texto"] == "Térreo")
        self.assertEqual(t.continuacao(tabela["linhas"], n), [])

    def test_tabela_larga_e_reduzida_e_a_larga_demais_nao_divide(self):
        larga = {"larguras": [30.0] * 13, "linhas": [linha(*["x"] * 13) for _ in range(5)]}  # 390 mm num A3
        self.assertLess(t.arranjo(larga, "A3")["reducao"], 1.0)
        x0, _, x1, _ = t.limites(larga, t.dividir(larga, "A3")[0], t.arranjo(larga, "A3")["reducao"])
        self.assertLessEqual(x1 - x0, 378.01)
        self.assertEqual(t.dividir({"larguras": [30.0] * 40, "linhas": larga["linhas"]}, "A4"), [])

    def test_linha_mais_alta_que_a_folha_nao_trava(self):
        tabela = {"larguras": [50.0], "linhas": [linha("a", altura=900.0), linha("b")]}
        self.assertEqual(sum(len(c) for p in t.dividir(tabela, "A4") for c in p), 2)

    def test_tabela_vazia(self):
        self.assertEqual(t.dividir({"larguras": [50.0], "linhas": [linha("")]}, "A4"), [])


class TestDesenho(unittest.TestCase):
    def desenho(self, *linhas, larguras=(40.0, 40.0)):
        tabela = {"larguras": list(larguras), "linhas": list(linhas)}
        return t.svg(tabela, t.dividir(tabela, "A4")[0])

    def test_texto_escapado_negrito_fundo_e_numero_a_direita(self):
        svg = self.desenho({"altura": 6.0, "celulas": [celula('Ø3/4" <a>', True, fundo="#ccddee"),
                                                      celula("12,5", alinhamento="direita")]})
        self.assertIn("&lt;a&gt;", svg)
        self.assertIn('font-weight="bold"', svg)
        self.assertIn('fill="#ccddee"', svg)
        self.assertRegex(svg, r"text-anchor:end[^>]*>12,5<")

    def test_texto_comprido_diminui_e_depois_e_cortado(self):
        tamanho = lambda s: float(re.search(r"scale\((0\.\d+),-", s).group(1))
        self.assertLess(tamanho(self.desenho(linha("x" * 30, "b"))), tamanho(self.desenho(linha("x", "b"))))
        self.assertIn("…", self.desenho(linha("x" * 200, "b")))

    def test_texto_comprido_usa_as_celulas_vazias_ao_lado(self):
        svg = self.desenho(linha("x" * 40, ""))
        self.assertIn(f"scale({t.ALTURA_TEXTO / t.CORPO:.5f},", svg)


if __name__ == "__main__":
    unittest.main()
