"""Ambiente nas paredes, como o Room do Revit: painel lateral e o clique na planta.

Ao passar o mouse, o contorno da região fechada pelas paredes sob o cursor aparece em
verde; o clique cria o ambiente (ou atualiza o que já estava nela) com o nome do painel.
O botão *Todos os ambientes fechados* cria todos de uma vez. ESC ou *Fechar* encerram.

As regiões são calculadas uma vez, no começo (``services.ambientes_paredes.regioes``);
no movimento do mouse só se procura a região sob o cursor e se trocam as coordenadas
do contorno. Como na inserção de símbolos (``ComponentInserter``), nada que mexa no
documento ou tire callbacks roda dentro do evento do Coin: vai para ``_depois``.
"""
import FreeCAD as App
import FreeCADGui as Gui

from freecad.Circuits.core import ambientes_paredes as regras
from freecad.Circuits.qt import QtCore, QtWidgets
from freecad.Circuits.services import ambientes_paredes, pavimentos

COR_CONTORNO = (0.1, 0.65, 0.2)
LARGURA_CONTORNO = 4.0


def _depois(funcao):
    try:
        QtCore.QTimer.singleShot(0, funcao)
    except Exception:
        funcao()


class PainelAmbientes:
    """Painel de tarefa: nome do próximo ambiente, situação e o botão de criar todos."""

    def __init__(self, modo):
        self.modo = modo
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Ambiente nas paredes")
        layout = QtWidgets.QVBoxLayout(self.form)
        ajuda = QtWidgets.QLabel(
            "Passe o mouse dentro de um ambiente fechado pelas paredes: o contorno aparece em verde. "
            "Clique para criar o ambiente com o nome abaixo. ESC encerra.")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        layout.addWidget(QtWidgets.QLabel("Nome do próximo ambiente:"))
        self.nome = QtWidgets.QComboBox()
        self.nome.setEditable(True)
        self.nome.addItems(list(regras.NOMES_SUGERIDOS))
        self.nome.setToolTip("O tipo da NBR 5410 (tomadas, iluminação) sai do nome; um nome repetido ganha "
                             "um número (Dormitório 2).")
        layout.addWidget(self.nome)
        self.situacao = QtWidgets.QLabel()
        self.situacao.setWordWrap(True)
        layout.addWidget(self.situacao)
        self.todos = QtWidgets.QPushButton("Todos os ambientes fechados")
        self.todos.setToolTip("Cria um ambiente em cada região fechada ainda sem ambiente e atualiza o contorno "
                              "e a área dos que já existem (depois de mudar as paredes).")
        self.todos.clicked.connect(lambda: _depois(self.modo.criar_todos))
        layout.addWidget(self.todos)
        self.ultimo = QtWidgets.QLabel()
        self.ultimo.setWordWrap(True)
        layout.addWidget(self.ultimo)
        layout.addStretch(1)

    def nome_escolhido(self):
        return self.nome.currentText().strip()

    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Close

    def reject(self):
        _depois(self.modo.encerrar)
        return True

    def accept(self):
        return self.reject()


