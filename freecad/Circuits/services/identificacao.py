"""Circuito e comando dos pontos da planta, e a anotação que os mostra no desenho."""
import Draft
import FreeCAD as App

from freecad.Circuits.core import circuitos as calculo
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core import identificacao, simbolos
from freecad.Circuits.core.simbologia import tamanho_efetivo
from freecad.Circuits.objects.ponto import DICA_DR
from freecad.Circuits.objects.switch import centro_do_simbolo, lado_do_ambiente, secoes_do
from freecad.Circuits.services import parametros, pavimentos, planilhas
from freecad.Circuits.services.alinhamento import listar_simbolos

NOME_GRUPO = "Identificacao_pontos"
TAMANHO_PADRAO = 200.0  # mm, quando o símbolo não informa o próprio tamanho


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def _categoria(obj):
    return simbolos.CATALOGO[obj.Simbolo]["categoria"] if _tipo(obj) == "Ponto" else ""


def eh_interruptor(obj):
    """Interruptor, botão de campainha ou fotocélula: o que comanda outros pontos por uma letra."""
    return _tipo(obj) == "Switch" or _categoria(obj) == simbolos.COMANDO


def eh_ponto_de_luz(obj):
    """Ponto comandado por interruptor ou botão: iluminação, ventilador e campainha."""
    if _tipo(obj) == "Lighting":
        return True
    if _tipo(obj) == "Ponto" and _categoria(obj) != simbolos.COMANDO:
        return simbolos.CATALOGO[obj.Simbolo]["tipo_circuito"] == simbolos.ILUM
    return False


def tipo_de_comando(obj):
    """Tipo do comando para a identificação dos cabos: Tipo do interruptor, ou a legenda do botão/fotocélula."""
    if _tipo(obj) == "Switch":
        return str(getattr(obj, "Tipo", ""))
    return simbolos.CATALOGO[obj.Simbolo]["legenda"] if _tipo(obj) == "Ponto" else ""


def tem_circuito(obj):
    return hasattr(obj, "Circuito")


def circuitos_existentes(doc):
    """Números de circuito já usados na planta, em ordem."""
    return identificacao.ordenar_circuitos(str(obj.Circuito) for obj in listar_simbolos(doc) if tem_circuito(obj))


def _gravar_circuito(obj, circuito):
    """Grava o circuito respeitando o tipo da propriedade. Devolve True se gravou."""
    if isinstance(obj.Circuito, int):  # tomada em Sketch guarda o circuito como número inteiro
        if not str(circuito).isdigit():
            return False
        obj.Circuito = int(circuito)
    else:
        obj.Circuito = str(circuito)
    return True


def _recebe_dr(obj):
    """Pontos com carga: os quadros, comandos e interruptores não escolhem o DR do circuito."""
    if not tem_circuito(obj) or _tipo(obj) == "Switch":
        return False
    return _categoria(obj) not in simbolos.SEM_CARGA


def _escolha_do_dr(obj):
    return str(getattr(obj, "DR", "") or calculo.DR_AUTO)


def _gravar_escolha_do_dr(obj, escolha):
    if not hasattr(obj, "DR"):  # pontos antigos
        if escolha == calculo.DR_AUTO:
            return
        obj.addProperty("App::PropertyEnumeration", "DR", "Elétrica", DICA_DR)
        obj.DR = list(calculo.OPCOES_DR)
    if str(obj.DR) != escolha:
        obj.DR = escolha


def _mesmo_circuito(doc, obj):
    """Pontos com carga do mesmo circuito e quadro do objeto, com ele."""
    chave = (str(obj.Circuito).strip(), str(getattr(obj, "Quadro", "")).strip())
    return [o for o in listar_simbolos(doc) if _recebe_dr(o)
            and (str(o.Circuito).strip(), str(getattr(o, "Quadro", "")).strip()) == chave]


