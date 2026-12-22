"""Detalhamentos do projeto no documento (``core.detalhes``): acha os detalhes típicos que o projeto usa,
desenha cada um (cotado, num ``App::Part`` que o usuário pode mover), puxa os detalhes que outros botões já
desenharam, grava a planilha *Detalhamentos* e monta as folhas de detalhes."""
import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import detalhes as regras
from freecad.Circuits.core import quadro_3d as regras_quadro_3d
from freecad.Circuits.core import simbolos
from freecad.Circuits.services import folhas, pavimentos, planilhas
from freecad.Circuits.services.planilhas import limpar_planilha

MARCA = "detalhe_tipico"  # App::Part do detalhe: chave dele (ex.: "quadro_frontal:Ponto003")
MARCA_PLANILHA = "detalhamentos_do_projeto"
MARCA_CONTEUDO = "conteudo_folha"  # folha montada pela bancada: "detalhes", "planta:<pav>", "diagramas"...
FOLGA_MM = 1500.0  # entre os detalhes no modelo
LARGURA_ARRANJO_MM = 30000.0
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
    from freecad.Circuits.services import quadro_3d
    for o in pontos:
        if not quadro_3d.eh_quadro_com_planilha(doc, o):
            continue
        folha = quadro_3d.planilha_do_simbolo(doc, o)
        try:
            montagem = regras_quadro_3d.montar(planilhas.ler_quadro_completo(folha)[0], planilhas.ler_circuitos_completos(folha))
        except Exception as erro:
            App.Console.PrintWarning(f"Detalhamentos: o quadro {o.Label} ficou de fora ({erro})\n")
            continue
        sigla = str(getattr(o, "Descricao", "") or o.Label)
        itens.append(_item("quadro_frontal", f"quadro_frontal:{o.Name}", 1,
                           f"Quadro {sigla} ({_nomes_dos_pavimentos(doc, [o])})",
                           {"montagem": montagem, "sigla": sigla}, titulo=f"Quadro {sigla} - vista frontal"))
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
    captores = len(por_simbolo.get("captor_franklin", [])) + sum(len(r["captores"]) for r in resultados)
    if captores:
        altura = _mm(getattr(spdas[0], "AlturaCaptor", 3000.0)) if spdas else 3000.0
        itens.append(_item("spda_captor", "spda_captor", captores, f"{captores} captor(es) Franklin",
                           {"altura_mastro": altura}))
    terminais = len(por_simbolo.get("terminal_aereo", [])) + sum(len(r["minicaptores"]) for r in resultados)
    if terminais:
        itens.append(_item("spda_terminal", "spda_terminal", terminais, f"{terminais} terminal(is) aéreo(s)"))
    descidas = len(por_simbolo.get("descida_spda", [])) + sum(len(r["descidas"]) for r in resultados) + sum(
        1 for o in doc.Objects if str(getattr(o, "FuncaoSPDA", "")) == "Descida")
    if descidas:
        dados = {}
        if spdas:
            dados = {"profundidade": _mm(spdas[0].ProfundidadeAnel), "afastamento": _mm(spdas[0].AfastamentoAnel)}
        itens.append(_item("spda_descida", "spda_descida", descidas, f"{descidas} descida(s)", dados))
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


def _preencher(doc, conjunto, desenho):
    """Recria dentro do ``App::Part`` as arestas, as tracejadas e os textos do desenho (coordenadas locais)."""
    for filho in list(conjunto.Group):
        doc.removeObject(filho.Name)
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


def desenhar(doc, itens):
    """Desenha (ou refaz) os detalhes típicos dos ``itens`` e grava em cada item o ``desenho`` (Label) e o
    ``objeto`` (Name). Os já desenhados ficam onde o usuário os deixou; os novos vão à direita do projeto,
    em linhas. Os detalhes que não se aplicam mais são apagados. Devolve a quantidade desenhada."""
    antigos = existentes(doc)
    chaves = {i["chave"] for i in itens}
    for chave, conjunto in antigos.items():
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
    xmax, ymax = _limites_do_projeto(doc)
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
            conjunto.Placement = App.Placement(App.Vector(xmax + AFASTAMENTO_MM + px - x0, ymax + py - y0, 0),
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

def folhas_marcadas(doc, prefixo):
    return [f for f in folhas.listar_folhas(doc) if str(getattr(f, MARCA_CONTEUDO, "")).startswith(prefixo)]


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


def _remover_vista(doc, folha, vista):
    titulos = [v for v in getattr(folha, "Views", []) if getattr(v, folhas.MARCA_TITULO, None) == vista.Name]
    for v in [vista] + titulos:
        try:
            folha.removeView(v)
        except Exception:
            pass
        if doc.getObject(v.Name) is not None:
            doc.removeObject(v.Name)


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
    """Põe os objetos em folhas marcadas com ``conteudo`` (reaproveitadas, limpas), abrindo outra folha quando
    a próxima vista não cabe.

    Args:
        entradas: [(objeto, rótulo da vista, escala fixa ou None)].
    Returns:
        [(rótulo, folha)] na ordem das entradas (folha None se o objeto não tem desenho).
    """
    reaproveitar = folhas_marcadas(doc, conteudo)
    for folha in reaproveitar:
        limpar_folha(doc, folha)
    usadas, resultado = [], []

    def proxima():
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
        vistas = folhas.inserir(doc, atual, [obj])
        if not vistas:
            resultado.append((rotulo, None))
            continue
        vista = vistas[0]
        _rotular(vista, rotulo, escala)
        cabe = folhas.organizar(doc, atual)["cabe"]
        if not cabe and len(folhas._vistas(atual)) > 1:
            _remover_vista(doc, atual, vista)
            folhas.organizar(doc, atual)
            atual = proxima()
            vista = folhas.inserir(doc, atual, [obj])[0]
            _rotular(vista, rotulo, escala)
            folhas.organizar(doc, atual)
        resultado.append((rotulo, atual))
    for folha in reaproveitar:  # as que sobraram de uma montagem anterior
        apagar_folha(doc, folha)
    folhas.renumerar(doc)
    for n, folha in enumerate(usadas, start=1):
        folha.Label = f"Folha {folhas.listar_folhas(doc).index(folha) + 1:02d} - {titulo}" + (
            f" {n}" if len(usadas) > 1 else "")
    doc.recompute()
    return resultado


def montar_folhas(doc, itens, formato="A1"):
    """Folhas de detalhes com cada detalhe desenhado na escala dele; grava a ``folha`` de cada item."""
    entradas = [(doc.getObject(i.get("objeto", "")) if i.get("objeto") else None,
                 f"{i['codigo']} - {i['titulo']}", i["escala"]) for i in itens]
    resultado = distribuir_em_folhas(doc, entradas, "detalhes", "Detalhes", formato)
    for item, (_, folha) in zip(itens, resultado):
        item["folha"] = folha.Label if folha is not None else ""
    return sorted({f.Label for _, f in resultado if f is not None})
