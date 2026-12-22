"""Detalhe do quadro: ordem e posição dos dispositivos, barramento pente ou espinha de peixe, desenho e folha."""
import json
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import detalhe_quadro as dq
from freecad.Circuits.core import detalhes, folhas
from freecad.Circuits.core import quadro as regras
from freecad.Circuits.core import quadro_3d as q
from freecad.Circuits.core import quadro_cargas

QUADRO = {"indentificacao_painel": "QD1", "descricao": "Quadro do apartamento", "origem": "QM1", "numero_fases": "3",
          "neutro": "S", "terra": "S", "tensao": "127", "corrente_nominal_disjuntor": "63", "curva_disjuntor": "C",
          "DPS": "S", "classe_DPS": "II", "tensao_DPS": "275", "corrente_DPS": "20", "IDR": "S",
          "sensibilidade_IDR": "30", "bitola": "16", "material_quadro": "Aço"}
ESPINHA = dict(QUADRO, tipo_barramento="Espinha de peixe")


def _c(n, fases="R", disjuntor="16", dr="N", grupo="", destino=None):
    return {"N_circuito": str(n), "Destino": destino or f"Tomadas do ambiente {n}", "Potencia": "1200", "Tensao": "127",
            "Fase_R": "S" if "R" in fases else "N", "Fase_S": "S" if "S" in fases else "N",
            "Fase_T": "S" if "T" in fases else "N", "Disjuntor": disjuntor, "Curva": "C", "DR": dr, "Grupo_DR": grupo,
            "Corrente_DR": "30", "Neutro": "S", "Terra": "S", "Cabo": "2.5"}


CIRCUITOS = quadro_cargas.com_reservas(
    [_c(1, "R", "10"), _c(2, "S", "10"), _c(3, "T"), _c(4, "R"), _c(5, "S", "20", grupo="A"), _c(6, "T", "20", grupo="A"),
     _c(7, "RS", "32", dr="S"), _c(8, "ST", "32", dr="S"), _c(9, "RT"), _c(10, "RS"), _c(11, "T"), _c(12, "R", grupo="A"),
     _c(13, "RST"), _c(14, "S")], 3)


def _desenho(quadro=QUADRO, config=None, circuitos=CIRCUITOS):
    montagem = q.montar(quadro, circuitos, config)
    return dq.desenho({"montagem": montagem, "sigla": "QD1", "quadro": quadro, "circuitos": circuitos,
                       "altura_montagem": 1500}), montagem


def _textos(desenho):
    return [r["texto"] for r in desenho["rotulos"]]


def _caixa(r):
    xs, ys = zip(*dq.cantos_do_rotulo(r))
    return min(xs), min(ys), max(xs), max(ys)


class TestTipoDeBarramento(unittest.TestCase):
    def test_em_branco_e_pente(self):
        self.assertEqual(regras.tipo_barramento({}), regras.PENTE)
        self.assertEqual(regras.tipo_barramento({"tipo_barramento": "pente"}), regras.PENTE)
        self.assertEqual(regras.tipo_barramento({"tipo_barramento": "ESPINHA DE PEIXE"}), regras.ESPINHA)

    def test_na_lista_de_componentes(self):
        especificacoes = {c["item"]: c["especificacao"] for c in regras.componentes(ESPINHA, CIRCUITOS)}
        self.assertIn("tipo espinha de peixe", especificacoes["Barramento de fases"])


class TestConfiguracao(unittest.TestCase):
    def test_valores_invalidos_voltam_ao_padrao(self):
        c = q.configuracao('{"escala": "10", "ordem": "C1", "lados": [], "largura": "abc", "corte": 0, "outra": 1}')
        self.assertEqual((c["escala"], c["ordem"], c["lados"], c["largura"], c["corte"]), (10, [], {}, 0, False))
        self.assertNotIn("outra", c)
        self.assertEqual(q.configuracao("{quebrado"), q.configuracao())
        c["ordem"].append("x")
        self.assertEqual(q.CONFIG_PADRAO["ordem"], [])  # a lista padrão não é compartilhada

    def test_ida_e_volta_em_json(self):
        c = q.configuracao({"ordem": ["C2"], "lados": {"C1": "D"}, "notas": "Aço\nIP40"})
        self.assertEqual(q.configuracao(json.dumps(c)), c)


