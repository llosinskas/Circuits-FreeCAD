"""Eletrodutos na planta com a dinâmica das eletrocalhas (``core.pecas_eletroduto``).

Fluxo do botão Eletroduto com linhas selecionadas: ``marcar`` (diâmetro, tipo,
material, instalação, altura, pasta do pavimento, tipo de linha: ``aplicar_estilo``),
``encaixar`` (pontas soltas nos outros eletrodutos) e ``rede.conectar`` (nas
caixas), ``criar_caixas`` (caixa de passagem nas derivações embutidas sem
caixa) e ``anotar`` (diâmetro de cada eletroduto e siglas das peças, textos com
a propriedade ``rotulo_eletroduto`` na pasta Eletrodutos do pavimento).
"""
import contextlib
import importlib
import time

import Draft
import FreeCAD as App

from freecad.Circuits.core import alturas as regras_alturas
from freecad.Circuits.core import pecas_eletroduto as regras
from freecad.Circuits.objects.ponto import create_ponto
from freecad.Circuits.services import bandejas, eletrodutos, parametros, pavimentos, rede, redesenho, visibilidade_3d

ALTURA_TEXTO = 120.0


def _propriedade_enum(obj, nome, opcoes, valor, dica):
    if not hasattr(obj, nome):
        obj.addProperty("App::PropertyEnumeration", nome, "Conduit", dica)
        setattr(obj, nome, list(opcoes))
    setattr(obj, nome, valor)


def _completar_materiais(obj):
    """Os eletrodutos de projetos antigos ganham os materiais novos na lista, com a escolha deles mantida."""
    if not hasattr(obj, "Material") or not hasattr(obj, "getEnumerationsOfProperty"):
        return
    if list(obj.getEnumerationsOfProperty("Material") or []) != regras.MATERIAIS:
        atual = _texto(obj.Material)
        obj.Material = list(regras.MATERIAIS)
        obj.Material = atual if atual in regras.MATERIAIS else regras.MATERIAIS[0]


def _pintar_tubo(obj, antes):
    """Cor do tubo 3D pelo material, se ela ainda é a do material de ``antes`` (e não a que o usuário escolheu)."""
    if hasattr(obj, "Cor") and _texto(obj.Cor) in ("Amarelo", regras.cor_do_material(*antes)):
        obj.Cor = regras.cor_do_material(_texto(obj.Tipo), _texto(obj.Material))


def marcar(doc, objetos, diametro="3/4", tipo="Flexível", material="PVC", instalacao=regras.TETO, altura=None,
           pavimento=None):
    """Marca as linhas como eletrodutos, guarda-as no pavimento de inserção (ou em ``pavimento``) e aplica o
    estilo da instalação.

    Returns:
        Linhas marcadas.
    """
    linhas = [obj for obj in objetos if hasattr(obj, "Points")]
    destino = pavimento if pavimento is not None else (pavimentos.pavimento_para_insercao(doc) if linhas else None)
    for obj in linhas:
        eletrodutos._preparar_caminho(obj)
        antes = _texto(obj.Tipo), _texto(getattr(obj, "Material", "PVC") or "PVC")
        _completar_materiais(obj)
        obj.Diametro = str(diametro)
        obj.Tipo = tipo
        _propriedade_enum(obj, "Material", regras.MATERIAIS, material,
                          "PVC (normal), PVC reforçado ou PEAD no flexível; PVC, aço galvanizado ou alumínio no rígido")
        _pintar_tubo(obj, antes)
        _gravar_instalacao(obj, instalacao)
        obj.Altura3D = float(regras.ALTURA_PADRAO[instalacao] if altura is None else altura)
        eletrodutos._preparar_caminho(obj)  # refaz o raio das curvas com o tipo novo
        if pavimentos.pavimento_do_objeto(doc, obj) is None:
            pavimentos.arquivar(doc, obj, destino)
        aplicar_estilo(obj)
    return linhas


GRAVANDO_INSTALACAO = False  # a bancada grava a Instalacao: o observador não trata como troca feita à mão


