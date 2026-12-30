"""Roteamento dos cabos pela infraestrutura e ocupação dos eletrodutos (``core.rede``, ``core.ocupacao``).

Cada circuito é seguido do quadro aos pontos pelos eletrodutos e pelas eletrocalhas
de cada pavimento (a ponta de eletroduto que para na borda de uma eletrocalha entra
nela). O resultado diz por onde cada cabo passa (``rotas``) e quantos condutores há
em cada trecho, de onde sai o eletroduto mínimo pela taxa de ocupação.
"""
import importlib

import Draft
import FreeCAD as App

from freecad.Circuits.core import fiacao_eletroduto
from freecad.Circuits.core import ocupacao as regras
from freecad.Circuits.objects.ponto import forma_das_primitivas
from freecad.Circuits.services import bandejas, pavimentos, rede
from freecad.Circuits.services.estilo import COR_SKETCH, pintar_linha
from freecad.Circuits.services.redesenho import Redesenho, marcar, recalcular, sem_selecionar

MARCA_PLANILHA = "ocupacao_eletrodutos"
MARCA_FIOS = "fios_trecho"
ALTURA_TEXTO_FIOS = 100.0  # mm
LADO_DO_SIMBOLO = 100.0  # mm: meia largura do símbolo sem forma legível


def _caminhos_eletroduto(obj):
    """Um caminho por lance de mesma altura, todos com o nome do eletroduto."""
    return [{"pontos": lance["pontos"], "altura": lance["altura"], "diametro": str(getattr(obj, "Diametro", "3/4")),
             "nome": obj.Name} for lance in rede.lances_do_eletroduto(obj)]


def _caminho_bandeja(obj):
    dados = bandejas._caminho(obj)
    return {"pontos": dados["pontos"], "altura": dados["altura"], "diametro": "", "nome": obj.Name,
            "largura": dados["largura"]}


def analisar(doc, com_bandejas=True):
    """Rede de cada pavimento com eletrodutos e eletrocalhas (``core.rede.analisar``, ``juntar``); os
    pavimentos ligados por subidas verticais são analisados juntos, e o cabo sobe por elas.

    Returns:
        O resultado de ``core.rede.juntar``, com ``trechos`` e ``rotas``.
    """
    return rede.analisar_pavimentos(doc, caminhos_por_pavimento(doc, com_bandejas), rede.listar_caixas(doc),
                                    rede._ligacoes(doc, com_eletrocalhas=com_bandejas))


def caminhos_por_pavimento(doc, com_bandejas=True):
    """{nome do pavimento: caminhos de ``core.rede.Rede.construir``} dos eletrodutos e das eletrocalhas."""
    caminhos_por_pav = {}
    for obj in rede.listar_eletrodutos(doc):
        try:
            caminhos_por_pav.setdefault(rede._pavimento(doc, obj), []).extend(_caminhos_eletroduto(obj))
        except Exception:
            continue
    if com_bandejas:
        for obj in bandejas.listar(doc):
            try:
                caminhos_por_pav.setdefault(bandejas._nome_pavimento(doc, obj), []).append(_caminho_bandeja(obj))
            except Exception:
                continue
    return caminhos_por_pav


def _eh_subida(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "") == "SubidaVertical"


def _rotulo(doc, nome):
    obj = doc.getObject(nome)
    return obj.Label if obj is not None else nome


def ocupacao(doc, resultado=None):
    """Ocupação de cada eletroduto (``core.ocupacao.verificar_eletroduto``) e eletrocalha (informativa).

    Returns:
        dict com ``eletrodutos`` e ``bandejas`` (com ``objeto`` = nome interno e ``nome`` =
        rótulo), ``avisos`` e ``rotas``.
    """
    resultado = resultado or analisar(doc)
    grupos = regras.agrupar_trechos(resultado["trechos"])
    eletrodutos, calhas, avisos = [], [], []
    for (tipo, nome), trechos in sorted(grupos.items()):
        obj = doc.getObject(nome)
        if obj is None:
            continue
        subida = _eh_subida(obj)
        if tipo == "bandeja":
            if subida:  # subida vertical de eletrocalha
                largura, aba = float(obj.LarguraEletrocalha), float(obj.AbaEletrocalha)
            else:
                dados = bandejas._caminho(obj)
                largura, aba = dados["largura"], dados["aba"]
            item = regras.verificar_bandeja(obj.Label, largura, aba, trechos)
            calhas.append(dict(item, objeto=nome))
            continue
        if subida:  # subida de eletroduto: os condutores de todos os tubos contam num só (a favor da segurança)
            diametro, tipo_tubo, propriedade = str(obj.DiametroEletroduto), str(obj.TipoEletroduto), "DiametroEletroduto"
        else:
            diametro = str(getattr(obj, "Diametro", "3/4"))
            tipo_tubo, propriedade = str(getattr(obj, "Tipo", "Flexível")), "Diametro"
        item = regras.verificar_eletroduto(obj.Label, diametro, tipo_tubo, trechos)
        eletrodutos.append(dict(item, objeto=nome, propriedade=propriedade))
        avisos += item["avisos"]
    return {"eletrodutos": eletrodutos, "bandejas": calhas, "avisos": avisos, "rotas": resultado["rotas"]}


