"""Leitura de desenhos DXF (texto), sem FreeCAD: linhas, arcos, círculos e textos de cada camada, em planta.

Os blocos, as cotas e as tabelas saem abertos, na posição em que aparecem. As hachuras e os sólidos 3D não são lidos
(vão para a contagem dos ignorados), e a cota Z é descartada. Uma forma é um destes:

- ``("linha", [(x, y), ...])``: a fechada repete o primeiro ponto no fim;
- ``("arco", [começo, meio, fim])``;
- ``("circulo", (x, y), raio)``.
"""
import colorsys
import math
import re
import textwrap

UNIDADES = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "polegada": 25.4, "pé": 304.8}  # em mm
_INSUNITS = {1: "polegada", 2: "pé", 4: "mm", 5: "cm", 6: "m"}
LONGE_MM = 1.0e6  # daqui em diante a vista 3D, em precisão simples, começa a tremer
TAMANHO_PLAUSIVEL_M = (3.0, 2000.0)  # maior lado de uma planta, para conferir a unidade
PASSO_CURVA = math.radians(5.0)
TRECHOS_POR_REGIAO = 1500
TRECHOS_DO_CIRCULO = 24  # em quantas linhas a vista desenha um círculo, mais ou menos
_IDENTIDADE = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
_PROFUNDIDADE = 12  # blocos dentro de blocos
_SEM_AVISO = {"ATTDEF", "VIEWPORT", "POINT", "SEQEND", "VERTEX", "ATTRIB", "XLINE", "RAY", "ENDBLK"}


# --- Texto do arquivo -----------------------------------------------------------------------------
def _decodificar(dados):
    if dados.startswith(b"AutoCAD Binary DXF"):
        raise ValueError("O arquivo é um DXF binário. Salve de novo como DXF em texto (ASCII).")
    cabeca = dados[:20000].decode("latin-1")
    versao = re.search(r"\$ACADVER\s+1\s+AC(\d+)", cabeca)
    pagina = re.search(r"\$DWGCODEPAGE\s+3\s+ANSI_(\d+)", cabeca, re.I)
    if versao and int(versao.group(1)) < 1021:  # até o 2004, a página de código do Windows
        try:
            return dados.decode(f"cp{pagina.group(1) if pagina else 1252}", errors="replace")
        except LookupError:
            return dados.decode("cp1252", errors="replace")
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", errors="replace")


def _registros(texto):
    """[(tipo, [(código, valor)])]: cada código 0 começa um registro."""
    linhas = texto.replace("\r\n", "\n").split("\n")
    registros, atual, k = [], None, 0
    while k + 1 < len(linhas):
        try:
            codigo = int(linhas[k])
        except ValueError:  # linha solta (um texto partido pelo conversor): pula só ela
            k += 1
            continue
        valor = linhas[k + 1]
        k += 2
        if codigo == 0:
            atual = []
            registros.append((valor.strip().upper(), atual))
        elif atual is not None:
            atual.append((codigo, valor))
    if not any(tipo == "SECTION" for tipo, _ in registros):
        raise ValueError("O arquivo não é um DXF.")
    return registros


def _numero(valor):
    try:
        return float(valor)
    except ValueError:
        return 0.0


class _Dados(dict):
    """Primeiro valor de cada código, mais a lista completa em ``itens``."""

    def __init__(self, itens):
        super().__init__()
        self.itens = itens
        for codigo, valor in itens:
            self.setdefault(codigo, valor)

    def n(self, codigo, padrao=0.0):
        return _numero(self[codigo]) if codigo in self else padrao

    def i(self, codigo, padrao=0):
        return int(self.n(codigo, padrao))

    def ponto(self, codigo):
        return self.n(codigo), self.n(codigo + 10)

    def pontos(self, codigo):
        xs = [_numero(v) for c, v in self.itens if c == codigo]
        return list(zip(xs, [_numero(v) for c, v in self.itens if c == codigo + 10]))