def _gravar_instalacao(obj, instalacao):
    global GRAVANDO_INSTALACAO
    GRAVANDO_INSTALACAO = True
    try:
        _propriedade_enum(obj, "Instalacao", regras.INSTALACOES, instalacao, "Onde o eletroduto passa")
    finally:
        GRAVANDO_INSTALACAO = False


def _comprimento(pontos):
    return sum(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 for (x1, y1), (x2, y2) in zip(pontos, pontos[1:]))


def aplicar_estilo(obj, pela_instalacao=False):
    """Tipo e espessura da linha do eletroduto na planta, com a instalação coerente com a altura.

    Teto ou parede: linha cheia; piso: pontilhada; aparente: traço e ponto
    (``core.pecas_eletroduto.ESTILOS``); a espessura vem do diâmetro (``largura_da_linha``).

    Por padrão a **altura manda**: o eletroduto embutido abaixo de ``LIMITE_PISO_MM`` passa a
    "Embutido no piso" (e o de cima, a "teto ou parede"); com lances no teto e no piso, vale o
    mais comprido (``instalacao_predominante``). Com ``pela_instalacao`` (o usuário trocou a
    ``Instalacao`` à mão), a **instalação manda**: os trechos fora dela vão para a altura padrão dela.

    Returns:
        True se mudou alguma coisa no objeto.
    """
    if not hasattr(obj, "Points"):
        return False
    _completar_materiais(obj)
    mudou = False
    instalacao = _texto(getattr(obj, "Instalacao", regras.TETO) or regras.TETO)
    alturas = rede.alturas_do_eletroduto(obj)
    if pela_instalacao and instalacao != regras.APARENTE:
        if any(regras.instalacao_pela_altura(instalacao, a) != instalacao for a in alturas):
            rede.gravar_alturas(obj, [regras.ALTURA_PADRAO[instalacao]] * len(alturas))
            mudou = True
    else:
        lances = [(_comprimento(lance["pontos"]), lance["altura"]) for lance in rede.lances_do_eletroduto(obj)]
        nova = regras.instalacao_predominante(instalacao, lances)
        if nova != instalacao and hasattr(obj, "Instalacao"):
            _gravar_instalacao(obj, nova)
            mudou = True
        instalacao = nova
    estilo = regras.estilo_da_instalacao(instalacao)
    largura = regras.largura_da_linha(_texto(getattr(obj, "Diametro", "3/4")))
    vista = getattr(obj, "ViewObject", None)
    if vista is not None:
        try:
            if getattr(vista, "DrawStyle", None) != estilo:
                vista.DrawStyle = estilo
                mudou = True
            if abs(float(getattr(vista, "LineWidth", 0.0) or 0.0) - largura) > 1e-6:
                vista.LineWidth = largura
                mudou = True
        except Exception:
            pass
    return mudou


def aplicar_estilos(doc):
    """``aplicar_estilo`` em todos os eletrodutos (linhas) do documento. Devolve quantos mudaram."""
    return sum(1 for obj in rede.listar_eletrodutos(doc) if aplicar_estilo(obj))


def instalacoes_usadas(doc):
    """{instalação: primeiro eletroduto (linha) com ela}, para os tipos de linha e as cores da legenda."""
    usadas = {}
    for obj in rede.listar_eletrodutos(doc):
        if hasattr(obj, "Points"):
            usadas.setdefault(_texto(getattr(obj, "Instalacao", regras.TETO) or regras.TETO), obj)
    return usadas


def _texto(valor):
    return str(getattr(valor, "Value", valor))


def caminho(obj):
    """Dados do eletroduto para ``core.pecas_eletroduto``, com padrões para os marcados antes."""
    pontos = [(v.x, v.y) for v in (obj.Placement.multVec(p) for p in obj.Points)]
    altura = getattr(obj, "Altura3D", 2800.0)
    return {
        "pontos": pontos, "nome": obj.Name, "diametro": _texto(getattr(obj, "Diametro", "3/4")),
        "tipo": _texto(getattr(obj, "Tipo", "Flexível") or "Flexível"),
        "material": _texto(getattr(obj, "Material", "PVC") or "PVC"),
        "instalacao": _texto(getattr(obj, "Instalacao", regras.TETO) or regras.TETO),
        "altura": float(getattr(altura, "Value", altura)),
    }


