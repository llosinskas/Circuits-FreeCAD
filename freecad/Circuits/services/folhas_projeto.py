"""Jogo de folhas do projeto num clique: planta de cada pavimento (com a legenda e as notas), diagramas,
detalhes (``services.detalhes``) e quantitativos. As folhas montadas pela bancada são marcadas
(``detalhes.MARCA_CONTEUDO``) e, no clique seguinte, apagadas e montadas de novo, na ordem; as feitas à mão não
mudam (vistas postas à mão numa folha da bancada se perdem)."""
from freecad.Circuits.core import folhas as regras
from freecad.Circuits.services import detalhes, folhas, identificacao, pavimentos, quantitativos
from freecad.Circuits.services import notas as notas_do_projeto
from freecad.Circuits.services import parametros as servico_parametros

MARCAS_DIAGRAMAS = ("quadro_origem", "multifilar_de", "diagrama_gerador", "legenda_unifilar")


def _por_nome(doc, nome):
    return next((o for o in doc.Objects if o.Name == nome or o.Label == nome), None)


def pavimentos_com_desenho(doc):
    """Pavimentos (de baixo para cima) com alguma coisa 2D para a planta."""
    return [p for p in sorted(pavimentos.listar(doc), key=pavimentos.elevacao) if folhas.objetos_2d([p])]


def destaque_do_projeto(doc):
    """{'disciplina', 'fase'} da planilha de parâmetros (em branco valem os padrões do carimbo)."""
    textos = servico_parametros.textos(doc)
    return {"disciplina": textos.get("disciplina", ""), "fase": textos.get("fase", "")}


def espessura_do_projeto(doc):
    """Espessura da linha normal das folhas [mm no papel], dos parâmetros do projeto."""
    return regras.espessura_da_linha(servico_parametros.textos(doc).get("espessura_linha", ""))


def diagramas(doc):
    return [o for o in doc.Objects if any(hasattr(o, m) for m in MARCAS_DIAGRAMAS) and hasattr(o, "Group")]


def montar(doc, formato="A1", plantas=True, com_diagramas=True, com_detalhes=True, com_quantitativos=True,
           disciplina=None, fase=None, espessura=None):
    """Monta (ou refaz) as folhas pedidas.

    ``disciplina`` e ``fase`` (da faixa colorida do carimbo), quando dados, vão para os parâmetros do
    projeto e valem para todas as folhas; ``espessura`` (da linha normal, em mm no papel), também. A espessura
    escolhida numa folha ou num desenho continua nela (``folhas.mantendo_espessuras``).

    Returns:
        {'plantas': [rótulos das folhas], 'diagramas': [...], 'detalhes': [...], 'quantitativos': [...],
         'itens_detalhes': itens de ``detalhes.levantar``}.
    """
    with folhas.mantendo_espessuras(doc):
        return _montar(doc, formato, plantas, com_diagramas, com_detalhes, com_quantitativos,
                       {"disciplina": disciplina, "fase": fase, "espessura_linha": espessura and f"{espessura:g}"})


def _montar(doc, formato, plantas, com_diagramas, com_detalhes, com_quantitativos, parametros):
    resumo = {"plantas": [], "diagramas": [], "detalhes": [], "quantitativos": [], "itens_detalhes": []}
    escolhidos = {chave: valor for chave, valor in parametros.items() if valor}
    if escolhidos:
        servico_parametros.gravar(doc, escolhidos)
    # as folhas da bancada dos tipos pedidos saem e voltam nesta ordem: plantas, diagramas, detalhes, quantitativos
    prefixos = tuple(p for p, pedido in (("planta:", plantas), ("diagramas", com_diagramas), ("detalhes", com_detalhes),
                                         (detalhes.CONTEUDO_QUADRO, com_detalhes),
                                         ("quantitativos", com_quantitativos)) if pedido)
    for folha in list(folhas.listar_folhas(doc)):
        if prefixos and str(getattr(folha, detalhes.MARCA_CONTEUDO, "")).startswith(prefixos):
            detalhes.apagar_folha(doc, folha)
    folhas.renumerar(doc)
    if plantas:  # o eletroduto mais repetido vai para as notas; a planta mostra só os diferentes
        notas_do_projeto.atualizar(doc, criar=True)
        if identificacao.por_fundo_nos_antigos(doc):
            doc.recompute()
    legenda, notas = _por_nome(doc, "Legenda_simbolos"), _por_nome(doc, "Notas_projeto")
    if plantas:
        for pav in pavimentos_com_desenho(doc):
            entradas = [(pav, f"Planta baixa - {pav.Label}", None)]
            entradas += [(obj, rotulo, None) for obj, rotulo in ((legenda, "Legenda"), (notas, "Notas"))
                         if obj is not None]
            resultado = detalhes.distribuir_em_folhas(doc, entradas, f"planta:{pav.Name}",
                                                      f"Planta baixa - {pav.Label}", formato)
            resumo["plantas"] += sorted({f.Label for _, f in resultado if f is not None})
    if com_diagramas:
        lista = diagramas(doc)
        if lista:
            entradas = [(obj, obj.Label.replace("_", " "), None) for obj in lista]
            resultado = detalhes.distribuir_em_folhas(doc, entradas, "diagramas", "Diagramas", formato)
            resumo["diagramas"] = sorted({f.Label for _, f in resultado if f is not None})
    if com_detalhes:
        itens = detalhes.levantar(doc)
        if itens:
            detalhes.desenhar(doc, itens)
            resumo["detalhes"] = detalhes.montar_folhas(doc, itens, formato)
            detalhes.gravar_planilha(doc, itens)
        resumo["itens_detalhes"] = itens
    if com_quantitativos:
        planilha, linhas = quantitativos.gravar_planilha(doc)
        if linhas:
            resultado = detalhes.distribuir_em_folhas(doc, [(planilha, "Quantitativo de materiais", None)],
                                                      "quantitativos", "Quantitativos", formato)
            resumo["quantitativos"] = sorted({f.Label for _, f in resultado if f is not None})
    folhas.atualizar_carimbos(doc)
    doc.recompute()
    return resumo