# --- Cores ----------------------------------------------------------------------------------------
def cor_aci(numero):
    """Cor (0 a 1) do número de cor do CAD; o 7 (branco ou preto) sai preto, para o fundo claro."""
    fixas = {1: (1, 0, 0), 2: (1, 1, 0), 3: (0, 1, 0), 4: (0, 1, 1), 5: (0, 0, 1), 6: (1, 0, 1), 7: (0, 0, 0),
             8: (.5, .5, .5), 9: (.75, .75, .75)}
    if numero in fixas:
        return tuple(float(c) for c in fixas[numero])
    if 250 <= numero <= 255:
        return ((0.2, 0.36, 0.52, 0.68, 0.84, 0.0)[numero - 250],) * 3
    if not 10 <= numero < 250:
        return 0.0, 0.0, 0.0
    valor = (1.0, 0.74, 0.5, 0.4, 0.3)[numero % 10 // 2]
    return colorsys.hsv_to_rgb((numero // 10 - 1) / 24.0, 0.5 if numero % 2 else 1.0, valor)


def _cor(d):
    if 420 in d:
        cor = d.i(420)
        rgb = tuple((cor >> desvio & 255) / 255.0 for desvio in (16, 8, 0))
        return (0.0, 0.0, 0.0) if min(rgb) > 0.95 else rgb
    return cor_aci(abs(d.i(62, 7)))


# --- Transformações (a, b, c, d, e, f): x' = a·x + c·y + e, y' = b·x + d·y + f ----------------------
def _vezes(m, n):
    return (m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3],
            m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5])


def _aplicar(m, p):
    return m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]


def _escala(m):
    """Fator da transformação, ou None se ela deforma (um círculo deixa de ser círculo)."""
    s, t = math.hypot(m[0], m[1]), math.hypot(m[2], m[3])
    if abs(s - t) > 1e-6 * max(s, t) or abs(m[0] * m[2] + m[1] * m[3]) > 1e-6 * s * t:
        return None
    return s


def _da_normal(m, d):
    """Entidade desenhada "por baixo" (normal para −z): o X dela é espelhado."""
    return _vezes(m, (-1.0, 0.0, 0.0, 1.0, 0.0, 0.0)) if d.n(230, 1.0) < 0 else m


# --- Curvas ---------------------------------------------------------------------------------------
def _amostras(a0, a1):
    n = max(2, math.ceil(abs(a1 - a0) / PASSO_CURVA))
    return [a0 + (a1 - a0) * k / n for k in range(n + 1)]


def _arco(m, centro, raio, a0, a1):
    def ponto(a):
        return _aplicar(m, (centro[0] + raio * math.cos(a), centro[1] + raio * math.sin(a)))

    if _escala(m) is None:
        return "linha", [ponto(a) for a in _amostras(a0, a1)]
    return "arco", [ponto(a0), ponto((a0 + a1) / 2.0), ponto(a1)]


def _polilinha(m, vertices, fechada):
    """Formas da polilinha; ``vertices`` = [(x, y, curvatura até o próximo)]."""
    if fechada and vertices:
        vertices = vertices + [vertices[0]]
    formas, reta = [], []
    for (x0, y0, curva), (x1, y1, _) in zip(vertices, vertices[1:]):
        if abs(curva) < 1e-9 or (x0 == x1 and y0 == y1):
            reta = reta or [_aplicar(m, (x0, y0))]
            reta.append(_aplicar(m, (x1, y1)))
            continue
        if reta:
            formas.append(("linha", reta))
            reta = []
        # centro na mediatriz da corda; a curvatura é a tangente de um quarto do ângulo
        k = (1.0 / curva - curva) / 4.0
        cx, cy = (x0 + x1) / 2.0 - k * (y1 - y0), (y0 + y1) / 2.0 + k * (x1 - x0)
        a0 = math.atan2(y0 - cy, x0 - cx)
        formas.append(_arco(m, (cx, cy), math.hypot(x0 - cx, y0 - cy), a0, a0 + 4.0 * math.atan(curva)))
    if reta:
        formas.append(("linha", reta))
    return formas


def _spline(d):
    controle, nos, grau = d.pontos(10), [_numero(v) for c, v in d.itens if c == 40], d.i(71, 3)
    if len(controle) < 2 or grau < 1 or len(nos) != len(controle) + grau + 1:
        return d.pontos(11) or controle
    pesos = [_numero(v) for c, v in d.itens if c == 41]
    if len(pesos) != len(controle):
        pesos = [1.0] * len(controle)
    homogeneos = [(x * w, y * w, w) for (x, y), w in zip(controle, pesos)]
    pontos = []
    for k in range(grau, len(controle)):
        if nos[k + 1] <= nos[k]:
            continue
        for passo in range(0 if not pontos else 1, 9):
            t = nos[k] + (nos[k + 1] - nos[k]) * passo / 8.0
            v = [homogeneos[j + k - grau] for j in range(grau + 1)]
            for r in range(1, grau + 1):
                for j in range(grau, r - 1, -1):
                    antes = nos[j + k - grau]
                    parte = (t - antes) / ((nos[j + 1 + k - r] - antes) or 1.0)
                    v[j] = tuple(a * (1.0 - parte) + b * parte for a, b in zip(v[j - 1], v[j]))
            x, y, w = v[grau]
            pontos.append((x / w, y / w))
    return pontos


