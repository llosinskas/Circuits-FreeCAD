"""Legenda dos símbolos usados na planta, cada um na cor em que está desenhado."""
import Draft
import FreeCAD as App

from freecad.Circuits.core import caixa_combinada, simbolos
from freecad.Circuits.objects.ponto import TAMANHO_PADRAO, forma_das_primitivas
from freecad.Circuits.objects.switch import secoes_do
from freecad.Circuits.services.estilo import COR_SKETCH, pintar_linha

NOME_GRUPO = "Legenda_simbolos"
MARGEM = 1000.0  # mm entre a planta e a legenda


def simbolos_usados(doc):
    """Chaves do catálogo presentes no documento, na ordem do catálogo."""
    usados = {
        obj.Simbolo for obj in doc.Objects
        if getattr(getattr(obj, "Proxy", None), "Type", "") == "Ponto"
    }
    return [chave for chave in simbolos.CATALOGO if chave in usados]


def interruptores_usados(doc):
    """[(tipo, seções)] dos interruptores do documento, na ordem Simples, Paralelo, Intermediário."""
    usados = {
        (str(obj.Tipo), secoes_do(obj)) for obj in doc.Objects
        if getattr(getattr(obj, "Proxy", None), "Type", "") == "Switch"
    }
    return [par for tipo in simbolos.INTERRUPTORES for par in sorted(usados) if par[0] == tipo]


def tensoes_usadas(doc):
    """Tensões que dão cor aos símbolos da planta (os com a cor automática desligada não contam)."""
    return {
        simbolos.tensao_do_simbolo(str(getattr(obj, "Simbolo", "")), getattr(obj, "Tensao", ""))
        for obj in doc.Objects
        if getattr(getattr(obj, "Proxy", None), "Type", "") in ("Ponto", "Outlet") and getattr(obj, "CorPorTensao", False)
    } - {None}


def _volts(obj):
    return simbolos.tensao_do_simbolo(str(getattr(obj, "Simbolo", "")), getattr(obj, "Tensao", ""))


def _cor_na_planta(obj):
    """Cor da linha do objeto; sem vista, a da tensão (None se ele não tem cor pela tensão)."""
    cor = getattr(getattr(obj, "ViewObject", None), "LineColor", None)
    if cor is not None:
        return tuple(round(float(c), 2) for c in cor[:3])
    volts = _volts(obj)
    return simbolos.cor_da_tensao(volts) if volts and getattr(obj, "CorPorTensao", False) else None


def _cores_do_simbolo(doc, chave):
    """[(cor, sufixo do texto, alturas [mm])] do símbolo na planta: uma linha da legenda por cor, da menor à maior tensão.

    O sufixo diz as tensões de cada cor e só aparece quando o símbolo está em mais de uma cor.
    """
    tensoes, alturas = {}, {}
    for obj in doc.Objects:
        if getattr(getattr(obj, "Proxy", None), "Type", "") == "Ponto" and obj.Simbolo == chave:
            cor = _cor_na_planta(obj)
            tensoes.setdefault(cor, set()).add(_volts(obj) or 0)
            altura = getattr(obj, "Altura3D", None)
            alturas.setdefault(cor, []).extend([] if altura is None else [float(getattr(altura, "Value", altura))])
    cores = sorted(tensoes.items(), key=lambda par: (min(par[1]), str(par[0])))
    if len(cores) == 1:
        return [(cores[0][0], "", alturas[cores[0][0]])]
    return [(cor, f" ({' e '.join(str(v) for v in sorted(volts))} V)" if min(volts) else "", alturas[cor])
            for cor, volts in cores]


def _cor_do_primeiro(objetos):
    return next((_cor_na_planta(obj) for obj in objetos), None)


def _com_cor(itens, cor=None):
    return [(*item, cor) for item in itens]


