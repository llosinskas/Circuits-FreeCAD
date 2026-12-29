"""Identificação dos pontos da planta: circuito, comando de interruptor e texto de anotação.

Sem FreeCAD. O *comando* é a letra minúscula que liga um interruptor aos
pontos de luz que ele aciona (a, b, c...), como nas plantas elétricas usuais.
"""
import math
import re
import string


def _letras():
    """a, b, ..., z, aa, ab, ..."""
    for letra in string.ascii_lowercase:
        yield letra
    for primeira in string.ascii_lowercase:
        for segunda in string.ascii_lowercase:
            yield primeira + segunda


def letras_do_comando(comando):
    """Letras de um comando: 'a' -> ['a']; 'a, b' -> ['a', 'b'] (interruptor de duas seções); '' -> []."""
    return list(dict.fromkeys(letra for letra in re.split(r"[^0-9a-z]+", str(comando or "").lower()) if letra))


def _todas_as_letras(comandos):
    return {letra for comando in comandos for letra in letras_do_comando(comando)}


def luz_do_interruptor(interruptor, caixas):
    """A luz que o interruptor comanda (a letra em comum, no mesmo pavimento), ou None: ele não informa o
    quadro, que é o dela. Entre várias, a do mesmo circuito e depois a mais perto.

    Args:
        interruptor, caixas: caixas da planta (``services.rede.listar_caixas``).
    """
    letras = set(letras_do_comando(interruptor.get("comando")))
    luzes = [c for c in caixas if c.get("tipo") == "ponto" and letras.intersection(letras_do_comando(c.get("comando")))
             and c.get("pavimento", "") == interruptor.get("pavimento", "")]
    circuito = str(interruptor.get("circuito") or "").strip()
    return min(luzes, default=None, key=lambda c: (
        str(c.get("circuito") or "").strip() != circuito,
        math.dist((c["x"], c["y"]), (interruptor["x"], interruptor["y"]))))


def proximo_comando(usados):
    """Primeira letra de comando que ainda não está em uso."""
    ocupados = _todas_as_letras(usados)
    return next(letra for letra in _letras() if letra not in ocupados)


def escolher_comando(dos_interruptores, usados_fora):
    """Letra para ligar interruptores a pontos de luz.

    Mantém a letra que um dos interruptores selecionados já tem, desde que
    nenhum ponto fora da seleção a use; senão, pega a próxima letra livre.

    Args:
        dos_interruptores: letras atuais dos interruptores selecionados.
        usados_fora: letras dos interruptores e pontos de luz fora da seleção.
    """
    ocupados = _todas_as_letras(usados_fora)
    for comando in dos_interruptores:
        comando = str(comando).strip().lower()
        if comando and comando not in ocupados:
            return comando
    return proximo_comando(ocupados)


def ligar_secoes(interruptores, das_luzes, usados_fora):
    """Letra para ligar interruptores de uma ou mais seções a um grupo de luzes.

    Cada seção tem a própria letra. Luzes já ligadas a um dos interruptores mantêm a letra (serve
    para acrescentar uma luz ao grupo); senão, vale uma seção sem luz ou a próxima letra livre.

    Args:
        interruptores: [(comando atual, número de seções)] dos selecionados.
        das_luzes: comandos atuais das luzes selecionadas.
        usados_fora: comandos dos interruptores e luzes fora da seleção.
    Returns:
        (letra, [novo comando de cada interruptor]).
    Raises:
        ValueError: se um interruptor não tem seção livre para a letra.
    """
    if all(secoes <= 1 for _, secoes in interruptores):
        letra = escolher_comando([comando for comando, _ in interruptores], usados_fora)
        return letra, [letra] * len(interruptores)
    ocupados = _todas_as_letras(usados_fora)
    proprias = [letra for comando, _ in interruptores for letra in letras_do_comando(comando)]
    letra = next((l for comando in das_luzes for l in letras_do_comando(comando) if l in proprias), None)
    letra = letra or next((l for l in proprias if l not in ocupados), None) or proximo_comando(ocupados | set(proprias))
    novos = []
    for comando, secoes in interruptores:
        letras = letras_do_comando(comando) if secoes > 1 else []
        if letra not in letras:
            letras.append(letra)
        if len(letras) > secoes:
            raise ValueError(f"As {secoes} seções do interruptor já comandam outras luzes ({comando}). "
                             "Aumente a propriedade Secoes dele ou use outro interruptor.")
        novos.append(",".join(sorted(letras, key=lambda l: (len(l), l))))
    return letra, novos


