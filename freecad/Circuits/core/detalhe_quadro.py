"""Detalhe do quadro para a folha: vista frontal sem a porta, corte, porta, dados, relação de circuitos,
componentes e notas, a partir da montagem de ``core.quadro_3d``.

O desenho é um dicionário, em mm do modelo, x na horizontal e y para cima (0, 0 no centro da vista frontal):

- ``formas``: na ordem de pintura (a de cima cobre a de baixo), dicionários com ``pontos`` [(x, y)], ``fechada``,
  ``cheio`` (cor ou None), ``cor`` da linha (ou None), ``espessura`` [mm no papel] e ``tracejada``;
- ``rotulos``: textos com ``x``, ``y`` (linha de base), ``texto``, ``altura`` [mm do modelo], ``angulo``, ``ancora``
  (``start``, ``middle`` ou ``end``), ``negrito`` e ``cor``;
- ``regioes``: [(id do dispositivo, x0, y0, x1, y1)], para escolher o dispositivo na prévia;
- ``frontal``: limites da vista frontal, para a prévia aproximá-la; ``avisos``.

As medidas de papel são multiplicadas pela escala, para os textos e a espessura saírem iguais em qualquer uma.
"""
import math

from freecad.Circuits.core import quadro as regras
from freecad.Circuits.core import quadro_3d

ESCALAS = (2, 5, 10, 20)
ESCALA_PADRAO = 5
FOLHAS = {"": "Nas folhas de detalhes, com os outros", "auto": "Folha própria (A3 ou maior, se precisar)",
          "A3": "Folha própria A3", "A2": "Folha própria A2", "A1": "Folha própria A1"}
FOLHA_PADRAO = "auto"  # a sugerida na primeira vez que o detalhe é editado
GRAUS_DE_PROTECAO = ("", "IP20", "IP30", "IP40", "IP44", "IP54", "IP55", "IP65")

GROSSA, MEDIA, FINA = 0.5, 0.25, 0.13  # mm no papel
ALTURA_TITULO, ALTURA_TEXTO, ALTURA_MENOR, ALTURA_MINIMA = 2.8, 2.0, 1.8, 1.4
ALTURA_LINHA = 4.4  # das tabelas
FOLGA_BLOCOS = 6.0
PRETO, CINZA, CINZA_CLARO, BRANCO = "#000000", "#607d8b", "#eceff1", "#ffffff"
CORES = {
    "caixa": "#dfe3e6", "placa": "#fafafa", "trilho": "#c3ccd2", "geral": "#ffffff", "disjuntor": "#ffffff",
    "dr": "#d9e8fb", "idr": "#d9e8fb", "dps": "#d5d9dc", "nariz": "#f1f3f4", "alavanca": "#263238",
    "etiqueta": "#fff6c9", "fases": "#e0913f", "neutro": "#5c93e0", "terra": "#57a869", "livre": "#f4f4f4",
    "cabecalho": "#dde5ea", "reserva": "#8a959b", "parede": "#8a959b", "perigo": "#ffd600", "visor": "#e6f3fa",
}
SIGLAS = {"geral": "GERAL", "dps": "DPS", "idr": "IDR", "dr": "DR"}
SIGLAS_CURTAS = {"GERAL": "DG"}  # onde a outra não cabe (disjuntor geral monopolar)


def largura_do_texto(texto, altura):
    """Largura aproximada, a favor da segurança (fontes sem serifa largas, como a DejaVu)."""
    largas = sum(1 for c in str(texto) if c.isupper() or c in "MWmw@%")
    estreitas = sum(1 for c in str(texto) if c in " .,:;ilI|()[]'/-")
    comuns = len(str(texto)) - largas - estreitas
    return altura * (0.72 * largas + 0.63 * comuns + 0.42 * estreitas)


def cortar(texto, altura, largura):
    """O texto com reticências, se não cabe na largura."""
    texto = str(texto)
    if largura_do_texto(texto, altura) <= largura:
        return texto
    while texto and largura_do_texto(texto + "…", altura) > largura:
        texto = texto[:-1]
    return texto.rstrip() + "…" if texto else ""


def quebrar_linhas(texto, altura, largura):
    linhas, atual = [], ""
    for palavra in str(texto).split():
        candidata = f"{atual} {palavra}".strip()
        if atual and largura_do_texto(candidata, altura) > largura:
            linhas.append(atual)
            atual = palavra
        else:
            atual = candidata
    return linhas + [atual] if atual else linhas


