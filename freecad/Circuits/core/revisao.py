"""Revisão de componentes: tabela de todos os componentes do projeto, com as verificações e as edições
feitas na planilha que voltam para os objetos (como uma tabela de quantitativos do Revit).

Cada componente é um dicionário com as chaves de ``COLUNAS`` (o que não se aplica fica ``None``) e:
``editaveis`` (chaves que a planilha pode mudar), ``opcoes`` ({chave: valores aceitos} das listas),
``carga``, ``luz``, ``interruptor`` e ``quadro_sem_planilha`` (para as verificações).
Comprimentos: altura em mm; x, y e comprimento em m.
"""
import math

from freecad.Circuits.core.identificacao import letras_do_comando

# chave, título, editável pela planilha
COLUNAS = [
    ("nome", "Objeto", False),
    ("pavimento", "Pavimento", False),
    ("grupo", "Grupo", False),
    ("tipo", "Tipo", False),
    ("descricao", "Descrição", True),
    ("quadro", "Quadro", True),
    ("circuito", "Circuito", True),
    ("comando", "Comando", True),
    ("potencia", "Potência [VA]", True),
    ("tensao", "Tensão", True),
    ("ligacao", "Ligação", True),
    ("altura", "Altura [mm]", True),
    ("comprimento", "Comprimento [m]", False),
    ("x", "X [m]", False),
    ("y", "Y [m]", False),
    ("verificacao", "Verificação", False),
]
CHAVES = [c[0] for c in COLUNAS]
EDITAVEIS = [c[0] for c in COLUNAS if c[2]]
NUMERICAS = ("potencia", "altura", "comprimento", "x", "y")
GRUPOS = ["Quadros", "Tomadas", "Energia", "Iluminação", "Comandos", "Interruptores", "Caixas", "Eletrodutos",
          "Eletrocalhas", "Verticais", "Medição", "Aterramento", "SPDA", "Equipamentos", "Outros"]
SEM_PAVIMENTO = "Sem pavimento"
TOLERANCIA_SOBREPOSTO_MM = 1.0
PRIMEIRA_LINHA = 4  # linha 1 título, 2 ajuda, 3 cabeçalho


def coluna(indice):
    """Letra da coluna da planilha (0 = A)."""
    return chr(ord("A") + indice)


def letra(chave):
    return coluna(CHAVES.index(chave))


def _numero(texto):
    return float(str(texto).strip().replace(",", "."))


def texto(chave, valor):
    """Valor como aparece na planilha ('' para None)."""
    if valor is None:
        return ""
    if chave in NUMERICAS:
        casas = {"altura": 0, "potencia": 0}.get(chave, 2)
        valor = round(float(valor), casas)
        return f"{valor:.{casas}f}" if casas else f"{valor:.0f}"
    return str(valor)


def verificar(componentes):
    """Escreve em cada componente a ``verificacao`` (textos separados por '; ', ou '' se está tudo certo).

    Confere: carga sem circuito ou sem potência, luz sem comando, interruptor sem comando, comando sem luz ou
    sem interruptor, quadro sem planilha, fora de pavimento e dois símbolos no mesmo ponto.
    """
    luzes, interruptores = (
        {(c["pavimento"], letra) for c in componentes if c.get(papel) for letra in letras_do_comando(c.get("comando"))}
        for papel in ("luz", "interruptor"))
    for c in componentes:
        avisos = []
        if not c.get("pavimento"):
            avisos.append("fora de pavimento")
        if c.get("carga"):
            if not str(c.get("circuito") or "").strip():
                avisos.append("sem circuito")
            if (c.get("potencia") or 0) <= 0:
                avisos.append("potência zero")
        letras = letras_do_comando(c.get("comando"))
        if c.get("luz"):
            if not letras:
                avisos.append("luz sem comando")
            avisos += [f"comando {letra} sem interruptor no pavimento" for letra in letras
                       if (c["pavimento"], letra) not in interruptores]
        if c.get("interruptor"):
            if not letras:
                avisos.append("interruptor sem comando")
            elif len(letras) < c.get("secoes", 1):
                avisos.append(f"{len(letras)} de {c['secoes']} seções com comando")
            avisos += [f"comando {letra} sem luz no pavimento" for letra in letras
                       if (c["pavimento"], letra) not in luzes]
        if c.get("quadro_sem_planilha"):
            avisos.append("quadro sem planilha (Gerar planilha)")
        c["verificacao"] = avisos
    simbolos = [c for c in componentes if c.get("ponto") is not None]
    for i, a in enumerate(simbolos):
        for b in simbolos[i + 1:]:
            if a["pavimento"] == b["pavimento"] and math.dist(a["ponto"], b["ponto"]) <= TOLERANCIA_SOBREPOSTO_MM:
                a["verificacao"].append(f"no mesmo ponto que {b['nome']}")
                b["verificacao"].append(f"no mesmo ponto que {a['nome']}")
    for c in componentes:
        c["verificacao"] = "; ".join(c["verificacao"])
    return componentes