class TestOrdem(unittest.TestCase):
    def test_ids_estaveis(self):
        lista, _ = q.dispositivos(QUADRO, CIRCUITOS)
        ids = [d["id"] for d in lista]
        self.assertEqual(len(ids), len(set(ids)))
        for esperado in ("geral", "dps:R", "idr", "dr:A", "dr:C7", "C1", "C12"):
            self.assertIn(esperado, ids)
        por_id = {d["id"]: d for d in lista}
        self.assertEqual(por_id["C12"]["alimentacao"], "dr:A")
        self.assertEqual(por_id["C7"]["alimentacao"], "dr:C7")
        self.assertEqual(por_id["C1"]["alimentacao"], "")
        repetidos, _ = q.dispositivos(QUADRO, [_c(1), _c(1)])
        self.assertEqual([d["id"] for d in repetidos][-2:], ["C1", "C1#2"])

    def test_circuito_novo_entra_depois_do_vizinho(self):
        lista = [{"id": i} for i in ("geral", "C1", "C2", "C3")]
        self.assertEqual([d["id"] for d in q.ordenar(lista, ["C3", "geral", "C1", "C9"])], ["C3", "geral", "C1", "C2"])
        self.assertEqual([d["id"] for d in q.ordenar(lista, [])], ["geral", "C1", "C2", "C3"])
        self.assertEqual([d["id"] for d in q.ordenar(lista, ["C1"])], ["geral", "C1", "C2", "C3"])

    def test_ordem_e_quebra_na_montagem(self):
        m = q.montar(QUADRO, CIRCUITOS, {"ordem": ["C14", "geral"], "quebras": ["C1"]})
        self.assertEqual(m["dispositivos"][0]["id"], "C14")
        por_id = {d["id"]: d for d in m["dispositivos"]}
        self.assertEqual(por_id["C14"]["posicao"], "F1 M1")
        self.assertEqual(por_id["C1"]["modulo"], 0)

    def test_medidas_pedidas(self):
        base = q.montar(QUADRO, CIRCUITOS)["dimensoes"]
        m = q.montar(QUADRO, CIRCUITOS, {"largura": 600, "altura": 900, "profundidade": 50})
        self.assertEqual(m["dimensoes"], (600, base[1], 900))
        self.assertEqual(len(m["avisos"]), 1)
        self.assertIn("profundidade", m["avisos"][0])
        self.assertEqual(q.montar(QUADRO, CIRCUITOS, {"modulos_por_fileira": 18})["por_fileira"], 18)
        self.assertEqual(q.montar(QUADRO, CIRCUITOS, {"fileiras": 7})["fileiras"], 7)


class TestPente(unittest.TestCase):
    def test_um_pente_por_vizinhos_do_mesmo_dr(self):
        m = q.montar(QUADRO, CIRCUITOS)
        self.assertEqual(m["tipo_barramento"], regras.PENTE)
        self.assertTrue(m["pentes"])
        por_circuito = {c: d for d in m["dispositivos"] if d["tipo"] == "disjuntor" for c in d["circuitos"]}
        for pente in m["pentes"]:
            self.assertEqual(len({por_circuito[c]["alimentacao"] for c in pente["circuitos"]}), 1)
            self.assertGreaterEqual(len(pente["circuitos"]), 2)
            self.assertEqual(len(pente["dentes"]), pente["polos"])
        self.assertIn(["C5", "C6", "C12"], [p["circuitos"] for p in m["pentes"]])
        self.assertFalse(m["barras"] or m["derivacoes"])


