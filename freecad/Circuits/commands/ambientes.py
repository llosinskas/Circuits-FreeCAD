"""Comandos dos ambientes: polilinhas a partir dos espaços e pontos automáticos pela NBR 5410."""
import FreeCADGui as Gui

from freecad.Circuits.commands._base import (avisar, concluido, documento_ou_aviso, padronizar, pedir_selecao,
                                              recursos)
from freecad.Circuits.services import ambientes, ambientes_paredes, pavimentos
from freecad.Circuits.UI.dialogs.ambientes_paredes_dialog import ModoAmbiente
from freecad.Circuits.UI.dialogs.pontos_auto_dialog import PontosAutoDialog


class GerarAmbientes:
    """Polilinha fechada de cada ambiente, dos espaços do BIM ou das formas selecionadas."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecao = Gui.Selection.getSelection()
        # o pavimento (ou uma pasta dele) selecionado na árvore escolhe o pavimento; não é um contorno
        formas = [o for o in selecao if not pavimentos.eh_pavimento(o) and not hasattr(o, "pasta")]
        if formas != selecao and not formas:
            self._pelas_paredes(doc, selecao)
            return
        selecao = formas
        if not selecao and not ambientes.listar_espacos(doc):
            self._pelas_paredes(doc)
            return
        doc.openTransaction("Ambientes")
        try:
            criadas, ignorados = ambientes.gerar_ambientes(doc, selecao or None)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        linhas = [f"{len(criadas)} ambiente(s) em polilinha, na pasta Ambientes do pavimento:"]
        linhas += [f"  {a.NomeAmbiente}: {a.TipoAmbiente}, {a.AreaAmbiente:.2f} m², {a.PerimetroAmbiente:.2f} m"
                   for a in criadas[:25]]
        if ignorados:
            linhas += ["", "Sem contorno fechado (ignorados): " + ", ".join(ignorados[:10])]
        linhas += ["", "Confira o tipo de cada um (propriedade TipoAmbiente) e use Pontos automáticos."]
        concluido("Ambientes", "\n".join(linhas), janela=True)

    def _pelas_paredes(self, doc, selecao=()):
        """Sem espaços do BIM nem seleção: um ambiente em cada região fechada pelas paredes do pavimento
        (o nível ativo do BIM, o selecionado na árvore ou o ativo da bancada)."""
        pav = pavimentos.pavimento_para_insercao(doc, selecao)
        lista = ambientes_paredes.regioes(doc, pav)
        if not lista:
            avisar("Ambientes", "Nenhum espaço do BIM nem região fechada pelas paredes neste pavimento. Desenhe as "
                "paredes (Arquitetura > Parede), crie os espaços do BIM, ou desenhe o contorno de cada ambiente com "
                "retângulo ou polilinha, selecione e clique de novo.")
            return
        doc.openTransaction("Ambientes")
        try:
            r = ambientes_paredes.todos(doc, pav, lista)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        linhas = [f"Pelas paredes de {pav.Label}: {len(r['criados'])} ambiente(s) criado(s) e "
                  f"{len(r['atualizados'])} atualizado(s):"]
        linhas += [f"  {a.NomeAmbiente}: {a.TipoAmbiente}, {a.AreaAmbiente:.2f} m²".replace(".", ",")
                   for a in (r["criados"] + r["atualizados"])[:25]]
        if r["avisos"]:
            linhas += [""] + r["avisos"]
        linhas += ["", "Renomeie cada um (propriedade NomeAmbiente, ou clique nele com Ambiente nas paredes e o nome "
                       "escolhido) e use Pontos automáticos."]
        concluido("Ambientes", "\n".join(linhas), janela=True)

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "ambientes.svg",
            "Ambientes",
            "Gera a polilinha de cada ambiente a partir dos espaços da bancada BIM, ou das formas fechadas "
            "selecionadas, com nome, tipo, área e perímetro. Sem espaços nem seleção, cria um ambiente em cada "
            "região fechada pelas paredes do pavimento",
        )


class PontosAutomaticos:
    """Prevê e coloca tomadas, interruptor e luz nos ambientes, só quando o usuário confirma."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecionados = [o for o in Gui.Selection.getSelection() if ambientes.eh_ambiente(o)]
        alvos = selecionados or ambientes.listar_ambientes(doc)
        if not alvos:
            avisar("Pontos automáticos", "Nenhum ambiente: use o botão Ambientes primeiro.")
            return

        def prever(indice, tipo, opcoes=None):
            return ambientes.plano(doc, alvos[indice], tipo, opcoes)

        dados = [{"nome": a.NomeAmbiente, "tipo": a.TipoAmbiente, "area": a.AreaAmbiente,
                  "perimetro": a.PerimetroAmbiente, "paredes": [p["rotulo"] for p in ambientes.paredes(a)],
                  "portas_projeto": prever(i, a.TipoAmbiente)["portas"]} for i, a in enumerate(alvos)]
        dialogo = PontosAutoDialog(dados, prever)
        if not dialogo.exec_():
            return
        escolhas = dialogo.get_dados()
        doc.openTransaction("Pontos automáticos")
        try:
            tomadas = luzes = equipamentos = 0
            for indice, tipo, opcoes in escolhas:
                plano = ambientes.gerar_pontos(doc, alvos[indice], tipo, opcoes)
                tomadas += len(plano["tomadas"])
                luzes += len(plano["luzes"])
                equipamentos += len(plano["equipamentos"])
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        concluido("Pontos automáticos", f"{len(escolhas)} ambiente(s), {tomadas} tomada(s), {luzes} luminária(s), "
            f"{equipamentos} equipamento(s) e os interruptores. Defina os circuitos com Circuitos > "
            "Definir circuito.")

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "pontos_auto.svg",
            "Pontos automáticos",
            "Prevê pela NBR 5410 e coloca nos ambientes as tomadas (600 VA acima da pia, as outras pelo perímetro), "
            "o interruptor (ao lado da porta), as luminárias pelo luminotécnico, o chuveiro e o ar-condicionado. "
            "Pergunta a porta, a pia e os equipamentos de cada ambiente e mostra a prévia antes de gerar",
        )