def caminhos_do_eletroduto(obj):
    """Um caminho de ``caminho`` por lance de mesma altura (``rede.lances_do_eletroduto``).

    Onde a altura muda no meio do eletroduto, os lances se encontram no vértice e a
    análise vê ali uma subida ou descida. Com mais de uma altura, cada lance leva no
    rótulo a altura dele (``rotulo_altura``), como o offset do Revit.
    """
    base = caminho(obj)
    lances = rede.lances_do_eletroduto(obj)
    varias = len(lances) > 1
    return [dict(base, pontos=lance["pontos"], altura=lance["altura"],
                 rotulo_altura=regras_alturas.rotulo(lance["altura"]) if varias else "") for lance in lances]


def _nome_pavimento(doc, obj):
    pav = pavimentos.pavimento_do_objeto(doc, obj)
    return pav.Label if pav is not None else ""


def encaixar(doc, objetos=None):
    """Junta as pontas soltas dos eletrodutos aos vizinhos do mesmo pavimento, a até o raio de
    encaixe do projeto (parâmetro ``raio_encaixe``).

    Returns:
        Quantidade de junções feitas.
    """
    por_pavimento = {}
    for obj in rede.listar_eletrodutos(doc):
        if hasattr(obj, "Points"):
            por_pavimento.setdefault(_nome_pavimento(doc, obj), []).append(obj)
    alvo = {obj.Name for obj in objetos} if objetos is not None else None
    raio = parametros.ler(doc)["raio_encaixe"]
    juncoes = 0
    for objs in por_pavimento.values():
        if alvo is not None and not any(obj.Name in alvo for obj in objs):
            continue
        antes = [caminho(obj)["pontos"] for obj in objs]
        novos, feitas = regras.encaixar(antes, raio)
        for obj, pontos, ajustados in zip(objs, antes, novos):
            if [(float(x), float(y)) for x, y in pontos] != ajustados:
                rede._gravar_pontos(obj, ajustados)
        juncoes += feitas
    return juncoes


def eletrocalhas_por_pavimento(doc):
    """{nome do pavimento: caminhos das eletrocalhas (``services.bandejas``)}, para as saídas."""
    por_pavimento = {}
    for obj in bandejas.listar(doc):
        try:
            por_pavimento.setdefault(bandejas._nome_pavimento(doc, obj), []).append(bandejas._caminho(obj))
        except Exception:
            continue
    return por_pavimento


def encaixar_nas_bandejas(doc, objetos=None):
    """Leva à eletrocalha do mesmo pavimento as pontas de eletroduto que pararam a até o raio de
    encaixe do projeto (parâmetro ``raio_encaixe``) da borda dela
    (``core.pecas_eletroduto.encaixar_nas_bandejas``).

    Returns:
        Quantidade de pontas movidas.
    """
    calhas = eletrocalhas_por_pavimento(doc)
    alvo = {obj.Name for obj in objetos} if objetos is not None else None
    raio = parametros.ler(doc)["raio_encaixe"]
    movidas = 0
    for obj in rede.listar_eletrodutos(doc):
        if not hasattr(obj, "Points") or (alvo is not None and obj.Name not in alvo):
            continue
        lista = calhas.get(_nome_pavimento(doc, obj), [])
        if not lista:
            continue
        dados = caminho(obj)
        novos, feitas = regras.encaixar_nas_bandejas([dados], lista, raio)
        if feitas:
            rede._gravar_pontos(obj, novos[0])
            movidas += feitas
    return movidas


