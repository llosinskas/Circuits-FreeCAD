"""Circuito e comando dos pontos da planta, e a anotação que os mostra no desenho."""
import Draft
import FreeCAD as App

from freecad.Circuits.core import circuitos as calculo
from freecad.Circuits.core import identificacao, simbolos
from freecad.Circuits.core.caixa_combinada import caixa_de, tomadas_da_caixa
from freecad.Circuits.core.simbologia import tamanho_efetivo
from freecad.Circuits.objects.ponto import DICA_DR
from freecad.Circuits.objects.switch import centro_do_simbolo, lado_do_ambiente, secoes_do, textos_do_sinal
from freecad.Circuits.services import parametros, pavimentos, planilhas
from freecad.Circuits.services.alinhamento import listar_simbolos
from freecad.Circuits.services.redesenho import sem_selecionar
from freecad.Circuits.services.transacao import transacao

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
    """Ponto comandado por interruptor ou botão: iluminação, ventilador, exaustor e campainha."""
    if _tipo(obj) == "Lighting":
        return True
    if _tipo(obj) == "Ponto" and _categoria(obj) != simbolos.COMANDO:
        return simbolos.CATALOGO[obj.Simbolo]["tipo_circuito"] == simbolos.ILUM
    return False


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


def _compartilha(obj):
    """O que pode comandar a mesma luz que outro: paralelo, intermediário, botão de campainha e fotocélula."""
    return _tipo(obj) != "Switch" or getattr(obj, "Tipo", "Simples") != "Simples"


def _itens(doc):
    """(símbolos com comando, os mesmos em itens de ``core.identificacao.renumerar``)."""
    objetos = [o for o in listar_simbolos(doc) if hasattr(o, "Comando") and (eh_interruptor(o) or eh_ponto_de_luz(o))]
    itens = []
    for obj in objetos:
        pavimento = pavimentos.pavimento_do_objeto(doc, obj)
        ponto = obj.Placement.Base
        itens.append({
            "id": obj.Name, "letras": identificacao.letras_do_comando(obj.Comando),
            "secoes": secoes_do(obj) if eh_interruptor(obj) else 0, "circuito": str(obj.Circuito).strip(),
            "pavimento": pavimento.Name if pavimento is not None else "",
            "cota": pavimentos.elevacao(pavimento) if pavimento is not None else 0.0,
            "x": ponto.x, "y": ponto.y, "compartilha": eh_interruptor(obj) and _compartilha(obj)})
    return objetos, itens


def _gravar_letras(objetos, novas):
    """Grava {nome: letras}. Devolve quantos símbolos mudaram."""
    mudaram = 0
    for obj in objetos:
        letras = ",".join(novas.get(obj.Name, identificacao.letras_do_comando(obj.Comando)))
        if letras != obj.Comando:
            obj.Comando = letras
            mudaram += 1
    return mudaram


def renumerar_teclas(doc):
    """Dá letras em sequência, sem repetir, às teclas de todos os interruptores e às luzes delas.

    Returns:
        {'mudaram': símbolos com letra nova, 'teclas': total, 'sem_luz': [(rótulo do interruptor, letra)],
        'sem_interruptor': [rótulo da luz]}.
    """
    objetos, itens = _itens(doc)
    novas = identificacao.renumerar(itens)
    with transacao(doc, "Renumerar teclas"):
        mudaram = _gravar_letras(objetos, novas)
        if mudaram:
            atualizar_anotacao(doc)
            doc.recompute()
    teclas = [(o, letra) for o in objetos if eh_interruptor(o) for letra in novas[o.Name]]
    luzes = [(o, letra) for o in objetos if not eh_interruptor(o) for letra in novas[o.Name]]
    das_teclas, das_luzes = {letra for _, letra in teclas}, {letra for _, letra in luzes}
    return {"mudaram": mudaram, "teclas": len(das_teclas),
            "sem_luz": [(o.Label, letra) for o, letra in teclas if letra not in das_luzes],
            "sem_interruptor": [o.Label for o, letra in luzes if letra not in das_teclas]}


def dar_letras(doc, interruptor):
    """Letras livres para todas as teclas de um interruptor que acabou de ser criado."""
    usadas = [o.Comando for o in listar_simbolos(doc) if o.Name != interruptor.Name and hasattr(o, "Comando")]
    letras = []
    for _ in range(secoes_do(interruptor)):
        letras.append(identificacao.proximo_comando(usadas + letras))
    interruptor.Comando = ",".join(letras)


