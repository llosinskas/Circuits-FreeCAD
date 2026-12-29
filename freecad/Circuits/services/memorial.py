"""Coleta, no documento, os dados do memorial descritivo e de cálculo (``core.memorial``).

Cada parte é lida à parte: se uma falhar (planilha com erro, rede incompleta), o memorial sai
sem ela e o motivo vai para os avisos.
"""
import datetime
import os

import FreeCAD as App

from freecad.Circuits.core import ambientes as regras_ambientes
from freecad.Circuits.core import centro_medicao as regras_centro
from freecad.Circuits.core import curto as regras_curto
from freecad.Circuits.core import ocupacao as regras_ocupacao
from freecad.Circuits.core import parametros as regras_parametros
from freecad.Circuits.core.caixa_combinada import tomadas_do_ponto
from freecad.Circuits.core.simbolos import CATALOGO, PASSAGEM
from freecad.Circuits.services import parametros as servico_parametros
from freecad.Circuits.services import pavimentos
from freecad.Circuits.services import planilhas


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def _projeto(doc):
    textos = servico_parametros.textos(doc)
    dados = {chave: textos.get(chave, "") for chave in ("projeto", "obra", "cliente", "responsavel", "registro",
                                                        "desenhista")}
    dados["projeto"] = dados["projeto"] or doc.Label
    dados["data"] = datetime.date.today().strftime("%d/%m/%Y")
    dados["documento"] = os.path.basename(doc.FileName) if getattr(doc, "FileName", "") else doc.Label
    return dados


def _contagem(doc):
    contagem = {}

    def somar(nome, quantidade=1):
        contagem[nome] = contagem.get(nome, 0) + quantidade

    for obj in doc.Objects:
        tipo = _tipo(obj)
        if tipo == "Ponto":
            dados = CATALOGO.get(getattr(obj, "Simbolo", ""), {})
            somar("Caixas de passagem" if dados.get("categoria") == PASSAGEM else str(dados.get("legenda", "Ponto")),
                  tomadas_do_ponto(obj))
        elif tipo in ("Switch",):
            somar("Interruptores")
        elif tipo in ("Outlet", "Lighting"):
            somar("Tomadas (antigas)" if tipo == "Outlet" else "Iluminação (antiga)")
        elif hasattr(obj, "Diametro") and hasattr(obj, "Altura3D"):
            somar("Eletrodutos")
        elif hasattr(obj, "TipoBandeja"):
            somar("Eletrocalhas e leitos")
        elif hasattr(obj, "quadro"):
            somar("Quadros (planilhas)")
    return dict(sorted(contagem.items()))


def _ambientes(doc, avisos):
    from freecad.Circuits.services import ambientes as servico_ambientes
    resultado = []
    for obj in servico_ambientes.listar_ambientes(doc):
        try:
            tipo = str(obj.TipoAmbiente)
            area, perimetro = float(obj.AreaAmbiente), float(obj.PerimetroAmbiente)
            item = {"nome": str(getattr(obj, "NomeAmbiente", "") or obj.Label), "tipo": tipo, "area": area,
                    "perimetro": perimetro, "previsao": regras_ambientes.previsao(tipo, area, perimetro)}
            try:
                padrao = regras_ambientes.LUMINOTECNICO_PADRAO
                item["luminotecnico"] = regras_ambientes.luminarias(
                    servico_ambientes.pontos_do_ambiente(obj), tipo, padrao["fluxo"], padrao["potencia"],
                    padrao["pe_direito"], simbolo=padrao["simbolo"])
            except Exception:
                item["luminotecnico"] = None
            resultado.append(item)
        except Exception as erro:
            avisos.append(f"Ambiente {obj.Label} fora do memorial: {erro}")
    return resultado


def _quadros(doc, avisos):
    from freecad.Circuits.services import rede
    quadros = planilhas.listar_quadros(doc)
    resultado = []
    for quadro in quadros:
        try:
            item = {"nome": quadro.Label, "dados": planilhas.ler_quadro_completo(quadro)[0],
                    "circuitos": planilhas.ler_circuitos_completos(quadro), "rede": {}, "demanda": None}
        except Exception as erro:
            avisos.append(f"Quadro {quadro.Label} fora do memorial: {erro}")
            continue
        try:
            item["rede"] = {str(chave).strip(): valor for chave, valor in rede.dados_dos_circuitos(doc, quadro).items()}
        except Exception as erro:
            avisos.append(f"Quadro {quadro.Label}: comprimentos da rede não lidos ({erro}); usada a coluna Comprimento.")
        resultado.append(item)
    return resultado


def _alimentadores(doc, avisos):
    from freecad.Circuits.services import alimentadores
    return alimentadores.calcular(doc) if planilhas.listar_quadros(doc) else None


def _curto(doc, avisos):
    from freecad.Circuits.services import curto
    folha = curto.planilha(doc)
    if folha is None:
        return None
    try:
        barras, tensao = curto.ler(folha)
        return {"tensao": tensao, "resultado": regras_curto.estudo(barras, tensao)}
    except Exception as erro:
        avisos.append(f"Estudo de curto fora do memorial: {erro}")
        return None


def _gerador(doc, avisos):
    from freecad.Circuits.services import gerador
    folha = gerador.planilha(doc)
    if folha is None:
        return None
    try:
        return {"cargas": gerador.ler_cargas(folha), "resumo": gerador.ler_resumo(folha)}
    except Exception as erro:
        avisos.append(f"Gerador fora do memorial: {erro}")
        return None