def analisar(doc):
    """{nome do pavimento: resultado de ``core.pecas_eletroduto.analisar``}, com as saídas das eletrocalhas."""
    caixas = {}
    for caixa in rede.listar_caixas(doc):
        if caixa.get("na_caixa"):
            continue  # tomada na caixa do interruptor: uma caixa só
        caixas.setdefault(caixa["pavimento"], []).append(
            {chave: caixa.get(chave) for chave in ("x", "y", "altura", "altura_caixa", "posicao", "nome")})
    caminhos_ = {}
    for obj in rede.listar_eletrodutos(doc):
        if not hasattr(obj, "Points"):
            continue
        try:
            caminhos_.setdefault(_nome_pavimento(doc, obj), []).extend(caminhos_do_eletroduto(obj))
        except Exception:
            continue
    calhas = eletrocalhas_por_pavimento(doc)
    return {pav: regras.analisar(lista, caixas.get(pav, []) + (caixas.get("", []) if pav else []), calhas.get(pav, []))
            for pav, lista in caminhos_.items()}


def criar_caixas(doc, resultados=None):
    """Cria uma caixa de passagem em cada derivação embutida sem caixa.

    Returns:
        Quantidade de caixas criadas.
    """
    resultados = resultados if resultados is not None else analisar(doc)
    criadas = 0
    for pav_nome, resultado in resultados.items():
        pav = pavimentos.por_nome(doc, pav_nome) if pav_nome else None
        for nova in resultado.get("caixas_novas", []):
            caixa = create_ponto("caixa_passagem")
            if caixa is None:
                continue
            posicao = caixa.Placement
            posicao.Base = App.Vector(nova["x"], nova["y"], 0.0)
            caixa.Placement = posicao
            caixa.Label = "Caixa de passagem"
            if nova.get("altura") is not None:
                caixa.Altura3D = nova["altura"]  # a do eletroduto: no teto ou no piso
            pavimentos.arquivar(doc, caixa, pav)  # leva à cota do piso do pavimento
            criadas += 1
    return criadas


def _novo_texto(doc, anteriores, pav, x, y, z, conteudo, angulo=0.0, dono=""):
    """Um texto do eletroduto na planta; o de antes fica, se é igual."""
    assinatura = ("rotulo", getattr(pav, "Name", ""), x, y, z, conteudo, angulo, dono)
    anterior = anteriores.igual(*assinatura)
    if anterior is not None:
        return anterior
    texto = Draft.make_text([conteudo], placement=App.Placement(App.Vector(x, y, z),
                                                                 App.Rotation(App.Vector(0, 0, 1), angulo)),
                            height=ALTURA_TEXTO)
    texto.addProperty("App::PropertyString", "rotulo_eletroduto", "Conduit", "Texto do eletroduto na planta")
    texto.rotulo_eletroduto = conteudo
    if dono:
        texto.addProperty("App::PropertyString", "eletroduto_do_rotulo", "Conduit", "Eletroduto que o texto descreve")
        texto.eletroduto_do_rotulo = dono
    if pav is not None:
        pavimentos.pasta(doc, pav, "eletrodutos").addObject(texto)
    redesenho.marcar(texto, *assinatura)
    return texto


def _ponto_de_saida(doc, anteriores, pav, x, y, z):
    """Ponto cheio na eletrocalha onde sai o eletroduto (refeito com os rótulos)."""
    assinatura = ("saida", getattr(pav, "Name", ""), x, y, z)
    anterior = anteriores.igual(*assinatura)
    if anterior is not None:
        return anterior
    ponto = Draft.make_circle(radius=ALTURA_TEXTO * 0.35, placement=App.Placement(App.Vector(x, y, z), App.Rotation()),
                              face=True)
    ponto.addProperty("App::PropertyString", "rotulo_eletroduto", "Conduit", "Texto do eletroduto na planta")
    ponto.rotulo_eletroduto = "saída de eletrocalha"
    if pav is not None:
        pavimentos.pasta(doc, pav, "eletrodutos").addObject(ponto)
    redesenho.marcar(ponto, *assinatura)
    return ponto


def valor_mais_repetido(doc):
    """(diâmetro, tipo, material) da maioria dos eletrodutos do projeto; None sem eletrodutos na planta."""
    return regras.valor_mais_repetido([caminho(obj) for obj in rede.listar_eletrodutos(doc) if hasattr(obj, "Points")])


