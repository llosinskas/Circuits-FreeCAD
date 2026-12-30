"""Folhas de desenho no TechDraw: carimbo, vistas da planta e dos detalhes, cortes e arrumação.

Cada folha é uma ``TechDraw::DrawPage`` com a propriedade ``folha_circuits`` (formato) e o
modelo SVG de ``core.folhas.modelo_svg`` (carimbo NBR com campos editáveis).

As vistas 2D (planta de um pavimento, diagramas, legenda, notas, detalhes das verticais,
qualquer grupo ou objeto) são ``TechDraw::DrawViewSymbol`` com o SVG do
``Draft.get_svg`` de cada objeto 2D, como faz o DrawViewDraft, mas sem as subpastas 3D.
O desenho fica guardado na vista: ``atualizar`` refaz o SVG a partir do modelo,
mantendo o lugar. Cada vista guarda em ``vista_circuits`` (JSON) o que mostra.

O corte do modelo 3D, feito a partir de uma linha desenhada na planta, também é um símbolo: a
bancada corta os sólidos e projeta o que fica atrás (``geometria_do_corte``). O corte do TechDraw
(``TechDraw::DrawViewSection``, com a base escondida na folha) travava o FreeCAD 1.1 por 10 a 15 s a
cada desenho da vista: ao pôr cada aresta na tela, ele mede de novo todas as anteriores. A
preferência ``CorteTechDraw`` volta a ele (para cotar o corte na folha, por exemplo).
O detalhe é a planta recortada por um círculo (ou outra forma fechada) desenhado nela,
numa escala maior.
"""
import contextlib
import datetime
import json
import os
import sys
import re

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import detalhe_quadro
from freecad.Circuits.core.simbolos import LUZES
from freecad.Circuits.core import folhas as regras
from freecad.Circuits.core import tabelas_folha
from freecad.Circuits.services import parametros as servico_parametros
from freecad.Circuits.services import eletrodutos_planta, identificacao, notas, pavimentos
from freecad.Circuits.services.visibilidade_3d import escondido_pelo_botao

PREFERENCIAS = "User parameter:BaseApp/Preferences/Mod/Circuits"
PREFERENCIA_CORTE = "CorteTechDraw"  # True: corte do TechDraw (DrawViewSection)
MARCA_FOLHA = "folha_circuits"
DESENHO_PRONTO = "desenho_folha"  # no App::Part do detalhe: o desenho de ``core.detalhe_quadro`` (JSON)
MARCA_VISTA = "vista_circuits"
MARCA_CONTEUDO = "conteudo_folha"  # folha montada pela bancada: "detalhes", "planta:<pav>", "diagramas"...
MARCA_TITULO = "titulo_de"
MARCA_BASE = "base_dos_cortes"
MARCA_CORTE = "linha_de_corte"
MARCA_DETALHE = "regiao_de_detalhe"
MARCA_MARCA = "marca_de_folha"  # setas e letras dos cortes e detalhes na planta
ALTURA_TEXTO_TITULO = 3.5  # mm na folha
ESCALA_BASE_CORTES = 1e-5  # a vista de cima, base dos cortes, vira um ponto no canto da folha
ESPESSURA = "EspessuraLinha"  # na folha e em cada desenho dela [mm no papel]; 0 = a de cima (folha, projeto)
CAMPOS_COPIADOS = ("Obra", "Cliente", "Desenho", "Responsavel", "Registro", "Revisao")
ESPESSURA_FIACAO_MM = 0.25  # da fiação nos eletrodutos: mais fina que eles, com os textos em traços
ENTRELINHA = 1.1  # da base de uma linha do texto à da seguinte, em alturas do texto (a do Draft some na folha)
ALTURA_DA_LINHA = 0.75  # da linha da planilha, na tabela dividida (30 px dão 6 mm: mais itens por folha)
SIMBOLOS = ("Ponto", "Switch", "Outlet", "Lighting")
MARCAS_3D = ("pasta_3d", "descida_3d", "saida_3d", "prumada_3d", "conexoes_3d_de")


# --- folhas e carimbo ---------------------------------------------------------------------------

_lote = None  # {"conteudo": {(fontes, fator): (svg, limites)}, "limites": {fontes: limites}, "fator", "recompute"}
_cortes = {"solidos": [], "prontos": {}}  # cortes já calculados, enquanto os sólidos são os mesmos


def _preferencias_do_techdraw():
    return App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/General")


@contextlib.contextmanager
def em_lote(doc):
    """Enquanto as folhas são montadas ou arrumadas, cada desenho é convertido uma vez por escala e o
    documento é recomputado uma vez só, no fim. Dentro do bloco, o que as vistas mostram não pode mudar.

    O alinhamento automático do TechDraw (``SnapViews``) fica desligado no bloco: no 1.0 ele puxava a vista
    recém-posta para o centro da vizinha, às vezes para fora da margem."""
    global _lote
    if _lote is not None:
        yield
        return
    _lote = {"conteudo": {}, "limites": {}, "fator": 1.0, "recompute": False}
    prefs = _preferencias_do_techdraw()
    alinhar = prefs.GetBool("SnapViews", True)
    if alinhar:
        prefs.SetBool("SnapViews", False)
    try:
        yield
        recomputar = _lote["recompute"]
    finally:
        _lote = None
        if alinhar:
            prefs.SetBool("SnapViews", True)
    if recomputar:
        doc.recompute()


def _recomputar(doc):
    if _lote is None:
        doc.recompute()
    else:
        _lote["recompute"] = True


def _por(obj, **valores):
    """Grava só o que muda: gravar o mesmo valor faz o TechDraw refazer a vista."""
    for nome, valor in valores.items():
        atual = getattr(obj, nome, None)
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            try:
                igual = abs(_mm(atual) - valor) < 1e-9
            except (TypeError, ValueError):
                igual = False
        else:
            igual = (list(atual) if isinstance(valor, list) and atual is not None else atual) == valor
        if not igual:
            setattr(obj, nome, valor)


def _mm(valor):
    """Número em mm de uma propriedade de comprimento (X e Y das vistas são grandezas)."""
    return float(getattr(valor, "Value", valor))


def listar_folhas(doc):
    return [obj for obj in doc.Objects if hasattr(obj, MARCA_FOLHA)]


def _folha_de(obj):
    if hasattr(obj, MARCA_FOLHA):
        return obj
    return next((pai for pai in getattr(obj, "InList", []) if hasattr(pai, MARCA_FOLHA)), None)


def folha_ativa(doc, selecao=()):
    """Folha selecionada (ou a da vista selecionada); senão a última criada; None sem folhas."""
    for obj in selecao:
        folha = _folha_de(obj)
        if folha is not None:
            return folha
    folhas = listar_folhas(doc)
    return folhas[-1] if folhas else None


def caminho_modelo(formato, cores=None, logo=None):
    """Grava (se mudou) e devolve o modelo SVG do formato na pasta de dados do usuário.

    ``cores`` (disciplina, fase) da faixa de destaque e ``logo`` (``core.folhas.dados_do_logo``);
    cada combinação é um arquivo (``core.folhas.nome_do_modelo``: ``Circuits_A1.svg`` com as cores
    do padrão e sem logotipo)."""
    pasta = os.path.join(App.getUserAppDataDir(), "Circuits", "Folhas")
    os.makedirs(pasta, exist_ok=True)
    padrao = regras.cores_do_destaque({"Disciplina": regras.disciplina(""), "Fase": regras.fase("")})
    cores = tuple(cores) if cores else padrao
    caminho = os.path.join(pasta, regras.nome_do_modelo(formato, cores, logo, padrao))
    conteudo = regras.modelo_svg(formato, cores, logo)
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            igual = arquivo.read() == conteudo
    except OSError:
        igual = False
    if not igual:
        with open(caminho, "w", encoding="utf-8") as arquivo:
            arquivo.write(conteudo)
    return caminho


# --- logotipo da empresa de projeto ---------------------------------------------------------------

LOGO_GUARDADO = "LogoCarimbo"  # na planilha de parâmetros: a imagem lida da última vez ("tipo;base64")


def caminho_do_logo(doc, texto):
    """Caminho do arquivo do logotipo: como está, ou relativo à pasta do projeto salvo."""
    texto = os.path.expanduser(str(texto or "").strip().strip('"'))
    if not texto or os.path.isabs(texto):
        return texto
    pasta = os.path.dirname(getattr(doc, "FileName", "") or "")
    return os.path.join(pasta, texto) if pasta else texto


def _logo_guardado(planilha):
    texto = str(getattr(planilha, LOGO_GUARDADO, "") or "") if planilha is not None else ""
    tipo, _, dados = texto.partition(";")
    return (tipo, dados) if tipo and dados else None


