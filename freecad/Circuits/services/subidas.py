"""Subidas verticais no documento: criação, edição, símbolos em cada pavimento e materiais
(``core.subidas``, ``objects.subida``)."""
import time

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import subidas as regras
from freecad.Circuits.objects.subida import create_subida
from freecad.Circuits.services import pavimentos

MARCA_SIMBOLO = "subida_planta_de"  # símbolo e texto da subida num pavimento: nome do objeto
ULTIMO_DESENHO = 0.0  # time.monotonic() do último desenhar_2d, para o observador não repetir


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def eh_subida(obj):
    return _tipo(obj) == "SubidaVertical"


def listar(doc):
    return [o for o in doc.Objects if eh_subida(o)]


def da_selecao(objetos):
    """A subida selecionada, ou a dona de um símbolo dela selecionado."""
    for obj in objetos:
        if eh_subida(obj):
            return obj
        dono = getattr(obj, MARCA_SIMBOLO, None)
        if dono:
            alvo = obj.Document.getObject(dono)
            if alvo is not None and eh_subida(alvo):
                return alvo
    return None


def pavimentos_do_projeto(doc):
    """[(nome, cota do piso [mm])] dos pavimentos, de baixo para cima."""
    return [(pav.Label, float(pavimentos.elevacao(pav))) for pav in sorted(pavimentos.listar(doc), key=pavimentos.elevacao)]


def angulo_do_objeto(obj):
    try:
        return float(obj.Placement.Rotation.toEuler()[0])
    except Exception:
        return 0.0


def _rotulo(dados):
    return f"Subida {regras.descricao(dados)} {dados['PavimentoOrigem']} → {dados['PavimentoDestino']}"


def _arrumar(doc, obj):
    """Pavimentos atualizados, o objeto na pasta do tipo do pavimento mais baixo e no piso dele."""
    obj.Pavimentos = regras.pavimentos_em_texto(pavimentos_do_projeto(doc))
    dados = obj.Proxy.dados(obj)
    t = regras.trecho(regras.pavimentos_do_texto(obj.Pavimentos), dados["PavimentoOrigem"], dados["PavimentoDestino"],
                      dados["AlturaSaida"], dados["AlturaChegada"])
    baixo = pavimentos.por_nome(doc, t["papeis"][0]["pavimento"])
    if baixo is not None:
        pasta = pavimentos.pasta(doc, baixo, regras.PASTA_DO_TIPO[dados["Tipo"]])
        if obj not in pasta.Group:
            for pai in list(obj.InList):
                if pai.isDerivedFrom("App::DocumentObjectGroup") and pai is not pasta:
                    pai.removeObject(obj)
            pasta.addObject(obj)
    posicao = App.Placement(obj.Placement)
    posicao.Base = App.Vector(posicao.Base.x, posicao.Base.y, t["base"])
    obj.Placement = posicao
    obj.Label = _rotulo(dados)
    return t


def validar(doc, dados):
    """Confere as entradas antes de criar: devolve o trecho ou levanta ValueError com a explicação."""
    return regras.trecho(pavimentos_do_projeto(doc), dados["PavimentoOrigem"], dados["PavimentoDestino"],
                         dados["AlturaSaida"], dados["AlturaChegada"])


def criar(doc, dados, ponto=None):
    """Cria a subida com as entradas ``dados`` (nomes das propriedades), no ``ponto`` (x, y) se dado."""
    validar(doc, dados)
    obj = create_subida(doc, **dados)
    if ponto is not None:
        obj.Placement = App.Placement(App.Vector(ponto[0], ponto[1], 0.0), App.Rotation())
    _arrumar(doc, obj)
    doc.recompute()
    return obj


def atualizar(doc, obj, dados=None):
    """Muda as entradas (se dadas), mantendo o ponto e o giro, e refaz os símbolos."""
    if dados:
        validar(doc, dados)
        for chave, valor in dados.items():
            if hasattr(obj, chave):
                setattr(obj, chave, valor)
    _arrumar(doc, obj)
    doc.recompute()
    desenhar_2d(doc, obj)
    return obj


def _remover_simbolos(doc, obj):
    for o in [o for o in doc.Objects if getattr(o, MARCA_SIMBOLO, None) == obj.Name]:
        if doc.getObject(o.Name) is not None:
            doc.removeObject(o.Name)


