"""Comando de importação de desenhos DWG e DXF para o pavimento selecionado."""
import os

import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, falhou, padronizar, recursos
from freecad.Circuits.qt import QtCore, QtWidgets
from freecad.Circuits.services import desenhos, pavimentos
from freecad.Circuits.UI.dialogs.desenho_dialog import DesenhoDialog

TITULO = "Importar DWG/DXF"
SEM_CONVERSOR = ("O FreeCAD precisa de um conversor para abrir DWG, e nenhum foi encontrado neste computador.\n\n"
                 "Instale o ODA File Converter (gratuito, opendesign.com/guestfiles/oda_file_converter) e tente de "
                 "novo, ou salve o desenho como DXF no CAD e importe o DXF.\n\nSe o conversor já está instalado, "
                 "indique o caminho em Editar > Preferências > Importar/Exportar > DWG.")


class _Espera:
    """Cursor de espera enquanto lê ou cria, que podem demorar."""

    def __enter__(self):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)

    def __exit__(self, *_):
        QtWidgets.QApplication.restoreOverrideCursor()


def _origem(grupo):
    return grupo.OrigemDesenho.x, grupo.OrigemDesenho.y


class ImportarDesenho:
    """Põe a planta em DWG ou DXF no piso do pavimento selecionado, na pasta dela, com um objeto por camada."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        caminho = QtWidgets.QFileDialog.getOpenFileName(
            None, TITULO, "", "Desenhos (*.dwg *.dxf *.DWG *.DXF);;Todos os arquivos (*)")[0]
        if not caminho:
            return
        try:
            with _Espera():
                desenho = desenhos.ler(caminho)
        except desenhos.SemConversor:
            avisar(TITULO, SEM_CONVERSOR)
            return
        except (ValueError, OSError) as erro:
            falhou(TITULO, f"Não foi possível abrir {os.path.basename(caminho)}.\n\n{erro}")
            return
        atual = pavimentos.pavimento_do_desenho(doc, selecao)
        todos = pavimentos.listar(doc)
        anteriores = {pav.Label: desenhos.anterior(doc, caminho, pav) for pav in todos}
        dialogo = DesenhoDialog(
            TITULO, os.path.basename(caminho), desenho, [(pav.Label, pavimentos.elevacao(pav)) for pav in todos],
            atual.Label, [(grupo.Label, _origem(grupo)) for grupo in reversed(desenhos.listar(doc))],
            {nome: (grupo.UnidadeDesenho, _origem(grupo)) for nome, grupo in anteriores.items() if grupo is not None})
        if not dialogo.exec_():
            return
        dados = dialogo.get_dados()
        nome = dados.pop("pavimento")
        with _Espera():
            grupo, falhas = desenhos.importar(doc, caminho, desenho, pavimentos.por_nome(doc, nome), **dados)
        Gui.Selection.clearSelection()
        for obj in desenhos.camadas_da_pasta(grupo):
            Gui.Selection.addSelection(obj)
        Gui.SendMsgToActiveView("ViewSelection")
        hachuras = desenho["ignorados"].get("HATCH", 0)
        fora = [f"{quantos} {tipo}" for tipo, quantos in sorted(desenho["ignorados"].items()) if tipo != "HATCH"]
        if falhas:
            fora.append(f"{falhas} com medidas inválidas")
        aviso = f"\n\nFicaram de fora: {', '.join(fora)}." if fora else ""
        if any(tipo.startswith(("AEC", "ACAD_PROXY")) for tipo in desenho["ignorados"]):
            aviso += ("\nOs objetos do AutoCAD Architecture (AEC) só saem depois do comando EXPORTTOAUTOCAD no "
                      "AutoCAD.")
        camadas = sum(1 for obj in grupo.Group if hasattr(obj, "camada"))
        sem_hachura = f" As hachuras ({hachuras}) não são importadas." if hachuras else ""
        concluido(TITULO, f"{grupo.Label}: {camadas} camada(s) em {nome} > Desenhos importados.{sem_hachura}{aviso}",
                  janela=bool(aviso))

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "importar_desenho.svg",
            TITULO,
            "Põe uma planta em DWG ou DXF no piso do pavimento selecionado, numa pasta com um objeto por camada. "
            "O mesmo arquivo de novo substitui o anterior no mesmo lugar",
        )


Gui.addCommand("ImportarDesenho", padronizar(ImportarDesenho()))