def _guardar_logo(planilha, logo):
    if planilha is None:
        return
    texto = f"{logo[0]};{logo[1]}" if logo else ""
    if not hasattr(planilha, LOGO_GUARDADO):
        if not texto:
            return
        planilha.addProperty("App::PropertyString", LOGO_GUARDADO, "Circuits",
                             "Logotipo do carimbo, guardado no projeto (para abrir em outro computador)")
        try:
            planilha.setEditorMode(LOGO_GUARDADO, 2)
        except Exception:
            pass
    if getattr(planilha, LOGO_GUARDADO) != texto:
        setattr(planilha, LOGO_GUARDADO, texto)


def logo_do_projeto(doc, parametros=None, avisar=True):
    """(tipo MIME, base64) do logotipo do parâmetro ``logo``, ou None sem logotipo.

    A imagem lida fica guardada na planilha de parâmetros (``LOGO_GUARDADO``): se o arquivo não for
    achado (projeto aberto em outro computador), vale a guardada, e as folhas não perdem o logotipo.
    Arquivo inválido ou grande demais: aviso no console e a guardada.
    """
    if parametros is None:
        parametros = servico_parametros.textos(doc)
    texto = str(parametros.get("logo", "") or "").strip()
    if not texto:
        return None
    planilha = servico_parametros.planilha(doc)
    caminho = caminho_do_logo(doc, texto)
    try:
        with open(caminho, "rb") as arquivo:
            logo = regras.dados_do_logo(arquivo.read())
    except OSError:
        logo = _logo_guardado(planilha)
        if logo is None and avisar:
            App.Console.PrintWarning(f"Circuits: logotipo do carimbo não encontrado: {caminho}\n")
        return logo
    except ValueError as erro:
        if avisar:
            App.Console.PrintWarning(f"Circuits: logotipo do carimbo não usado: {erro}\n")
        return _logo_guardado(planilha)
    _guardar_logo(planilha, logo)
    return logo


def textos_do_carimbo(folha):
    try:
        return dict(folha.Template.EditableTexts)
    except Exception:
        return {}


def preencher(folha, valores):
    """Grava os valores nos campos do carimbo que existem no modelo."""
    textos = textos_do_carimbo(folha)
    if not textos:
        return
    for chave, valor in valores.items():
        if chave in textos:
            textos[chave] = str(valor)
    folha.Template.EditableTexts = textos


def valores_iniciais(doc, titulo):
    """Carimbo da folha nova: projeto e data do documento; obra, cliente e responsável da última folha."""
    valores = {"Projeto": doc.Label, "Titulo": titulo, "Data": datetime.date.today().strftime("%d/%m/%Y"),
               "Revisao": "00", "Desenho": getattr(doc, "CreatedBy", "") or ""}
    anteriores = listar_folhas(doc)
    if anteriores:
        textos = textos_do_carimbo(anteriores[-1])
        valores.update({chave: textos[chave] for chave in CAMPOS_COPIADOS if textos.get(chave, "").strip()})
    return valores


ATUALIZANDO_CARIMBOS = False  # o observador ignora as mudanças feitas por ``atualizar_carimbos``


MARCA_CORES = "cores_do_carimbo"  # no modelo da folha: ``core.folhas.marca_do_modelo`` (versão, cores, logotipo)
DICAS_DA_FOLHA = {
    "CarimboTitulo": "Conteúdo da folha no carimbo",
    "CarimboData": "Data no carimbo",
    "CarimboRevisao": "Revisão no carimbo",
    "CarimboDisciplina": "Disciplina só desta folha (fundo colorido no carimbo); em branco, a do projeto",
    "CarimboFase": "Fase do projeto só desta folha (Pré-projeto, Para execução, As built...); "
                   "em branco, a do projeto",
}


def _garantir_espessura(obj, acima):
    if not hasattr(obj, ESPESSURA):
        obj.addProperty("App::PropertyLength", ESPESSURA, "Impressão",
                        f"Espessura da linha normal no papel impresso; as mais finas e as mais grossas mudam na mesma "
                        f"proporção. 0 = a {acima}")


def _propriedades_da_folha(folha):
    """{propriedade: texto} das fontes do carimbo guardadas na folha."""
    nomes = list(regras.CARIMBO_DA_FOLHA.values()) + [prop for _, prop in regras.CARIMBO_DESTAQUE.values()]
    return {prop: getattr(folha, prop, "") for prop in nomes}


def _garantir_propriedades(folha):
    """Propriedades do carimbo próprias da folha (título, data, revisão, disciplina e fase), grupo "Carimbo".

    Nas folhas antigas, título, data e revisão nascem com o que estava escrito no carimbo;
    disciplina e fase, em branco (valem as do projeto).
    """
    textos = textos_do_carimbo(folha)
    for campo, prop in regras.CARIMBO_DA_FOLHA.items():
        if hasattr(folha, prop):
            continue
        folha.addProperty("App::PropertyString", prop, "Carimbo", DICAS_DA_FOLHA[prop])
        setattr(folha, prop, textos.get(campo, ""))
    for _, prop in regras.CARIMBO_DESTAQUE.values():
        if not hasattr(folha, prop):
            folha.addProperty("App::PropertyString", prop, "Carimbo", DICAS_DA_FOLHA[prop])
    _garantir_espessura(folha, "dos parâmetros do projeto")


def _cores_do_modelo(modelo):
    return str(getattr(modelo, MARCA_CORES, "") or "")


def _marcar_cores(modelo, marca):
    if not hasattr(modelo, MARCA_CORES):
        modelo.addProperty("App::PropertyString", MARCA_CORES, "Circuits", "Cores da faixa de destaque do carimbo")
        try:
            modelo.setEditorMode(MARCA_CORES, 2)
        except Exception:
            pass
    setattr(modelo, MARCA_CORES, marca)


def _aplicar_cores(folha, cores, logo=None):
    """Troca o modelo SVG da folha pelo das cores da faixa de destaque e do logotipo, se for outro,
    mantendo os textos do carimbo (o TechDraw volta os campos ao modelo quando o arquivo muda).
    Folhas de versões anteriores do carimbo (marca sem a ``VERSAO_CARIMBO``) ganham o modelo novo.

    Returns: True se trocou.
    """
    modelo = getattr(folha, "Template", None)
    formato = getattr(folha, MARCA_FOLHA, "")
    if modelo is None or formato not in regras.FORMATOS:
        return False
    marca = regras.marca_do_modelo(cores, logo)
    if _cores_do_modelo(modelo) == marca:
        return False
    textos = textos_do_carimbo(folha)
    caminho = caminho_modelo(formato, cores, logo)
    if os.path.normcase(str(modelo.Template)) == os.path.normcase(caminho):
        modelo.Template = ""  # o mesmo arquivo com outro conteúdo (carimbo antigo): força a releitura
    modelo.Template = caminho
    _marcar_cores(modelo, marca)
    novos = textos_do_carimbo(folha)
    if novos:
        novos.update({chave: valor for chave, valor in textos.items() if chave in novos})
        modelo.EditableTexts = novos
    return True


def _levar_carimbos_antigos_ao_projeto(doc, folhas):
    """Projetos de antes do carimbo paramétrico: o que estava escrito nos carimbos (obra, cliente...)
    vira o parâmetro do projeto, se ele estiver em branco."""
    atuais = servico_parametros.textos(doc)
    novos = {}
    for folha in reversed(folhas):  # vale a última folha, como fazia a cópia para a folha nova
        textos = textos_do_carimbo(folha)
        for campo, chave in regras.CARIMBO_DO_PROJETO.items():
            valor = textos.get(campo, "").strip()
            if campo == "Projeto" and valor == doc.Label:
                continue
            if valor and not atuais.get(chave, "").strip() and chave not in novos:
                novos[chave] = valor
    if novos:
        servico_parametros.gravar(doc, novos)


def atualizar_carimbos(doc, folhas=None):
    """Reescreve o carimbo de todas as folhas a partir das fontes (carimbo paramétrico):

    - projeto, obra, cliente, desenho, responsável e registro: da planilha *Parâmetros do projeto*
      (``core.folhas.CARIMBO_DO_PROJETO``); o projeto em branco é o nome do documento;
    - conteúdo, data e revisão: das propriedades ``CarimboTitulo``, ``CarimboData`` e
      ``CarimboRevisao`` de cada folha;
    - disciplina e fase, na faixa de fundo colorido: ``CarimboDisciplina`` e ``CarimboFase`` da folha,
      ou os parâmetros ``disciplina`` e ``fase``; quando a cor muda, o modelo SVG da folha é trocado;
    - folha: 01/03, 02/03... na ordem de criação; a escala continua com ``organizar``.

    Só grava o que mudou. Returns: quantas folhas mudaram.
    """
    global ATUALIZANDO_CARIMBOS
    todas = listar_folhas(doc)
    if not todas:
        return 0
    ATUALIZANDO_CARIMBOS = True
    try:
        servico_parametros.completar(doc)
        for folha in todas:
            _garantir_propriedades(folha)
        _levar_carimbos_antigos_ao_projeto(doc, todas)
        parametros = servico_parametros.textos(doc)
        logo = logo_do_projeto(doc, parametros)
        mudaram = 0
        for numero, folha in enumerate(todas, start=1):
            if folhas is not None and folha not in folhas:
                continue
            dados = _propriedades_da_folha(folha)
            cores = regras.cores_do_destaque(regras.destaque_da_folha(parametros, dados))
            trocou = _aplicar_cores(folha, cores, logo)
            valores = regras.valores_do_carimbo(parametros, doc.Label, dados, numero, len(todas))
            textos = textos_do_carimbo(folha)
            if textos and any(textos.get(campo) != valor for campo, valor in valores.items() if campo in textos):
                preencher(folha, valores)
                trocou = True
            mudaram += trocou
        return mudaram
    finally:
        ATUALIZANDO_CARIMBOS = False