def teclas_para_o_circuito(doc, objetos):
    """Teclas a oferecer no Definir circuito, com um interruptor e luzes na seleção.

    Returns:
        Os dados de ``teclas_do_interruptor``, com ``sugerida`` None quando é melhor não mexer (as luzes já
        estão ligadas); None sem interruptor, sem luz ou com vários interruptores que não são paralelos.
    """
    interruptores = [o for o in objetos if eh_interruptor(o)]
    luzes = [o for o in objetos if eh_ponto_de_luz(o)]
    if not interruptores or not luzes or (len(interruptores) > 1 and not all(map(_compartilha, interruptores))):
        return None
    dados = teclas_do_interruptor(doc, interruptores + luzes) or {
        "interruptor": interruptores[0].Label, "luzes": len(luzes), "teclas": ["Ligar aos pontos de luz selecionados"],
        "sugerida": 0, "trocar": False}
    outros, _ = _fora_da_selecao(doc, interruptores + luzes)
    proprias = {l for o in interruptores for l in identificacao.letras_do_comando(o.Comando)}
    de_fora = [l for o in outros for l in identificacao.letras_do_comando(o.Comando)]
    simples = [l for o in outros if not _compartilha(o) for l in identificacao.letras_do_comando(o.Comando)]
    # a letra repetida em interruptores simples não liga ninguém: é a de quando eles foram inseridos
    de_outros = {l for l in de_fora if simples.count(l) < 2} - proprias
    das_luzes = [identificacao.letras_do_comando(o.Comando) for o in luzes]
    ligadas = {letra for letras in das_luzes for letra in letras if letra in proprias}
    if all(ligadas.intersection(l) for l in das_luzes) or len(ligadas) > 1 or any(
            letra in de_outros for letras in das_luzes for letra in letras):
        dados["sugerida"] = None
    return dados


def definir_circuito(doc, objetos, circuito, quadro=None, dr=None, ligar=None):
    """Grava o circuito (e o quadro, quando o ponto tem essa propriedade) nos objetos.

    Args:
        quadro: None deixa o quadro como está; '' vale para qualquer quadro.
        dr: opção de ``core.circuitos.OPCOES_DR`` para o circuito inteiro; None não altera (e o
            ponto que muda de circuito segue a escolha do novo).
        ligar: {'tecla', 'trocar'} para também ligar o interruptor aos pontos de luz selecionados
            (``teclas_para_o_circuito``). Sem isso, os interruptores selecionados só ficam com letras que
            nenhum outro usa.
    Returns:
        Quantidade de objetos alterados.
    """
    circuito = str(circuito).strip()
    alterados = 0
    movidos = []
    with transacao(doc, "Definir circuito"):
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
        if ligar is not None:
            ligar_interruptor(doc, objetos, **ligar)
        if any(_tipo(o) == "Switch" for o in objetos):
            simbolos_com_comando, itens = _itens(doc)
            _gravar_letras(simbolos_com_comando, identificacao.separar_teclas(itens, {o.Name for o in objetos}))
        atualizar_anotacao(doc)  # dentro da transação: um passo só do Desfazer
    return alterados


def _interruptores_e_luzes(objetos):
    interruptores = [obj for obj in objetos if eh_interruptor(obj)]
    luzes = [obj for obj in objetos if eh_ponto_de_luz(obj)]
    if not interruptores or not luzes:
        raise ValueError(
            "Selecione pelo menos um interruptor (ou botão de campainha, ou fotocélula) e um ponto de luz, "
            "ventilador, exaustor ou campainha."
        )
    return interruptores, luzes


def _fora_da_selecao(doc, selecionados):
    """(interruptores, luzes) da planta que não estão na seleção."""
    nomes = {obj.Name for obj in selecionados}
    outros = [obj for obj in listar_simbolos(doc) if obj.Name not in nomes and hasattr(obj, "Comando")]
    return [o for o in outros if eh_interruptor(o)], [o for o in outros if eh_ponto_de_luz(o)]


