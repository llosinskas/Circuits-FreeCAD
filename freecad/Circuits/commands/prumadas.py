"""Comandos das prumadas verticais (energia, dados, interfone e iluminação de emergência) e da subida
vertical de eletroduto, eletrocalha ou busway entre pavimentos (2D e 3D)."""
import FreeCADGui as Gui

from freecad.Circuits.commands._base import avisar, concluido, documento_ou_aviso, padronizar, recursos
from freecad.Circuits.objects.prumada import andares_do_texto
from freecad.Circuits.services import alinhamento, pavimentos
from freecad.Circuits.services import prumadas as servico
from freecad.Circuits.services import subidas
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode
from freecad.Circuits.UI.dialogs.prumada_dialog import PrumadaDialog
from freecad.Circuits.UI.dialogs.subida_dialog import SubidaDialog
from freecad.Circuits.services.transacao import transacao

TITULO = "Prumadas verticais"


def _atuais(obj):
    nomes = ("Energia", "Dados", "Interfone", "IluminacaoEmergencia", "SecaoAlimentador", "CondutoresPorUnidade",
             "FormaEnergia", "PontosDados", "EletrodutoDados", "CabosInterfone", "EletrodutoInterfone",
             "CircuitosEmergencia", "SecaoEmergencia", "TipoEletroduto")
    return {nome: getattr(obj, nome) for nome in nomes if hasattr(obj, nome)}


def _resumo(obj):
    linhas = "\n".join(f"  {linha}" for linha in obj.Resumo[:12])
    mais = f"\n  ... e mais {len(obj.Resumo) - 12} trechos" if len(obj.Resumo) > 12 else ""
    return f"{TITULO}:\n{linhas}{mais}\n"


