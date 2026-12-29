"""Folhas de desenho (TechDraw): formato, carimbo, escala e arrumação das vistas, cortes e detalhes.

Formatos da série A deitados, com as margens da NBR 10068 (25 mm à esquerda, 10 mm
nas outras bordas no A0 e A1 e 7 mm no A2, A3 e A4) e o carimbo no canto inferior
direito (``CARIMBO_LARGURA`` × ``CARIMBO_ALTURA``, medidas da bancada, próximas
das usuais). O carimbo é um modelo SVG do TechDraw com campos editáveis
(``freecad:editable``), gerado por ``modelo_svg``.

Coordenadas da folha em mm, com origem no canto inferior esquerdo (como o TechDraw);
as do SVG do modelo têm o Y para baixo. Escala ``n`` quer dizer 1:n.
"""
import base64
import hashlib
import math
import re
import struct
import unicodedata
from xml.sax.saxutils import escape

FORMATOS = {"A0": (1189.0, 841.0), "A1": (841.0, 594.0), "A2": (594.0, 420.0), "A3": (420.0, 297.0),
            "A4": (297.0, 210.0)}
FORMATO_PADRAO = "A1"
MARGEM_ESQUERDA = 25.0
CARIMBO_LARGURA = 200.0
CARIMBO_ALTURA = 70.0  # cinco linhas de 14 mm: a faixa de destaque e as quatro do carimbo
FOLGA = 5.0  # da margem até a primeira vista e entre o carimbo e as vistas
ESPACO_ENTRE_VISTAS = 10.0
ALTURA_TITULO = 18.0  # título da vista (nome e escala, duas linhas de 3,5 mm do TechDraw), embaixo dela
LARGURA_LETRA_TITULO = 2.6  # mm por letra do título, para a vista não ficar mais estreita que ele

ESCALAS = (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 200, 250, 500, 1000)
AMPLIACAO_DETALHE = 2.0  # o detalhe sai em pelo menos o dobro da escala da folha

# (chave, rótulo, x, largura, linha) — linhas de 14 mm de cima para baixo, x a partir da esquerda do carimbo;
# a linha 0 é a faixa de destaque (disciplina e fase, com fundo colorido); nas linhas 1 e 2, à esquerda,
# o quadro do logotipo da empresa de projeto (``LOGO_CARIMBO``)
CAMPOS_CARIMBO = (
    ("Disciplina", "DISCIPLINA", 0, 115, 0),
    ("Fase", "FASE DO PROJETO", 115, 85, 0),
    ("Projeto", "PROJETO", 50, 150, 1),
    ("Titulo", "CONTEÚDO DA FOLHA", 50, 150, 2),
    ("Obra", "OBRA / ENDEREÇO", 0, 90, 3),
    ("Cliente", "CLIENTE", 90, 70, 3),
    ("Desenho", "DESENHO", 160, 40, 3),
    ("Responsavel", "RESPONSÁVEL TÉCNICO", 0, 80, 4),
    ("Registro", "CREA / CFT", 80, 30, 4),
    ("Data", "DATA", 110, 25, 4),
    ("Escala", "ESCALA", 135, 25, 4),
    ("Folha", "FOLHA", 160, 20, 4),
    ("Revisao", "REV.", 180, 20, 4),
)
# quadro do logotipo: (x, primeira linha, largura, quantas linhas) — 50 × 28 mm
LOGO_CARIMBO = (0, 1, 50, 2)
FOLGA_LOGO = 2.0  # da imagem até a borda do quadro
LINHAS_CARIMBO = 5
ALTURA_LINHA_CARIMBO = 14.0


# Fonte das tabelas na folha (planilha no TechDraw): ele usa uma fonte só, sem alternativa, e a padrão
# (osifont) tem, em algumas instalações, os símbolos de tolerância geométrica no lugar das minúsculas
# (o quantitativo saía com "Q—∠Ø..." em vez de "Quantitativo").
FONTES_TABELA = {"win32": "Arial", "darwin": "Helvetica"}
FONTE_TABELA_PADRAO = "DejaVu Sans"  # Linux; o FreeCAD também a traz
MM_POR_PX_TABELA = 25.4 / 96  # o TechDraw desenha a coluna da planilha (largura em px) a 96 px por polegada


def fonte_das_tabelas(plataforma):
    """Fonte das tabelas na folha para a plataforma (``sys.platform``)."""
    return next((fonte for prefixo, fonte in FONTES_TABELA.items() if str(plataforma).startswith(prefixo)),
                FONTE_TABELA_PADRAO)


def margens(formato):
    """(esquerda, direita, baixo, cima) [mm] pela NBR 10068."""
    outra = 10.0 if formato in ("A0", "A1") else 7.0
    return MARGEM_ESQUERDA, outra, outra, outra


def tamanho(formato):
    if formato not in FORMATOS:
        raise ValueError(f"formato desconhecido: {formato}")
    return FORMATOS[formato]


def retangulo_do_carimbo(formato):
    """(x0, y0, x1, y1) do carimbo na folha (Y para cima)."""
    largura, _ = tamanho(formato)
    _, direita, baixo, _ = margens(formato)
    return largura - direita - CARIMBO_LARGURA, baixo, largura - direita, baixo + CARIMBO_ALTURA


def area_util(formato):
    """(x0, y0, x1, y1) onde as vistas podem ficar, dentro das margens e com folga."""
    largura, altura = tamanho(formato)
    esquerda, direita, baixo, cima = margens(formato)
    return esquerda + FOLGA, baixo + FOLGA, largura - direita - FOLGA, altura - cima - FOLGA


def texto_escala(n):
    return f"1:{n:g}"


def escala_do_detalhe(n, ampliacao=AMPLIACAO_DETALHE):
    """Maior escala da lista que amplia a da folha pelo menos ``ampliacao`` vezes (1:50 → 1:25)."""
    alvo = n / ampliacao
    candidatas = [e for e in ESCALAS if e <= alvo]
    return max(candidatas) if candidatas else ESCALAS[0]