def sincronizar_do_carimbo(doc, folha):
    """O usuário editou o carimbo na folha (dois cliques no campo): leva o texto para a fonte
    (parâmetro do projeto ou propriedade da folha) e atualiza todas as folhas.

    Returns:
        ({chave do parâmetro: texto}, {propriedade: texto}) do que voltou para as fontes.
    """
    global ATUALIZANDO_CARIMBOS
    todas = listar_folhas(doc)
    if folha not in todas:
        return {}, {}
    _garantir_propriedades(folha)
    numero = todas.index(folha) + 1
    dados = _propriedades_da_folha(folha)
    calculados = regras.valores_do_carimbo(servico_parametros.textos(doc), doc.Label, dados, numero, len(todas))
    no_projeto, na_folha = regras.mudancas_no_carimbo(textos_do_carimbo(folha), calculados, doc.Label, dados)
    ATUALIZANDO_CARIMBOS = True
    try:
        if no_projeto:
            servico_parametros.gravar(doc, no_projeto)
        for prop, valor in na_folha.items():
            setattr(folha, prop, valor)
    finally:
        ATUALIZANDO_CARIMBOS = False
    atualizar_carimbos(doc)
    return no_projeto, na_folha


def renumerar(doc):
    """Escreve 01/03, 02/03... no campo Folha de cada folha (e o resto do carimbo, pelas fontes)."""
    atualizar_carimbos(doc)


def nova_folha(doc, formato=regras.FORMATO_PADRAO, titulo="Planta baixa"):
    """Cria a folha com o carimbo da bancada e a numeração de todas as folhas."""
    try:
        import TechDraw  # noqa: F401  (registra os tipos TechDraw::)
    except ImportError:
        pass
    valores = valores_iniciais(doc, titulo)  # antes de criar: copia da última folha, não desta
    parametros = servico_parametros.textos(doc)
    cores = regras.cores_do_destaque(regras.destaque_da_folha(parametros, {}))
    logo = logo_do_projeto(doc, parametros)
    folha = doc.addObject("TechDraw::DrawPage", "Folha")
    modelo = doc.addObject("TechDraw::DrawSVGTemplate", "Carimbo")
    modelo.Template = caminho_modelo(formato, cores, logo)
    _marcar_cores(modelo, regras.marca_do_modelo(cores, logo))
    folha.Template = modelo
    folha.addProperty("App::PropertyString", MARCA_FOLHA, "Circuits", "Formato da folha da bancada")
    setattr(folha, MARCA_FOLHA, formato)
    folha.Label = f"Folha {len(listar_folhas(doc)):02d} - {titulo}"
    preencher(folha, valores)  # o que veio da folha anterior vai para os parâmetros, se faltar lá
    _garantir_propriedades(folha)
    renumerar(doc)
    _recomputar(doc)
    return folha


# --- conteúdo 2D --------------------------------------------------------------------------------

def _visivel(obj):
    try:
        return bool(obj.ViewObject.Visibility)
    except Exception:
        return True


def _eh_grupo(obj):
    """Pastas, grupos, App::Part e níveis do BIM: o conteúdo entra, o objeto não."""
    return hasattr(obj, "Group")


def _eh_3d_da_bancada(obj):
    return any(hasattr(obj, marca) for marca in MARCAS_3D) or obj.Name.endswith("_3D")


def _camada(obj):
    """Ordem de pintura: linhas (eletrodutos, paredes), símbolos, textos e fiação, luminárias. O fundo branco dos
    símbolos encobre o eletroduto que chega à caixa, e o texto da luz fica dentro dela."""
    if getattr(obj, "Simbolo", "") in LUZES:
        return 3
    if hasattr(obj, "Text") or hasattr(obj, "Condutores"):
        return 2
    simbolo = getattr(getattr(obj, "Proxy", None), "Type", "") in SIMBOLOS or getattr(obj, "tipo", "") == "tomada"
    return 1 if simbolo or hasattr(obj, "Simbolo") else 0


def objetos_2d(fontes):
    """Objetos desenháveis dentro das fontes (grupos abertos recursivamente), sem as subpastas 3D,
    os objetos 3D da bancada, as folhas e os escondidos, na ordem de pintura do SVG (``_camada``)."""
    vistos, resultado = set(), []

    def visitar(obj):
        if obj is None or obj.Name in vistos:
            return
        vistos.add(obj.Name)
        if obj.TypeId.startswith("TechDraw::") or _eh_3d_da_bancada(obj):
            return
        if _eh_grupo(obj) and not hasattr(obj, DESENHO_PRONTO):
            for filho in getattr(obj, "Group", []):
                visitar(filho)
            return
        if _visivel(obj):
            resultado.append(obj)

    for fonte in fontes:
        visitar(fonte)
    return sorted(resultado, key=_camada)


def _get_svg():
    return getattr(Draft, "get_svg", None) or getattr(Draft, "getSVG")


def _tamanho_do_texto(obj, fator):
    """``fontsize`` do ``Draft.get_svg`` para o texto sair com a altura que tem no modelo: ele escreve
    font-size = fontsize / escala / 2 e ignora o ``FontSize`` do texto (sem isto, todo texto saía com 6 mm)."""
    try:
        altura = obj.ViewObject.FontSize
        altura = float(altura.Value) if hasattr(altura, "Value") else float(altura)
    except Exception:
        return 12
    return 2.0 * altura * fator if altura > 0 else 12


def svg_do_objeto(obj, fator):
    """Corpo SVG do objeto visto de cima, em mm do modelo (``Draft.get_svg`` do TechDraw); os textos com a
    altura e a entrelinha que têm no modelo, e o tracejado na medida do papel. O detalhe do quadro tem o desenho pronto, com preenchimento e espessuras."""
    if hasattr(obj, DESENHO_PRONTO):
        desenho = detalhe_quadro.ler(getattr(obj, DESENHO_PRONTO))
        if desenho is not None:
            base, giro = obj.Placement.Base, obj.Placement.Rotation.toEuler()[0]
            return detalhe_quadro.svg(desenho, fator, base.x, base.y, giro)
        return "".join(svg_do_objeto(filho, fator) for filho in objetos_2d(obj.Group))
    tamanho = _tamanho_do_texto(obj, fator)
    vista = getattr(obj, "ViewObject", None)
    entrelinha = tamanho / 2.0 * ENTRELINHA * float(getattr(vista, "LineSpacing", 1.0) or 1.0)
    espessura = ESPESSURA_FIACAO_MM if hasattr(obj, "fios_trecho") else 0.35
    try:
        svg = _get_svg()(obj, scale=fator, linewidth=espessura, fontsize=tamanho, linespacing=entrelinha,
                         direction=App.Vector(0, 0, 1), techdraw=True) or ""
        return regras.tipo_de_linha(svg, str(getattr(vista, "DrawStyle", "")), fator)
    except Exception as erro:
        App.Console.PrintWarning(f"{obj.Label} ficou fora da folha: {erro}\n")
        return ""


def conteudo(doc, info, fator):
    """(SVG completo, limites do desenho no modelo) da vista 2D descrita em ``info``."""
    fontes = _chave_das_fontes(doc, info)
    if _lote is not None and (fontes, fator) in _lote["conteudo"]:
        return _lote["conteudo"][fontes, fator]
    resultado = _converter(doc, info, fator)
    if _lote is not None:
        _lote["conteudo"][fontes, fator] = resultado
        _lote["limites"][fontes] = resultado[1]
    return resultado


def _chave_das_fontes(doc, info):
    if info.get("quebrada"):
        return (*info["fontes"], info["formato"], info["pagina"])
    return json.dumps(_pontos_do_corte(doc, info)) if info["tipo"] == "corte" else tuple(info["fontes"])


