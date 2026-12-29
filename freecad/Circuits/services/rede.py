"""Rede de eletrodutos do documento: encaixe nas caixas, fiação dos circuitos e verticais."""
import FreeCAD as App

from freecad.Circuits.core import alturas as regras_alturas
from freecad.Circuits.core import quantitativos as tabelas
from freecad.Circuits.core import rede as regras
from freecad.Circuits.core import quadro as regras_quadro
from freecad.Circuits.core.circuitos import SECAO_MINIMA
from freecad.Circuits.core.caixa_combinada import caixa_de
from freecad.Circuits.core.simbolos import (ATERRAMENTO, CATALOGO, COMANDO, ILUM, LIGACOES, PASSAGEM, QUADRO, SPDA,
                                            posicao_da_caixa)
from freecad.Circuits.services import parametros, pavimentos, planilhas
from freecad.Circuits.services.alinhamento import listar_simbolos
from freecad.Circuits.services.eletrodutos import _preparar_caminho
from freecad.Circuits.services.transacao import transacao

ALTURA_ELETRODUTO_PADRAO = 2800.0  # mm, eletroduto no teto
MEDICOES = ("quadro_medicao", "medicao_agrupada")  # de onde saem os alimentadores
QUADROS_DE_ORIGEM = ("quadro_distribuicao", "quadro_comando")  # medição não é origem de circuito


def _mm(valor):
    return valor.Value if hasattr(valor, "Value") else float(valor)


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def eh_eletroduto(obj):
    """Caminho de eletroduto: ConduitPath, ou Draft Wire já marcado como eletroduto."""
    if _tipo(obj) == "ConduitPath":
        return True
    return all(hasattr(obj, nome) for nome in ("Points", "Diametro", "Altura3D"))


def listar_eletrodutos(doc):
    return [obj for obj in doc.Objects if eh_eletroduto(obj)]


def _pavimento(doc, obj):
    pav = pavimentos.pavimento_do_objeto(doc, obj)
    return pav.Label if pav is not None else ""


def _pontos(obj):
    """Vértices do caminho em coordenadas globais, (x, y)."""
    return [(v.x, v.y) for v in (obj.Placement.multVec(p) for p in obj.Points)]


def alturas_do_eletroduto(obj):
    """Altura de cada trecho [mm do piso]: ``AlturasTrechos`` ou, sem ela, ``Altura3D`` em todos."""
    altura = _mm(obj.Altura3D) if hasattr(obj, "Altura3D") else ALTURA_ELETRODUTO_PADRAO
    n_trechos = max(len(getattr(obj, "Points", [])) - 1, 1)
    return regras_alturas.alturas_dos_trechos(n_trechos, altura, getattr(obj, "AlturasTrechos", ()))


def lances_do_eletroduto(obj):
    """Lances de mesma altura do eletroduto (``core.alturas.lances``), com os pontos em planta."""
    pontos = _pontos(obj)
    alturas = alturas_do_eletroduto(obj)
    if len(pontos) < 2:
        return [{"pontos": pontos, "altura": alturas[0], "trechos": (0, 0)}]
    return regras_alturas.lances(pontos, alturas)


def gravar_alturas(obj, alturas):
    """Grava a altura de cada trecho: ``AlturasTrechos`` e ``Altura3D`` = a do primeiro trecho.

    Com todas iguais, a lista fica vazia e vale só ``Altura3D`` (eletroduto de uma altura).
    """
    alturas = [float(a) for a in alturas]
    if not hasattr(obj, "AlturasTrechos"):
        obj.addProperty("App::PropertyFloatList", "AlturasTrechos", "Conduit",
                        "Altura de cada trecho, do piso [mm]; vazia: todos na Altura3D")
    obj.AlturasTrechos = alturas if regras_alturas.varias_alturas(alturas) else []
    obj.Altura3D = alturas[0]


def _gravar_pontos(obj, pontos_xy):
    """Grava os vértices (x, y globais) de volta nas coordenadas do objeto, mantendo a cota."""
    z = obj.Placement.multVec(obj.Points[0]).z if obj.Points else 0.0
    inversa = obj.Placement.inverse()
    obj.Points = [inversa.multVec(App.Vector(x, y, z)) for x, y in pontos_xy]


# --- caixas ------------------------------------------------------------------

