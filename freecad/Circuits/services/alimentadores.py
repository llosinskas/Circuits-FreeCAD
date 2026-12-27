"""Alimentadores no documento (``core.distribuicao``): lê os quadros e os eletrodutos, grava a planilha
*Alimentadores* e leva para a planilha de cada quadro a origem, o cabo e o comprimento escolhidos."""
import FreeCAD as App

from freecad.Circuits.core import distribuicao as regras
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.services import parametros, planilhas, rede

MARCA = "alimentadores_do_projeto"
NOME = "Alimentadores"
CAMPOS = ("origem", "bitola", "comprimento_alimentador", "corrente_nominal_disjuntor")  # da linha 3 do quadro, editados na janela
LINHA_TITULOS = 3
PRIMEIRA_LINHA = 4
LARGURAS = (130, 120, 90, 120, 110, 170, 80, 150, 140, 170, 140, 110, 190, 140)
COR_CABECALHO = (0.85, 0.9, 1.0)
COR_AVISO = (1.0, 0.85, 0.85)


def _simbolos_dos_quadros(doc):
    """{nome da planilha: símbolo do quadro na planta}."""
    return {o.Planilha: o for o in doc.Objects if getattr(o, "Planilha", "") and hasattr(o, "Simbolo")}


def ler(doc):
    """(quadros de ``core.distribuicao.calcular``, nomes das medições e dos QTA)."""
    simbolos = _simbolos_dos_quadros(doc)
    try:
        entre, medicoes = rede.comprimentos_entre_quadros(doc)
        analise = rede.analisar(doc)
    except Exception as erro:  # sem a rede, valem os comprimentos digitados
        App.Console.PrintWarning(f"Alimentadores: eletrodutos não lidos ({erro})\n")
        entre, medicoes, analise = {}, {}, {"circuitos": []}
    outras = {nome for nomes in medicoes.values() for nome in nomes}
    outras |= {str(o.Descricao).strip() for o in doc.Objects if getattr(o, "Simbolo", "") == "qta"}
    quadros = []
    for folha in planilhas.listar_quadros(doc):
        digitado = planilhas.ler_quadro(folha)
        circuitos = planilhas.ler_circuitos_completos(folha)
        dados, _ = planilhas.ler_quadro_completo(folha, circuitos)
        simbolo = simbolos.get(folha.Name)
        nome = digitado.get("indentificacao_painel") or folha.Label
        nomes = {nome, folha.Label, folha.Name}
        distancias, origem = {}, digitado.get("origem", "")
        if simbolo is not None:
            nomes |= {str(simbolo.Descricao).strip(), simbolo.Label}
            origem = origem or str(getattr(simbolo, "Quadro", "")).strip()
            distancias = {f: entre[(s.Name, simbolo.Name)] for f, s in simbolos.items()
                          if (s.Name, simbolo.Name) in entre}
            ate = {m: entre[(m, simbolo.Name)] for m in medicoes if (m, simbolo.Name) in entre}
            citadas = [m for m in ate if origem.strip().casefold() in {r.casefold() for r in medicoes[m]}]
            if ate:  # a medição citada na origem ou a mais perto
                distancias[None] = min(ate[m] for m in citadas or ate)
        quadros.append({
            "id": folha.Name, "nome": nome, "nomes": nomes - {""}, "origem": origem, "dados": dados,
            "circuitos": circuitos, "circuito": str(getattr(simbolo, "Circuito", "") or "").strip(),
            "comprimento": regras_quadro.numero(digitado.get("comprimento_alimentador")), "rede": distancias,
            "comprimentos": {n: c["comprimento"] for n, c in rede.dados_dos_circuitos(doc, folha, analise).items()},
            "geral_automatico": regras_quadro.numero(digitado.get("corrente_nominal_disjuntor")) <= 0,
            "bitola_automatica": not digitado.get("bitola", "").strip(),
            "digitado": {campo: digitado.get(campo, "") for campo in CAMPOS},
        })
    return quadros, outras


def calcular(doc):
    """Resultado de ``core.distribuicao.calcular`` com os dados do documento."""
    quadros, outras = ler(doc)
    return regras.calcular(quadros, parametros.ler(doc), outras)


