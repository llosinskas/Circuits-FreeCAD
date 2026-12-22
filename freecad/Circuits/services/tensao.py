"""Tensão dos pontos novos pelos parâmetros do projeto (``core.parametros.tensao_do_ponto``)."""
from freecad.Circuits.core import parametros as regras
from freecad.Circuits.core import simbolos
from freecad.Circuits.services import parametros


def definir(obj, volts, outras=()):
    """Põe a tensão no ponto; a que não está na lista da propriedade é acrescentada, e as ``outras`` também."""
    texto = f"{round(float(volts))}V"
    opcoes = list(obj.getEnumerationsOfProperty("Tensao") or [])
    faltando = [t for t in [texto] + [f"{round(float(v))}V" for v in outras] if t not in opcoes]
    if faltando:
        atual = str(obj.Tensao)
        obj.Tensao = opcoes + list(dict.fromkeys(faltando))
        obj.Tensao = atual
    if str(obj.Tensao) != texto:
        obj.Tensao = texto


def aplicar_do_projeto(doc, obj):
    """Tensão e ligação do projeto num ponto recém-criado (``Ponto`` ou ``Outlet``); quem não é carga não muda."""
    simbolo = getattr(obj, "Simbolo", None)
    if simbolo and simbolos.CATALOGO[str(simbolo)]["categoria"] in simbolos.SEM_CARGA:
        return
    p = parametros.ler(doc)
    volts, ligacao = regras.tensao_do_ponto(p, str(getattr(obj, "Ligacao", "F+N")))
    definir(obj, volts, (p["tensao_fn"], p["tensao_ff"]))
    if hasattr(obj, "Ligacao") and str(obj.Ligacao) != ligacao:
        obj.Ligacao = ligacao