def _figura(doc, rotulo, desenho, origem, dono):
    """Part::Feature com as linhas e os círculos de ``desenho`` e um texto Draft por rótulo."""
    arestas = [Part.makeLine(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0))
               for x1, y1, x2, y2 in desenho["linhas"] if (x1, y1) != (x2, y2)]
    arestas += [Part.makeCircle(r, App.Vector(cx, cy, 0)) for cx, cy, r in desenho["circulos"]]
    figura = doc.addObject("Part::Feature", "Subida_planta")
    figura.Label = rotulo
    figura.Shape = Part.makeCompound(arestas) if arestas else Part.Shape()
    figura.Placement = App.Placement(origem, App.Rotation())
    objetos = [figura]
    for x, y, conteudo, altura, angulo in desenho["textos"]:
        objetos.append(Draft.make_text([conteudo], placement=App.Placement(origem + App.Vector(x, y, 0),
                                                                           App.Rotation(App.Vector(0, 0, 1), angulo)),
                                       height=altura))
    for o in objetos:
        o.addProperty("App::PropertyString", MARCA_SIMBOLO, "Subida", "Subida vertical deste símbolo")
        setattr(o, MARCA_SIMBOLO, dono)
    return objetos


def desenhar_2d(doc, obj):
    """Recria o símbolo e o texto da subida em cada pavimento que ela toca, no ponto dela e no piso
    do pavimento, na pasta do tipo (Eletrodutos, Bandejas e leitos ou Busway e medição).

    Returns:
        Quantidade de símbolos.
    """
    global ULTIMO_DESENHO
    _remover_simbolos(doc, obj)
    try:
        t = obj.Proxy.trecho(obj)
    except ValueError:
        ULTIMO_DESENHO = time.monotonic()
        return 0
    dados = obj.Proxy.dados(obj)
    xy, angulo = obj.Placement.Base, angulo_do_objeto(obj)
    quantidade = 0
    for papel in t["papeis"]:
        pav = pavimentos.por_nome(doc, papel["pavimento"])
        cota = pavimentos.elevacao(pav) if pav is not None else papel["cota"]
        desenho = regras.simbolo(dados, papel, t["comprimento"], angulo)
        objetos = _figura(doc, f"{obj.Label} - {papel['pavimento']}", desenho, App.Vector(xy.x, xy.y, cota), obj.Name)
        if pav is not None:
            pasta = pavimentos.pasta(doc, pav, regras.PASTA_DO_TIPO[dados["Tipo"]])
            for o in objetos:
                pasta.addObject(o)
        quantidade += 1
    doc.recompute()
    ULTIMO_DESENHO = time.monotonic()
    return quantidade


def materiais(doc):
    """(verticais de eletroduto [{'diametro', 'comprimento' m, 'pavimento'}], [(pavimento, componentes)])
    das subidas, no pavimento mais baixo de cada uma, para ``services.quantitativos``."""
    verticais, componentes = [], []
    for obj in listar(doc):
        try:
            t = obj.Proxy.trecho(obj)
        except ValueError:
            continue
        pav = t["papeis"][0]["pavimento"]
        tubos, itens = regras.materiais(obj.Proxy.dados(obj), t)
        verticais += [dict(v, pavimento=pav) for v in tubos]
        if itens:
            componentes.append((pav, itens))
    return verticais, componentes


def ligacoes(doc, com_eletrocalhas=True):
    """Subidas de eletroduto (e de eletrocalha, com ``com_eletrocalhas``) como ligações entre pavimentos
    para a rede dos circuitos (``core.subidas.ligacao``); o busway fica de fora."""
    lista = []
    for obj in listar(doc):
        try:
            t = obj.Proxy.trecho(obj)
            dados = obj.Proxy.dados(obj)
        except Exception:
            continue
        if dados["Tipo"] == regras.ELETROCALHA and not com_eletrocalhas:
            continue
        lig = regras.ligacao(dados, t, (obj.Placement.Base.x, obj.Placement.Base.y), obj.Name)
        if lig is not None:
            lista.append(lig)
    return lista


def pontos_por_pavimento(doc):
    """{pavimento: [(x, y)]} das subidas de eletroduto e de eletrocalha em cada pavimento que tocam: a
    ponta de eletroduto ou o terminal de eletrocalha ali chega à subida (não é ponta solta nem prumada)."""
    resultado = {}
    for lig in ligacoes(doc):
        for pavimento, ponto, _ in lig["pontos"]:
            resultado.setdefault(pavimento, []).append(ponto)
    return resultado