def _acompanhar_dr(doc, movidos, dr):
    """Grava a escolha do DR em todos os pontos dos circuitos dos objetos.

    Sem escolha nova (``dr`` None), os pontos que mudaram de circuito seguem a do circuito
    em que entraram, e não a do antigo.
    """
    nomes, feitos = {o.Name for o in movidos}, set()
    for obj in movidos:
        if obj.Name in feitos or not _recebe_dr(obj):
            continue
        membros = _mesmo_circuito(doc, obj)
        feitos |= {o.Name for o in membros}
        escolha = dr or calculo.escolha_do_dr(_escolha_do_dr(o) for o in membros if o.Name not in nomes)[0]
        for membro in membros:
            _gravar_escolha_do_dr(membro, escolha)
        if dr in (calculo.DR_COM, calculo.DR_SEM):
            _dr_na_planilha(doc, obj, dr == calculo.DR_COM)


def _dr_na_planilha(doc, obj, com_dr):
    """Leva a escolha à linha do circuito, se ele já foi montado (os diagramas leem a planilha)."""
    quadros, referencia = planilhas.listar_quadros(doc), str(getattr(obj, "Quadro", "")).strip()
    if referencia:
        quadros = [q for q in quadros if referencia in (q.Label, q.Name)]
    if len(quadros) == 1:  # sem quadro definido e com mais de um no projeto, só o Montar circuitos sabe
        sensibilidade = f"{parametros.ler(doc)['sensibilidade_dr']:g}mA" if com_dr else ""
        planilhas.gravar_dr(quadros[0], str(obj.Circuito).strip(), com_dr, sensibilidade)


def definir_circuito(doc, objetos, circuito, quadro=None, dr=None):
    """Grava o circuito (e o quadro, quando o ponto tem essa propriedade) nos objetos.

    Args:
        quadro: None deixa o quadro como está; '' vale para qualquer quadro.
        dr: opção de ``core.circuitos.OPCOES_DR`` para o circuito inteiro; None não altera (e o
            ponto que muda de circuito segue a escolha do novo).
    Returns:
        Quantidade de objetos alterados.
    """
    circuito = str(circuito).strip()
    alterados = 0
    movidos = []
    doc.openTransaction("Definir circuito")
    try:
        for obj in objetos:
            if not tem_circuito(obj):
                continue
            antes = (str(obj.Circuito), getattr(obj, "Quadro", ""))
            if not _gravar_circuito(obj, circuito):
                continue
            if quadro is not None and hasattr(obj, "Quadro"):
                obj.Quadro = quadro
            alterados += 1
            if dr or antes != (str(obj.Circuito), getattr(obj, "Quadro", "")):
                movidos.append(obj)
        _acompanhar_dr(doc, movidos, dr)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    atualizar_anotacao(doc)
    return alterados


def ligar_interruptor(doc, objetos):
    """Liga interruptores a pontos de luz: todos recebem a mesma letra de comando.

    No interruptor de mais de uma seção, cada seção guarda a letra dela (``a,b``;
    ``core.identificacao.ligar_secoes``): repita com cada grupo de luzes. Os interruptores também recebem o circuito do primeiro ponto de luz.

    Returns:
        A letra de comando usada.
    Raises:
        ValueError: se a seleção não tiver pelo menos um interruptor e um ponto de luz, ou se não houver seção livre.
    """
    interruptores = [obj for obj in objetos if eh_interruptor(obj)]
    luzes = [obj for obj in objetos if eh_ponto_de_luz(obj)]
    if not interruptores or not luzes:
        raise ValueError(
            "Selecione pelo menos um interruptor (ou botão de campainha, ou fotocélula) e um ponto de luz, "
            "ventilador ou campainha."
        )

    nomes = {obj.Name for obj in interruptores + luzes}
    fora = [
        obj.Comando for obj in listar_simbolos(doc)
        if obj.Name not in nomes and hasattr(obj, "Comando") and (eh_interruptor(obj) or eh_ponto_de_luz(obj))
    ]
    comando, dos_interruptores = identificacao.ligar_secoes(
        [(obj.Comando, secoes_do(obj)) for obj in interruptores], [obj.Comando for obj in luzes], fora)

    doc.openTransaction("Ligar interruptor")
    try:
        for obj in luzes:
            obj.Comando = comando
        for obj, letras in zip(interruptores, dos_interruptores):
            obj.Comando = letras
            obj.Circuito = str(luzes[0].Circuito)
        doc.commitTransaction()
    except Exception:
        doc.abortTransaction()
        raise
    atualizar_anotacao(doc)
    return comando


