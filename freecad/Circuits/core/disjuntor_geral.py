"""Disjuntor geral do quadro: preenche o que ficou em branco na planilha e confere o que foi digitado.

Corrente de projeto: a maior entre a demanda equilibrada nas fases do quadro e a fase mais carregada
pelos circuitos (soma das correntes × demanda / instalada, no máximo 1). O disjuntor é o primeiro
comercial que atende a essa corrente e, com mais de um circuito, fica acima do maior disjuntor de
circuito (seletividade). O que o usuário digitou nunca é trocado: se não atende, sai um aviso.

Unidades: correntes em A, tensões em V, potências do quadro em kW, seções em mm².
"""
import math

from freecad.Circuits.core import curto, nbr5410
from freecad.Circuits.core import quadro as regras
from freecad.Circuits.core.functions.Predial import gerador
from freecad.Circuits.core.memorial import demanda_dos_circuitos

CORRENTES = [16, 20, 25, 32, 40, 50, 63, 70, 80, 100, 125, 160, 200, 250, 320, 400, 500, 630]
SECOES_ENTRADA = nbr5410.SECOES + [150, 185, 240, 300]  # cabo de entrada; as grandes pela tabela do gerador
CURVA = "C"
FASES = "RST"
TENSAO_DE_LINHA_V = 300.0  # acima disto a tensão digitada num quadro com mais de uma fase é a de linha (380, 440)


def _texto(valor):
    return f"{valor:g}"


def _br(valor):
    return f"{valor:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def _fases_ligadas(circuito):
    return [f for f in FASES if regras.verdadeiro(circuito.get(f"Fase_{f}", ""))]


def fases_do_quadro(dados, circuitos):
    """Fases do quadro: as digitadas ou, em branco, as usadas pelos circuitos (3 sem nenhuma)."""
    digitadas = int(regras.numero(dados.get("numero_fases")))
    if digitadas > 0:
        return min(3, digitadas)
    return len({f for c in circuitos for f in _fases_ligadas(c)}) or 3


def tensao_de_fase(dados, fases, parametros=None):
    """Tensão fase-neutro [V] do quadro: a digitada (se for a de linha, a de fase dela) ou a do projeto."""
    p = parametros or {}
    fn, ff = float(p.get("tensao_fn", 127.0)), float(p.get("tensao_ff", 220.0))
    digitada = regras.numero(dados.get("tensao"))
    if digitada <= 0:
        return fn
    if fases > 1 and abs(digitada - ff) < 1.0:
        return fn
    if fases > 1 and digitada > TENSAO_DE_LINHA_V:
        return digitada / math.sqrt(3)
    return digitada


def corrente_de_projeto(dados, circuitos, parametros=None):
    """Corrente de demanda [A] na fase mais carregada do quadro; 0 sem potência conhecida."""
    ativos = [c for c in circuitos if not regras.eh_reserva(c)]
    fases = fases_do_quadro(dados, ativos)
    instalada = sum(regras.numero(c.get("Potencia")) for c in ativos)
    demanda = regras.numero(dados.get("potencia_demanda")) * 1000.0
    if demanda <= 0:
        demanda = (demanda_dos_circuitos(ativos)["demanda_w"] if instalada > 0
                   else regras.numero(dados.get("potencia_instalada")) * 1000.0)
    tensao = tensao_de_fase(dados, fases, parametros)
    if fases == 2 and not regras.verdadeiro(dados.get("neutro", "")):  # só fase-fase
        equilibrada = demanda / (tensao * math.sqrt(3))
    else:
        equilibrada = demanda / (fases * tensao)

    por_fase = {f: 0.0 for f in FASES[:fases]}
    sem_fase = []
    for c in ativos:
        ligadas = [f for f in _fases_ligadas(c) if f in por_fase]
        corrente = regras.numero(c.get("Corrente"))
        for f in ligadas:
            por_fase[f] += corrente
        if not ligadas:
            sem_fase.append(corrente)
    for corrente in sorted(sem_fase, reverse=True):  # sem fase marcada: na menos carregada
        por_fase[min(por_fase, key=por_fase.get)] += corrente
    fator = min(1.0, demanda / instalada) if instalada > 0 else 1.0
    return max(equilibrada, max(por_fase.values()) * fator)


def capacidade_de_entrada(secao, fases, isolacao="PVC"):
    """Capacidade [A] do cabo de entrada no método B1, a 30 °C (acima de 120 mm², a de três carregados)."""
    if secao in nbr5410.SECOES:
        return nbr5410.capacidade(secao, "B1", 3 if fases == 3 else 2, isolacao)
    return gerador.capacidade(secao, "B1", isolacao)