def tecla_sugerida(comando, secoes, das_luzes, luzes_fora):
    """Tecla (seção, a partir de 0) que o grupo de luzes selecionado deve querer; None se todas já têm outras luzes.

    Args:
        comando, secoes: do interruptor.
        das_luzes: comandos atuais das luzes selecionadas.
        luzes_fora: comandos das outras luzes da planta.
    """
    letras, ocupadas = letras_do_comando(comando)[:secoes], _todas_as_letras(luzes_fora)
    livre = next((i for i, letra in enumerate(letras) if letra not in ocupadas), len(letras))
    atuais = [next((l for l in letras_do_comando(c) if l in letras), None) for c in das_luzes]
    juntas = next((l for l in atuais if l), None)
    separar = juntas in ocupadas and all(l == juntas for l in atuais)  # parte de um grupo: vai para outra tecla
    if juntas and not (separar and livre < secoes):
        return letras.index(juntas)
    return livre if livre < secoes else None


def ligar_tecla(interruptores, tecla, das_luzes, usados_fora, outros_interruptores, trocar=False):
    """Letra para ligar um grupo de luzes à tecla escolhida do interruptor de mais de uma seção.

    Args:
        interruptores: [(comando atual, número de seções)]; a tecla é a do primeiro com mais de uma seção.
        tecla: posição da letra no comando, a partir de 0; depois da última letra, uma tecla livre.
        das_luzes, usados_fora: comandos das luzes selecionadas e de tudo o que está fora da seleção.
        outros_interruptores: comandos dos interruptores fora da seleção.
        trocar: a tecla passa a comandar só essas luzes.
    Returns:
        (letra, [novo comando de cada interruptor], soltar as outras luzes dessa letra).
    Raises:
        ValueError: se outro interruptor selecionado não tem tecla livre.
    """
    letras = next(letras_do_comando(c)[:secoes] for c, secoes in interruptores if secoes > 1)
    proprias = {l for c, _ in interruptores for l in letras_do_comando(c)}
    ocupados = _todas_as_letras(usados_fora)
    atual = letras[tecla] if tecla < len(letras) else None
    de_outro = atual in _todas_as_letras(outros_interruptores)
    if atual and not (trocar and de_outro):
        letra = atual
    elif atual:
        letra = proximo_comando(ocupados | proprias)
    else:  # a letra do outro interruptor selecionado (paralelo), se for a dessas luzes ou estiver livre
        nas_luzes = _todas_as_letras(das_luzes)
        letra = next((l for l in sorted(proprias - set(letras)) if l in nas_luzes or l not in ocupados), None)
        letra = letra or proximo_comando(ocupados | proprias)
    novos = []
    for comando, secoes in interruptores:
        novas = letras_do_comando(comando)[:secoes] if secoes > 1 else [letra]
        if letra not in novas and atual in novas:
            novas[novas.index(atual)] = letra
        elif letra not in novas:
            novas.append(letra)
        if len(novas) > secoes:
            raise ValueError(f"Um dos interruptores selecionados não tem tecla livre ({comando}). "
                             "Ligue um de cada vez ou aumente a propriedade Secoes dele.")
        novos.append(",".join(novas))
    return letra, novos, bool(trocar and atual and not de_outro)