def _potencia(obj):
    if _tipo(obj) == "Ponto":
        return float(obj.Potencia)
    if _tipo(obj) in ("Outlet", "Lighting"):
        return calculo.potencia_va(obj.Potencia) * max(1, int(getattr(obj, "QtdPontos", 1)))
    return None


def _tamanho(obj):
    """Tamanho do símbolo na planta, com a escala, para posicionar e dimensionar o texto."""
    for nome in ("Tamanho", "RaioSimbolo"):
        valor = getattr(obj, nome, None)
        if valor is not None:
            valor = valor.Value if hasattr(valor, "Value") else float(valor)
            diametro = valor * (1.0 if nome == "Tamanho" else 2.0)
            return tamanho_efetivo(diametro, getattr(obj, "Escala", 1.0))
    return tamanho_efetivo(TAMANHO_PADRAO, getattr(obj, "Escala", 1.0))


def eh_quadro(obj):
    return _tipo(obj) == "Ponto" and simbolos.CATALOGO[obj.Simbolo]["categoria"] == simbolos.QUADRO


def quadro_selecionado(objetos):
    """Primeiro símbolo de quadro (não de medição) entre os objetos, ou None."""
    for obj in objetos:
        if eh_quadro(obj) and "medidores" not in simbolos.CATALOGO[obj.Simbolo]:
            return obj
    return None


def vincular_planilha(doc, simbolo, planilha, identificacao_quadro):
    """Liga o símbolo de quadro da planta à planilha criada para ele.

    A planilha do quadro e a de circuitos vão para a pasta do símbolo
    (ex.: Térreo > Quadros e medição).
    """
    simbolo.Descricao = identificacao_quadro
    simbolo.Label = identificacao_quadro
    simbolo.Planilha = planilha.Name
    pavimentos.guardar_junto(simbolo, planilha)
    circuitos = planilhas.planilha_de_circuitos(planilha, criar=False)
    if circuitos is not None:
        pavimentos.guardar_junto(simbolo, circuitos)
    atualizar_anotacao(doc)


def texto_do_objeto(obj):
    """Texto de identificação do símbolo: circuito, comando e potência; nos quadros, a sigla."""
    if eh_quadro(obj):
        return identificacao.texto_quadro(obj.Descricao, getattr(obj, "Medidores", None), getattr(obj, "Circuito", ""))
    comando = getattr(obj, "Comando", "") if (eh_interruptor(obj) or eh_ponto_de_luz(obj)) else ""
    circuito = getattr(obj, "Circuito", "")
    return identificacao.texto_ponto(circuito, comando, _potencia(obj))


def _textos_de_identificacao(doc):
    return [obj for obj in doc.Objects if hasattr(obj, "identificacao_de")]


def existe_anotacao(doc):
    """Se a identificação já foi gerada: textos marcados ou o grupo antigo na raiz."""
    return doc.getObject(NOME_GRUPO) is not None or bool(_textos_de_identificacao(doc))


def _remover_anotacao(doc):
    removeu = False
    for texto in _textos_de_identificacao(doc):
        doc.removeObject(texto.Name)
        removeu = True
    anterior = doc.getObject(NOME_GRUPO)
    if anterior is not None:
        anterior.removeObjectsFromDocument()
        doc.removeObject(NOME_GRUPO)
        removeu = True
    return removeu


def mapa_de_secoes(doc):
    """Seção do cabo de cada circuito das planilhas: {(quadro, número): mm²}.

    A chave ('', número) vale para pontos sem quadro definido e fica com o
    primeiro quadro que tiver esse número.
    """
    mapa = {}
    for quadro in planilhas.listar_quadros(doc):
        try:
            circuitos = planilhas.ler_circuitos_completos(quadro)
        except Exception:
            continue
        for circuito in circuitos:
            secao = regras_quadro.numero(circuito.get("Cabo"))
            if secao > 0:
                mapa[(quadro.Label, circuito["N_circuito"])] = secao
                mapa.setdefault(("", circuito["N_circuito"]), secao)
    return mapa


def _secao_minima(obj):
    if eh_interruptor(obj) or eh_ponto_de_luz(obj):
        return calculo.SECAO_MINIMA[simbolos.ILUM]
    return calculo.SECAO_MINIMA[simbolos.TUG]