def _centro(doc, avisos):
    from freecad.Circuits.services import centro_medicao
    folha = centro_medicao.planilha(doc)
    if folha is None:
        return None
    try:
        resumo = {}
        for linha in range(regras_centro.PRIMEIRA_LINHA, planilhas.ultima_linha(folha) + 1):
            rotulo = centro_medicao._texto(folha, f"{regras_centro.COLUNA_RESULTADO_ROTULO}{linha}")
            if rotulo:
                resumo[rotulo] = centro_medicao._texto(folha, f"{regras_centro.COLUNA_RESULTADO_VALOR}{linha}")
        return {"andares": centro_medicao.ler_andares(folha), "resumo": resumo,
                "parametros": centro_medicao.ler_parametros(folha), "precos": centro_medicao.ler_precos(folha),
                "desenho": _desenho_do_centro(doc)}
    except Exception as erro:
        avisos.append(f"Centro de medição fora do memorial: {erro}")
        return None


def _desenho_do_centro(doc):
    """O que está desenhado no projeto: colunas de medição, soluções geradas e trechos de busway."""
    from freecad.Circuits.services import centro_medicao
    colunas, busways, solucoes = [], [], set()
    for obj in doc.Objects:
        chave = getattr(obj, centro_medicao.MARCA, "")
        if chave:
            solucoes.add(chave.split(" ")[0])
        pavimento = pavimentos.pavimento_do_objeto(doc, obj)
        nome_pav = pavimento.Label if pavimento is not None else "-"
        if _tipo(obj) == "ColunaMedicao":
            colunas.append({"nome": obj.Label, "pavimento": nome_pav, "solucao": str(getattr(obj, "Solucao", "")),
                            "conjuntos": list(getattr(obj, "Conjuntos", []) or []),
                            "medidores": int(getattr(obj, "Medidores", 0) or 0),
                            "corrente": float(getattr(obj, "CorrenteTotal", 0) or 0),
                            "disjuntor": str(getattr(obj, "DisjuntorUnidade", "") or "")})
        elif centro_medicao.eh_busway(obj) and hasattr(obj, "Shape"):
            try:
                metros = obj.Shape.Length / 1000.0
            except Exception:
                metros = 0.0
            busways.append({"nome": obj.Label, "pavimento": nome_pav, "corrente": int(obj.CorrenteBusway),
                            "trecho": "vertical" if getattr(obj, "prumada_busway_de", "") else "horizontal",
                            "metros": metros})
    return {"colunas": colunas, "busways": busways, "solucoes": sorted(solucoes)}


def _murais(doc, avisos):
    """Mural (elevação frontal cotada) de cada objeto de colunas de medição do projeto."""
    from freecad.Circuits.services import centro_medicao
    murais = []
    for obj in doc.Objects:
        if not centro_medicao.eh_coluna(obj):
            continue
        try:
            murais.append({"nome": obj.Label, "desenho": centro_medicao.desenho_do_mural(obj),
                           "avisos": list(getattr(obj, "Avisos", []) or [])})
        except Exception as erro:
            avisos.append(f"Mural de {obj.Label} fora do memorial: {erro}")
    return murais or None


def _prumadas(doc, avisos):
    from freecad.Circuits.services import prumadas
    return prumadas.dados_do_memorial(doc) or None


def _ocupacao(doc, avisos):
    from freecad.Circuits.services import rede, roteamento
    if not rede.listar_eletrodutos(doc):
        return None
    try:
        dados = roteamento.ocupacao(doc)
    except Exception as erro:
        avisos.append(f"Ocupação dos eletrodutos fora do memorial: {erro}")
        return None
    if not dados["eletrodutos"] and not dados["bandejas"]:
        return None
    return {"tabela": regras_ocupacao.tabela(dados["eletrodutos"], dados["bandejas"]), "avisos": dados["avisos"]}


def _luminotecnico(doc, avisos):
    from freecad.Circuits.services import luminotecnico
    return luminotecnico.calculos(doc) or None


def _spda(doc, avisos):
    from freecad.Circuits.services import spda
    return spda.dados_do_memorial(doc)


def _aterramento(doc, avisos):
    from freecad.Circuits.services import aterramento
    return {"levantamento": aterramento.levantamento(doc), "calculo": aterramento.ler_calculo(doc)}


def coletar(doc):
    """Dados do documento para ``core.memorial.montar``."""
    avisos = []
    dados = {
        "projeto": _projeto(doc),
        "contagem": _contagem(doc),
        "parametros": servico_parametros.ler(doc),
        "rotulos_parametros": {chave: valor[1] for chave, valor in regras_parametros.CAMPOS.items()},
    }
    for chave, funcao in (("ambientes", _ambientes), ("luminotecnico", _luminotecnico), ("quadros", _quadros),
                          ("alimentadores", _alimentadores), ("curto", _curto), ("aterramento", _aterramento), ("spda", _spda), ("gerador", _gerador),
                          ("centro_medicao", _centro), ("murais", _murais), ("prumadas", _prumadas),
                          ("ocupacao", _ocupacao)):
        try:
            dados[chave] = funcao(doc, avisos)
        except Exception as erro:
            avisos.append(f"{chave}: não lido ({erro})")
            App.Console.PrintWarning(f"Memorial: {chave} não lido: {erro}\n")
    dados["avisos"] = avisos
    return dados
