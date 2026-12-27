"""Biblioteca de componentes: modelos .FCStd de ``Componentes/`` e os exemplos paramétricos.

A biblioteca elétrica fica em pastas iguais às categorias (``Componentes/Eletrica/Tomadas``...,
``core.biblioteca``). A prévia de cada arquivo é o PNG de mesmo nome ao lado dele
(``tools/gerar_previas_biblioteca.py``: vista isométrica, fundo branco) ou, sem ele, a
miniatura gravada no .FCStd. Mudar um arquivo de pasta quebra os links dos projetos que o
usam: ``reparar_links`` os religa pelo nome do arquivo (ao abrir o projeto,
``UI/observador_biblioteca.py``).

Todo componente inserido vira uma pasta própria (``App::Part``, que move tudo
junto) dentro de *<pavimento> > Equipamentos*, no piso do pavimento de inserção,
com a propriedade ``componente_biblioteca`` (o arquivo ou ``exemplo:<chave>``).
O arquivo entra como link (referência que acompanha a biblioteca; exige o
projeto salvo) ou como cópia; o exemplo é desenhado com primitivas
(``core.biblioteca.EXEMPLOS``).
"""
import os
import re
import zipfile

import FreeCAD as App
import Part

from freecad.Circuits import ELECTRIC_LIBRARY_PATH
from freecad.Circuits.core import biblioteca as regras
from freecad.Circuits.services import estilo, pavimentos
from freecad.Circuits.services.documento import GRUPOS_MODELO

LINK, COPIA = "link", "copia"
MARCA_OBJETO = "objeto_biblioteca"
MARCA_CORPO, COMPLETADO = "corpo_da_biblioteca", "corpo_completado"


def _arquivos(pasta):
    """(caminho, pasta relativa) de cada .FCStd da pasta e das subpastas, em ordem."""
    saida = []
    for raiz, subpastas, arquivos in os.walk(pasta):
        subpastas.sort()
        for arquivo in sorted(arquivos):
            if arquivo.lower().endswith(".fcstd"):
                saida.append((os.path.join(raiz, arquivo), os.path.relpath(raiz, pasta)))
    return saida


def listar_modelos():
    """Caminhos relativos ('Tomadas/Tomada.FCStd') dos arquivos .FCStd da biblioteca elétrica."""
    if not os.path.isdir(ELECTRIC_LIBRARY_PATH):
        return []
    return [os.path.relpath(c, ELECTRIC_LIBRARY_PATH).replace(os.sep, "/") for c, _ in _arquivos(ELECTRIC_LIBRARY_PATH)]


def listar_itens(pasta, com_exemplos=True):
    """Itens da biblioteca (``core.biblioteca``): os exemplos e os .FCStd da pasta e das subpastas."""
    itens = regras.itens_dos_exemplos() if com_exemplos else []
    for caminho, relativa in _arquivos(pasta):
        itens.append(regras.item_do_arquivo(caminho, os.path.basename(caminho), relativa))
    return itens


def previa(caminho):
    """PNG de prévia ao lado do arquivo (mesmo nome, .png), ou None."""
    png = os.path.splitext(caminho)[0] + ".png"
    return png if os.path.isfile(png) else None


def miniatura(caminho):
    """Bytes da prévia do arquivo: o PNG ao lado dele ou, sem ele, a miniatura gravada no .FCStd; ou None."""
    png = previa(caminho)
    if png:
        try:
            with open(png, "rb") as arquivo:
                return arquivo.read()
        except OSError:
            pass
    return miniatura_do_fcstd(caminho)


def miniatura_do_fcstd(caminho):
    """Bytes do PNG da miniatura gravada no .FCStd, ou None."""
    try:
        with zipfile.ZipFile(caminho) as arquivo:
            nome = next((n for n in arquivo.namelist() if n.lower() == "thumbnails/thumbnail.png"), None)
            return arquivo.read(nome) if nome else None
    except (OSError, zipfile.BadZipFile):
        return None


def criar_modelo(nome, categoria=None):
    """Cria e salva um documento novo de modelo na biblioteca, na pasta da categoria (pelo nome, sem ela)."""
    pasta = os.path.join(ELECTRIC_LIBRARY_PATH, categoria or regras.pasta_de_destino(nome))
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, nome + ".FCStd")
    doc = App.newDocument(nome)
    for grupo in GRUPOS_MODELO:
        doc.addObject("App::DocumentObjectGroup", grupo)
    App.ActiveDocument.saveAs(caminho)
    doc.recompute()
    return doc


def _renomear_se_existir(doc, objeto):
    for obj in doc.Objects:
        if obj.Label == objeto.Label:
            obj.Label = f"_{objeto.Label}"
            return True
    return False


