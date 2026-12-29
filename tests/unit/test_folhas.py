"""Folhas de desenho: formato e carimbo NBR, escala, arrumação, SVG das vistas, cortes (core/folhas.py)."""
import struct
import unittest
import xml.etree.ElementTree as ET

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import folhas

FREECAD_NS = "http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace"


class TestFormato(unittest.TestCase):
    def test_margens_da_nbr_10068(self):
        self.assertEqual(folhas.margens("A1"), (25.0, 10.0, 10.0, 10.0))
        self.assertEqual(folhas.margens("A3"), (25.0, 7.0, 7.0, 7.0))
        with self.assertRaises(ValueError):
            folhas.tamanho("B2")

    def test_carimbo_no_canto_inferior_direito(self):
        x0, y0, x1, y1 = folhas.retangulo_do_carimbo("A3")
        self.assertEqual((x1, y0), (413.0, 7.0))
        self.assertEqual((x1 - x0, y1 - y0), (folhas.CARIMBO_LARGURA, folhas.CARIMBO_ALTURA))

    def test_modelo_e_svg_valido_com_campos_editaveis(self):
        raiz = ET.fromstring(folhas.modelo_svg("A1"))
        self.assertEqual(raiz.get("width"), "841mm")
        self.assertEqual(raiz.get("viewBox"), "0 0 841 594")
        editaveis = [t.get(f"{{{FREECAD_NS}}}editable") for t in raiz.iter("{http://www.w3.org/2000/svg}text")]
        self.assertEqual([e for e in editaveis if e], folhas.campos_do_carimbo())

    def test_campos_cabem_no_carimbo(self):
        for linha in range(folhas.LINHAS_CARIMBO):
            campos = [c for c in folhas.CAMPOS_CARIMBO if c[4] == linha]
            x, primeira, largura, linhas = folhas.LOGO_CARIMBO
            logo = largura if primeira <= linha < primeira + linhas else 0
            self.assertEqual(sum(c[3] for c in campos) + logo, folhas.CARIMBO_LARGURA)

    def test_quadro_do_logotipo(self):
        PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + struct.pack(">II", 900, 300) + b"\x00" * 8
        self.assertEqual(folhas.tipo_da_imagem(PNG), "image/png")
        self.assertEqual(folhas.tipo_da_imagem(b"\xff\xd8\xff\xe0abc"), "image/jpeg")
        self.assertEqual(folhas.tipo_da_imagem(b'<?xml version="1.0"?>\n<svg xmlns="x"/>'), "image/svg+xml")
        self.assertIsNone(folhas.tipo_da_imagem(b"texto qualquer"))
        with self.assertRaises(ValueError):
            folhas.dados_do_logo(b"texto qualquer")
        with self.assertRaises(ValueError):
            folhas.dados_do_logo(b"")
        with self.assertRaises(ValueError):
            folhas.dados_do_logo(PNG + b"\x00" * folhas.LOGO_MAXIMO_BYTES)
        logo = folhas.dados_do_logo(PNG)
        self.assertEqual(logo[0], "image/png")
        # sem logotipo: o quadro vazio com o rótulo; com ele, a imagem dentro do quadro, sem deformar
        vazio = ET.fromstring(folhas.modelo_svg("A3"))
        self.assertIn("LOGOTIPO", [t.text for t in vazio.iter("{http://www.w3.org/2000/svg}text")])
        raiz = ET.fromstring(folhas.modelo_svg("A3", None, logo))
        imagem = next(raiz.iter("{http://www.w3.org/2000/svg}image"))
        x0, y0, x1, y1 = folhas.retangulo_do_carimbo("A3")
        lx, ly, lw, lh = folhas.retangulo_do_logo()
        # 900 × 300 (3:1) no quadro de 46 × 24 mm: toda a largura, 15,33 mm de altura, centrada na vertical
        self.assertAlmostEqual(float(imagem.get("x")), x0 + lx + folhas.FOLGA_LOGO, places=2)
        self.assertAlmostEqual(float(imagem.get("width")), lw - 2 * folhas.FOLGA_LOGO, places=2)
        self.assertAlmostEqual(float(imagem.get("height")), (lw - 2 * folhas.FOLGA_LOGO) / 3, places=2)
        self.assertAlmostEqual(float(imagem.get("y")) + float(imagem.get("height")) / 2, 297 - y1 + ly + lh / 2,
                               places=2)
        self.assertEqual(imagem.get("preserveAspectRatio"), "xMidYMid meet")
        self.assertTrue(imagem.get("{http://www.w3.org/1999/xlink}href").startswith("data:image/png;base64,"))
        self.assertNotIn("LOGOTIPO", [t.text for t in raiz.iter("{http://www.w3.org/2000/svg}text")])
        # a linha entre o projeto e o conteúdo não atravessa o logotipo
        y_meio = 297 - y1 + 2 * folhas.ALTURA_LINHA_CARIMBO
        for caminho in raiz.iter("{http://www.w3.org/2000/svg}path"):
            if caminho.get("d", "").startswith("M") and f",{y_meio:g} H" in caminho.get("d"):
                self.assertTrue(caminho.get("d").startswith(f"M {x0 + lw:g},"))
        self.assertEqual(folhas.tamanho_da_imagem(PNG), (900, 300))
        self.assertEqual(folhas.tamanho_da_imagem(b"GIF89a" + struct.pack("<HH", 40, 20)), (40, 20))
        jpeg = b"\xff\xd8\xff\xe0" + struct.pack(">H", 4) + b"ab" + b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 120, 640)
        self.assertEqual(folhas.tamanho_da_imagem(jpeg + b"\x00" * 12), (640, 120))
        self.assertEqual(folhas.tamanho_da_imagem(b'<svg xmlns="x" viewBox="0 0 400 200">'), (400.0, 200.0))
        self.assertEqual(folhas.tamanho_da_imagem(b'<svg width="30" height="60">'), (30.0, 60.0))
        self.assertIsNone(folhas.tamanho_da_imagem(b"<svg>"))
        self.assertEqual(folhas.encaixar_imagem((0, 0, 40, 20), (10, 10)), (10.0, 0.0, 20.0, 20.0))
        self.assertEqual(folhas.encaixar_imagem((0, 0, 40, 20), None), (0, 0, 40, 20))
        # a marca e o nome do arquivo mudam com o logotipo
        cores = ("#F5C400", "#43A047")
        self.assertEqual(folhas.marca_do_modelo(cores), "2|#F5C400|#43A047")
        self.assertTrue(folhas.marca_do_modelo(cores, logo).startswith("2|#F5C400|#43A047|logo "))
        self.assertEqual(folhas.nome_do_modelo("A1", cores, None, cores), "Circuits_A1.svg")
        self.assertRegex(folhas.nome_do_modelo("A1", cores, logo, cores), r"^Circuits_A1_logo[0-9a-f]{10}\.svg$")

    def test_fonte_das_tabelas(self):
        self.assertEqual(folhas.fonte_das_tabelas("win32"), "Arial")
        self.assertEqual(folhas.fonte_das_tabelas("darwin"), "Helvetica")
        self.assertEqual(folhas.fonte_das_tabelas("linux"), "DejaVu Sans")

    def test_numeros_e_nomes(self):
        self.assertEqual(folhas.rotulo_folha(2, 5), "02/05")
        self.assertEqual(folhas.proxima_letra(["A", "B"]), "C")
        self.assertEqual(folhas.proxima_letra([chr(65 + i) for i in range(26)]), "AA")
        self.assertEqual(folhas.proximo_detalhe(["D1", "D3"]), "D2")
        self.assertEqual(folhas.texto_escala(50), "1:50")
        self.assertEqual(folhas.escala_do_detalhe(50), 25)
        self.assertEqual(folhas.escala_do_detalhe(100), 50)
        self.assertEqual(folhas.escala_do_detalhe(2), 1)