class TestEspinha(unittest.TestCase):
    def setUp(self):
        self.m = q.montar(ESPINHA, CIRCUITOS)

    def test_a_posicao_da_a_fase_do_circuito(self):
        fases = {str(c["N_circuito"]): {f for f in "RST" if c.get(f"Fase_{f}") == "S"} for c in CIRCUITOS}
        for d in self.m["dispositivos"]:
            if d["lado"]:
                ligadas = {"RST"[(d["modulo"] + i) % 3] for i in range(d["polos"])}
                self.assertEqual(ligadas, fases[d["id"][1:]], d["id"])
        self.assertEqual(len(self.m["derivacoes"]), sum(d["polos"] for d in self.m["dispositivos"] if d["lado"]))

    def test_dr_e_os_circuitos_dele_ficam_em_fileira(self):
        for d in self.m["dispositivos"]:
            self.assertEqual(bool(d["lado"]), d["tipo"] == "disjuntor" and not d["alimentacao"], d["id"])
        self.assertEqual(len(self.m["barras"]), 3)

    def test_nada_se_sobrepoe_e_cabe_na_caixa(self):
        for quadro in (QUADRO, ESPINHA):
            m = q.montar(quadro, CIRCUITOS)
            largura, _, altura = m["dimensoes"]
            todos = m["dispositivos"] + m["livres"]
            for i, a in enumerate(todos):
                self.assertGreater(a["x"], -largura / 2)
                self.assertLess(a["x"] + a["largura"], largura / 2)
                self.assertLess(abs(a["z"] + a["altura"] / 2) + a["altura"] / 2, altura / 2)
                for b in todos[i + 1:]:
                    self.assertFalse(a["x"] < b["x"] + b["largura"] and b["x"] < a["x"] + a["largura"]
                                     and a["z"] < b["z"] + b["altura"] and b["z"] < a["z"] + a["altura"])

    def test_trocar_de_lado(self):
        antes = next(d for d in self.m["dispositivos"] if d["id"] == "C13")
        novo = "D" if antes["lado"] == "E" else "E"
        depois = q.montar(ESPINHA, CIRCUITOS, {"lados": {"C13": novo}})
        self.assertEqual(next(d["lado"] for d in depois["dispositivos"] if d["id"] == "C13"), novo)

    def test_so_circuitos_com_dr_vira_pente(self):
        m = q.montar(ESPINHA, [_c(1, dr="S"), _c(2, "S", dr="S")])
        self.assertEqual(m["tipo_barramento"], regras.PENTE)
        self.assertTrue(m["avisos"])

    def test_monofasico(self):
        m = q.montar(dict(ESPINHA, numero_fases="1", DPS="N", IDR="N"), [_c(i) for i in range(1, 7)])
        self.assertEqual([b["fase"] for b in m["barras"]], ["F"])

    def test_pecas_3d_da_espinha(self):
        rotulos = [p["rotulo"] for p in self.m["pecas"] if p["tipo"] == "fases"]
        self.assertIn("Barramento tipo espinha de peixe", rotulos)
        largura, prof, altura = self.m["dimensoes"]
        for peca in self.m["pecas"]:
            for b in peca["blocos"]:
                (x, y, z), (dx, dy, dz) = b["origem"], b["dims"]
                self.assertGreaterEqual(x, -largura / 2 - 1e-6, peca["rotulo"])
                self.assertLessEqual(x + dx, largura / 2 + 1e-6, peca["rotulo"])
                self.assertLessEqual(max(-z, z + dz), altura / 2 + 1e-6, peca["rotulo"])
                self.assertLessEqual(y + dy, prof / 2 + 1e-6, peca["rotulo"])


class TestReservas(unittest.TestCase):
    def test_reservas_com_o_numero_do_circuito(self):
        for quadro in (QUADRO, ESPINHA):
            m = q.montar(quadro, CIRCUITOS)
            reservas = [v for v in m["livres"] if v["reserva"]]
            self.assertEqual(len(reservas), m["reserva"])
            self.assertEqual([v["rotulo"] for v in reservas][:3], ["C15", "C16", "C17"])


