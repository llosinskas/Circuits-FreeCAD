"""Planilha de revisão de componentes no documento (``core.revisao``): lê os componentes, escreve a
planilha e leva de volta aos objetos o que foi editado nela."""
import FreeCAD as App

from freecad.Circuits.core import revisao as regras
from freecad.Circuits.core import simbolos
from freecad.Circuits.core.caixa_combinada import caixa_de
from freecad.Circuits.core.simbolos import com_secoes
from freecad.Circuits.core.termotecnica import nome_do_material
from freecad.Circuits.objects.switch import secoes_do
from freecad.Circuits.services import identificacao, pavimentos
from freecad.Circuits.services.planilhas import limpar_planilha

MARCA = "revisao_componentes"
NOME = "Revisao_componentes"
COR_EDITAVEL = (1.0, 0.98, 0.8)
COR_AVISO = (1.0, 0.85, 0.85)
COR_CABECALHO = (0.85, 0.9, 1.0)
LARGURAS = {"nome": 130, "pavimento": 110, "grupo": 95, "tipo": 190, "descricao": 170, "verificacao": 330}
GRUPO_DA_CATEGORIA = {
    simbolos.TOMADA: "Tomadas", simbolos.ENERGIA: "Energia", simbolos.ILUMINACAO: "Iluminação",
    simbolos.QUADRO: "Quadros", simbolos.COMANDO: "Comandos", simbolos.PASSAGEM: "Caixas",
    simbolos.ATERRAMENTO: "Aterramento", simbolos.SPDA: "SPDA",
}
# chave da tabela -> propriedade do objeto
PROPRIEDADES = {"descricao": "Descricao", "quadro": "Quadro", "circuito": "Circuito", "comando": "Comando",
                "potencia": "Potencia", "tensao": "Tensao", "ligacao": "Ligacao", "altura": "Altura3D"}


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def _mm(valor):
    return float(valor.Value) if hasattr(valor, "Value") else float(valor)


def _texto_prop(obj, nome):
    valor = getattr(obj, nome, None)
    return None if valor is None else str(valor)


def _base(doc, obj, grupo, tipo):
    pav = pavimentos.pavimento_do_objeto(doc, obj)
    return {"nome": obj.Name, "obj": obj, "pavimento": pav.Label if pav is not None else "", "grupo": grupo,
            "tipo": tipo, "editaveis": (), "opcoes": {}, "ponto": None}


def _comprimento(obj):
    try:
        return float(obj.Shape.Length) / 1000.0
    except Exception:
        return None


def _do_ponto(doc, obj):
    dados = simbolos.CATALOGO[obj.Simbolo]
    categoria = dados["categoria"]
    c = _base(doc, obj, GRUPO_DA_CATEGORIA.get(categoria, "Outros"), dados["legenda"])
    base = obj.Placement.Base
    c.update(descricao=str(obj.Descricao), quadro=str(obj.Quadro), circuito=str(obj.Circuito),
             comando=str(getattr(obj, "Comando", "")), tensao=str(obj.Tensao), ligacao=str(obj.Ligacao),
             altura=_mm(obj.Altura3D) if hasattr(obj, "Altura3D") else None, x=base.x / 1000.0, y=base.y / 1000.0,
             ponto=(base.x, base.y), luz=identificacao.eh_ponto_de_luz(obj),
             interruptor=identificacao.eh_interruptor(obj))
    if categoria in simbolos.SEM_CARGA:
        c.update(potencia=None, editaveis=("descricao", "quadro", "circuito", "comando", "altura")
                 if categoria == simbolos.COMANDO else ("descricao", "altura"))
        if categoria != simbolos.COMANDO:
            c.update(circuito=None, comando=None, quadro=None, tensao=None, ligacao=None)
        if categoria == simbolos.QUADRO:
            c.update(circuito=str(obj.Circuito), descricao=str(obj.Descricao), editaveis=("descricao", "circuito",
                                                                                        "altura"))
            c["quadro_sem_planilha"] = not str(getattr(obj, "Planilha", "") or "").strip()
    else:
        c.update(potencia=float(obj.Potencia), carga=True, editaveis=tuple(regras.EDITAVEIS))
        if caixa_de(obj) is not None:  # na caixa do interruptor: a posição e a altura são as dele
            c.update(ponto=None, editaveis=tuple(e for e in regras.EDITAVEIS if e != "altura"))
    c["opcoes"] = {"tensao": list(obj.getEnumerationsOfProperty("Tensao")),
                   "ligacao": list(obj.getEnumerationsOfProperty("Ligacao"))}
    return c


