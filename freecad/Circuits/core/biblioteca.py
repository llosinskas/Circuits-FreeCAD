"""Biblioteca de componentes: nomes, categorias, pastas, busca e os exemplos paramétricos, sem FreeCAD.

Os arquivos .FCStd de ``Componentes/`` ganham um nome legível
(``Tomada_Alta_1modulo_110v`` → "Tomada alta 1 módulo 110 V") e uma categoria.
A biblioteca é organizada em **pastas iguais às categorias** da interface
(``Componentes/Eletrica/Tomadas``, ``Interruptores``, ``Iluminação``, ``Quadros e proteção``,
``Caixas``, ``Equipamentos``, ``Outros``), com subpastas livres dentro delas: a categoria
de um arquivo é a da primeira pasta dele (``categoria_da_pasta``) ou, fora delas, a das
palavras do nome (``categoria``). O diálogo mostra a árvore dessas pastas (``arvore``).
Os **exemplos** são equipamentos desenhados pela própria
bancada, sem arquivo: cada um é uma lista de primitivas em mm, com a origem no
ponto de inserção, no piso (Z = 0) ou na altura de montagem (``altura_mm``):

    ("caixa", (x, y, z) do canto, (dx, dy, dz))
    ("cilindro", (x, y, z) do centro da base, raio, altura, eixo (x, y, z))

Medidas típicas de catálogo, para representar o equipamento na planta e no 3D.
"""
import re
import unicodedata

EXEMPLO = "exemplo:"  # prefixo do caminho de um exemplo na biblioteca

CATEGORIAS = ["Tomadas", "Interruptores", "Iluminação", "Quadros e proteção", "Caixas", "Equipamentos", "Outros"]
# palavras no nome do arquivo -> categoria (a primeira que aparecer)
_PALAVRAS = [
    (("interruptor",), "Interruptores"),
    (("tomada",), "Tomadas"),
    (("lampada", "lâmpada", "iluminacao", "iluminação", "luminaria", "luminária", "spot", "bocal", "plafon"),
     "Iluminação"),
    (("disjuntor", "quadro", "distribuicao", "distribuição", "dr", "dps"), "Quadros e proteção"),
    (("caixa",), "Caixas"),
    (("motor", "bomba", "gerador", "chuveiro", "ar_condicionado", "ar-condicionado", "split", "transformador"),
     "Equipamentos"),
]
_TROCAS = [
    (r"(\d+)\s*modulos?", r"\1 módulo"), (r"(\d+)\s*botoes", r"\1 botões"), (r"(\d+)\s*v\b", r"\1 V"),
    (r"\biluminacao\b", "iluminação"), (r"\bdistribuicao\b", "distribuição"), (r"\blampada\b", "lâmpada"),
    (r"\bbifasio\b", "bifásico"), (r"\bmonofasio\b", "monofásico"), (r"\btrifasio\b", "trifásico"),
    (r"\bconj\b", "conjunto"), (r"\bpassagem\b", "passagem"),
]


def nome_amigavel(arquivo):
    """'Tomada_Alta_1modulo_110v_com_simbologia.FCStd' → 'Tomada alta 1 módulo 110 V com simbologia'."""
    texto = re.sub(r"\.fcstd$", "", str(arquivo), flags=re.IGNORECASE)
    texto = texto.replace("_", " ").replace("-", " ")
    texto = re.sub(r"\s+", " ", texto).strip().lower()
    for padrao, troca in _TROCAS:
        texto = re.sub(padrao, troca, texto)
    return texto[:1].upper() + texto[1:]


def categoria(nome):
    """Categoria pelo nome do arquivo ou do exemplo; 'Outros' se nenhuma palavra bater."""
    texto = str(nome).lower()
    palavras = set(re.split(r"[^a-zà-ú0-9]+", texto))
    for chaves, nome_categoria in _PALAVRAS:
        if any((c in palavras) if len(c) <= 3 else (c in texto) for c in chaves):
            return nome_categoria
    return "Outros"


