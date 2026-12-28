"""Tabela comprida na folha de desenho: dividida em colunas lado a lado e, se preciso, em mais de uma folha.

A tabela é {'larguras': [mm por coluna], 'linhas': [{'altura': mm, 'celulas': [{'texto', 'negrito', 'fundo'
(#rrggbb ou ""), 'alinhamento' ("esquerda", "centro" ou "direita")}]}]}. Uma página é uma lista de colunas, e a
coluna, uma lista de (linha da tabela, True se ela só está repetida na continuação)."""
from html import escape

from freecad.Circuits.core import folhas

ESPACO_ENTRE_COLUNAS = 8.0  # mm
REDUCAO_MINIMA = 0.5  # a tabela mais larga que a folha diminui até a metade; abaixo disso não se lê
REDUCAO_POR_COLUNA = 0.8  # diminui até isto se, com uma coluna a mais, ela usa menos folhas
ALTURA_TEXTO = 3.0  # mm
REDUCAO_DO_TEXTO = 0.6  # o texto que não cabe na célula diminui até isto e depois é cortado
CORPO = 100  # font-size de todos os textos, levado à medida pelo scale: o Qt arredonda o tamanho para inteiro
MARGEM_CELULA = 1.2  # mm, da borda da célula ao texto
ESPESSURA = 0.18  # mm
CONTINUACAO = " (continuação)"


def tipo_da_linha(linha):
    """'vazia', 'cabecalho' (duas ou mais células, todas em negrito), 'titulo' (uma, em negrito) ou 'normal'."""
    cheias = [c for c in linha["celulas"] if c["texto"]]
    if not cheias:
        return "vazia"
    if not all(c["negrito"] for c in cheias):
        return "normal"
    return "cabecalho" if len(cheias) > 1 else "titulo"