class _Pena:
    """Junta as formas e os textos. ``e`` é a escala: os argumentos ``p…`` são em mm no papel."""

    def __init__(self, escala, cores=True):
        self.e, self.cores = float(escala), cores
        self.formas, self.rotulos, self.regioes, self.avisos = [], [], [], []
        self.frontal = None

    def cor(self, nome):
        """Cor do catálogo; em preto e branco, só os cinzas claros e o preto da alavanca ficam."""
        valor = CORES.get(nome, nome)
        if self.cores or nome not in CORES:
            return valor
        return {"alavanca": PRETO, "cabecalho": CINZA_CLARO, "reserva": PRETO, "parede": PRETO}.get(nome, BRANCO)

    def forma(self, pontos, cheio=None, cor=PRETO, espessura=FINA, fechada=True, tracejada=False):
        self.formas.append({"pontos": [(float(x), float(y)) for x, y in pontos], "fechada": fechada,
                            "cheio": self.cor(cheio) if cheio else None, "cor": self.cor(cor) if cor else None,
                            "espessura": espessura, "tracejada": tracejada})

    def ret(self, x0, y0, x1, y1, cheio=None, cor=PRETO, espessura=FINA, tracejada=False):
        self.forma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], cheio, cor, espessura, True, tracejada)

    def linha(self, *pontos, cor=PRETO, espessura=FINA, tracejada=False):
        self.forma(pontos, None, cor, espessura, False, tracejada)

    def circulo(self, cx, cy, r, cheio=None, cor=PRETO, espessura=FINA):
        n = 16
        self.forma([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                    for i in range(n)], cheio, cor, espessura)

    def texto(self, x, y, texto, p_altura=ALTURA_TEXTO, ancora="start", angulo=0.0, negrito=False, cor=PRETO):
        if str(texto).strip():
            self.rotulos.append({"x": float(x), "y": float(y), "texto": str(texto), "altura": p_altura * self.e,
                                 "angulo": float(angulo), "ancora": ancora, "negrito": negrito, "cor": self.cor(cor)})

    def no_meio(self, cx, cy, texto, p_altura=ALTURA_TEXTO, largura=None, altura=None, negrito=False, cor=PRETO):
        """Texto centrado no ponto, menor se preciso para caber na largura e na altura (mm do modelo). Se não
        cabe nem no tamanho mínimo, não escreve e devolve False."""
        if largura and texto in SIGLAS_CURTAS and largura_do_texto(texto, ALTURA_MINIMA * self.e) > largura:
            texto = SIGLAS_CURTAS[texto]
        limites = [p_altura * self.e]
        if largura:
            limites.append(p_altura * self.e * largura / max(1e-9, largura_do_texto(texto, p_altura * self.e)))
        if altura:
            limites.append(altura)
        h = min(limites)
        if h < ALTURA_MINIMA * self.e - 1e-9:
            return False
        self.texto(cx, cy - 0.36 * h, texto, h / self.e, "middle", negrito=negrito, cor=cor)
        return True

    def cota_h(self, y, x0, x1, texto=None):
        t = 0.9 * self.e
        self.linha((x0, y), (x1, y))
        for x in (x0, x1):
            self.linha((x, y - 1.5 * t), (x, y + 1.5 * t))
            self.linha((x - t, y - t), (x + t, y + t), espessura=MEDIA)
        self.texto((x0 + x1) / 2, y + 0.8 * self.e, texto or f"{abs(x1 - x0):.0f}", ALTURA_MENOR, "middle")

    def cota_v(self, x, y0, y1, texto=None):
        t = 0.9 * self.e
        self.linha((x, y0), (x, y1))
        for y in (y0, y1):
            self.linha((x - 1.5 * t, y), (x + 1.5 * t, y))
            self.linha((x - t, y - t), (x + t, y + t), espessura=MEDIA)
        self.texto(x - 0.8 * self.e, (y0 + y1) / 2, texto or f"{abs(y1 - y0):.0f}", ALTURA_MENOR, "middle", 90.0)

    def largura_do_subtitulo(self, texto):
        return largura_do_texto(texto, ALTURA_TEXTO * self.e)

    def subtitulo(self, cx, y, texto):
        """Nome da vista, centrado e sublinhado, com a linha de base em ``y``. Devolve o x da ponta direita."""
        meia = self.largura_do_subtitulo(texto) / 2
        self.texto(cx, y, texto, ALTURA_TEXTO, "middle", negrito=True)
        self.linha((cx - meia, y - 0.9 * self.e), (cx + meia, y - 0.9 * self.e), espessura=MEDIA)
        return cx + meia

    def desenho(self):
        return {"linhas": [], "tracejadas": [], "circulos": [], "textos": [], "formas": self.formas,
                "rotulos": self.rotulos, "regioes": self.regioes, "frontal": self.frontal, "avisos": self.avisos, "escala": self.e}


# --- vista frontal -----------------------------------------------------------------------------------

def _amperes(d):
    return f"{d['corrente']:g}A".replace(".", ",") if d.get("corrente") else ""


def _etiqueta(d):
    """Texto da etiqueta de identificação do dispositivo."""
    if d["tipo"] == "dps":
        return str(d["especificacao"]).replace("DPS ", "")
    return ", ".join(d["circuitos"]) or SIGLAS.get(d["tipo"], "")


def _resumo_de_circuitos(circuitos):
    return f"{circuitos[0]}…{circuitos[-1]}" if len(circuitos) > 1 else "".join(circuitos)


