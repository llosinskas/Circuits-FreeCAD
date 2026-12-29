"""Interruptor e tomadas na mesma caixa de embutir: desenho na planta, módulos e textos, sem FreeCAD.

O interruptor e a tomada continuam dois pontos, porque quase sempre são de circuitos diferentes
(iluminação e tomadas): só a caixa, a posição e a altura são comuns. No desenho, os símbolos ficam um na
frente do outro, na mesma linha: da parede para o ambiente, as tomadas e depois o interruptor com a sigla.
A NBR 5444 não tem um símbolo para o conjunto: este arranjo é da bancada.
"""
from freecad.Circuits.core import simbolos

MODULOS_4X2, MODULOS_4X4 = 3, 6  # módulos (tecla ou tomada) que cabem em cada caixa
MAXIMO_TOMADAS = 3
_PASSO = 0.85  # distância entre duas tomadas da mesma caixa / tamanho do símbolo


def comprimento_das_tomadas(tamanho, quantidade):
    """Distância [mm] da parede à ponta da última tomada, de onde sai a linha do interruptor."""
    return (1 + _PASSO * (quantidade - 1)) * tamanho


def _deslocar(primitivas, dx):
    return [(p[0], p[1] + dx, p[2], p[3] + dx, p[4]) if p[0] == "linha" else (p[0], p[1] + dx, *p[2:])
            for p in primitivas]


def interruptor_na_frente(primitivas, distancia):
    """Desenho do interruptor (fixado pela linha) na frente das tomadas da mesma caixa."""
    return _deslocar(primitivas, distancia)


def geometria_tomadas(simbolo, tamanho, quantidade):
    """Primitivas de ``quantidade`` tomadas da mesma caixa, uma na frente da outra a partir da parede."""
    uma = simbolos.geometria(simbolo, tamanho)
    formas = list(uma)
    for k in range(1, quantidade):
        dx = _PASSO * k * tamanho
        ponta = comprimento_das_tomadas(tamanho, k)  # a haste começa na ponta da tomada de trás
        formas += [("linha", ponta, 0, p[3], 0) if p[0] == "linha" and p[1] < ponta and p[2] == p[4] == 0 else p
                   for p in _deslocar(uma, dx)]
    return formas


def modulos(secoes, tomadas):
    return int(secoes) + int(tomadas)


def caixa(secoes, tomadas):
    """'4x2' até três módulos, '4x4' acima."""
    return "4x2" if modulos(secoes, tomadas) <= MODULOS_4X2 else "4x4"


def largura_da_caixa(secoes, tomadas):
    """Largura da caixa 3D [mm]."""
    return 60.0 if caixa(secoes, tomadas) == "4x2" else 100.0


def erro(secoes, tomadas):
    """O que impede as peças de caberem na caixa, ou None."""
    if modulos(secoes, tomadas) > MODULOS_4X4:
        return f"A caixa 4x4 tem {MODULOS_4X4} módulos: {modulos(secoes, tomadas)} peças não cabem."
    return None


def descricao(tipo, secoes, tomadas):
    """'Interruptor paralelo, 2 seções + 1 tomada'."""
    interruptor = simbolos.com_secoes(f"Interruptor {str(tipo).lower()}", secoes)
    return f"{interruptor} + {tomadas} tomada{'s' if tomadas > 1 else ''}" if tomadas else interruptor


def item_de_legenda(tamanho):
    """(chave, primitivas, texto) da linha da legenda."""
    raio, tomada = 0.25 * tamanho, 0.75 * tamanho
    interruptor = simbolos.geometria_interruptor("Simples", fixacao="Linha", raio=raio, linha=raio / 2)
    desenho = geometria_tomadas("tomada_media", tomada, 1) + interruptor_na_frente(interruptor, tomada)
    return "caixa_combinada", desenho, "Interruptor e tomada na mesma caixa - Um na frente do outro, mesma altura"


# --- leitura dos objetos (só pelos atributos, sem FreeCAD) --------------------------------------------

def caixa_de(obj):
    """Interruptor em cuja caixa a tomada está (``NaCaixaDe``), ou None."""
    caixa = getattr(obj, "NaCaixaDe", None)
    return caixa if getattr(getattr(caixa, "Proxy", None), "Type", "") == "Switch" else None


def tomadas_do_ponto(obj):
    """Quantas tomadas o ponto tem (mais de uma só nas caixas combinadas)."""
    return max(1, int(getattr(obj, "QtdTomadas", 1) or 1))


def tomadas_da_caixa(obj):
    """Pontos de tomada que estão na caixa deste interruptor."""
    achadas = {}
    for outro in getattr(obj, "InList", ()):
        if caixa_de(outro) is not None and outro.NaCaixaDe.Name == obj.Name:
            achadas[outro.Name] = outro
    return list(achadas.values())


def quantas_tomadas(obj):
    """Tomadas (módulos) na caixa do interruptor; 0 se ela é só dele."""
    return sum(tomadas_do_ponto(tomada) for tomada in tomadas_da_caixa(obj))


def principais(objetos):
    """Os objetos sem as tomadas de caixa combinada: no lugar delas, o interruptor que as leva, uma vez."""
    saida = {}
    for obj in objetos:
        dono = caixa_de(obj) or obj
        saida.setdefault(getattr(dono, "Name", id(dono)), dono)
    return list(saida.values())