def _teclas_da_planta(itens, escolhidos=()):
    """Cada comando da planta, com os interruptores e as luzes dele: letras repetidas são separadas.

    Dois interruptores simples nunca são o mesmo comando; os que compartilham a luz (paralelo, intermediário,
    botão, fotocélula) são, com a mesma letra e o mesmo circuito (e, se cada pavimento tem os seus, o mesmo
    pavimento). A luz fica com o interruptor do circuito dela, do pavimento dela e, por fim, o mais perto; antes
    de tudo, se ela está nos ``escolhidos`` (ids), com um deles.

    Returns:
        ([{'letra' ('' na tecla sem letra), 'teclas': [(item, posição)], 'luzes': [item]}], [luz sem interruptor]).
    """
    interruptores = [i for i in itens if i["secoes"]]
    juntos = {}  # (letra, circuito) -> interruptores que compartilham
    for item in interruptores:
        for letra in item["letras"][:item["secoes"]]:
            if item["compartilha"]:
                juntos.setdefault((letra, item["circuito"]), []).append(item)
    comandos, por_chave = [], {}
    for item in interruptores:
        for posicao in range(item["secoes"]):
            letra = item["letras"][posicao] if posicao < len(item["letras"]) else ""
            chave = (item["id"], posicao)
            if letra and item["compartilha"]:
                pavimentos = [i["pavimento"] for i in juntos[letra, item["circuito"]]]
                um_par_em_cada = all(pavimentos.count(p) > 1 for p in pavimentos)
                chave = (letra, item["circuito"], item["pavimento"] if um_par_em_cada else None)
            if chave not in por_chave:
                por_chave[chave] = {"letra": letra, "teclas": [], "luzes": []}
                comandos.append(por_chave[chave])
            por_chave[chave]["teclas"].append((item, posicao))
    soltas = []
    for luz in (i for i in itens if not i["secoes"] and i["letras"]):
        def distancia(comando, luz=luz):
            return min((luz["id"] in escolhidos and i["id"] not in escolhidos, i["circuito"] != luz["circuito"], i["pavimento"] != luz["pavimento"],
                        (i["x"] - luz["x"]) ** 2 + (i["y"] - luz["y"]) ** 2) for i, _ in comando["teclas"])
        dela = [c for c in comandos if c["letra"] == luz["letras"][0]]
        (min(dela, key=distancia)["luzes"] if dela else soltas).append(luz)
    return comandos, soltas


def renumerar(itens):
    """Letras em sequência, uma por tecla, sem repetir: por pavimento, circuito e posição na planta.

    Args:
        itens: interruptores e luzes {'id', 'letras' (lista), 'secoes' (0 ou None na luz), 'circuito', 'pavimento',
            'cota', 'x', 'y', 'compartilha' (paralelo, intermediário, botão e fotocélula)}.
    Returns:
        {id: letras novas}. As luzes sem interruptor ficam com as últimas letras; as sem letra continuam sem.
    """
    comandos, soltas = _teclas_da_planta(itens)
    circuitos = {c: n for n, c in enumerate(ordenar_circuitos(i["circuito"] for i in itens))}

    def ordem(item):
        return (item["cota"], circuitos.get(item["circuito"], -1), -round(item["y"]), round(item["x"]), str(item["id"]))

    comandos.sort(key=lambda c: min((ordem(item), posicao) for item, posicao in c["teclas"]))
    livres, novas = _letras(), {i["id"]: [] for i in itens}
    for comando in comandos:
        comando["nova"] = next(livres)
        for luz in comando["luzes"]:
            novas[luz["id"]] = [comando["nova"]]
    grupos = {}
    for luz in sorted(soltas, key=ordem):  # as que tinham a mesma letra continuam juntas
        chave = (luz["letras"][0], luz["circuito"], luz["pavimento"])
        if chave not in grupos:
            grupos[chave] = next(livres)
        novas[luz["id"]] = [grupos[chave]]
    for item in (i for i in itens if i["secoes"]):  # as teclas na ordem delas
        novas[item["id"]] = [c["nova"] for _, c in sorted(
            ((p, c) for c in comandos for i, p in c["teclas"] if i is item), key=lambda par: par[0])]
    return novas


def separar_teclas(itens, ids):
    """Letra própria para cada tecla dos interruptores de ``ids`` (os selecionados, com as luzes): a que falta e a que se repete em outro comando.

    As luzes da tecla vão junto; o resto da planta não muda. Os itens são os de ``renumerar``.

    Returns:
        {id: letras novas}, só do que mudou.
    """
    comandos, _ = _teclas_da_planta(itens, ids)
    ocupadas = {letra for i in itens for letra in i["letras"]}
    novas = {i["id"]: list(i["letras"][:i["secoes"]] if i["secoes"] else i["letras"]) for i in itens}
    for comando in comandos:
        if not any(item["id"] in ids for item, _ in comando["teclas"]):
            continue
        if comando["letra"] and not any(c is not comando and c["letra"] == comando["letra"] for c in comandos):
            continue
        comando["letra"] = letra = proximo_comando(ocupadas)
        ocupadas.add(letra)
        for item, posicao in comando["teclas"]:
            novas[item["id"]][posicao:posicao + 1] = [letra]
        for luz in comando["luzes"]:
            novas[luz["id"]] = [letra]
    return {i["id"]: novas[i["id"]] for i in itens if novas[i["id"]] != i["letras"]}