def limites_do_conteudo(doc, info, provavel):
    """Limites do desenho no modelo, que não dependem da escala. Se ainda não foi medido neste lote, converte
    na escala ``provavel``: se for a que sair, a mesma conversão serve para desenhar."""
    if _lote is not None:
        fontes = _chave_das_fontes(doc, info)
        if fontes in _lote["limites"]:
            return _lote["limites"][fontes]
    return conteudo(doc, info, provavel)[1]


def _rotulos_nas_notas(doc):
    if _lote is None:
        return eletrodutos_planta.rotulos_nas_notas(doc)
    if "nas_notas" not in _lote:
        _lote["nas_notas"] = eletrodutos_planta.rotulos_nas_notas(doc)
    return _lote["nas_notas"]


def _converter(doc, info, fator):
    if info.get("quebrada"):
        return _converter_tabela(doc, info)
    if info["tipo"] == "corte":
        corpos = [regras.svg_do_corte(*_geometria_guardada(doc, *_pontos_do_corte(doc, info)), fator)]
    else:
        nas_notas = _rotulos_nas_notas(doc)
        objetos = [obj for obj in objetos_2d([doc.getObject(n) for n in info["fontes"]]) if obj.Name not in nas_notas]
        corpos = [svg_do_objeto(obj, fator) for obj in objetos]
    return regras.montar_simbolo(corpos, regras.unidades_por_mm(App.Version())), regras.limites_do_svg("".join(corpos))


def _info(vista):
    try:
        return json.loads(getattr(vista, MARCA_VISTA))
    except Exception:
        return {}


def _gravar_info(vista, info):
    if not hasattr(vista, MARCA_VISTA):
        vista.addProperty("App::PropertyString", MARCA_VISTA, "Circuits", "O que a vista da bancada mostra (JSON)")
    _por(vista, **{MARCA_VISTA: json.dumps(info, ensure_ascii=False)})


def _vistas(folha):
    return [v for v in getattr(folha, "Views", []) if hasattr(v, MARCA_VISTA)]


def _titulo(doc, folha, vista):
    existente = next((v for v in getattr(folha, "Views", []) if getattr(v, MARCA_TITULO, None) == vista.Name), None)
    if existente is not None:
        return existente
    titulo = doc.addObject("TechDraw::DrawViewAnnotation", "Titulo")
    titulo.addProperty("App::PropertyString", MARCA_TITULO, "Circuits", "Vista de que este texto é o título")
    setattr(titulo, MARCA_TITULO, vista.Name)
    titulo.TextSize = ALTURA_TEXTO_TITULO
    folha.addView(titulo)
    return titulo


def _nova_vista(doc, folha, tipo_td, nome, rotulo, info, titulo=None):
    """Cria a vista e o título dela (``titulo``: o que já existe, de outra vista que esta substitui)."""
    vista = doc.addObject(tipo_td, nome)
    _gravar_info(vista, info)
    vista.Label = rotulo
    if _tem_espessura(vista, info):
        _garantir_espessura(vista, "da folha")
    if hasattr(vista, "ScaleType"):
        vista.ScaleType = "Custom"
    folha.addView(vista)
    if titulo is not None:
        setattr(titulo, MARCA_TITULO, vista.Name)
    _titulo(doc, folha, vista)
    return vista


def _rotulo_da_fonte(doc, obj):
    if pavimentos.eh_pavimento(obj):
        return f"Planta baixa - {obj.Label}"
    return _rotulo(obj)


def _rotulo(obj):
    return obj.Label.replace("_", " ")


def _eh_planilha(obj):
    return obj.TypeId == "Spreadsheet::Sheet"


def _celula_final(planilha):
    try:
        usadas = planilha.getUsedCells()
    except Exception:
        return "J30", 10, 30
    if not usadas:
        return "A1", 1, 1
    colunas, linhas = [], []
    for celula in usadas:
        letras, numero = re.match(r"([A-Z]+)(\d+)", celula).groups()
        valor = 0
        for letra in letras:
            valor = valor * 26 + ord(letra) - 64
        colunas.append(valor)
        linhas.append(int(numero))
    ultima, k = "", max(colunas)
    while k:
        k, resto = divmod(k - 1, 26)
        ultima = chr(65 + resto) + ultima
    return f"{ultima}{max(linhas)}", max(colunas), max(linhas)


def _letras(n):
    letras = ""
    while n:
        n, resto = divmod(n - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def _tamanho_da_tabela(planilha, colunas, linhas):
    """(largura, altura) [mm] da tabela na folha, pelas larguras das colunas e alturas das linhas da
    planilha (o TechDraw usa ``core.folhas.MM_POR_PX_TABELA``); sem elas, 25 mm por coluna e 6 por linha."""
    try:
        largura = sum(float(planilha.getColumnWidth(_letras(c))) for c in range(1, colunas + 1))
        altura = sum(float(planilha.getRowHeight(str(n))) for n in range(1, linhas + 1))
        if largura > 0 and altura > 0:
            return largura * regras.MM_POR_PX_TABELA, altura * regras.MM_POR_PX_TABELA
    except Exception:
        pass
    return 25.0 * colunas, 6.0 * linhas


def _cor(rgb):
    return "#" + "".join(f"{round(max(0.0, min(1.0, float(v))) * 255):02x}" for v in rgb[:3]) if rgb else ""


def _celula(planilha, endereco):
    """Texto, estilo e alinhamento da célula: número à direita, com vírgula, se ela não tem alinhamento próprio."""
    try:
        valor = planilha.get(endereco)
    except Exception:  # vazia
        valor = ""
    numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
    texto = f"{round(valor, 3):.10g}".replace(".", ",") if numero else str(getattr(valor, "UserString", valor)).strip()
    lados = planilha.getAlignment(endereco) or ()
    alinhamento = ("centro" if "center" in lados else "direita" if "right" in lados or (numero and "left" not in lados)
                   else "esquerda")
    return {"texto": texto, "negrito": "bold" in (planilha.getStyle(endereco) or ()),
            "fundo": _cor(planilha.getBackground(endereco)), "alinhamento": alinhamento}


def ler_tabela(planilha):
    """A planilha para ``core.tabelas_folha``, nas medidas da folha."""
    _, colunas, linhas = _celula_final(planilha)
    letras, mm = [_letras(c) for c in range(1, colunas + 1)], regras.MM_POR_PX_TABELA
    return {"larguras": [float(planilha.getColumnWidth(letra)) * mm for letra in letras],
            "linhas": [{"altura": float(planilha.getRowHeight(str(n))) * mm * ALTURA_DA_LINHA,
                        "celulas": [_celula(planilha, f"{letra}{n}") for letra in letras]}
                       for n in range(1, linhas + 1)]}


def _converter_tabela(doc, info):
    planilha = doc.getObject(info["fontes"][0])
    tabela = ler_tabela(planilha) if planilha is not None else None
    medidas = (tabelas_folha.arranjo(tabela, info["formato"]) if tabela else None) or {"paginas": []}
    paginas = medidas["paginas"]
    unidades = regras.unidades_por_mm(App.Version())
    if info["pagina"] >= len(paginas):
        return regras.montar_simbolo([], unidades), None
    pagina = paginas[info["pagina"]]
    return (regras.montar_simbolo([tabelas_folha.svg(tabela, pagina, medidas["reducao"])], unidades),
            tabelas_folha.limites(tabela, pagina, medidas["reducao"]))


def paginas_da_tabela(planilha, formato):
    """Em quantas folhas a planilha se divide; 0 se ela cabe inteira numa folha (ou não dá para dividir)."""
    if planilha is None or not _eh_planilha(planilha):
        return 0
    _, colunas, linhas = _celula_final(planilha)
    largura, altura = _tamanho_da_tabela(planilha, colunas, linhas)
    vista = {"nome": "tabela", "largura": largura, "altura": altura, "tipo": "tabela", "titulo": _rotulo(planilha)}
    if regras.organizar([vista], formato)["cabe"]:
        return 0
    return len(tabelas_folha.dividir(ler_tabela(planilha), formato))


def inserir_tabela_dividida(doc, folha, planilha, proxima, rotulo=None):
    """Põe na folha a tabela que não cabe inteira, em colunas lado a lado com o cabeçalho repetido, e o que
    sobrar nas folhas seguintes.

    Args:
        proxima: função que devolve mais uma folha, do mesmo formato.
    Returns:
        [(folha, vista)] de cada página.
    """
    formato = getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO)
    if _vistas(folha):  # a tabela usa a folha inteira
        folha = proxima()
    return _inserir_paginas(doc, folha, planilha, proxima, rotulo or _rotulo(planilha), formato,
                            0, paginas_da_tabela(planilha, formato))