def _caixa(doc, obj):
    """Caixa da rede para um símbolo da planta, ou None se ele não recebe eletroduto."""
    tipo = _tipo(obj)
    base = {
        "id": obj.Name, "nome": obj.Label, "x": obj.Placement.Base.x, "y": obj.Placement.Base.y,
        "pavimento": _pavimento(doc, obj), "circuito": "", "comando": "", "quadro": "",
        "fases": 1, "tipo_circuito": ILUM,
    }
    if tipo == "Ponto":
        dados = CATALOGO[obj.Simbolo]
        base["altura"] = _mm(obj.Altura3D)
        if dados["categoria"] == QUADRO:
            if obj.Simbolo not in QUADROS_DE_ORIGEM:
                return None
            planilha = doc.getObject(obj.Planilha) if getattr(obj, "Planilha", "") else None
            refs = {str(obj.Descricao).strip(), obj.Label, obj.Name}
            if planilha is not None:
                refs |= {planilha.Name, planilha.Label}
            base.update(tipo="quadro", refs=refs - {""}, planilha=planilha)
            return base
        if dados["categoria"] in (ATERRAMENTO, SPDA):
            return None  # o aterramento e o SPDA têm condutor próprio, fora da rede de eletrodutos
        if dados["categoria"] == PASSAGEM:
            base.update(tipo="passagem")  # nó da rede: recebe eletrodutos, mas não é ponta de circuito
            return base
        if dados["categoria"] == COMANDO:  # botão de campainha e fotocélula se comportam como interruptor
            base.update(tipo="interruptor", circuito=str(obj.Circuito).strip(),
                        comando=str(getattr(obj, "Comando", "")).strip())
            return base
        if caixa_de(obj) is not None:  # a caixa é a do interruptor
            base["na_caixa"] = obj.NaCaixaDe.Name
        base.update(
            tipo="ponto", circuito=str(obj.Circuito).strip(), comando=str(getattr(obj, "Comando", "")).strip(),
            quadro=str(getattr(obj, "Quadro", "")).strip(), fases=LIGACOES.get(obj.Ligacao, 1),
            tipo_circuito=dados["tipo_circuito"],
        )
        return base
    if tipo == "Switch":
        base.update(tipo="interruptor", altura=_mm(obj.Altura3D), circuito=str(obj.Circuito).strip(),
                    comando=str(obj.Comando).strip())
        return base
    if tipo == "Lighting":
        base.update(tipo="ponto", altura=_mm(obj.Altura3D), circuito=str(obj.Circuito).strip(),
                    comando=str(getattr(obj, "Comando", "")).strip())
        return base
    if tipo == "Outlet":
        base.update(tipo="ponto", altura=_mm(obj.Altura3D), circuito=str(obj.Circuito).strip(), tipo_circuito="TUG",
                    fases=2 if str(obj.Tensao) == "Bifásica" else 1)
        return base
    if getattr(obj, "tipo", "") == "tomada":
        base.update(tipo="ponto", altura=float(getattr(obj, "altura_piso", 300.0)), circuito=str(obj.Circuito).strip(),
                    tipo_circuito="TUG", fases=int(getattr(obj, "Fase", 1)) or 1)
        return base
    return None


def listar_caixas(doc):
    caixas = []
    for obj in listar_simbolos(doc):
        try:
            caixa = _caixa(doc, obj)
        except Exception as erro:
            App.Console.PrintWarning(f"{obj.Label} ficou fora da rede: {erro}\n")
            continue
        if caixa is not None:
            # a caixa 3D, para a interligação vertical do eletroduto (``core.pecas_eletroduto.descidas_na_caixa``)
            caixa.setdefault("altura_caixa", _mm(getattr(obj, "CaixaAltura", 100.0)) or 100.0)
            caixa.setdefault("posicao", posicao_da_caixa(getattr(obj, "Simbolo", "")))
            caixas.append(caixa)
    return caixas


def listar_medicoes(doc):
    """Quadros de medição da planta: não alimentam circuitos, mas é deles que saem os alimentadores."""
    return [{"id": obj.Name, "nome": obj.Label, "x": obj.Placement.Base.x, "y": obj.Placement.Base.y, "tipo": "quadro",
             "altura": _mm(obj.Altura3D), "pavimento": _pavimento(doc, obj),
             "refs": {str(obj.Descricao).strip(), obj.Label, obj.Name} - {""}}
            for obj in listar_simbolos(doc) if getattr(obj, "Simbolo", "") in MEDICOES]


def _mesmo_pavimento(a, b):
    return not a or not b or a == b


# --- encaixe ---------------------------------------------------------------------

