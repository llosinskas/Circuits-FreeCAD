"""Comandos de importação de arquivos do QElectroTech.

__author__ = "llosinskas"
__copyright__ = "2025 llosinskas"
__reference__ = "Kliurka"
"""
import os
import xml.etree.ElementTree as ET

import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, falhou, padronizar, pedir_selecao, perguntar, recursos
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services.eletrodutos import subdividir_linha
from freecad.Circuits.services.qet_import import criar_planilha_fios

_PREFERENCIAS_DOCUMENTO = "User parameter:BaseApp/Preferences/Document"


def _garantir_labels_duplicados():
    """Pede autorização para ativar a preferência DuplicateLabels, se desligada."""
    preferencias = App.ParamGet(_PREFERENCIAS_DOCUMENTO)
    if preferencias.GetBool("DuplicateLabels"):
        return

    if perguntar("Importar QET", "Os condutores do QElectroTech podem ter nomes repetidos, e o FreeCAD está "
                 "configurado para não aceitar nomes (Label) repetidos.\n\nPermitir nomes repetidos no FreeCAD?"):
        preferencias.SetBool("DuplicateLabels", True)
        concluido("Importar QET", "Nomes repetidos permitidos (preferência DuplicateLabels).")


def _importar_arquivo(doc):
    caminho, _ = QtWidgets.QFileDialog.getOpenFileName(
        None, "Selecione o Arquivo do QEletrotech .qet", "", "Arquivo QET (*.qet)"
    )
    if not caminho:
        print("Sem arquivo selecionado")
        return

    try:
        root = ET.parse(caminho).getroot()
    except ET.ParseError as e:
        falhou("Importar QET", f"Não foi possível abrir o arquivo do QElectroTech: {e}")
        return

    if not root.findall(".//conductor"):
        avisar("Importar QET", "O arquivo do QElectroTech não tem dados de condutores.")
        return

    criar_planilha_fios(doc, os.path.splitext(os.path.basename(caminho))[0], root)


class ImportQET:
    def Activated(self):
        doc = App.activeDocument() or App.newDocument()
        _importar_arquivo(doc)
        _garantir_labels_duplicados()
        doc.recompute()

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "QET-logo.png",
            "Importar QET",
            "Importa um arquivo do QElectroTech para gerar componentes e cabos",
        )


class Add_Node:
    def Activated(self):
        selecao = Gui.Selection.getSelection()
        if not selecao:
            pedir_selecao("Dividir trecho", "a linha do eletroduto que quer dividir")
            return
        subdividir_linha(App.activeDocument(), selecao[0])

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "Draft_AddPoint.svg",
            "Dividir trecho",
            "Insere um ponto no meio de cada trecho da linha selecionada, para ajustar o caminho",
        )


Gui.addCommand("ImportQET", padronizar(ImportQET(), documento=False))
Gui.addCommand("Add_Node", padronizar(Add_Node()))