def _normal(texto):
    """Sem acento, minúsculo e sem espaços nas pontas: 'Iluminação ' → 'iluminacao'."""
    sem = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return sem.strip().lower()


def categoria_da_pasta(pasta):
    """Categoria pela primeira pasta do caminho relativo ('Tomadas/Altas' → 'Tomadas'), ou None."""
    partes = [p for p in re.split(r"[\\/]+", str(pasta or "")) if p and p != "."]
    if not partes:
        return None
    primeira = _normal(partes[0])
    return next((c for c in CATEGORIAS if _normal(c) == primeira), None)


def pasta_relativa(pasta):
    """Caminho relativo com '/' ('' na raiz da biblioteca)."""
    partes = [p for p in re.split(r"[\\/]+", str(pasta or "")) if p and p != "."]
    return "/".join(partes)


def pasta_de_destino(nome_arquivo):
    """Pasta onde um arquivo novo deve ficar: a da categoria pelo nome."""
    return categoria(nome_arquivo)


def _na_pasta(item, pasta):
    atual = item.get("pasta", "")
    return atual == pasta or atual.startswith(pasta + "/")


def arvore(itens):
    """Pastas da biblioteca para a árvore do diálogo: [(caminho, nível, quantidade)], na ordem das
    categorias e depois alfabética; cada pasta conta também o que está nas subpastas."""
    contagem = {}
    for item in itens:
        partes = [p for p in item.get("pasta", "").split("/") if p]
        for i in range(1, len(partes) + 1):
            caminho = "/".join(partes[:i])
            contagem[caminho] = contagem.get(caminho, 0) + 1

    def chave(caminho):
        partes = caminho.split("/")
        ordem = CATEGORIAS.index(partes[0]) if partes[0] in CATEGORIAS else len(CATEGORIAS)
        return [ordem] + [_normal(p) for p in partes]

    return [(c, c.count("/"), contagem[c]) for c in sorted(contagem, key=chave)]


def filtrar(itens, texto="", categoria_escolhida=None, origem=None, recentes=None, pasta=None):
    """Itens ({'nome', 'categoria', ...}) filtrados por texto, categoria, pasta (com as subpastas),
    origem e recentes."""
    palavras = [p for p in str(texto).lower().split() if p]
    recentes_lista = list(recentes or [])
    recentes_pos = {c: idx for idx, c in enumerate(recentes_lista)}
    resultado = []
    for item in itens:
        if categoria_escolhida and item["categoria"] != categoria_escolhida:
            continue
        if pasta and not _na_pasta(item, pasta):
            continue
        if origem == "exemplos" and not item.get("exemplo"):
            continue
        if origem == "arquivos" and item.get("exemplo"):
            continue
        if origem == "recentes" and item.get("caminho") not in recentes_pos:
            continue
        nome = f"{item['nome']} {item.get('descricao', '')}".lower()
        if all(p in nome for p in palavras):
            resultado.append(item)
    if origem == "recentes":
        resultado.sort(key=lambda it: recentes_pos.get(it.get("caminho"), len(recentes_pos)))
    return resultado


# --- exemplos paramétricos -------------------------------------------------------

def _caixa(largura, profundidade, altura, z=0.0, cx=0.0, cy=0.0):
    """Caixa centrada em (cx, cy) em planta, com a base em z."""
    return ("caixa", (cx - largura / 2.0, cy - profundidade / 2.0, z), (largura, profundidade, altura))


def _cilindro(raio, altura, z=0.0, cx=0.0, cy=0.0, eixo=(0.0, 0.0, 1.0)):
    return ("cilindro", (cx, cy, z), raio, altura, eixo)


