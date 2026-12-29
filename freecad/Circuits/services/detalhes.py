"""Detalhamentos do projeto no documento (``core.detalhes``): acha os detalhes típicos que o projeto usa,
desenha cada um (cotado, num ``App::Part`` que o usuário pode mover), puxa os detalhes que outros botões já
desenharam, grava a planilha *Detalhamentos* e monta as folhas de detalhes."""
import re

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import detalhe_quadro
from freecad.Circuits.core import detalhes as regras
from freecad.Circuits.core import folhas as regras_folhas
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core import quadro_3d as regras_quadro_3d
from freecad.Circuits.core import simbolos
from freecad.Circuits.services import folhas, pavimentos, planilhas, quadro_3d, spda
from freecad.Circuits.services.planilhas import limpar_planilha

MARCA = "detalhe_tipico"  # App::Part do detalhe: chave dele (ex.: "quadro_frontal:Ponto003")
MARCA_PLANILHA = "detalhamentos_do_projeto"
CONTEUDO_DETALHES = "detalhes"
CONTEUDO_QUADRO = "quadro_detalhe:"  # + o nome do símbolo (ou da planilha): a folha própria do quadro
MARCA_CONTEUDO = folhas.MARCA_CONTEUDO
FOLGA_MM = 1500.0  # entre os detalhes no modelo
LARGURA_ARRANJO_MM = 30000.0
PASSO_CAMADA_MM = 0.02  # no detalhe do quadro, entre uma forma e a que a cobre
LUZ_PROPRIA = 0.25  # do FreeCAD 1.1 em diante: parte da cor que não depende da iluminação da vista
AFASTAMENTO_MM = 10000.0  # do desenho do projeto até os detalhes
COR_TITULO = (0.85, 0.9, 1.0)


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def _mm(valor):
    return float(valor.Value) if hasattr(valor, "Value") else float(valor)


def _nomes_dos_pavimentos(doc, objetos):
    nomes = []
    for obj in objetos:
        pav = pavimentos.pavimento_do_objeto(doc, obj)
        nome = pav.Label if pav is not None else "sem pavimento"
        if nome not in nomes:
            nomes.append(nome)
    return ", ".join(nomes)


def _item(tipo, chave, ocorrencias, aplicacao, dados=None, titulo=None, fonte=None, escala=None):
    titulo_padrao, descricao, escala_padrao, referencia = regras.CATALOGO.get(tipo, (titulo, "", escala, ""))
    return {"tipo": tipo, "chave": chave, "titulo": titulo or titulo_padrao, "descricao": descricao,
            "escala": escala or escala_padrao, "referencia": referencia, "ocorrencias": ocorrencias,
            "aplicacao": aplicacao, "dados": dados or {}, "fonte": fonte}


def _pe_direito(doc):
    lista = pavimentos.listar(doc)
    alturas = [float(pavimentos.altura(p)) for p in lista if float(pavimentos.altura(p) or 0) > 0]
    return min(alturas) if alturas else 2800.0


def quadros_com_detalhe(doc):
    """Planilhas dos quadros que têm detalhe: as ligadas a um símbolo de quadro com dispositivos (não os de
    medição nem o gerador) e as sem símbolo que já têm circuitos."""
    resultado = []
    for folha in planilhas.listar_quadros(doc):
        simbolo = quadro_3d.simbolo_da_planilha(doc, folha)
        if quadro_3d.eh_quadro_com_planilha(doc, simbolo) if simbolo is not None else planilhas.ler_circuitos(folha):
            resultado.append(folha)
    return resultado


def item_do_quadro(doc, folha):
    """O detalhe do quadro da planilha ``folha``, com a montagem e as escolhas gravadas nela."""
    simbolo = quadro_3d.simbolo_da_planilha(doc, folha)
    config = quadro_3d.ler_config(folha)
    quadro, circuitos = quadro_3d.dados_do_quadro(folha)
    sigla = str((getattr(simbolo, "Descricao", "") if simbolo is not None else "")
                or quadro.get("indentificacao_painel", "") or folha.Label)
    dados = {"montagem": regras_quadro_3d.montar(quadro, circuitos, config), "sigla": sigla, "quadro": quadro,
             "circuitos": circuitos, "folha": folha.Name,
             "altura_montagem": _mm(simbolo.Altura3D) if hasattr(simbolo, "Altura3D") else None}
    origem = simbolo if simbolo is not None else folha
    onde = _nomes_dos_pavimentos(doc, [simbolo]) if simbolo is not None else "sem símbolo na planta"
    return _item("quadro_frontal", f"quadro_frontal:{origem.Name}", 1, f"Quadro {sigla} ({onde})", dados,
                 titulo=f"Quadro {sigla}", escala=config["escala"] or None)