def conectar(doc, objetos=()):
    """Marca os caminhos como eletrodutos e encaixa os vértices deles nas caixas a até o raio de encaixe do
    projeto (parâmetro ``raio_encaixe``).

    Args:
        objetos: linhas selecionadas (Draft Wire ou ConduitPath); vazio usa todos
            os eletrodutos do documento.
    Returns:
        (eletrodutos tratados, caixas ligadas, nomes das caixas com circuito que
        continuam sem eletroduto).
    """
    caminhos = [obj for obj in objetos if hasattr(obj, "Points")] or listar_eletrodutos(doc)
    caixas = listar_caixas(doc) + listar_medicoes(doc)
    raio = parametros.ler(doc)["raio_encaixe"]
    ligadas = set()
    destino = None
    with transacao(doc, "Conectar eletrodutos às caixas"):
        for obj in caminhos:
            _preparar_caminho(obj)
            if pavimentos.pavimento_do_objeto(doc, obj) is None:
                # pasta Eletrodutos do pavimento em que os símbolos entram (nível ativo do BIM, selecionado ou ativo)
                destino = destino or pavimentos.pavimento_para_insercao(doc)
                pavimentos.arquivar(doc, obj, destino)
            pav = _pavimento(doc, obj)
            proximas = [c for c in caixas if _mesmo_pavimento(c["pavimento"], pav)]
            novos, encaixadas = regras.encaixar(_pontos(obj), [(c["x"], c["y"]) for c in proximas], raio)
            if novos != _pontos(obj):
                _gravar_pontos(obj, novos)
            ligadas |= {proximas[i]["id"] for i in encaixadas}
    doc.recompute()
    resultado = analisar(doc)
    soltas = [aviso.split(":")[0] for aviso in resultado["avisos"] if "sem eletroduto" in aviso]
    return len(caminhos), len(ligadas), soltas


# --- fiação e verticais ------------------------------------------------------------

def _planilha_do_quadro(doc, quadro):
    if quadro.get("planilha") is not None:
        return quadro["planilha"]
    return next((p for p in planilhas.listar_quadros(doc) if p.Label in quadro["refs"] or p.Name in quadro["refs"]), None)


def _info_circuito(doc, cache):
    """Função que diz seção e condutores de um circuito, pela planilha do quadro ou pelos pontos."""

    def info(quadro, numero, membros):
        chave = quadro["id"]
        if chave not in cache:
            planilha = _planilha_do_quadro(doc, quadro)
            cache[chave] = {c["N_circuito"]: c for c in planilhas.ler_circuitos_completos(planilha)} if planilha else {}
        linha = cache[chave].get(numero)
        tipos = {m.get("tipo_circuito") for m in membros if m["tipo"] != "interruptor"}
        secao_minima = SECAO_MINIMA[ILUM] if tipos <= {ILUM} else SECAO_MINIMA["TUG"]
        if linha is not None:
            fases = max(1, sum(linha[f"Fase_{f}"] == "True" for f in "RST"))
            secao = regras_quadro.numero(linha["Cabo"]) or secao_minima
            neutro = linha["Neutro"] == "True" or fases == 1
        else:
            fases = max(m.get("fases", 1) for m in membros)
            secao, neutro = secao_minima, fases == 1
        return {"secao": secao, "fases": fases, "neutro": neutro, "terra": True}

    return info


def dados_dos_circuitos(doc, planilha, analise=None):
    """{número do circuito: {'comprimento' [m], 'agrupados'}} dos circuitos do quadro na rede.

    O quadro da planilha é achado pelo símbolo de quadro ligado a ela (propriedade
    ``Planilha``). Sem símbolo ligado ou sem rede, devolve {}. ``analise``: resultado de ``analisar``
    já feito, para ler vários quadros sem repetir a análise.
    """
    nomes = {c["nome"] for c in listar_caixas(doc) if c["tipo"] == "quadro" and planilha.Name in c.get("refs", ())}
    if not nomes:
        return {}
    return {
        c["circuito"]: {"comprimento": c["comprimento"], "agrupados": c["agrupados"]}
        for c in (analise or analisar(doc))["circuitos"] if c["quadro"] in nomes
    }


def _redes(caminhos_por_pav, caixas, ligacoes=()):
    """(pavimentos, caminhos, caixas, subidas) de cada rede: um pavimento, ou os ligados por subidas juntos."""
    from freecad.Circuits.core import subidas as regras_subidas
    pavs = sorted(set(caminhos_por_pav) | {c["pavimento"] for c in caixas})
    grupos = regras_subidas.grupos_de_pavimentos([p for p in pavs if p], ligacoes)
    if "" in pavs:
        grupos.append([""])
    for grupo in grupos:
        do_grupo = [c for c in caixas if c["pavimento"] in grupo]
        if not do_grupo:
            continue
        sem_pavimento = caminhos_por_pav.get("", []) if grupo != [""] else []
        if len(grupo) == 1:
            yield grupo, caminhos_por_pav.get(grupo[0], []) + sem_pavimento, do_grupo, ()
        else:  # uma rede só, com os nós de cada pavimento separados e as subidas entre eles
            caminhos = [dict(c, pavimento=pav) for pav in grupo for c in caminhos_por_pav.get(pav, []) + sem_pavimento]
            yield grupo, caminhos, do_grupo, [lig for lig in ligacoes if any(p in grupo for p, _, _ in lig["pontos"])]