EXEMPLOS = {
    "quadro_embutir_24": {
        "nome": "Quadro de distribuição de embutir 24 módulos", "categoria": "Quadros e proteção",
        "descricao": "Caixa de embutir para 24 disjuntores DIN, 360 × 90 × 420 mm.", "altura_mm": 1500.0,
        "cor": (0.85, 0.85, 0.85), "primitivas": [_caixa(360, 90, 420), _caixa(330, 10, 390, z=15, cy=-50)],
    },
    "quadro_sobrepor_48": {
        "nome": "Quadro de sobrepor 48 módulos", "categoria": "Quadros e proteção",
        "descricao": "Quadro metálico de sobrepor, 500 × 160 × 700 mm.", "altura_mm": 1300.0,
        "cor": (0.75, 0.78, 0.8), "primitivas": [_caixa(500, 160, 700), _caixa(470, 15, 670, z=15, cy=-87)],
    },
    "caixa_4x2": {
        "nome": "Caixa 4×2 de embutir", "categoria": "Caixas",
        "descricao": "Caixa de luz 4×2 (101 × 50 × 50 mm) para tomada ou interruptor.", "altura_mm": 300.0,
        "cor": (1.0, 0.75, 0.2), "primitivas": [_caixa(50, 50, 101)],
    },
    "caixa_4x4": {
        "nome": "Caixa 4×4 de embutir", "categoria": "Caixas",
        "descricao": "Caixa 4×4 (101 × 101 × 50 mm).", "altura_mm": 300.0,
        "cor": (1.0, 0.75, 0.2), "primitivas": [_caixa(50, 101, 101)],
    },
    "caixa_octogonal": {
        "nome": "Caixa octogonal de laje 4×4", "categoria": "Caixas",
        "descricao": "Caixa de teto para ponto de luz, 101 mm e 50 mm de altura.", "altura_mm": 2750.0,
        "cor": (1.0, 0.75, 0.2), "primitivas": [_cilindro(50.5, 50)],
    },
    "plafon_led": {
        "nome": "Luminária plafon LED redonda", "categoria": "Iluminação",
        "descricao": "Plafon de sobrepor Ø300 mm, 24 W.", "altura_mm": 2750.0, "potencia_va": 24.0,
        "cor": (0.97, 0.97, 0.92), "primitivas": [_cilindro(150, 40, z=-40)],
    },
    "luminaria_tubular": {
        "nome": "Luminária tubular LED 2 × 18 W", "categoria": "Iluminação",
        "descricao": "Calha de sobrepor 1240 × 150 × 60 mm.", "altura_mm": 2750.0, "potencia_va": 36.0,
        "cor": (0.95, 0.95, 0.95), "primitivas": [_caixa(1240, 150, 60, z=-60)],
    },
    "arandela": {
        "nome": "Arandela de parede", "categoria": "Iluminação",
        "descricao": "Arandela 250 × 100 × 150 mm.", "altura_mm": 2000.0, "potencia_va": 15.0,
        "cor": (0.9, 0.85, 0.7), "primitivas": [_caixa(250, 100, 150, cy=50)],
    },
    "ar_split_12000": {
        "nome": "Ar-condicionado split 12.000 BTU (evaporadora)", "categoria": "Equipamentos",
        "descricao": "Evaporadora de parede 800 × 200 × 280 mm, cerca de 1.100 W.", "altura_mm": 2100.0,
        "potencia_va": 1250.0, "cor": (0.96, 0.96, 0.96), "primitivas": [_caixa(800, 200, 280, cy=100)],
    },
    "chuveiro": {
        "nome": "Chuveiro elétrico 5.500 W", "categoria": "Equipamentos",
        "descricao": "Chuveiro Ø160 mm com cano de 300 mm a 2,20 m do piso.", "altura_mm": 2200.0,
        "potencia_va": 5500.0, "cor": (0.95, 0.95, 0.98),
        "primitivas": [_cilindro(12, 300, eixo=(0.0, 1.0, 0.0)), _cilindro(80, 60, z=-60, cy=300)],
    },
    "motor_3cv": {
        "nome": "Motor de indução trifásico 3 cv", "categoria": "Equipamentos",
        "descricao": "Carcaça 90L: Ø180 × 300 mm sobre base de 220 × 250 mm, cerca de 2,6 kVA.",
        "altura_mm": 0.0, "potencia_va": 2600.0, "cor": (0.2, 0.35, 0.6),
        "primitivas": [_caixa(220, 250, 20), _cilindro(90, 300, z=110, cx=-150, eixo=(1.0, 0.0, 0.0)),
                       _cilindro(14, 60, z=110, cx=150, eixo=(1.0, 0.0, 0.0)), _caixa(110, 110, 80, z=200)],
    },
    "bomba_recalque": {
        "nome": "Conjunto motobomba de recalque 1 cv", "categoria": "Equipamentos",
        "descricao": "Motobomba centrífuga 400 × 200 × 250 mm, cerca de 1 kVA.", "altura_mm": 0.0,
        "potencia_va": 1000.0, "cor": (0.1, 0.45, 0.25),
        "primitivas": [_caixa(400, 200, 20), _cilindro(80, 220, z=100, cx=-160, eixo=(1.0, 0.0, 0.0)),
                       _cilindro(100, 60, z=100, cx=60, eixo=(1.0, 0.0, 0.0))],
    },
    "gerador_diesel": {
        "nome": "Grupo gerador diesel carenado 180 kVA", "categoria": "Equipamentos",
        "descricao": "Gerador com carenagem 3200 × 1100 × 1800 mm sobre base.", "altura_mm": 0.0,
        "cor": (0.85, 0.65, 0.1),
        "primitivas": [_caixa(3200, 1100, 150), _caixa(3100, 1050, 1650, z=150),
                       _cilindro(60, 300, z=1800, cx=1200)],
    },
    "transformador": {
        "nome": "Transformador a seco 225 kVA", "categoria": "Equipamentos",
        "descricao": "Transformador 1400 × 800 × 1600 mm com três bobinas.", "altura_mm": 0.0,
        "cor": (0.55, 0.55, 0.6),
        "primitivas": [_caixa(1400, 800, 200)]
        + [_cilindro(180, 1100, z=250, cx=x) for x in (-450, 0, 450)] + [_caixa(1400, 300, 150, z=1400)],
    },
}