def _elipse(d):
    (cx, cy), (mx, my), razao = d.ponto(10), d.ponto(11), d.n(40, 1.0)
    a0, a1 = d.n(41), d.n(42, math.tau)
    if a1 <= a0:
        a1 += math.tau
    lado = -razao if d.n(230, 1.0) < 0 else razao
    return [(cx + mx * math.cos(a) - my * lado * math.sin(a), cy + my * math.cos(a) + mx * lado * math.sin(a))
            for a in _amostras(a0, a1)]


def _linha_dupla(d):
    """MLINE: uma linha por elemento; em cada vértice, a distância dele ao longo da esquadria."""
    linhas, vertice, esquadria, elemento, esperando = {}, [0.0, 0.0], [0.0, 0.0], -1, False
    for codigo, valor in d.itens:
        if codigo == 11:
            vertice[0], elemento = _numero(valor), -1
        elif codigo == 21:
            vertice[1] = _numero(valor)
        elif codigo in (13, 23):
            esquadria[codigo == 23] = _numero(valor)
        elif codigo == 74:
            elemento, esperando = elemento + 1, True
        elif codigo == 41 and esperando:
            passo, esperando = _numero(valor), False
            linhas.setdefault(elemento, []).append((vertice[0] + esquadria[0] * passo,
                                                    vertice[1] + esquadria[1] * passo))
    fechada = d.i(71) & 2
    return [pontos + pontos[:1] if fechada else pontos for pontos in linhas.values()]


# --- Textos ---------------------------------------------------------------------------------------
def _simbolos(texto):
    texto = re.sub(r"\\U\+([0-9A-Fa-f]{4})", lambda c: chr(int(c.group(1), 16)), texto)
    for codigo, letra in (("c", "Ø"), ("d", "°"), ("p", "±"), ("u", ""), ("o", ""), ("k", "")):
        texto = re.sub("%%" + codigo, letra, texto, flags=re.I)
    return re.sub(r"%%(\d{3})", lambda c: chr(int(c.group(1))), texto).replace("%%%", "%")


def _sem_formatacao(texto):
    """Linhas do MTEXT, sem os códigos de fonte, altura, cor, fração e parágrafo."""
    texto = _simbolos(texto)
    for codigo, guardado in ((r"\\", "\x01"), (r"\{", "\x02"), (r"\}", "\x03")):
        texto = texto.replace(codigo, guardado)
    texto = re.sub(r"\\S([^;]*?)[\^/#]([^;]*);", lambda c: "/".join(p.strip() for p in c.groups() if p.strip()), texto)
    texto = re.sub(r"\\[ACcFfHQTWp][^;]*;", "", texto)
    texto = re.sub(r"\\[LlOoKk]", "", texto.replace("\\P", "\n").replace("\\N", "\n").replace("\\~", " "))
    texto = texto.replace("^J", "\n").replace("^I", " ").replace("{", "").replace("}", "")
    return texto.replace("\x01", "\\").replace("\x02", "{").replace("\x03", "}").split("\n")


def _montar_texto(m, camada, linhas, ponto, altura, angulo, alinhamento, abaixo, passo):
    """``abaixo``: do ponto até a base da primeira linha."""
    linhas = [linha.rstrip() for linha in linhas]
    if not any(linhas) or altura <= 0:
        return None
    a = math.radians(angulo)
    x, y = _aplicar(m, (ponto[0] + abaixo * math.sin(a), ponto[1] - abaixo * math.cos(a)))
    dx, dy = m[0] * math.cos(a) + m[2] * math.sin(a), m[1] * math.cos(a) + m[3] * math.sin(a)
    fator = math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))
    return {"camada": camada, "linhas": linhas, "x": x, "y": y, "altura": altura * fator,
            "angulo": math.degrees(math.atan2(dy, dx)), "alinhamento": alinhamento, "passo": passo * fator}