def _ordem_circuito(valor):
    texto_circuito = str(valor or "")
    digitos = "".join(ch for ch in texto_circuito if ch.isdigit())
    return (int(digitos) if digitos else 10 ** 6, texto_circuito)


def ordenar(componentes, pavimentos=()):
    """Por pavimento (na ordem dada, os sem pavimento no fim), grupo de ``GRUPOS``, quadro, circuito e tipo."""
    ordem = {nome: i for i, nome in enumerate(pavimentos)}

    def chave(c):
        pav = c.get("pavimento") or ""
        grupo = c.get("grupo") or "Outros"
        return (pav == "", ordem.get(pav, len(ordem)), pav, GRUPOS.index(grupo) if grupo in GRUPOS else len(GRUPOS),
                str(c.get("quadro") or ""), _ordem_circuito(c.get("circuito")), str(c.get("tipo") or ""), c["nome"])
    return sorted(componentes, key=chave)


def linhas(componentes):
    """[[texto de cada coluna]] dos componentes, na ordem de ``COLUNAS``."""
    resultado = []
    for c in componentes:
        valores = dict(c, pavimento=c.get("pavimento") or SEM_PAVIMENTO)
        resultado.append([texto(chave, valores.get(chave)) for chave in CHAVES])
    return resultado


def resumo(componentes):
    """(total de componentes, quantos têm alguma verificação, {grupo: quantidade})."""
    por_grupo = {}
    for c in componentes:
        por_grupo[c.get("grupo") or "Outros"] = por_grupo.get(c.get("grupo") or "Outros", 0) + 1
    return len(componentes), sum(1 for c in componentes if c.get("verificacao")), por_grupo


def alteracoes(componentes, lidas):
    """O que mudou na planilha em relação aos objetos.

    Args:
        componentes: os componentes atuais (por ``nome``).
        lidas: [{chave: texto}] lidas da planilha, com ``nome``.
    Returns:
        (mudanças [(nome, chave, valor novo)], erros [texto]); valores numéricos já convertidos, e só as
        colunas ``editaveis`` de cada componente.
    """
    por_nome = {c["nome"]: c for c in componentes}
    mudancas, erros = [], []
    for linha in lidas:
        c = por_nome.get(str(linha.get("nome", "")).strip())
        if c is None:
            continue
        for chave in c.get("editaveis", ()):
            if chave not in linha:
                continue
            novo, atual = str(linha[chave]).strip(), c.get(chave)
            if chave in NUMERICAS:
                if novo == texto(chave, atual):
                    continue
                try:
                    valor = _numero(novo)
                except ValueError:
                    erros.append(f"{c['nome']}: {dict((k, t) for k, t, _ in COLUNAS)[chave]} '{novo}' não é número")
                    continue
                if chave == "potencia" and valor < 0:
                    erros.append(f"{c['nome']}: potência negativa")
                    continue
                if atual is not None and abs(valor - float(atual)) < 0.5:
                    continue
                mudancas.append((c["nome"], chave, valor))
                continue
            if novo == str(atual if atual is not None else "").strip():
                continue
            opcoes = (c.get("opcoes") or {}).get(chave)
            if opcoes and novo not in opcoes:
                erros.append(f"{c['nome']}: {dict((k, t) for k, t, _ in COLUNAS)[chave]} '{novo}' não é uma das "
                             f"opções ({', '.join(opcoes)})")
                continue
            mudancas.append((c["nome"], chave, novo))
    return mudancas, erros