def nota_dos_eletrodutos(doc):
    """Nota com o eletroduto mais repetido, para o quadro de notas (vazia sem eletrodutos ou com o parâmetro
    ``eletroduto_nas_notas`` em N)."""
    if parametros.ler(doc)["eletroduto_nas_notas"] != "S":
        return ""
    chave = valor_mais_repetido(doc)
    return regras.nota_do_valor(chave) if chave else ""


def rotulos_nas_notas(doc):
    """Nomes dos textos de diâmetro que a folha não precisa mostrar: os do eletroduto que está nas notas.

    Só com o quadro de notas desenhado e dizendo o valor de agora; senão, a planta mostra todos.
    O texto com a altura do lance (``+2,80``) fica.
    """
    quadro = doc.getObject("Notas_projeto")
    chave = valor_mais_repetido(doc) if getattr(quadro, "nota_eletrodutos", "") else None
    if chave is None or quadro.nota_eletrodutos != regras.nota_do_valor(chave):
        return set()
    valores = {obj.Name: regras.valor(caminho(obj)) for obj in rede.listar_eletrodutos(doc) if hasattr(obj, "Points")}
    um_so = {v for v in valores.values() if v[0] == chave[0]} == {chave}
    texto = f'Ø{chave[0]}"'
    achados = set()
    for obj in doc.Objects:
        if getattr(obj, "rotulo_eletroduto", "") == texto:
            dono = valores.get(getattr(obj, "eletroduto_do_rotulo", ""))
            if dono == chave or (dono is None and um_so):  # os textos de antes não dizem de quem são
                achados.add(obj.Name)
    return achados


def anotar(doc, resultados=None):
    """Refaz na planta (só o que mudou: ``services.redesenho``) o diâmetro de cada eletroduto (com o material,
    nos diferentes do mais repetido), as siglas das peças (C90, C45, CT, CX) e os pontos das saídas de
    eletrocalha (SH horizontal, SV vertical).

    Returns:
        Quantidade de textos.
    """
    anteriores = redesenho.Redesenho(doc, [o for o in doc.Objects if hasattr(o, "rotulo_eletroduto")])
    aplicar_estilos(doc)  # o tipo de linha acompanha a instalação e a altura (também nos projetos antigos)
    resultados = resultados if resultados is not None else analisar(doc)
    por_pavimento = {}
    for obj in rede.listar_eletrodutos(doc):
        if hasattr(obj, "Points"):
            por_pavimento.setdefault(_nome_pavimento(doc, obj), []).extend(caminhos_do_eletroduto(obj))
    padrao = regras.valor_mais_repetido([c for caminhos in por_pavimento.values() for c in caminhos])
    with redesenho.sem_selecionar():
        total = _escrever_rotulos(doc, anteriores, por_pavimento, resultados, padrao)
    anteriores.apagar_o_resto()
    redesenho.recalcular(doc)
    return total


def _escrever_rotulos(doc, anteriores, por_pavimento, resultados, padrao):
    total = 0
    for pav_nome, caminhos in por_pavimento.items():
        pav = pavimentos.por_nome(doc, pav_nome) if pav_nome else None
        z = pavimentos.elevacao(pav) if pav is not None else 0.0
        siglas = regras.siglas(resultados.get(pav_nome, {"pecas": []}))
        rotulos = [(c["nome"], r) for c in caminhos
                   for r in regras.rotulos([c], evitar=[(sx, sy) for sx, sy, _ in siglas], padrao=padrao)]
        for dono, (x, y, angulo, conteudo) in rotulos:
            if 90.0 < abs(angulo) <= 180.0:  # texto sempre de baixo para cima ou da esquerda para a direita
                angulo -= 180.0 if angulo > 0 else -180.0
            _novo_texto(doc, anteriores, pav, x, y, z, conteudo, angulo, dono)
            total += 1
        for x, y, sigla in siglas:
            _novo_texto(doc, anteriores, pav, x + ALTURA_TEXTO, y + ALTURA_TEXTO, z, sigla)
            total += 1
        for x, y, marca in regras.marcas_de_saida(resultados.get(pav_nome, {})):
            _ponto_de_saida(doc, anteriores, pav, x, y, z)
            _novo_texto(doc, anteriores, pav, x + ALTURA_TEXTO * 0.6, y + ALTURA_TEXTO * 0.6, z, marca)
            total += 1
    return total