def _inserir_paginas(doc, folha, planilha, proxima, rotulo, formato, primeira, total, conjunto=None):
    criadas = []
    for pagina in range(primeira, total):
        if pagina > primeira:
            folha = proxima()
        info = {"tipo": "tabela", "quebrada": True, "fontes": [planilha.Name], "formato": formato, "pagina": pagina,
                "tabela": rotulo, "rotulo": _rotulo_da_pagina(rotulo, pagina, total)}
        vista = _nova_vista(doc, folha, "TechDraw::DrawViewSymbol", "Tabela", info["rotulo"], info)
        conjunto = conjunto or vista.Name
        info["conjunto"] = conjunto  # as páginas da mesma tabela
        _gravar_info(vista, info)
        criadas.append((folha, vista))
    return criadas


def _rotulo_da_pagina(rotulo, pagina, total):
    return f"{rotulo} ({pagina + 1}/{total})" if total > 1 else rotulo


def remover_vista(doc, folha, vista):
    """Apaga a vista e o título dela."""
    titulos = [v for v in getattr(folha, "Views", []) if getattr(v, MARCA_TITULO, None) == vista.Name]
    for v in [vista] + titulos:
        try:
            folha.removeView(v)
        except Exception:
            pass
        if doc.getObject(v.Name) is not None:
            doc.removeObject(v.Name)


def _folha_igual(doc, folha):
    """Outra folha como ``folha`` (formato, conteúdo do carimbo e marca da bancada), no fim do jogo."""
    titulo = str(getattr(folha, "CarimboTitulo", "") or folha.Label.split(" - ", 1)[-1])
    nova = nova_folha(doc, getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO), titulo)
    if hasattr(folha, MARCA_CONTEUDO):
        nova.addProperty("App::PropertyString", MARCA_CONTEUDO, "Circuits", "O que a bancada põe nesta folha")
        setattr(nova, MARCA_CONTEUDO, getattr(folha, MARCA_CONTEUDO))
    return nova


def _apagar_se_vazia(doc, folha):
    if list(getattr(folha, "Views", [])):
        return
    modelo = getattr(folha, "Template", None)
    nome_modelo = modelo.Name if modelo is not None else ""
    doc.removeObject(folha.Name)
    if nome_modelo and doc.getObject(nome_modelo) is not None:
        doc.removeObject(nome_modelo)


def _acertar_tabelas(doc):
    """As tabelas de todas as folhas depois de a planilha mudar: a inteira segue as linhas novas e é dividida se
    não cabe mais; a dividida ganha ou perde folhas.

    Returns:
        Quantidade de tabelas mudadas.
    """
    mudadas, conjuntos = 0, {}
    for folha in listar_folhas(doc):
        for vista in _vistas(folha):
            info = _info(vista)
            if info.get("tipo") != "tabela":
                continue
            if info.get("quebrada"):
                conjuntos.setdefault(info.get("conjunto"), []).append((info["pagina"], folha, vista))
                continue
            planilha = doc.getObject((info.get("fontes") or [""])[0])
            if planilha is None:
                continue
            if paginas_da_tabela(planilha, getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO)):
                remover_vista(doc, folha, vista)
                paginas = inserir_tabela_dividida(doc, folha, planilha, lambda: _folha_igual(doc, folha),
                                                  info.get("rotulo"))
                for pagina, _ in paginas:
                    organizar(doc, pagina)
                mudadas += 1
                continue
            final, colunas, linhas = _celula_final(planilha)
            if str(vista.CellEnd) != final:
                largura, altura = _tamanho_da_tabela(planilha, colunas, linhas)
                vista.CellEnd = final
                info.update(largura=largura, altura=altura)
                _gravar_info(vista, info)
                organizar(doc, folha)
                mudadas += 1
    for paginas in conjuntos.values():
        paginas.sort(key=lambda p: p[0])
        mudadas += _acertar_paginas(doc, paginas)
    return mudadas


def _acertar_paginas(doc, paginas):
    _, primeira, vista = paginas[0]
    info = _info(vista)
    planilha = doc.getObject(info["fontes"][0])
    if planilha is None:
        return False
    total = max(1, len(tabelas_folha.dividir(ler_tabela(planilha), info["formato"])))
    if total == len(paginas):
        return False
    ultima = paginas[-1][1]
    for _, folha, sobra in paginas[total:]:
        remover_vista(doc, folha, sobra)
        _apagar_se_vazia(doc, folha)
    for pagina, folha, existente in paginas[:total]:
        dados = _info(existente)
        dados["rotulo"] = _rotulo_da_pagina(info["tabela"], pagina, total)
        existente.Label = dados["rotulo"]
        _gravar_info(existente, dados)
        organizar(doc, folha)
    if total > len(paginas):
        for folha, _ in _inserir_paginas(doc, _folha_igual(doc, ultima), planilha, lambda: _folha_igual(doc, primeira),
                                         info["tabela"], info["formato"], len(paginas), total, info["conjunto"]):
            organizar(doc, folha)
    return True


def inserir(doc, folha, objetos):
    """Põe os objetos na folha: planilha vira tabela; o resto, desenho 2D (pavimento = planta). A planilha que
    não cabe inteira na folha é dividida (``inserir_tabela_dividida``) e pode abrir outras folhas, já arrumadas.

    Returns:
        Vistas criadas.
    """
    criadas = []
    if _lote is None:  # dentro de um lote (Folhas do projeto), a planta já está pronta
        _preparar_planta(doc)
    for obj in objetos:
        if obj is None or obj.TypeId.startswith("TechDraw::"):
            continue
        if paginas_da_tabela(obj, getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO)):
            formato = getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO)
            paginas = inserir_tabela_dividida(doc, folha, obj, lambda titulo=_rotulo(obj): nova_folha(doc, formato, titulo))
            for outra in {f.Name: f for f, _ in paginas if f is not folha}.values():
                organizar(doc, outra)
            criadas += [vista for _, vista in paginas]
            continue
        if _eh_planilha(obj):
            final, colunas, linhas = _celula_final(obj)
            largura, altura = _tamanho_da_tabela(obj, colunas, linhas)
            # o rótulo no título: o Label da vista ganha número quando repete o da planilha
            info = {"tipo": "tabela", "fontes": [obj.Name], "largura": largura, "altura": altura,
                    "rotulo": _rotulo_da_fonte(doc, obj)}
            vista = _nova_vista(doc, folha, "TechDraw::DrawViewSpreadsheet", "Tabela", obj.Label, info)
            vista.Source = obj
            vista.CellStart, vista.CellEnd = "A1", final
            ajustar_fonte(vista)
        else:
            info = {"tipo": "desenho", "fontes": [obj.Name]}
            vista = _nova_vista(doc, folha, "TechDraw::DrawViewSymbol", "Vista", _rotulo_da_fonte(doc, obj), info)
        criadas.append(vista)
    return criadas


# --- detalhes e cortes ------------------------------------------------------------------------

def _pavimento_ou_documento(doc, obj):
    pav = pavimentos.pavimento_do_objeto(doc, obj)
    return [pav] if pav is not None else [o for o in doc.Objects if not o.InList]


def _marca_na_planta(doc, referencia, obj, valor):
    obj.addProperty("App::PropertyString", MARCA_MARCA, "Circuits", "Seta ou letra de corte/detalhe na planta")
    setattr(obj, MARCA_MARCA, valor)
    pavimentos.guardar_junto(referencia, obj)


def _limites_xy(obj):
    caixa = obj.Shape.BoundBox
    return caixa.XMin, caixa.YMin, caixa.XMax, caixa.YMax


def inserir_detalhe(doc, folha, regiao):
    """Detalhe da planta dentro da forma fechada ``regiao`` (círculo, retângulo...), ampliado."""
    usados = [_info(v).get("detalhe", "") for f in listar_folhas(doc) for v in _vistas(f)]
    nome = regras.proximo_detalhe(usados)
    if not hasattr(regiao, MARCA_DETALHE):
        regiao.addProperty("App::PropertyString", MARCA_DETALHE, "Circuits", "Região de um detalhe da folha")
    setattr(regiao, MARCA_DETALHE, nome)
    fontes = [o.Name for o in _pavimento_ou_documento(doc, regiao)]
    info = {"tipo": "detalhe", "fontes": fontes, "regiao": regiao.Name, "detalhe": nome}
    # recorte do TechDraw (retangular, pela caixa da região) com a planta inteira dentro
    vista = _nova_vista(doc, folha, "TechDraw::DrawViewClip", "Detalhe", f"Detalhe {nome}", info)
    vista.ShowFrame = True
    desenho = doc.addObject("TechDraw::DrawViewSymbol", "Detalhe_desenho")
    desenho.Label = f"Desenho do detalhe {nome}"
    desenho.ScaleType = "Custom"
    folha.addView(desenho)
    vista.addView(desenho)
    try:
        xmin, ymin, xmax, ymax = _limites_xy(regiao)
        altura = max(xmax - xmin, ymax - ymin) / 8.0
        z = regiao.Shape.BoundBox.ZMin
        texto = Draft.make_text([nome], placement=App.Vector(xmax, ymax, z), height=altura)
        _marca_na_planta(doc, regiao, texto, nome)
    except Exception as erro:
        App.Console.PrintWarning(f"Marca do detalhe {nome} não desenhada na planta: {erro}\n")
    return vista