def _do_interruptor(doc, obj):
    base = obj.Placement.Base
    c = _base(doc, obj, "Interruptores", com_secoes(f"Interruptor {obj.Tipo}".lower().capitalize(), secoes_do(obj)))
    c.update(circuito=str(obj.Circuito), comando=str(obj.Comando), altura=_mm(obj.Altura3D), x=base.x / 1000.0,
             y=base.y / 1000.0, ponto=(base.x, base.y), interruptor=True, secoes=secoes_do(obj),
             editaveis=("circuito", "comando", "altura"))
    return c


def _de_linha(doc, obj, grupo, tipo, altura=None):
    c = _base(doc, obj, grupo, tipo)
    c.update(comprimento=_comprimento(obj), altura=altura, descricao=obj.Label)
    return c


def componentes(doc):
    """Os componentes do projeto no formato de ``core.revisao``, com as verificações feitas."""
    from freecad.Circuits.services import bandejas, rede
    lista = []
    for obj in doc.Objects:
        tipo = _tipo(obj)
        try:
            if tipo == "Ponto" and getattr(obj, "Simbolo", "") in simbolos.CATALOGO:
                lista.append(_do_ponto(doc, obj))
            elif tipo == "Switch":
                lista.append(_do_interruptor(doc, obj))
            elif tipo in ("Outlet", "Lighting"):
                c = _base(doc, obj, "Tomadas" if tipo == "Outlet" else "Iluminação",
                          "Tomada (antiga)" if tipo == "Outlet" else "Luz (antiga)")
                c.update(circuito=_texto_prop(obj, "Circuito"), descricao=obj.Label)
                lista.append(c)
            elif rede.eh_eletroduto(obj):
                lista.append(_de_linha(doc, obj, "Eletrodutos", f"Eletroduto Ø{getattr(obj, 'Diametro', '')}\" "
                                       f"{getattr(obj, 'Tipo', '')} {getattr(obj, 'Material', '')} "
                                       f"{getattr(obj, 'Instalacao', '')}".replace("  ", " ").strip(),
                                       _mm(obj.Altura3D) if hasattr(obj, "Altura3D") else None))
            elif bandejas.eh_bandeja(obj):
                lista.append(_de_linha(doc, obj, "Eletrocalhas", f"{obj.TipoBandeja} {_mm(obj.Largura):.0f} × "
                                       f"{_mm(obj.Aba):.0f} mm", _mm(obj.AlturaBandeja)))
            elif hasattr(obj, "Points") and hasattr(obj, "FuncaoSPDA"):
                lista.append(_de_linha(doc, obj, "SPDA", f"Condutor de {str(obj.FuncaoSPDA).lower()} "
                                       f"{obj.SecaoSPDA} mm² ({nome_do_material(obj.MaterialSPDA).lower()})"))
            elif hasattr(obj, "Points") and hasattr(obj, "SecaoAterramento"):
                lista.append(_de_linha(doc, obj, "Aterramento", f"Cabo de cobre nu {obj.SecaoAterramento} mm²"))
            elif tipo == "ColunaMedicao":
                c = _base(doc, obj, "Medição", f"Colunas de medição, {obj.Medidores} medidores")
                c.update(descricao=str(getattr(obj, "Solucao", "")), x=obj.Placement.Base.x / 1000.0,
                         y=obj.Placement.Base.y / 1000.0)
                lista.append(c)
            elif tipo in ("Prumada", "SubidaVertical"):
                c = _base(doc, obj, "Verticais", "Prumada" if tipo == "Prumada" else "Subida vertical")
                c.update(descricao=obj.Label, comprimento=float(getattr(obj, "Comprimento", 0.0) or 0.0) / 1000.0
                         if tipo == "SubidaVertical" else None)
                lista.append(c)
            elif tipo == "SPDA":
                c = _base(doc, obj, "SPDA", f"SPDA NP {obj.Classe} ({str(obj.Metodo).lower()})")
                c.update(descricao=obj.Label)
                lista.append(c)
            elif hasattr(obj, "componente_biblioteca"):
                c = _base(doc, obj, "Equipamentos", "Componente da biblioteca")
                c.update(descricao=obj.Label, x=obj.Placement.Base.x / 1000.0, y=obj.Placement.Base.y / 1000.0)
                lista.append(c)
        except Exception as erro:  # um objeto quebrado não impede a tabela
            App.Console.PrintWarning(f"Revisão de componentes: {obj.Label} ficou de fora ({erro})\n")
    regras.verificar(lista)
    ordem = [p.Label for p in sorted(pavimentos.listar(doc), key=pavimentos.elevacao)]
    return regras.ordenar(lista, ordem)


