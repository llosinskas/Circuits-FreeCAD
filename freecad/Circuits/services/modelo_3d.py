"""Modelo 3D completo num botão só: caixas, eletrodutos, eletrocalhas e suportes."""
from freecad.Circuits.services import bandejas, caixas_3d, eletrodutos, eletrodutos_planta, rede, spda, verticais


def gerar_tudo(doc):
    """Gera (ou refaz) todo o modelo 3D do projeto.

    - uma caixa de passagem em cada derivação embutida sem caixa, como na obra;
    - caixas de todos os símbolos e das tomadas TUG antigas (``caixas_3d``):
      tomadas dentro da parede, atrás do ponto de inserção;
    - tubos de todos os eletrodutos, inclusive as linhas do Draft marcadas, de caixa a caixa;
    - eletrocalhas e leitos com as curvas, tês e reduções, e os suportes;
    - prumadas entre pavimentos, atravessando a laje;
    - cabos dos condutores do SPDA marcados (o anel enterrado).

    Returns:
        {'caixas', 'eletrodutos', 'bandejas', 'suportes', 'prumadas', 'spda', 'passagens' (caixas criadas)}: quantidades geradas.
    """
    with eletrodutos_planta.em_lote(atualizado=False):  # a atualização automática não refaz tudo no meio
        return _gerar_tudo(doc)


def _gerar_tudo(doc):
    feito = {"caixas": 0, "eletrodutos": 0, "bandejas": 0, "suportes": 0, "prumadas": 0, "passagens": 0}
    caminhos = rede.listar_eletrodutos(doc)
    if caminhos:
        feito["passagens"] = eletrodutos_planta.criar_caixas(doc)
        if feito["passagens"]:
            eletrodutos_planta.anotar_de_novo(doc)
    objetos, em_sketch = caixas_3d.listar_alvos(doc)
    if objetos or em_sketch:
        feito["caixas"] = caixas_3d.gerar_caixas(doc, objetos, em_sketch)
    if caminhos:
        feito["eletrodutos"] = eletrodutos.gerar_tubos(doc, caminhos)
    if bandejas.listar(doc):
        feito["bandejas"] = bandejas.gerar_3d(doc)
        feito["suportes"] = sum(bandejas.gerar_suportes(doc).values())
    feito["prumadas"] = verticais.gerar_3d_prumadas(doc)
    feito["spda"] = spda.gerar_3d_condutores(doc)
    return feito
