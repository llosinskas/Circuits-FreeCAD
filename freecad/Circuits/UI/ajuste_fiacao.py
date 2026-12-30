"""Ajustar com o mouse a fiação dos eletrodutos: um clique pega, o outro solta, até o ESC."""
import FreeCADGui as Gui

from freecad.Circuits.services import fiacao_planta, roteamento
from freecad.Circuits.services.transacao import transacao
from freecad.Circuits.UI.dialogs.ComponentInserter import ComponentInsertionMode

TITULO = "Ajustar fiação"
AJUDA_PEGAR = "Clique na fiação que quer mudar de lugar | ESC termina"
AJUDA_SOLTAR = "Clique no lugar novo | R gira | V volta ao automático | L alinhar | S snap | ESC deixa onde estava"


class ModoAjusteFiacao(ComponentInsertionMode):
    """Enquanto está ativo, ``obj`` é a fiação que segue o cursor, ou None à espera do próximo clique."""

    OUTRAS_TECLAS = ("V",)

    def __init__(self, doc, obj=None):
        super().__init__(None, alvos_snap={})
        self.doc, self._primeiro, self._antes, self.ajustados = doc, obj, None, 0

    def start(self):
        super().start()
        if self._primeiro is not None:
            self.pegar(self._primeiro)
        else:
            self._avisar(AJUDA_PEGAR)

    # --- pegar e soltar (fora do evento do Coin) ------------------------------------------------
    def pegar(self, obj):
        info = fiacao_planta.dados(obj)
        self._antes = (obj.Placement, obj.Shape.copy() if "texto" not in info else None)
        self.cota, self.trava = obj.Placement.Base.z, None
        self._ultimo_snap = self._ultimo_tipo_snap = None
        self.referencias = [(o.Placement.Base.x, o.Placement.Base.y) for o in self.doc.Objects
                            if o is not obj and fiacao_planta.eh_ajustavel(o)
                            and abs(o.Placement.Base.z - self.cota) < 1.0]
        # só o eletroduto dela: solta em cima dele, a fiação perde a chamada
        self.alvos_snap = {"segmentos": [(tuple(info["de"]), tuple(info["ate"]))]} if "de" in info else {}
        fiacao_planta.na_mao(obj)
        self.obj = obj
        Gui.Selection.clearSelection()
        self._avisar(AJUDA_SOLTAR)

    def _devolver(self):
        """Põe a fiação como estava; o que o cursor fez não entra no Desfazer."""
        obj, self.obj = self.obj, None
        try:
            lugar, forma = self._antes
            if forma is not None:
                obj.Shape = forma
            obj.Placement = lugar
            obj.purgeTouched()
        except Exception:
            return None  # apagada pelo usuário
        return obj

    def _fixar(self):
        if self.obj is None:
            return
        base, angulo = self.obj.Placement.Base, fiacao_planta.angulo_na_planta(self.obj)
        obj = self._devolver()
        if obj is not None:
            with transacao(self.doc, TITULO):
                fiacao_planta.por_no_lugar(obj, base.x, base.y, angulo)
            self.ajustados += 1
        self._avisar(AJUDA_PEGAR)

    def _automatico(self):
        obj = self._devolver()
        if obj is not None:
            with transacao(self.doc, TITULO):
                fiacao_planta.soltar(obj)
                roteamento.identificar_fios(self.doc)
        self._avisar(AJUDA_PEGAR)

    def _escolher(self, x, y):
        ponto = self.view.getPoint(x, y)
        obj = fiacao_planta.no_ponto(self.doc, ponto.x, ponto.y, self._tolerancia(x, y))
        Gui.Selection.clearSelection()
        if obj is None:
            self._avisar("Nenhuma fiação aqui. " + AJUDA_PEGAR)
            return
        self.pegar(obj)

    # --- eventos -----------------------------------------------------------------------------------
    def on_mouse(self, info):
        if not self.is_active or info["State"] != "DOWN" or info["Button"] != "BUTTON1":
            return
        if self.obj is not None:
            self._depois(self._fixar)
        else:
            x, y = info["Position"]
            self._depois(lambda: self._escolher(x, y))

    def tratar_tecla(self, tecla, shift=False):
        if not self.is_active:
            return
        if tecla == "ESCAPE":
            if self.obj is None:
                self.is_active = False
                self._depois(self.cancelar)
            else:
                self._depois(self._largar)
        elif self.obj is None:
            return
        elif tecla == "V":
            self._depois(self._automatico)
        elif tecla == "R":  # o texto se lê na horizontal ou de baixo para cima
            self.girar(-90.0 if fiacao_planta.angulo_na_planta(self.obj) > 45.0 else 90.0)
        elif tecla != "O":
            super().tratar_tecla(tecla, shift)

    def _largar(self):
        self._devolver()
        self._avisar(AJUDA_PEGAR)

    def cancelar(self):
        """Encerra; a fiação que estava no cursor volta para onde estava."""
        if self.obj is not None:
            self._devolver()
        self.stop()
        if self.ajustados:
            texto = (f"{TITULO}: {self.ajustados} fiação(ões) no lugar novo. "
                     "Nas folhas já montadas, use Atualizar folhas.")
            self._avisar(texto)