def texto_dos_cabos(obj, secoes):
    """Identificação dos cabos que chegam ao símbolo (``core.identificacao.texto_cabos``), ou ''.

    Só para pontos e interruptores com circuito. A seção vem da planilha de
    circuitos do quadro; sem ela, 1,5 mm² para iluminação e interruptores e
    2,5 mm² para o resto.
    """
    circuito = str(getattr(obj, "Circuito", "")).strip()
    if not circuito or eh_quadro(obj):
        return ""
    quadro = str(getattr(obj, "Quadro", "")).strip()
    secao = secoes.get((quadro, circuito)) or secoes.get(("", circuito)) or _secao_minima(obj)
    if eh_interruptor(obj):
        condutores = identificacao.condutores_no_ponto("interruptor", tipo_interruptor=tipo_de_comando(obj),
                                                      secoes=secoes_do(obj))
    else:
        tensao = str(getattr(obj, "Tensao", ""))
        ligacao = getattr(obj, "Ligacao", "F+F" if tensao == "Bifásica" else "F+N")
        if getattr(obj, "tipo", "") == "tomada":
            ligacao = {2: "F+F", 3: "3F"}.get(int(getattr(obj, "Fase", 1)), "F+N")
        comando = getattr(obj, "Comando", "") if eh_ponto_de_luz(obj) else ""
        condutores = identificacao.condutores_no_ponto("ponto", ligacao, comando)
    return identificacao.texto_cabos(secao, condutores)


def anotar(doc):
    """Recria os textos de identificação ao lado de cada símbolo da planta.

    Cada texto tem duas linhas: circuito, comando e potência; e, embaixo, a
    seção e os condutores dos cabos que chegam à caixa. Os textos ficam na
    pasta Circuitos do pavimento do símbolo, marcados pela propriedade
    ``identificacao_de``; os de símbolos fora de um pavimento, no grupo
    ``Identificacao_pontos``.

    Returns:
        Quantidade de símbolos anotados.
    """
    _remover_anotacao(doc)
    secoes = mapa_de_secoes(doc)
    alvos = []
    for obj in listar_simbolos(doc):
        linhas = [texto for texto in (texto_do_objeto(obj), texto_dos_cabos(obj, secoes)) if texto]
        if linhas:
            alvos.append((obj, linhas))
    if not alvos:
        doc.recompute()
        return 0

    sem_pavimento = None
    for obj, linhas in alvos:
        tamanho = _tamanho(obj)
        base = centro_do_simbolo(obj)
        # Embaixo e à direita do símbolo, fora do desenho do símbolo, na cota do símbolo.
        posicao = App.Vector(base.x + tamanho * 0.2, base.y - tamanho * 1.1, base.z)
        if lado_do_ambiente(obj) > 0:  # parede logo embaixo: o texto fica ao lado do símbolo
            posicao = App.Vector(base.x + tamanho * 0.7, base.y - tamanho * 0.05, base.z)
        elif lado_do_ambiente(obj) < 0:  # a sigla do tipo fica logo embaixo do círculo
            posicao = App.Vector(base.x + tamanho * 0.45, base.y - tamanho * 1.1, base.z)
        anotacao = Draft.make_text(linhas, placement=App.Placement(posicao, App.Rotation()), height=tamanho * 0.45)
        anotacao.addProperty("App::PropertyString", "identificacao_de", "Identificação", "Símbolo identificado por este texto")
        anotacao.identificacao_de = obj.Name
        grupo = pavimentos.pasta_do_pavimento(doc, obj, "circuitos")
        if grupo is None:
            if sem_pavimento is None:
                sem_pavimento = doc.addObject("App::DocumentObjectGroup", NOME_GRUPO)
                sem_pavimento.Label = "Identificação dos pontos"
            grupo = sem_pavimento
        grupo.addObject(anotacao)
    doc.recompute()
    return len(alvos)


def atualizar_anotacao(doc):
    """Refaz a anotação, a fiação dos eletrodutos e as linhas de conferência dos circuitos, cada uma só
    se já existe no documento."""
    from freecad.Circuits.services import conferencia, roteamento  # aqui, porque eles usam este módulo

    if existe_anotacao(doc):
        anotar(doc)
    else:
        doc.recompute()
    roteamento.atualizar_fios(doc)
    conferencia.atualizar(doc)