def levantar(doc):
    """Os detalhes que o projeto usa, na ordem do catálogo, e os já desenhados por outros botões, numerados."""
    pontos = [o for o in doc.Objects if _tipo(o) == "Ponto" and getattr(o, "Simbolo", "") in simbolos.CATALOGO]
    interruptores = [o for o in doc.Objects if _tipo(o) == "Switch"]
    por_simbolo = {}
    for o in pontos:
        por_simbolo.setdefault(o.Simbolo, []).append(o)
    itens = []
    montados = [o for o in pontos if simbolos.CATALOGO[o.Simbolo]["categoria"] not in
                (simbolos.ATERRAMENTO, simbolos.SPDA, simbolos.PASSAGEM)] + interruptores
    if montados:
        alturas = [(simbolos.CATALOGO[o.Simbolo]["legenda"], _mm(o.Altura3D)) for o in montados
                   if _tipo(o) == "Ponto" and hasattr(o, "Altura3D")]
        alturas += [(f"Interruptor {str(o.Tipo).lower()}", _mm(o.Altura3D)) for o in interruptores]
        itens.append(_item("alturas_montagem", "alturas_montagem", len(montados),
                           f"{len(montados)} ponto(s): {_nomes_dos_pavimentos(doc, montados)}",
                           {"pontos": alturas, "pe_direito": _pe_direito(doc)}))
    from freecad.Circuits.services import bandejas, rede
    eletrodutos = [o for o in rede.listar_eletrodutos(doc) if hasattr(o, "Points")]
    if eletrodutos:
        instalacoes = [str(getattr(o, "Instalacao", "")) for o in eletrodutos]
        diametros = [str(getattr(o, "Diametro", "3/4")) for o in eletrodutos]
        mais_comum = max(set(diametros), key=diametros.count)
        itens.append(_item("eletroduto_embutido", "eletroduto_embutido", len(eletrodutos),
                           f"{len(eletrodutos)} eletroduto(s): {_nomes_dos_pavimentos(doc, eletrodutos)}",
                           {"teto": any("teto" in i.lower() or not i for i in instalacoes),
                            "piso": any("piso" in i.lower() for i in instalacoes), "rotulo": f"Ø{mais_comum}\""}))
    caixas = por_simbolo.get("caixa_passagem", [])
    if caixas:
        largura, prof, altura = simbolos.CATALOGO["caixa_passagem"]["caixa_mm"]
        itens.append(_item("caixa_passagem", "caixa_passagem", len(caixas),
                           f"{len(caixas)} caixa(s): {_nomes_dos_pavimentos(doc, caixas)}",
                           {"dims": (largura, prof, altura)}))
    secoes = {}
    for o in bandejas.listar(doc):
        chave = (str(o.TipoBandeja), round(_mm(o.Largura)), round(_mm(o.Aba)), round(_mm(o.AlturaBandeja)),
                 bool(getattr(o, "Tampa", False)))
        secoes.setdefault(chave, []).append(o)
    for n, ((tipo, largura, aba, altura, tampa), objs) in enumerate(sorted(secoes.items()), start=1):
        nome = f"{regras_bandeja_nome(tipo)} {largura} x {aba}"
        itens.append(_item("eletrocalha_suporte", f"eletrocalha_suporte:{tipo}:{largura}:{aba}:{altura}", len(objs),
                           f"{len(objs)} trecho(s): {_nomes_dos_pavimentos(doc, objs)}",
                           {"largura": largura, "aba": aba, "altura": altura, "tampa": tampa, "tipo": nome,
                            "pe_direito": _pe_direito(doc)}, titulo=f"{nome} suspensa"))
    for folha in quadros_com_detalhe(doc):
        try:
            itens.append(item_do_quadro(doc, folha))
        except Exception as erro:
            App.Console.PrintWarning(f"Detalhamentos: o quadro {folha.Label} ficou de fora ({erro})\n")
    spdas = [o for o in doc.Objects if _tipo(o) == "SPDA"]
    resultados = []
    for o in spdas:
        try:
            resultados.append(o.Proxy.resultado(o))
        except Exception:
            continue
    hastes = len(por_simbolo.get("haste_aterramento", [])) + sum(len(r["hastes"]) for r in resultados)
    condutores = [o for o in doc.Objects if hasattr(o, "Points") and (hasattr(o, "SecaoAterramento") or str(
        getattr(o, "FuncaoSPDA", "")) == "Anel de aterramento")]
    if hastes or condutores or por_simbolo.get("caixa_inspecao"):
        secao = 50
        if condutores:
            primeira = condutores[0]
            secao = str(getattr(primeira, "SecaoAterramento", getattr(primeira, "SecaoSPDA", 50)))
        elif resultados:
            secao = resultados[0]["secoes"]["aterramento"]
        comprimento = float(getattr(spdas[0], "ComprimentoHaste", 2400.0)) if spdas else 2400.0
        itens.append(_item("aterramento", "aterramento", hastes or len(condutores),
                           f"{hastes} haste(s), {len(condutores)} condutor(es) de aterramento",
                           {"comprimento_haste": _mm(comprimento), "secao": secao}))
    beps = por_simbolo.get("bep", []) + por_simbolo.get("bel", [])
    if beps:
        itens.append(_item("bep", "bep", len(beps), f"{len(beps)} barramento(s): {_nomes_dos_pavimentos(doc, beps)}"))
    do_spda = spda.dados_do_detalhe(doc)
    captores = len(por_simbolo.get("captor_franklin", [])) + sum(len(r["captores"]) for r in resultados)
    if captores:
        altura = _mm(getattr(spdas[0], "AlturaCaptor", 3000.0)) if spdas else 3000.0
        itens.append(_item("spda_captor", "spda_captor", captores, f"{captores} captor(es) Franklin",
                           dict(do_spda or {}, altura_mastro=altura)))
    terminais = len(por_simbolo.get("terminal_aereo", [])) + sum(len(r["minicaptores"]) for r in resultados)
    if terminais:
        itens.append(_item("spda_terminal", "spda_terminal", terminais, f"{terminais} terminal(is) aéreo(s)",
                           do_spda))
    descidas = len(por_simbolo.get("descida_spda", [])) + sum(len(r["descidas"]) for r in resultados) + sum(
        1 for o in doc.Objects if str(getattr(o, "FuncaoSPDA", "")) == "Descida")
    if descidas:
        dados = dict(do_spda or {})
        if spdas:
            dados.update(profundidade=_mm(spdas[0].ProfundidadeAnel), afastamento=_mm(spdas[0].AfastamentoAnel))
            if resultados:
                dados["conector"] = resultados[0]["transicao"]
        itens.append(_item("spda_descida", "spda_descida", descidas, f"{descidas} descida(s)", dados))
    if do_spda:
        for chave in regras.detalhes_do_spda(do_spda["material"]):
            itens.append(_item(chave, chave, 1, f"SPDA em {spda.termotecnica.nome_do_material(do_spda['material']).lower()}", do_spda))
    # os que outros botões já desenharam
    for obj in doc.Objects:
        if obj.Name.startswith("Detalhes_verticais") or obj.Label.startswith("Detalhes_verticais"):
            titulo, escala = regras.EXISTENTES["Detalhes_verticais"]
            itens.append(_item("existente", f"existente:{obj.Name}", len(getattr(obj, "Group", [])),
                               "Detalhar verticais", titulo=titulo, fonte=obj.Name, escala=escala))
        for marca in ("mural_de", "esquema_grupo_de"):
            if hasattr(obj, marca) and hasattr(obj, "Group"):
                titulo, escala = regras.EXISTENTES[marca]
                itens.append(_item("existente", f"existente:{obj.Name}", 1, obj.Label, titulo=f"{titulo} - {obj.Label}"
                                   if marca == "mural_de" else titulo, fonte=obj.Name, escala=escala))
    for item in itens:
        if item["tipo"] == "existente":
            item["descricao"] = "Desenhado pelo próprio botão; puxado para a planilha e para as folhas"
            item["referencia"] = ""
    return regras.numerar(itens)