def caminho_do_exemplo(chave):
    return f"{EXEMPLO}{chave}"


def chave_do_exemplo(caminho):
    """Chave do exemplo pelo caminho ``exemplo:<chave>``, ou None se é um arquivo."""
    texto = str(caminho)
    return texto[len(EXEMPLO):] if texto.startswith(EXEMPLO) and texto[len(EXEMPLO):] in EXEMPLOS else None


def itens_dos_exemplos():
    """Itens da biblioteca para os exemplos, no formato de ``filtrar`` (na pasta da categoria deles)."""
    return [{"nome": dados["nome"], "categoria": dados["categoria"], "descricao": dados["descricao"],
             "caminho": caminho_do_exemplo(chave), "exemplo": True, "pasta": dados["categoria"]}
            for chave, dados in EXEMPLOS.items()]


def item_do_arquivo(caminho, nome_arquivo, pasta=""):
    """Item da biblioteca para um arquivo .FCStd; ``pasta`` é a pasta dele relativa à biblioteca."""
    pasta = pasta_relativa(pasta)
    return {"nome": nome_amigavel(nome_arquivo), "categoria": categoria_da_pasta(pasta) or categoria(nome_arquivo),
            "descricao": nome_arquivo, "caminho": caminho, "exemplo": False, "pasta": pasta}


# --- corpo 3D dos arquivos sem forma ---------------------------------------------------
# Vários .FCStd da biblioteca foram salvos com o componente vazio: só o símbolo 2D aparece. A bancada
# desenha o corpo que falta, em medidas usuais, com a origem no ponto da parede (o ambiente em -y) ou do teto.

PLACA_MM = (75.0, 8.0, 118.0)  # espelho 4x2: largura, espessura, altura
CAIXA_4X2_MM = (50.0, 50.0, 101.0)
QUADRO_EMBUTIR_MM = (360.0, 90.0, 420.0)