def importar_modelo(doc, arquivo):
    """Copia os objetos de um modelo da biblioteca para um grupo do documento."""
    nome = os.path.splitext(os.path.basename(arquivo))[0]
    pasta = doc.addObject("App::DocumentObjectGroup", nome)
    origem = App.open(os.path.join(ELECTRIC_LIBRARY_PATH, *arquivo.split("/")))

    for obj in origem.Objects:
        if not _renomear_se_existir(doc, obj):
            pasta.addObject(doc.copyObject(obj))

    App.closeDocument(origem.Name)
    doc.recompute()


# --- inserção ---------------------------------------------------------------------

def _nome_interno(texto):
    nome = re.sub(r"[^A-Za-z0-9_]", "_", str(texto)) or "Componente"
    return f"_{nome}" if nome[0].isdigit() else nome


def _pasta_do_componente(doc, rotulo, origem, pavimento):
    """``App::Part`` do componente, dentro de *<pavimento> > Equipamentos*, no piso do pavimento."""
    parte = doc.addObject("App::Part", _nome_interno(rotulo))
    parte.Label = rotulo
    parte.addProperty("App::PropertyString", "componente_biblioteca", "Biblioteca",
                      "Arquivo da biblioteca ou exemplo que gerou o componente")
    parte.componente_biblioteca = str(origem)
    if pavimento is not None:
        pavimentos.pasta(doc, pavimento, "equipamentos").addObject(parte)
        posicao = parte.Placement
        posicao.Base = App.Vector(0, 0, pavimentos.elevacao(pavimento))
        parte.Placement = posicao
    return parte


def _forma_do_exemplo(dados):
    """Sólido do exemplo, com as primitivas subidas da altura de montagem."""
    altura = float(dados.get("altura_mm", 0.0))
    solidos = []
    for primitiva in dados["primitivas"]:
        if primitiva[0] == "caixa":
            (x, y, z), (dx, dy, dz) = primitiva[1], primitiva[2]
            solidos.append(Part.makeBox(dx, dy, dz, App.Vector(x, y, z + altura)))
        else:
            (x, y, z), raio, comprimento, eixo = primitiva[1], primitiva[2], primitiva[3], primitiva[4]
            solidos.append(Part.makeCylinder(raio, comprimento, App.Vector(x, y, z + altura), App.Vector(*eixo)))
    return Part.makeCompound(solidos)


def inserir_exemplo(doc, chave, pavimento=None):
    """Desenha o exemplo ``chave`` de ``core.biblioteca.EXEMPLOS`` na pasta Equipamentos do pavimento.

    Returns:
        A pasta (``App::Part``) do componente.
    """
    dados = regras.EXEMPLOS[chave]
    parte = _pasta_do_componente(doc, dados["nome"], regras.caminho_do_exemplo(chave), pavimento)
    corpo = doc.addObject("Part::Feature", _nome_interno(chave))
    corpo.Label = dados["nome"]
    corpo.Shape = _forma_do_exemplo(dados)
    for nome, tipo, valor, dica in (
            ("Descricao", "App::PropertyString", dados["descricao"], "Descrição do equipamento"),
            ("AlturaMontagem", "App::PropertyLength", float(dados.get("altura_mm", 0.0)), "Do piso à base [mm]"),
            ("Potencia", "App::PropertyFloat", float(dados.get("potencia_va", 0.0)), "Potência aparente [VA]")):
        corpo.addProperty(tipo, nome, "Equipamento", dica)
        setattr(corpo, nome, valor)
    try:
        corpo.ViewObject.ShapeColor = dados.get("cor", (0.8, 0.8, 0.8))
    except Exception:
        pass
    parte.addObject(corpo)
    doc.recompute()
    return parte


def _finais(objeto):
    """Os objetos de dentro do componente que não são grupos, com o grupo em que cada um está."""
    saida = []
    for filho in getattr(objeto, "Group", None) or []:
        if getattr(filho, "TypeId", "") in ORIGEM:
            continue
        if getattr(filho, "TypeId", "") in ("App::DocumentObjectGroup", "App::Part"):
            saida += _finais(filho)
        else:
            saida.append((filho, objeto))
    return saida


