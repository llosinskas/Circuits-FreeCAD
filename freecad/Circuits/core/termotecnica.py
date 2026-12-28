"""Famílias da Termotécnica (códigos TEL) usadas no SPDA, sem FreeCAD.

Códigos, medidas e aplicações do catálogo de produtos da Termotécnica Para-raios, edição ``EDICAO``.
``PRODUTOS`` dá o nome e a medida de cada código; as outras funções escolhem a família pelo material, pela
seção e pelo modo de fixação e devolvem [(código, quantidade)], que ``itens`` transforma nas linhas do
quantitativo. Quem monta o projeto é ``core.spda``.

O alumínio é usado em **barra chata** (não pode ser enterrado nem embutido); cobre e aço, em cabo.
"""
import math

EDICAO = "2023-1"

PARAFUSO = "Parafuso e bucha"
ISOLADOR = "Isolador FIXATEL com parafusos e buchas"
ISOLADOR_COLADO = "Isolador FIXATEL colado (sem furar)"
ADERIBASE = "ADERIBASE colada (telha metálica)"
FIXACOES = (PARAFUSO, ISOLADOR, ISOLADOR_COLADO, ADERIBASE)

# Uma peça por seção [mm²]: largura e espessura [mm], códigos com e sem furos, curvas 90° e minicaptor
BARRAS = {
    70: {"nome": "7/8\" x 1/8\" (70 mm²)", "medida": "7/8\" x 1/8\"", "largura": 22.2, "espessura": 3.2,
         "furada": "771", "lisa": "776", "curva_plana": "781", "curva_plana_lisa": "784", "curva_fachada": "778",
         "minicaptor": "942"},
    120: {"nome": "3/4\" x 1/4\" (120 mm²)", "medida": "3/4\" x 1/4\"", "largura": 19.05, "espessura": 6.35,
          "furada": "770", "lisa": "770", "curva_plana": "782", "curva_plana_lisa": "785", "curva_fachada": "779",
          "minicaptor": "922"},
}
NOMES_DAS_BARRAS = tuple(b["nome"] for b in BARRAS.values())