def rotulo_folha(numero, total):
    return f"{numero:02d}/{total:02d}"


# Carimbo paramétrico: campo do carimbo -> chave de ``core.parametros.CAMPOS`` (iguais em todas as folhas)
CARIMBO_DO_PROJETO = {"Projeto": "projeto", "Obra": "obra", "Cliente": "cliente", "Desenho": "desenhista",
                      "Responsavel": "responsavel", "Registro": "registro"}
# campo do carimbo -> propriedade da folha (um por folha)
CARIMBO_DA_FOLHA = {"Titulo": "CarimboTitulo", "Data": "CarimboData", "Revisao": "CarimboRevisao"}


# Faixa de destaque do carimbo: disciplina e fase com fundo colorido.
# disciplina -> (cor de fundo, outros nomes aceitos, sem acento e minúsculos)
DISCIPLINAS = {
    "Elétrico": ("#F5C400", ("eletrica", "eletrico", "instalacoes eletricas", "eletricidade")),
    "Hidráulico": ("#1565C0", ("hidraulica", "hidraulico", "agua fria", "agua quente", "hidrossanitario")),
    "Sanitário": ("#6D4C41", ("sanitaria", "sanitario", "esgoto")),
    "Águas pluviais": ("#0097A7", ("pluvial", "pluviais", "drenagem")),
    "Arquitetônico": ("#616161", ("arquitetura", "arquitetonico")),
    "Estrutural": ("#8D3B24", ("estrutura", "estrutural", "fundacoes")),
    "Climatização": ("#00897B", ("ar condicionado", "climatizacao", "hvac", "ventilacao")),
    "Incêndio": ("#C62828", ("incendio", "combate a incendio", "ppci", "prevencao")),
    "Gás": ("#EF6C00", ("gas", "glp", "gn")),
    "Telecomunicações": ("#6A1B9A", ("telecom", "telecomunicacoes", "cabeamento", "dados", "telefonia")),
    "SPDA": ("#A0522D", ("spda", "para-raios", "pararaios", "aterramento")),
    "Paisagismo": ("#2E7D32", ("paisagismo", "jardim")),
}
# fase -> (cor de fundo, outros nomes aceitos), na ordem em que o projeto anda
FASES = {
    "Estudo preliminar": ("#B0BEC5", ("estudo", "estudo preliminar", "ep")),
    "Pré-projeto": ("#9FA8DA", ("pre projeto", "preprojeto", "pre-projeto")),
    "Anteprojeto": ("#64B5F6", ("anteprojeto", "ante projeto", "ap")),
    "Para aprovação": ("#BA68C8", ("aprovacao", "para aprovacao", "projeto legal", "legal")),
    "Projeto básico": ("#4DB6AC", ("basico", "projeto basico", "pb")),
    "Projeto executivo": ("#43A047", ("executivo", "projeto executivo", "pe")),
    "Para execução": ("#1B5E20", ("execucao", "para execucao", "em execucao", "liberado para execucao",
                                  "liberado para obra", "para obra")),
    "As built": ("#B71C1C", ("as built", "asbuilt", "as-built", "como construido")),
}
DISCIPLINA_PADRAO = "Elétrico"
FASE_PADRAO = "Projeto executivo"
COR_OUTRA_DISCIPLINA = "#455A64"  # disciplina escrita à mão, fora da lista
COR_OUTRA_FASE = "#78909C"
# campo da faixa -> (chave de ``core.parametros.CAMPOS``, propriedade da folha que a troca só nela)
CARIMBO_DESTAQUE = {"Disciplina": ("disciplina", "CarimboDisciplina"), "Fase": ("fase", "CarimboFase")}


def _simplificar(texto):
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).split())


def _no_catalogo(texto, catalogo):
    """Nome do catálogo que corresponde ao texto (sem acento nem maiúsculas, ou um dos outros nomes)."""
    procurado = _simplificar(texto)
    if not procurado:
        return None
    for nome, (_, outros) in catalogo.items():
        if procurado == _simplificar(nome) or procurado in {_simplificar(o) for o in outros}:
            return nome
    return None


def disciplina(texto):
    """(nome, cor) da disciplina: o do catálogo, ou o texto como está com ``COR_OUTRA_DISCIPLINA``;
    em branco, ``DISCIPLINA_PADRAO``."""
    texto = str(texto or "").strip() or DISCIPLINA_PADRAO
    nome = _no_catalogo(texto, DISCIPLINAS)
    return (nome, DISCIPLINAS[nome][0]) if nome else (texto, COR_OUTRA_DISCIPLINA)


def fase(texto):
    """(nome, cor) da fase do projeto, como ``disciplina``."""
    texto = str(texto or "").strip() or FASE_PADRAO
    nome = _no_catalogo(texto, FASES)
    return (nome, FASES[nome][0]) if nome else (texto, COR_OUTRA_FASE)