def desenhar_corpo(doc, nome_arquivo, objetos):
    """Desenha o corpo 3D que falta num componente salvo sem forma (``core.biblioteca.corpo_que_falta``).

    Args:
        objetos: os objetos (ou links) do componente, sem os grupos.
    Returns:
        (corpo, objeto vazio que ele substitui), ou None se nada falta ou a bancada não conhece o componente.
    """
    dados = regras.corpo_que_falta(nome_arquivo)
    if dados is None:
        return None
    vazio, caixas = None, []
    for obj in objetos:
        forma = Part.getShape(obj)
        if forma.isNull():
            vazio = vazio or obj
        else:
            c = forma.BoundBox
            caixas.append((c.XMin, c.YMin, c.ZMin, c.XMax, c.YMax, c.ZMax))
    if vazio is None:
        return None
    base = vazio.Placement.Base
    corpo = estilo.nova_peca_3d(doc, "Corpo_3D")
    corpo.Label = dados["nome"]
    corpo.Shape = _forma_do_exemplo(dados)
    lugar = corpo.Placement
    lugar.Base = App.Vector(*regras.ponto_do_corpo(dados["apoio"], (base.x, base.y, base.z), caixas))
    corpo.Placement = lugar
    corpo.addProperty("App::PropertyString", MARCA_CORPO, "Biblioteca",
                      "Corpo desenhado pela bancada: o componente deste arquivo foi salvo sem o 3D")
    setattr(corpo, MARCA_CORPO, vazio.Name)
    try:
        corpo.ViewObject.ShapeColor = dados["cor"]
    except Exception:
        pass
    return corpo, vazio


def completar_corpos(doc, partes=None):
    """Põe o corpo 3D nos componentes cujo arquivo só tem o símbolo. Cada componente é completado uma vez: o corpo
    apagado pelo usuário não volta.

    Returns:
        Rótulos dos componentes completados.
    """
    feitos = []
    for parte in partes if partes is not None else list(doc.Objects):
        origem = str(getattr(parte, "componente_biblioteca", "") or "")
        if not origem or origem.startswith(regras.EXEMPLO) or getattr(parte, COMPLETADO, False):
            continue
        finais = _finais(parte)
        nome = os.path.basename(origem.replace("\\", "/"))
        if any(getattr(o, "LinkedObject", o) is None for o, _ in finais):
            continue  # link quebrado: o arquivo não foi achado
        desenhado = desenhar_corpo(doc, nome, [o for o, _ in finais])
        if desenhado is None:
            continue
        corpo, vazio = desenhado
        next(g for o, g in finais if o is vazio).addObject(corpo)
        parte.addProperty("App::PropertyBool", COMPLETADO, "Biblioteca", "O corpo 3D já foi desenhado pela bancada")
        setattr(parte, COMPLETADO, True)
        feitos.append(parte.Label)
    if feitos:
        doc.recompute()
    return feitos


def _documento_aberto(caminho):
    alvo = os.path.normpath(caminho)
    return next((d for d in App.listDocuments().values() if os.path.normpath(d.FileName or "") == alvo), None)


ORIGEM = ("App::Origin", "App::Line", "App::Plane", "App::Point")  # eixos e planos de referência


def _raizes(objetos):
    """Objetos que não estão dentro de outro grupo do mesmo conjunto (sem os eixos e planos de origem,
    que o Body já leva)."""
    filhos = {f.Name for o in objetos for f in (getattr(o, "Group", None) or [])}
    return [o for o in objetos if o.Name not in filhos and getattr(o, "TypeId", "") not in ORIGEM]


def inserir_arquivo(doc, caminho, modo=LINK, pavimento=None):
    """Insere um .FCStd da biblioteca como link (referência) ou cópia, na pasta Equipamentos do pavimento.

    Returns:
        A pasta (``App::Part``) do componente.
    Raises:
        RuntimeError: link com o projeto ainda não salvo, ou arquivo vazio.
    """
    rotulo = regras.nome_amigavel(os.path.basename(caminho))
    if modo == LINK and not doc.FileName:
        raise RuntimeError("Para inserir como link, salve o projeto antes (ou escolha Cópia).")
    if modo == COPIA:
        antes = {o.Name for o in doc.Objects}
        doc.mergeProject(caminho)
        novos = [o for o in doc.Objects if o.Name not in antes]
        if not novos:
            raise RuntimeError(f"Nenhum objeto em {os.path.basename(caminho)}.")
        parte = _pasta_do_componente(doc, rotulo, caminho, pavimento)
        for obj in _raizes(novos):
            parte.addObject(obj)
        doc.recompute()
        completar_corpos(doc, [parte])
        return parte

    origem = _documento_aberto(caminho) or App.openDocument(caminho, hidden=True)
    if not origem.Objects:
        raise RuntimeError(f"Nenhum objeto em {os.path.basename(caminho)}.")
    App.setActiveDocument(doc.Name)
    parte = _pasta_do_componente(doc, rotulo, caminho, pavimento)
    prefixo = _nome_interno(os.path.splitext(os.path.basename(caminho))[0])

    def ligar(obj, destino):
        if obj.TypeId == "App::DocumentObjectGroup":  # o grupo é recriado aqui, com links dentro
            grupo = doc.addObject("App::DocumentObjectGroup", _nome_interno(f"{prefixo}_{obj.Label}"))
            grupo.Label = obj.Label
            destino.addObject(grupo)
            for filho in obj.Group:
                ligar(filho, grupo)
            return
        link = doc.addObject("App::Link", _nome_interno(f"{prefixo}_{obj.Label}"))
        link.Label = obj.Label
        link.LinkedObject = obj
        link.addProperty("App::PropertyString", MARCA_OBJETO, "Biblioteca",
                         "Nome interno do objeto no arquivo da biblioteca (para religar se o arquivo mudar de pasta)")
        setattr(link, MARCA_OBJETO, obj.Name)
        destino.addObject(link)

    for obj in _raizes(list(origem.Objects)):
        ligar(obj, parte)
    doc.recompute()
    completar_corpos(doc, [parte])
    return parte