class TestDesenho(unittest.TestCase):
    CASOS = [(QUADRO, None), (ESPINHA, None), (QUADRO, {"escala": 2}), (ESPINHA, {"escala": 10}),
             (QUADRO, {"escala": 20, "componentes": True, "porta": "Com visor"}), (ESPINHA, {"instalacao": "Sobrepor"})]

    def test_textos_nao_se_sobrepoem(self):
        for quadro, config in self.CASOS:
            desenho, _ = _desenho(quadro, config)
            caixas = [(_caixa(r), r["texto"]) for r in desenho["rotulos"]]
            for i, ((ax0, ay0, ax1, ay1), a) in enumerate(caixas):
                for (bx0, by0, bx1, by1), b in caixas[i + 1:]:
                    dx, dy = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
                    self.assertFalse(dx > 0.3 * desenho["escala"] and dy > 0.3 * desenho["escala"],
                                     (config, regras.tipo_barramento(quadro), a, b))

    def test_textos_legiveis_no_papel(self):
        for quadro, config in self.CASOS:
            desenho, _ = _desenho(quadro, config)
            for r in desenho["rotulos"]:
                self.assertGreaterEqual(r["altura"] / desenho["escala"], dq.ALTURA_MINIMA - 1e-6, r["texto"])
                self.assertLessEqual(r["altura"] / desenho["escala"], 3.2, r["texto"])

    def test_todo_circuito_na_relacao_com_a_posicao(self):
        for quadro in (QUADRO, ESPINHA):
            m = q.montar(quadro, CIRCUITOS)
            linhas, reservas = dq.linhas_de_circuitos(CIRCUITOS, m)
            self.assertEqual(len(linhas), 17)
            self.assertTrue(all(linha[2] for linha in linhas))
            self.assertEqual(reservas, [14, 15, 16])
        self.assertEqual(linhas[6][8], "Próprio 30mA")
        self.assertEqual(linhas[4][8], "Grupo A")
        self.assertEqual(linhas[0][4:6], ["1200 W", "127 V"])

    def test_dados_do_quadro(self):
        pares = dict(dq.dados_do_quadro({"quadro": ESPINHA, "montagem": q.montar(ESPINHA, CIRCUITOS, {"ip": "IP40"}),
                                         "altura_montagem": 1500}))
        self.assertEqual(pares["Tensão"], "127/220 V")
        self.assertEqual(pares["Condutores"], "3F+N+PE")
        self.assertEqual(pares["Barramento"], "Espinha de peixe, 63 A")
        self.assertEqual(pares["DPS"], "4 x classe II 275 V 20 kA")
        self.assertEqual(pares["Grau de proteção"], "IP40")
        self.assertEqual(pares["Centro ao piso"], "1,50 m")
        self.assertNotIn("Curto-circuito", pares)  # em branco na planilha

    def test_o_usuario_escolhe_o_que_sai(self):
        completo = _textos(_desenho()[0])
        for titulo in ("VISTA FRONTAL SEM A PORTA", "CORTE A-A", "PORTA", "DADOS DO QUADRO QD1", "RELAÇÃO DE CIRCUITOS",
                       "NOTAS", "RISCO DE CHOQUE ELÉTRICO"):
            self.assertIn(titulo, completo)
        self.assertNotIn("COMPONENTES", completo)
        so_vista = _textos(_desenho(config={"corte": False, "vista_porta": False, "dados": False, "circuitos": False,
                                            "com_notas": False})[0])
        for titulo in ("CORTE A-A", "PORTA", "RELAÇÃO DE CIRCUITOS", "NOTAS"):
            self.assertNotIn(titulo, so_vista)
        self.assertIn("COMPONENTES", _textos(_desenho(config={"componentes": True})[0]))
        minhas = _textos(_desenho(config={"notas": "Quadro existente\n\nTrocar o disjuntor geral"})[0])
        self.assertIn("Quadro existente", minhas)
        self.assertIn("Trocar o disjuntor geral", minhas)

    def test_preto_e_branco(self):
        desenho, _ = _desenho(ESPINHA, {"cores": False})
        cores = {f[c] for f in desenho["formas"] for c in ("cor", "cheio")} - {None}
        self.assertLessEqual(cores, {dq.PRETO, dq.BRANCO, dq.CINZA_CLARO, dq.CINZA})

    def test_regioes_dos_dispositivos(self):
        desenho, m = _desenho(ESPINHA)
        self.assertEqual({r[0] for r in desenho["regioes"]}, {d["id"] for d in m["dispositivos"]})