def _tomada(cz):
    """Tomada 2P+T redonda, com os três furos, centrada na altura ``cz`` do espelho."""
    y = -PLACA_MM[1]
    furos = [_cilindro(2.4, 4, z=cz + dz, cx=x, cy=y, eixo=(0.0, -1.0, 0.0)) for x, dz in ((-9.5, 0), (0, -3), (9.5, 0))]
    return [_cilindro(17, 3, z=cz, cy=y, eixo=(0.0, -1.0, 0.0))] + furos


def _teclas(n, cz=0.0, altura=45.0):
    """``n`` teclas de interruptor lado a lado no espelho."""
    largura = 48.0 / n
    return [_caixa(largura - 2, 5, altura, z=cz - altura / 2, cx=-24 + largura * (i + 0.5), cy=-PLACA_MM[1] - 2.5)
            for i in range(n)]


def corpo_que_falta(nome_arquivo):
    """Corpo 3D de um arquivo da biblioteca salvo sem forma: {'nome', 'primitivas', 'cor', 'apoio'} ou None.

    ``apoio``: "parede" (origem na face da parede) ou "teto" (origem na face de baixo da laje).
    """
    texto = _normal(nome_arquivo)
    achado = re.search(r"(\d+)\s*_?(?:botoes|botao|modulos?)", texto)
    n = max(1, min(3, int(achado.group(1)))) if achado else 1
    if "distribuicao" in texto or "quadro" in texto:
        largura, fundo, altura = QUADRO_EMBUTIR_MM
        return {"nome": "Quadro de embutir", "apoio": "parede", "cor": (0.88, 0.88, 0.88), "primitivas": [
            _caixa(largura, fundo, altura, cy=fundo / 2), _caixa(largura + 30, 6, altura + 30, z=-15, cy=-3),
            _caixa(largura - 40, 8, altura - 40, z=20, cy=-10), _caixa(12, 10, 40, z=altura / 2 - 20, cx=140, cy=-19)]}
    if "caixa" in texto and "laje" in texto or "spot" in texto:
        return {"nome": "Caixa de passagem de laje", "apoio": "teto", "cor": (1.0, 0.75, 0.2),
                "primitivas": [_cilindro(50.5, 80), _cilindro(57, 4, z=-4)]}
    fundo = [_caixa(*CAIXA_4X2_MM, z=-CAIXA_4X2_MM[2] / 2, cy=CAIXA_4X2_MM[1] / 2),
             _caixa(*PLACA_MM, z=-PLACA_MM[2] / 2, cy=-PLACA_MM[1] / 2)]
    if "interruptor" in texto and "tomada" in texto:
        nome, frente = "Interruptor e tomada", _teclas(1, 24, 32) + _tomada(-22)
    elif "interruptor" in texto:
        nome, frente = f"Interruptor de {n} tecla{'s' if n > 1 else ''}", _teclas(n)
    elif "rede" in texto or "antena" in texto:
        nome = "Tomada de rede e antena"
        frente = [_caixa(16, 4, 14, z=8, cy=-PLACA_MM[1] - 2),
                  _cilindro(5, 8, z=-18, cy=-PLACA_MM[1], eixo=(0.0, -1.0, 0.0))]
    elif "tomada" in texto:
        nome = "Tomada" if n == 1 else f"Tomada de {n} módulos"
        frente = [p for i in range(n) for p in _tomada(36.0 * ((n - 1) / 2 - i))]
    else:
        return None
    return {"nome": nome, "apoio": "parede", "cor": (0.96, 0.96, 0.94), "primitivas": fundo + frente}


def ponto_do_corpo(apoio, posicao, caixas):
    """Onde o corpo entra: na altura do componente vazio e na ponta da linha do símbolo (a parede, no lado +y).

    Args:
        posicao: (x, y, z) do componente vazio no arquivo.
        caixas: envolventes (x0, y0, z0, x1, y1, z1) do que aparece junto dele (o símbolo; no teto, o bocal).
    """
    if not caixas:
        return tuple(posicao)
    x = (min(c[0] for c in caixas) + max(c[3] for c in caixas)) / 2
    if apoio == "teto":
        return x, (min(c[1] for c in caixas) + max(c[4] for c in caixas)) / 2, max(c[5] for c in caixas)
    return x, max(c[4] for c in caixas), posicao[2]