def gravar_planilha(doc, dados):
    """Recria a planilha 'Ocupacao_eletrodutos' (propriedade ``ocupacao_eletrodutos``)."""
    anterior = next((o for o in doc.Objects if hasattr(o, MARCA_PLANILHA)), None)
    if anterior is not None:
        doc.removeObject(anterior.Name)
    planilha = doc.addObject("Spreadsheet::Sheet", "Ocupacao_eletrodutos")
    planilha.addProperty("App::PropertyString", MARCA_PLANILHA, "Rede", "Marca a planilha de ocupação dos eletrodutos")
    setattr(planilha, MARCA_PLANILHA, "Ocupação dos eletrodutos")
    planilha.Label = "Ocupação dos eletrodutos"
    colunas = "ABCDEFGHIJK"
    for linha, valores in enumerate(regras.tabela(dados["eletrodutos"], dados["bandejas"]), start=1):
        for coluna, valor in zip(colunas, valores):
            texto = f"{valor:.1f}" if isinstance(valor, float) else (str(valor) if isinstance(valor, int)
                                                                       else f"'{valor}")
            planilha.set(f"{coluna}{linha}", texto)
    doc.recompute()
    return planilha


def aplicar_diametros(doc, dados):
    """Aumenta o ``Diametro`` dos eletrodutos menores que o mínimo; nunca diminui.

    Returns:
        Lista de (rótulo, de, para).
    """
    trocados = []
    for item in dados["eletrodutos"]:
        if not item["pequeno"] or not item["minimo"]:
            continue
        obj = doc.getObject(item["objeto"])
        if obj is None:
            continue
        propriedade = item.get("propriedade", "Diametro")  # na subida vertical, DiametroEletroduto
        try:
            opcoes = obj.getEnumerationsOfProperty(propriedade)
        except Exception:
            opcoes = None
        if opcoes and item["minimo"] not in opcoes:
            App.Console.PrintWarning(f"{obj.Label}: o diâmetro {item['minimo']} não está na lista do eletroduto.\n")
            continue
        trocados.append((obj.Label, str(getattr(obj, propriedade)), item["minimo"]))
        setattr(obj, propriedade, item["minimo"])
    if trocados:
        doc.recompute()
    return trocados


def rotas_dos_objetos(doc, objetos, resultado=None):
    """Rotas que passam pelos objetos selecionados: pontos (o circuito deles), quadros (todos os
    circuitos dele) e eletrodutos ou eletrocalhas (os circuitos que passam ali). Sem seleção, todas.

    Returns:
        Lista de rotas de ``core.rede.analisar``, cada uma com ``objetos`` (nomes
        internos da infraestrutura, em ordem do quadro aos pontos).
    """
    resultado = resultado or analisar(doc)
    rotas = [dict(r, objetos=[nome for nome, _ in r["infraestrutura"]]) for r in resultado["rotas"]]
    if not objetos:
        return rotas
    rotulos, nomes = {obj.Label for obj in objetos}, {obj.Name for obj in objetos}
    return [r for r in rotas if rotulos & set(r["por_ponto"]) or r["quadro"] in rotulos or nomes & set(r["objetos"])]