class ModoAmbiente:
    """Prévia da região sob o cursor e criação do ambiente no clique."""

    ativo = None  # o modo em andamento (só um por vez)

    def __init__(self, doc, pavimento, lista):
        if ModoAmbiente.ativo is not None:
            ModoAmbiente.ativo.encerrar()
        ModoAmbiente.ativo = self
        self.doc, self.pavimento, self.lista = doc, pavimento, lista
        self.view = Gui.ActiveDocument.ActiveView
        # acima das paredes do pavimento (vista de cima: o contorno não fica escondido sob elas)
        self.z = ((pavimentos.elevacao(pavimento) + pavimentos.altura(pavimento)) if pavimento is not None
                  else 3000.0) + 10.0
        self.indice = None
        self.encerrado = False
        self._montar_previa()
        self.callbacks = [
            ("SoLocation2Event", self.view.addEventCallback("SoLocation2Event", self._mover)),
            ("SoMouseButtonEvent", self.view.addEventCallback("SoMouseButtonEvent", self._clicar)),
            ("SoKeyboardEvent", self.view.addEventCallback("SoKeyboardEvent", self._tecla)),
        ]
        self.painel = PainelAmbientes(self)
        self._atualizar_situacao()
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.Control.showDialog(self.painel)

    # --- prévia ---------------------------------------------------------------------------

    def _montar_previa(self):
        self.raiz = None
        try:
            from pivy import coin
        except Exception:
            return
        self.chave = coin.SoSwitch()
        grupo = coin.SoSeparator()
        cor = coin.SoBaseColor()
        cor.rgb = COR_CONTORNO
        estilo = coin.SoDrawStyle()
        estilo.lineWidth = LARGURA_CONTORNO
        self.coordenadas = coin.SoCoordinate3()
        self.linhas = coin.SoLineSet()
        nos = [cor, estilo, self.coordenadas, self.linhas]
        try:  # por cima das paredes: o contorno coincide com a face interna delas
            profundidade = coin.SoDepthBuffer()
            profundidade.test = False
            nos.insert(0, profundidade)
        except Exception:
            pass
        for no in nos:
            grupo.addChild(no)
        self.chave.addChild(grupo)
        self.chave.whichChild = -1
        self.raiz = self.view.getSceneGraph()
        self.raiz.addChild(self.chave)

    def _mostrar(self, indice):
        if self.raiz is None or indice == self.indice:
            return
        self.indice = indice
        if indice is None:
            self.chave.whichChild = -1
            return
        regiao = self.lista[indice]
        fios = [regiao["pontos"]] + list(regiao.get("furos", ()))
        pontos, tamanhos = [], []
        for fio in fios:
            fechado = list(fio) + [fio[0]]
            pontos += [(x, y, self.z) for x, y in fechado]
            tamanhos.append(len(fechado))
        self.coordenadas.point.setValues(0, len(pontos), pontos)
        self.coordenadas.point.setNum(len(pontos))
        self.linhas.numVertices.setValues(0, len(tamanhos), tamanhos)
        self.linhas.numVertices.setNum(len(tamanhos))
        self.chave.whichChild = 0

    def _ponto(self, info):
        x, y = info["Position"]
        p = self.view.getPoint(x, y)
        return p.x, p.y

    # --- eventos (dentro do Coin: só leem e marcam) -----------------------------------------

    def _mover(self, info):
        if self.encerrado:
            return
        self._mostrar(regras.regiao_no_ponto(self.lista, self._ponto(info)))

    def _clicar(self, info):
        if self.encerrado or info.get("State") != "DOWN" or info.get("Button") != "BUTTON1":
            return
        ponto = self._ponto(info)
        _depois(lambda: self.criar_no_ponto(*ponto))

    def _tecla(self, info):
        if info.get("Key") == "ESCAPE" and info.get("State") == "DOWN":
            _depois(self.encerrar)

    # --- ações (fora do evento) --------------------------------------------------------------

    def _atualizar_situacao(self, texto=None):
        ocupadas = ambientes_paredes.com_ambiente(self.doc, self.pavimento, self.lista)
        nome = self.pavimento.Label if self.pavimento is not None else "sem pavimento"
        self.painel.situacao.setText(f"Pavimento {nome}: " + regras.resumo(self.lista, ocupadas))
        if texto:
            self.painel.ultimo.setText(texto)

    def criar_no_ponto(self, x, y):
        if self.encerrado:
            return
        indice = regras.regiao_no_ponto(self.lista, (x, y))
        if indice is None:
            self._atualizar_situacao("Fora das regiões fechadas: clique dentro de um ambiente cercado por paredes "
                                     "(feche aberturas sem porta com o Separador de ambiente).")
            return
        self.doc.openTransaction("Ambiente nas paredes")
        try:
            amb, novo = ambientes_paredes.criar(self.doc, self.lista[indice], self.pavimento,
                                                self.painel.nome_escolhido() or None)
            self.doc.commitTransaction()
        except ambientes_paredes.VariosAmbientes as erro:
            self.doc.abortTransaction()
            self._atualizar_situacao(str(erro))
            return
        except Exception as erro:
            self.doc.abortTransaction()
            App.Console.PrintError(f"Ambiente nas paredes: {erro}\n")
            self._atualizar_situacao(f"Não foi possível criar o ambiente: {erro}")
            return
        acao = "criado" if novo else "atualizado"
        texto = f"{amb.NomeAmbiente} {acao}: {amb.TipoAmbiente}, {regras.texto_area(amb.AreaAmbiente)}."
        App.Console.PrintMessage(f"Ambiente nas paredes: {texto}\n")
        self._atualizar_situacao(texto)

    def criar_todos(self):
        if self.encerrado:
            return
        self.doc.openTransaction("Todos os ambientes")
        try:
            r = ambientes_paredes.todos(self.doc, self.pavimento, self.lista)
            self.doc.commitTransaction()
        except Exception as erro:
            self.doc.abortTransaction()
            App.Console.PrintError(f"Ambiente nas paredes: {erro}\n")
            self._atualizar_situacao(f"Não foi possível criar os ambientes: {erro}")
            return
        texto = (f"{len(r['criados'])} ambiente(s) criado(s) e {len(r['atualizados'])} atualizado(s). "
                 "Renomeie no painel de propriedades (NomeAmbiente) e confira o TipoAmbiente.")
        if r["avisos"]:
            texto += "\n\n" + "\n".join(r["avisos"])
        App.Console.PrintMessage(f"Ambiente nas paredes: {texto}\n")
        self._atualizar_situacao(texto)

    def encerrar(self):
        if self.encerrado:
            return
        self.encerrado = True
        for evento, cb in self.callbacks:
            try:
                self.view.removeEventCallback(evento, cb)
            except Exception:
                pass
        if self.raiz is not None:
            try:
                self.raiz.removeChild(self.chave)
            except Exception:
                pass
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        if ModoAmbiente.ativo is self:
            ModoAmbiente.ativo = None
