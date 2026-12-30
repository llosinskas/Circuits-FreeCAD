"""Desenhos DWG e DXF importados: uma pasta por arquivo dentro do pavimento, com um objeto por camada (a grande,
dividida em regiões).

O DXF é lido pela bancada (``core.dxf``), porque o importador do FreeCAD muda de uma versão para outra. O DWG passa
antes pelo conversor que o FreeCAD achar (ODA File Converter, LibreDWG ou QCAD).
"""
import os
import shutil
import tempfile

import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import dxf
from freecad.Circuits.services import pavimentos
from freecad.Circuits.services.transacao import transacao

CINZA = (0.6, 0.6, 0.6)
MARCA = "desenho_importado"
FATOR_LETRA = 1.35  # o DXF mede a letra maiúscula; o Draft, o corpo da fonte
MINIMO_MM = 1e-4


class SemConversor(Exception):
    """Não há conversor de DWG instalado."""


# --- Leitura --------------------------------------------------------------------------------------
def _dwg_para_dxf(caminho):
    """Conteúdo do DWG em DXF.

    A conversão é numa cópia com nome simples, numa pasta só dela: os conversores tropeçam em acentos e espaços, e o
    da ODA lê a pasta inteira.
    """
    import importDWG

    if not any(achar() for achar in (lambda: importDWG.get_libredwg_converter("dwg2dxf"),
                                     importDWG.get_oda_converter, importDWG.get_qcad_converter)):
        raise SemConversor
    pasta = tempfile.mkdtemp(prefix="circuits_dwg_")
    convertido = None
    try:
        copia = os.path.join(pasta, "desenho.dwg")
        shutil.copyfile(caminho, copia)
        convertido = importDWG.convertToDxf(copia)
        if not convertido or not os.path.exists(convertido):
            raise ValueError("O conversor não conseguiu ler o DWG. Salve-o como DXF no CAD e importe o DXF.")
        with open(convertido, "rb") as arquivo:
            return arquivo.read()
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
        if convertido and os.path.basename(convertido) == "desenho.dxf":
            shutil.rmtree(os.path.dirname(convertido), ignore_errors=True)


def ler(caminho):
    """O desenho de ``core.dxf.ler``.

    Raises:
        SemConversor: DWG sem conversor instalado.
        ValueError: arquivo que não dá para ler, ou sem nada no espaço do modelo.
    """
    if caminho.lower().endswith(".dwg"):
        dados = _dwg_para_dxf(caminho)
    else:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
    desenho = dxf.ler(dados)
    if dxf.limites(desenho) is None:
        raise ValueError("O desenho não tem linhas nem textos no espaço do modelo (Model).")
    return desenho


# --- Desenhos do projeto --------------------------------------------------------------------------
def listar(doc):
    """Pastas dos desenhos importados, na ordem em que entraram."""
    return [obj for obj in doc.Objects if hasattr(obj, MARCA)]


def anterior(doc, caminho, pavimento):
    """A pasta do mesmo arquivo (pelo nome) já importado neste pavimento, ou None."""
    nome = os.path.basename(caminho).lower()
    for grupo in listar(doc):
        dono = pavimentos.pavimento_do_objeto(doc, grupo)
        if os.path.basename(getattr(grupo, MARCA)).lower() == nome and dono is not None \
                and dono.Name == pavimento.Name:
            return grupo
    return None


def _filhos(grupo):
    for obj in grupo.Group:
        yield obj
        yield from getattr(obj, "Group", [])


# --- Criação --------------------------------------------------------------------------------------
def _forma(formas):
    """(Compound das formas, quantas não puderam ser feitas)."""
    prontas, falhas = [], 0
    for tipo, *dados in formas:
        try:
            if tipo == "circulo":
                (x, y), raio = dados
                prontas.append(Part.makeCircle(raio, App.Vector(x, y, 0)))
                continue
            pontos = []
            for x, y in dados[0]:
                ponto = App.Vector(x, y, 0)
                if not pontos or ponto.distanceToPoint(pontos[-1]) > MINIMO_MM:
                    pontos.append(ponto)
            if len(pontos) < 2:
                continue  # um ponto só: não há o que desenhar
            if tipo == "arco" and len(pontos) == 3 and abs(
                    (pontos[1] - pontos[0]).cross(pontos[2] - pontos[0]).z) > MINIMO_MM ** 2:
                prontas.append(Part.Arc(*pontos).toShape())
            else:
                prontas.append(Part.makePolygon(pontos))
        except Exception:  # medida degenerada no arquivo: o resto do desenho entra
            falhas += 1
    return Part.makeCompound(prontas) if prontas else None, falhas


def _rotular(obj, nome, grupo):
    """O FreeCAD que não aceita nomes repetidos poria um número ("0" virava "0001"): o arquivo diz de quem é."""
    obj.Label = nome
    if obj.Label != nome:
        obj.Label = f"{nome} ({grupo.Label})"


def _pintar(obj, cor, visivel):
    vista = obj.ViewObject
    if vista is None:
        return
    vista.LineColor = vista.PointColor = cor
    vista.LineWidth, vista.PointSize = 1.0, 1.0
    vista.Visibility = visivel