class TestOrganizar(unittest.TestCase):
    def test_maior_escala_que_cabe(self):
        # planta de 30 × 20 m num A1 (área útil ~796 × 569 mm): 1:50 = 600 × 400 mm cabe
        r = folhas.organizar([{"nome": "P", "largura": 30000, "altura": 20000, "tipo": "desenho"}], "A1")
        self.assertTrue(r["cabe"])
        self.assertEqual(r["escala"], 50)
        vista = r["vistas"][0]
        self.assertAlmostEqual(vista["largura"], 600.0)
        self.assertLess(vista["titulo_y"], vista["y"] - vista["altura"] / 2)  # título embaixo

    def test_vistas_nao_se_sobrepoem_nem_ao_carimbo(self):
        vistas = [{"nome": f"V{i}", "largura": 9000, "altura": 6000, "tipo": "desenho"} for i in range(6)]
        r = folhas.organizar(vistas, "A1")
        self.assertTrue(r["cabe"])
        caixas = [(v["x"] - v["largura"] / 2, v["titulo_y"] - folhas.ALTURA_TITULO / 2,
                   v["x"] + v["largura"] / 2, v["y"] + v["altura"] / 2) for v in r["vistas"]]
        carimbo = folhas.retangulo_do_carimbo("A1")
        x0, y0, x1, y1 = folhas.area_util("A1")
        for i, a in enumerate(caixas):
            self.assertTrue(x0 - 1e-6 <= a[0] and a[2] <= x1 + 1e-6 and y0 - 1e-6 <= a[1] and a[3] <= y1 + 1e-6)
            self.assertFalse(a[0] < carimbo[2] and a[2] > carimbo[0] and a[1] < carimbo[3] and a[3] > carimbo[1])
            for b in caixas[i + 1:]:
                self.assertFalse(a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1])

    def test_detalhe_ampliado_e_tabela_em_tamanho_real(self):
        r = folhas.organizar([{"nome": "P", "largura": 30000, "altura": 20000, "tipo": "desenho"},
                              {"nome": "D", "largura": 2000, "altura": 2000, "tipo": "detalhe"},
                              {"nome": "T", "largura": 150, "altura": 60, "tipo": "tabela"}], "A0")
        escalas = {v["nome"]: v["escala"] for v in r["vistas"]}
        self.assertEqual(escalas["D"], folhas.escala_do_detalhe(r["escala"]))
        self.assertEqual(escalas["T"], 1.0)

    def test_escala_fixa_e_nao_cabe(self):
        grande = [{"nome": "P", "largura": 60000, "altura": 40000, "tipo": "desenho"}]
        self.assertEqual(folhas.organizar(grande, "A1", escala=100)["escala"], 100)
        r = folhas.organizar(grande, "A1", escala=20)
        self.assertFalse(r["cabe"])
        self.assertEqual(len(r["vistas"]), 1)


