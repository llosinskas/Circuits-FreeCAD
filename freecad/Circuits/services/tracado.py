"""Fiação automática no documento: traça os eletrodutos do quadro aos pontos (``core.tracado``),
completa a rede (caixas de passagem, rótulos, descidas), ajusta os diâmetros pela ocupação e
desenha a fiação de cada trecho."""
import Draft
import FreeCAD as App

from freecad.Circuits.core import pecas_eletroduto as regras_pecas
from freecad.Circuits.core import tracado as regras
from freecad.Circuits.services import eletrodutos, eletrodutos_planta, fiacao_planta, parametros, pavimentos, rede, roteamento

MARCA = "tracado_automatico"
INSTALACAO = {regras.TETO: regras_pecas.TETO, regras.PISO: regras_pecas.PISO}


def automaticos(doc, nomes_pavimentos=None):
    """Eletrodutos criados pela fiação automática (nos pavimentos dados, ou em todos)."""
    return [obj for obj in doc.Objects if hasattr(obj, MARCA)
            and (nomes_pavimentos is None or rede._pavimento(doc, obj) in nomes_pavimentos)]


def remover(doc, nomes_pavimentos=None):
    """Apaga os eletrodutos da fiação automática anterior (com o 3D deles). Devolve quantos."""
    alvos = automaticos(doc, nomes_pavimentos)
    for obj in alvos:
        tubo = doc.getObject(f"{obj.Name}_3D")
        if tubo is not None:
            doc.removeObject(tubo.Name)
        doc.removeObject(obj.Name)
    return len(alvos)


def pavimentos_da_selecao(doc, selecao):
    """Nomes dos pavimentos dos símbolos (ou dos próprios pavimentos e das pastas deles) selecionados."""
    nomes = set()
    for obj in selecao or ():
        if pavimentos.eh_pavimento(obj):
            nomes.add(obj.Label)
            continue
        pav = pavimentos.pavimento_do_objeto(doc, obj)
        if pav is None:
            pai = next((p for p in getattr(obj, "InList", ()) if pavimentos.eh_pavimento(p)), None)
            pav = pai
        if pav is not None:
            nomes.add(pav.Label)
    return nomes


def _rotulo(doc, ident):
    obj = doc.getObject(ident) if ident else None
    return obj.Label if obj is not None else "rede"


def _criar_eletroduto(doc, trecho, z, pav, diametro, tipo, material, do_projeto):
    pontos = [App.Vector(x, y, z) for x, y in trecho["pontos"]]
    obj = Draft.make_wire(pontos, closed=False, face=False)
    obj.Label = f"Eletroduto {_rotulo(doc, trecho['de'])} - {_rotulo(doc, trecho['ate'])}"
    obj.addProperty("App::PropertyString", MARCA, "Conduit", "Criado pela fiação automática (refeito a cada uso)")
    setattr(obj, MARCA, f"{trecho['de'] or 'rede'} -> {trecho['ate']}")
    eletrodutos._preparar_caminho(obj)  # já com Diametro e Altura3D: vai para a pasta Eletrodutos
    pavimentos.arquivar(doc, obj, pav)
    if material is None:
        material = do_projeto["eletroduto_piso" if INSTALACAO[trecho["instalacao"]] == regras_pecas.PISO
                              else "eletroduto_teto"]
    eletrodutos_planta.marcar(doc, [obj], diametro, tipo, material, INSTALACAO[trecho["instalacao"]], pavimento=pav)
    return obj


def tracar(doc, nomes_pavimentos=None, diametro="3/4", tipo="Flexível", material=None, ajustar_diametros=True,
           fios=True):
    """Fiação automática dos pavimentos dados (ou de todos com pontos).

    ``material``: None usa os do projeto (parâmetros ``eletroduto_teto`` e ``eletroduto_piso``).

    Refaz os eletrodutos da fiação automática anterior desses pavimentos; os desenhados à mão ficam
    e entram na árvore (``core.tracado``). Depois: caixas de passagem nas derivações, diâmetro e siglas
    na planta, descidas entre alturas, diâmetro aumentado pela taxa de ocupação (só nos automáticos) e
    a fiação de cada trecho (``roteamento.identificar_fios``).

    Returns:
        {'eletrodutos': [nomes], 'resumo': ``core.tracado.resumo``, 'removidos', 'ja_ligadas',
         'caixas', 'textos', 'diametros': [(rótulo, de, para)], 'fios', 'pavimentos': [nomes], 'avisos'}.
    """
    with eletrodutos_planta.em_lote():  # o que depende dos eletrodutos é refeito aqui, uma vez só
        return _tracar(doc, nomes_pavimentos, diametro, tipo, material, ajustar_diametros, fios)


def _tracar(doc, nomes_pavimentos, diametro, tipo, material, ajustar_diametros, fios):
    caixas = rede.listar_caixas(doc)
    do_projeto = parametros.ler(doc)
    nomes = set(nomes_pavimentos) if nomes_pavimentos else {c["pavimento"] for c in caixas}
    avisos = []
    if "" in nomes:
        nomes.discard("")
        if any(c["pavimento"] == "" for c in caixas):
            avisos.append("símbolos fora de um pavimento ficaram sem eletroduto: use Definir pavimento")
    removidos = remover(doc, nomes)
    manuais = [o for o in rede.listar_eletrodutos(doc) if not hasattr(o, MARCA) and hasattr(o, "Points")]
    criados, trechos, ja_ligadas = [], [], 0
    for nome in sorted(nomes):
        pav = pavimentos.por_nome(doc, nome)
        if pav is None:
            continue
        do_pav = [c for c in caixas if c["pavimento"] == nome]
        linhas = [rede._pontos(o) for o in manuais if rede._pavimento(doc, o) == nome]
        resultado = regras.tracar(do_pav, linhas)
        avisos += [f"{nome}: {a}" for a in resultado["avisos"]]
        ja_ligadas += len(resultado["ja_ligadas"])
        z = pavimentos.elevacao(pav)
        for trecho in resultado["trechos"]:
            criados.append(_criar_eletroduto(doc, trecho, z, pav, diametro, tipo, material, do_projeto))
            trechos.append(trecho)
    doc.recompute()
    saida = {"eletrodutos": [o.Name for o in criados], "resumo": regras.resumo(trechos), "removidos": removidos,
             "ja_ligadas": ja_ligadas, "caixas": 0, "textos": 0, "diametros": [], "fios": 0,
             "pavimentos": sorted(nomes), "avisos": avisos}
    if not criados:
        return saida
    if fios:
        lugares = fiacao_planta.ajustes(doc)  # os que o usuário escolheu
        roteamento.remover_fios(doc)  # refeitos no fim, uma vez só, com os eletrodutos novos
    resultados = eletrodutos_planta.analisar(doc)
    saida["caixas"] = eletrodutos_planta.criar_caixas(doc, resultados)
    if ajustar_diametros:
        dados = roteamento.ocupacao(doc)
        nossos = set(saida["eletrodutos"])
        dados = dict(dados, eletrodutos=[e for e in dados["eletrodutos"] if e["objeto"] in nossos])
        saida["diametros"] = roteamento.aplicar_diametros(doc, dados)
    descidas = bool(eletrodutos_planta.descidas(doc, nas_caixas=False))
    if descidas or any(eletrodutos_planta.ja_desenhados(doc)):
        eletrodutos_planta.atualizar_depois_de_editar(doc, sempre=descidas, planta=False)
    saida["textos"] = eletrodutos_planta.anotar(doc)
    if fios:
        saida["fios"] = roteamento.identificar_fios(doc, ajustes=lugares)
    doc.recompute()
    return saida