def _texto(m, camada, d):
    horizontal, vertical, altura = d.i(72), d.i(73), d.n(40, 1.0)
    ponto = d.ponto(11) if (horizontal or vertical) and horizontal not in (3, 5) and 11 in d else d.ponto(10)
    abaixo = altura / 2.0 if horizontal == 4 or vertical == 2 else altura if vertical == 3 else 0.0
    return _montar_texto(_da_normal(m, d), camada, [_simbolos(d.get(1, ""))], ponto, altura, d.n(50),
                         {1: "Center", 4: "Center", 2: "Right"}.get(horizontal, "Left"), abaixo, altura * 5.0 / 3.0)


def _mtext(m, camada, d):
    altura, preso, largura = d.n(40, 1.0), d.i(71, 1) or 1, d.n(41)
    linhas = _sem_formatacao("".join(v for c, v in d.itens if c == 3) + d.get(1, ""))
    if largura > altura > 0:  # a quebra automática do CAD, pela largura média das letras
        cabem = max(int(largura / (0.75 * altura)), 1)
        linhas = [parte for linha in linhas for parte in textwrap.wrap(linha, cabem, break_long_words=False) or [""]]
    passo = altura * 5.0 / 3.0 * d.n(44, 1.0)
    total = altura + passo * (len(linhas) - 1)
    abaixo = altura - (0.0, total / 2.0, total)[(preso - 1) // 3 % 3]
    angulo = math.degrees(math.atan2(d.n(21), d.n(11))) if 11 in d else d.n(50)
    return _montar_texto(m, camada, linhas, d.ponto(10), altura, angulo, ("Left", "Center", "Right")[(preso - 1) % 3],
                         abaixo, passo)


# --- Leitura --------------------------------------------------------------------------------------
class _Leitor:
    def __init__(self, blocos, camadas):
        self.blocos, self.formas, self.textos, self.ignorados = blocos, {}, [], {}
        self.nomes = {nome.upper(): nome for nome in camadas}  # a grafia da tabela de camadas

    def por(self, camada, *formas):
        self.formas.setdefault(camada, []).extend(formas)

    def escrever(self, texto):
        if texto is not None:
            self.textos.append(texto)

    def ler(self, entidades, m=_IDENTIDADE, camada_do_bloco=None, nivel=0):
        k = 0
        while k < len(entidades):
            tipo, itens = entidades[k]
            k += 1
            seguintes = []
            if tipo in ("POLYLINE", "INSERT"):
                filho = "VERTEX" if tipo == "POLYLINE" else "ATTRIB"
                while k < len(entidades) and entidades[k][0] == filho:
                    seguintes.append(_Dados(entidades[k][1]))
                    k += 1
            d = _Dados(itens)
            if d.i(67) == 1 or d.i(60) == 1:
                continue
            self.entidade(tipo, d, seguintes, m, self.camada(d, camada_do_bloco), nivel)

    def camada(self, d, do_bloco):
        nome = d.get(8, "0").strip()
        return do_bloco if nome == "0" and do_bloco is not None else self.nomes.setdefault(nome.upper(), nome)

    def entidade(self, tipo, d, seguintes, m, camada, nivel):
        if tipo == "LINE":
            self.por(camada, ("linha", [_aplicar(m, d.ponto(10)), _aplicar(m, d.ponto(11))]))
        elif tipo == "LWPOLYLINE":
            vertices = []
            for codigo, valor in d.itens:
                if codigo == 10:
                    vertices.append([_numero(valor), 0.0, 0.0])
                elif codigo in (20, 42) and vertices:
                    vertices[-1][1 if codigo == 20 else 2] = _numero(valor)
            self.por(camada, *_polilinha(_da_normal(m, d), vertices, d.i(70) & 1))
        elif tipo == "POLYLINE" and not d.i(70) & 80:  # as malhas (16 e 64) ficam de fora
            vertices = [(*v.ponto(10), v.n(42)) for v in seguintes if not v.i(70) & 16]
            self.por(camada, *_polilinha(_da_normal(m, d), vertices, d.i(70) & 1))
        elif tipo == "ARC":
            a0, a1 = math.radians(d.n(50)), math.radians(d.n(51))
            while a1 <= a0:
                a1 += math.tau
            self.por(camada, _arco(_da_normal(m, d), d.ponto(10), d.n(40), a0, a1))
        elif tipo == "CIRCLE":
            m, fator = _da_normal(m, d), _escala(m)
            if fator is None:
                self.por(camada, _arco(m, d.ponto(10), d.n(40), 0.0, math.tau))
            else:
                self.por(camada, ("circulo", _aplicar(m, d.ponto(10)), d.n(40) * fator))
        elif tipo in ("ELLIPSE", "SPLINE", "LEADER"):
            pontos = _elipse(d) if tipo == "ELLIPSE" else _spline(d) if tipo == "SPLINE" else d.pontos(10)
            self.por(camada, ("linha", [_aplicar(m, p) for p in pontos]))
        elif tipo == "MLINE":
            self.por(camada, *(("linha", [_aplicar(m, p) for p in pontos]) for pontos in _linha_dupla(d)))
        elif tipo in ("SOLID", "TRACE", "3DFACE"):
            m = _da_normal(m, d) if tipo != "3DFACE" else m
            ordem = (10, 11, 12, 13, 10) if tipo == "3DFACE" else (10, 11, 13, 12, 10)
            self.por(camada, ("linha", [_aplicar(m, d.ponto(c)) for c in ordem if c in d]))
        elif tipo == "TEXT":
            self.escrever(_texto(m, camada, d))
        elif tipo == "MTEXT":
            self.escrever(_mtext(m, camada, d))
        elif tipo in ("INSERT", "ACAD_TABLE"):
            self.bloco(d, m, camada, nivel)
            for atributo in seguintes:
                if not atributo.i(70) & 1:
                    self.escrever(_texto(m, self.camada(atributo, camada), atributo))
        elif tipo == "DIMENSION" and d.get(2, "").strip().upper() in self.blocos and nivel < _PROFUNDIDADE:
            self.ler(self.blocos[d[2].strip().upper()][1], m, camada, nivel + 1)
        elif tipo not in _SEM_AVISO:
            self.ignorados[tipo] = self.ignorados.get(tipo, 0) + 1

    def bloco(self, d, m, camada, nivel):
        base, entidades = self.blocos.get(d.get(2, "").strip().upper(), ((0.0, 0.0), ()))
        if not entidades or nivel >= _PROFUNDIDADE:
            return
        a, (x, y) = math.radians(d.n(50)), d.ponto(10)
        c, s, sx, sy = math.cos(a), math.sin(a), d.n(41, 1.0) or 1.0, d.n(42, 1.0) or 1.0
        fora = _vezes(_da_normal(m, d), (c, s, -s, c, x, y))
        for coluna in range(max(d.i(70, 1), 1)):
            for linha in range(max(d.i(71, 1), 1)):
                lugar = (sx, 0.0, 0.0, sy, coluna * d.n(44) - sx * base[0], linha * d.n(45) - sy * base[1])
                self.ler(entidades, _vezes(fora, lugar), camada, nivel + 1)


def ler(dados):
    """Desenho do espaço do modelo, nas unidades do arquivo.

    Args:
        dados: conteúdo do arquivo (bytes).

    Returns:
        ``formas`` {camada: [forma]}, ``textos`` (``linhas``, ``x``, ``y`` da base da primeira linha, ``altura``,
        ``passo`` entre linhas, ``angulo`` [graus], ``alinhamento`` do Draft e ``camada``), ``camadas``
        {nome: {``cor``, ``visivel``}}, ``unidade`` ($INSUNITS, ou None) e ``ignorados`` {tipo: quantidade}.

    Raises:
        ValueError: se o arquivo não é um DXF em texto.
    """
    texto = _decodificar(dados)
    unidade = re.search(r"\$INSUNITS\s+70\s+(\d+)", texto[:200000])
    secao, camadas, blocos, entidades, bloco = "", {}, {}, [], None
    for tipo, itens in _registros(texto):
        if tipo == "SECTION":
            secao = next((v.strip().upper() for c, v in itens if c == 2), "")
        elif tipo == "ENDSEC":
            secao = ""
        elif secao == "TABLES" and tipo == "LAYER":
            d = _Dados(itens)
            if 2 in d:
                camadas[d[2].strip()] = {"cor": _cor(d), "visivel": not d.i(70) & 1 and d.i(62, 7) >= 0}
        elif secao == "BLOCKS":
            if tipo == "BLOCK":
                d = _Dados(itens)
                bloco = []
                blocos[d.get(2, "").strip().upper()] = (d.ponto(10), bloco)
            elif tipo == "ENDBLK":
                bloco = None
            elif bloco is not None:
                bloco.append((tipo, itens))
        elif secao == "ENTITIES":
            entidades.append((tipo, itens))
    leitor = _Leitor(blocos, camadas)
    leitor.ler(entidades)
    formas = {nome: lista for nome, lista in leitor.formas.items() if lista}
    for nome in [*formas, *(t["camada"] for t in leitor.textos)]:
        camadas.setdefault(nome, {"cor": (0.0, 0.0, 0.0), "visivel": True})
    return {"formas": formas, "textos": leitor.textos, "camadas": camadas, "ignorados": leitor.ignorados,
            "unidade": int(unidade.group(1)) if unidade else None}


# --- Medidas --------------------------------------------------------------------------------------
def _pontos(forma):
    if forma[0] == "circulo":
        (x, y), r = forma[1:]
        return [(x - r, y - r), (x + r, y + r)]
    return forma[1]


def limites(desenho, camadas=None):
    """(xmin, ymin, xmax, ymax) das camadas dadas (ou de todas), ou None se não há nada nelas."""
    pontos = [p for nome, formas in desenho["formas"].items() if camadas is None or nome in camadas
              for forma in formas for p in _pontos(forma)]
    pontos += [(t["x"], t["y"]) for t in desenho["textos"] if camadas is None or t["camada"] in camadas]
    if not pontos:
        return None
    xs, ys = zip(*pontos)
    return min(xs), min(ys), max(xs), max(ys)


def ajustar(desenho, fator, origem=(0.0, 0.0)):
    """O desenho em mm: ``origem`` (na unidade do arquivo) vai para (0, 0) e tudo é multiplicado por ``fator``."""
    def mudar(p):
        return (p[0] - origem[0]) * fator, (p[1] - origem[1]) * fator

    formas = {nome: [("circulo", mudar(f[1]), f[2] * fator) if f[0] == "circulo" else (f[0], [mudar(p) for p in f[1]])
                     for f in lista] for nome, lista in desenho["formas"].items()}
    textos = []
    for t in desenho["textos"]:
        x, y = mudar((t["x"], t["y"]))
        textos.append({**t, "x": x, "y": y, "altura": t["altura"] * fator, "passo": t["passo"] * fator})
    return {**desenho, "formas": formas, "textos": textos}


def regioes(formas, limite=TRECHOS_POR_REGIAO):
    """Divide as formas de uma camada por lugar na planta, até ``limite`` trechos em cada região.

    O FreeCAD pula o objeto que está fora da tela e o que está longe do cursor, mas não um pedaço dele: uma planta
    inteira num objeto só é percorrida a cada movimento do mouse. Nenhuma forma é repartida.
    """
    if not formas:
        return []
    meios, pesos = [], []
    for forma in formas:
        xs, ys = zip(*_pontos(forma))
        meios.append(((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0))
        pesos.append(len(forma[1]) - 1 if forma[0] == "linha" else TRECHOS_DO_CIRCULO)

    prontas, pendentes = [], [list(range(len(formas)))]
    while pendentes:
        grupo = pendentes.pop()
        total = sum(pesos[k] for k in grupo)
        if total <= limite or len(grupo) == 1:
            prontas.append([formas[k] for k in sorted(grupo)])
            continue
        lados = [max(meios[k][e] for k in grupo) - min(meios[k][e] for k in grupo) for e in (0, 1)]
        eixo = 0 if lados[0] >= lados[1] else 1  # corta o lado maior ao meio, pela quantidade de trechos
        grupo.sort(key=lambda k: meios[k][eixo])
        corte, soma = 1, pesos[grupo[0]]
        while corte < len(grupo) - 1 and soma + pesos[grupo[corte]] <= total / 2.0:
            soma += pesos[grupo[corte]]
            corte += 1
        pendentes += [grupo[corte:], grupo[:corte]]
    return prontas


def origem_sugerida(caixa, fator):
    """"arquivo" (as coordenadas do desenho) ou "canto" (o canto dele na origem), se ele está longe demais."""
    return "canto" if max(abs(v) for v in caixa) * fator > LONGE_MM else "arquivo"


def sugerir_unidade(insunits, largura, altura):
    """Chave de ``UNIDADES``: a do arquivo, se der uma planta de tamanho plausível; senão, a que dá.

    Muitos desenhos feitos em metros trazem "milímetros" no cabeçalho.
    """
    maior = max(largura, altura)

    def serve(unidade):
        return TAMANHO_PLAUSIVEL_M[0] <= maior * UNIDADES[unidade] / 1000.0 <= TAMANHO_PLAUSIVEL_M[1]

    do_arquivo = _INSUNITS.get(insunits)
    candidatas = [do_arquivo] if do_arquivo else []
    candidatas += ["mm", "cm", "m"] if maior >= 3000 else ["m", "cm", "mm"] if maior < 500 else ["cm", "m", "mm"]
    return next((u for u in candidatas if serve(u)), do_arquivo or "m")