def materiais_por_pavimento(doc):
    """[(pavimento, itens de ``core.pecas_eletroduto.materiais``)] das peças e da fixação."""
    return [(pav, regras.materiais(resultado)) for pav, resultado in analisar(doc).items()]


# --- subidas e descidas entre eletrodutos de alturas diferentes ----------------

def descidas(doc, resultados=None, nas_caixas=True):
    """[(nome do pavimento, descida de ``core.pecas_eletroduto``)] de todos os pavimentos.

    Args:
        nas_caixas: inclui a interligação vertical dos eletrodutos com as caixas dos
            símbolos (descidas com ``caixa``); False deixa só as entre eletrodutos.
    """
    resultados = resultados if resultados is not None else analisar(doc)
    return [(pav, d) for pav, resultado in resultados.items() for d in resultado.get("descidas", [])
            if nas_caixas or not d.get("caixa")]


def _mesma(altura, referencia):
    return abs(float(altura) - float(referencia)) <= regras.TOLERANCIA_ALTURA_MM


def editar_descida(doc, descida, de, ate):
    """Muda as alturas da descida: os eletrodutos que chegam na altura de baixo vão para ``de``,
    e os da altura de cima para ``ate`` (alturas a partir do piso, mm).

    Muda só o lance (trechos seguidos de mesma altura) que chega na descida, como no Revit:
    num eletroduto de uma altura só, é ele inteiro; num que muda de altura, só aquele lance.

    Returns:
        Eletrodutos alterados.
    """
    alterados = []
    for braco in descida["bracos"]:
        obj = doc.getObject(braco["nome"])
        if obj is None or not hasattr(obj, "Altura3D"):
            continue
        nova = de if _mesma(braco["altura"], descida["de"]) else ate if _mesma(braco["altura"], descida["ate"]) else None
        if nova is None or _mesma(nova, braco["altura"]):
            continue
        if hasattr(obj, "Points") and len(obj.Points) >= 2:
            pontos = [(v.x, v.y) for v in (obj.Placement.multVec(p) for p in obj.Points)]
            alturas = regras_alturas.trocar_no_no(pontos, rede.alturas_do_eletroduto(obj), descida["x"], descida["y"],
                                                  braco["altura"], nova)
            rede.gravar_alturas(obj, alturas)
        else:
            obj.Altura3D = float(nova)
        if obj not in alterados:
            alterados.append(obj)
    return alterados


ALTURA_CAIXA_MINIMA = 300.0  # mm: caixa de passagem na parede, acima do rodapé


def caixa_na_descida(doc, pav_nome, descida):
    """Troca as curvas da descida por uma caixa de passagem no nó.

    A caixa fica na altura do eletroduto de baixo (pelo menos ``ALTURA_CAIXA_MINIMA``);
    os eletrodutos passam a descer até ela, como em qualquer caixa.

    Returns:
        A caixa criada, ou None.
    """
    caixa = create_ponto("caixa_passagem")
    if caixa is None:
        return None
    posicao = caixa.Placement
    posicao.Base = App.Vector(descida["x"], descida["y"], 0.0)
    caixa.Placement = posicao
    caixa.Label = "Caixa de passagem"
    if hasattr(caixa, "Altura3D"):
        caixa.Altura3D = max(float(descida["de"]), ALTURA_CAIXA_MINIMA)
    pav = pavimentos.por_nome(doc, pav_nome) if pav_nome else None
    pavimentos.arquivar(doc, caixa, pav)
    return caixa