def aplicar(doc, valores):
    """Grava na planilha de cada quadro os campos de ``CAMPOS`` que mudaram.

    Args:
        valores: {nome da planilha: {campo: texto}}; texto vazio apaga (volta ao automático).
    Returns:
        Quantidade de quadros alterados.
    """
    alterados = 0
    for nome, campos in valores.items():
        folha = doc.getObject(nome)
        if folha is None:
            continue
        atual = planilhas.ler_quadro(folha)
        mudam = {c: str(v).strip() for c, v in campos.items() if str(v).strip() != atual.get(c, "").strip()}
        if not mudam:
            continue
        alterados += 1
        planilhas.completar_cabecalho_quadro(folha)
        for campo, texto in mudam.items():
            celula = planilhas.celula_do_campo(folha, campo)
            if texto:
                folha.set(celula, f"'{texto}" if campo == "origem" else texto)
            else:
                folha.clear(celula)
    if alterados:
        doc.recompute()
    return alterados


def planilha(doc):
    return next((o for o in doc.Objects if hasattr(o, MARCA)), None)


def gravar_planilha(doc, resultado):
    """Refaz a planilha *Alimentadores* (a mesma, se já existe) com a tabela e os avisos."""
    folha = planilha(doc)
    if folha is None:
        folha = doc.addObject("Spreadsheet::Sheet", NOME)
        folha.addProperty("App::PropertyString", MARCA, "Quadro", "Alimentadores e queda de tensão total do projeto")
        setattr(folha, MARCA, "NBR 5410")
        folha.Label = NOME
    planilhas.limpar_planilha(folha)
    folha.set("A1", f"'Alimentadores e queda de tensão total (limite de {resultado['limite']:g} %)".replace(".", ","))
    folha.set("A2", "'Resultado do botão Alimentadores: clique nele de novo para atualizar. As edições aqui não voltam "
                    "aos quadros.")
    colunas = [planilhas.layout.coluna(i) for i in range(len(regras.COLUNAS))]
    ultima = colunas[-1]
    for coluna, titulo, largura in zip(colunas, regras.COLUNAS, LARGURAS):
        folha.set(f"{coluna}{LINHA_TITULOS}", f"'{titulo}")
        folha.setColumnWidth(coluna, largura)
    folha.setStyle("A1:A1", "bold")
    folha.setStyle(f"A{LINHA_TITULOS}:{ultima}{LINHA_TITULOS}", "bold")
    folha.setBackground(f"A{LINHA_TITULOS}:{ultima}{LINHA_TITULOS}", COR_CABECALHO)
    linha = PRIMEIRA_LINHA
    for dados, valores in zip(resultado["alimentadores"], regras.tabela(resultado)):
        for coluna, valor in zip(colunas, valores):
            if valor:
                folha.set(f"{coluna}{linha}", f"'{valor}")
        if dados["ok"] is not True:
            folha.setBackground(f"M{linha}:M{linha}", COR_AVISO)
        linha += 1
    for aviso in resultado["avisos"]:
        linha += 1
        folha.set(f"A{linha}", f"'{aviso}")
    doc.recompute()
    from freecad.Circuits.services import estrutura
    try:
        if estrutura.ativa(doc):
            estrutura.organizar(doc)  # a arrumação automática só roda depois de 1,5 s
    except Exception:
        pass
    return folha


def para_o_unifilar(doc):
    """({nome da planilha do quadro: textos do alimentador}, {nome da planilha: aviso da queda total})."""
    try:
        linhas = calcular(doc)["alimentadores"]
    except Exception as erro:
        App.Console.PrintWarning(f"Alimentadores fora do unifilar: {erro}\n")
        return {}, {}
    avisos = {a["id"]: f"queda total de {a['total']:.1f} %".replace(".", ",") + f", acima de {a['limite']:g} %: use o botão "
                       "Alimentadores." for a in linhas if not a["falta"] and a["total"] > a["limite"] + 1e-9}
    return {a["id"]: regras.linhas_do_unifilar(a) for a in linhas}, avisos


def fios(doc):
    """[(nome da planilha do quadro, {(seção, função): m})] do cabo de cada alimentador."""
    return [(a["id"], regras.condutores(a)) for a in calcular(doc)["alimentadores"]]