def itens_da_legenda(doc, tamanho=TAMANHO_PADRAO):
    """Linhas da legenda: (nome do objeto, primitivas do desenho, texto, cor), pontos e depois interruptores.

    A cor é a do símbolo na planta (None: a padrão do FreeCAD). O símbolo usado em mais de uma cor
    (a mesma tomada em 127 e 220 V) tem uma linha para cada.
    """
    itens = []
    for chave in simbolos_usados(doc):
        dados = simbolos.CATALOGO[chave]
        for cor, sufixo, alturas in _cores_do_simbolo(doc, chave):
            texto = f"{dados['legenda']} - {simbolos.dica_da_tomada(chave, alturas)}{sufixo}"
            desenho = simbolos.geometria(chave, tamanho)
            if chave in simbolos.LUZES:  # com dados de exemplo; a coluna do símbolo tem 2 tamanhos de largura
                largura = simbolos.borda_da_luz(chave, 2.0)
                desenho = simbolos.geometria_luz(min(1.4, 1.8 / largura) * tamanho, "100", "1", "a", simbolo=chave)
            itens.append((chave, desenho, texto, cor))
    for tipo, secoes in interruptores_usados(doc):
        legenda, dica = simbolos.INTERRUPTORES[tipo]
        chave = "interruptor_" + {"Simples": "simples", "Paralelo": "paralelo"}.get(tipo, "intermediario")
        if secoes > 1:
            chave, legenda = f"{chave}_{secoes}", simbolos.com_secoes(legenda, secoes)
            dica += ", um interruptor por parte do círculo"
        itens.append((chave, simbolos.geometria_interruptor(tipo, tamanho, secoes)
                      + simbolos.sigla_interruptor(tipo, tamanho), f"{legenda} - {dica}",
                      _cor_do_primeiro(o for o in doc.Objects if str(getattr(o, "Tipo", "")) == tipo and secoes_do(o) == secoes
                                       and getattr(getattr(o, "Proxy", None), "Type", "") == "Switch")))
    combinados = [o for o in doc.Objects if getattr(getattr(o, "Proxy", None), "Type", "") == "Switch" and caixa_combinada.tomadas_da_caixa(o)]
    if combinados:
        itens.append((*caixa_combinada.item_de_legenda(tamanho), _cor_do_primeiro(combinados)))
    for volts in sorted(tensoes_usadas(doc)):
        itens += _com_cor(simbolos.itens_de_legenda_tensao([volts], tamanho), simbolos.cor_da_tensao(volts))
    return (itens + _itens_de_eletrodutos(doc, tamanho) + _itens_de_spda(doc, tamanho)
            + _com_cor(_itens_de_fiacao(doc, tamanho), COR_SKETCH) + _com_cor(_itens_de_verticais(doc, tamanho)))


def _itens_de_spda(doc, tamanho):
    """Tipos de linha dos condutores do SPDA marcados (captação, descida, anel, equipotencialização)."""
    from freecad.Circuits.core import spda as regras_spda
    from freecad.Circuits.services import spda
    itens = []
    for funcao in regras_spda.FUNCOES_CONDUTOR:
        for chata in (True, False):  # a barra chata de alumínio e o cabo, cada um na sua cor
            condutores = [o for o in spda.listar_condutores(doc) if str(o.FuncaoSPDA) == funcao
                          and regras_spda.eh_barra(funcao, str(o.MaterialSPDA)) == chata]
            if condutores:
                itens += _com_cor(regras_spda.itens_de_legenda({funcao}, tamanho, chata), _cor_do_primeiro(condutores))
    return itens


def _itens_de_eletrodutos(doc, tamanho):
    """Tipos de linha dos eletrodutos usados: teto (cheia), piso (pontilhada), aparente (traço e ponto)."""
    from freecad.Circuits.core import pecas_eletroduto
    from freecad.Circuits.services import eletrodutos_planta
    try:
        usadas = eletrodutos_planta.instalacoes_usadas(doc)  # {instalação: primeiro eletroduto}
    except Exception as erro:
        App.Console.PrintWarning(f"Legenda sem os eletrodutos: {erro}\n")
        return []
    return [linha for instalacao in pecas_eletroduto.INSTALACOES if instalacao in usadas
            for linha in _com_cor(pecas_eletroduto.itens_de_legenda({instalacao}, tamanho),
                                  _cor_do_primeiro([usadas[instalacao]]))]


def _itens_de_fiacao(doc, tamanho):
    """Marcas dos condutores (fase, neutro, retorno, terra) da fiação desenhada nos pontos e nos eletrodutos."""
    from freecad.Circuits.core.simbologia import itens_de_legenda_fiacao, lista_de_condutores
    usados, nos_eletrodutos = set(), False
    for obj in doc.Objects:
        if hasattr(obj, "fiacao_de"):
            usados.update(lista_de_condutores(getattr(obj, "Condutores", "") or "F+N+T"))
        elif hasattr(obj, "fios_trecho") and hasattr(obj, "Condutores"):
            usados.update(lista_de_condutores(obj.Condutores))
            nos_eletrodutos = True
    return itens_de_legenda_fiacao(usados, tamanho, nos_eletrodutos)


