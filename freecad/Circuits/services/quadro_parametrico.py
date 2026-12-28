"""Quadro paramétrico: o símbolo do quadro, a planilha dele, o 3D e o detalhe andam juntos.

Uma propriedade ``Quadro...`` mudada no símbolo vai para a planilha; uma célula mudada na planilha vai para o
símbolo; nos dois casos o quadro 3D, o detalhe e a folha dele, **se já existem**, são refeitos. Quem chama
sozinho é ``UI.observador_quadros``.
"""
import FreeCAD as App

from freecad.Circuits.core import quadro_3d as regras_3d
from freecad.Circuits.core import quadro_parametrico as regras
from freecad.Circuits.services import detalhes, eletrodutos_planta, folhas, pavimentos, planilhas, quadro_3d, \
    quadro_cargas, visibilidade_3d

PROPRIEDADES = regras.PROPRIEDADES
RESUMO, AVISOS, ASSINATURA = "QuadroResumo", "QuadroAvisos", "QuadroAssinatura"
TIPOS = {"opcao": "App::PropertyEnumeration", "inteiro": "App::PropertyInteger", "medida": "App::PropertyLength",
         "sim": "App::PropertyBool", "texto": "App::PropertyString"}
ATUALIZANDO = False  # as mudanças feitas aqui não voltam para o observador


def eh_simbolo(obj):
    return hasattr(obj, "Planilha") and quadro_3d.eh_quadro_com_planilha(obj.Document, obj)


def quadro_da_folha(obj):
    """Nome da planilha do quadro, se o objeto é ela ou a planilha de circuitos dela; senão None."""
    if hasattr(obj, "quadro"):
        return obj.Name
    return getattr(obj, "circuitos_de", None) or None


def garantir(simbolo):
    """Cria no símbolo as propriedades que faltam. Devolve True se criou alguma."""
    criou = False
    for e in regras.ENTRADAS:
        if not hasattr(simbolo, e["propriedade"]):
            simbolo.addProperty(TIPOS[e["tipo"]], e["propriedade"], regras.GRUPO, e["dica"])
            if e["opcoes"]:
                setattr(simbolo, e["propriedade"], list(e["opcoes"]))
            criou = True
    for nome, tipo, dica, modo in (
            (RESUMO, "App::PropertyString", "Caixa e módulos do quadro montado", 1),
            (AVISOS, "App::PropertyStringList", "Avisos da montagem", 1),
            (ASSINATURA, "App::PropertyString", "Dados com que o 3D e o detalhe foram feitos", 2)):
        if not hasattr(simbolo, nome):
            simbolo.addProperty(tipo, nome, regras.GRUPO, dica)
            simbolo.setEditorMode(nome, modo)
            criou = True
    return criou


def _da_planilha(folha):
    return regras.valores(planilhas.ler_quadro(folha), quadro_3d.ler_config(folha),
                          quadro_cargas.reservas_do_quadro(folha)["existentes"])


def _do_simbolo(simbolo):
    return {e["propriedade"]: getattr(getattr(simbolo, e["propriedade"]), "Value", getattr(simbolo, e["propriedade"]))
            for e in regras.ENTRADAS}


def _gravar(obj, nome, valor):
    atual = getattr(obj, nome)
    if getattr(atual, "Value", atual) != valor:
        setattr(obj, nome, valor)


def _para_o_simbolo(simbolo, folha):
    garantir(simbolo)
    for nome, valor in _da_planilha(folha).items():
        _gravar(simbolo, nome, valor)


def _para_a_planilha(simbolo, folha):
    if garantir(simbolo):  # propriedades novas ainda sem valor: a planilha manda
        return
    mudou = regras.mudancas(_da_planilha(folha), _do_simbolo(simbolo))
    if mudou["config"]:
        quadro_3d.gravar_config(folha, dict(quadro_3d.ler_config(folha), **mudou["config"]))
    if mudou["campos"]:
        planilhas.completar_cabecalho_quadro(folha)
        for campo, valor in mudou["campos"].items():
            folha.set(planilhas.celula_do_campo(folha, campo), valor)
        folha.recompute()
    if mudou["reservas"] is not None:
        quadro_cargas.definir_reservas(folha, mudou["reservas"])


def sem_propriedades(obj):
    return eh_simbolo(obj) and not hasattr(obj, RESUMO)


