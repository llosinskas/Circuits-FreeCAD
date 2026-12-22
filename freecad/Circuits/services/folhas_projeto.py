"""Jogo de folhas do projeto num clique: planta de cada pavimento (com a legenda e as notas), diagramas,
detalhes (``services.detalhes``) e quantitativos. As folhas montadas pela bancada são marcadas
(``detalhes.MARCA_CONTEUDO``) e, no clique seguinte, apagadas e montadas de novo, na ordem; as feitas à mão não
mudam (vistas postas à mão numa folha da bancada se perdem)."""
from freecad.Circuits.services import detalhes, folhas, pavimentos, quantitativos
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


def diagramas(doc):
    return [o for o in doc.Objects if any(hasattr(o, m) for m in MARCAS_DIAGRAMAS) and hasattr(o, "Group")]


def montar(doc, formato="A1", plantas=True, com_diagramas=True, com_detalhes=True, com_quantitativos=True,
           disciplina=None, fase=None):
    """Monta (ou refaz) as folhas pedidas.

    ``disciplina`` e ``fase`` (da faixa colorida do carimbo), quando dados, vão para os parâmetros do
    projeto e valem para todas as folhas.

    Returns:
        {'plantas': [rótulos das folhas], 'diagramas': [...], 'detalhes': [...], 'quantitativos': [...],
         'itens_detalhes': itens de ``detalhes.levantar``}.
    """
    resumo = {"plantas": [], "diagramas": [], "detalhes": [], "quantitativos": [], "itens_detalhes": []}
    destaque = {chave: valor for chave, valor in (("disciplina", disciplina), ("fase", fase)) if valor}
    if destaque:
        servico_parametros.gravar(doc, destaque)
    # as folhas da bancada dos tipos pedidos saem e voltam nesta ordem: plantas, diagramas, detalhes, quantitativos
    prefixos = tuple(p for p, pedido in (("planta:", plantas), ("diagramas", com_diagramas), ("detalhes", com_detalhes),
                                         (detalhes.CONTEUDO_QUADRO, com_detalhes),
                                         ("quantitativos", com_quantitativos)) if pedido)
    for folha in list(folhas.listar_folhas(doc)):
        if prefixos and str(getattr(folha, detalhes.MARCA_CONTEUDO, "")).startswith(prefixos):
            detalhes.apagar_folha(doc, folha)
    folhas.renumerar(doc)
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