class TestFolha(unittest.TestCase):
    def test_cabe_num_a3(self):
        for quadro in (QUADRO, ESPINHA):
            desenho, _ = _desenho(quadro)
            x0, y0, x1, y1 = dq.limites(desenho)
            self.assertEqual(dq.formato_que_cabe((x1 - x0, y1 - y0), 5, "DT-01 - Quadro QD1"), "A3")
        self.assertEqual(dq.formato_que_cabe((400 * 5, 400 * 5), 5), "A1")

    def test_svg_com_os_limites_do_desenho(self):
        desenho, _ = _desenho()
        svg = dq.svg(desenho, 0.2, 1000.0, -500.0)
        self.assertIn('fill="#ffffff"', svg)
        self.assertIn('font-weight="bold"', svg)
        x0, y0, x1, y1 = dq.limites(desenho)
        lidos = folhas.limites_do_svg(svg)
        for lido, certo in zip(lidos, (x0 + 1000, y0 - 500, x1 + 1000, y1 - 500)):
            self.assertAlmostEqual(lido, certo, delta=15.0)  # 3 mm no papel

    def test_svg_escapa_os_textos(self):
        desenho, _ = _desenho(circuitos=[_c(1, destino="Forno & <cooktop>")])
        svg = dq.svg(desenho, 0.2)
        self.assertIn("Forno &amp; &lt;cooktop&gt;", svg)

    def test_guardar_e_ler(self):
        desenho, _ = _desenho()
        lido = dq.ler(dq.codificar(desenho))
        self.assertEqual(dq.svg(lido, 0.2), dq.svg(desenho, 0.2))
        self.assertIsNone(dq.ler("não é um desenho"))

    def test_textos_agrupados_por_coluna(self):
        desenho, _ = _desenho()
        blocos = dq.textos_agrupados(desenho["rotulos"])
        self.assertLess(len(blocos), 0.6 * len(desenho["rotulos"]))
        self.assertEqual(sorted(t for b in blocos for t in b["linhas"] if t != " "), sorted(_textos(desenho)))
        for b in blocos:  # cada linha continua na altura em que estava
            for n, texto in enumerate(b["linhas"]):
                if texto != " ":
                    self.assertTrue(any(r["texto"] == texto and abs(r["y"] - (b["y"] - n * b["passo"])) < 0.2
                                        for r in desenho["rotulos"]), texto)

    def test_escala_do_carimbo(self):
        self.assertEqual(folhas.escala_do_carimbo(1, [(5, True)]), "1:5")
        self.assertEqual(folhas.escala_do_carimbo(1, [(5, True), (20, True)]), "Indicadas")
        self.assertEqual(folhas.escala_do_carimbo(50, [(50, False), (20, True)]), "1:50 e indicadas")
        self.assertEqual(folhas.escala_do_carimbo(50, [(50, False)]), "1:50")
        self.assertEqual(folhas.escala_do_carimbo(1, []), "")

    def test_no_catalogo_dos_detalhes(self):
        desenho, m = _desenho()
        pelo_catalogo = detalhes.desenho("quadro_frontal", {"montagem": m, "sigla": "QD1", "quadro": QUADRO,
                                                            "circuitos": CIRCUITOS})
        self.assertEqual(detalhes.limites(desenho), dq.limites(desenho))
        self.assertTrue(pelo_catalogo["formas"])


if __name__ == "__main__":
    unittest.main()