class TestSvg(unittest.TestCase):
    def test_limites_de_caminhos_circulos_linhas_e_textos(self):
        svg = ('<path d="M 0,0 L 100,0 A 10 10 0 0 1 120,-30 Z"/><circle cx="300" cy="40" r="5"/>'
               '<line x1="-20" y1="5" x2="10" y2="60"/><text transform="translate(50,90) scale(1,-1)">x</text>')
        self.assertEqual(folhas.limites_do_svg(svg), (-20.0, -30.0, 305.0, 90.0))
        self.assertIsNone(folhas.limites_do_svg("<g></g>"))

    def test_caminho_relativo_e_horizontal_vertical(self):
        self.assertEqual(folhas.limites_do_svg('<path d="m 10,10 l 5,5 h 20 v -40 z"/>'), (10.0, -25.0, 35.0, 15.0))

    def test_limites_contam_o_texto_inteiro(self):
        texto = ('<g transform ="scale(1,-1)"><text font-size="100" style="text-anchor:start" '
                 'transform="rotate(0.0,0,0) translate(1000.0,500.0) scale(1,-1)">\nABCDEFGHIJ</text></g>')
        self.assertEqual(folhas.limites_do_svg(texto), (1000.0, 500.0, 1550.0, 600.0))  # 10 letras de 55
        girado = texto.replace("rotate(0.0,0,0)", "rotate(90.0,0,0)")
        xmin, ymin, xmax, ymax = folhas.limites_do_svg(girado)
        self.assertAlmostEqual(ymax - ymin, 550.0)
        self.assertAlmostEqual(xmax - xmin, 100.0)

    def test_unidades_do_simbolo_pela_versao(self):
        self.assertAlmostEqual(folhas.unidades_por_mm(["1", "0", "2"]), 96.0 / 25.4)
        self.assertEqual(folhas.unidades_por_mm(["1", "1", "0"]), 10.0)
        self.assertEqual(folhas.unidades_por_mm(["2", "0"]), 10.0)
        self.assertAlmostEqual(folhas.unidades_por_mm([]), 96.0 / 25.4)
        self.assertIn("scale(10.000000)", folhas.montar_simbolo(["<path/>"], 10.0))

    def test_simbolo_na_escala_real(self):
        svg = folhas.montar_simbolo(["<path d='M 0 0'/>"])
        self.assertTrue(svg.startswith(folhas.CABECALHO_SVG))
        self.assertIn('<g transform="scale(3.779528)">', svg)  # o TechDraw lê px de 96 dpi
        self.assertNotIn("clipPath", svg)  # o Qt só lê SVG Tiny
        ET.fromstring(svg.replace("'", '"'))

    def test_deslocamento_do_detalhe(self):
        # planta de 0 a 8000 × 0 a 5000; região em volta de (500, 2500), a 1:25
        x, y = folhas.deslocamento_do_detalhe((0, 0, 8000, 5000), (-300, 1700, 1300, 3300), 0.04)
        self.assertAlmostEqual(x, (4000 - 500) * 0.04)
        self.assertAlmostEqual(y, (2500 - 2500) * 0.04)