class ProjetoPrumadas:
    """Insere (ou edita, com a prumada selecionada) as prumadas verticais do edifício."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        selecionada = next((o for o in Gui.Selection.getSelection() if servico.eh_prumada(o)), None)
        if selecionada is not None:
            dialogo = PrumadaDialog(andares_do_texto(selecionada.Andares), _atuais(selecionada), editando=True)
            if not dialogo.exec_():
                return
            doc.openTransaction(TITULO)
            try:
                servico.atualizar(doc, selecionada, **dialogo.get_dados())
                doc.commitTransaction()
            except Exception:
                doc.abortTransaction()
                raise
            concluido("Prumadas verticais", _resumo(selecionada))
            return
        andares = servico.andares_do_projeto(doc)
        if len(andares) < 2:
            avisar("Prumadas verticais", "Crie antes os pavimentos do edifício (Projeto ▾ > Pavimento ou os níveis do BIM): a "
                              "prumada vai do pavimento mais baixo aos de cima. Os andares e as unidades também podem "
                              "ser ajustados na tabela do formulário.")
        dialogo = PrumadaDialog(andares or [], editando=False)
        if not dialogo.exec_():
            return
        dados = dialogo.get_dados()
        if len(dados["Andares"]) < 2:
            avisar("Prumadas verticais", "A prumada precisa de pelo menos dois andares na tabela.")
            return
        base = min(dados["Andares"], key=lambda a: a["cota"])
        pavimento = pavimentos.por_nome(doc, base["nome"]) or pavimentos.pavimento_para_insercao(doc)
        doc.openTransaction(TITULO)
        try:
            obj = servico.criar(doc, pavimento, **dados)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        concluido("Prumadas verticais", _resumo(obj) + "Clique na planta no ponto do shaft (R gira).")

        def desenhar():
            with transacao(doc, "Prumadas verticais"):
                servico.desenhar_2d(doc, obj)
            concluido("Prumadas verticais", "Símbolos em cada pavimento e esquema vertical desenhados.")

        cota = pavimentos.elevacao(pavimento) if pavimento is not None else base["cota"]
        # não herda a trava nem a rotação de uma inserção de pontos em sequência
        ComponentInsertionMode._trava_da_sequencia = None
        ComponentInsertionMode._rotacao_da_sequencia = None
        ComponentInsertionMode(obj, ao_fixar=desenhar, cota=cota,
                               referencias=alinhamento.posicoes_dos_simbolos(doc, exceto=obj)).start()

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "prumadas.svg",
            "Prumadas verticais",
            "Projeta as prumadas de energia, dados e telefonia, interfone e iluminação de emergência pelo shaft: "
            "eletrodutos de cada trecho pela ocupação, caixas de passagem, símbolos em cada pavimento, esquema "
            "vertical e 3D. Com uma prumada selecionada, edita",
        )


TITULO_SUBIDA = "Subida vertical"


def _ponto_selecionado():
    """(x, y) do vértice selecionado (a ponta de um eletroduto ou de uma eletrocalha), ou None."""
    for selecao in Gui.Selection.getSelectionEx():
        for sub in getattr(selecao, "SubObjects", ()):
            if getattr(sub, "ShapeType", "") == "Vertex":
                return sub.Point.x, sub.Point.y
    return None


def _resumo_da_subida(obj):
    return "\n".join(f"  {linha}" for linha in obj.Resumo)


class SubidaVertical:
    """Subida de eletroduto, eletrocalha ou busway de um pavimento a outro (ou edita a selecionada)."""

    def Activated(self):
        doc = documento_ou_aviso()
        if not doc:
            return
        lista = subidas.pavimentos_do_projeto(doc)
        if not lista:
            avisar(TITULO_SUBIDA, "Crie antes os pavimentos do edifício (Projeto ▾ > Novo projeto, Pavimento ou os "
                                  "níveis do BIM): a subida vai de um pavimento a outro.")
            return
        selecionada = subidas.da_selecao(Gui.Selection.getSelection())
        if selecionada is not None:
            dialogo = SubidaDialog(lista, selecionada.Proxy.dados(selecionada), editando=True)
            if not dialogo.exec_():
                return
            doc.openTransaction(TITULO_SUBIDA)
            try:
                subidas.atualizar(doc, selecionada, dialogo.get_dados())
                doc.commitTransaction()
            except Exception:
                doc.abortTransaction()
                raise
            concluido(TITULO_SUBIDA, f"Subida atualizada:\n{_resumo_da_subida(selecionada)}")
            return
        ponto = _ponto_selecionado()
        ativo = pavimentos.ativo(doc)
        dialogo = SubidaDialog(lista, ativo=ativo.Label if ativo is not None else None)
        if not dialogo.exec_():
            return
        doc.openTransaction(TITULO_SUBIDA)
        try:
            obj = subidas.criar(doc, dialogo.get_dados(), ponto)
            if ponto is not None:
                subidas.desenhar_2d(doc, obj)
            doc.commitTransaction()
        except Exception:
            doc.abortTransaction()
            raise
        if ponto is not None:
            concluido(TITULO_SUBIDA, f"Subida criada na ponta selecionada:\n{_resumo_da_subida(obj)}")
            return
        concluido(TITULO_SUBIDA, "Clique na planta no ponto da subida (R gira).")

        def desenhar():
            with transacao(doc, TITULO_SUBIDA):
                subidas.desenhar_2d(doc, obj)
            concluido(TITULO_SUBIDA, f"Subida criada:\n{_resumo_da_subida(obj)}")

        ComponentInsertionMode._trava_da_sequencia = None
        ComponentInsertionMode._rotacao_da_sequencia = None
        ComponentInsertionMode(obj, ao_fixar=desenhar, cota=obj.Placement.Base.z,
                               referencias=alinhamento.posicoes_dos_simbolos(doc, exceto=obj)).start()

    def IsActive(self):
        return True

    def GetResources(self):
        return recursos(
            "subida_vertical.svg",
            TITULO_SUBIDA,
            "Subida de eletroduto, eletrocalha ou busway de um pavimento a outro: escolha o tipo, o pavimento de "
            "origem e o de destino e as alturas; depois clique na planta (ou selecione antes a ponta de um "
            "eletroduto). Desenha o símbolo em cada pavimento, o 3D com as barreiras corta-fogo e entra nos "
            "quantitativos. Com uma subida selecionada, edita",
        )


Gui.addCommand("ProjetoPrumadas", padronizar(ProjetoPrumadas(), transacao=False))
Gui.addCommand("SubidaVertical", padronizar(SubidaVertical(), transacao=False))