# código -> (item do quantitativo, medida ou aplicação)
PRODUTOS = {
    "771": ("Barra chata de alumínio", "7/8\" x 1/8\" x 3 m (70 mm²) com furos Ø 7 mm"),
    "770": ("Barra chata de alumínio", "3/4\" x 1/4\" x 3 m (120 mm²) com furos Ø 7 mm"),
    "776": ("Barra chata de alumínio", "7/8\" x 1/8\" x 6 m (70 mm²) sem furos"),
    "778": ("Curva 90° de barra chata (cobertura-fachada)", "7/8\" x 1/8\" x 300 mm em alumínio"),
    "779": ("Curva 90° de barra chata (cobertura-fachada)", "3/4\" x 1/4\" x 300 mm em alumínio"),
    "781": ("Curva horizontal 90° de barra chata", "7/8\" x 1/8\" x 300 mm em alumínio com furos"),
    "782": ("Curva horizontal 90° de barra chata", "3/4\" x 1/4\" x 300 mm em alumínio com furos"),
    "784": ("Curva horizontal 90° de barra chata", "7/8\" x 1/8\" x 300 mm em alumínio sem furos"),
    "785": ("Curva horizontal 90° de barra chata", "3/4\" x 1/4\" x 300 mm em alumínio sem furos"),
    "5735": ("Cabo de cobre nu", "35 mm²"), "5750": ("Cabo de cobre nu", "50 mm²"),
    "5770": ("Cabo de cobre nu", "70 mm²"),
    "5650": ("Cabo de aço cobreado", "7 fios, 50 mm²"), "5670": ("Cabo de aço cobreado", "7 fios, 70 mm²"),
    "5738": ("Cordoalha de aço galvanizado", "Ø 3/8\" (51 mm²)"),
    "5776": ("Cordoalha de aço galvanizado", "Ø 7/16\" (74 mm²)"),
    "723": ("Grampo para conexão entre barras chatas", "alumínio, até 28 mm de largura"),
    "722": ("Conector bimetálico barra-cabo (medição da descida)", "barra 40-120 mm² com cabo de cobre 35-50 mm²"),
    "725": ("Grampo multidirecional para cabos", "estanhado, 35-70 mm²"),
    "560": ("Conector de medição (desconectável) da descida", "latão, cobre 35-70 mm²"),
    "565": ("Conector de medição (desconectável) da descida", "bronze estanhado, 35-70 mm²"),
    "740": ("Presilha para barra chata", "alumínio, furo Ø 8 mm"),
    "744": ("Presilha para cabo", "latão, furo Ø 5 mm, 35-50 mm²"),
    "745": ("Presilha para cabo", "latão estanhado, furo Ø 8 mm, 35-50 mm²"),
    "746": ("Presilha para cabo", "latão estanhado, furo Ø 5 mm, 70 mm²"),
    "747": ("Presilha para cabo", "latão estanhado, furo Ø 8 mm, 70 mm²"),
    "726": ("Isolador (suporte termoplástico FIXATEL)", "com parafusos inox"),
    "757": ("Suporte colável ADERIBASE", "alumínio, afastamento 40 mm, parafuso Ø 1/4\""),
    "5321": ("Parafuso para emenda de barra chata", "alumínio, fenda Philips Ø 1/4\" x 5/8\""),
    "5313": ("Porca sextavada", "alumínio Ø 1/4\""),
    "5333": ("Parafuso autoatarraxante", "inox Ø 4,2 x 32 mm"),
    "5346": ("Parafuso sextavado rosca soberba", "inox Ø M6 x 45 mm"),
    "5303": ("Arruela lisa", "inox Ø 1/4\""), "5305": ("Arruela lisa", "inox aba larga Ø 5 mm"),
    "5306": ("Bucha de nylon", "Ø 6 mm"), "5308": ("Bucha de nylon", "Ø 8 mm"),
    "5904": ("Adesivo epóxi para superfície porosa", "1 kg (cerca de 40 fixações)"),
    "5905": ("Vedante de poliuretano (PU)", "bisnaga 380 g (estimado: 40 furos)"),
    "5906": ("Pasta antióxido", "pote 400 g (estimado: 100 conexões)"),
    "5907": ("Adesivo de poliuretano para superfície lisa", "bisnaga 290 ml (cerca de 20 fixações)"),
    "942": ("Terminal aéreo (minicaptor) em barra chata", "alumínio 7/8\" x 1/8\" x 300 mm"),
    "922": ("Terminal aéreo (minicaptor) em barra chata", "alumínio 3/4\" x 1/4\" x 600 mm"),
    "5124": ("Terminal aéreo (minicaptor) de inserção", "aço galvanizado a fogo Ø 10 x 300 mm"),
    "5024": ("Fixador universal estanhado", "1 condutor 35-70 mm²"),
    "010": ("Captor tipo Franklin", "latão cromado, h = 250 mm"),
    "470": ("Mastro para captor", "3 m x Ø 2\""), "474": ("Mastro para captor", "4 m x Ø 2\""),
    "475": ("Mastro para captor", "5 m x Ø 2\""), "471": ("Mastro para captor", "6 m x Ø 2\""),
    "490": ("Mastro para captor", "telescópico 7 m"), "491": ("Mastro para captor", "telescópico 8 m"),
    "500": ("Mastro para captor", "telescópico 9 m"), "501": ("Mastro para captor", "telescópico 10 m"),
    "452": ("Conjunto de estais rígidos", "Ø 2\" x 0,5 m"), "454": ("Conjunto de estais rígidos", "Ø 2\" x 1 m"),
    "450": ("Conjunto de estais rígidos", "Ø 2\" x 1,5 m"), "453": ("Conjunto de estais rígidos", "Ø 2\" x 2 m"),
    "451": ("Conjunto de estais rígidos", "Ø 2\" x 3 m"),
    "415": ("Conjunto de estais flexíveis", "Ø 2\" x 6 m"), "412": ("Conjunto de estais flexíveis", "Ø 2\" x 8 m"),
    "075": ("Base para mastro", "alumínio fundido Ø 2\""),
    "808": ("Abraçadeira de aterramento do mastro", "Ø 2\", sem conector"),
    "805": ("Abraçadeira de aterramento do mastro", "Ø 2\", com um conector para cabo 35-70 mm²"),
    "541": ("Caixa de inspeção suspensa", "PP, bocal Ø 1\""),
    "5501": ("Eletroduto de proteção da descida", "PVC Ø 1\" x 3 m"),
    "5510": ("Abraçadeira para eletroduto", "PVC tipo colar Ø 1\""),
    "5814": ("Haste de aterramento", "aço cobreado Ø 5/8\" x 2,40 m"),
    "5820": ("Haste de aterramento", "aço cobreado Ø 5/8\" x 3,00 m"),
    "552": ("Caixa de inspeção do aterramento", "PVC Ø 300 x 300 mm"),
    "551": ("Tampa da caixa de inspeção", "ferro fundido Ø 300 mm, aba estreita"),
}
# altura [mm] -> (mastro, conjuntos de estais, fixadores), Ø 2" sobre blocos em laje de concreto
MASTROS = ((3000.0, "470", ("452",), 10), (4000.0, "474", ("454",), 10), (5000.0, "475", ("453",), 10),
           (6000.0, "471", ("451",), 10), (7000.0, "490", ("450", "415"), 16), (8000.0, "491", ("450", "415"), 16),
           (9000.0, "500", ("451", "415"), 16), (10000.0, "501", ("451", "412"), 16))