def inserir(doc, caminho, modo=LINK, pavimento=None):
    """Insere o item da biblioteca (exemplo ou arquivo) e devolve a pasta dele."""
    chave = regras.chave_do_exemplo(caminho)
    return inserir_exemplo(doc, chave, pavimento) if chave else inserir_arquivo(doc, caminho, modo, pavimento)


# --- links quebrados (arquivo da biblioteca mudou de pasta) ------------------------------

def achar_na_biblioteca(nome_arquivo, pastas=None):
    """Caminho do arquivo de mesmo nome em alguma pasta da biblioteca, ou None."""
    from freecad.Circuits import LIBRARY_PATH
    alvo = nome_arquivo.lower()
    for pasta in pastas or (LIBRARY_PATH,):
        for caminho, _ in _arquivos(pasta):
            if os.path.basename(caminho).lower() == alvo:
                return caminho
    return None


def _links(objeto):
    """Os App::Link de dentro do componente (também nos grupos recriados)."""
    saida = []
    for filho in getattr(objeto, "Group", None) or []:
        if filho.TypeId == "App::Link":
            saida.append(filho)
        else:
            saida += _links(filho)
    return saida


def _alvo_do_link(link, objetos, prefixo):
    """Objeto do arquivo para o link: pelo nome interno gravado (``objeto_biblioteca``), pelo nome do link
    (``<arquivo>_<rótulo original>``, como ``inserir_arquivo`` o monta) ou pelo rótulo sem o número que o
    FreeCAD acrescenta para não repetir."""
    gravado = getattr(link, MARCA_OBJETO, "")
    if gravado:
        alvo = next((o for o in objetos if o.Name == gravado), None)
        if alvo is not None:
            return alvo
    alvo = next((o for o in objetos if _nome_interno(f"{prefixo}_{o.Label}") == link.Name), None)
    if alvo is not None:
        return alvo
    rotulo = re.sub(r"\d{3}$", "", str(link.Label))
    return next((o for o in objetos if o.Label in (link.Label, rotulo)), None)


def componentes_quebrados(doc):
    """Componentes da biblioteca (``componente_biblioteca``) cujo arquivo não existe mais nesse caminho."""
    saida = []
    for obj in doc.Objects:
        origem = str(getattr(obj, "componente_biblioteca", "") or "")
        if origem and not regras.chave_do_exemplo(origem) and not origem.startswith(regras.EXEMPLO) \
                and not os.path.isfile(origem):
            saida.append(obj)
    return saida


def reparar_links(doc, pastas=None):
    """Religa os componentes cujo arquivo mudou de pasta (ou de lugar) ao arquivo de mesmo nome na biblioteca.

    Cada App::Link sem objeto volta a apontar para o objeto de mesmo rótulo no arquivo achado, e
    ``componente_biblioteca`` recebe o caminho novo. As cópias (sem links) só ganham o caminho novo.

    Returns:
        (religados [rótulos], não achados [nomes de arquivo]).
    """
    religados, faltando = [], []
    ativo = App.ActiveDocument
    for parte in componentes_quebrados(doc):
        nome = os.path.basename(str(parte.componente_biblioteca).replace("\\", "/"))
        novo = achar_na_biblioteca(nome, pastas)
        if novo is None:
            faltando.append(nome)
            continue
        quebrados = [l for l in _links(parte) if l.LinkedObject is None]
        if quebrados:
            origem = _documento_aberto(novo) or App.openDocument(novo, hidden=True)
            prefixo = _nome_interno(os.path.splitext(nome)[0])
            for link in quebrados:
                alvo = _alvo_do_link(link, origem.Objects, prefixo)
                if alvo is not None:
                    link.LinkedObject = alvo
        parte.componente_biblioteca = novo
        religados.append(parte.Label)
    if ativo is not None:
        App.setActiveDocument(ativo.Name)
    if religados:
        doc.recompute()
    return religados, faltando
