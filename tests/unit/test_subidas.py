"""Subida vertical entre pavimentos: eletroduto, eletrocalha ou busway (core.subidas, services.subidas)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import subidas as s
from freecad.Circuits.core import verticais

PAVIMENTOS = [("Térreo", 0.0), ("1º Pavimento", 3000.0), ("2º Pavimento", 6000.0), ("3º Pavimento", 9000.0)]


def dados(tipo=s.ELETRODUTO, **extra):
    return dict(dict(s.PADROES, Tipo=tipo, PavimentoOrigem="Térreo", PavimentoDestino="3º Pavimento"), **extra)


class TestTrecho(unittest.TestCase):
    def test_sobe_atravessando_as_lajes(self):
        t = s.trecho(PAVIMENTOS, "Térreo", "3º Pavimento", 0, 2800)
        self.assertEqual((t["base"], t["z0"], t["z1"], t["comprimento"], t["sobe"]), (0.0, 0.0, 11800.0, 11800.0, True))
        self.assertEqual([nome for nome, _ in t["lajes"]], ["1º Pavimento", "2º Pavimento", "3º Pavimento"])
        self.assertEqual([(p["pavimento"], p["nivel"]) for p in t["papeis"]],
                         [("Térreo", verticais.TETO), ("1º Pavimento", verticais.PASSA),
                          ("2º Pavimento", verticais.PASSA), ("3º Pavimento", verticais.PISO)])
        self.assertEqual(t["papeis"][0]["destino"], "3º Pavimento")  # sobe ao 3º
        self.assertEqual(t["papeis"][-1]["destino"], "Térreo")  # desce ao Térreo

    def test_destino_abaixo_da_origem(self):
        t = s.trecho(PAVIMENTOS, "2º Pavimento", "Térreo", 2800, 0)
        self.assertFalse(t["sobe"])
        self.assertEqual((t["base"], t["z0"], t["z1"]), (0.0, 0.0, 8800.0))  # sempre a partir do pavimento de baixo
        self.assertEqual([p["pavimento"] for p in t["papeis"]], ["Térreo", "1º Pavimento", "2º Pavimento"])

    def test_no_mesmo_pavimento(self):
        t = s.trecho(PAVIMENTOS, "1º Pavimento", "1º Pavimento", 300, 2800)
        self.assertEqual((t["base"], t["z0"], t["z1"], t["lajes"]), (3000.0, 300.0, 2800.0, []))
        (papel,) = t["papeis"]
        self.assertEqual((papel["nivel"], papel["sentido"]), (verticais.PAVIMENTO, "sobe"))

    def test_chegada_no_piso_do_destino_nao_atravessa_a_laje_dele(self):
        t = s.trecho(PAVIMENTOS, "Térreo", "1º Pavimento", 0, 0)
        self.assertEqual(t["lajes"], [])  # termina na laje, não a atravessa
        self.assertEqual(t["comprimento"], 3000.0)

    def test_erros(self):
        with self.assertRaisesRegex(ValueError, "não existe"):
            s.trecho(PAVIMENTOS, "Térreo", "Cobertura", 0, 0)
        with self.assertRaisesRegex(ValueError, "mesma cota"):
            s.trecho(PAVIMENTOS, "Térreo", "Térreo", 1000, 1000)

    def test_origem_e_destino_iniciais(self):
        self.assertEqual(s.origem_e_destino_iniciais(PAVIMENTOS), ("Térreo", "1º Pavimento"))
        self.assertEqual(s.origem_e_destino_iniciais(PAVIMENTOS, "1º Pavimento"), ("1º Pavimento", "2º Pavimento"))
        self.assertEqual(s.origem_e_destino_iniciais(PAVIMENTOS, "3º Pavimento"), ("3º Pavimento", "2º Pavimento"))
        self.assertEqual(s.origem_e_destino_iniciais([]), ("", ""))

    def test_pavimentos_em_texto_e_de_volta(self):
        self.assertEqual(s.pavimentos_do_texto(s.pavimentos_em_texto(PAVIMENTOS) + ["lixo"]), PAVIMENTOS)


class TestSimbolos(unittest.TestCase):
    def setUp(self):
        self.t = s.trecho(PAVIMENTOS, "Térreo", "3º Pavimento", 0, 2800)

    def test_descricao_de_cada_tipo(self):
        self.assertEqual(s.descricao(dados()), 'Ø1"')
        self.assertEqual(s.descricao(dados(Quantidade=3)), '3 × Ø1"')
        self.assertEqual(s.descricao(dados(s.ELETROCALHA)), "EL 200x50")
        self.assertEqual(s.descricao(dados(s.ELETROCALHA, TipoEletrocalha="leito", LarguraEletrocalha=300.0,
                                           AbaEletrocalha=100.0)), "LT 300x100")
        self.assertEqual(s.descricao(dados(s.BUSWAY)), "BW 630 A")

    def test_texto_em_cada_pavimento(self):
        textos = [s.texto(dados(), p, self.t["comprimento"]) for p in self.t["papeis"]]
        self.assertEqual(textos, ['Ø1" sobe ao 3º Pavimento 11,80 m', 'Ø1" passa (Térreo → 3º Pavimento)',
                                  'Ø1" passa (Térreo → 3º Pavimento)', 'Ø1" desce ao Térreo 11,80 m'])

    def test_eletroduto_com_circulo_duplo_e_eletrocalha_com_as_duas_diagonais(self):
        papel = self.t["papeis"][0]
        tubo = s.simbolo(dados(), papel, self.t["comprimento"])
        self.assertEqual(len(tubo["circulos"]), 2)
        calha = s.simbolo(dados(s.ELETROCALHA), papel, self.t["comprimento"])
        self.assertEqual(calha["circulos"], [])
        self.assertEqual(len(calha["linhas"]), 4 + 2 + 1 + 2)  # retângulo, duas diagonais, seta e ponta
        xs = [x for l in calha["linhas"][:4] for x in (l[0], l[2])]
        self.assertAlmostEqual(max(xs) - min(xs), 200.0)  # a largura ao longo de x, como o 3D sem giro
        busway = s.simbolo(dados(s.BUSWAY), papel, self.t["comprimento"])
        self.assertEqual(busway["textos"][0][2], "BW 630 A sobe ao 3º Pavimento 11,80 m")


class TestPecasEMateriais(unittest.TestCase):
    def setUp(self):
        self.t = s.trecho(PAVIMENTOS, "Térreo", "3º Pavimento", 0, 2800)

    def test_tubos_lado_a_lado_e_uma_barreira_por_laje(self):
        pecas = s.pecas_3d(dados(Quantidade=2), self.t)
        tubos = [p for p in pecas if p["cor_tipo"] == "eletroduto"]
        self.assertEqual(len(tubos), 2)
        self.assertAlmostEqual(tubos[0]["origem"][0], -tubos[1]["origem"][0])  # centrados no ponto
        self.assertEqual({p["comprimento"] for p in tubos}, {11800.0})
        barreiras = [p for p in pecas if p["cor_tipo"] == "corta_fogo"]
        self.assertEqual([round(p["origem"][2] + p["dims"][2] / 2) for p in barreiras], [3000, 6000, 9000])

    def test_eletrocalha_em_u_e_busway_com_as_juncoes(self):
        calha = [p for p in s.pecas_3d(dados(s.ELETROCALHA), self.t) if p["cor_tipo"] == "eletrocalha"]
        self.assertEqual(len(calha), 3)  # fundo e duas abas
        self.assertEqual(calha[0]["dims"], (200.0, s.ESPESSURA_CHAPA_MM, 11800.0))
        busway = s.pecas_3d(dados(s.BUSWAY), self.t)
        self.assertEqual(len([p for p in busway if p["cor_tipo"] == "emenda"]), 3)  # a cada 3 m em 11,8 m

    def test_materiais_do_eletroduto(self):
        tubos, itens = s.materiais(dados(Quantidade=2), self.t)
        self.assertEqual(tubos, [{"diametro": "1", "comprimento": 23.6, "especificacao": 'PVC rígido 1"'}])  # 2 × 11,8 m, perda nos quantitativos
        q = {i["item"]: i["quantidade"] for i in itens}
        self.assertEqual(q["Luva"], 2 * 3)  # rígido: barras de 3 m
        self.assertEqual(q["Abraçadeira tipo D"], 2 * 8)
        self.assertEqual(q[s.SELAGEM], 3)
        flexivel = {i["item"] for i in s.materiais(dados(TipoEletroduto="Flexível"), self.t)[1]}
        self.assertNotIn("Luva", flexivel)

    def test_materiais_da_eletrocalha_e_do_busway(self):
        _, itens = s.materiais(dados(s.ELETROCALHA), self.t)
        q = {i["item"]: i["quantidade"] for i in itens}
        self.assertAlmostEqual(q["Eletrocalha perfurada"], round(11.8 * 1.05, 2))
        self.assertEqual((q["Curva vertical interna 90°"], q["Curva vertical externa 90°"]), (1, 1))
        self.assertEqual(q["Suporte de parede para trecho vertical"], 8)
        _, itens = s.materiais(dados(s.BUSWAY), self.t)
        q = {i["item"]: i["quantidade"] for i in itens}
        self.assertEqual((q["Busway (barramento blindado)"], q["Barreira corta-fogo"]), (11.8, 3))

    def test_resumo(self):
        linhas = s.resumo(dados(s.BUSWAY), self.t)
        self.assertEqual(linhas[0], "BW 630 A: 11,80 m (sobe, 3 laje(s) atravessada(s))")
        self.assertEqual(len(linhas), 1 + 4)


class TestRota(unittest.TestCase):
    """O circuito sobe pela subida: quadro no Térreo, tomada no 1º Pavimento (core.rede com ligações)."""

    def setUp(self):
        from freecad.Circuits.core import rede
        self.rede = rede
        self.caminhos = [
            {"pontos": [(0, 0), (3000, 0)], "altura": 2800, "diametro": "1", "nome": "E_terreo", "pavimento": "Térreo"},
            # no 1º, um eletroduto nos mesmos X, Y do Térreo: não pode se juntar com o de baixo
            {"pontos": [(0, 0), (3000, 0), (3000, 2000)], "altura": 2800, "diametro": "3/4", "nome": "E_primeiro",
             "pavimento": "1º Pavimento"},
        ]
        self.caixas = [
            {"id": "Q", "nome": "QD1", "x": 0, "y": 0, "altura": 1500, "tipo": "quadro", "refs": {"QD1"},
             "pavimento": "Térreo"},
            {"id": "T", "nome": "Tomada", "x": 3000, "y": 2000, "altura": 300, "tipo": "ponto", "circuito": "1",
             "comando": "", "quadro": "", "pavimento": "1º Pavimento"},
        ]
        t = s.trecho(PAVIMENTOS[:2], "Térreo", "1º Pavimento", 2800, 2800)
        self.ligacao = s.ligacao(dados(PavimentoDestino="1º Pavimento"), t, (3000, 0), "Subida")

    def info(self, *_):
        return {"secao": 2.5, "fases": 1, "neutro": True, "terra": True}

    def test_ligacao_da_subida(self):
        self.assertEqual(self.ligacao["tipo"], "eletroduto")
        self.assertEqual([p[0] for p in self.ligacao["pontos"]], ["Térreo", "1º Pavimento"])
        self.assertEqual(self.ligacao["comprimentos"], [3000.0])
        self.assertIsNone(s.ligacao(dados(s.BUSWAY), s.trecho(PAVIMENTOS, "Térreo", "3º Pavimento", 0, 0), (0, 0), "B"))

    def test_sem_a_subida_o_quadro_nao_chega(self):
        r = self.rede.analisar(self.caminhos, self.caixas, self.info, ligacoes=[dict(self.ligacao, pontos=[])])
        self.assertEqual(r["circuitos"], [])
        self.assertTrue(any("nenhum quadro" in a for a in r["avisos"]))

    def test_o_circuito_sobe_pela_subida(self):
        r = self.rede.analisar(self.caminhos, self.caixas, self.info, ligacoes=[self.ligacao])
        (circuito,) = r["circuitos"]
        # 3 m no Térreo + 3 m de subida + 2 m no 1º (da subida à tomada) + a descida no quadro (1,3 m) e no ponto (2,5 m)
        self.assertAlmostEqual(circuito["comprimento"], (3000 + 3000 + 2000 + 1300 + 2500) / 1000.0)
        self.assertEqual(circuito["pavimento"], "Térreo")
        (rota,) = r["rotas"]
        self.assertEqual([nome for nome, _ in rota["infraestrutura"]], ["E_terreo", "Subida", "E_primeiro"])
        vertical = [t for t in r["trechos"] if t.get("vertical")]
        self.assertEqual([(t["dono"], t["comprimento"], len(t["condutores"])) for t in vertical], [("Subida", 3.0, 3)])
        self.assertEqual({t["pavimento"] for t in r["trechos"] if t["dono"] == "E_primeiro"}, {"1º Pavimento"})
        self.assertEqual(set(r["fios_por_pavimento"]), {"Térreo"})  # no pavimento do quadro

    def test_grupos_de_pavimentos(self):
        nomes = [n for n, _ in PAVIMENTOS]
        self.assertEqual(s.grupos_de_pavimentos(nomes, [self.ligacao]),
                         [["Térreo", "1º Pavimento"], ["2º Pavimento"], ["3º Pavimento"]])
        self.assertEqual(s.grupos_de_pavimentos(nomes, []), [[n] for n in nomes])

    def test_juntar_mantem_o_pavimento_de_cada_trecho(self):
        r = self.rede.analisar(self.caminhos, self.caixas, self.info, ligacoes=[self.ligacao])
        total = self.rede.juntar([dict(r, pavimento="Térreo")])
        self.assertIn("1º Pavimento", {t["pavimento"] for t in total["trechos"]})
        self.assertEqual(set(total["fios_por_pavimento"]), {"Térreo"})


class TestServico(unittest.TestCase):
    """``services.subidas`` com o FreeCAD simulado: seleção e materiais no pavimento de baixo."""

    MODULOS = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")

    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in self.MODULOS})
        self.patch.start()
        for nome in ("freecad.Circuits.services.subidas", "freecad.Circuits.objects.subida"):
            sys.modules.pop(nome, None)
        self.servico = importlib.import_module("freecad.Circuits.services.subidas")
        objeto = importlib.import_module("freecad.Circuits.objects.subida")
        proxy = objeto.SubidaVertical.__new__(objeto.SubidaVertical)
        self.subida = types.SimpleNamespace(
            Name="Subida", Proxy=proxy, Pavimentos=s.pavimentos_em_texto(PAVIMENTOS), **dados(s.ELETROCALHA))
        self.doc = types.SimpleNamespace(Objects=[self.subida], getObject=lambda nome: self.subida)
        self.subida.Document = self.doc

    def tearDown(self):
        for nome in ("freecad.Circuits.services.subidas", "freecad.Circuits.objects.subida"):
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_acha_a_subida_pelo_simbolo_selecionado(self):
        simbolo = types.SimpleNamespace(subida_planta_de="Subida", Document=self.doc)
        self.assertIs(self.servico.da_selecao([object(), simbolo]), self.subida)
        self.assertIsNone(self.servico.da_selecao([object()]))

    def test_materiais_no_pavimento_de_baixo(self):
        verticais_, componentes = self.servico.materiais(self.doc)
        self.assertEqual(verticais_, [])
        (pav, itens), = componentes
        self.assertEqual(pav, "Térreo")
        self.assertIn("Eletrocalha perfurada", {i["item"] for i in itens})
        self.subida.Tipo = s.ELETRODUTO
        verticais_, _ = self.servico.materiais(self.doc)
        self.assertEqual(verticais_, [{"diametro": "1", "comprimento": 11.8, "especificacao": 'PVC rígido 1"',
                                       "pavimento": "Térreo"}])


if __name__ == "__main__":
    unittest.main()