def cor_do_texto(fundo):
    """Preto ou branco, o que se lê melhor sobre a cor de fundo (#RRGGBB), pela luminância relativa."""
    canais = [int(fundo[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    luminancia = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    contraste_preto = (luminancia + 0.05) / 0.05
    contraste_branco = 1.05 / (luminancia + 0.05)
    return "#000000" if contraste_preto >= contraste_branco else "#FFFFFF"


def destaque_da_folha(parametros, folha):
    """{'Disciplina': (nome, cor), 'Fase': (nome, cor)} de uma folha: a propriedade da folha
    (``CarimboDisciplina``, ``CarimboFase``) quando preenchida, senão o parâmetro do projeto."""
    resultado = {}
    for campo, (chave, prop) in CARIMBO_DESTAQUE.items():
        texto = str(folha.get(prop, "") or "").strip() or str(parametros.get(chave, "") or "").strip()
        resultado[campo] = (disciplina if campo == "Disciplina" else fase)(texto)
    return resultado


def cores_do_destaque(destaque):
    """(cor da disciplina, cor da fase): o que muda no desenho do modelo SVG."""
    return destaque["Disciplina"][1], destaque["Fase"][1]


# --- logotipo da empresa de projeto ---------------------------------------------------------------

VERSAO_CARIMBO = "2"  # muda quando o desenho do carimbo muda: as folhas antigas ganham o modelo novo
LOGO_MAXIMO_BYTES = 2 * 1024 * 1024  # o modelo leva a imagem dentro, e o FreeCAD guarda uma cópia por folha
FORMATOS_LOGO = {"image/png": "PNG", "image/jpeg": "JPG", "image/gif": "GIF", "image/svg+xml": "SVG"}


def retangulo_do_logo():
    """(x, y, largura, altura) do quadro do logotipo, a partir do canto superior esquerdo do carimbo
    (Y para baixo, como no SVG do modelo)."""
    x, linha, largura, linhas = LOGO_CARIMBO
    return float(x), linha * ALTURA_LINHA_CARIMBO, float(largura), linhas * ALTURA_LINHA_CARIMBO


def tipo_da_imagem(conteudo):
    """Tipo MIME da imagem pelos primeiros bytes (PNG, JPEG, GIF ou SVG); None se não for uma delas."""
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if conteudo[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    inicio = conteudo[:4096].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if (inicio.startswith(b"<?xml") or inicio.startswith(b"<svg") or inicio.startswith(b"<!--")) and b"<svg" in inicio:
        return "image/svg+xml"
    return None


def tamanho_da_imagem(conteudo):
    """(largura, altura) da imagem pelo cabeçalho (PNG, JPEG, GIF; SVG pelo viewBox ou width e height),
    ou None se não der para saber."""
    try:
        if conteudo.startswith(b"\x89PNG"):
            return struct.unpack(">II", conteudo[16:24])
        if conteudo[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", conteudo[6:10])
        if conteudo.startswith(b"\xff\xd8"):
            i = 2
            while i + 9 < len(conteudo):
                if conteudo[i] != 0xFF:
                    i += 1
                    continue
                marca = conteudo[i + 1]
                if 0xC0 <= marca <= 0xCF and marca not in (0xC4, 0xC8, 0xCC):
                    altura, largura = struct.unpack(">HH", conteudo[i + 5:i + 9])
                    return largura, altura
                i += 2 + struct.unpack(">H", conteudo[i + 2:i + 4])[0]
            return None
        texto = conteudo[:8192].decode("utf-8", "ignore")
        cabeca = re.search(r"<svg\b[^>]*>", texto, re.S)
        if cabeca:
            atributos = cabeca.group(0)
            caixa = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', atributos)
            if caixa:
                numeros = [float(n) for n in re.split(r"[\s,]+", caixa.group(1).strip())]
                if len(numeros) == 4:
                    return numeros[2], numeros[3]
            medidas = [re.search(rf'\b{nome}\s*=\s*["\']\s*([0-9.]+)', atributos) for nome in ("width", "height")]
            if all(medidas):
                return float(medidas[0].group(1)), float(medidas[1].group(1))
    except (struct.error, ValueError, IndexError):
        pass
    return None


def encaixar_imagem(caixa, tamanho_imagem):
    """(x, y, largura, altura) da imagem centrada na caixa (x, y, largura, altura) sem deformar.

    O Qt (TechDraw) não respeita o ``preserveAspectRatio`` do ``<image>``: a proporção vai na conta."""
    x, y, largura, altura = caixa
    if not tamanho_imagem or tamanho_imagem[0] <= 0 or tamanho_imagem[1] <= 0:
        return caixa
    fator = min(largura / tamanho_imagem[0], altura / tamanho_imagem[1])
    w, h = tamanho_imagem[0] * fator, tamanho_imagem[1] * fator
    return x + (largura - w) / 2.0, y + (altura - h) / 2.0, w, h


def dados_do_logo(conteudo):
    """(tipo MIME, imagem em base64) do arquivo do logotipo, para ir dentro do modelo da folha.

    Raises:
        ValueError: arquivo vazio, maior que ``LOGO_MAXIMO_BYTES`` ou fora de PNG, JPG, GIF e SVG.
    """
    if not conteudo:
        raise ValueError("o arquivo do logotipo está vazio")
    if len(conteudo) > LOGO_MAXIMO_BYTES:
        raise ValueError(f"o logotipo tem {len(conteudo) / 1024 / 1024:.1f} MB; use uma imagem de até "
                         f"{LOGO_MAXIMO_BYTES // 1024 // 1024} MB (cada folha guarda uma cópia)")
    tipo = tipo_da_imagem(conteudo)
    if tipo is None:
        raise ValueError("o logotipo precisa ser uma imagem PNG, JPG, GIF ou SVG")
    return tipo, base64.b64encode(conteudo).decode("ascii")


def _codigo_do_logo(logo):
    return hashlib.sha1(logo[1].encode("ascii")).hexdigest()[:10] if logo else ""


def marca_do_modelo(cores, logo=None):
    """O que está desenhado no modelo da folha (versão do carimbo, cores da faixa e o logotipo),
    para saber quando trocar o arquivo."""
    marca = "|".join((VERSAO_CARIMBO,) + tuple(cores))
    return marca + (f"|logo {_codigo_do_logo(logo)}" if logo else "")


def nome_do_modelo(formato, cores, logo=None, padrao=None):
    """Nome do arquivo do modelo: ``Circuits_A1.svg`` com as cores ``padrao`` e sem logotipo;
    ``Circuits_A1_1565C0_B71C1C.svg`` com outras cores; ``..._logo<código>.svg`` com o logotipo."""
    sufixo = "" if padrao is not None and tuple(cores) == tuple(padrao) else \
        "_" + "_".join(c.lstrip("#").upper() for c in cores)
    if logo:
        sufixo += "_logo" + _codigo_do_logo(logo)
    return f"Circuits_{formato}{sufixo}.svg"


def valores_do_carimbo(parametros, nome_documento, folha, numero, total):
    """Textos do carimbo de uma folha, a partir das fontes (a escala fica com ``organizar``).

    Args:
        parametros: {chave: texto} de ``core.parametros`` (só as de ``CARIMBO_DO_PROJETO`` importam).
        nome_documento: o nome do projeto quando ``projeto`` está em branco.
        folha: {propriedade de ``CARIMBO_DA_FOLHA`` ou de ``CARIMBO_DESTAQUE``: texto}.
        numero, total: a posição da folha, para ``Folha`` (01/03).
    Returns:
        {campo do carimbo: texto}.
    """
    valores = {campo: str(parametros.get(chave, "") or "").strip() for campo, chave in CARIMBO_DO_PROJETO.items()}
    valores["Projeto"] = valores["Projeto"] or str(nome_documento)
    valores.update({campo: str(folha.get(prop, "") or "") for campo, prop in CARIMBO_DA_FOLHA.items()})
    valores["Folha"] = rotulo_folha(numero, total)
    valores.update({campo: nome.upper() for campo, (nome, _) in destaque_da_folha(parametros, folha).items()})
    return valores


def mudancas_no_carimbo(editados, calculados, nome_documento="", folha=None):
    """O que o usuário mudou direto no carimbo, para levar de volta às fontes.

    Args:
        folha: as propriedades da folha; a disciplina e a fase editadas voltam para a folha
            quando ela tem a sua (``CarimboDisciplina``, ``CarimboFase``), senão para o projeto.
    Returns:
        ({chave do parâmetro: texto}, {propriedade da folha: texto}); ``Folha`` e ``Escala``
        são automáticos e não voltam. Projeto igual ao nome do documento volta em branco.
    """
    folha = folha or {}
    no_projeto, na_folha = {}, {}
    for campo, texto in editados.items():
        texto = str(texto)
        if campo not in calculados or texto == calculados[campo]:
            continue
        if campo in CARIMBO_DESTAQUE:
            chave, prop = CARIMBO_DESTAQUE[campo]
            nome = (disciplina if campo == "Disciplina" else fase)(texto.strip())[0] if texto.strip() else ""
            if str(folha.get(prop, "") or "").strip():
                na_folha[prop] = nome
            else:
                no_projeto[chave] = nome
        elif campo in CARIMBO_DO_PROJETO:
            no_projeto[CARIMBO_DO_PROJETO[campo]] = "" if campo == "Projeto" and texto == nome_documento else texto
        elif campo in CARIMBO_DA_FOLHA:
            na_folha[CARIMBO_DA_FOLHA[campo]] = texto
    return no_projeto, na_folha


def proxima_letra(usadas):
    """Letra do próximo corte (A, B, ..., Z, AA, AB...), fora das já usadas."""
    usadas = set(usadas)
    n = 0
    while True:
        k, letra = n, ""
        while True:
            letra = chr(ord("A") + k % 26) + letra
            k = k // 26 - 1
            if k < 0:
                break
        if letra not in usadas:
            return letra
        n += 1


def proximo_detalhe(usados):
    """Nome do próximo detalhe (D1, D2...)."""
    n = 1
    while f"D{n}" in set(usados):
        n += 1
    return f"D{n}"


# --- modelo SVG com o carimbo ----------------------------------------------------------------

def modelo_svg(formato, cores=None, logo=None):
    """Modelo do TechDraw: borda nas margens, carimbo com os campos editáveis de ``CAMPOS_CARIMBO``
    e o quadro do logotipo (``LOGO_CARIMBO``).

    Args:
        cores: (cor da disciplina, cor da fase), #RRGGBB, do fundo da faixa de destaque
            (``cores_do_destaque``); None, as do padrão (Elétrico, Projeto executivo).
        logo: (tipo MIME, base64) de ``dados_do_logo``: a imagem vai dentro do quadro, centrada e
            sem deformar; None, o quadro fica vazio, com o rótulo LOGOTIPO.
    """
    if cores is None:
        cores = (DISCIPLINAS[DISCIPLINA_PADRAO][0], FASES[FASE_PADRAO][0])
    fundos = dict(zip(CARIMBO_DESTAQUE, cores))
    largura, altura = tamanho(formato)
    esquerda, direita, baixo, cima = margens(formato)
    cx0 = largura - direita - CARIMBO_LARGURA
    cy0 = altura - baixo - CARIMBO_ALTURA  # topo do carimbo no SVG (Y para baixo)
    linhas = [
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:freecad="http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace" '
        f'width="{largura:g}mm" height="{altura:g}mm" viewBox="0 0 {largura:g} {altura:g}">',
        f'<!-- Folha {formato} da bancada Circuits: margens da NBR 10068 e carimbo -->',
    ]
    for chave, _, x, largura_campo, linha in CAMPOS_CARIMBO:  # fundo colorido da faixa de destaque
        if chave in fundos:
            linhas.append(f'<rect x="{cx0 + x:g}" y="{cy0 + linha * ALTURA_LINHA_CARIMBO:g}" '
                          f'width="{largura_campo:g}" height="{ALTURA_LINHA_CARIMBO:g}" '
                          f'style="fill:{fundos[chave]};stroke:none"/>')
    linhas += [
        '<g style="fill:none;stroke:#000000;stroke-linecap:square">',
        f'<rect x="{esquerda:g}" y="{cima:g}" width="{largura - esquerda - direita:g}" '
        f'height="{altura - cima - baixo:g}" style="stroke-width:0.7"/>',
        f'<rect x="{cx0:g}" y="{cy0:g}" width="{CARIMBO_LARGURA:g}" height="{CARIMBO_ALTURA:g}" '
        'style="stroke-width:0.5"/>',
    ]
    lx, ly, lw, lh = retangulo_do_logo()
    logo_x, logo_linha, _, logo_linhas = LOGO_CARIMBO
    for linha in range(1, LINHAS_CARIMBO):
        y = cy0 + linha * ALTURA_LINHA_CARIMBO
        espessura = 0.5 if linha == 1 else 0.35  # a faixa de destaque separada por uma linha mais forte
        inicio = cx0 + lx + lw if logo_linha < linha < logo_linha + logo_linhas else cx0  # não corta o logotipo
        linhas.append(f'<path d="M {inicio:g},{y:g} H {cx0 + CARIMBO_LARGURA:g}" style="stroke-width:{espessura}"/>')
    divisores = sorted({(x, linha) for _, _, x, _, linha in CAMPOS_CARIMBO if x > 0})
    for x, linha in divisores:
        y = cy0 + linha * ALTURA_LINHA_CARIMBO
        linhas.append(f'<path d="M {cx0 + x:g},{y:g} V {y + ALTURA_LINHA_CARIMBO:g}" style="stroke-width:0.35"/>')
    linhas.append('</g>')
    if logo:
        tipo, dados = logo
        caixa = (cx0 + lx + FOLGA_LOGO, cy0 + ly + FOLGA_LOGO, lw - 2 * FOLGA_LOGO, lh - 2 * FOLGA_LOGO)
        ix, iy, iw, ih = encaixar_imagem(caixa, tamanho_da_imagem(base64.b64decode(dados)))
        linhas.append(f'<image x="{ix:.3f}" y="{iy:.3f}" width="{iw:.3f}" height="{ih:.3f}" '
                      f'preserveAspectRatio="xMidYMid meet" xlink:href="data:{tipo};base64,{dados}"/>')
    else:
        linhas.append(f'<text x="{cx0 + lx + lw / 2:g}" y="{cy0 + ly + lh / 2 + 1.0:g}" '
                      'style="font-family:osifont,sans-serif;font-size:3px;fill:#9E9E9E;stroke:none;'
                      'text-anchor:middle">LOGOTIPO</text>')
    linhas.append('<g style="font-family:osifont,sans-serif;fill:#000000;stroke:none">')
    for chave, rotulo, x, _, linha in CAMPOS_CARIMBO:
        x0, y0 = cx0 + x + 1.5, cy0 + linha * ALTURA_LINHA_CARIMBO
        if chave in fundos:
            cor = cor_do_texto(fundos[chave])
            tamanho_texto = 6.0 if chave == "Disciplina" else 4.2
            linhas.append(f'<text x="{x0:g}" y="{y0 + 3.2:g}" style="font-size:2px;fill:{cor}">'
                          f'{escape(rotulo)}</text>')
            linhas.append(f'<text freecad:editable="{chave}" x="{x0:g}" y="{y0 + 11.2:g}" '
                          f'style="font-size:{tamanho_texto}px;font-weight:bold;fill:{cor}">'
                          f'<tspan>{escape(" ")}</tspan></text>')
            continue
        grande = chave in ("Projeto", "Titulo")
        linhas.append(f'<text x="{x0:g}" y="{y0 + 3.2:g}" style="font-size:2px">{escape(rotulo)}</text>')
        linhas.append(f'<text freecad:editable="{chave}" x="{x0:g}" y="{y0 + (11.0 if grande else 10.5):g}" '
                      f'style="font-size:{5.0 if grande else 3.2}px"><tspan>{escape(" ")}</tspan></text>')
    linhas += ['</g>', '</svg>', '']
    return "\n".join(linhas)


def campos_do_carimbo():
    return [chave for chave, *_ in CAMPOS_CARIMBO]


# --- arrumação das vistas -----------------------------------------------------------------------

def _fator(vista, n):
    if vista.get("tipo") == "tabela":
        return 1.0  # planilhas: o tamanho já é o da folha
    if vista.get("escala"):
        return 1.0 / float(vista["escala"])
    if vista.get("tipo") == "detalhe":
        return 1.0 / escala_do_detalhe(n)
    return 1.0 / n


def _caixa(vista, fator):
    """(largura, altura) na folha da vista com o título embaixo."""
    titulo = len(vista.get("titulo", vista["nome"])) * LARGURA_LETRA_TITULO
    return max(vista["largura"] * fator, titulo), vista["altura"] * fator + ALTURA_TITULO


def _empacotar(caixas, formato):
    """Prateleiras de cima para baixo, da esquerda para a direita, fugindo do carimbo.

    Args:
        caixas: [(largura, altura)] já com o título, na ordem em que entram.
    Returns:
        [(x0, y_topo)] de cada caixa, ou None se não cabe.
    """
    x0, y0, x1, y1 = area_util(formato)
    carimbo = retangulo_do_carimbo(formato)
    topo_carimbo = carimbo[3] + FOLGA
    limite_com_carimbo = carimbo[0] - FOLGA
    posicoes = [None] * len(caixas)
    ordem = sorted(range(len(caixas)), key=lambda i: -caixas[i][1])
    topo, x, altura_linha = y1, x0, 0.0
    for i in ordem:
        largura, altura = caixas[i]
        while True:
            fundo = topo - max(altura_linha, altura)
            limite = x1 if fundo >= topo_carimbo else limite_com_carimbo
            if x + largura <= limite + 1e-6:
                break
            if x == x0:  # nem sozinha na prateleira ela cabe
                return None
            topo, x, altura_linha = topo - altura_linha - ESPACO_ENTRE_VISTAS, x0, 0.0
        if topo - altura < y0 - 1e-6:
            return None
        posicoes[i] = (x, topo)
        x += largura + ESPACO_ENTRE_VISTAS
        altura_linha = max(altura_linha, altura)
    return posicoes


def organizar(vistas, formato, escala=None):
    """Escolhe a escala da folha e a posição de cada vista.

    Args:
        vistas: [{'nome', 'largura', 'altura' (tamanho no modelo, mm), 'tipo' ('desenho',
            'detalhe', 'corte' ou 'tabela'), 'escala' (opcional, fixa a escala da vista),
            'titulo' (opcional, texto do título, para a largura)}].
        formato: 'A0' a 'A4'.
        escala: denominador fixo da folha, ou None para a maior escala de ``ESCALAS`` que cabe.
    Returns:
        {'escala': n, 'cabe': bool, 'vistas': [{'nome', 'x', 'y' (centro do desenho na folha),
        'fator' (1/n da vista), 'escala' (n da vista), 'largura', 'altura' (na folha),
        'titulo_x', 'titulo_y'}]}. Sem nenhuma escala que caiba, ``cabe`` é False e as
        posições são as da menor escala, para o usuário mudar o formato.
    """
    candidatas = [escala] if escala else list(ESCALAS)
    escolhida = None
    for n in candidatas:
        fatores = [_fator(v, n) for v in vistas]
        caixas = [_caixa(v, f) for v, f in zip(vistas, fatores)]
        posicoes = _empacotar(caixas, formato)
        if posicoes is not None:
            escolhida = (n, fatores, caixas, posicoes, True)
            break
    if escolhida is None:
        n = candidatas[-1]
        fatores = [_fator(v, n) for v in vistas]
        caixas = [_caixa(v, f) for v, f in zip(vistas, fatores)]
        x0, _, _, y1 = area_util(formato)
        posicoes, x = [], x0
        for largura, _ in caixas:  # uma ao lado da outra, mesmo saindo da folha
            posicoes.append((x, y1))
            x += largura + ESPACO_ENTRE_VISTAS
        escolhida = (n, fatores, caixas, posicoes, False)
    n, fatores, caixas, posicoes, cabe = escolhida
    resultado = []
    for vista, fator, (largura, altura), (x, topo) in zip(vistas, fatores, caixas, posicoes):
        altura_desenho = altura - ALTURA_TITULO
        largura_desenho = vista["largura"] * fator
        resultado.append({
            "nome": vista["nome"], "fator": fator, "escala": round(1.0 / fator, 6), "largura": largura_desenho,
            "altura": altura_desenho, "x": x + largura / 2.0, "y": topo - altura_desenho / 2.0,
            "titulo_x": x + largura / 2.0, "titulo_y": topo - altura_desenho - ALTURA_TITULO / 2.0,
        })
    return {"escala": n, "cabe": cabe, "vistas": resultado}


def escala_do_carimbo(da_folha, vistas):
    """Texto do campo Escala do carimbo.

    Args:
        da_folha: a escala que ``organizar`` escolheu.
        vistas: [(escala, fixa)] dos desenhos (sem as tabelas).
    Returns:
        A escala, a principal "e indicadas", "Indicadas" (só escalas fixas e diferentes) ou "" sem desenho.
    """
    escalas = {round(n) for n, _ in vistas}
    if not escalas:
        return ""
    if all(fixa for _, fixa in vistas):  # a escala da folha não vale para nenhuma vista
        return texto_escala(escalas.pop()) if len(escalas) == 1 else "Indicadas"
    return texto_escala(da_folha) + (" e indicadas" if len(escalas) > 1 else "")


def titulo_da_vista(nome, n, tipo="desenho"):
    """Linhas do título embaixo da vista: o nome em maiúsculas e a escala (a tabela não tem escala)."""
    if tipo == "tabela":
        return [nome.upper()]
    return [nome.upper(), f"ESCALA {texto_escala(n)}"]


# --- desenho 2D na folha (SVG do Draft) ------------------------------------------------------------

_NUMERO = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _pontos_do_caminho(d):
    """Pontos (x, y) por onde passa um atributo ``d`` de caminho SVG (absoluto ou relativo)."""
    pontos, x, y, inicio = [], 0.0, 0.0, (0.0, 0.0)
    tokens = re.findall(r"[MmLlHhVvAaCcSsQqTtZz]|" + _NUMERO, d)
    comando, i = None, 0
    tamanhos = {"M": 2, "L": 2, "T": 2, "H": 1, "V": 1, "A": 7, "C": 6, "S": 4, "Q": 4}
    while i < len(tokens):
        if re.fullmatch(r"[A-Za-z]", tokens[i]):
            comando = tokens[i]
            i += 1
            if comando in "Zz":
                x, y = inicio
                comando = None
            continue
        if comando is None:
            i += 1
            continue
        letra = comando.upper()
        n = tamanhos[letra]
        valores = [float(v) for v in tokens[i:i + n]]
        if len(valores) < n:
            break
        i += n
        relativo = comando.islower()
        if letra == "H":
            x = x + valores[0] if relativo else valores[0]
        elif letra == "V":
            y = y + valores[0] if relativo else valores[0]
        else:
            pares = [(valores[-2], valores[-1])] if letra == "A" else list(zip(valores[0::2], valores[1::2]))
            for px, py in pares:
                pontos.append((x + px, y + py) if relativo else (px, py))
            ultimo = pares[-1]
            x, y = (x + ultimo[0], y + ultimo[1]) if relativo else ultimo
        pontos.append((x, y))
        if letra == "M":
            inicio = (x, y)
            comando = "l" if relativo else "L"
    return pontos


# Traço e intervalo [mm no papel] de cada DrawStyle; as pontas quadradas da linha aumentam o traço e comem o intervalo
TIPOS_DE_LINHA = {"Dashed": (2.0, 1.5), "Dotted": (0.1, 1.2), "Dashdot": (2.5, 1.3, 0.1, 1.3)}


def tipo_de_linha(svg, estilo, fator):
    """Corpo do ``Draft.get_svg`` com o tracejado do ``DrawStyle``, que o Draft escreve sempre como linha
    cheia (``fator``: escala da vista; as medidas são as do papel)."""
    if estilo not in TIPOS_DE_LINHA:
        return svg
    medidas = ",".join(f"{mm / fator:.6g}" for mm in TIPOS_DE_LINHA[estilo])
    return re.sub(r"stroke-dasharray:[^;\"]*", f"stroke-dasharray:{medidas}", svg)


ESPESSURA_NORMAL_MM = 0.35  # no papel, da linha normal dos desenhos; as outras (corte, quadro, tabela) têm a sua


def espessura_da_linha(*escolhas):
    """Espessura [mm no papel] da linha normal: a primeira escolha maior que zero (a do desenho, a da folha, a do
    projeto; número ou texto, com vírgula ou ponto), senão ``ESPESSURA_NORMAL_MM``."""
    for escolha in escolhas:
        try:
            valor = float(str(escolha).strip().replace(",", "."))
        except ValueError:
            continue
        if valor > 0:
            return valor
    return ESPESSURA_NORMAL_MM


def engrossar(svg, razao):
    """O SVG com todas as espessuras de linha multiplicadas por ``razao`` (as finas continuam mais finas que as
    grossas); medidas, tracejados e textos não mudam."""
    if abs(razao - 1.0) < 1e-6:
        return svg
    return re.sub(r'(stroke-width\s*(?:="|:)\s*)(' + _NUMERO + ")",
                  lambda m: f"{m.group(1)}{float(m.group(2)) * razao:.6g}", svg)


LARGURA_LETRA = 0.55  # largura média de uma letra em relação à altura da fonte


def _caixa_do_texto(x, y, elemento, texto):
    """Cantos aproximados do texto do ``Draft.get_svg`` (âncora na linha de base, Y do modelo para cima): o
    TechDraw centra a vista pelo desenho com os textos inteiros, então os limites precisam deles também."""
    tamanho = re.search(r'font-size="(' + _NUMERO + ')"', elemento)
    altura = float(tamanho.group(1)) if tamanho else 0.0
    largura = len(texto) * LARGURA_LETRA * altura
    if not altura or not texto:
        return [(x, y)]
    if "text-anchor:middle" in elemento:
        x0 = -largura / 2.0
    elif "text-anchor:end" in elemento:
        x0 = -largura
    else:
        x0 = 0.0
    giro = re.search(r"rotate\(\s*(" + _NUMERO + ")", elemento)
    angulo = math.radians(abs(float(giro.group(1)))) if giro else 0.0
    cantos = [(x0, 0.0), (x0 + largura, 0.0), (x0 + largura, altura), (x0, altura)]
    cos, sen = math.cos(angulo), math.sin(angulo)
    return [(x + cx * cos - cy * sen, y + cx * sen + cy * cos) for cx, cy in cantos]


def limites_do_svg(svg):
    """(xmin, ymin, xmax, ymax) do desenho, pelos caminhos, linhas, círculos e posições dos
    textos; None se não há nada.

    O ``Draft.get_svg`` escreve cada objeto em coordenadas do modelo (Y para cima, mm)
    dentro de um ``<g transform="scale(1,-1)">``: os números lidos aqui são os do modelo.
    """
    pontos = []
    for d in re.findall(r'\sd="([^"]*)"', svg):
        pontos += _pontos_do_caminho(d)
    for x1, y1, x2, y2 in re.findall(
            r'<line[^>]*?x1="(' + _NUMERO + ')"[^>]*?y1="(' + _NUMERO + ')"[^>]*?x2="(' + _NUMERO +
            ')"[^>]*?y2="(' + _NUMERO + ')"', svg):
        pontos += [(float(x1), float(y1)), (float(x2), float(y2))]
    for elemento in re.findall(r"<(?:circle|ellipse)\b[^>]*>", svg):
        cx = re.search(r'\bcx="(' + _NUMERO + ')"', elemento)
        cy = re.search(r'\bcy="(' + _NUMERO + ')"', elemento)
        r = re.search(r'\br[x]?="(' + _NUMERO + ')"', elemento)
        if cx and cy:
            raio = float(r.group(1)) if r else 0.0
            pontos += [(float(cx.group(1)) - raio, float(cy.group(1)) - raio),
                       (float(cx.group(1)) + raio, float(cy.group(1)) + raio)]
    for elemento, conteudo in re.findall(r"<text\b([^>]*)>(.*?)</text>", svg, flags=re.S):
        translado = re.search(r"translate\(\s*(" + _NUMERO + r")[\s,]+(" + _NUMERO + r")\s*\)", elemento)
        if translado:
            x, y = float(translado.group(1)), float(translado.group(2))
        else:
            ex = re.search(r'\bx="(' + _NUMERO + ')"', elemento)
            ey = re.search(r'\by="(' + _NUMERO + ')"', elemento)
            if not (ex and ey):
                continue
            x, y = float(ex.group(1)), float(ey.group(1))
        pontos += _caixa_do_texto(x, y, elemento, re.sub(r"<[^>]*>", "", conteudo).strip())
    if not pontos:
        return None
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    return min(xs), min(ys), max(xs), max(ys)


PX_POR_MM = 96.0 / 25.4  # o TechDraw do FreeCAD 1.0 lê o SVG do símbolo em px de 96 dpi
UNIDADES_POR_MM_11 = 10.0  # o do 1.1 lê na resolução interna dele, décimos de mm (conferido: 100 mm saíam 37,8)


def unidades_por_mm(versao=("1", "0")):
    """Unidades do SVG do símbolo por mm na folha, pela versão do FreeCAD (``App.Version()``)."""
    try:
        principal, secundaria = int(versao[0]), int(versao[1])
    except (IndexError, TypeError, ValueError):
        return PX_POR_MM
    return UNIDADES_POR_MM_11 if (principal, secundaria) >= (1, 1) else PX_POR_MM


CABECALHO_SVG = ('<svg\n\txmlns="http://www.w3.org/2000/svg" version="1.1"\n'
                 '\txmlns:freecad="http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace">\n')


def montar_simbolo(corpos, unidades=PX_POR_MM):
    """SVG da vista de símbolo: o cabeçalho do DrawViewDraft e os corpos do ``Draft.get_svg``.

    Os corpos estão em mm do modelo; o ``scale`` de ``unidades`` (``unidades_por_mm`` da versão) faz a
    ``Scale`` da vista ser a escala real (0,02 = 1:50). O TechDraw centra o desenho no X, Y da vista
    (conferido no FreeCAD 1.0.2 e 1.1.0). O Qt lê só SVG Tiny: nada de ``clipPath`` aqui.
    """
    return CABECALHO_SVG + f'<g transform="scale({unidades:.6f})">' + "".join(corpos) + "</g></svg>"


def centro(limites):
    xmin, ymin, xmax, ymax = limites
    return (xmin + xmax) / 2.0, (ymin + ymax) / 2.0


def deslocamento_do_detalhe(limites_desenho, regiao, fator):
    """X, Y da vista dentro do recorte (``DrawViewClip``) para o centro da região ficar no
    centro do recorte: o TechDraw centra o desenho no X, Y, medidos do centro do recorte.

    Args:
        limites_desenho, regiao: (xmin, ymin, xmax, ymax) no modelo.
    """
    (cx, cy), (rx, ry) = centro(limites_desenho), centro(regiao)
    return (cx - rx) * fator, (cy - ry) * fator


# --- cortes ---------------------------------------------------------------------------------------

def corte(p1, p2, referencia=None):
    """Plano de corte pela linha P1→P2 desenhada na planta.

    Quem olha fica à esquerda da linha e olha para a direita dela (as setas na planta
    apontam para lá). No TechDraw, ``SectionNormal`` e ``Direction`` apontam para quem
    olha (o lado retirado). A origem é o ponto da linha mais perto da ``referencia``
    (o centro do modelo): o TechDraw recusa uma origem fora do modelo.

    Returns:
        {'origem' (x, y), 'olhar' (x, y), 'normal' (x, y, z), 'xdirecao' (x, y, z), 'comprimento'}.
    """
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    comprimento = math.hypot(dx, dy)
    if comprimento <= 0:
        raise ValueError("a linha de corte não tem comprimento")
    ux, uy = dx / comprimento, dy / comprimento
    olhar = (uy, -ux)
    origem = (float(p1[0]), float(p1[1]))
    if referencia is not None:
        t = (referencia[0] - p1[0]) * ux + (referencia[1] - p1[1]) * uy
        origem = (p1[0] + t * ux, p1[1] + t * uy)
    return {"origem": origem, "olhar": olhar, "normal": (-olhar[0], -olhar[1], 0.0),
            "xdirecao": (-ux, -uy, 0.0), "comprimento": comprimento}


def tamanho_do_corte(limites_3d, plano):
    """(largura, altura) [mm do modelo] do corte: extensão dos limites ao longo da linha e em Z.

    Args:
        limites_3d: (xmin, ymin, zmin, xmax, ymax, zmax) do modelo 3D.
    """
    xmin, ymin, zmin, xmax, ymax, zmax = limites_3d
    ux, uy = -plano["xdirecao"][0], -plano["xdirecao"][1]
    projecoes = [x * ux + y * uy for x in (xmin, xmax) for y in (ymin, ymax)]
    return max(projecoes) - min(projecoes), zmax - zmin


def marcas_do_corte(p1, p2, letra, tamanho_seta):
    """Setas e letras do corte na planta, nas duas pontas da linha.

    Returns:
        {'setas': [[(x, y), ...] polilinhas], 'letras': [(x, y, letra)]}.
    """
    plano = corte(p1, p2)
    vx, vy = plano["olhar"]
    s = float(tamanho_seta)
    setas, letras = [], []
    for px, py in (p1, p2):
        ponta = (px + vx * s, py + vy * s)
        lado = (-vy * s * 0.25, vx * s * 0.25)
        base = (px + vx * s * 0.6, py + vy * s * 0.6)
        setas.append([(px, py), ponta])
        setas.append([(base[0] + lado[0], base[1] + lado[1]), ponta, (base[0] - lado[0], base[1] - lado[1])])
        letras.append((ponta[0] + vx * s * 0.4, ponta[1] + vy * s * 0.4, letra))
    return {"setas": setas, "letras": letras}


COR_SUPERFICIE_CORTADA = "#d3d7df"
TRACO_VISTO_MM, TRACO_CORTADO_MM = 0.35, 0.5  # no papel


def _caminho(linha, fechado=False):
    return "M " + " L ".join(f"{x:.6g},{y:.6g}" for x, y in linha) + (" Z" if fechado else "")


def svg_do_corte(linhas, superficies, fator):
    """Corpo SVG do corte, em mm do modelo, como os do ``Draft.get_svg``.

    Args:
        linhas: [[(x, y), ...]] o que se vê atrás do plano (x ao longo da linha de corte, y = altura).
        superficies: [[contorno, furo, ...]] de cada superfície cortada, pintada e de contorno mais grosso.
        fator: escala da vista (as espessuras são as do papel).
    """
    if not linhas and not superficies:
        return ""
    partes = []
    if superficies:
        d = " ".join(_caminho(contorno, True) for contornos in superficies for contorno in contornos)
        partes.append(f'<path d="{d}" fill="{COR_SUPERFICIE_CORTADA}" fill-rule="evenodd" stroke="#000000" '
                      f'stroke-width="{TRACO_CORTADO_MM / fator:.6g}" stroke-linejoin="round"/>')
    if linhas:
        d = " ".join(_caminho(linha) for linha in linhas)
        partes.append(f'<path d="{d}" fill="none" stroke="#000000" stroke-width="{TRACO_VISTO_MM / fator:.6g}" '
                      'stroke-linecap="round" stroke-linejoin="round"/>')
    return '<g transform="scale(1,-1)">' + "".join(partes) + "</g>"


def titulo_do_corte(letra):
    return f"Corte {letra}-{letra}"
