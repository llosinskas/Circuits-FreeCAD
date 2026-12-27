"""SPDA no documento: contorno da cobertura pela seleção, cotas e BEP do projeto, objeto paramétrico,
desenhos em planta (cobertura e terreno), materiais e dados do memorial (``core.spda``, ``objects.spda``)."""
import Draft
import FreeCAD as App
import Part

from freecad.Circuits.core import spda as regras
from freecad.Circuits.objects.spda import create_spda, pontos_do_texto, pontos_em_texto
from freecad.Circuits.services import pavimentos
from freecad.Circuits.services.estilo import nova_peca_3d

MARCA_DESENHO = "spda_planta_de"  # desenhos do SPDA em planta: nome do objeto
DEFLEXAO_MM = 100.0  # discretização de arcos do contorno
COR_DESENHO = (0.55, 0.3, 0.1)  # cobre


def _tipo(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", "")


def eh_spda(obj):
    return _tipo(obj) == "SPDA"


def listar(doc):
    return [o for o in doc.Objects if eh_spda(o)]


def da_selecao(objetos):
    """O SPDA selecionado, ou o dono de um desenho dele selecionado."""
    for obj in objetos:
        if eh_spda(obj):
            return obj
        dono = getattr(obj, MARCA_DESENHO, None)
        if dono:
            alvo = obj.Document.getObject(dono)
            if alvo is not None and eh_spda(alvo):
                return alvo
    return None


def _contorno_da_forma(forma):
    """Pontos [(x, y)] do contorno de uma forma: o fio fechado (ou o externo da face), senão o retângulo
    envolvente em planta (sólidos, como o edifício ou as paredes)."""
    if forma is None or forma.isNull():
        return None
    fio = None
    if forma.Faces:
        fio = forma.Faces[0].OuterWire if len(forma.Faces) == 1 else None
    elif forma.Wires and forma.Wires[0].isClosed():
        fio = forma.Wires[0]
    if fio is not None and not forma.Solids:
        return [(p.x, p.y) for p in fio.discretize(Deflection=DEFLEXAO_MM)]
    caixa = forma.BoundBox
    return [(caixa.XMin, caixa.YMin), (caixa.XMax, caixa.YMin), (caixa.XMax, caixa.YMax), (caixa.XMin, caixa.YMax)]


def contorno(doc, selecao=()):
    """Contorno da cobertura: da linha fechada ou face selecionada, do retângulo envolvente dos sólidos
    selecionados (edifício, paredes) ou, sem seleção, das paredes da bancada BIM. None se não houver."""
    if selecao:
        formas = [getattr(o, "Shape", None) for o in selecao]
        formas = [f for f in formas if f is not None and not f.isNull()]
        if len(formas) == 1:
            return _contorno_da_forma(formas[0])
        if formas:
            return _contorno_da_forma(Part.makeCompound([f.copy() for f in formas if f.Solids] or formas))
        return None
    paredes = [o for o in doc.Objects if _tipo(o) == "Wall" and getattr(o, "Shape", None) is not None
               and not o.Shape.isNull()]
    if paredes:
        return _contorno_da_forma(Part.makeCompound([o.Shape.copy() for o in paredes]))
    return None


def cotas_do_projeto(doc):
    """(cota da cobertura, cota do terreno) [mm]: o topo do pavimento mais alto (piso + piso a piso; o piso,
    se ele se chama Cobertura) e o piso do Térreo (ou do pavimento mais baixo)."""
    lista = sorted(pavimentos.listar(doc), key=pavimentos.elevacao)
    if not lista:
        return 3000.0, 0.0
    terreo = next((p for p in lista if p.Label.lower().startswith("térreo")), lista[0])
    topo = lista[-1]
    cobertura = pavimentos.elevacao(topo) + (0.0 if topo.Label.lower().startswith("cobertura")
                                              else pavimentos.altura(topo))
    return float(cobertura), float(pavimentos.elevacao(terreo))


def _pavimento_na_cota(doc, cota):
    """O pavimento mais alto com o piso até a cota (onde fica o desenho daquela altura), ou None."""
    lista = [p for p in pavimentos.listar(doc) if pavimentos.elevacao(p) <= cota + 1.0]
    return max(lista, key=pavimentos.elevacao) if lista else None


def bep_do_projeto(doc, cota_base):
    """(x, y) do símbolo de BEP no pavimento do terreno, ou None."""
    pav = _pavimento_na_cota(doc, cota_base)
    for obj in doc.Objects:
        if getattr(obj, "Simbolo", "") == "bep" and _tipo(obj) == "Ponto":
            dono = pavimentos.pavimento_do_objeto(doc, obj)
            if pav is None or dono is None or dono == pav:
                return (obj.Placement.Base.x, obj.Placement.Base.y)
    return None


def criar(doc, pontos, valores):
    """SPDA com o contorno ``pontos`` e as propriedades ``valores``, na pasta *SPDA* do pavimento do terreno,
    e os desenhos em planta."""
    regras.normalizar(pontos)  # erro claro antes de criar
    valores = dict(valores)
    bep = bep_do_projeto(doc, float(valores.get("CotaBase", 0.0)))
    valores.update(Contorno=pontos_em_texto(pontos), BEP=pontos_em_texto([bep])[0] if bep else "")
    obj = create_spda(doc, **valores)
    pav = _pavimento_na_cota(doc, float(obj.CotaBase))
    if pav is not None:
        pavimentos.pasta(doc, pav, "spda").addObject(obj)
    doc.recompute()
    desenhar_2d(doc, obj)
    return obj


def atualizar(doc, obj, valores):
    """Muda as entradas (o contorno fica) e refaz o 3D e os desenhos."""
    for chave, valor in valores.items():
        if hasattr(obj, chave):
            setattr(obj, chave, valor)
    bep = bep_do_projeto(doc, float(obj.CotaBase))
    obj.BEP = pontos_em_texto([bep])[0] if bep else ""
    obj.Label = f"SPDA classe {obj.Classe}"
    doc.recompute()
    desenhar_2d(doc, obj)
    return obj


def _remover_desenhos(doc, obj):
    for o in [o for o in doc.Objects if getattr(o, MARCA_DESENHO, None) == obj.Name]:
        if doc.getObject(o.Name) is not None:
            doc.removeObject(o.Name)


def _marcar(o, dono):
    o.addProperty("App::PropertyString", MARCA_DESENHO, "SPDA", "SPDA deste desenho")
    setattr(o, MARCA_DESENHO, dono)


def _desenho(doc, rotulo, desenho, cota, dono):
    """Part::Feature das linhas e círculos, outro tracejado (anel, raios protegidos) e os textos."""
    objetos = []
    arestas = [Part.makeLine(App.Vector(x1, y1, cota), App.Vector(x2, y2, cota))
               for x1, y1, x2, y2 in desenho["linhas"] if abs(x1 - x2) + abs(y1 - y2) > 1e-6]
    arestas += [Part.makeCircle(r, App.Vector(cx, cy, cota)) for cx, cy, r in desenho["circulos"]]
    if arestas:
        figura = doc.addObject("Part::Feature", "SPDA_planta")
        figura.Label = rotulo
        figura.Shape = Part.makeCompound(arestas)
        objetos.append(figura)
    tracos = []
    for item in desenho["tracejadas"]:
        if item[0] == "linha":
            _, x1, y1, x2, y2 = item
            tracos.append(Part.makeLine(App.Vector(x1, y1, cota), App.Vector(x2, y2, cota)))
        elif item[3] > 0:
            tracos.append(Part.makeCircle(item[3], App.Vector(item[1], item[2], cota)))
    if tracos:
        tracejado = doc.addObject("Part::Feature", "SPDA_planta_tracejado")
        tracejado.Label = f"{rotulo} (tracejado)"
        tracejado.Shape = Part.makeCompound(tracos)
        try:
            tracejado.ViewObject.DrawStyle = "Dashed"
        except Exception:
            pass
        objetos.append(tracejado)
    for x, y, conteudo, altura, angulo in desenho["textos"]:
        objetos.append(Draft.make_text([conteudo], placement=App.Placement(
            App.Vector(x, y, cota), App.Rotation(App.Vector(0, 0, 1), angulo)), height=altura))
    for o in objetos:
        _marcar(o, dono)
        if o.TypeId == "Part::Feature":
            try:
                o.ViewObject.LineColor = COR_DESENHO
                o.ViewObject.LineWidth = 2.0
            except Exception:
                pass
    return objetos


def desenhar_2d(doc, obj):
    """Recria a captação na planta do pavimento da cobertura e o aterramento na do terreno (pasta *SPDA*).

    Returns:
        Quantidade de objetos desenhados.
    """
    _remover_desenhos(doc, obj)
    try:
        r = obj.Proxy.resultado(obj)
    except ValueError:
        return 0
    desenho = regras.desenho_2d(r)
    total = 0
    for chave, cota, rotulo in (("cobertura", r["cota_cobertura"], "SPDA - captação"),
                                ("terreno", r["cota_base"], "SPDA - descidas e aterramento")):
        pav = _pavimento_na_cota(doc, cota)
        objetos = _desenho(doc, rotulo, desenho[chave], cota, obj.Name)
        if pav is not None:
            pasta = pavimentos.pasta(doc, pav, "spda")
            for o in objetos:
                pasta.addObject(o)
        total += len(objetos)
    doc.recompute()
    return total


def materiais_por_pavimento(doc):
    """(pavimento do terreno, itens) de cada SPDA, para ``services.quantitativos`` (grupo "SPDA")."""
    resultado = []
    for obj in listar(doc):
        try:
            r = obj.Proxy.resultado(obj)
        except ValueError:
            continue
        pav = _pavimento_na_cota(doc, r["cota_base"])
        resultado.append((pav.Label if pav is not None else "", regras.materiais(r)))
    return resultado + materiais_desenhados(doc)


def dados_do_memorial(doc):
    """Resultados de ``core.spda.dimensionar`` de cada SPDA, para a seção do relatório."""
    lista = []
    for obj in listar(doc):
        try:
            lista.append(obj.Proxy.resultado(obj))
        except ValueError:
            continue
    return lista


__all__ = ["contorno", "cotas_do_projeto", "bep_do_projeto", "criar", "atualizar", "desenhar_2d", "listar",
           "da_selecao", "materiais_por_pavimento", "dados_do_memorial", "pontos_do_texto"]


# --- componentes desenhados à mão: condutores marcados e símbolos da planta ----------------------------

MARCA_3D = "condutor_spda_3d"  # sólido do condutor marcado: nome da linha


def eh_condutor(obj):
    return hasattr(obj, "Points") and hasattr(obj, "FuncaoSPDA")


def listar_condutores(doc):
    return [obj for obj in doc.Objects if eh_condutor(obj)]


def _enumeracao(obj, nome, grupo, dica, opcoes, valor):
    if not hasattr(obj, nome):
        obj.addProperty("App::PropertyEnumeration", nome, grupo, dica)
    if list(obj.getEnumerationsOfProperty(nome)) != list(opcoes):
        setattr(obj, nome, list(opcoes))
    setattr(obj, nome, valor)


def aplicar_estilo(obj):
    """Cobre, tipo de linha pela função (``core.spda.ESTILOS_CONDUTOR``) e espessura."""
    vista = getattr(obj, "ViewObject", None)
    if vista is None:
        return False
    for nome, valor in (("LineColor", regras.COR_CONDUTOR), ("PointColor", regras.COR_CONDUTOR),
                        ("DrawStyle", regras.ESTILOS_CONDUTOR.get(str(obj.FuncaoSPDA), "Solid")),
                        ("LineWidth", regras.LARGURA_CONDUTOR)):
        if hasattr(vista, nome):
            try:
                setattr(vista, nome, valor)
            except Exception:
                pass
    return True


def marcar_condutores(doc, objetos, funcao=regras.CAPTACAO, material="Cobre", secao=None, pavimento=None):
    """Marca as linhas como condutores do SPDA, como o Eletroduto marca as linhas desenhadas.

    Grava ``FuncaoSPDA`` (captação, descida, anel de aterramento ou equipotencialização),
    ``MaterialSPDA`` e ``SecaoSPDA`` (sem ``secao``, a mínima da NBR 5419-3 para a função e o material),
    guarda as linhas na pasta *SPDA* do ``pavimento`` (sem ele, o de inserção; só as que ainda não estão
    num pavimento),
    pinta de cobre com o tipo de linha da função e cria o sólido 3D de cada uma.

    Returns:
        (quantidade de linhas marcadas, avisos).
    """
    linhas = [obj for obj in objetos if hasattr(obj, "Points") and not hasattr(obj, "TipoBandeja")]
    if secao is None:
        secao = regras.secao_padrao(funcao, material)
    destino = (pavimento or pavimentos.pavimento_para_insercao(doc)) if linhas else None
    for obj in linhas:
        _enumeracao(obj, "FuncaoSPDA", "SPDA", "Função do condutor do SPDA (NBR 5419-3)", regras.FUNCOES_CONDUTOR,
                    funcao)
        _enumeracao(obj, "MaterialSPDA", "SPDA", "Material do condutor de captação e de descida",
                    list(regras.MATERIAIS), material)
        _enumeracao(obj, "SecaoSPDA", "SPDA", "Seção do condutor [mm²]", regras.SECOES_CONDUTOR, str(int(secao)))
        if getattr(obj, "MakeFace", False):
            obj.MakeFace = False  # o condutor é a linha: o anel ou a captação fechados não viram face
        if pavimentos.pavimento_do_objeto(doc, obj) is None:
            pavimentos.arquivar(doc, obj, destino)
        aplicar_estilo(obj)
    doc.recompute()
    for obj in linhas:
        gerar_3d_condutor(doc, obj)
    doc.recompute()
    return len(linhas), regras.avisos_do_condutor(funcao, material, secao) if linhas else []


def _raio(obj):
    try:
        secao = float(str(obj.SecaoSPDA))
    except (AttributeError, ValueError):
        secao = 35.0
    return max(regras.RAIO_VISIVEL_MM, (secao / 3.141592653589793) ** 0.5)


def gerar_3d_condutor(doc, obj):
    """Recria o cabo 3D da linha marcada (o anel desce ``PROFUNDIDADE_ANEL_MM``), na subpasta 3D da pasta dela."""
    for antigo in [o for o in doc.Objects if getattr(o, MARCA_3D, None) == obj.Name]:
        doc.removeObject(antigo.Name)
    try:
        arestas = obj.Shape.Edges
    except Exception:
        return None
    descer = regras.cota_do_condutor(str(obj.FuncaoSPDA), 0.0)
    raio, solidos = _raio(obj), []
    for aresta in arestas:
        a, b = aresta.Vertexes[0].Point, aresta.Vertexes[-1].Point
        direcao = b - a
        if direcao.Length < 1e-6:
            continue
        solidos.append(Part.makeCylinder(raio, direcao.Length, a + App.Vector(0, 0, descer), direcao))
    if not solidos:
        return None
    cabo = nova_peca_3d(doc, f"{obj.Name}_3D")
    cabo.Label = f"{obj.Label} 3D"
    cabo.Shape = Part.makeCompound(solidos)
    cabo.addProperty("App::PropertyString", MARCA_3D, "SPDA", "Linha do condutor do SPDA")
    setattr(cabo, MARCA_3D, obj.Name)
    vista = getattr(cabo, "ViewObject", None)
    if vista is not None and hasattr(vista, "ShapeColor"):
        vista.ShapeColor = regras.COR_CONDUTOR
    pavimentos.guardar_3d(doc, obj, cabo)
    return cabo


def gerar_3d_condutores(doc):
    """Cabos 3D de todos os condutores marcados (Modelo 3D completo). Devolve quantos."""
    return sum(1 for obj in listar_condutores(doc) if gerar_3d_condutor(doc, obj) is not None)


def funcoes_usadas(doc):
    """Funções dos condutores marcados, para a legenda dos tipos de linha."""
    return {str(obj.FuncaoSPDA) for obj in listar_condutores(doc)}


def _cota_do_terreno(doc):
    lista = pavimentos.listar(doc)
    return min((float(pavimentos.elevacao(p)) for p in lista), default=0.0)


def materiais_desenhados(doc):
    """[(pavimento, itens)] dos condutores marcados e das descidas desenhadas como símbolo (o cabo da
    cobertura ao anel); os símbolos (captores, conectores...) são contados com os pontos da planta."""
    condutores, descidas, suportes = {}, {}, set()
    for obj in listar_condutores(doc):
        try:
            comprimento = float(obj.Shape.Length) / 1000.0
        except Exception:
            continue
        pav = pavimentos.pavimento_do_objeto(doc, obj)
        condutores.setdefault(pav.Label if pav is not None else "", []).append(
            (str(obj.FuncaoSPDA), str(obj.MaterialSPDA), float(str(obj.SecaoSPDA)), comprimento))
    terreno = _cota_do_terreno(doc)
    for obj in doc.Objects:
        if _tipo(obj) == "Ponto" and getattr(obj, "Simbolo", "") == "suporte_cabo":
            pav = pavimentos.pavimento_do_objeto(doc, obj)
            suportes.add(pav.Label if pav is not None else "")
        if _tipo(obj) == "Ponto" and getattr(obj, "Simbolo", "") == "descida_spda":
            pav = pavimentos.pavimento_do_objeto(doc, obj)
            cota = float(pavimentos.elevacao(pav)) if pav is not None else float(obj.Placement.Base.z)
            descidas.setdefault(pav.Label if pav is not None else "", []).append(
                regras.comprimento_da_descida(cota, terreno))
    resultado = []
    for nome in sorted(set(condutores) | set(descidas)):
        itens = regras.materiais_desenhados(condutores.get(nome, []), {}, descidas.get(nome, []),
                                            suportes_desenhados=nome in suportes)
        if itens:
            resultado.append((nome, itens))
    return resultado


def explodir(doc, obj):
    """Troca o SPDA paramétrico pelos elementos soltos (``core.spda.elementos_soltos``): símbolos inseridos
    nas pastas *SPDA* (e *Aterramento*) do pavimento da cobertura e do terreno, e as linhas marcadas como
    condutores (``marcar_condutores``), com o cabo 3D. O objeto e os desenhos dele são apagados.

    Returns:
        {'simbolos': quantidade, 'condutores': quantidade}.
    """
    from freecad.Circuits.objects.ponto import create_ponto
    r = obj.Proxy.resultado(obj)
    soltos = regras.elementos_soltos(r)
    pavs = {"cobertura": _pavimento_na_cota(doc, r["cota_cobertura"]), "terreno": _pavimento_na_cota(doc, r["cota_base"])}
    cotas = {"cobertura": r["cota_cobertura"], "terreno": r["cota_base"]}
    _remover_desenhos(doc, obj)
    doc.removeObject(obj.Name)
    simbolos = 0
    for chave, x, y, onde in soltos["simbolos"]:
        ponto = create_ponto(chave, App.Placement(App.Vector(x, y, cotas[onde]), App.Rotation()))
        if pavs[onde] is not None:
            pavimentos.arquivar(doc, ponto, pavs[onde])
        simbolos += 1
    linhas = 0
    for funcao, secao, pontos, fechado, onde in soltos["condutores"]:
        fio = Draft.make_wire([App.Vector(x, y, cotas[onde]) for x, y in pontos], closed=fechado)
        fio.Label = f"SPDA {funcao.lower()}"
        doc.recompute()
        marcar_condutores(doc, [fio], funcao, soltos["material"], secao, pavimento=pavs[onde])
        linhas += 1
    doc.recompute()
    return {"simbolos": simbolos, "condutores": linhas}