ATUALIZANDO = False  # durante a atualização: o observador ignora as mudanças que ela mesma faz
ULTIMA_ATUALIZACAO = 0.0  # time.monotonic() do fim da última atualização


def pontos_do_eletroduto(obj):
    return [(v.x, v.y) for v in (obj.Placement.multVec(p) for p in obj.Points)]


def mudar_altura(obj, altura_mm, arestas=(), vertices=(), sentido="fim"):
    """Muda a altura dos trechos escolhidos do eletroduto (``core.alturas.trechos_da_selecao``).

    Onde a altura passa a ser diferente da do trecho vizinho, o eletroduto sobe ou desce
    naquele vértice (curvas, vertical, símbolo), como mudar o offset no Revit.

    Returns:
        A nova lista de alturas, uma por trecho.
    """
    pontos = pontos_do_eletroduto(obj)
    trechos = regras_alturas.trechos_da_selecao(pontos, arestas, vertices, sentido)
    alturas = regras_alturas.mudar(rede.alturas_do_eletroduto(obj), trechos, altura_mm)
    rede.gravar_alturas(obj, alturas)
    return alturas


@contextlib.contextmanager
def em_lote(atualizado=True):
    """Enquanto um comando muda muitos eletrodutos, a atualização automática (``UI.observador_verticais``)
    espera e não conta essas mudanças.

    ``atualizado``: o bloco refaz tudo o que depende dos eletrodutos (3D, símbolos, rótulos e
    fiação), e o que esperava antes dele também está feito.
    """
    global ATUALIZANDO, ULTIMA_ATUALIZACAO
    antes, ATUALIZANDO = ATUALIZANDO, True
    try:
        yield
    finally:
        ATUALIZANDO = antes
        if atualizado:
            ULTIMA_ATUALIZACAO = time.monotonic()


def anotar_de_novo(doc):
    """Refaz os rótulos dos eletrodutos se eles já estão na planta."""
    return anotar(doc) if any(hasattr(obj, "rotulo_eletroduto") for obj in doc.Objects) else 0


def ja_desenhados(doc):
    """(há tubos 3D, há símbolos de subida e descida) no documento."""
    return (any(doc.getObject(f"{obj.Name}_3D") is not None for obj in rede.listar_eletrodutos(doc)),
            any(hasattr(obj, "simbolo_vertical") for obj in doc.Objects))


def atualizar_depois_de_editar(doc, sempre=False, planta=True):
    """Refaz os tubos 3D (com as descidas), os símbolos de subida e descida, os rótulos e a fiação dos
    eletrodutos que já existiam. Cada um troca só o que mudou (``services.redesenho``).

    Com ``sempre`` (eletrodutos acabados de ligar), os símbolos são desenhados e as
    descidas ganham o 3D mesmo que ainda não houvesse nada: só as descidas, se os
    tubos ainda não foram gerados. Sem ``planta``, os rótulos e a fiação ficam por conta
    de quem chamou.

    Returns:
        (refez o 3D, refez os símbolos).
    """
    verticais = importlib.import_module("freecad.Circuits.services.verticais")  # ela importa este módulo

    with em_lote(), visibilidade_3d.manter(doc), redesenho.sem_mostrar(), redesenho.recalculo_unico(doc):
        aplicar_estilos(doc)  # a altura mudou: o eletroduto pode ter ido do teto para o piso
        tem_3d, tem_simbolos = ja_desenhados(doc)
        if tem_3d:
            eletrodutos.gerar_tubos(doc, rede.listar_eletrodutos(doc))
        elif sempre:
            tem_3d = eletrodutos.gerar_descidas(doc) > 0
            tem_3d = eletrodutos.gerar_saidas_3d(doc) > 0 or tem_3d
        tem_simbolos = tem_simbolos or sempre
        if tem_simbolos:
            verticais.desenhar_simbolos(doc)
        if planta:
            anotar_de_novo(doc)  # o rótulo leva a altura de cada lance
            importlib.import_module("freecad.Circuits.services.roteamento").atualizar_fios(doc)  # as marcas na linha
    return tem_3d, tem_simbolos