class TestTipoDeLinhaNaFolha(unittest.TestCase):
    """O ``Draft.get_svg`` escreve ``stroke-dasharray:none`` em toda linha: a pontilhada saía cheia na folha."""

    CAMINHO = '<path d="M 0,0 L 1000,0" style="stroke-width:17.5;stroke-dasharray:none;stroke-linecap:square;"/>'

    def test_tracejado_em_milimetros_do_papel(self):
        svg = folhas.tipo_de_linha(self.CAMINHO, "Dotted", 1 / 50)
        self.assertIn("stroke-dasharray:5,60;", svg)  # 0,1 e 1,2 mm no papel a 1:50, em mm do modelo
        self.assertIn("stroke-dasharray:100,75;", folhas.tipo_de_linha(self.CAMINHO, "Dashed", 1 / 50))

    def test_linha_cheia_nao_muda(self):
        self.assertEqual(folhas.tipo_de_linha(self.CAMINHO, "Solid", 1 / 50), self.CAMINHO)


class TestCorte(unittest.TestCase):
    def test_origem_no_modelo(self):
        plano = folhas.corte((-500, 2000), (8500, 2000), referencia=(4000, 2500))
        self.assertEqual(plano["origem"], (4000.0, 2000.0))

    def test_plano_pela_linha(self):
        plano = folhas.corte((0, 0), (1000, 0))  # linha para +x: olha para -y (a direita dela)
        self.assertEqual(plano["olhar"], (0.0, -1.0))
        self.assertEqual(plano["normal"], (-0.0, 1.0, 0.0))
        self.assertEqual(plano["comprimento"], 1000)
        with self.assertRaises(ValueError):
            folhas.corte((1, 1), (1, 1))

    def test_tamanho_pela_extensao_do_modelo(self):
        plano = folhas.corte((0, 0), (0, 500))
        self.assertEqual(folhas.tamanho_do_corte((0, 0, 0, 8000, 12000, 6000), plano), (12000, 6000))

    def test_setas_nas_duas_pontas(self):
        marcas = folhas.marcas_do_corte((0, 0), (1000, 0), "A", 100)
        self.assertEqual(len(marcas["setas"]), 4)
        self.assertEqual([letra for *_, letra in marcas["letras"]], ["A", "A"])
        self.assertTrue(all(y < 0 for _, y, _ in marcas["letras"]))  # do lado para onde olha
        self.assertEqual(folhas.titulo_do_corte("B"), "Corte B-B")
        self.assertEqual(folhas.titulo_da_vista("Planta baixa - Térreo", 50), ["PLANTA BAIXA - TÉRREO", "ESCALA 1:50"])
        self.assertEqual(folhas.titulo_da_vista("Circuitos QD1", 1, "tabela"), ["CIRCUITOS QD1"])