def comprimentos_entre_quadros(doc):
    """({(nome interno, nome interno): m} entre os símbolos de quadro e de medição, pelos eletrodutos,
    eletrocalhas e subidas, {nome interno: nomes pelos quais a medição pode ser citada})."""
    from freecad.Circuits.services import roteamento
    caixas, medicoes = listar_caixas(doc), listar_medicoes(doc)
    comprimentos = {}
    for _, caminhos, do_grupo, ligacoes in _redes(roteamento.caminhos_por_pavimento(doc), caixas + medicoes,
                                                  _ligacoes(doc, com_eletrocalhas=True)):
        comprimentos.update(regras.comprimentos_entre(
            caminhos, [c for c in do_grupo if c["tipo"] == "quadro"],
            [c for c in do_grupo if c["tipo"] != "quadro"], ligacoes))
    return comprimentos, {m["id"]: m["refs"] for m in medicoes}


def analisar_pavimentos(doc, caminhos_por_pav, caixas, ligacoes=()):
    """``core.rede.analisar`` de cada pavimento, ou dos pavimentos ligados por subidas juntos, e ``juntar``.

    Args:
        caminhos_por_pav: {nome do pavimento: caminhos}; os de '' (fora de um pavimento) entram em todos.
        caixas: de ``listar_caixas``.
        ligacoes: subidas entre pavimentos (``services.subidas.ligacoes``).
    """
    cache, resultados = {}, []
    for grupo, caminhos, do_grupo, do_grupo_ligacoes in _redes(caminhos_por_pav, caixas, ligacoes):
        resultado = regras.analisar(caminhos, do_grupo, _info_circuito(doc, cache), ligacoes=do_grupo_ligacoes)
        resultado["pavimento"] = grupo[0]
        for circuito in resultado["circuitos"]:
            circuito.setdefault("pavimento", grupo[0])
        resultados.append(resultado)
    return regras.juntar(resultados)


def _ligacoes(doc, com_eletrocalhas):
    try:
        from freecad.Circuits.services import subidas
        return subidas.ligacoes(doc, com_eletrocalhas)
    except Exception as erro:
        App.Console.PrintWarning(f"Subidas fora da rede dos circuitos: {erro}\n")
        return []


def analisar(doc):
    """Fios, fiação por circuito e verticais de todos os pavimentos (``core.rede.analisar``), com as
    subidas de eletroduto entre pavimentos."""
    caminhos_por_pav = {}
    for obj in listar_eletrodutos(doc):
        try:
            lances = lances_do_eletroduto(obj)
        except Exception:
            continue
        for lance in lances:  # cada mudança de altura no meio do eletroduto vira uma subida ou descida
            caminho = {"pontos": lance["pontos"], "altura": lance["altura"],
                       "diametro": str(getattr(obj, "Diametro", "3/4"))}
            caminhos_por_pav.setdefault(_pavimento(doc, obj), []).append(caminho)
    return analisar_pavimentos(doc, caminhos_por_pav, listar_caixas(doc), _ligacoes(doc, com_eletrocalhas=False))


def gravar_planilha_verticais(doc, verticais):
    """Recria a planilha 'Verticais' do documento com a lista de verticais."""
    nome = "Verticais"
    anterior = next((o for o in doc.Objects if hasattr(o, "lista_de_verticais")), None)
    if anterior is not None:
        doc.removeObject(anterior.Name)
    planilha = doc.addObject("Spreadsheet::Sheet", nome)
    planilha.addProperty("App::PropertyString", "lista_de_verticais", "Rede", "Marca a lista de verticais do projeto")
    planilha.lista_de_verticais = "Verticais"
    for linha, valores in enumerate(tabelas.tabela_verticais(verticais), start=1):
        for coluna, valor in zip("ABCDEFGH", valores):
            texto = f"{valor:.2f}" if isinstance(valor, float) else f"'{valor}"
            planilha.set(f"{coluna}{linha}", texto)
    doc.recompute()
    return planilha