def _montagem(simbolo, folha):
    """Grava o resumo e os avisos no símbolo; devolve a assinatura dos dados."""
    quadro, circuitos = quadro_3d.dados_do_quadro(folha)
    config = quadro_3d.ler_config(folha)
    modelo = regras_3d.montar(quadro, circuitos, config)
    _gravar(simbolo, RESUMO, regras.resumo(modelo))
    _gravar(simbolo, AVISOS, list(modelo["avisos"]))
    return regras.assinatura(quadro, circuitos, config)


def sincronizar(simbolo):
    """Põe no símbolo os valores da planilha, sem refazer o 3D nem o detalhe (quadro de projeto antigo)."""
    global ATUALIZANDO
    folha = quadro_3d.planilha_do_simbolo(simbolo.Document, simbolo)
    if folha is None:
        return
    antes, ATUALIZANDO = ATUALIZANDO, True
    try:
        _para_o_simbolo(simbolo, folha)
        _gravar(simbolo, ASSINATURA, _montagem(simbolo, folha))
    finally:
        ATUALIZANDO = antes


def _refazer(doc, simbolo, folha):
    """O que depende do quadro e já existe: 3D (e os eletrodutos que chegam nele), detalhe e folha."""
    codigo = _montagem(simbolo, folha)
    if getattr(simbolo, ASSINATURA) == codigo:
        return False
    conjunto = doc.getObject(f"{simbolo.Name}_3D")
    if conjunto is not None:
        anterior = getattr(conjunto, "Dimensoes", "")
        with visibilidade_3d.manter(doc):
            novo = quadro_3d.gerar(doc, simbolo)
        if anterior != novo.Dimensoes and eletrodutos_planta.ja_desenhados(doc)[0]:
            eletrodutos_planta.atualizar_depois_de_editar(doc, planta=False)  # os tubos param na parede da caixa
    detalhe = detalhes.refazer_quadro(doc, folha)
    if detalhe is not None:
        paginas = {f.Name: f for f, _ in detalhes._vistas_do_detalhe(doc, detalhe)}
        if paginas:
            folhas.atualizar(doc, list(paginas.values()))
    _gravar(simbolo, ASSINATURA, codigo)
    return True


def atualizar(doc, simbolos, quadros, desfazendo=False):
    """Leva as mudanças de um lado ao outro e refaz o que depende delas.

    Args:
        simbolos: nomes dos símbolos com alguma propriedade ``Quadro...`` mudada.
        quadros: nomes das planilhas de quadro mudadas (elas ou a de circuitos).
        desfazendo: a mudança veio do Desfazer ou do Refazer. A planilha manda, e nada é gravado como passo novo,
            senão o Desfazer seguinte desfaria a própria atualização.
    Returns:
        Quantos quadros foram refeitos.
    """
    global ATUALIZANDO
    alvos = [o for o in doc.Objects if getattr(o, "Planilha", "") and eh_simbolo(o)
             and (o.Name in simbolos or o.Planilha in quadros)]
    if not alvos or ATUALIZANDO:
        return 0
    feitos, ATUALIZANDO = 0, True
    if not desfazendo:
        doc.openTransaction("Atualizar o quadro")
    try:
        for simbolo in alvos:
            folha = quadro_3d.planilha_do_simbolo(doc, simbolo)
            if simbolo.Name in simbolos and not desfazendo:
                _para_a_planilha(simbolo, folha)
            _para_o_simbolo(simbolo, folha)
            feitos += _refazer(doc, simbolo, folha)
        doc.recompute()
        if not desfazendo:
            doc.commitTransaction()
    except Exception:
        if not desfazendo:
            doc.abortTransaction()
        raise
    finally:
        ATUALIZANDO = False
    return feitos


def reposicionar(doc, simbolo):
    """Leva o quadro 3D para onde o símbolo está."""
    conjunto = doc.getObject(f"{simbolo.Name}_3D")
    if conjunto is not None and hasattr(conjunto, quadro_3d.MARCA):
        base = simbolo.Placement.Base
        lugar = App.Placement(App.Vector(base.x, base.y, pavimentos.cota_3d(doc, simbolo)), simbolo.Placement.Rotation)
        if not conjunto.Placement.isSame(lugar, 1e-6):
            conjunto.Placement = lugar