class AmbientesNasParedes:
    """Como o Room do Revit: clique dentro de uma região fechada pelas paredes para criar o ambiente."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        pav = pavimentos.pavimento_para_insercao(doc, Gui.Selection.getSelection())
        lista = ambientes_paredes.regioes(doc, pav)
        if not lista:
            avisar("Ambiente nas paredes", f"Nenhuma região fechada pelas paredes em {pav.Label if pav else 'planta'}. "
                "Desenhe as paredes com a bancada BIM (Arquitetura > Parede) no nível do pavimento; onde não há "
                "parede (sala e cozinha integradas, varanda aberta), feche com o Separador de ambiente.")
            return
        ModoAmbiente(doc, pav, lista)

    def GetResources(self):
        return recursos(
            "ambiente_paredes.svg",
            "Ambiente nas paredes",
            "Como o Room do Revit: reconhece o espaço interno cercado pelas paredes. Passe o mouse dentro de um "
            "ambiente para ver o contorno e clique para criá-lo com o nome escolhido (com etiqueta de nome e área); "
            "ou crie todos de uma vez. Portas e janelas não abrem o ambiente; pilares descontam a área. Clicar "
            "num ambiente que já existe atualiza o contorno depois de mudar as paredes",
        )


class SeparadorAmbiente:
    """Linhas que separam ambientes onde não há parede (Room Separation Line do Revit)."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        linhas = [o for o in Gui.Selection.getSelection() if hasattr(o, "Points")]
        if not linhas:
            pedir_selecao("Separador de ambiente", "as linhas que separam os ambientes",
                          "Desenhe com a Polilinha onde não há parede (entre sala e cozinha integradas, na frente da "
                          "varanda), de parede a parede.")
            return
        marcadas = ambientes_paredes.marcar_separadores(doc, linhas)
        concluido("Separador de ambiente", f"{len(marcadas)} linha(s) separando ambientes. Use Ambiente nas paredes.")

    def GetResources(self):
        return recursos(
            "separador_ambiente.svg",
            "Separador de ambiente",
            "Marca as linhas selecionadas como separadoras de ambiente (como a Room Separation Line do Revit): "
            "fecham a região onde não há parede, por exemplo entre sala e cozinha integradas",
        )


Gui.addCommand("GerarAmbientes", padronizar(GerarAmbientes(), transacao=False))
Gui.addCommand("AmbientesNasParedes", padronizar(AmbientesNasParedes(), transacao=False))
Gui.addCommand("SeparadorAmbiente", padronizar(SeparadorAmbiente()))
Gui.addCommand("PontosAutomaticos", padronizar(PontosAutomaticos(), transacao=False))