def descrever(doc, rota):
    """Texto de uma rota: o circuito e, por ponto, a sequência de eletrodutos e eletrocalhas."""
    titulo = f"{rota['rotulo']} ({rota['quadro']}" + (f", {rota['pavimento']}" if rota.get("pavimento") else "") + ")"
    linhas = [titulo]
    for ponto, trajeto in sorted(rota["por_ponto"].items()):
        passos = [("calha " if tipo == "bandeja" else "") + _rotulo(doc, nome) for nome, tipo in trajeto]
        linhas.append(f"  {rota['quadro']} → " + " → ".join(passos + [ponto]))
    if not rota["por_ponto"]:
        linhas.append("  a rede não chega aos pontos")
    return "\n".join(linhas)


def remover_fios(doc):
    """Apaga a fiação dos eletrodutos e os textos das eletrocalhas (propriedade ``fios_trecho``). Devolve quantos."""
    desenhos = [o for o in doc.Objects if hasattr(o, MARCA_FIOS)]
    for obj in desenhos:
        doc.removeObject(obj.Name)
    return len(desenhos)


def _caixa_do_simbolo(obj):
    """Retângulo do símbolo na planta; sem forma legível, um quadrado em volta do ponto de inserção."""
    try:
        caixa = obj.Shape.BoundBox
        lados = float(caixa.XMin), float(caixa.YMin), float(caixa.XMax), float(caixa.YMax)
        if lados[0] < lados[2] and lados[1] < lados[3]:
            return fiacao_eletroduto.retangulo(*lados)
    except Exception:
        pass
    base = obj.Placement.Base
    return fiacao_eletroduto.retangulo(base.x - LADO_DO_SIMBOLO, base.y - LADO_DO_SIMBOLO,
                                       base.x + LADO_DO_SIMBOLO, base.y + LADO_DO_SIMBOLO)


def _caixa_do_texto(obj):
    altura = getattr(getattr(obj, "ViewObject", None), "FontSize", ALTURA_TEXTO_FIOS)
    altura = float(getattr(altura, "Value", altura))
    giro = getattr(obj.Placement, "Rotation", None)
    angulo = float(giro.toEuler()[0]) if hasattr(giro, "toEuler") else 0.0
    base = obj.Placement.Base
    return fiacao_eletroduto.caixa_do_texto(base.x, base.y, angulo, list(obj.Text), altura)


def _paredes(doc, pav):
    """Linhas das paredes e dos pilares do pavimento na planta: vista de cima, a parede esconde o texto."""
    try:
        paredes = importlib.import_module("freecad.Circuits.services.ambientes_paredes")
        arestas = [aresta for face in paredes.planta_das_paredes(doc, pav) for aresta in face.Edges]
        return [[(v.Point.x, v.Point.y) for v in aresta.Vertexes] for aresta in arestas if len(aresta.Vertexes) == 2]
    except Exception as erro:  # sem a planta das paredes, a fiação só não desvia delas
        App.Console.PrintLog(f"Fiação nos eletrodutos sem as paredes: {erro}\n")
        return []


def _obstaculos(doc):
    """{pavimento: [polígonos]} do que a fiação dos eletrodutos não deve cobrir: os símbolos, a
    identificação deles, a fiação dos pontos, os textos dos eletrodutos (Ø, siglas das peças) e as paredes."""
    por_pavimento = {}

    def incluir(obj, poligono):
        por_pavimento.setdefault(rede._pavimento(doc, obj), []).append(poligono)

    for obj in rede.listar_simbolos(doc):
        incluir(obj, _caixa_do_simbolo(obj))
    for obj in doc.Objects:
        if hasattr(obj, "fiacao_de"):
            incluir(obj, _caixa_do_simbolo(obj))
        elif hasattr(obj, "Text") and (hasattr(obj, "identificacao_de") or hasattr(obj, "rotulo_eletroduto")):
            incluir(obj, _caixa_do_texto(obj))
    for nome in {rede._pavimento(doc, obj) for obj in rede.listar_eletrodutos(doc)}:
        pav = pavimentos.por_nome(doc, nome) if nome else None
        por_pavimento.setdefault(nome, []).extend(_paredes(doc, pav))
    return por_pavimento


def _marcar_e_guardar(doc, obj, dono, rotulo, pav):
    obj.addProperty("App::PropertyString", MARCA_FIOS, "Rede", "Eletroduto ou eletrocalha desta fiação")
    setattr(obj, MARCA_FIOS, dono)
    obj.Label = rotulo
    if pav is not None:
        pavimentos.pasta(doc, pav, "fiacao").addObject(obj)


def _posicao(x, y, z, angulo=0.0):
    return App.Placement(App.Vector(x, y, z), App.Rotation(App.Vector(0, 0, 1), angulo))