def planilha(doc):
    return next((o for o in doc.Objects if hasattr(o, MARCA)), None)


def _conteudo(folha, celula):
    texto = str(folha.getContents(celula) or "")
    return texto[1:] if texto.startswith("'") else texto


def ler(folha):
    """[{chave: texto}] das linhas da planilha, a partir de ``PRIMEIRA_LINHA``, até a coluna A vazia."""
    lidas, linha = [], regras.PRIMEIRA_LINHA
    while True:
        nome = _conteudo(folha, f"A{linha}").strip()
        if not nome:
            return lidas
        lidas.append({chave: _conteudo(folha, f"{regras.coluna(i)}{linha}") for i, chave in enumerate(regras.CHAVES)})
        linha += 1


def pendentes(doc):
    """(mudanças, erros) do que foi editado na planilha e ainda não está nos objetos; ([], []) sem planilha."""
    folha = planilha(doc)
    if folha is None:
        return [], []
    return regras.alteracoes(componentes(doc), ler(folha))


def aplicar(doc, mudancas):
    """Grava as mudanças nos objetos e atualiza a identificação dos pontos. Devolve quantas foram gravadas."""
    gravadas = 0
    for nome, chave, valor in mudancas:
        obj = doc.getObject(nome)
        propriedade = PROPRIEDADES.get(chave)
        if obj is None or propriedade is None or not hasattr(obj, propriedade):
            continue
        if chave == "circuito" and isinstance(obj.Circuito, int):
            if not str(valor).isdigit():
                continue
            valor = int(valor)
        setattr(obj, propriedade, valor)
        gravadas += 1
    if gravadas:
        doc.recompute()
        identificacao.atualizar_anotacao(doc)
    return gravadas


def _juntar(folha, faixa):
    """Junta as células do título (já juntas de uma geração anterior, fica como está)."""
    try:
        folha.mergeCells(faixa)
    except Exception:
        pass


def gerar(doc):
    """Recria o conteúdo da planilha *Revisão de componentes* (a mesma planilha, se já existe).

    Returns:
        (planilha, componentes).
    """
    lista = componentes(doc)
    folha = planilha(doc)
    if folha is None:
        folha = doc.addObject("Spreadsheet::Sheet", NOME)
        folha.addProperty("App::PropertyString", MARCA, "Revisão", "Tabela de revisão dos componentes do projeto")
        setattr(folha, MARCA, "componentes")
        folha.Label = "Revisão de componentes"
    limpar_planilha(folha)
    ultima = regras.coluna(len(regras.COLUNAS) - 1)
    total, com_aviso, _ = regras.resumo(lista)
    folha.set("A1", f"'Revisão de componentes: {total} componente(s), {com_aviso} com verificação")
    folha.set("A2", "'Edite as colunas em amarelo e clique de novo em Revisão de componentes para levar as "
                    "mudanças aos objetos. As outras colunas são só leitura.")
    folha.setStyle("A1:A1", "bold")
    _juntar(folha, f"A1:{ultima}1")
    _juntar(folha, f"A2:{ultima}2")
    for i, (_, titulo, _) in enumerate(regras.COLUNAS):
        folha.set(f"{regras.coluna(i)}3", f"'{titulo}")
    folha.setStyle(f"A3:{ultima}3", "bold")
    folha.setBackground(f"A3:{ultima}3", COR_CABECALHO)
    for deslocamento, (c, valores) in enumerate(zip(lista, regras.linhas(lista))):
        linha = regras.PRIMEIRA_LINHA + deslocamento
        for i, (chave, valor) in enumerate(zip(regras.CHAVES, valores)):
            if valor == "":
                continue
            folha.set(f"{regras.coluna(i)}{linha}", valor if chave in regras.NUMERICAS else f"'{valor}")
        for chave in c.get("editaveis", ()):
            folha.setBackground(f"{regras.letra(chave)}{linha}", COR_EDITAVEL)
        if c.get("verificacao"):
            folha.setBackground(f"{regras.letra('verificacao')}{linha}", COR_AVISO)
    for chave, largura in LARGURAS.items():
        folha.setColumnWidth(regras.letra(chave), largura)
    doc.recompute()
    _na_pasta_planilhas(doc)
    return folha, lista


def _na_pasta_planilhas(doc):
    """Leva a planilha nova para a pasta *Planilhas* (a arrumação automática só roda depois de 1,5 s)."""
    from freecad.Circuits.services import estrutura
    try:
        if estrutura.ativa(doc):
            estrutura.organizar(doc)
    except Exception:
        pass