def _itens_de_verticais(doc, tamanho):
    """Tipos de subida, descida e prumada usados (``core.verticais.itens_de_legenda``)."""
    from freecad.Circuits.core import verticais as regras_verticais
    from freecad.Circuits.services import verticais  # aqui, porque verticais também usa a legenda
    try:
        itens = verticais.coletar(doc)
    except Exception as erro:  # sem rede legível, a legenda sai só com os símbolos
        App.Console.PrintWarning(f"Legenda sem as verticais: {erro}\n")
        itens = []
    return regras_verticais.itens_de_legenda(itens + _itens_das_subidas(doc), tamanho * 1.5)


def _itens_das_subidas(doc):
    """Níveis das subidas verticais (sobe pelo teto, passa, chega pelo piso), no formato de ``core.verticais``;
    o busway tem o mesmo desenho da eletrocalha."""
    from freecad.Circuits.core import subidas as regras_subidas
    from freecad.Circuits.services import subidas
    itens = []
    for obj in subidas.listar(doc):
        try:
            t = obj.Proxy.trecho(obj)
        except ValueError:
            continue
        tipo = "eletroduto" if obj.Proxy.dados(obj)["Tipo"] == regras_subidas.ELETRODUTO else "eletrocalha"
        itens += [{"tipo": tipo, "nivel": p["nivel"], "sentido": p["sentido"]} for p in t["papeis"]]
    return itens


def _canto_livre(doc):
    """Ponto à direita de todos os pontos elétricos, alinhado ao topo deles."""
    x_max, y_max = None, None
    for obj in doc.Objects:
        if getattr(getattr(obj, "Proxy", None), "Type", "") not in ("Ponto", "Switch"):
            continue
        base = obj.Placement.Base
        x_max = base.x if x_max is None else max(x_max, base.x)
        y_max = base.y if y_max is None else max(y_max, base.y)
    if x_max is None:
        return App.Vector(0, 0, 0)
    return App.Vector(x_max + MARGEM, y_max, 0)


def gerar_legenda(doc, tamanho=TAMANHO_PADRAO):
    """Recria o grupo com um símbolo e uma descrição por tipo de ponto usado.

    Returns:
        Quantidade de linhas da legenda (0 se não há pontos na planta).
    """
    itens = itens_da_legenda(doc, tamanho)
    anterior = doc.getObject(NOME_GRUPO)
    posicao = _canto_livre(doc)
    if anterior:
        if anterior.Group:
            posicao = anterior.Group[0].Placement.Base  # mantém onde o usuário deixou
        anterior.removeObjectsFromDocument()
        doc.removeObject(NOME_GRUPO)
    if not itens:
        doc.recompute()
        return 0

    grupo = doc.addObject("App::DocumentObjectGroup", NOME_GRUPO)
    grupo.Label = "Legenda"
    passo = tamanho * 2.0
    altura_texto = tamanho * 0.6

    titulo = Draft.make_text("LEGENDA", placement=App.Placement(posicao, App.Rotation()), height=altura_texto * 1.2)
    grupo.addObject(titulo)

    for indice, (chave, primitivas, descricao, cor) in enumerate(itens, start=1):
        xmin, ymin, xmax, ymax = simbolos.limites_de(primitivas)
        linha = posicao + App.Vector(0, -indice * passo, 0)

        desenho = doc.addObject("Part::Feature", f"Legenda_{chave}")
        desenho.Shape = forma_das_primitivas(primitivas)
        # Alinha a borda esquerda e o meio do símbolo com a linha do texto.
        encaixe = linha + App.Vector(-xmin, altura_texto / 2 - (ymin + ymax) / 2, 0)
        desenho.Placement = App.Placement(encaixe, App.Rotation())
        if cor is not None and pintar_linha(desenho, cor) and hasattr(desenho.ViewObject, "PointColor"):
            desenho.ViewObject.PointColor = cor  # os vértices apareciam pretos sobre as linhas tracejadas
        grupo.addObject(desenho)

        texto = Draft.make_text(
            descricao,
            placement=App.Placement(linha + App.Vector(tamanho * 2.0, 0, 0), App.Rotation()),
            height=altura_texto,
        )
        grupo.addObject(texto)

    doc.recompute()
    return len(itens)