def solidos_do_modelo(doc):
    """Objetos 3D (com sólidos) que entram nos cortes: os visíveis e os que o botão Esconder 3D escondeu."""
    resultado = []
    for obj in doc.Objects:
        if obj.TypeId.startswith("TechDraw::") or obj.TypeId in ("App::Part", "App::Link") or _eh_grupo(obj):
            continue
        forma = getattr(obj, "Shape", None)
        try:
            if forma is None or forma.isNull() or not forma.Solids or not (
                    _visivel(obj) or escondido_pelo_botao(obj)):
                continue
        except Exception:
            continue
        resultado.append(obj)
    return resultado


def _limites_3d(objetos):
    caixas = [o.Shape.BoundBox for o in objetos]
    return (min(c.XMin for c in caixas), min(c.YMin for c in caixas), min(c.ZMin for c in caixas),
            max(c.XMax for c in caixas), max(c.YMax for c in caixas), max(c.ZMax for c in caixas))


def _base_dos_cortes(doc, folha, solidos):
    base = next((v for v in getattr(folha, "Views", []) if hasattr(v, MARCA_BASE)), None)
    if base is None:
        base = doc.addObject("TechDraw::DrawViewPart", "Base_cortes")
        base.addProperty("App::PropertyBool", MARCA_BASE, "Circuits", "Vista de cima do 3D, base dos cortes")
        setattr(base, MARCA_BASE, True)
        base.Label = "Base dos cortes (escondida)"
        folha.addView(base)
    base.Source = solidos
    base.Direction = App.Vector(0, 0, 1)
    # O TechDraw exporta a vista mesmo escondida (no PDF, as faces brancas cobriam a folha):
    # fica minúscula, no canto da margem, sem a linha de corte (conferido no FreeCAD 1.0.2).
    base.ScaleType = "Custom"
    base.Scale = ESCALA_BASE_CORTES
    x0, y0, _, _ = regras.area_util(getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO))
    base.X, base.Y = x0, y0
    for propriedade, valor in (("ShowSectionLine", False), ("Visibility", False)):
        try:
            setattr(base.ViewObject, propriedade, valor)
        except Exception:
            pass
    return base


def _pontos_da_linha(linha):
    pontos = [linha.Placement.multVec(p) for p in linha.Points]
    return (pontos[0].x, pontos[0].y), (pontos[-1].x, pontos[-1].y), pontos[0].z


DESVIO_CURVA_MM = 0.25  # das curvas do corte, no modelo


def _corte_do_techdraw():
    return bool(App.ParamGet(PREFERENCIAS).GetBool(PREFERENCIA_CORTE, False))


def _solidos_globais(obj):
    """Sólidos do objeto na posição do documento (o quadro 3D, por exemplo, fica dentro de um ``App::Part``)."""
    forma = obj.Shape
    try:
        ajuste = obj.getGlobalPlacement().multiply(obj.Placement.inverse())
        if not ajuste.isIdentity():
            forma = forma.copy()
            forma.transformShape(ajuste.toMatrix())
    except Exception:
        pass
    return forma.Solids


def _polilinha(aresta):
    if len(aresta.Vertexes) == 2 and isinstance(aresta.Curve, (Part.Line, Part.LineSegment)):
        pontos = [v.Point for v in aresta.Vertexes]
    else:
        pontos = aresta.discretize(Deflection=DESVIO_CURVA_MM)
    return [(p.x, p.y) for p in pontos]


def geometria_do_corte(doc, p1, p2):
    """Corta os sólidos visíveis pelo plano vertical de P1 a P2 e projeta o que fica atrás dele.

    Returns:
        (linhas, superfícies) de ``core.folhas.svg_do_corte``.
    """
    import TechDraw

    plano = regras.corte(p1, p2)
    nx, ny, _ = plano["normal"]
    ux, uy, _ = plano["xdirecao"]
    x0, y0 = plano["origem"]
    # para o sistema da vista: x ao longo da linha, y = altura, z para quem olha (o plano é z = 0)
    matriz = App.Matrix(ux, uy, 0, -(ux * x0 + uy * y0), 0, 0, 1, 0, nx, ny, 0, -(nx * x0 + ny * y0), 0, 0, 0, 1)
    atras, superficies = [], []
    for obj in solidos_do_modelo(doc):
        for solido in _solidos_globais(obj):
            solido = solido.transformed(matriz)
            caixa = solido.BoundBox
            if caixa.ZMin >= -1e-6:  # na frente do plano: não aparece
                continue
            if caixa.ZMax <= 1e-6:
                atras.append(solido)
                continue
            frente = Part.makeBox(caixa.XLength + 20, caixa.YLength + 20, caixa.ZMax + 10,
                                  App.Vector(caixa.XMin - 10, caixa.YMin - 10, 0))
            try:
                resto = solido.cut(frente)
            except Exception as erro:
                App.Console.PrintWarning(f"{obj.Label} ficou fora do corte: {erro}\n")
                continue
            atras += resto.Solids
            for face in resto.Faces:
                if abs(face.BoundBox.ZMin) < 1e-4 and abs(face.BoundBox.ZMax) < 1e-4:
                    superficies.append([[(p.x, p.y) for p in fio.discretize(Deflection=DESVIO_CURVA_MM)]
                                        for fio in [face.OuterWire] + [f for f in face.Wires
                                                                       if not f.isSame(face.OuterWire)]])
    if not atras:
        return [], superficies
    projecao = TechDraw.projectEx(Part.makeCompound(atras), App.Vector(0, 0, 1))
    # arestas vivas e contornos aparentes visíveis; as emendas entre tangentes ficam de fora
    linhas = [_polilinha(aresta) for indice in (0, 3) for aresta in projecao[indice].Edges]
    return linhas, superficies


def _posicao_global(obj):
    try:
        return tuple(obj.getGlobalPlacement().toMatrix().A)
    except Exception:
        return ()


def _geometria_guardada(doc, p1, p2):
    """O corte já calculado, se os sólidos visíveis são os mesmos e estão no mesmo lugar; senão, calcula.
    As formas ficam guardadas para a comparação ser com elas, e não com um código que pode se repetir."""
    solidos = [(doc.Name, obj.Name, _posicao_global(obj), obj.Shape) for obj in solidos_do_modelo(doc)]
    antes = _cortes["solidos"]
    if len(antes) != len(solidos) or any(a[:3] != b[:3] or not (a[3] is b[3] or a[3].isSame(b[3]))
                                         for a, b in zip(antes, solidos)):
        _cortes.update(solidos=solidos, prontos={})
    if (p1, p2) not in _cortes["prontos"]:
        _cortes["prontos"][p1, p2] = geometria_do_corte(doc, p1, p2)
    return _cortes["prontos"][p1, p2]


def _pontos_do_corte(doc, info):
    """P1 e P2 da linha do corte; se ela foi apagada, os da última vez."""
    linha = doc.getObject(info["fontes"][0])
    if linha is not None:
        return _pontos_da_linha(linha)[:2]
    return tuple(tuple(p) for p in info["pontos"])


def _letra_do_corte(doc, linha):
    usadas = [getattr(o, MARCA_CORTE) for o in doc.Objects if hasattr(o, MARCA_CORTE)]
    letra = getattr(linha, MARCA_CORTE, "") or regras.proxima_letra(usadas)
    if not hasattr(linha, MARCA_CORTE):
        linha.addProperty("App::PropertyString", MARCA_CORTE, "Circuits", "Letra do corte desenhado na folha")
    setattr(linha, MARCA_CORTE, letra)
    return letra


def inserir_corte(doc, folha, linha):
    """Corte do modelo 3D pela linha desenhada na planta (as setas olham para a direita dela).

    Returns:
        A vista do corte, ou None se não há sólidos no modelo.
    """
    solidos = solidos_do_modelo(doc)
    if not solidos:
        return None
    letra = _letra_do_corte(doc, linha)
    p1, p2, z = _pontos_da_linha(linha)
    if _corte_do_techdraw():
        vista = _corte_nativo(doc, folha, linha, letra, p1, p2, solidos)
    else:
        info = {"tipo": "corte", "fontes": [linha.Name], "letra": letra, "pontos": [p1, p2]}
        vista = _nova_vista(doc, folha, "TechDraw::DrawViewSymbol", "Corte", regras.titulo_do_corte(letra), info)
    _desenhar_marcas_do_corte(doc, linha, p1, p2, z, letra)
    return vista


