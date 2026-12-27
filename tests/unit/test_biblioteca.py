"""Biblioteca: nomes, categorias, busca e exemplos paramétricos (core.biblioteca)."""
import os
import unittest

from tests import ROOT
from freecad.Circuits.core import biblioteca as b

PASTA = os.path.join(ROOT, "freecad", "Circuits", "Componentes", "Eletrica")


class TestBiblioteca(unittest.TestCase):
    def test_nome_amigavel(self):
        self.assertEqual(b.nome_amigavel("Tomada_Alta_1modulo_110v_com_simbologia.FCStd"),
                         "Tomada alta 1 módulo 110 V com simbologia")
        self.assertEqual(b.nome_amigavel("Disjuntor_Bifasio.FCStd"), "Disjuntor bifásico")
        self.assertEqual(b.nome_amigavel("Interruptor_2botoes.FCStd"), "Interruptor 2 botões")

    def test_categoria_pelo_nome(self):
        self.assertEqual([b.categoria(n) for n in (
            "Interruptor_Tomada_Media_1modulo_110v.FCStd", "Tomada.FCStd", "Bocal_Lampada.FCStd",
            "Disjuntor_Trifasio.FCStd", "Caixa_Distribuicao_Embutir.FCStd", "Caixa_4x2.FCStd", "Motor 3 cv",
            "Qualquer.FCStd")],
            ["Interruptores", "Tomadas", "Iluminação", "Quadros e proteção", "Quadros e proteção", "Caixas",
             "Equipamentos", "Outros"])

    def test_todos_os_arquivos_da_biblioteca_numa_pasta_de_categoria(self):
        arquivos = [(raiz, f) for raiz, _, fs in os.walk(PASTA) for f in fs if f.endswith(".FCStd")]
        self.assertGreater(len(arquivos), 20)
        for raiz, arquivo in arquivos:
            with self.subTest(arquivo=arquivo):
                pasta = os.path.relpath(raiz, PASTA)
                self.assertIn(b.categoria_da_pasta(pasta), b.CATEGORIAS)  # nenhum solto na raiz
                self.assertEqual(b.item_do_arquivo(os.path.join(raiz, arquivo), arquivo, pasta)["categoria"],
                                 b.categoria_da_pasta(pasta))

    def test_categoria_pela_pasta(self):
        self.assertEqual(b.categoria_da_pasta("Iluminação/Spots"), "Iluminação")
        self.assertEqual(b.categoria_da_pasta("quadros e protecao"), "Quadros e proteção")  # sem acento
        self.assertIsNone(b.categoria_da_pasta("Minhas peças"))
        self.assertIsNone(b.categoria_da_pasta("."))
        self.assertEqual(b.pasta_relativa("Tomadas\\Altas"), "Tomadas/Altas")
        # a pasta manda: a caixa de passagem de iluminação fica em Caixas
        item = b.item_do_arquivo("/x/Caixas/caixa_de_passagem_iluminacao.FCStd", "caixa_de_passagem_iluminacao.FCStd",
                                 "Caixas")
        self.assertEqual(item["categoria"], "Caixas")
        # fora das pastas de categoria, pelo nome
        self.assertEqual(b.item_do_arquivo("/x/Tomada.FCStd", "Tomada.FCStd", "Minhas")["categoria"], "Tomadas")

    def test_arvore_das_pastas_com_as_subpastas(self):
        itens = [b.item_do_arquivo("/a", "Tomada.FCStd", "Tomadas"),
                 b.item_do_arquivo("/b", "Tomada_alta.FCStd", "Tomadas/Altas"),
                 b.item_do_arquivo("/c", "Disjuntor.FCStd", "Quadros e proteção"),
                 b.item_do_arquivo("/d", "X.FCStd", "Minhas peças")]
        self.assertEqual(b.arvore(itens), [("Tomadas", 0, 2), ("Tomadas/Altas", 1, 1), ("Quadros e proteção", 0, 1),
                                           ("Minhas peças", 0, 1)])
        self.assertEqual([i["caminho"] for i in b.filtrar(itens, pasta="Tomadas")], ["/a", "/b"])
        self.assertEqual([i["caminho"] for i in b.filtrar(itens, pasta="Tomadas/Altas")], ["/b"])
        # os exemplos ficam na pasta da categoria deles
        exemplos = b.itens_dos_exemplos()
        self.assertTrue(all(e["pasta"] == e["categoria"] for e in exemplos))
        self.assertIn("Equipamentos", [c for c, _, _ in b.arvore(exemplos)])

    def test_clarear_fundo_escuro_liso_e_em_degrade(self):
        largura, altura = 8, 6
        dados = bytearray()
        for y in range(altura):
            fundo = 30 + 10 * y  # degradê vertical escuro, como a vista do FreeCAD
            for x in range(largura):
                dados += bytes((200, 0, 0, 255)) if 3 <= x <= 4 and 2 <= y <= 3 else bytes((fundo, fundo, fundo + 20, 255))
        self.assertTrue(b.fundo_escuro(dados, largura, altura))
        claro = b.clarear_fundo(dados, largura, altura)
        pixel = lambda x, y: tuple(claro[4 * (y * largura + x):4 * (y * largura + x) + 3])
        self.assertEqual(pixel(0, 0), (255, 255, 255))
        self.assertEqual(pixel(7, 5), (255, 255, 255))
        self.assertEqual(pixel(3, 2), (200, 0, 0))  # o desenho fica
        # fundo claro: nada muda
        branco = bytes((250, 250, 250, 255)) * (largura * altura)
        self.assertFalse(b.fundo_escuro(branco, largura, altura))
        self.assertEqual(bytes(b.clarear_fundo(branco, largura, altura)), branco)

    def test_busca_por_palavras_e_categoria(self):
        itens = b.itens_dos_exemplos() + [b.item_do_arquivo("/x/Tomada.FCStd", "Tomada.FCStd")]
        self.assertEqual([i["nome"] for i in b.filtrar(itens, "motor 3")], ["Motor de indução trifásico 3 cv"])
        self.assertEqual({i["categoria"] for i in b.filtrar(itens, "", "Iluminação")}, {"Iluminação"})
        self.assertEqual([i["caminho"] for i in b.filtrar(itens, "tomada", "Tomadas")], ["/x/Tomada.FCStd"])
        self.assertIn("exemplo:caixa_4x2", [i["caminho"] for i in b.filtrar(itens, "tomada")])  # pela descrição

    def test_exemplos_validos(self):
        self.assertGreaterEqual(len(b.EXEMPLOS), 12)
        for chave, dados in b.EXEMPLOS.items():
            with self.subTest(exemplo=chave):
                self.assertIn(dados["categoria"], b.CATEGORIAS)
                self.assertTrue(dados["primitivas"])
                for primitiva in dados["primitivas"]:
                    if primitiva[0] == "caixa":
                        self.assertTrue(all(d > 0 for d in primitiva[2]))
                    else:
                        self.assertEqual(primitiva[0], "cilindro")
                        self.assertGreater(primitiva[2], 0)
                        self.assertGreater(primitiva[3], 0)
                self.assertEqual(b.chave_do_exemplo(b.caminho_do_exemplo(chave)), chave)
        self.assertIsNone(b.chave_do_exemplo("/caminho/Tomada.FCStd"))

    def test_corpo_que_falta_pelo_nome_do_arquivo(self):
        def teclas(nome):
            return sum(p[0] == "caixa" for p in b.corpo_que_falta(nome)["primitivas"])
        self.assertEqual(teclas("Interruptor_3botoes.FCStd") - teclas("Interruptor_1botoes.FCStd"), 2)
        dois = b.corpo_que_falta("Tomada_Alta_2modulo_110v_com_simbologia.FCStd")
        um = b.corpo_que_falta("Tomada_Alta_1modulo_110v_com_simbologia.FCStd")
        self.assertGreater(len(dois["primitivas"]), len(um["primitivas"]))
        self.assertEqual(b.corpo_que_falta("Caixa_de_passagem_iluminacao_Spot_Laje.FCStd")["apoio"], "teto")
        self.assertEqual(b.corpo_que_falta("Caixa_Distribuicao_Embutir.FCStd")["apoio"], "parede")
        self.assertIsNone(b.corpo_que_falta("Lampada.FCStd"))

    def test_ponto_do_corpo_na_ponta_da_linha_do_simbolo(self):
        simbolo = (672, 215, 2240, 759, 365, 2240)
        self.assertEqual(b.ponto_do_corpo("parede", (0, 0, 2250), [simbolo]), (715.5, 365, 2250))
        self.assertEqual(b.ponto_do_corpo("teto", (-206, 283, 3000), [(686, 661, 2868, 835, 810, 2966)]),
                         (760.5, 735.5, 2966))
        self.assertEqual(b.ponto_do_corpo("teto", (-206, 283, 3000), []), (-206, 283, 3000))

    def test_dimensoes_e_filtro_por_origem_e_recentes(self):
        self.assertEqual(b.dimensoes_do_exemplo("quadro_embutir_24"), (360.0, 100.0, 420.0))
        self.assertEqual(b.dimensoes_do_exemplo("motor_3cv"), (360.0, 250.0, 280.0))
        self.assertEqual(b.dimensoes_do_exemplo("inexistente"), (0.0, 0.0, 0.0))
        itens = b.itens_dos_exemplos() + [b.item_do_arquivo("/x/Tomada.FCStd", "Tomada.FCStd")]
        self.assertTrue(all(i["exemplo"] for i in b.filtrar(itens, origem="exemplos")))
        self.assertEqual([i["caminho"] for i in b.filtrar(itens, origem="arquivos")], ["/x/Tomada.FCStd"])
        recentes = b.filtrar(itens, origem="recentes", recentes=["/x/Tomada.FCStd", "exemplo:plafon_led"])
        self.assertEqual([i["caminho"] for i in recentes], ["/x/Tomada.FCStd", "exemplo:plafon_led"])


if __name__ == "__main__":
    unittest.main()