# --- miniaturas escuras ------------------------------------------------------------

LUMINOSIDADE_ESCURA = 120  # fundo abaixo disto (0 a 255) é escuro: clareia
TOLERANCIA_FUNDO = 26  # distância de cor até o fundo da linha para virar branco


def _luz(r, g, b):
    return 0.299 * r + 0.587 * g + 0.114 * b


def fundo_escuro(rgba, largura, altura):
    """O fundo da miniatura (a cor das bordas esquerda e direita) é escuro?"""
    if largura < 2 or altura < 2:
        return False
    total, n = 0.0, 0
    for y in range(0, altura, max(1, altura // 32)):
        for x in (0, largura - 1):
            i = 4 * (y * largura + x)
            total += _luz(rgba[i], rgba[i + 1], rgba[i + 2])
            n += 1
    return total / n < LUMINOSIDADE_ESCURA


def clarear_fundo(rgba, largura, altura, cor=(255, 255, 255)):
    """Troca o fundo escuro (liso ou em degradê vertical, como o da vista do FreeCAD) pela ``cor``.

    O fundo de cada linha é a média das cores das pontas dela; o pixel a menos de
    ``TOLERANCIA_FUNDO`` dessa cor vira ``cor``. Sem fundo escuro, devolve a imagem como veio.

    Args:
        rgba: bytes RGBA, linha a linha. largura, altura: em pixels.
    Returns:
        bytearray RGBA.
    """
    saida = bytearray(rgba)
    if not fundo_escuro(saida, largura, altura):
        return saida
    limite = TOLERANCIA_FUNDO * TOLERANCIA_FUNDO
    for y in range(altura):
        a, b = 4 * y * largura, 4 * (y * largura + largura - 1)
        fr, fg, fb = ((saida[a] + saida[b]) / 2.0, (saida[a + 1] + saida[b + 1]) / 2.0,
                      (saida[a + 2] + saida[b + 2]) / 2.0)
        for x in range(largura):
            i = a + 4 * x
            dr, dg, db = saida[i] - fr, saida[i + 1] - fg, saida[i + 2] - fb
            if dr * dr + dg * dg + db * db <= limite:
                saida[i], saida[i + 1], saida[i + 2], saida[i + 3] = cor[0], cor[1], cor[2], 255
    return saida


def dimensoes_do_exemplo(chave):
    """Dimensões aproximadas (largura, profundidade, altura) [mm] das primitivas do exemplo."""
    dados = EXEMPLOS.get(chave)
    if not dados or not dados.get("primitivas"):
        return (0.0, 0.0, 0.0)
    xs, ys, zs = [], [], []
    for primitiva in dados["primitivas"]:
        if primitiva[0] == "caixa":
            (x, y, z), (dx, dy, dz) = primitiva[1], primitiva[2]
            xs.extend((x, x + dx))
            ys.extend((y, y + dy))
            zs.extend((z, z + dz))
        elif primitiva[0] == "cilindro":
            (cx, cy, cz), raio, comp, eixo = primitiva[1], primitiva[2], primitiva[3], primitiva[4]
            ex, ey, ez = (abs(v) for v in eixo)
            if ex >= ey and ex >= ez:
                sinal = 1.0 if eixo[0] >= 0 else -1.0
                xs.extend((cx, cx + sinal * comp))
                ys.extend((cy - raio, cy + raio))
                zs.extend((cz - raio, cz + raio))
            elif ey >= ex and ey >= ez:
                sinal = 1.0 if eixo[1] >= 0 else -1.0
                xs.extend((cx - raio, cx + raio))
                ys.extend((cy, cy + sinal * comp))
                zs.extend((cz - raio, cz + raio))
            else:
                sinal = 1.0 if eixo[2] >= 0 else -1.0
                xs.extend((cx - raio, cx + raio))
                ys.extend((cy - raio, cy + raio))
                zs.extend((cz, cz + sinal * comp))
    if not xs:
        return (0.0, 0.0, 0.0)
    return (round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1))