# O catálogo não tem o aço cobreado de 35 mm² (admitido na captação desde a NBR 5419:2026)
_CABOS = {"aço cobreado": ((35, None), (50, "5650"), (70, "5670")), "cobre": ((35, "5735"), (50, "5750"), (70, "5770")), "aço": ((50, "5738"), (74, "5776"))}
FUROS_POR_PU, CONEXOES_POR_PASTA, FIXACOES_POR_EPOXI, FIXACOES_POR_PU_ADESIVO = 40, 100, 40, 20


def tel(codigo):
    return f"Tel {codigo}"


def eh_aluminio(material):
    return str(material).lower().startswith("alum")


def eh_aco_zincado(material):
    """Aço com zinco (galvanizado); o aço cobreado usa as peças do cobre."""
    nome = str(material).lower()
    return nome.startswith("aço") and "cobreado" not in nome


def nome_do_material(material):
    """Nome da NBR 5419:2026 ("Aço zincado a quente"); os projetos guardam o antigo, galvanizado a fogo."""
    return "Aço zincado a quente" if eh_aco_zincado(material) else str(material)


def secao_da_barra(nome):
    """Seção [mm²] pelo nome de ``NOMES_DAS_BARRAS`` (a menor, se não conhecido)."""
    return next((secao for secao, b in BARRAS.items() if b["nome"] == nome), min(BARRAS))


def barra(secao):
    """Barra chata comercial que atende a ``secao`` (a maior, se nenhuma atende)."""
    return next((b for s, b in sorted(BARRAS.items()) if s + 1e-9 >= float(secao)), BARRAS[max(BARRAS)])


def medidas_da_barra(secao):
    b = barra(secao)
    return b["largura"], b["espessura"]


def usa_barra_furada(fixacao, secao=70):
    """A barra furada é presa pelos próprios furos; nas outras fixações, a sem furos (se a medida existir)."""
    b = barra(secao)
    return fixacao == PARAFUSO or b["lisa"] == b["furada"]


def codigo_da_barra(secao, fixacao=PARAFUSO):
    return barra(secao)["furada" if usa_barra_furada(fixacao, secao) else "lisa"]


def comprimento_da_barra(codigo):
    return 6.0 if codigo == "776" else 3.0


def codigo_do_cabo(material, secao):
    """Código do cabo que atende à seção, ou None se a família não tem (o alumínio é em barra)."""
    familia = next((v for k, v in _CABOS.items() if str(material).lower().startswith(k)), ())
    return next((codigo for s, codigo in familia if s + 1e-9 >= float(secao)), None)


def codigo_da_presilha(material, secao, parafuso_grosso=False):
    """Presilha do condutor; ``parafuso_grosso``: furo de 8 mm, para o parafuso de 1/4" da ADERIBASE."""
    if eh_aluminio(material):
        return "740"
    if float(secao) > 50:
        return "747" if parafuso_grosso else "746"
    if parafuso_grosso or eh_aco_zincado(material):
        return "745"
    return "744"


def emendas(trechos_m, comprimento):
    """Emendas entre barras de ``comprimento`` m em cada trecho reto."""
    return sum(max(0, math.ceil(t / comprimento - 1e-9) - 1) for t in trechos_m)


def fixacao(quantidade, funcao, material, modo=PARAFUSO, secao=None, so_ferragem=False):
    """Peças de ``quantidade`` pontos de fixação do condutor.

    Na cobertura (``funcao`` "Captação"), o furo é vedado com PU. ``so_ferragem`` deixa de fora o suporte
    (presilha, isolador), quando ele já é contado como símbolo da planta.
    """
    n = int(quantidade)
    if n <= 0:
        return []
    secao = secao or (70 if eh_aluminio(material) else 35)
    furos, pecas = 0, []
    if modo == ISOLADOR:
        furos = 2 * n
        pecas = [("726", n), ("5306", furos)]
    elif modo == ISOLADOR_COLADO:
        pecas = [("726", n), ("5904", math.ceil(n / FIXACOES_POR_EPOXI))]
    elif modo == ADERIBASE:
        pecas = [("757", n), (codigo_da_presilha(material, secao, True), n),
                 ("5907", math.ceil(n / FIXACOES_POR_PU_ADESIVO))]
    else:
        furos = n
        if not eh_aluminio(material):
            pecas.append((codigo_da_presilha(material, secao), n))
        pecas += [("5333", n), ("5305", n), ("5306", n)]
    if furos and funcao == "Captação":
        pecas.append(("5905", math.ceil(furos / FUROS_POR_PU)))
    if so_ferragem:
        pecas = [p for p in pecas if p[0] not in ("726", "757", "740", "744", "745", "746", "747")]
    return pecas


