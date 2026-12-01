"""Ambientes pelas paredes, como o Room do Revit: regras puras, sem FreeCAD.

O serviço (``services.ambientes_paredes``) projeta em planta as paredes do pavimento
(sem os vãos de portas e janelas), os pilares e as linhas separadoras de ambiente e
devolve as **regiões** fechadas por elas: cada uma com o contorno externo, os furos
(pilares soltos no meio) e a área líquida. Aqui ficam as escolhas:

- ``regiao_no_ponto``: a região onde o usuário clicou (a menor que contém o ponto,
  fora dos furos), como o Revit acha o Room sob o cursor;
- ``filtrar``: tira as frestas (entre paredes duplas, shafts muito pequenos) abaixo de
  ``AREA_MINIMA_M2``;
- ``proximo_nome``: "Dormitório", "Dormitório 2"... sem repetir;
- ``etiqueta``: o texto da etiqueta (nome e área), como o Room Tag.

Comprimentos em mm, áreas em m².
"""
from freecad.Circuits.core import ambientes as regras

AREA_MINIMA_M2 = 0.5  # regiões menores são frestas entre paredes, não ambientes
ALTURA_ETIQUETA_MM = 200.0  # altura do texto da etiqueta (nome e área)
LARGURA_SEPARADOR_MM = 10.0  # a linha separadora vira uma faixa desta largura
NOME_PADRAO = "Ambiente"

# Nomes sugeridos no painel (o tipo da NBR 5410 sai do nome: core.ambientes.tipo_pelo_nome).
NOMES_SUGERIDOS = ("Sala", "Cozinha", "Dormitório", "Suíte", "Banheiro", "Lavabo", "Área de serviço", "Varanda",
                   "Corredor", "Escritório", "Copa", "Garagem", "Depósito", NOME_PADRAO)


def area_da_regiao(regiao):
    """Área líquida da região [m²]: a informada (``area``) ou a do contorno menos a dos furos."""
    if regiao.get("area") is not None:
        return float(regiao["area"])
    return regras.area_m2(regiao["pontos"]) - sum(regras.area_m2(f) for f in regiao.get("furos", ()))


def contem(regiao, ponto):
    """O ponto está dentro do contorno e fora dos furos da região?"""
    if not regras.dentro(ponto, regiao["pontos"]):
        return False
    return not any(regras.dentro(ponto, furo) for furo in regiao.get("furos", ()))


def regiao_no_ponto(regioes, ponto):
    """Índice da região sob o ponto (a de menor área, se uma estiver dentro da outra), ou None."""
    candidatas = [i for i, r in enumerate(regioes) if contem(r, ponto)]
    if not candidatas:
        return None
    return min(candidatas, key=lambda i: area_da_regiao(regioes[i]))


def filtrar(regioes, area_minima=AREA_MINIMA_M2):
    """Regiões com pelo menos ``area_minima`` m² (sem as frestas entre paredes)."""
    return [r for r in regioes if area_da_regiao(r) >= area_minima - 1e-9 and len(r["pontos"]) >= 3]


FOLGA_DO_FURO_MM = 400.0  # a etiqueta não fica a menos disto de um pilar


def _folga(ponto, fios):
    return min(regras._distancia_ao_segmento(ponto, a, b)[0]
               for fio in fios for a, b in zip(fio, list(fio[1:]) + list(fio[:1])))


def ponto_interno(pontos, furos=()):
    """Ponto bem dentro do polígono e fora dos furos (etiqueta; achar a região de um ambiente).

    O centro do ambiente (``core.ambientes.centro``), se ele não cair num furo nem perto dele;
    senão, o ponto de uma malha mais longe das bordas e dos furos.
    """
    furos = [f for f in furos if len(f) >= 3]
    centro = regras.centro(pontos)
    if not furos:
        return centro
    if not any(regras.dentro(centro, f) for f in furos) and _folga(centro, furos) >= FOLGA_DO_FURO_MM:
        return centro
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    melhor, maior = centro, -1.0
    passos = 30
    for i in range(1, passos):
        for j in range(1, passos):
            p = (min(xs) + (max(xs) - min(xs)) * i / passos, min(ys) + (max(ys) - min(ys)) * j / passos)
            if not regras.dentro(p, pontos) or any(regras.dentro(p, f) for f in furos):
                continue
            d = _folga(p, [pontos] + furos)
            if d > maior:
                melhor, maior = p, d
    return melhor


def regiao_do_ambiente(regioes, pontos_ambiente):
    """Índice da região em que fica um ambiente já criado (pelo ponto interno dele), ou None."""
    for indice, regiao in enumerate(regioes):
        if contem(regiao, ponto_interno(pontos_ambiente, regiao.get("furos", ()))):
            return indice
    return None


def proximo_nome(base, existentes):
    """'Dormitório' se ainda não existe; senão 'Dormitório 2', 'Dormitório 3'..."""
    base = str(base or NOME_PADRAO).strip() or NOME_PADRAO
    usados = {str(n).strip() for n in existentes}
    if base not in usados:
        return base
    n = 2
    while f"{base} {n}" in usados:
        n += 1
    return f"{base} {n}"


def numerar(nomes_novos, existentes):
    """Nomes sem repetir para várias regiões novas (``proximo_nome`` em sequência)."""
    usados, saida = list(existentes), []
    for base in nomes_novos:
        nome = proximo_nome(base, usados)
        usados.append(nome)
        saida.append(nome)
    return saida


def texto_area(area_m2):
    return f"{area_m2:.2f} m²".replace(".", ",")


def etiqueta(nome, area_m2):
    """Linhas da etiqueta do ambiente: nome e área."""
    return [str(nome), texto_area(area_m2)]


def aviso_varios(nomes):
    """Texto quando uma região tem mais de um ambiente (a parede ou o separador entre eles sumiu)."""
    return (f"{', '.join(nomes)} ficaram na mesma região: a parede ou o separador entre eles não fecha mais. "
            "Feche com uma parede ou um Separador de ambiente (de parede a parede) e atualize; nada foi mudado.")


def resumo(regioes, com_ambiente):
    """Texto curto para o painel: quantas regiões fechadas e quantas já têm ambiente."""
    total = len(regioes)
    if not total:
        return "Nenhuma região fechada pelas paredes neste pavimento."
    livres = total - len(com_ambiente)
    return (f"{total} região(ões) fechada(s) pelas paredes; {len(com_ambiente)} com ambiente, {livres} livre(s). "
            "Clique dentro de uma para criar o ambiente.")
