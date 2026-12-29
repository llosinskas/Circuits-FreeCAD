"""Interruptor e tomadas na mesma caixa: criar, juntar, mudar e separar.

A tomada é um ``Ponto`` com ``NaCaixaDe`` = o interruptor: tem circuito, potência e tensão próprios e
segue a posição, a altura e o pavimento dele (``objects.ponto.acompanhar_caixa``).
"""
from freecad.Circuits.core import caixa_combinada as regras
from freecad.Circuits.core import simbolos
from freecad.Circuits.core.caixa_combinada import caixa_de, principais, tomadas_da_caixa, tomadas_do_ponto
from freecad.Circuits.core.identificacao import proximo_circuito
from freecad.Circuits.objects.ponto import create_ponto, por_na_caixa
from freecad.Circuits.objects.switch import ajustar_largura, create_switch, fixado_pela_linha, secoes_do
from freecad.Circuits.services import identificacao, pavimentos, quadro_3d, tensao
from freecad.Circuits.services.transacao import transacao


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def _mm(valor):
    return float(getattr(valor, "Value", valor))


def _tomada_livre(obj):
    return _tipo(obj) == "Ponto" and obj.Simbolo in simbolos.TOMADAS_DE_PAREDE and caixa_de(obj) is None


def da_selecao(objetos):
    """(interruptor, tomada solta) da seleção; None no que não há.

    Raises:
        ValueError: com mais de um interruptor ou mais de uma tomada.
    """
    objetos = principais(objetos)
    interruptores = [o for o in objetos if _tipo(o) == "Switch"]
    tomadas = [o for o in objetos if _tomada_livre(o)]
    if len(interruptores) > 1 or (interruptores and len(tomadas) > 1):
        raise ValueError("Selecione um interruptor só e, para juntar, uma tomada só.")
    return (interruptores[0], tomadas[0] if tomadas else None) if interruptores else (None, None)


def ler(interruptor):
    """Dados da caixa no formato do diálogo; ``tomadas`` é 0 no interruptor sozinho."""
    dados = {"tipo": str(interruptor.Tipo), "secoes": secoes_do(interruptor), "altura": _mm(interruptor.Altura3D),
             "circuito": str(interruptor.Circuito), "tomadas": 0}
    dela = tomadas_da_caixa(interruptor)
    if dela:
        quantidade = tomadas_do_ponto(dela[0])
        dados.update(tomadas=quantidade, potencia=float(dela[0].Potencia) / quantidade,
                     circuito_tomadas=str(dela[0].Circuito))
    return dados


def iniciais(doc):
    """Dados sugeridos para a primeira caixa: os circuitos já usados pelas luzes e pelas tomadas da planta."""
    luz = tomada = ""
    for obj in doc.Objects:
        if _tipo(obj) != "Ponto" or not str(obj.Circuito).strip():
            continue
        dados = simbolos.CATALOGO[obj.Simbolo]
        if dados["categoria"] == simbolos.ILUMINACAO:
            luz = luz or str(obj.Circuito)
        elif dados["categoria"] == simbolos.TOMADA:
            tomada = str(obj.Circuito)
    luz = luz or "1"
    return {"tipo": "Simples", "secoes": 1, "tomadas": 1, "potencia": 100.0, "altura": 1200.0, "circuito": luz,
            "circuito_tomadas": tomada or proximo_circuito(set(identificacao.circuitos_existentes(doc)) | {luz})}


def _conferir(dados):
    problema = regras.erro(dados["secoes"], dados["tomadas"])
    if problema:
        raise ValueError(problema)


def _gravar_interruptor(obj, dados):
    obj.Tipo = dados["tipo"]
    if secoes_do(obj) != dados["secoes"]:
        obj.Secoes = dados["secoes"]
    obj.Altura3D = dados["altura"]
    obj.Circuito = dados["circuito"]


def _gravar_tomada(obj, interruptor, dados):
    por_na_caixa(obj, interruptor, dados["tomadas"])
    obj.Potencia = float(dados["potencia"]) * dados["tomadas"]
    obj.Circuito = dados["circuito_tomadas"]


def _nova_tomada(doc, interruptor, dados, pavimento):
    simbolo = simbolos.tomada_pela_altura("tomada_media", dados["altura"])
    tomada = create_ponto(simbolo)
    tensao.aplicar_do_projeto(doc, tomada)
    pavimentos.arquivar(doc, tomada, pavimento)
    _gravar_tomada(tomada, interruptor, dados)
    return tomada


def _redesenhar(doc, interruptor):
    ajustar_largura(interruptor)
    interruptor.touch()  # o desenho dele depende de ter ou não tomadas ao lado
    doc.recompute()


def criar(doc, dados, pavimento):
    """Cria o interruptor e a tomada da mesma caixa no pavimento. Devolve (interruptor, tomada)."""
    _conferir(dados)
    interruptor = create_switch()
    if dados["secoes"] > 1:
        interruptor.Comando = ""  # cada seção recebe a letra dela no Ligar interruptor
    _gravar_interruptor(interruptor, dados)
    pavimentos.arquivar(doc, interruptor, pavimento)
    tomada = _nova_tomada(doc, interruptor, dados, pavimento)
    _redesenhar(doc, interruptor)
    return interruptor, tomada


def _exigir_linha(interruptor):
    if not fixado_pela_linha(interruptor):
        raise ValueError(f"{interruptor.Label} é fixado pelo centro (projeto antigo). Mude a propriedade Fixacao dele "
                         "para Linha e ponha a ponta da linha na parede.")


def mudar(doc, interruptor, dados):
    """Aplica os dados à caixa do interruptor: acrescenta, muda ou (com ``tomadas`` 0) retira as tomadas."""
    _conferir(dados)
    if dados["tomadas"]:
        _exigir_linha(interruptor)
    with transacao(doc, "Interruptor + tomada"):
        _gravar_interruptor(interruptor, dados)
        dela = tomadas_da_caixa(interruptor)
        for sobra in dela[1:] if dados["tomadas"] else dela:
            doc.removeObject(sobra.Name)
        if dados["tomadas"] and dela:
            _gravar_tomada(dela[0], interruptor, dados)
        elif dados["tomadas"]:
            _nova_tomada(doc, interruptor, dados, pavimentos.pavimento_do_objeto(doc, interruptor))
        _redesenhar(doc, interruptor)
        identificacao.atualizar_anotacao(doc)


def juntar(doc, interruptor, tomada):
    """Leva uma tomada da planta para a caixa do interruptor, com o circuito e a potência dela."""
    _exigir_linha(interruptor)
    if tomadas_da_caixa(interruptor):
        raise ValueError(f"A caixa de {interruptor.Label} já tem tomada: selecione só ela para mudar a quantidade.")
    problema = regras.erro(secoes_do(interruptor), tomadas_do_ponto(tomada))
    if problema:
        raise ValueError(problema)
    with transacao(doc, "Interruptor + tomada"):
        quadro_3d.remover(doc, f"{tomada.Name}_3D")  # a caixa 3D passa a ser a do interruptor
        pavimento = pavimentos.pavimento_do_objeto(doc, interruptor)
        if pavimento is not None:
            pavimentos.arquivar(doc, tomada, pavimento)
        por_na_caixa(tomada, interruptor, tomadas_do_ponto(tomada))
        _redesenhar(doc, interruptor)
        identificacao.atualizar_anotacao(doc)
