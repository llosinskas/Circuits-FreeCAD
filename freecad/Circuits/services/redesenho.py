"""Refazer um desenho trocando só o que mudou.

Os desenhos que a bancada refaz sozinha (tubos 3D, rótulos, fiação, símbolos das verticais) guardam a
assinatura do que mostram. Ao refazer, o desenho com a mesma assinatura fica como está; só os outros são
apagados e criados: num projeto grande, mudar um eletroduto recriava centenas de objetos.
"""
import hashlib
import importlib
from contextlib import contextmanager

ASSINATURA = "AssinaturaDesenho"  # propriedade escondida, gravada nos projetos: não renomeie
CASAS = 2  # decimais das medidas [mm] na comparação


def _canonico(valor):
    """O valor em texto, com as medidas arredondadas: a mesma conta refeita dá a mesma assinatura."""
    if isinstance(valor, bool) or valor is None or isinstance(valor, str):
        return repr(valor)
    if isinstance(valor, (int, float)):
        return repr(round(float(valor), CASAS) + 0.0)  # + 0.0: o -0.0 vira 0.0
    if isinstance(valor, dict):
        return "{" + ",".join(f"{chave!r}:{_canonico(valor[chave])}" for chave in sorted(valor, key=str)) + "}"
    if isinstance(valor, (set, frozenset)):
        return "(" + ",".join(sorted(_canonico(v) for v in valor)) + ")"
    if isinstance(valor, (list, tuple)):
        return "[" + ",".join(_canonico(v) for v in valor) + "]"
    return repr(str(valor))


def _codigo(partes):
    return hashlib.sha1(_canonico(partes).encode("utf-8")).hexdigest()[:16]


def _estado(obj):
    """Posição e texto do objeto: se o usuário o moveu ou reescreveu, ele é refeito, como sempre foi."""
    lugar = getattr(obj, "Placement", None)
    try:
        base, giro = lugar.Base, lugar.Rotation
        posicao = [base.x, base.y, base.z, [float(q) * 100 for q in giro.Q]]
    except (AttributeError, TypeError, ValueError):
        posicao = None
    texto = getattr(obj, "Text", None)
    return _codigo([posicao, list(texto) if texto is not None else None])


def marcar(obj, *partes):
    """Guarda no objeto a assinatura do que ele mostra (depois de pronto: a posição e o texto contam)."""
    if not hasattr(obj, ASSINATURA):
        obj.addProperty("App::PropertyString", ASSINATURA, "Circuits", "O que este desenho mostra (uso da bancada)")
        try:
            obj.setEditorMode(ASSINATURA, 2)
        except Exception:
            pass
    setattr(obj, ASSINATURA, f"{_codigo(partes)} {_estado(obj)}")


def confere(obj, *partes):
    """O objeto já mostra isto e está como a bancada o deixou."""
    return obj is not None and getattr(obj, ASSINATURA, "") == f"{_codigo(partes)} {_estado(obj)}"


_quieto = 0
_adiados = 0


def recalcular(doc):
    """``doc.recompute()``, ou nada dentro de ``recalculo_unico``: ele recalcula no fim."""
    if not _adiados:
        doc.recompute()


@contextmanager
def recalculo_unico(doc):
    """Bloco de vários desenhos com um recálculo só, no fim: cada um refaz o nível do BIM inteiro."""
    global _adiados
    _adiados += 1
    try:
        yield
    finally:
        _adiados -= 1
    recalcular(doc)


@contextmanager
def sem_mostrar():
    """Bloco de uma atualização automática: o desenho aproveitado que está escondido continua escondido."""
    global _quieto
    _quieto += 1
    try:
        yield
    finally:
        _quieto -= 1


def aproveitar(obj):
    """O desenho fica. Pedido pelo usuário num botão, ele aparece, como se fosse criado de novo."""
    if not _quieto:
        try:
            if not obj.ViewObject.Visibility:
                obj.ViewObject.Visibility = True
        except AttributeError:
            pass
    return obj


class Redesenho:
    """Os desenhos de antes, para aproveitar os que continuam iguais."""

    def __init__(self, doc, antigos):
        self.doc = doc
        self.livres = {}
        for obj in antigos:
            codigo, _, estado = str(getattr(obj, ASSINATURA, "")).partition(" ")
            intacto = bool(codigo) and estado == _estado(obj)
            self.livres.setdefault(codigo if intacto else None, []).append(obj)

    def igual(self, *partes):
        """O desenho de antes que mostra a mesma coisa (cada um serve uma vez), ou None."""
        iguais = self.livres.get(_codigo(partes))
        return aproveitar(iguais.pop(0)) if iguais else None

    def apagar_o_resto(self):
        """Apaga os de antes que não foram aproveitados. Devolve quantos."""
        restos = [obj for lista in self.livres.values() for obj in lista]
        self.livres = {}
        for obj in restos:
            self.doc.removeObject(obj.Name)
        return len(restos)


@contextmanager
def sem_selecionar():
    """O Draft seleciona cada texto que cria: a seleção do usuário se perdia, e gravar o Label de um objeto
    selecionado leva de 5 a 40 ms (mais a cada objeto do projeto)."""
    try:
        gui_utils = importlib.import_module("draftutils.gui_utils")
        original = gui_utils.select
    except (ImportError, AttributeError):
        gui_utils = None
    if gui_utils is not None:
        gui_utils.select = lambda *args, **kwargs: None
    try:
        yield
    finally:
        if gui_utils is not None:
            gui_utils.select = original