class TestCarimboParametrico(unittest.TestCase):
    def test_valores_e_mudancas(self):
        valores = folhas.valores_do_carimbo({"obra": "Rua A", "projeto": ""}, "Casa", {"CarimboTitulo": "Planta"}, 2, 3)
        self.assertEqual((valores["Projeto"], valores["Obra"], valores["Titulo"], valores["Folha"]),
                         ("Casa", "Rua A", "Planta", "02/03"))
        editados = dict(valores, Obra="Rua B", Folha="09/09", Escala="1:50", Projeto="Casa")
        self.assertEqual(folhas.mudancas_no_carimbo(editados, valores, "Casa"), ({"obra": "Rua B"}, {}))
        self.assertEqual(folhas.mudancas_no_carimbo(dict(valores, Projeto="Casa Nova"), valores, "Casa"),
                         ({"projeto": "Casa Nova"}, {}))


class TestFaixaDeDestaque(unittest.TestCase):
    def test_disciplina_e_fase_pelo_nome(self):
        self.assertEqual(folhas.disciplina("ELETRICA"), ("Elétrico", "#F5C400"))
        self.assertEqual(folhas.disciplina("Hidráulica")[0], "Hidráulico")
        self.assertEqual(folhas.disciplina(""), ("Elétrico", "#F5C400"))
        self.assertEqual(folhas.disciplina("Mecânico"), ("Mecânico", folhas.COR_OUTRA_DISCIPLINA))
        self.assertEqual(folhas.fase("asbuilt")[0], "As built")
        self.assertEqual(folhas.fase("pre projeto")[0], "Pré-projeto")
        self.assertEqual(folhas.fase("liberado para obra")[0], "Para execução")
        self.assertEqual(folhas.fase(None)[0], folhas.FASE_PADRAO)
        cores = [c for c, _ in folhas.DISCIPLINAS.values()]
        self.assertEqual(len(cores), len(set(cores)))  # cada disciplina com a sua cor

    def test_texto_legivel_sobre_o_fundo(self):
        self.assertEqual(folhas.cor_do_texto("#F5C400"), "#000000")
        self.assertEqual(folhas.cor_do_texto("#1565C0"), "#FFFFFF")
        self.assertEqual(folhas.cor_do_texto("#FFFFFF"), "#000000")
        self.assertEqual(folhas.cor_do_texto("#000000"), "#FFFFFF")

    def test_folha_com_a_sua_fase(self):
        parametros = {"disciplina": "Elétrico", "fase": "Projeto executivo"}
        valores = folhas.valores_do_carimbo(parametros, "Casa", {"CarimboFase": "As built"}, 1, 1)
        self.assertEqual((valores["Disciplina"], valores["Fase"]), ("ELÉTRICO", "AS BUILT"))
        destaque = folhas.destaque_da_folha(parametros, {"CarimboFase": "As built"})
        self.assertEqual(folhas.cores_do_destaque(destaque), ("#F5C400", "#B71C1C"))
        editados = dict(valores, Disciplina="hidráulico", Fase="executivo")
        self.assertEqual(folhas.mudancas_no_carimbo(editados, valores, "Casa", {"CarimboFase": "As built"}),
                         ({"disciplina": "Hidráulico"}, {"CarimboFase": "Projeto executivo"}))

    def test_modelo_com_a_faixa_colorida(self):
        raiz = ET.fromstring(folhas.modelo_svg("A3", ("#1565C0", "#B71C1C")))
        svg = "{http://www.w3.org/2000/svg}"
        fundos = [r.get("style") for r in raiz.iter(f"{svg}rect") if "fill:#" in (r.get("style") or "")]
        self.assertEqual(fundos, ["fill:#1565C0;stroke:none", "fill:#B71C1C;stroke:none"])
        textos = {t.get(f"{{{FREECAD_NS}}}editable"): t.get("style") for t in raiz.iter(f"{svg}text")}
        self.assertIn("fill:#FFFFFF", textos["Disciplina"])
        self.assertIn("font-weight:bold", textos["Fase"])
        x0, y0, x1, y1 = folhas.retangulo_do_carimbo("A3")
        faixa = [r for r in raiz.iter(f"{svg}rect") if "fill:#1565C0" in (r.get("style") or "")][0]
        self.assertAlmostEqual(float(faixa.get("y")), 297 - y1)  # no alto do carimbo
        self.assertIn("#F5C400", folhas.modelo_svg("A3"))  # padrão: Elétrico