def teclas_do_interruptor(doc, objetos):
    """O que cada tecla do interruptor de mais de uma seção já comanda, para o usuário escolher uma.

    Returns:
        {'interruptor', 'luzes' (quantidade selecionada), 'teclas' (um texto por tecla; as livres viram uma só),
        'sugerida', 'trocar'}; None se nenhum interruptor selecionado tem mais de uma seção.
    Raises:
        ValueError: se faltar um interruptor ou um ponto de luz na seleção.
    """
    interruptores, luzes = _interruptores_e_luzes(objetos)
    dono = next((obj for obj in interruptores if secoes_do(obj) > 1), None)
    if dono is None:
        return None
    outros, luzes_fora = _fora_da_selecao(doc, interruptores + luzes)
    letras = identificacao.letras_do_comando(dono.Comando)[:secoes_do(dono)]
    teclas, simples = [], []
    for i, letra in enumerate(letras):
        pontos = sum(letra in identificacao.letras_do_comando(o.Comando) for o in luzes_fora)
        donos = [o for o in outros if letra in identificacao.letras_do_comando(o.Comando)]
        texto = f"Tecla {i + 1} ({letra}): " + (f"{pontos} ponto{'s' if pontos > 1 else ''}" if pontos else "sem outros pontos")
        teclas.append(texto + (", junto com " + ", ".join(o.Label for o in donos) if donos else ""))
        # dois interruptores simples não comandam a mesma luz: a letra é só a de quando ele foi inserido
        if any(getattr(o, "Tipo", "Simples") == "Simples" for o in donos) and getattr(dono, "Tipo", "Simples") == "Simples":
            simples.append(i)
    if len(letras) < secoes_do(dono):
        teclas.append(f"Tecla {len(letras) + 1}: livre")
    sugerida = identificacao.tecla_sugerida(dono.Comando, secoes_do(dono), [o.Comando for o in luzes],
                                            [o.Comando for o in luzes_fora])
    trocar = sugerida is None and bool(simples)
    if sugerida is None:
        sugerida = simples[0] if simples else 0
    return {"interruptor": dono.Label, "luzes": len(luzes), "teclas": teclas, "sugerida": sugerida, "trocar": trocar}


def ligar_interruptor(doc, objetos, tecla=None, trocar=False):
    """Liga interruptores a pontos de luz: todos recebem a mesma letra de comando.

    No interruptor de mais de uma seção, cada seção guarda a letra dela (``a,b``;
    ``core.identificacao.ligar_secoes``): repita com cada grupo de luzes. Os interruptores também
    recebem o circuito do primeiro ponto de luz.

    Args:
        tecla: a escolhida entre as de ``teclas_do_interruptor`` (a partir de 0); None escolhe sozinho.
        trocar: a tecla passa a comandar só essas luzes; as que ela comandava ficam sem comando, a não ser
            que outro interruptor também as comande.

    Returns:
        A letra de comando usada.
    Raises:
        ValueError: se a seleção não tiver pelo menos um interruptor e um ponto de luz, ou se não houver seção livre.
    """
    interruptores, luzes = _interruptores_e_luzes(objetos)
    outros, luzes_fora = _fora_da_selecao(doc, interruptores + luzes)
    fora = [obj.Comando for obj in outros + luzes_fora]
    atuais, das_luzes = [(obj.Comando, secoes_do(obj)) for obj in interruptores], [obj.Comando for obj in luzes]
    soltar = False
    if tecla is None or all(secoes <= 1 for _, secoes in atuais):
        # a letra que só os interruptores selecionados comandam fica, e as luzes se juntam às que ela já tem
        so_deles = {l for c, _ in atuais for l in identificacao.letras_do_comando(c)} - {
            l for o in outros for l in identificacao.letras_do_comando(o.Comando)}
        if all(secoes <= 1 for _, secoes in atuais):
            fora = [c for c in fora if not so_deles.intersection(identificacao.letras_do_comando(c))]
        comando, dos_interruptores = identificacao.ligar_secoes(atuais, das_luzes, fora)
    else:
        comando, dos_interruptores, soltar = identificacao.ligar_tecla(
            atuais, tecla, das_luzes, fora, [obj.Comando for obj in outros], trocar)

    with transacao(doc, "Ligar interruptor"):
        for obj in luzes_fora if soltar else []:
            if comando in identificacao.letras_do_comando(obj.Comando):
                obj.Comando = ""
        for obj in luzes:
            obj.Comando = comando
        for obj, letras in zip(interruptores, dos_interruptores):
            obj.Comando = letras
            obj.Circuito = str(luzes[0].Circuito)
        atualizar_anotacao(doc)  # dentro da transação: um passo só do Desfazer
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


def _identificacao_no_simbolo(obj):
    """Luminárias: a potência, o circuito e o comando estão dentro do círculo (``core.simbolos.geometria_luz``)."""
    return _tipo(obj) == "Ponto" and obj.Simbolo in simbolos.LUZES


def _parede_a_direita(obj):
    return obj.Placement.Rotation.multVec(App.Vector(1, 0, 0)).x < -0.5


