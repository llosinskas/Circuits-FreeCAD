"""Comandos de pavimentos: escolher o pavimento ativo e mover símbolos entre pavimentos."""
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao, recursos
from freecad.Circuits.qt import QtWidgets
from freecad.Circuits.services import pavimentos as servico
from freecad.Circuits.UI.dialogs.pavimento_dialog import DefinirPavimentoDialog


class DefinirPavimento:
    """Escolhe o pavimento onde os próximos símbolos entram, ou cria um novo."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        nome, elevacao, altura = servico.sugestao_novo(doc)
        sugestao = {"nome": nome, "elevacao_mm": elevacao, "altura_mm": altura}
        dialog = DefinirPavimentoDialog(servico.resumo(doc), sugestao)
        if not dialog.exec_():
            return
        dados = dialog.get_dados()
        pav = servico.definir(doc, dados["nome"], dados["elevacao_mm"], dados["altura_mm"])
        concluido("Pavimento", f"Pavimento ativo: {pav.Label}. Os próximos símbolos entram nele.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "pavimento.svg",
            "Pavimento",
            "Escolhe ou cria o pavimento onde os próximos símbolos entram, cada um na pasta do seu tipo",
        )


class AdicionarNivelBIM:
    """Cria um nível da bancada BIM e o torna o pavimento ativo."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        nome, elevacao, altura = servico.sugestao_novo(doc)
        sugestao = {"nome": nome, "elevacao_mm": elevacao, "altura_mm": altura}
        dialog = DefinirPavimentoDialog(
            servico.resumo(doc), sugestao, titulo="Adicionar nível do BIM", selecionar_sugestao=True
        )
        if not dialog.exec_():
            return
        dados = dialog.get_dados()
        try:
            nivel = servico.criar_nivel_bim(doc, dados["nome"], dados["elevacao_mm"], dados["altura_mm"])
        except Exception as erro:
            avisar("Nível do BIM", f"Não foi possível criar o nível: {erro}")
            return
        concluido("Nível do BIM", f"Nível do BIM ativo: {nivel.Label}. Os próximos símbolos entram nele.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "nivel_bim.svg",
            "Nível do BIM",
            "Cria um nível da bancada BIM, com nome, cota e altura, e o torna o pavimento ativo",
        )


class AjustarCotas:
    """Recoloca todos os símbolos 2D no Z do piso do pavimento."""

    def Activated(self):
        doc = documento_ou_aviso()
        if doc:
            ajustados, trocadas = servico.ajustar_cotas(doc)
            texto = f"{ajustados} símbolo(s) na cota do piso do pavimento."
            if trocadas:
                texto += f" {trocadas} tomada(s) trocada(s) por baixa, média ou alta pela altura."
            concluido("Ajustar cotas", texto)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "ajustar_cotas.svg",
            "Ajustar cotas",
            "Põe cada símbolo 2D no Z do piso do seu pavimento; a altura de montagem fica só no 3D e define se a tomada é baixa, média ou alta",
        )


class MoverParaPavimento:
    """Move os símbolos selecionados para as pastas de outro pavimento."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = [obj for obj in Gui.Selection.getSelection()
                   if servico.chave_do_objeto(obj) or hasattr(obj, "desenho_importado")]
        if not selecao:
            pedir_selecao("Mover para pavimento", "os símbolos que quer mover (Ctrl + clique)")
            return
        pavimentos = servico.resumo(doc)
        if not pavimentos:
            avisar("Mover para pavimento", "Ainda não há pavimentos. Crie um no botão Pavimento.")
            return
        nomes = [p["nome"] for p in pavimentos]
        atual = next((i for i, p in enumerate(pavimentos) if p["ativo"]), 0)
        nome, ok = QtWidgets.QInputDialog.getItem(
            None, "Mover para pavimento", f"Mover {len(selecao)} símbolo(s) para o pavimento:", nomes, atual, False
        )
        if ok:
            movidos = servico.mover(doc, selecao, servico.por_nome(doc, nome))
            concluido("Mover para pavimento", f"{movidos} símbolo(s) movido(s) para {nome}.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "mover_pavimento.svg",
            "Mover para pavimento",
            "Move os símbolos selecionados para as pastas de outro pavimento",
        )


Gui.addCommand("DefinirPavimento", padronizar(DefinirPavimento()))
Gui.addCommand("AdicionarNivelBIM", padronizar(AdicionarNivelBIM()))
Gui.addCommand("MoverParaPavimento", padronizar(MoverParaPavimento()))
Gui.addCommand("AjustarCotas", padronizar(AjustarCotas()))