def ordenar_circuitos(circuitos):
    """Circuitos sem repetição, com '2' antes de '10' e textos depois dos números."""
    def chave(numero):
        achado = re.match(r"\d+", numero)
        return (0, int(achado.group()), numero) if achado else (1, 0, numero)
    return sorted({str(c).strip() for c in circuitos if str(c).strip()}, key=chave)


def proximo_circuito(circuitos):
    """Número do próximo circuito: o maior número em uso mais um."""
    numeros = [int(c) for c in ordenar_circuitos(circuitos) if c.isdigit()]
    return str(max(numeros) + 1) if numeros else "1"


def texto_quadro(sigla, medidores=None, circuito=""):
    """Texto de identificação de um quadro ou medição na planta.

    Exemplos: 'QD1', 'CM · 12 medidores', 'QC · C8' (quadro alimentado pelo circuito 8).
    """
    partes = [str(sigla).strip()] if str(sigla).strip() else []
    if medidores and medidores > 1:
        partes.append(f"{medidores} medidores")
    if str(circuito).strip():
        partes.append(f"C{str(circuito).strip()}")
    return " · ".join(partes)


_FASES = {"F+N": 1, "F+F": 2, "3F": 3}
_CONDUTORES_INTERRUPTOR = {
    "Simples": "F+R",
    "Paralelo": "F+2R",
    "Intermediário": "4R",
    "Botão de campainha": "F+R",
    "Fotocélula": "F+N+R",  # o relé precisa de neutro para funcionar
}


def condutores_no_ponto(tipo, ligacao="F+N", comando="", tipo_interruptor="Simples", secoes=1):
    """Condutores que chegam à caixa, para a fiação dos pontos na planta.

    F = fase, N = neutro, T = terra, R = retorno. Exemplos: tomada 'F+N+T';
    chuveiro em duas fases '2F+T'; luminária comandada por interruptor 'R+N+T';
    interruptor simples 'F+R', paralelo 'F+2R' (fase ou retorno e os dois
    condutores entre os paralelos), intermediário '4R'; botão de campainha
    'F+R'; fotocélula 'F+N+R'.

    Args:
        tipo: 'ponto' ou 'interruptor'.
        ligacao: 'F+N', 'F+F' ou '3F' (pontos).
        comando: letra do interruptor que comanda o ponto; vazia se não houver.
        tipo_interruptor: Simples, Paralelo, Intermediário, Botão de campainha ou Fotocélula.
        secoes: interruptores na mesma caixa: a fase é uma só, e os retornos, os de cada seção ('F+3R').
    """
    if tipo == "interruptor":
        texto = _CONDUTORES_INTERRUPTOR.get(tipo_interruptor, "F+R")
        if secoes <= 1:
            return texto
        *outros, retornos = texto.split("+")
        return "+".join(outros + [f"{int(retornos[:-1] or 1) * secoes}R"])
    fases = _FASES.get(str(ligacao).strip(), 1)
    if str(comando).strip():  # a fase vai ao interruptor e volta como retorno
        partes = ["R"] + (["N"] if fases == 1 else ["F"] * (fases - 1))
    else:
        partes = (["F"] if fases == 1 else [f"{fases}F"]) + (["N"] if fases == 1 else [])
    return "+".join(partes + ["T"])


def texto_ponto(circuito="", comando="", potencia_va=None):
    """Texto de identificação de um ponto na planta.

    Exemplos: 'C1 · a · 100 VA' (luz), 'C2 · 600 VA' (tomada), 'C1 · a' (interruptor).
    Devolve '' quando não há nada a mostrar.
    """
    partes = []
    if str(circuito).strip():
        partes.append(f"C{str(circuito).strip()}")
    if str(comando).strip():
        partes.append(str(comando).strip().lower())
    if potencia_va:
        partes.append(f"{potencia_va:.0f} VA")
    return " · ".join(partes)