def _texto(dados, posicao, cor, visivel):
    lugar = App.Placement(App.Vector(dados["x"], dados["y"], 0), App.Rotation(dados["angulo"], 0, 0))
    altura = dados["altura"] * FATOR_LETRA
    obj = Draft.make_text(dados["linhas"], placement=posicao.multiply(lugar), height=altura)
    vista = obj.ViewObject
    if vista is not None:
        vista.Justification = dados["alinhamento"]
        vista.LineSpacing = dados["passo"] / altura
        vista.TextColor = cor
        vista.Visibility = visivel
    return obj


def _guardar(grupo, tipo, nome, valor, dica):
    if not hasattr(grupo, nome):
        grupo.addProperty(tipo, nome, "Desenho importado", dica)
    setattr(grupo, nome, valor)


def importar(doc, caminho, desenho, pavimento, unidade, origem, camadas, textos=True, cinza=True):
    """Põe o desenho no piso do pavimento, em Desenhos importados > nome do arquivo.

    O mesmo arquivo de novo no mesmo pavimento é a revisão dele: substitui o anterior e mantém o lugar, as cores e as
    camadas escondidas.

    Args:
        unidade: chave de ``core.dxf.UNIDADES``.
        origem: ponto do arquivo, na unidade dele, que vai para a origem do projeto.
        camadas: nomes das que entram.

    Returns:
        (pasta do desenho, quantidade de formas que não puderam ser feitas).
    """
    fator = dxf.UNIDADES[unidade]
    escolhidas = {nome for nome in desenho["camadas"] if nome in camadas}
    pronto = dxf.ajustar({**desenho, "formas": {n: f for n, f in desenho["formas"].items() if n in escolhidas},
                          "textos": [t for t in desenho["textos"] if textos and t["camada"] in escolhidas]},
                         fator, origem)
    with transacao(doc, "Importar DWG/DXF"):
        grupo, antes = anterior(doc, caminho, pavimento), {}
        posicao = App.Placement(App.Vector(0, 0, pavimentos.elevacao(pavimento)), App.Rotation())
        if grupo is None:
            grupo = doc.addObject("App::DocumentObjectGroup", "Desenho")
            pavimentos.pasta(doc, pavimento, "desenhos").addObject(grupo)
        else:
            for obj in _filhos(grupo):
                if hasattr(obj, "camada") and obj.ViewObject is not None:
                    antes[obj.camada] = (tuple(obj.ViewObject.LineColor)[:3], bool(obj.ViewObject.Visibility))
                    posicao = App.Placement(obj.Placement)
            for nome in [obj.Name for obj in reversed(list(_filhos(grupo)))]:
                doc.removeObject(nome)
        grupo.Label = os.path.splitext(os.path.basename(caminho))[0]
        _guardar(grupo, "App::PropertyString", MARCA, caminho, "Arquivo de onde veio")
        _guardar(grupo, "App::PropertyString", "UnidadeDesenho", unidade, "Unidade em que o arquivo foi desenhado")
        _guardar(grupo, "App::PropertyVector", "OrigemDesenho", App.Vector(origem[0] * fator, origem[1] * fator, 0),
                 "Ponto do arquivo [mm] posto na origem do projeto")

        def aparencia(nome):
            do_arquivo = desenho["camadas"][nome]
            return antes.get(nome, (CINZA if cinza else tuple(do_arquivo["cor"]), do_arquivo["visivel"]))

        falhas = 0
        for nome in sorted(pronto["formas"], key=str.lower):
            regioes = dxf.regioes(pronto["formas"][nome])
            pasta_camada = grupo
            if len(regioes) > 1:  # planta grande: um objeto por região, para o FreeCAD pular o que está fora da tela
                pasta_camada = doc.addObject("App::DocumentObjectGroup", "Camada_dividida")
                _rotular(pasta_camada, nome, grupo)
                grupo.addObject(pasta_camada)
            for n, regiao in enumerate(regioes, 1):
                forma, perdidas = _forma(regiao)
                falhas += perdidas
                if forma is None:
                    continue
                obj = doc.addObject("Part::Feature", "Camada")
                _rotular(obj, nome if len(regioes) == 1 else f"{nome} - parte {n}", grupo)
                obj.addProperty("App::PropertyString", "camada", "Desenho importado", "Camada do arquivo")
                obj.camada = nome
                obj.Shape = forma
                obj.Placement = posicao
                _pintar(obj, *aparencia(nome))
                pasta_camada.addObject(obj)
            if pasta_camada is not grupo and pasta_camada.ViewObject is not None:
                pasta_camada.ViewObject.Visibility = aparencia(nome)[1]
        if pronto["textos"]:
            pasta_textos = doc.addObject("App::DocumentObjectGroup", "Textos_desenho")
            _rotular(pasta_textos, "Textos", grupo)
            grupo.addObject(pasta_textos)
            for dados in pronto["textos"]:
                pasta_textos.addObject(_texto(dados, posicao, *aparencia(dados["camada"])))
        doc.recompute()
    return grupo, falhas


def quantas_camadas(grupo):
    """Camadas do arquivo que entraram (a dividida em regiões conta uma vez)."""
    return len({obj.camada for obj in _filhos(grupo) if hasattr(obj, "camada")})


def camadas_da_pasta(grupo):
    """Os objetos do desenho que têm lugar próprio, para selecionar e mover todos juntos."""
    return [obj for obj in _filhos(grupo) if hasattr(obj, "Placement")]