def ao_lado_da_caixa(obj, tamanho):
    """(lugar, alinhamento) do texto da caixa combinada: fora do desenho das peças e da parede."""
    caixas = [o.Shape.BoundBox for o in [obj] + tomadas_da_caixa(obj)]
    if lado_do_ambiente(obj) > 0:  # parede embaixo: à direita das peças
        return App.Vector(max(c.XMax for c in caixas) + tamanho * 0.2, max(c.YMax for c in caixas) - tamanho * 0.45,
                          obj.Placement.Base.z), "Left"
    y = min(c.YMin for c in caixas) - tamanho * 0.6
    if _parede_a_direita(obj):
        return App.Vector(max(c.XMax for c in caixas) - tamanho * 0.2, y, obj.Placement.Base.z), "Right"
    return App.Vector(min(c.XMin for c in caixas) + tamanho * 0.2, y, obj.Placement.Base.z), "Left"


def lugar_da_fiacao(obj, altura):
    """Início da fiação desenhada de uma peça da caixa combinada, livre das peças e do texto; None fora dela.

    A do interruptor fica mais perto; a das tomadas, depois dela.
    """
    dono = caixa_de(obj) or obj
    if not tomadas_da_caixa(dono):
        return None
    ordem, tamanho = 0 if obj.Name == dono.Name else 1, _tamanho(dono)
    caixas = [o.Shape.BoundBox for o in [dono] + tomadas_da_caixa(dono)]
    x = min(c.XMin for c in caixas) - (altura if _parede_a_direita(dono) else 0)
    if lado_do_ambiente(dono) > 0:  # parede embaixo: em cima das peças
        y = max(c.YMax for c in caixas) + (0.7 + ordem) * tamanho
    else:  # embaixo das duas linhas do texto
        y = min(c.YMin for c in caixas) - (1.8 + ordem) * tamanho
    return App.Vector(x, y - 0.95 * altura, dono.Placement.Base.z)  # as marcas são desenhadas acima do início


def por_fundo_nos_antigos(doc):
    """Marca para redesenhar os símbolos de projetos antigos, sem o fundo branco que encobre o eletroduto.

    Returns:
        Quantidade de símbolos marcados.
    """
    antigos = [obj for obj in listar_simbolos(doc)
               if getattr(getattr(obj, "Proxy", None), "Type", "") in ("Ponto", "Switch") and hasattr(obj, "Shape")
               and not obj.Shape.Faces and (not hasattr(obj, "Simbolo") or simbolos.fundos(simbolos.geometria(obj.Simbolo)))]
    for obj in antigos:
        obj.touch()
    return len(antigos)


@sem_selecionar()
def anotar(doc):
    """Recria os textos de identificação ao lado de cada símbolo da planta: circuito, comando e potência.

    As luminárias não levam texto: os dados estão dentro do símbolo, que é redesenhado (o de projetos
    antigos passa ao desenho novo). Os cabos ficam no eletroduto (``services.roteamento.identificar_fios``).
    Os textos ficam na pasta Circuitos do pavimento do símbolo, marcados pela propriedade
    ``identificacao_de``; os de símbolos fora de um pavimento, no grupo ``Identificacao_pontos``.

    Returns:
        Quantidade de símbolos identificados.
    """
    _remover_anotacao(doc)
    por_fundo_nos_antigos(doc)
    alvos, no_simbolo = [], 0
    for obj in listar_simbolos(doc):
        if _identificacao_no_simbolo(obj):
            obj.touch()
            no_simbolo += 1
        elif caixa_de(obj) is not None:  # no texto do interruptor da mesma caixa
            continue
        elif texto_do_objeto(obj):
            alvos.append((obj, [t for t in map(texto_do_objeto, [obj] + tomadas_da_caixa(obj)) if t]))
    if not alvos:
        doc.recompute()
        return no_simbolo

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
        alinhamento = None
        if tomadas_da_caixa(obj):
            posicao, alinhamento = ao_lado_da_caixa(obj, tamanho)
        elif textos_do_sinal(obj):
            posicao, alinhamento = textos_do_sinal(obj)[0]
        anotacao = Draft.make_text(linhas, placement=App.Placement(posicao, App.Rotation()), height=tamanho * 0.45)
        if alinhamento and anotacao.ViewObject is not None:
            anotacao.ViewObject.Justification = alinhamento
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
    return len(alvos) + no_simbolo


def identificar(doc):
    """Identifica a planta: o circuito nos símbolos e os cabos, com a seção, nos eletrodutos.

    Returns:
        (símbolos identificados, trechos de eletroduto ou eletrocalha com os cabos).
    """
    from freecad.Circuits.services import roteamento  # aqui, porque ele usa este módulo

    return anotar(doc), roteamento.identificar_fios(doc)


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