def _dispositivo(p, d):
    """Corpo com a frente saliente, os terminais de cada polo, a alavanca, a corrente e o tipo."""
    x, z, l, h = d["x"], d["z"], d["largura"], d["altura"]
    modulo, alto = quadro_3d.MODULO_MM, quadro_3d.CORPO_MM[0]
    p.ret(x, z, x + l, z + h, d["tipo"], espessura=MEDIA)
    p.regioes.append((d["id"], x, z, x + l, z + h))
    if d["lado"]:  # deitado: os polos um embaixo do outro
        p.ret(x + alto * 0.27, z, x + alto * 0.73, z + h, "nariz")
        for i in range(d["polos"]):
            zp = z + h + 0.3 - modulo * (i + 0.5)
            for xt in (x + 7, x + l - 7):
                p.circulo(xt, zp, 2.6, BRANCO)
            if i:  # separação dos polos, só na base: a frente é uma peça só
                for a, b in ((x, x + alto * 0.27), (x + alto * 0.73, x + l)):
                    p.linha((a, zp + modulo / 2), (b, zp + modulo / 2))
        meia = min(h - 5, 9 + (d["polos"] - 1) * modulo) / 2
        cx, cy = x + l / 2, z + h / 2
        # a alavanca do lado da carga (fora); a corrente do lado do barramento
        fora = -1 if d["lado"] == "E" else 1
        p.ret(cx + fora * 10 - 4, cy - meia, cx + fora * 10 + 4, cy + meia, "alavanca", None)
        p.no_meio(cx - fora * 7, cy, _amperes(d), ALTURA_MENOR, 26, min(h - 2, 14))
        return
    p.ret(x, z + alto * 0.27, x + l, z + alto * 0.73, "nariz")
    for i in range(d["polos"]):
        xp = x - 0.3 + modulo * (i + 0.5)
        for zt in (z + 7, z + h - 7):
            p.circulo(xp, zt, 2.6, BRANCO)
        if i:
            for a, b in ((z, z + alto * 0.27), (z + alto * 0.73, z + h)):
                p.linha((xp - modulo / 2, a), (xp - modulo / 2, b))
    cx = x + l / 2
    if d["tipo"] != "dps":
        meia = min(l - 5, 9 + (d["polos"] - 1) * modulo) / 2
        p.ret(cx - meia, z + alto * 0.36, cx + meia, z + alto * 0.46, "alavanca", None)
        if d["tipo"] in ("dr", "idr"):  # botão de teste
            p.ret(x + l - 8, z + alto * 0.63, x + l - 3, z + alto * 0.69, "perigo")
        folga_teste = 9 if d["tipo"] in ("dr", "idr") else 0
        p.no_meio(cx - folga_teste / 2, z + alto * 0.62, _amperes(d), ALTURA_MENOR, l - 1 - folga_teste, 14)
    sigla = SIGLAS.get(d["tipo"], "")
    if sigla:
        p.no_meio(cx, z + alto * (0.5 if d["tipo"] == "dps" else 0.81), sigla, ALTURA_MENOR, l - 1, 14, negrito=True)


def _caixa_da_etiqueta(p, d):
    """Retângulo da etiqueta: embaixo do dispositivo na fileira, do lado de fora na espinha de peixe."""
    if d["lado"]:
        largura = 7.2 * p.e if p.e <= 5 else 36.0
        x = d["x"] - 2 - largura if d["lado"] == "E" else d["x"] + d["largura"] + 2
        return x, d["z"], x + largura, d["z"] + d["altura"]
    altura = min(20.0, 2.9 * p.e)
    return d["x"], d["z"] - 2 - altura, d["x"] + d["largura"], d["z"] - 2


def _identificacao(p, d, texto, cor=PRETO, cheio="etiqueta"):
    x0, y0, x1, y1 = _caixa_da_etiqueta(p, d)
    p.ret(x0, y0, x1, y1, cheio)
    cx, cy, l, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - 0.5, y1 - y0 - 1
    if not p.no_meio(cx, cy, texto, ALTURA_MENOR, l, h, cor=cor) and d.get("circuitos"):
        p.no_meio(cx, cy, _resumo_de_circuitos(d["circuitos"]), ALTURA_MENOR, l, h, cor=cor)