def regras_bandeja_nome(tipo):
    from freecad.Circuits.core import bandejas as regras_bandejas
    return regras_bandejas.TIPOS.get(tipo, "Eletrocalha")


# --- desenho no modelo ---------------------------------------------------------------------------------

def existentes(doc):
    """{chave: App::Part} dos detalhes desenhados antes."""
    return {getattr(o, MARCA): o for o in doc.Objects if hasattr(o, MARCA)}


def _limites_do_projeto(doc):
    """(xmax, ymax) do desenho do projeto (sem os detalhes), para os detalhes ficarem à direita."""
    xmax, ymax, achou = 0.0, 0.0, False
    for obj in doc.Objects:
        if hasattr(obj, MARCA) or any(hasattr(p, MARCA) for p in obj.InList):
            continue
        if not obj.isDerivedFrom("Part::Feature") and not hasattr(obj, "Points"):
            continue
        try:
            caixa = obj.Shape.BoundBox
        except Exception:
            continue
        if not caixa.isValid() or caixa.XLength > 1e7:
            continue
        xmax, ymax = (max(xmax, caixa.XMax), max(ymax, caixa.YMax)) if achou else (caixa.XMax, caixa.YMax)
        achou = True
    return xmax, ymax


def _cor(texto):
    """"#rrggbb" em (r, g, b) de 0 a 1."""
    return tuple(int(texto[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _sem_brilho(vista):
    """Cor chapada, como no papel: sem o especular, que no 1.0 clareia a face de frente para a câmera, e com um
    pouco de luz própria, porque a iluminação do 1.1 deixa o branco cinza."""
    materiais = list(getattr(vista, "ShapeAppearance", ()) or ())
    escurece = tuple(int(n) for n in App.Version()[:2]) >= (1, 1)
    for material in materiais:
        material.SpecularColor, material.Shininess = (0.0, 0.0, 0.0), 0.0
        if escurece:
            material.EmissiveColor = tuple(LUZ_PROPRIA * c for c in material.DiffuseColor[:3])
    if materiais:
        vista.ShapeAppearance = materiais


def _limites_do_conjunto(conjunto):
    """(xmin, ymin) do detalhe desenhado, no modelo."""
    caixas = [f.Shape.BoundBox for f in conjunto.Group if f.isDerivedFrom("Part::Feature")]
    base = conjunto.Placement.Base
    return (base.x + min((c.XMin for c in caixas), default=0.0), base.y + min((c.YMin for c in caixas), default=0.0))


def _preencher_quadro(doc, conjunto, desenho):
    """O detalhe do quadro dentro do ``App::Part``: um objeto por cor e espessura (as faces um pouco mais altas
    na ordem do desenho, para a de cima cobrir a de baixo) e os textos por coluna. O desenho completo fica
    guardado no conjunto, e a folha usa esse (``folhas.svg_do_objeto``)."""
    if not hasattr(conjunto, folhas.DESENHO_PRONTO):
        conjunto.addProperty("App::PropertyString", folhas.DESENHO_PRONTO, "Detalhe", "Desenho para a folha")
        conjunto.setEditorMode(folhas.DESENHO_PRONTO, 2)
    setattr(conjunto, folhas.DESENHO_PRONTO, detalhe_quadro.codificar(desenho))
    grupos = {}
    for n, f in enumerate(desenho["formas"]):
        z = n * PASSO_CAMADA_MM
        pontos = [App.Vector(x, y, z) for x, y in f["pontos"]]
        fio = Part.makePolygon(pontos + pontos[:1] if f["fechada"] else pontos)
        forma = Part.Face(fio) if f["cheio"] else fio
        grupos.setdefault((f["cheio"], f["cor"], f["espessura"] if f["cor"] else 0, f["tracejada"]), []).append(forma)
    objetos = []
    for n, ((cheio, cor, espessura, tracejada), formas) in enumerate(grupos.items(), start=1):
        objeto = doc.addObject("Part::Feature", "Detalhe_quadro")
        objeto.Label = f"{conjunto.Label} - desenho {n}"
        objeto.Shape = Part.makeCompound(formas)
        objetos.append(objeto)
        vista = getattr(objeto, "ViewObject", None)
        if vista is None or not hasattr(vista, "LineColor"):
            continue
        vista.LineColor = _cor(cor or cheio)
        vista.LineWidth = max(1.0, espessura * 4.0)
        vista.PointSize = 1.0
        if cheio:
            vista.ShapeColor = _cor(cheio)
            _sem_brilho(vista)
        if tracejada:
            vista.DrawStyle = "Dashed"
    altura_z = len(desenho["formas"]) * PASSO_CAMADA_MM
    for bloco in detalhe_quadro.textos_agrupados(desenho["rotulos"]):
        base = App.Placement(App.Vector(bloco["x"], bloco["y"], altura_z),
                             App.Rotation(App.Vector(0, 0, 1), bloco["angulo"]))
        texto = Draft.make_text(bloco["linhas"], placement=base, height=bloco["altura"])
        objetos.append(texto)
        vista = getattr(texto, "ViewObject", None)
        for nome, valor in (("FontSize", bloco["altura"]), ("LineSpacing", bloco["passo"] / bloco["altura"] or 1.0),
                            ("Justification", {"middle": "Center", "end": "Right"}.get(bloco["ancora"], "Left")),
                            ("TextColor", _cor(bloco["cor"]))):
            if vista is not None and hasattr(vista, nome):
                setattr(vista, nome, valor)
    for obj in objetos:
        conjunto.addObject(obj)


def _preencher(doc, conjunto, desenho):
    """Recria dentro do ``App::Part`` as arestas, as tracejadas e os textos do desenho (coordenadas locais)."""
    for filho in list(conjunto.Group):
        doc.removeObject(filho.Name)
    if desenho.get("formas"):
        _preencher_quadro(doc, conjunto, desenho)
        return
    arestas = [Part.makeLine(App.Vector(a, b, 0), App.Vector(c, e, 0)) for a, b, c, e in desenho["linhas"]
               if (a, b) != (c, e)]
    arestas += [Part.makeCircle(r, App.Vector(cx, cy, 0)) for cx, cy, r in desenho["circulos"] if r > 0]
    objetos = []
    if arestas:
        linhas = doc.addObject("Part::Feature", "Detalhe_linhas")
        linhas.Label = f"{conjunto.Label} - linhas"
        linhas.Shape = Part.makeCompound(arestas)
        objetos.append(linhas)
    tracejadas = [Part.makeLine(App.Vector(a, b, 0), App.Vector(c, e, 0)) for a, b, c, e in desenho["tracejadas"]
                  if (a, b) != (c, e)]
    if tracejadas:
        traco = doc.addObject("Part::Feature", "Detalhe_tracejado")
        traco.Label = f"{conjunto.Label} - tracejado"
        traco.Shape = Part.makeCompound(tracejadas)
        if getattr(traco, "ViewObject", None) is not None:
            traco.ViewObject.DrawStyle = "Dashed"
        objetos.append(traco)
    for x, y, texto, altura, angulo in desenho["textos"]:
        objetos.append(Draft.make_text([texto], placement=App.Placement(App.Vector(x, y, 0),
                                                                        App.Rotation(App.Vector(0, 0, 1), angulo)),
                                       height=altura))
    for obj in objetos:
        conjunto.addObject(obj)
        vista = getattr(obj, "ViewObject", None)
        if vista is not None and hasattr(vista, "LineColor"):
            vista.LineColor = (0.0, 0.0, 0.0)
        if vista is not None and hasattr(vista, "TextColor"):
            vista.TextColor = (0.0, 0.0, 0.0)
    for obj, (_, _, _, altura, _) in zip(objetos[len(objetos) - len(desenho["textos"]):], desenho["textos"]):
        vista = getattr(obj, "ViewObject", None)
        if vista is not None and hasattr(vista, "FontSize"):
            vista.FontSize = altura  # a folha usa esta altura (``folhas.svg_do_objeto``)


def desenhar(doc, itens, apagar=True):
    """Desenha (ou refaz) os detalhes típicos dos ``itens`` e grava em cada item o ``desenho`` (Label) e o
    ``objeto`` (Name). Os já desenhados ficam onde o usuário os deixou; os novos vão à direita do projeto,
    em linhas. Com ``apagar``, os detalhes que não estão em ``itens`` (não se aplicam mais) são apagados; sem ele,
    só os ``itens`` mudam, e um novo vai para baixo dos que já existem. Devolve a quantidade desenhada."""
    antigos = existentes(doc)
    chaves = {i["chave"] for i in itens}
    for chave, conjunto in antigos.items() if apagar else ():
        if chave not in chaves:
            for filho in list(conjunto.Group):
                doc.removeObject(filho.Name)
            doc.removeObject(conjunto.Name)
    novos, desenhos = [], {}
    for item in itens:
        if item["tipo"] == "existente":
            fonte = doc.getObject(item["fonte"])
            item["desenho"], item["objeto"] = (fonte.Label, fonte.Name) if fonte is not None else ("", "")
            continue
        desenhos[item["chave"]] = regras.desenho(item["tipo"], item["dados"])
        if item["chave"] not in antigos:
            novos.append(item)
    esquerda, topo = _limites_do_projeto(doc)
    esquerda += AFASTAMENTO_MM
    if not apagar and antigos and novos:
        caixas = [_limites_do_conjunto(c) for c in antigos.values()]
        esquerda, topo = min(c[0] for c in caixas), min(c[1] for c in caixas) - FOLGA_MM
    tamanhos = []
    for item in novos:
        x0, y0, x1, y1 = regras.limites(desenhos[item["chave"]])
        tamanhos.append((x1 - x0, y1 - y0))
    posicoes = dict(zip((i["chave"] for i in novos), regras.arranjo(tamanhos, LARGURA_ARRANJO_MM, FOLGA_MM)))
    for item in itens:
        if item["tipo"] == "existente":
            continue
        desenho = desenhos[item["chave"]]
        conjunto = antigos.get(item["chave"])
        if conjunto is None or doc.getObject(conjunto.Name) is None:
            conjunto = doc.addObject("App::Part", "Detalhe")
            conjunto.addProperty("App::PropertyString", MARCA, "Detalhe", "Detalhe típico do projeto")
            setattr(conjunto, MARCA, item["chave"])
            x0, y0, _, _ = regras.limites(desenho)
            px, py = posicoes[item["chave"]]
            conjunto.Placement = App.Placement(App.Vector(esquerda + px - x0, topo + py - y0, 0),
                                               App.Rotation())
        conjunto.Label = f"{item['codigo']} - {item['titulo']}"
        _preencher(doc, conjunto, desenho)
        item["desenho"], item["objeto"] = conjunto.Label, conjunto.Name
    doc.recompute()
    return len(desenhos)


# --- planilha -------------------------------------------------------------------------------------------

def planilha(doc):
    return next((o for o in doc.Objects if hasattr(o, MARCA_PLANILHA)), None)


def gravar_planilha(doc, itens):
    """Recria o conteúdo da planilha *Detalhamentos* (código, detalhe, descrição, onde se aplica, ocorrências,
    escala, referência, desenho e folha)."""
    folha = planilha(doc)
    if folha is None:
        folha = doc.addObject("Spreadsheet::Sheet", "Detalhamentos")
        folha.addProperty("App::PropertyString", MARCA_PLANILHA, "Detalhamentos", "Lista dos detalhes do projeto")
        setattr(folha, MARCA_PLANILHA, "detalhes")
        folha.Label = "Detalhamentos"
    limpar_planilha(folha)
    ultima = chr(ord("A") + len(regras.COLUNAS) - 1)
    folha.set("A1", f"'Detalhamentos do projeto: {len(itens)} detalhe(s)")
    folha.setStyle("A1:A1", "bold")
    for i, titulo in enumerate(regras.COLUNAS):
        folha.set(f"{chr(ord('A') + i)}3", f"'{titulo}")
    folha.setStyle(f"A3:{ultima}3", "bold")
    folha.setBackground(f"A3:{ultima}3", COR_TITULO)
    for n, valores in enumerate(regras.tabela(itens), start=4):
        for i, valor in enumerate(valores):
            if valor:
                folha.set(f"{chr(ord('A') + i)}{n}", f"'{valor}")
    for coluna, largura in zip("ABCDEFGHI", (60, 220, 330, 260, 80, 60, 110, 230, 170)):
        folha.setColumnWidth(coluna, largura)
    doc.recompute()
    from freecad.Circuits.services import estrutura
    try:
        if estrutura.ativa(doc):
            estrutura.organizar(doc)
    except Exception:
        pass
    return folha


# --- folhas ------------------------------------------------------------------------------------------

def folhas_marcadas(doc, conteudo):
    return [f for f in folhas.listar_folhas(doc) if str(getattr(f, MARCA_CONTEUDO, "")) == conteudo]


def marcar_folha(folha, conteudo):
    if not hasattr(folha, MARCA_CONTEUDO):
        folha.addProperty("App::PropertyString", MARCA_CONTEUDO, "Circuits", "O que a bancada põe nesta folha")
    setattr(folha, MARCA_CONTEUDO, conteudo)


def limpar_folha(doc, folha):
    """Tira da folha as vistas da bancada e os títulos delas (para montar de novo)."""
    for vista in list(getattr(folha, "Views", [])):
        if hasattr(vista, folhas.MARCA_VISTA) or hasattr(vista, folhas.MARCA_TITULO):
            try:
                folha.removeView(vista)
            except Exception:
                pass
            if doc.getObject(vista.Name) is not None:
                doc.removeObject(vista.Name)


def apagar_folha(doc, folha):
    """Apaga a folha com as vistas e o carimbo (os nomes são lidos antes: o objeto apagado não responde mais)."""
    modelo = getattr(folha, "Template", None)
    nome_modelo = modelo.Name if modelo is not None else ""
    limpar_folha(doc, folha)
    for nome in [v.Name for v in getattr(folha, "Views", [])]:
        if doc.getObject(nome) is not None:
            doc.removeObject(nome)
    doc.removeObject(folha.Name)
    if nome_modelo and doc.getObject(nome_modelo) is not None:
        doc.removeObject(nome_modelo)


def _rotular(vista, rotulo, escala):
    """Título da vista (guardado na vista: o ``Label`` pode ganhar número se repetir) e a escala fixa."""
    vista.Label = rotulo
    info = folhas._info(vista)
    info["rotulo"] = rotulo
    if escala:
        info["escala"] = escala
    folhas._gravar_info(vista, info)


def distribuir_em_folhas(doc, entradas, conteudo, titulo, formato):
    """Põe os objetos em folhas marcadas com ``conteudo`` (reaproveitadas, limpas, se são do mesmo formato),
    abrindo outra folha quando a próxima vista não cabe.

    Args:
        entradas: [(objeto, rótulo da vista, escala fixa ou None)].
    Returns:
        [(rótulo, folha)] na ordem das entradas (folha None se o objeto não tem desenho; a tabela dividida
        repete o rótulo, uma vez por folha).
    """
    with folhas.em_lote(doc):
        return _distribuir(doc, entradas, conteudo, titulo, formato)


def _distribuir(doc, entradas, conteudo, titulo, formato):
    reaproveitar = folhas_marcadas(doc, conteudo)
    outro_formato = [f for f in reaproveitar if str(getattr(f, folhas.MARCA_FOLHA, "")) != formato]
    reaproveitar = [f for f in reaproveitar if f not in outro_formato]
    for folha in reaproveitar:
        limpar_folha(doc, folha)
    usadas, resultado = [], []

    def proxima():
        if usadas:  # a anterior está completa: agora sim, desenha
            folhas.organizar(doc, usadas[-1])
        folha = reaproveitar.pop(0) if reaproveitar else folhas.nova_folha(doc, formato, titulo)
        marcar_folha(folha, conteudo)
        usadas.append(folha)
        return folha

    atual = None
    for obj, rotulo, escala in entradas:
        if obj is None:
            resultado.append((rotulo, None))
            continue
        if atual is None:
            atual = proxima()
        if folhas.paginas_da_tabela(obj, formato):  # a tabela comprida usa folhas inteiras, quantas precisar
            paginas = folhas.inserir_tabela_dividida(doc, atual, obj, proxima, rotulo)
            atual = paginas[-1][0]
            resultado += [(rotulo, folha) for folha, _ in paginas]
            continue
        vistas = folhas.inserir(doc, atual, [obj])
        if not vistas:
            resultado.append((rotulo, None))
            continue
        vista = vistas[0]
        _rotular(vista, rotulo, escala)
        if len(folhas._vistas(atual)) > 1 and not folhas.cabe(doc, atual):
            folhas.remover_vista(doc, atual, vista)
            atual = proxima()
            vista = folhas.inserir(doc, atual, [obj])[0]
            _rotular(vista, rotulo, escala)
        resultado.append((rotulo, atual))
    if atual is not None:
        folhas.organizar(doc, atual)
    for folha in reaproveitar + outro_formato:  # as que sobraram de uma montagem anterior
        apagar_folha(doc, folha)
    folhas.renumerar(doc)
    for n, folha in enumerate(usadas, start=1):
        folha.Label = f"Folha {folhas.listar_folhas(doc).index(folha) + 1:02d} - {titulo}" + (
            f" {n}" if len(usadas) > 1 else "")
    folhas._recomputar(doc)
    return resultado


def _formato_do_quadro(item):
    """Formato da folha própria do detalhe do quadro, ou "" se ele vai com os outros detalhes."""
    if item["tipo"] != "quadro_frontal":
        return ""
    escolha = item["dados"]["montagem"]["config"]["folha"]
    if escolha != "auto":
        return escolha if escolha in regras_folhas.FORMATOS else ""
    x0, y0, x1, y1 = regras.limites(regras.desenho(item["tipo"], item["dados"]))
    return detalhe_quadro.formato_que_cabe((x1 - x0, y1 - y0), item["escala"], f"{item['codigo']} - {item['titulo']}")


def conteudo_da_folha_do_quadro(item):
    return CONTEUDO_QUADRO + item["chave"].split(":", 1)[1]


def _entrada(doc, item):
    return (doc.getObject(item.get("objeto", "")) if item.get("objeto") else None,
            f"{item['codigo']} - {item['titulo']}", item["escala"])


def montar_folhas(doc, itens, formato="A1"):
    """Folhas de detalhes com cada detalhe desenhado na escala dele (os quadros com folha própria, cada um na
    dele, depois das outras); grava a ``folha`` de cada item."""
    with folhas.mantendo_espessuras(doc):
        return _montar_folhas(doc, itens, formato)


def _montar_folhas(doc, itens, formato):
    proprias = [(i, _formato_do_quadro(i)) for i in itens]
    juntos = [i for i, f in proprias if not f]
    resultado = distribuir_em_folhas(doc, [_entrada(doc, i) for i in juntos], CONTEUDO_DETALHES, "Detalhes", formato)
    pares = list(zip(juntos, (f for _, f in resultado)))
    conteudos = set()
    for item, formato_proprio in proprias:
        if formato_proprio:
            conteudos.add(conteudo_da_folha_do_quadro(item))
            pares.append((item, _folha_propria(doc, item, formato_proprio)))
    for folha in list(folhas.listar_folhas(doc)):  # o quadro que passou a ir com os outros, ou que não existe mais
        conteudo = str(getattr(folha, MARCA_CONTEUDO, ""))
        if conteudo.startswith(CONTEUDO_QUADRO) and conteudo not in conteudos:
            apagar_folha(doc, folha)
    _renomear_folhas(doc)
    for item, folha in pares:
        item["folha"] = folha.Label if folha is not None else ""
    return sorted({f.Label for _, f in pares if f is not None})


def _folha_propria(doc, item, formato):
    return distribuir_em_folhas(doc, [_entrada(doc, item)], conteudo_da_folha_do_quadro(item), item["titulo"],
                                formato)[0][1]


def _renomear_folhas(doc):
    """O número no nome das folhas da bancada, que muda quando uma folha sai do meio do jogo."""
    folhas.renumerar(doc)
    for n, folha in enumerate(folhas.listar_folhas(doc), start=1):
        partes = str(folha.Label).split(" - ", 1)
        if getattr(folha, MARCA_CONTEUDO, "") and len(partes) == 2 and partes[0].startswith("Folha "):
            folha.Label = f"Folha {n:02d} - {partes[1]}"


# --- detalhe de um quadro só (botão Detalhe do quadro) --------------------------------------------------

def quadro_da_selecao(doc, selecao):
    """A planilha do quadro a que pertence algum objeto selecionado: o símbolo, a planilha dele ou a dos
    circuitos, o detalhe, o quadro 3D, o diagrama, a vista ou a folha do detalhe. None se não há."""
    quadros = {q.Name: q for q in planilhas.listar_quadros(doc)}

    def pelo_nome(nome):
        obj = doc.getObject(nome) if nome else None
        if obj is None:
            return None
        return quadros.get(obj.Name) or quadros.get(str(getattr(obj, "Planilha", "") or ""))

    def achar(obj):
        for nome in (obj.Name, getattr(obj, "circuitos_de", ""), getattr(obj, "componentes_de", ""),
                     getattr(obj, "quadro_origem", ""), getattr(obj, "multifilar_de", ""),
                     getattr(obj, quadro_3d.MARCA, "")):
            achado = pelo_nome(str(nome or ""))
            if achado is not None:
                return achado
        for marca, prefixo in ((MARCA, "quadro_frontal:"), (MARCA_CONTEUDO, CONTEUDO_QUADRO)):
            valor = str(getattr(obj, marca, ""))
            if valor.startswith(prefixo):
                return pelo_nome(valor[len(prefixo):])
        if hasattr(obj, folhas.MARCA_VISTA):
            fontes = [doc.getObject(n) for n in folhas._info(obj).get("fontes", [])]
            return next((q for q in (achar(f) for f in fontes if f is not None) if q is not None), None)
        return None

    for obj in selecao:
        for candidato in [obj] + list(getattr(obj, "InList", [])):
            achado = achar(candidato)
            if achado is not None:
                return achado
    return None


def _codigo_do_detalhe(doc, chave):
    """O código que o detalhe já tem (DT-03) ou o próximo livre."""
    usados = {}
    for outra, conjunto in existentes(doc).items():
        achado = re.match(r"DT-(\d+)", str(conjunto.Label))
        if achado:
            usados[outra] = int(achado.group(1))
    return regras.codigo(usados.get(chave) or max(usados.values(), default=0) + 1)


def _vistas_do_detalhe(doc, nome):
    """[(folha, vista)] que mostram só o detalhe ``nome``."""
    return [(f, v) for f in folhas.listar_folhas(doc) for v in folhas._vistas(f)
            if folhas._info(v).get("fontes") == [nome]]


def _por_na_folha(doc, item):
    """Atualiza o detalhe do quadro na folha em que ele está ou põe na que o usuário escolheu (a própria, ou a
    dos detalhes). Devolve a folha."""
    formato = _formato_do_quadro(item)
    conteudo = conteudo_da_folha_do_quadro(item) if formato else CONTEUDO_DETALHES
    objeto, rotulo, escala = _entrada(doc, item)
    destino = None
    for folha, vista in _vistas_do_detalhe(doc, objeto.Name):
        da_bancada = str(getattr(folha, MARCA_CONTEUDO, ""))
        if da_bancada.startswith((CONTEUDO_QUADRO, CONTEUDO_DETALHES)) and (formato or da_bancada != conteudo):
            if da_bancada != conteudo:  # mudou de folha
                folhas.remover_vista(doc, folha, vista)
                if folhas._vistas(folha):
                    folhas.organizar(doc, folha)
                else:
                    apagar_folha(doc, folha)
            continue
        _rotular(vista, rotulo, escala)
        folhas.organizar(doc, folha)
        destino = destino or folha
    if formato:
        destino = _folha_propria(doc, item, formato)
    elif destino is None:
        destino = next(iter(folhas_marcadas(doc, conteudo)[-1:]), None)
        if destino is not None:
            vista = folhas.inserir(doc, destino, [objeto])[0]
            _rotular(vista, rotulo, escala)
            if not folhas.organizar(doc, destino)["cabe"]:
                folhas.remover_vista(doc, destino, vista)
                folhas.organizar(doc, destino)
                destino = None
        if destino is None:
            destino = folhas.nova_folha(doc, "A1", "Detalhes")
            marcar_folha(destino, conteudo)
            destino.Label = f"Folha {len(folhas.listar_folhas(doc)):02d} - Detalhes"
            _rotular(folhas.inserir(doc, destino, [objeto])[0], rotulo, escala)
            folhas.organizar(doc, destino)
    _renomear_folhas(doc)
    folhas.atualizar_carimbos(doc)
    return destino


def _atualizar_linha(doc, item):
    """A linha do detalhe na planilha *Detalhamentos*, se ela existe (a do mesmo código, ou uma nova no fim)."""
    folha = planilha(doc)
    if folha is None:
        return
    linha = 4
    while True:
        texto = str(folha.getContents(f"A{linha}")).lstrip("'").strip()
        if texto in ("", item["codigo"]):
            break
        linha += 1
    for i, valor in enumerate(regras.tabela([item])[0]):
        celula = f"{chr(ord('A') + i)}{linha}"
        folha.set(celula, f"'{valor}") if valor else folha.clear(celula)


def detalhar_quadro(doc, folha, config, tipo_barramento=None, na_folha=True):
    """Grava as escolhas do usuário no quadro e refaz o que depende delas: o detalhe, a folha dele, a linha da
    planilha *Detalhamentos* e o quadro 3D, se já existe.

    Returns:
        {'item', 'folha' (a de desenho, ou None), 'avisos', 'com_3d'}.
    """
    quadro_3d.gravar_config(folha, config)
    if tipo_barramento is not None and tipo_barramento != regras_quadro.tipo_barramento(planilhas.ler_quadro(folha)):
        planilhas.completar_cabecalho_quadro(folha)
        folha.set(planilhas.celula_do_campo(folha, "tipo_barramento"), tipo_barramento)
        doc.recompute()
    item = item_do_quadro(doc, folha)
    item["codigo"] = _codigo_do_detalhe(doc, item["chave"])
    desenhar(doc, [item], apagar=False)
    with folhas.mantendo_espessuras(doc):
        pagina = _por_na_folha(doc, item) if na_folha else None
    item["folha"] = pagina.Label if pagina is not None else ""
    _atualizar_linha(doc, item)
    simbolo = quadro_3d.simbolo_da_planilha(doc, folha)
    com_3d = simbolo is not None and doc.getObject(f"{simbolo.Name}_3D") is not None \
        and quadro_3d.eh_quadro_com_planilha(doc, simbolo)
    if com_3d:
        quadro_3d.gerar(doc, simbolo)
    quadro_3d.assinar(simbolo, folha)
    doc.recompute()
    return {"item": item, "folha": pagina, "com_3d": com_3d,
            "avisos": regras.desenho(item["tipo"], item["dados"])["avisos"]}


def refazer_quadro(doc, folha):
    """Refaz o detalhe de um quadro, se já foi desenhado, com os dados atuais. Devolve o nome dele, ou None."""
    item = item_do_quadro(doc, folha)
    if item["chave"] not in existentes(doc):
        return None
    item["codigo"] = _codigo_do_detalhe(doc, item["chave"])
    desenhar(doc, [item], apagar=False)
    return existentes(doc)[item["chave"]].Name


def refazer_quadros(doc):
    """Refaz os detalhes de quadro já desenhados, com os dados atuais das planilhas. Devolve quantos."""
    feitos = 0
    for folha in quadros_com_detalhe(doc):
        try:
            feitos += refazer_quadro(doc, folha) is not None
        except Exception as erro:
            App.Console.PrintWarning(f"Detalhe do quadro {folha.Label} não refeito: {erro}\n")
    return feitos
