"""Gera a prévia (PNG) de cada componente da biblioteca, para o diálogo da biblioteca.

A miniatura que o FreeCAD grava no .FCStd sai com o fundo escuro da vista e, em
muitos arquivos, só com o símbolo 2D pequeno. Este roteiro abre cada .FCStd de
``Componentes/`` no FreeCAD, esconde o que não é forma (origem, eixos, planos, pontos),
enquadra só as formas, em vista isométrica (ou de cima, se o componente for só o
símbolo 2D), com fundo branco, e grava ``<nome>.png`` ao lado do arquivo
(``services.biblioteca.previa``). Sem forma nenhuma, não grava (e apaga a prévia
antiga): o diálogo usa a miniatura do arquivo clareada ou o ícone da categoria.
O .FCStd não é alterado (é fechado sem salvar).

Rode dentro do FreeCAD com interface (Macro > Executar, ou na linha de comando)::

    freecad tools/gerar_previas_biblioteca.py

Por padrão só gera as que faltam; com a variável ``CIRCUITS_PREVIAS_TODAS=1``, refaz todas.
"""
import os
import time

import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits import LIBRARY_PATH as BIBLIOTECA  # noqa: E402  (a pasta Componentes da bancada)
from freecad.Circuits.services import biblioteca  # noqa: E402

LADO = 384  # px


def _esperar(segundos):
    fim = time.time() + segundos
    while time.time() < fim:
        Gui.updateGui()
        time.sleep(0.02)


NAO_SAO_FORMA = ("App::Origin", "App::Line", "App::Plane", "App::Point", "App::DocumentObjectGroup")
LIMITE_MM = 1e6  # caixa maior que isto é infinita (eixos e planos)


def _formas(doc):
    """Objetos visíveis com forma de verdade (finita, não nula)."""
    saida = []
    for obj in doc.Objects:
        if obj.TypeId in NAO_SAO_FORMA or obj.ViewObject is None or not obj.ViewObject.Visibility:
            continue
        forma = getattr(obj, "Shape", None)
        if forma is None or forma.isNull() or not forma.BoundBox.isValid():
            continue
        caixa = forma.BoundBox
        if max(caixa.XLength, caixa.YLength, caixa.ZLength) > LIMITE_MM:
            continue
        saida.append(obj)
    return saida


def gerar(caminho, refazer=False):
    destino = os.path.splitext(caminho)[0] + ".png"
    if os.path.exists(destino) and not refazer:
        return None
    doc = App.openDocument(caminho)
    try:
        # componente salvo sem forma: a prévia mostra o corpo que a bancada desenha na inserção (nada é salvo)
        biblioteca.desenhar_corpo(doc, os.path.basename(caminho), [
            o for o in doc.Objects if o.TypeId not in NAO_SAO_FORMA and hasattr(o, "Shape")])
        doc.recompute()
        _esperar(0.3)
        formas = _formas(doc)
        if not formas:
            if os.path.exists(destino):
                os.remove(destino)
            App.Console.PrintWarning(f"{os.path.basename(caminho)}: sem forma para a prévia\n")
            return None
        nomes = {o.Name for o in formas}
        for obj in doc.Objects:  # o resto (origem, pontos, objetos sem forma) fora do enquadramento
            if obj.Name not in nomes and obj.ViewObject is not None and obj.TypeId != "App::DocumentObjectGroup":
                obj.ViewObject.Visibility = False
        plano = all(o.Shape.BoundBox.ZLength < 1e-6 for o in formas)
        vista = Gui.getDocument(doc.Name).ActiveView
        vista.viewTop() if plano else vista.viewIsometric()
        _esperar(0.2)
        vista.fitAll()
        _esperar(0.3)
        vista.saveImage(destino, LADO, LADO, "White")
    finally:
        App.closeDocument(doc.Name)
    return destino


def main():
    refazer = os.environ.get("CIRCUITS_PREVIAS_TODAS") == "1"
    feitos = []
    for raiz, _, arquivos in os.walk(BIBLIOTECA):
        for arquivo in sorted(arquivos):
            if arquivo.lower().endswith(".fcstd"):
                try:
                    if gerar(os.path.join(raiz, arquivo), refazer):
                        feitos.append(arquivo)
                except Exception as erro:
                    App.Console.PrintError(f"{arquivo}: {erro}\n")
    App.Console.PrintMessage(f"{len(feitos)} prévia(s) gerada(s) em {BIBLIOTECA}\n")
    return feitos


if __name__ == "__main__":
    main()