def _arranjos(tabela, formato):
    """Os jeitos de pôr colunas na folha: em toda a largura, acima do carimbo, ou em toda a altura, à esquerda
    dele; no tamanho normal e um pouco menor (``REDUCAO_POR_COLUNA``), com uma coluna a mais."""
    x0, y0, x1, y1 = folhas.area_util(formato)
    carimbo = folhas.retangulo_do_carimbo(formato)
    largura = sum(tabela["larguras"])
    opcoes = []
    for disponivel, fundo in ((x1 - x0, carimbo[3] + folhas.FOLGA), (carimbo[0] - folhas.FOLGA - x0, y0)):
        # uma folga para o traço da borda e o arredondamento
        disponivel, altura = disponivel - 0.1, y1 - fundo - folhas.ALTURA_TITULO - 0.1
        inteiras = max(1, int((disponivel + ESPACO_ENTRE_COLUNAS) // (largura + ESPACO_ENTRE_COLUNAS)))
        for colunas, minima in ((inteiras, REDUCAO_MINIMA), (inteiras + 1, REDUCAO_POR_COLUNA)):
            reducao = min(1.0, (disponivel - (colunas - 1) * ESPACO_ENTRE_COLUNAS) / (colunas * largura))
            if reducao >= minima:
                opcoes.append({"reducao": reducao, "colunas": colunas, "altura": altura / reducao})
    return opcoes


def arranjo(tabela, formato):
    """O arranjo que usa menos folhas; entre os iguais, o de letra maior e, depois, o de menos colunas.

    Returns:
        {'reducao', 'colunas', 'altura' (de cada coluna, na medida da tabela), 'paginas'}, ou None se a tabela é
        larga demais para o formato.
    """
    opcoes = []
    for opcao in _arranjos(tabela, formato):
        colunas = _colunas(tabela["linhas"], opcao["altura"])
        n = opcao["colunas"]
        opcoes.append(dict(opcao, paginas=[colunas[i:i + n] for i in range(0, len(colunas), n)]))
    return min(opcoes, key=lambda o: (len(o["paginas"]), -round(o["reducao"], 2), len(o["paginas"][0] if o["paginas"] else ())),
               default=None)


def continuacao(linhas, n, tipos=None):
    """Linhas repetidas no alto da coluna que começa na linha ``n``: o último cabeçalho e o grupo aberto."""
    tipos = tipos or [tipo_da_linha(linha) for linha in linhas]
    proxima = n
    while proxima < len(linhas) and tipos[proxima] in ("titulo", "vazia"):
        proxima += 1
    if proxima < len(linhas) and tipos[proxima] == "cabecalho":
        return []  # o que vem tem cabeçalho próprio
    cabecalho = next((i for i in range(n - 1, -1, -1) if tipos[i] == "cabecalho"), None)
    if cabecalho is None:
        return []
    if tipos[n] != "normal":
        return [cabecalho]
    grupo = next((i for i in range(n - 1, cabecalho, -1) if tipos[i] == "titulo"), None)
    return [cabecalho] + ([grupo] if grupo is not None else [])


def _colunas(linhas, altura):
    tipos = [tipo_da_linha(linha) for linha in linhas]
    fim = max((i + 1 for i, tipo in enumerate(tipos) if tipo != "vazia"), default=0)
    colunas, n = [], 0
    while n < fim:
        if tipos[n] == "vazia":  # nenhuma coluna começa com linha vazia
            n += 1
            continue
        coluna = [(i, True) for i in continuacao(linhas, n, tipos)] if colunas else []
        usada, inicio = sum(linhas[i]["altura"] for i, _ in coluna), n
        while n < fim and (n == inicio or usada + linhas[n]["altura"] <= altura):
            usada += linhas[n]["altura"]
            n += 1
        if n < fim:  # título e cabeçalho vão junto com o que vem depois
            ultimo = n
            while ultimo > inicio and tipos[ultimo - 1] != "normal":
                ultimo -= 1
            n = ultimo if ultimo > inicio else n
        colunas.append(coluna + [(i, False) for i in range(inicio, n)])
    return colunas


def dividir(tabela, formato):
    """Páginas da tabela no formato; [] se ela está vazia ou é larga demais para ele."""
    medidas = arranjo(tabela, formato)
    return medidas["paginas"] if medidas else []


def texto_da_linha(tabela, n, continua=False):
    """Primeiro texto da linha; o do grupo repetido, com "(continuação)"."""
    texto = next((c["texto"] for c in tabela["linhas"][n]["celulas"] if c["texto"]), "")
    return texto + (CONTINUACAO if continua and tipo_da_linha(tabela["linhas"][n]) == "titulo" else "")


def _largura_do_texto(texto, altura, negrito):
    return len(texto) * folhas.LARGURA_LETRA * altura * (1.1 if negrito else 1.0)


def _ajustar(texto, largura, negrito):
    """(texto, altura) que cabem na largura: diminui e, no limite, corta com reticências."""
    precisa = _largura_do_texto(texto, ALTURA_TEXTO, negrito)
    if precisa <= largura:
        return texto, ALTURA_TEXTO
    altura = ALTURA_TEXTO * max(REDUCAO_DO_TEXTO, largura / precisa)
    letras = int(largura / _largura_do_texto("x", altura, negrito) + 1e-9)
    return (texto if len(texto) <= letras else texto[:max(letras - 1, 0)].rstrip() + "…"), altura


def _blocos(linha, larguras, texto_unico=None):
    """[(x, largura, célula)] da linha: a de um texto só ocupa a largura toda, e o texto que não cabe na célula
    avança pelas vazias à direita dele."""
    celulas = linha["celulas"]
    if tipo_da_linha(linha) == "titulo":
        celula = next(c for c in celulas if c["texto"])
        return [(0.0, sum(larguras), dict(celula, texto=texto_unico or celula["texto"]))]
    blocos, i, x = [], 0, 0.0
    while i < len(celulas):
        largura, fim, celula = larguras[i], i + 1, celulas[i]
        while (celula["texto"] and fim < len(celulas) and not celulas[fim]["texto"] and
               _largura_do_texto(celula["texto"], ALTURA_TEXTO, celula["negrito"]) > largura - 2 * MARGEM_CELULA):
            largura += larguras[fim]
            fim += 1
        blocos.append((x, largura, celula))
        x, i = x + largura, fim
    return blocos


def limites(tabela, pagina, reducao=1.0):
    """(xmin, ymin, xmax, ymax) da página desenhada por ``svg``."""
    k = reducao
    altura = max(sum(tabela["linhas"][n]["altura"] for n, _ in coluna) for coluna in pagina) * k
    return 0.0, -altura, len(pagina) * (sum(tabela["larguras"]) * k + ESPACO_ENTRE_COLUNAS) - ESPACO_ENTRE_COLUNAS, 0.0


def svg(tabela, pagina, reducao=1.0):
    """Corpo SVG da página em mm da folha, como o ``Draft.get_svg`` (Y para cima, dentro de ``scale(1,-1)``); o
    canto de cima à esquerda é a origem."""
    k = reducao
    larguras = [largura * k for largura in tabela["larguras"]]
    partes = ['<g transform="scale(1,-1)">\n']
    for c, coluna in enumerate(pagina):
        x0, y = c * (sum(larguras) + ESPACO_ENTRE_COLUNAS), 0.0
        for n, continua in coluna:
            linha = tabela["linhas"][n]
            altura = linha["altura"] * k
            if tipo_da_linha(linha) == "vazia":
                y -= altura
                continue
            for x, largura, celula in _blocos(linha, tabela["larguras"], texto_da_linha(tabela, n, continua)):
                esquerda, direita = x0 + x * k, x0 + (x + largura) * k
                partes.append(f'<path fill="{celula["fundo"] or "none"}" stroke="#000000" stroke-width="{ESPESSURA}" '
                              f'd="M {esquerda:.3f} {y:.3f} L {direita:.3f} {y:.3f} L {direita:.3f} {y - altura:.3f} '
                              f'L {esquerda:.3f} {y - altura:.3f} Z"/>\n')
                if not celula["texto"]:
                    continue
                texto, corpo = _ajustar(celula["texto"], largura - 2 * MARGEM_CELULA, celula["negrito"])
                ancora, tx = {"direita": ("end", direita - MARGEM_CELULA * k),
                              "centro": ("middle", (esquerda + direita) / 2.0)}.get(
                                  celula["alinhamento"], ("start", esquerda + MARGEM_CELULA * k))
                ty = y - altura / 2.0 - corpo * k * 0.36  # o meio das maiúsculas no meio da linha
                peso = ' font-weight="bold"' if celula["negrito"] else ""
                partes.append(f'<text stroke-width="0" stroke="none" fill="#000000" font-size="{CORPO}"{peso} '
                              f'style="text-anchor:{ancora};font-family:sans" '
                              f'transform="translate({tx:.3f},{ty:.3f}) scale({corpo * k / CORPO:.5f},{-corpo * k / CORPO:.5f})">{escape(texto, quote=False)}</text>\n')
            y -= altura
    return "".join(partes) + "</g>\n"