def _barramentos(p, m):
    for barra in m["barras"]:
        p.ret(barra["x"] - 6, barra["z0"], barra["x"] + 6, barra["z1"], "fases", espessura=MEDIA)
        p.no_meio(barra["x"], barra["z1"] - 8, barra["fase"], ALTURA_MENOR, 11, 14, negrito=True)
    for pente in m["pentes"]:
        for x in pente["dentes"]:
            p.ret(x - 2.5, pente["z"] - 9, x + 2.5, pente["z"] + 1, "fases")
        p.ret(pente["x0"], pente["z"], pente["x1"], pente["z"] + quadro_3d.ALTURA_PENTE_MM, "fases", espessura=MEDIA)
    for chave, nome, sigla in (("barra_neutro", "neutro", "N"), ("barra_terra", "terra", "PE")):
        b = m[chave]
        if not b:
            continue
        p.ret(b["x0"], b["z"] - 8, b["x1"], b["z"] + 8, nome, espessura=MEDIA)
        n = max(2, int((b["x1"] - b["x0"]) // 14))
        for i in range(n):
            p.circulo(b["x0"] + (i + 0.5) * (b["x1"] - b["x0"]) / n, b["z"], 2.6, BRANCO)
        h = max(ALTURA_MINIMA, min(ALTURA_TEXTO, 26 / p.e))  # as duas barras ficam a 32 mm uma da outra
        p.texto(b["x0"] - 1.2 * p.e, b["z"] - 0.36 * h * p.e, sigla, h, "end", negrito=True)


def _vista_frontal(p, m):
    largura, _, altura = m["dimensoes"]
    x0, y0, x1, y1 = -largura / 2, -altura / 2, largura / 2, altura / 2
    p.ret(x0, y0, x1, y1, "caixa", espessura=GROSSA)
    p.ret(x0 + 12, y0 + 12, x1 - 12, y1 - 12, "placa")
    meio_trilho = quadro_3d.TRILHO_MM[0] / 2
    meia_fileira = m["por_fileira"] * quadro_3d.MODULO_MM / 2 + 10
    for nome, z in m["centros"]:
        p.ret(-meia_fileira, z - meio_trilho, meia_fileira, z + meio_trilho, "trilho")
        p.texto(-meia_fileira - 1.0 * p.e, z - 0.36 * ALTURA_TEXTO * p.e, nome, ALTURA_TEXTO, "end", cor=CINZA)
    if m["espinha"]:
        z0, z1 = m["espinha"]
        for lado in ("E", "D"):
            xs = [d["x"] + d["largura"] / 2 for d in m["dispositivos"] + m["livres"] if d["lado"] == lado]
            if xs:
                p.ret(xs[0] - meio_trilho, z0 + 6, xs[0] + meio_trilho, z1 - 6, "trilho")
    for livre in m["livres"]:
        x, z, l, h = livre["x"], livre["z"], livre["largura"], livre["altura"]
        if livre["lado"]:
            x, l = x + l * 0.27, l * 0.46
        else:
            z, h = z + h * 0.27, h * 0.46
        p.ret(x, z, x + l, z + h, "livre", "reserva", tracejada=livre["reserva"])
        if livre["reserva"]:
            p.no_meio(x + l / 2, z + h / 2, "RES", ALTURA_MENOR, l - 1, min(h - 2, 14), cor="reserva")
            if livre["rotulo"]:
                _identificacao(p, livre, livre["rotulo"], "reserva", "livre")
    _barramentos(p, m)
    for d in m["dispositivos"]:
        _dispositivo(p, d)
        _identificacao(p, d, _etiqueta(d))
    if m["espinha"]:  # as derivações chegam ao terminal, por cima do corpo
        for d in m["derivacoes"]:
            p.ret(d["x0"], d["z"] - 3, d["x1"], d["z"] + 3, "fases")
        for d in m["derivacoes"]:
            p.circulo(d["barra"], d["z"], 3.4, "alavanca", None)  # a fase em que a derivação liga
    e = p.e
    p.cota_h(y0 - 6.5 * e, x0, x1)
    niveis = sorted({y0, y1} | {z for _, z in m["centros"]} | set(m["espinha"] or ()))
    if len(niveis) > 2:
        for a, b in zip(niveis, niveis[1:]):
            p.cota_v(x0 - 4.5 * e, a, b)
    p.cota_v(x0 - (9.5 if len(niveis) > 2 else 4.5) * e, y0, y1)
    if m["config"]["corte"]:
        for y, sinal in ((y1, 1), (y0, -1)):  # marcas do corte A-A
            p.linha((0, y + sinal * 0.6 * e), (0, y + sinal * 2.8 * e), espessura=GROSSA)
            p.texto(1.0 * e, y + sinal * 1.7 * e - 0.36 * ALTURA_TEXTO * e, "A", ALTURA_TEXTO, negrito=True)


# --- corte e porta -----------------------------------------------------------------------------------

def _hachura(p, x0, y0, x1, y1, p_passo=1.8):
    """Parede cortada: linhas a 45° dentro do retângulo."""
    passo, largura, altura = p_passo * p.e, x1 - x0, y1 - y0
    k = passo - altura
    while k < largura:
        a, b = max(k, 0.0), min(k + altura, largura)
        if b > a:
            p.linha((x0 + a, y0 + a - k), (x0 + b, y0 + b - k), cor="parede")
        k += passo


def _corte(p, m, x):
    """Corte A-A com a porta à esquerda, a partir de ``x``. Devolve o x da direita."""
    _, prof, altura = m["dimensoes"]
    cfg, e = m["config"], p.e
    y0, y1, acima = -altura / 2, altura / 2, 4.0 * e
    embutir = cfg["instalacao"] == "Embutir"
    x += 6.0  # a porta
    fim_caixa = x + prof
    parede = (x, fim_caixa + 4.0 * e) if embutir else (fim_caixa, fim_caixa + 4.0 * e)
    if embutir:
        for a, b in ((y1, y1 + acima), (y0 - acima, y0)):
            _hachura(p, parede[0], a, parede[1], b)
        _hachura(p, fim_caixa, y0, parede[1], y1)
    else:
        _hachura(p, parede[0], y0 - acima, parede[1], y1 + acima)
    p.linha((parede[0], y1), (parede[0], y1 + acima), espessura=MEDIA)
    p.linha((parede[0], y0), (parede[0], y0 - acima), espessura=MEDIA)
    p.linha((parede[1], y0 - acima), (parede[1], y1 + acima), espessura=MEDIA)
    p.ret(x, y0, fim_caixa, y1, "placa", espessura=GROSSA)
    placa = fim_caixa - 6
    p.ret(placa, y0 + 15, placa + 2, y1 - 15, "caixa")
    trilho = placa - 8 - quadro_3d.TRILHO_MM[1]
    alto, fundo = quadro_3d.CORPO_MM
    for _, z in m["centros"]:
        p.ret(trilho, z - 17.5, trilho + 7.5, z + 17.5, "trilho")
        p.ret(trilho - fundo * 0.55, z - alto / 2, trilho, z + alto / 2, "disjuntor", espessura=MEDIA)
        p.ret(trilho - fundo, z - alto * 0.23, trilho - fundo * 0.55, z + alto * 0.23, "nariz", espessura=MEDIA)
        p.ret(trilho - fundo - 10, z - 6, trilho - fundo, z + 6, "alavanca", None)
    for pente in {(q["fileira"], q["z"]) for q in m["pentes"]}:
        p.ret(trilho - 30, pente[1], trilho - 22, pente[1] + quadro_3d.ALTURA_PENTE_MM, "fases")
    if m["espinha"]:
        z0, z1 = m["espinha"]
        p.ret(trilho - fundo * 0.55, z0 + 20, trilho, z1 - 20, "disjuntor", espessura=MEDIA)
        p.ret(trilho - fundo, z0 + 20, trilho - fundo * 0.55, z1 - 20, "nariz", espessura=MEDIA)
        p.ret(trilho - 16, z0 + 6, trilho - 8, z1 - 6, "fases", espessura=MEDIA)
    for chave, nome in (("barra_neutro", "neutro"), ("barra_terra", "terra")):
        if m[chave]:
            z = m[chave]["z"]
            p.ret(placa - 20, z - 9, placa, z + 9, "nariz")
            p.ret(placa - 25, z - 10, placa - 20, z + 10, nome)
    if cfg["porta"] != "Sem porta":
        p.ret(x - 5, y0 - 8, x - 1, y1 + 8, "caixa", espessura=MEDIA)
    p.cota_h(y0 - 6.5 * e, x, fim_caixa)
    return parede[1]


def _porta(p, m, x, sigla, descricao):
    """Vista da porta fechada, a partir de ``x``. Devolve o x da direita."""
    largura, _, altura = m["dimensoes"]
    e, cfg = p.e, m["config"]
    y0, y1, x1 = -altura / 2 - 8, altura / 2 + 8, x + largura + 16
    cx = (x + x1) / 2
    p.ret(x, y0, x1, y1, "caixa", espessura=GROSSA)
    p.ret(x + 8, y0 + 8, x1 - 8, y1 - 8, "caixa")
    placa = min(largura - 40, max(26 * e, largura_do_texto(sigla, 4 * e) + 4 * e))
    topo = y1 - 5 * e
    p.ret(cx - placa / 2, topo - 8.5 * e, cx + placa / 2, topo, BRANCO, espessura=MEDIA)
    p.no_meio(cx, topo - 3 * e, sigla, 3.2, placa - 2 * e, negrito=True)
    p.texto(cx, topo - 7.4 * e, cortar(descricao, 1.5 * e, placa - e), 1.5, "middle")
    if cfg["porta"] == "Com visor":
        zs = [d["z"] for d in m["dispositivos"]] + [d["z"] + d["altura"] for d in m["dispositivos"]]
        if zs:
            fim = min(max(zs) + 8, topo - 10 * e)
            p.ret(x + 40, min(zs) - 8, x1 - 40, fim, "visor", espessura=MEDIA)
            for a in (0.25, 0.4):  # reflexo do vidro
                xa = x + 40 + (largura - 64) * a
                p.linha((xa, min(zs) + 20), (xa + 40, min(zs) + 60), cor=CINZA)
    base = y0 + 5 * e
    if cfg["porta"] == "Com visor" and m["dispositivos"]:
        base = y0 + 2.5 * e
    lado = 8.0 * e if altura > 60 * e else 6.0 * e
    p.forma([(cx - lado / 2, base + 3 * e), (cx + lado / 2, base + 3 * e), (cx, base + 3 * e + 0.87 * lado)], "perigo",
            espessura=MEDIA)
    h, yb = lado * 0.5, base + 3 * e + 0.09 * lado  # raio
    p.forma([(cx + 0.10 * h, yb + h), (cx - 0.22 * h, yb + 0.45 * h), (cx - 0.02 * h, yb + 0.45 * h), (cx - 0.12 * h, yb),
             (cx + 0.22 * h, yb + 0.6 * h), (cx + 0.02 * h, yb + 0.6 * h)], PRETO, None)
    p.no_meio(cx, base + 1.2 * e, "RISCO DE CHOQUE ELÉTRICO", 1.6, largura - 6 * e, negrito=True)
    p.circulo(x1 - 26, 0, 7, BRANCO, espessura=MEDIA)  # fecho
    p.linha((x1 - 30, 0), (x1 - 22, 0), espessura=MEDIA)
    for z in (y0 + altura * 0.12, y1 - altura * 0.12):  # dobradiças
        p.ret(x - 4, z - 20, x, z + 20, "trilho")
    return x1


# --- tabelas e notas ---------------------------------------------------------------------------------

def _tabela(p, x, y, titulo, colunas, linhas, apagadas=()):
    """Tabela com o canto superior esquerdo em (x, y): ``colunas`` [(título, largura no papel, âncora)].
    Devolve o y de baixo."""
    e, passo = p.e, ALTURA_LINHA * p.e
    largura = sum(c[1] for c in colunas) * e
    topo = y
    p.ret(x, y - passo * 1.15, x + largura, y, "cabecalho", espessura=MEDIA)
    p.texto(x + 1.5 * e, y - passo * 0.8, titulo, ALTURA_TEXTO, negrito=True)
    y -= passo * 1.15
    com_cabecalho = any(c[0] for c in colunas)

    def celulas(valores, negrito=False, cor=PRETO):
        cx = x
        for (_, p_largura, ancora), valor in zip(colunas, valores):
            util = p_largura * e - 1.6 * e
            texto = cortar(valor, ALTURA_MENOR * e, util)
            px = {"start": cx + 0.8 * e, "middle": cx + p_largura * e / 2, "end": cx + p_largura * e - 0.8 * e}[ancora]
            p.texto(px, y - passo * 0.67, texto, ALTURA_MENOR, ancora, negrito=negrito, cor=cor)
            cx += p_largura * e

    if com_cabecalho:
        p.ret(x, y - passo, x + largura, y, CINZA_CLARO, None)
        celulas([c[0] for c in colunas], negrito=True)
        y -= passo
        p.linha((x, y), (x + largura, y), espessura=MEDIA)
    inicio = y
    for n, valores in enumerate(linhas):
        celulas(valores, cor="reserva" if n in apagadas else PRETO)
        y -= passo
        if n < len(linhas) - 1:
            p.linha((x, y), (x + largura, y), cor="reserva")
    cx = x
    for _, p_largura, _ in colunas[:-1]:
        cx += p_largura * e
        p.linha((cx, y), (cx, inicio + (passo if com_cabecalho else 0)), cor="reserva")
    p.ret(x, y, x + largura, topo, espessura=MEDIA)
    return y


def _numero(texto, unidade, fator=1.0, casas=2):
    valor = regras.numero(texto) * fator
    if valor <= 0:
        return ""
    numero = f"{valor:.{casas}f}"
    if casas:
        numero = numero.rstrip("0").rstrip(".")
    return f"{numero.replace('.', ',')} {unidade}"


def dados_do_quadro(dados):
    """[(rótulo, valor)] do quadro que têm valor, na ordem da tabela."""
    q, m = dados["quadro"], dados["montagem"]
    cfg, fases = m["config"], max(1, min(3, int(regras.numero(q.get("numero_fases"), 1))))
    por_id = {d["id"]: d for d in m["dispositivos"]}
    geral = por_id.get("geral")
    texto_geral = ""
    if geral:
        texto_geral = geral["especificacao"]
        icu = _numero(q.get("corrente_curto_circuito"), "kA")
        texto_geral += f", {icu}" if icu else ""
    tensao = regras.numero(q.get("tensao"))
    tensoes = f"{tensao:g} V" if tensao and fases == 1 else ""
    if tensao and fases > 1:
        linha = {127: 220, 220: 380, 115: 200, 254: 440}.get(round(tensao), round(tensao * math.sqrt(3)))
        tensoes = f"{tensao:g}/{linha:g} V"
    dps = [d for d in m["dispositivos"] if d["tipo"] == "dps"]
    texto_dps = ""
    if dps:
        partes = [f"{len(dps)} x"] + ([f"classe {q.get('classe_DPS')}"] if str(q.get("classe_DPS", "")).strip() else [])
        partes += [v for v in (_numero(q.get("tensao_DPS"), "V"), _numero(q.get("corrente_DPS"), "kA")) if v]
        texto_dps = " ".join(partes)
    largura, prof, altura = m["dimensoes"]
    corrente = regras.corrente_do_barramento(q)
    condutores = f"{fases}F" + ("+N" if m["barra_neutro"] else "") + ("+PE" if m["barra_terra"] else "")
    altura_montagem = dados.get("altura_montagem")
    pares = [
        ("Origem", str(q.get("origem", "")).strip()),
        ("Tensão", tensoes),
        ("Condutores", condutores),
        ("Cabo de entrada", _numero(q.get("bitola"), "mm²")),
        ("Disjuntor geral", texto_geral),
        ("IDR", por_id["idr"]["especificacao"] if "idr" in por_id else ""),
        ("DPS", texto_dps),
        ("Barramento", f"{m['tipo_barramento']}{f', {corrente} A' if corrente else ''}"),
        ("Curto-circuito", _numero(q.get("curto_circuito"), "kA")),
        ("Potência instalada", _numero(q.get("potencia_instalada"), "kW")),
        ("Demanda", _numero(q.get("potencia_demanda"), "kW")),
        ("Módulos DIN", f"{m['modulos']} ({m['modulos_ocupados']} ocupados, {m['reserva']} de reserva)"),
        ("Caixa (L x A x P)", f"{largura:.0f} x {altura:.0f} x {prof:.0f} mm"),
        ("Instalação", {"Embutir": "De embutir", "Sobrepor": "De sobrepor"}.get(cfg["instalacao"], cfg["instalacao"])),
        ("Material", str(q.get("material_quadro", "")).strip()),
        ("Grau de proteção", cfg["ip"]),
        ("Centro ao piso", f"{altura_montagem / 1000:.2f} m".replace(".", ",") if altura_montagem else ""),
    ]
    return [(r, v) for r, v in pares if v]


def linhas_de_circuitos(circuitos, montagem):
    """(linhas da relação de circuitos, índices das reservas)."""
    posicao = {c: d for d in montagem["dispositivos"] if d["tipo"] == "disjuntor" for c in d["circuitos"]}
    livres = {v["rotulo"]: v["posicao"] for v in montagem["livres"] if v["rotulo"]}
    linhas, reservas = [], []
    for n, c in enumerate(circuitos):
        rotulo = quadro_3d.rotulo_do_circuito(c)
        d = posicao.get(rotulo) if regras.numero(c.get("Disjuntor")) > 0 or not regras.eh_reserva(c) else None
        fases = "".join(f for f in "RST" if regras.verdadeiro(c.get(f"Fase_{f}", "")))
        dr = ""
        if regras.grupo_dr(c):
            dr = f"Grupo {regras.grupo_dr(c)}"
        elif regras.verdadeiro(c.get("DR", "")):
            dr = f"Próprio {regras.sensibilidade_texto(c.get('Corrente_DR', ''))}"
        if regras.eh_reserva(c) and d is None:
            reservas.append(n)
        linhas.append([rotulo, str(c.get("Destino", "")), d["posicao"] if d else livres.get(rotulo, ""), fases,
                       _numero(c.get("Potencia"), "W", casas=0), _numero(c.get("Tensao"), "V", casas=0),
                       d["especificacao"] if d else "", _numero(c.get("Cabo"), "mm²", casas=1), dr])
    return linhas, reservas


COLUNAS_CIRCUITOS = [("Circ.", 10, "middle"), ("Descrição", 42, "start"), ("Posição", 14, "middle"),
                     ("Fases", 11, "middle"), ("Potência", 16, "end"), ("Tensão", 13, "end"),
                     ("Disjuntor", 21, "middle"), ("Cabo", 15, "end"), ("DR", 20, "start")]
LARGURA_COLUNA = float(sum(c[1] for c in COLUNAS_CIRCUITOS))


def notas_padrao(montagem, altura_montagem=None):
    """Notas do detalhe quando o usuário não escreveu as dele."""
    notas = ["Medidas em mm. Posições contadas da esquerda para a direita (F1 M4: fileira 1, módulo 4)"
             + (" e, na espinha, de cima para baixo (E: esquerda, D: direita)." if montagem["espinha"] else ".")]
    if altura_montagem:
        notas.append(f"Centro do quadro a {altura_montagem / 1000:.2f} m do piso acabado.".replace(".", ",", 1))
    if montagem["tipo_barramento"] == regras.ESPINHA:
        notas.append("Barramento tipo espinha de peixe com proteção contra contato direto; a posição do disjuntor "
                     "dá a fase dele.")
        if any(d["alimentacao"] for d in montagem["dispositivos"]):
            notas.append("Os circuitos com DR próprio ou de grupo ficam em fileira, alimentados pelo DR.")
    else:
        notas.append("Disjuntores ligados por barramento tipo pente isolado, com as pontas protegidas.")
    notas += ["Identificar cada dispositivo com o número do circuito e fixar esta relação na parte interna da porta.",
              "Afixar na porta a advertência da NBR 5410 sobre disjuntores e DR.",
              "Conferir as medidas da caixa com o fabricante escolhido."]
    return notas


def _notas(p, x, y, largura, linhas):
    e = p.e
    p.texto(x, y - ALTURA_TEXTO * e, "NOTAS", ALTURA_TEXTO, negrito=True)
    y -= (ALTURA_TEXTO + 3.4) * e
    for n, nota in enumerate(linhas, start=1):
        for i, linha in enumerate(quebrar_linhas(nota, ALTURA_MENOR * e, largura - 5 * e)):
            if i == 0:
                p.texto(x, y, f"{n}.", ALTURA_MENOR)
            p.texto(x + 4 * e, y, linha, ALTURA_MENOR)
            y -= 3.0 * e
    return y


# --- desenho completo --------------------------------------------------------------------------------

def desenho(dados):
    """O detalhe completo do quadro.

    Args:
        dados: {'montagem': ``core.quadro_3d.montar``, 'sigla', 'quadro' (linha 3 da planilha), 'circuitos',
            'altura_montagem' (mm do piso ao centro, ou None)}.
    """
    dados = dict({"quadro": {}, "circuitos": [], "sigla": "", "altura_montagem": None}, **dados)
    m = dados["montagem"]
    cfg = m["config"]
    e = cfg["escala"] if cfg["escala"] > 0 else ESCALA_PADRAO
    p = _Pena(e, cfg["cores"])
    p.avisos += m["avisos"]
    largura, prof, altura = m["dimensoes"]
    sigla = str(dados["sigla"]).strip()
    base = -altura / 2 - 12 * e  # linha dos nomes das vistas
    folga = FOLGA_BLOCOS * e
    _vista_frontal(p, m)
    fim_do_nome = p.subtitulo(0, base, "VISTA FRONTAL SEM A PORTA" if cfg["porta"] != "Sem porta" else "VISTA FRONTAL")
    p.frontal = limites(p.desenho())
    direita = max(largura / 2 + (4 * e if cfg["corte"] else 0), fim_do_nome)

    def inicio_da_vista(nome, largura_da_vista, distancia):
        """O x da próxima vista: longe da anterior, também quando o nome é mais largo que o desenho."""
        return direita + distancia + max(0.0, (p.largura_do_subtitulo(nome) - largura_da_vista) / 2)

    if cfg["corte"]:
        inicio = inicio_da_vista("CORTE A-A", prof + 6 + 4 * e, folga * 0.6)
        direita = _corte(p, m, inicio)
        direita = max(direita, p.subtitulo((inicio + direita) / 2, base, "CORTE A-A"))
    if cfg["vista_porta"] and cfg["porta"] != "Sem porta":
        inicio = inicio_da_vista("PORTA", largura + 16, folga)
        direita = _porta(p, m, inicio, sigla, str(dados["quadro"].get("descricao", "")))
        direita = max(direita, p.subtitulo((inicio + direita) / 2, base, "PORTA"))
    esquerda, _, _, topo = limites(p.desenho())
    p.texto(esquerda, topo + 3 * e, f"QUADRO {sigla}".strip() + (
        f" - {dados['quadro'].get('descricao')}" if str(dados["quadro"].get("descricao", "")).strip() else ""),
        ALTURA_TITULO, negrito=True)
    topo += 3 * e + ALTURA_TITULO * e
    # --- coluna da direita: dados, circuitos, componentes e notas ---
    x, y = direita + folga, topo
    tem_tabela = False
    if cfg["dados"]:
        pares = dados_do_quadro(dados)
        metade = math.ceil(len(pares) / 2)
        pares += [("", "")] * (2 * metade - len(pares))
        linhas = [list(pares[i]) + list(pares[i + metade]) for i in range(metade)]
        colunas = [("", 26, "start"), ("", LARGURA_COLUNA / 2 - 26, "start")] * 2
        y = _tabela(p, x, y, f"DADOS DO QUADRO {sigla}".strip(), colunas, linhas) - 4 * e
        tem_tabela = True
    if cfg["circuitos"] and dados["circuitos"]:
        linhas, reservas = linhas_de_circuitos(dados["circuitos"], m)
        y = _tabela(p, x, y, "RELAÇÃO DE CIRCUITOS", COLUNAS_CIRCUITOS, linhas, reservas) - 4 * e
        tem_tabela = True
    if cfg["componentes"] and dados["quadro"]:
        try:
            itens = regras.componentes(dados["quadro"], dados["circuitos"])
            for i in itens:  # a caixa desenhada, que pode ter mais módulos que a mínima
                if i["item"] == "Quadro de distribuição":
                    i["especificacao"] = f"{m['modulos']} módulos" + i["especificacao"].partition("módulos")[2]
        except ValueError as erro:
            itens = []
            p.avisos.append(f"Componentes fora da tabela: {erro}")
        if itens:
            colunas = [("Componente", 52, "start"), ("Especificação", LARGURA_COLUNA - 52 - 16, "start"), ("Qtd.", 16, "middle")]
            y = _tabela(p, x, y, "COMPONENTES", colunas,
                        [[i["item"], i["especificacao"], str(i["quantidade"])] for i in itens]) - 4 * e
            tem_tabela = True
    if cfg["com_notas"]:
        escritas = [linha.strip() for linha in str(cfg["notas"]).splitlines() if linha.strip()]
        escritas = escritas or notas_padrao(m, dados["altura_montagem"])
        if tem_tabela:
            _notas(p, x, y, LARGURA_COLUNA * e, escritas)
        else:
            _notas(p, esquerda, base - 4 * e, max(direita - esquerda, 90 * e), escritas)
    return p.desenho()


# --- limites, SVG e folha ----------------------------------------------------------------------------

def cantos_do_rotulo(r):
    """Os quatro cantos aproximados do texto."""
    largura, h = largura_do_texto(r["texto"], r["altura"]), r["altura"]
    x0 = {"middle": -largura / 2, "end": -largura}.get(r["ancora"], 0.0)
    cos, sen = math.cos(math.radians(r["angulo"])), math.sin(math.radians(r["angulo"]))
    return [(r["x"] + a * cos - b * sen, r["y"] + a * sen + b * cos)
            for a, b in ((x0, 0), (x0 + largura, 0), (x0 + largura, h), (x0, h))]


def limites(d):
    """(xmin, ymin, xmax, ymax) das formas e dos rótulos."""
    pontos = [pt for f in d["formas"] for pt in f["pontos"]] + [pt for r in d["rotulos"] for pt in cantos_do_rotulo(r)]
    if not pontos:
        return 0.0, 0.0, 0.0, 0.0
    xs, ys = [a for a, _ in pontos], [b for _, b in pontos]
    return min(xs), min(ys), max(xs), max(ys)


def textos_agrupados(rotulos):
    """Os rótulos em blocos de várias linhas, para o modelo ter menos objetos: os da mesma coluna, com o mesmo
    tamanho e a mesma distância entre as linhas, viram um texto só.

    Returns:
        [{o primeiro rótulo, com 'linhas' [texto, de cima para baixo] e 'passo' (entre as linhas de base)}].
    """
    colunas, blocos = {}, []
    for r in rotulos:
        if r["angulo"]:
            blocos.append(dict(r, linhas=[r["texto"]], passo=0.0))
        else:
            colunas.setdefault((round(r["x"], 2), round(r["altura"], 3), r["ancora"], r["negrito"]), []).append(r)
    for coluna in colunas.values():
        coluna.sort(key=lambda r: -r["y"])
        atual = None
        for r in coluna:
            distancia = atual["y"] - (len(atual["linhas"]) - 1) * atual["passo"] - r["y"] if atual else 0.0
            if atual and not atual["passo"] and 0 < distancia <= 3 * r["altura"]:
                atual["passo"] = distancia
            vazias = distancia / atual["passo"] if atual and atual["passo"] else 0.0
            if atual and 0.99 < vazias < 12 and abs(vazias - round(vazias)) < 0.01:
                atual["linhas"] += [" "] * (round(vazias) - 1) + [r["texto"]]
            else:
                atual = dict(r, linhas=[r["texto"]], passo=0.0)
                blocos.append(atual)
    return blocos


def _escapar(texto):
    return str(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(d, fator, dx=0.0, dy=0.0, angulo=0.0):
    """Corpo SVG do desenho para a folha, no formato do ``Draft.get_svg`` (mm do modelo, Y para cima, dentro de
    ``scale(1,-1)``), com o preenchimento e a espessura de cada forma.

    Args:
        fator: escala da vista (0,2 = 1:5): a espessura no papel dividida por ele vira mm do modelo.
        dx, dy, angulo: posição do detalhe no modelo.
    """
    cos, sen = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))

    def ponto(x, y):
        return dx + x * cos - y * sen, dy + x * sen + y * cos

    partes = ['<g transform="scale(1,-1)">\n']
    for f in d["formas"]:
        pts = [ponto(x, y) for x, y in f["pontos"]]
        caminho = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in pts) + (" Z" if f["fechada"] else "")
        traco = f'stroke="{f["cor"]}" stroke-width="{f["espessura"] / fator:.4f}"' if f["cor"] else 'stroke="none"'
        if f["tracejada"] and f["cor"]:
            traco += f' stroke-dasharray="{1.2 / fator:.3f},{0.8 / fator:.3f}"'
        partes.append(f'<path fill="{f["cheio"] or "none"}" {traco} stroke-linejoin="round" d="{caminho}"/>\n')
    for r in d["rotulos"]:
        x, y = ponto(r["x"], r["y"])
        peso = ' font-weight="bold"' if r["negrito"] else ""
        partes.append(f'<text stroke-width="0" stroke="none" fill="{r["cor"]}" font-size="{r["altura"]:.3f}"{peso} '
                      f'style="text-anchor:{r["ancora"]};font-family:sans" '
                      f'transform="rotate({r["angulo"] + angulo:.3f},{x:.3f},{y:.3f}) translate({x:.3f},{y:.3f}) '
                      f'scale(1,-1)">{_escapar(r["texto"])}</text>\n')
    return "".join(partes) + "</g>\n"


def formato_que_cabe(tamanho, escala, titulo=""):
    """O menor formato, do A3 ao A0, em que o detalhe de ``tamanho`` (largura, altura no modelo) cabe na escala."""
    from freecad.Circuits.core import folhas
    vista = {"nome": "quadro", "largura": tamanho[0], "altura": tamanho[1], "tipo": "desenho", "titulo": titulo,
             "escala": escala}
    return next((f for f in ("A3", "A2", "A1", "A0") if folhas.organizar([vista], f)["cabe"]), "A0")


def codificar(d):
    """O desenho em JSON, para guardar no detalhe (``ler`` desfaz)."""
    import json
    return json.dumps({k: d[k] for k in ("formas", "rotulos", "escala")}, ensure_ascii=False, separators=(",", ":"))


def ler(texto):
    import json
    try:
        d = json.loads(texto)
        return d if isinstance(d, dict) and "formas" in d and "rotulos" in d else None
    except (TypeError, ValueError):
        return None