def _cabo_de_entrada(corrente, fases, parametros):
    """Menor seção [mm²] que suporta o disjuntor geral (método B1), ou None acima da tabela."""
    p = parametros or {}
    isolacao = p.get("isolacao", "PVC")
    fator = nbr5410.fct(p.get("temperatura_ambiente", 30.0), isolacao)
    return next((s for s in SECOES_ENTRADA if s >= nbr5410.SECAO_MINIMA_PADRAO
                 and capacidade_de_entrada(s, fases, isolacao) * fator >= corrente), None)


def completar(dados, circuitos, parametros=None):
    """Dados do quadro com o disjuntor geral, o cabo de entrada e as potências em branco calculados.

    Args:
        dados: linha 3 da planilha (``core.planilha.CABECALHO_QUADRO``), em texto.
        circuitos: de ``planilhas.ler_circuitos_completos`` (as reservas não contam).
        parametros: do projeto (tensões, isolação, temperatura).
    Returns:
        (dados completos, avisos). Os avisos dizem o que foi digitado e não atende.
    """
    completo, avisos = dict(dados), []
    ativos = [c for c in circuitos if not regras.eh_reserva(c)]
    fases = fases_do_quadro(dados, ativos)
    completo["numero_fases"] = str(fases)

    def em_branco(chave):
        return not str(dados.get(chave, "")).strip()

    fora = [str(c.get("N_circuito", "")) for c in ativos if any(f not in FASES[:fases] for f in _fases_ligadas(c))]
    if fora:
        avisos.append(f"o quadro tem {fases} fase(s), mas os circuitos {', '.join(fora)} usam outras: "
                      "corrija numero_fases na planilha do quadro ou use Balancear fases.")

    instalada = sum(regras.numero(c.get("Potencia")) for c in ativos)
    if instalada > 0:
        if em_branco("potencia_instalada"):
            completo["potencia_instalada"] = _texto(round(instalada / 1000.0, 2))
        if em_branco("potencia_demanda"):
            completo["potencia_demanda"] = _texto(round(demanda_dos_circuitos(ativos)["demanda_w"] / 1000.0, 2))

    projeto = corrente_de_projeto(dados, ativos, parametros)
    maior = max((regras.numero(c.get("Disjuntor")) for c in ativos), default=0.0)
    if em_branco("curva_disjuntor"):
        completo["curva_disjuntor"] = CURVA
    geral = regras.numero(dados.get("corrente_nominal_disjuntor"))
    if geral <= 0:
        completo["corrente_nominal_disjuntor"] = ""
        if projeto > 0 or maior > 0:
            geral = next((i for i in CORRENTES if i >= projeto and (i > maior or (len(ativos) == 1 and i >= maior))), 0)
            if geral:
                completo["corrente_nominal_disjuntor"] = _texto(geral)
            else:
                avisos.append(f"corrente de {_br(max(projeto, maior))} A acima do maior disjuntor geral da lista "
                              f"({CORRENTES[-1]} A): preencha corrente_nominal_disjuntor.")
        else:
            avisos.append("sem potência nem circuitos para calcular o disjuntor geral.")
    else:
        if geral < projeto - 1e-6:
            avisos.append(f"disjuntor geral de {_br(geral)} A menor que a corrente de demanda ({_br(projeto)} A).")
        if geral < maior:
            avisos.append(f"disjuntor geral de {_br(geral)} A menor que o maior disjuntor de circuito ({_br(maior)} A).")

    if geral > 0:
        secao = regras.numero(dados.get("bitola"))
        if secao <= 0:
            cabo = _cabo_de_entrada(geral, fases, parametros)
            completo["bitola"] = _texto(cabo) if cabo else ""
            if cabo is None:
                avisos.append(f"cabo de entrada para {_br(geral)} A acima da tabela: preencha bitola.")
        elif secao in SECOES_ENTRADA:
            p = parametros or {}
            isolacao = p.get("isolacao", "PVC")
            suporta = (capacidade_de_entrada(secao, fases, isolacao)
                       * nbr5410.fct(p.get("temperatura_ambiente", 30.0), isolacao))
            if suporta < geral:
                avisos.append(f"o cabo de entrada de {_br(secao)} mm² suporta {_br(suporta)} A, menos que o "
                              f"disjuntor geral de {_br(geral)} A.")

    curto_ka = regras.numero(dados.get("curto_circuito"))
    interrupcao = regras.numero(dados.get("corrente_curto_circuito"))
    if curto_ka > 0 and interrupcao <= 0:
        try:
            completo["corrente_curto_circuito"] = _texto(curto.capacidade_interrupcao(curto_ka))
        except ValueError as erro:
            avisos.append(f"{erro}.")
    elif 0 < interrupcao < curto_ka:
        avisos.append(f"capacidade de interrupção de {_br(interrupcao)} kA menor que o curto no ponto "
                      f"({_br(curto_ka)} kA).")
    return completo, avisos