def _corte_nativo(doc, folha, linha, letra, p1, p2, solidos):
    limites = _limites_3d(solidos)
    plano = regras.corte(p1, p2, ((limites[0] + limites[3]) / 2.0, (limites[1] + limites[4]) / 2.0))
    largura, altura = regras.tamanho_do_corte(limites, plano)
    base = _base_dos_cortes(doc, folha, solidos)
    info = {"tipo": "corte", "fontes": [linha.Name], "letra": letra, "largura": largura, "altura": altura}
    vista = _nova_vista(doc, folha, "TechDraw::DrawViewSection", "Corte", regras.titulo_do_corte(letra), info)
    vista.BaseView = base
    vista.Source = solidos
    vista.SectionNormal = App.Vector(*plano["normal"])
    vista.Direction = App.Vector(*plano["normal"])
    vista.SectionOrigin = App.Vector(plano["origem"][0], plano["origem"][1], (limites[2] + limites[5]) / 2.0)
    vista.SectionSymbol = letra
    # A hachura SVG do TechDraw sai no PDF como um bloco branco por cima da folha (FreeCAD 1.0.2):
    # superfície cortada em cor sólida.
    for propriedade, valor in (("XDirection", App.Vector(*plano["xdirecao"])), ("SectionDirection", "Aligned"),
                               ("CutSurfaceDisplay", "Color")):
        try:
            setattr(vista, propriedade, valor)
        except Exception:
            pass
    return vista


def _eh_desenho(vista, info):
    """A bancada faz o SVG da vista (planta, detalhe, corte e tabela dividida; o corte do TechDraw e a tabela
    inteira, não)."""
    return info.get("tipo") in ("desenho", "detalhe") or bool(info.get("quebrada")) or (
        info.get("tipo") == "corte" and vista.TypeId == "TechDraw::DrawViewSymbol")


def _converter_corte_antigo(doc, folha, vista, info):
    """Corte do TechDraw feito por versões anteriores: vira desenho no mesmo lugar, se nada depende dele
    (cotas, por exemplo) e a linha ainda existe. Devolve a vista nova, ou None se ficou como estava."""
    linha = doc.getObject((info.get("fontes") or [""])[0])
    if vista.TypeId != "TechDraw::DrawViewSection" or linha is None or "fator" not in info or _corte_do_techdraw():
        return None
    titulo = _titulo(doc, folha, vista)
    if any(o.Name not in (folha.Name, titulo.Name) for o in vista.InList) \
            or any(getattr(vista, p, None) for p in ("CosmeticEdges", "CosmeticVertexes", "CenterLines")):
        return None
    rotulo, x, y, base = vista.Label, _mm(vista.X), _mm(vista.Y), vista.BaseView
    folha.removeView(vista)
    doc.removeObject(vista.Name)
    if base is not None and hasattr(base, MARCA_BASE) and not any(
            v.TypeId == "TechDraw::DrawViewSection" for v in folha.Views):
        folha.removeView(base)
        doc.removeObject(base.Name)
    p1, p2, _ = _pontos_da_linha(linha)
    novo = {k: v for k, v in info.items() if k not in ("largura", "altura")}
    novo["pontos"] = [p1, p2]
    nova = _nova_vista(doc, folha, "TechDraw::DrawViewSymbol", "Corte", rotulo, novo, titulo)
    _por(nova, X=x, Y=y)
    return nova


def _desenhar_marcas_do_corte(doc, linha, p1, p2, z, letra):
    for obj in [o for o in doc.Objects if getattr(o, MARCA_MARCA, None) == f"corte {letra}"]:
        doc.removeObject(obj.Name)
    tamanho = max(regras.corte(p1, p2)["comprimento"] / 15.0, 150.0)
    marcas = regras.marcas_do_corte(p1, p2, letra, tamanho)
    for pontos in marcas["setas"]:
        seta = Draft.make_wire([App.Vector(x, y, z) for x, y in pontos], closed=False, face=False)
        _marca_na_planta(doc, linha, seta, f"corte {letra}")
    for x, y, texto in marcas["letras"]:
        objeto = Draft.make_text([texto], placement=App.Vector(x, y, z), height=tamanho * 0.6)
        _marca_na_planta(doc, linha, objeto, f"corte {letra}")


# --- arrumação e atualização ------------------------------------------------------------------

def _regiao(doc, info):
    regiao = doc.getObject(info.get("regiao", ""))
    return _limites_xy(regiao) if regiao is not None else None


def _desenho_do_detalhe(clip):
    return next((v for v in getattr(clip, "Views", []) if v.TypeId == "TechDraw::DrawViewSymbol"), None)


def _tamanho(doc, vista, info, provavel=1.0):
    """(largura, altura) no modelo para ``core.folhas.organizar``. O desenho é medido na escala em que
    deve sair (a de agora, ou a ``provavel``), para a mesma conversão servir depois."""
    if info["tipo"] != "detalhe" and _eh_desenho(vista, info):
        limites = limites_do_conteudo(doc, info, 1.0 / info["escala"] if info.get("escala")
                                      else info.get("fator", provavel))
        return None if limites is None else (limites[2] - limites[0], limites[3] - limites[1])
    if info["tipo"] == "detalhe":
        regiao = _regiao(doc, info)
        return None if regiao is None else (regiao[2] - regiao[0], regiao[3] - regiao[1])
    return info.get("largura", 100.0), info.get("altura", 100.0)


# --- espessura das linhas ----------------------------------------------------------------------

def _tem_espessura(vista, info):
    """Desenhos feitos pela bancada e a tabela inteira (o corte do TechDraw tem a espessura dele, na aba Vista)."""
    return _eh_desenho(vista, info) or vista.TypeId == "TechDraw::DrawViewSpreadsheet"


def _espessura_escolhida(obj):
    try:
        return max(0.0, _mm(getattr(obj, ESPESSURA)))
    except (AttributeError, TypeError, ValueError):
        return 0.0


def _espessura_do_projeto(doc):
    if _lote is None:
        return servico_parametros.textos(doc).get("espessura_linha", "")
    if "espessura" not in _lote:
        _lote["espessura"] = servico_parametros.textos(doc).get("espessura_linha", "")
    return _lote["espessura"]


def _espessura(doc, folha, vista):
    """Espessura da linha normal da vista [mm no papel]: a dela, a da folha ou a do projeto."""
    return regras.espessura_da_linha(_espessura_escolhida(vista), _espessura_escolhida(folha),
                                     _espessura_do_projeto(doc))


def aplicar_espessuras(doc, folhas=None):
    """Leva às vistas a espessura escolhida na vista, na folha ou nos parâmetros do projeto. Só as linhas mudam: o
    desenho não é lido de novo do modelo (isso é ``atualizar``) nem sai do lugar.

    Returns:
        Quantas vistas mudaram.
    """
    mudaram = 0
    projeto = _espessura_do_projeto(doc)
    for folha in folhas or listar_folhas(doc):
        for vista in _vistas(folha):
            info = _info(vista)
            if not _tem_espessura(vista, info):
                continue
            espessura = regras.espessura_da_linha(_espessura_escolhida(vista), _espessura_escolhida(folha), projeto)
            antes = info.get("espessura", regras.ESPESSURA_NORMAL_MM)
            if abs(espessura - antes) < 1e-6:
                continue
            if _eh_desenho(vista, info):
                desenho = _desenho_do_detalhe(vista) if info["tipo"] == "detalhe" else vista
                if desenho is None or "fator" not in info:  # ainda não desenhada: já nasce com a espessura
                    continue
                _por(desenho, Symbol=regras.engrossar(desenho.Symbol, espessura / antes))
            else:
                _por(vista, LineWidth=espessura)
            info["espessura"] = espessura
            _gravar_info(vista, info)
            mudaram += 1
    return mudaram


def _folhas_com_chave(doc):
    """[(folha, (conteúdo, ordem entre as de mesmo conteúdo))]: a mesma folha antes e depois de refazer o jogo."""
    contagem, resultado = {}, []
    for folha in listar_folhas(doc):
        conteudo_ = str(getattr(folha, MARCA_CONTEUDO, "") or folha.Name)
        contagem[conteudo_] = contagem.get(conteudo_, 0) + 1
        resultado.append((folha, (conteudo_, contagem[conteudo_])))
    return resultado


def _chaves_da_vista(folha, vista):
    info = _info(vista)
    da_folha = str(getattr(folha, MARCA_CONTEUDO, "") or folha.Name)
    do_desenho = (info.get("tipo"), tuple(info.get("fontes", [])), info.get("regiao"))
    return (da_folha, *do_desenho), do_desenho


_mantendo = False