def _texto_da_fiacao(doc, anteriores, bloco, pav, z, altura, dono, rotulo, centrado=True):
    """Um texto da fiação; o de antes fica, se é igual."""
    lugar = getattr(pav, "Name", "")
    assinatura = ("texto", bloco, lugar, z, altura, dono, rotulo, centrado)
    if anteriores.igual(*assinatura):
        return
    texto = Draft.make_text(bloco["linhas"], placement=_posicao(bloco["x"], bloco["y"], z, bloco["angulo"]),
                            height=altura)
    if centrado:
        try:
            texto.ViewObject.Justification = "Center"
        except Exception:
            pass
    _marcar_e_guardar(doc, texto, dono, rotulo, pav)
    marcar(texto, *assinatura)


def _desenhar_fiacao(doc, anteriores, item, pav, z, altura):
    """As marcas dos condutores num objeto só e um texto por circuito (número e seção) e por retorno (o comando)."""
    nome = _rotulo(doc, item["dono"])
    for bloco in item["textos"]:
        _texto_da_fiacao(doc, anteriores, bloco, pav, z, altura, item["dono"], f"{bloco['linhas'][0]} {nome}")
    assinatura = ("marcas", item["segmentos"], item["condutores"], getattr(pav, "Name", ""), z, item["dono"], nome)
    if anteriores.igual(*assinatura):
        return
    desenho = doc.addObject("Part::Feature", "Fiacao_eletroduto")
    desenho.Shape = forma_das_primitivas([("linha", *s) for s in item["segmentos"]])
    desenho.Placement = _posicao(0, 0, z)
    desenho.addProperty("App::PropertyString", "Condutores", "Rede", "Condutores que passam no trecho (F, N, R, T)")
    desenho.Condutores = item["condutores"]
    pintar_linha(desenho, COR_SKETCH)
    try:  # sem os vértices, que pareceriam marcas a mais
        desenho.ViewObject.PointSize = 1
        desenho.ViewObject.PointColor = COR_SKETCH
    except Exception:
        pass
    _marcar_e_guardar(doc, desenho, item["dono"], f"Fiação {nome}", pav)
    marcar(desenho, *assinatura)


def identificar_fios(doc, resultado=None, altura=ALTURA_TEXTO_FIOS):
    """Refaz na planta a fiação de cada trecho de eletroduto, trocando só o que mudou (``services.redesenho``):
    as marcas dos condutores separadas por circuito e o número de cada um (``core.fiacao_eletroduto``), e os
    circuitos de cada eletrocalha num texto, na pasta Fiação do pavimento e na cota do piso dele.

    Returns:
        Quantidade de trechos identificados.
    """
    anteriores = Redesenho(doc, [o for o in doc.Objects if hasattr(o, MARCA_FIOS)])
    resultado = resultado or analisar(doc)
    trechos = [t for t in resultado["trechos"] if not t.get("vertical")]  # a subida não tem trecho em planta

    achados = {}  # procurar o pavimento percorre o documento: uma vez por nome

    def pavimento_e_cota(item):
        nome = item["pavimento"]
        if nome not in achados:
            pav = pavimentos.por_nome(doc, nome) if nome else None
            achados[nome] = (pav, pavimentos.elevacao(pav) if pav is not None else 0.0)
        return achados[nome]

    desenhos = fiacao_eletroduto.desenhar(trechos, altura, _obstaculos(doc))
    bandejas_ = regras.identificacao_das_bandejas(trechos, afastamento=1.4 * altura)
    with sem_selecionar():
        for item in desenhos:
            _desenhar_fiacao(doc, anteriores, item, *pavimento_e_cota(item), altura)
        for item in bandejas_:
            bloco = {"linhas": [item["texto"]], "x": item["x"], "y": item["y"], "angulo": item["angulo"]}
            _texto_da_fiacao(doc, anteriores, bloco, *pavimento_e_cota(item), altura, item["dono"],
                             f"Fios {_rotulo(doc, item['dono'])}", centrado=False)
    anteriores.apagar_o_resto()
    recalcular(doc)
    return len(desenhos) + len(bandejas_)


def atualizar_fios(doc):
    """Refaz a fiação dos eletrodutos se ela já está na planta (o circuito ou o eletroduto mudou)."""
    return identificar_fios(doc) if any(hasattr(o, MARCA_FIOS) for o in doc.Objects) else 0