class TestSvgDoCorte(unittest.TestCase):
    def test_linhas_e_superficies_cortadas(self):
        parede = [[(0, 0), (150, 0), (150, 2800), (0, 2800)], [(50, 1000), (100, 1000), (100, 1200)]]
        svg = folhas.svg_do_corte([[(0, 0), (5000, 0)], [(150, 2800), (5000, 2800)]], [parede], 0.02)
        ET.fromstring(svg)
        self.assertEqual(folhas.limites_do_svg(svg), (0.0, 0.0, 5000.0, 2800.0))
        self.assertIn('scale(1,-1)', svg)  # Y do modelo para cima
        self.assertIn('fill-rule="evenodd"', svg)  # o furo da superfície fica vazado
        self.assertIn(f'stroke-width="{0.35 / 0.02:.6g}"', svg)  # espessura no papel
        self.assertEqual(svg.count("<path"), 2)  # um caminho para as superfícies e um para todas as linhas

    def test_sem_nada(self):
        self.assertEqual(folhas.svg_do_corte([], [], 0.02), "")


class TestEspessuraDasLinhas(unittest.TestCase):
    """A espessura escolhida na folha impressa: em mm da linha normal, as outras na mesma proporção."""

    def test_vale_a_do_desenho_depois_a_da_folha_depois_a_do_projeto(self):
        self.assertEqual(folhas.espessura_da_linha(0.2, 0.5, 0.7), 0.2)
        self.assertEqual(folhas.espessura_da_linha(0, 0.5, 0.7), 0.5)
        self.assertEqual(folhas.espessura_da_linha(0, 0, "0,25"), 0.25)  # texto da planilha de parâmetros
        self.assertEqual(folhas.espessura_da_linha(0, None, "fina"), folhas.ESPESSURA_NORMAL_MM)

    def test_multiplica_as_espessuras_e_nao_mexe_no_resto(self):
        svg = ('<path d="M 0,0 L 17.5,0" stroke-width="17.5 px" style="stroke-width:17.5;stroke-miterlimit:4"/>'
               '<path stroke-width="0.25"/><text stroke-width="0" font-size="17.5">a</text>')
        self.assertEqual(folhas.engrossar(svg, 2.0),
                         '<path d="M 0,0 L 17.5,0" stroke-width="35 px" style="stroke-width:35;stroke-miterlimit:4"/>'
                         '<path stroke-width="0.5"/><text stroke-width="0" font-size="17.5">a</text>')

    def test_sem_mudanca_o_desenho_e_o_mesmo(self):
        svg = '<path stroke-width="17.500001 px"/>'
        self.assertIs(folhas.engrossar(svg, 1.0), svg)


if __name__ == "__main__":
    unittest.main()