@contextlib.contextmanager
def mantendo_espessuras(doc):
    """Refazer as folhas apaga e cria de novo as vistas: no fim do bloco, a folha de mesmo conteúdo e o desenho da
    mesma coisa voltam a ter a espessura que o usuário escolheu."""
    global _mantendo
    if _mantendo:
        yield
        return
    folhas_antes, vistas_antes, soltas = {}, {}, {}
    for folha, chave_da_folha in _folhas_com_chave(doc):
        folhas_antes[chave_da_folha] = _espessura_escolhida(folha)
        for vista in _vistas(folha):
            chave, solta = _chaves_da_vista(folha, vista)
            vistas_antes.setdefault(chave, _espessura_escolhida(vista))
            soltas.setdefault(solta, _espessura_escolhida(vista))
    _mantendo = True
    try:
        yield
    finally:
        _mantendo = False
    if not any((*folhas_antes.values(), *vistas_antes.values())):
        return
    for folha, chave_da_folha in _folhas_com_chave(doc):
        valor = folhas_antes.get(chave_da_folha, 0.0)
        if valor and not _espessura_escolhida(folha):
            setattr(folha, ESPESSURA, valor)
        for vista in _vistas(folha):
            chave, solta = _chaves_da_vista(folha, vista)
            valor = vistas_antes.get(chave, soltas.get(solta, 0.0))
            if valor and hasattr(vista, ESPESSURA) and not _espessura_escolhida(vista):
                setattr(vista, ESPESSURA, valor)
    if aplicar_espessuras(doc):
        _recomputar(doc)


def _aplicar_desenho(doc, vista, info, fator, centro, folha=None):
    """Refaz o SVG da vista (ou do desenho dentro do recorte do detalhe) e põe o centro em ``centro``."""
    svg, limites = conteudo(doc, info, fator)
    if limites is None:
        return
    _garantir_espessura(vista, "da folha")
    espessura = _espessura(doc, folha, vista)
    svg = regras.engrossar(svg, espessura / regras.ESPESSURA_NORMAL_MM)
    if info["tipo"] == "detalhe":
        desenho, regiao = _desenho_do_detalhe(vista), _regiao(doc, info)
        if desenho is None or regiao is None:
            return
        x, y = regras.deslocamento_do_detalhe(limites, regiao, fator)
        _por(desenho, Symbol=svg, Scale=fator, X=x, Y=y)
        _por(vista, Width=(regiao[2] - regiao[0]) * fator, Height=(regiao[3] - regiao[1]) * fator)
    else:
        _por(vista, Symbol=svg, Scale=fator)
    _por(vista, X=centro[0], Y=centro[1])  # o TechDraw centra o desenho do símbolo no X, Y
    if info["tipo"] == "corte":
        info["pontos"] = _pontos_do_corte(doc, info)
    info.update(limites=list(limites), fator=fator, espessura=espessura)
    _gravar_info(vista, info)


def organizar(doc, folha, escala=None):
    """Escolhe a escala e arruma todas as vistas da bancada na folha (``core.folhas.organizar``).

    Returns:
        O resultado de ``core.folhas.organizar`` (``cabe`` False: use um formato maior).
    """
    with em_lote(doc):
        return _organizar(doc, folha, escala)


def cabe(doc, folha):
    """Se as vistas cabem na folha, sem desenhar nada (para montar a folha antes de ``organizar``)."""
    return _arranjo(doc, folha)[0]["cabe"]


def _arranjo(doc, folha, escala=None):
    """(resultado de ``core.folhas.organizar``, [(vista, info)] na mesma ordem)."""
    formato = getattr(folha, MARCA_FOLHA, regras.FORMATO_PADRAO)
    entradas, vistas = [], []
    infos = [(vista, _info(vista)) for vista in _vistas(folha)]
    provavel = 1.0 / escala if escala else next(
        (i["fator"] for v, i in infos if "fator" in i and not i.get("escala") and _eh_desenho(v, i)), _lote["fator"] if _lote else 1.0)
    for vista, info in infos:
        tamanho_ = _tamanho(doc, vista, info, provavel)
        if tamanho_ is None:
            continue
        entradas.append({"nome": vista.Name, "largura": tamanho_[0], "altura": tamanho_[1],
                         "tipo": info["tipo"], "titulo": info.get("rotulo") or vista.Label,
                         "escala": info.get("escala")})
        vistas.append((vista, info))
    resultado = regras.organizar(entradas, formato, escala)
    if _lote is not None and resultado["escala"]:
        _lote["fator"] = 1.0 / resultado["escala"]
    return resultado, vistas


def _organizar(doc, folha, escala):
    resultado, vistas = _arranjo(doc, folha, escala)
    for (vista, info), arranjo in zip(vistas, resultado["vistas"]):
        centro = (arranjo["x"], arranjo["y"])
        if _eh_desenho(vista, info):
            _aplicar_desenho(doc, vista, info, arranjo["fator"], centro, folha)
        else:
            _por(vista, Scale=arranjo["fator"], X=centro[0], Y=centro[1])
            info.update(fator=arranjo["fator"])
            _gravar_info(vista, info)
        titulo = _titulo(doc, folha, vista)
        texto = regras.titulo_da_vista(info.get("rotulo") or vista.Label, arranjo["escala"], info["tipo"])
        titulo_x = arranjo["titulo_x"]
        fonte = doc.getObject(info["fontes"][0]) if len(info.get("fontes", [])) == 1 else None
        if hasattr(fonte, DESENHO_PRONTO):  # várias vistas com nome próprio: o título fica no canto, não sob uma delas
            largura = max(len(linha) for linha in texto) * regras.LARGURA_LETRA_TITULO
            titulo_x = arranjo["x"] - arranjo["largura"] / 2 + largura / 2
        _por(titulo, Text=texto, X=titulo_x, Y=arranjo["titulo_y"])
    texto = regras.escala_do_carimbo(resultado["escala"], [
        (a["escala"], bool(info.get("escala"))) for a, (_, info) in zip(resultado["vistas"], vistas)
        if info["tipo"] != "tabela"])
    if texto:
        preencher(folha, {"Escala": texto})
    aplicar_espessuras(doc, [folha])
    _recomputar(doc)
    return resultado


def ajustar_fonte(vista):
    """Fonte legível na tabela (``core.folhas.fonte_das_tabelas``) no lugar da padrão do TechDraw.

    Returns: True se mudou."""
    fonte = regras.fonte_das_tabelas(sys.platform)
    if str(getattr(vista, "Font", "")) == fonte:
        return False
    vista.Font = fonte
    return True


def _preparar_planta(doc):
    """Antes de levar a planta às folhas: a nota do eletroduto mais repetido de acordo com o projeto (se há
    quadro de notas) e o fundo branco nos símbolos de projetos antigos."""
    notas.atualizar(doc)
    if identificacao.por_fundo_nos_antigos(doc):
        doc.recompute()


def atualizar(doc, folhas=None):
    """Refaz o desenho das vistas 2D e dos cortes a partir do modelo, mantendo o lugar e a escala de cada
    uma; nas tabelas, troca a fonte padrão pela legível (``ajustar_fonte``) e acerta a divisão pelas folhas
    (``_acertar_tabelas``).

    Returns:
        Quantidade de vistas refeitas.
    """
    _preparar_planta(doc)
    with em_lote(doc), mantendo_espessuras(doc):
        return _atualizar(doc, folhas)


def _atualizar(doc, folhas):
    total = _acertar_tabelas(doc)
    for folha in folhas or listar_folhas(doc):
        for vista in _vistas(folha):
            info = _info(vista)
            if info.get("fontes") == [notas.NOME_GRUPO] and doc.getObject(notas.NOME_GRUPO) is None:
                remover_vista(doc, folha, vista)  # ficou sem notas: a vista mostraria as antigas
                continue
            if info.get("tipo") == "tabela" and not info.get("quebrada"):
                _garantir_espessura(vista, "da folha")
                total += ajustar_fonte(vista)
                continue
            if info.get("tipo") == "corte":
                vista = _converter_corte_antigo(doc, folha, vista, info) or vista
                info = _info(vista)
                linha = doc.getObject((info.get("fontes") or [""])[0])
                if linha is not None and "pontos" in info:  # a linha mudou de lugar: as setas também
                    p1, p2, z = _pontos_da_linha(linha)
                    if [list(p) for p in info["pontos"]] != [list(p1), list(p2)]:
                        _desenhar_marcas_do_corte(doc, linha, p1, p2, z, info.get("letra", ""))
            if not _eh_desenho(vista, info) or "fator" not in info:
                continue
            # no lugar atual, mesmo que o usuário tenha arrastado a vista
            _aplicar_desenho(doc, vista, info, info["fator"], (_mm(vista.X), _mm(vista.Y)), folha)
            total += 1
    atualizar_carimbos(doc)
    aplicar_espessuras(doc, folhas)  # as tabelas inteiras, que o TechDraw desenha
    _recomputar(doc)
    return total
