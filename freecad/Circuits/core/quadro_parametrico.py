"""Quadro paramétrico: as propriedades do símbolo do quadro e onde cada uma fica guardada.

O símbolo mostra, no painel de propriedades, o que define o quadro. A planilha do quadro continua sendo a
fonte dos dados: cada propriedade vem de um campo da linha 3 dela (``campo``), da montagem
(``core.quadro_3d.configuracao``, ``config``) ou da quantidade de circuitos de reserva (``reservas``).
Zero ou em branco é o valor automático.
"""
import hashlib
import json

from freecad.Circuits.core import quadro as regras
from freecad.Circuits.core import quadro_3d

GRUPO = "Quadro paramétrico"


def _e(propriedade, tipo, onde, chave, dica, opcoes=None):
    return {"propriedade": propriedade, "tipo": tipo, "onde": onde, "chave": chave, "dica": dica, "opcoes": opcoes}


ENTRADAS = [
    _e("QuadroBarramento", "opcao", "campo", "tipo_barramento", "Barramento de fases: pente ou espinha de peixe",
       tuple(regras.TIPOS_BARRAMENTO)),
    _e("QuadroDisjuntorGeral", "inteiro", "campo", "corrente_nominal_disjuntor",
       "Corrente do disjuntor geral [A]; 0 = calculada pelos circuitos"),
    _e("QuadroIDR", "sim", "campo", "IDR", "Interruptor DR geral na entrada do quadro"),
    _e("QuadroDPS", "sim", "campo", "DPS", "DPS na entrada do quadro"),
    _e("QuadroReservas", "inteiro", "reservas", "", "Circuitos de reserva do quadro"),
    _e("QuadroModulosPorFileira", "inteiro", "config", "modulos_por_fileira", "Módulos DIN por fileira; 0 = automático"),
    _e("QuadroFileiras", "inteiro", "config", "fileiras", "Mínimo de fileiras; 0 = automático"),
    _e("QuadroLargura", "medida", "config", "largura", "Largura da caixa; 0 = a da montagem (nunca menor que ela)"),
    _e("QuadroAltura", "medida", "config", "altura", "Altura da caixa; 0 = a da montagem (nunca menor que ela)"),
    _e("QuadroProfundidade", "medida", "config", "profundidade", "Profundidade da caixa; 0 = a da montagem"),
    _e("QuadroInstalacao", "opcao", "config", "instalacao", "Quadro de embutir ou de sobrepor", quadro_3d.INSTALACOES),
    _e("QuadroPorta", "opcao", "config", "porta", "Porta do quadro", quadro_3d.PORTAS),
    _e("QuadroIP", "texto", "config", "ip", "Grau de proteção (ex.: IP40)"),
]
PROPRIEDADES = frozenset(e["propriedade"] for e in ENTRADAS)
PADRAO = {"opcao": "", "inteiro": 0, "medida": 0.0, "sim": False, "texto": ""}


def _normal(entrada, valor):
    """O valor no tipo da propriedade; inválido ou negativo vira o automático."""
    tipo = entrada["tipo"]
    if tipo == "sim":
        return valor if isinstance(valor, bool) else regras.verdadeiro(valor)
    if tipo in ("inteiro", "medida"):
        numero = max(0.0, float(regras.numero(valor)))
        return int(round(numero)) if tipo == "inteiro" else numero
    texto = str(valor if valor is not None else "").strip()
    if tipo == "opcao" and texto not in entrada["opcoes"]:
        return entrada["opcoes"][0]
    return texto


def valores(quadro, config, reservas):
    """Valor de cada propriedade a partir da planilha.

    Args:
        quadro: linha 3 da planilha (como foi digitada, sem completar).
        config: ``quadro_3d.configuracao``.
        reservas: circuitos de reserva que há na planilha de circuitos.
    """
    saida = {}
    for e in ENTRADAS:
        if e["propriedade"] == "QuadroBarramento":
            valor = regras.tipo_barramento(quadro)
        elif e["onde"] == "campo":
            valor = quadro.get(e["chave"], "")
        elif e["onde"] == "reservas":
            valor = reservas
        else:
            valor = config[e["chave"]]
        saida[e["propriedade"]] = _normal(e, valor)
    return saida


def mudancas(antes, depois):
    """O que gravar na planilha para ela ficar com os valores ``depois``: {'config', 'campos', 'reservas'}."""
    saida = {"config": {}, "campos": {}, "reservas": None}
    for e in ENTRADAS:
        novo = _normal(e, depois[e["propriedade"]])
        if novo == antes[e["propriedade"]]:
            continue
        if e["onde"] == "config":
            saida["config"][e["chave"]] = novo
        elif e["onde"] == "reservas":
            saida["reservas"] = novo
        elif e["tipo"] == "sim":
            saida["campos"][e["chave"]] = "S" if novo else "N"
        else:
            saida["campos"][e["chave"]] = str(novo) if novo else ""
    return saida


def assinatura(quadro, circuitos, config):
    """Código curto que muda quando muda algo que o 3D ou o detalhe do quadro mostram."""
    texto = json.dumps([quadro, circuitos, config], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]


def resumo(modelo):
    """Texto da caixa montada por ``quadro_3d.montar``."""
    largura, profundidade, altura = modelo["dimensoes"]
    return (f"{modelo['modulos']} módulos, {modelo['fileiras']} fileira(s) de {modelo['por_fileira']} "
            f"({modelo['modulos_ocupados']} ocupados, {modelo['reserva']} de reserva); barramento tipo "
            f"{modelo['tipo_barramento'].lower()}; {largura:.0f} x {altura:.0f} x {profundidade:.0f} mm")