def kit_da_barra(secao, modo, trechos_m, perda=0.0, curvas_planas=0, curvas_fachada=0):
    """Barras, curvas e emendas dos trechos retos [m]. Cada curva tem uma emenda em cada ponta: na barra
    furada, dois parafusos e duas porcas; na sem furos, um grampo."""
    b, codigo = barra(secao), codigo_da_barra(secao, modo)
    comprimento, metros = comprimento_da_barra(codigo), sum(trechos_m)
    furada = usa_barra_furada(modo, secao)
    pecas = [(codigo, metros * (1.0 + perda) / comprimento),
             (b["curva_plana" if furada else "curva_plana_lisa"], curvas_planas), (b["curva_fachada"], curvas_fachada)]
    juntas = emendas(trechos_m, comprimento) + 2 * (curvas_planas + curvas_fachada)
    return pecas + ([("5321", 2 * juntas), ("5313", 2 * juntas)] if furada else [("723", juntas)])


def kit_do_mastro(altura_mm):
    """(código do mastro, códigos dos estais, fixadores) do menor mastro que atende à altura."""
    return next((m[1:] for m in MASTROS if m[0] + 1e-6 >= float(altura_mm)), MASTROS[-1][1:])


def codigo_da_abracadeira(material):
    """Abraçadeira de aterramento do mastro: com o conector para o cabo; a barra chata é aparafusada nela."""
    return "808" if eh_aluminio(material) else "805"


def kit_do_captor(altura_mm, quantidade=1, material="Alumínio"):
    mastro, estais, fixadores = kit_do_mastro(altura_mm)
    pecas = [("010", 1), (mastro, 1)] + [(e, 1) for e in estais]
    pecas += [("075", 1), (codigo_da_abracadeira(material), 1), ("5346", fixadores), ("5303", fixadores), ("5308", fixadores)]
    return [(codigo, n * int(quantidade)) for codigo, n in pecas]


def kit_do_terminal(quantidade, material, secao=70, modo=PARAFUSO):
    """Terminais aéreos e a fixação de cada um no condutor da captação."""
    if not eh_aluminio(material):
        return [("5124", quantidade), ("5024", quantidade)]
    pecas = [(barra(secao)["minicaptor"], quantidade)]
    if usa_barra_furada(modo, secao):
        return pecas + [("5321", quantidade), ("5313", quantidade)]
    return pecas + [("723", quantidade)]


def codigo_da_medicao(material):
    """Conector da medição na descida: bimetálico na barra de alumínio (onde começa o cabo de cobre)."""
    if eh_aluminio(material):
        return "722"
    return "565" if eh_aco_zincado(material) else "560"


def kit_da_protecao(quantidade):
    """Eletroduto de 3 m e as duas abraçadeiras, com o parafuso e a bucha de cada uma."""
    return [("5501", quantidade), ("5510", 2 * quantidade), ("5333", 2 * quantidade), ("5306", 2 * quantidade)]


def codigo_da_conexao(material):
    """Grampo de cruzamento, tê e derivação: entre barras chatas ou multidirecional para cabos."""
    return "723" if eh_aluminio(material) else "725"


def codigo_da_haste(comprimento_mm):
    return {2400: "5814", 3000: "5820"}.get(round(float(comprimento_mm)))


def descricao(codigo):
    """'Barra chata de alumínio 7/8" x 1/8"..., Tel 771', para as chamadas dos detalhes."""
    item, medida = PRODUTOS[codigo]
    return f"{item} {medida}, {tel(codigo)}"


def itens(pecas, grupo, notas=None):
    """Linhas do quantitativo de [(código, quantidade)], somadas por código, na ordem de ``PRODUTOS``.

    Args:
        notas: {código: texto} acrescentado à especificação (depois do código).
    """
    total = {}
    for codigo, quantidade in pecas:
        total[codigo] = total.get(codigo, 0) + quantidade
    linhas = []
    for codigo, (item, medida) in PRODUTOS.items():
        quantidade = math.ceil(total.get(codigo, 0) - 1e-9)
        if quantidade > 0:
            nota = (notas or {}).get(codigo)
            linhas.append({"item": item, "especificacao": f"{medida}, {tel(codigo)}" + (f", {nota}" if nota else ""),
                           "quantidade": quantidade, "unidade": "un", "grupo": grupo})
    return linhas
