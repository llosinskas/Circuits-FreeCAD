"""Rede de eletrodutos em planta: encaixe nas caixas, caminhos dos circuitos, fios e verticais.

Sem FreeCAD. Coordenadas e alturas em mm; comprimentos devolvidos em m.

Como a fiação é estimada:

- os eletrodutos desenhados formam uma rede (grafo); vértices a menos de
  ``TOLERANCIA_CONEXAO_MM`` são o mesmo nó, e um eletroduto que termina sobre
  o trecho de outro faz uma derivação em T;
- cada caixa (ponto, interruptor ou quadro) se liga ao nó mais próximo. Ela é a
  passagem: cada eletroduto que chega ou sai tem a própria vertical, da altura
  dele à da caixa, e o fio que passa por ela desce e sobe de volta; das caixas na
  mesma posição (a tomada embaixo do interruptor), o eletroduto entra na mais perto
  e outro liga as seguintes;
- cada circuito sai do quadro e percorre a união dos caminhos mais curtos até
  os seus pontos; fase vai até os pontos e interruptores, neutro e terra só
  até os pontos;
- cada letra de comando leva um retorno do interruptor até as luminárias, e
  dois condutores a mais entre interruptores paralelos e intermediários;
- cada ponta de fio ganha ``FOLGA_PONTA_MM`` de sobra para as ligações.
"""
import heapq
import math

from freecad.Circuits.core.identificacao import letras_do_comando, luz_do_interruptor
from freecad.Circuits.core.tables.eletrodutos import DIAMETROS_EXTERNOS

TOLERANCIA_ALTURA_MM = 10.0

TOLERANCIA_CONEXAO_MM = 50.0
TOLERANCIA_ENCAIXE_MM = 100.0  # padrão do parâmetro raio_encaixe do projeto
FOLGA_PONTA_MM = 300.0
FUNCOES = ("fase", "neutro", "terra", "retorno")


def distancia(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def projetar(ponto, a, b):
    """Projeção do ponto no trecho AB.

    Returns:
        (ponto projetado, posição t de 0 a 1 ao longo do trecho, distância até o trecho).
    """
    dx, dy = b[0] - a[0], b[1] - a[1]
    quadrado = dx * dx + dy * dy
    if quadrado == 0:
        return tuple(a), 0.0, distancia(ponto, a)
    t = max(0.0, min(1.0, ((ponto[0] - a[0]) * dx + (ponto[1] - a[1]) * dy) / quadrado))
    projetado = (a[0] + t * dx, a[1] + t * dy)
    return projetado, t, distancia(ponto, projetado)


def encaixar(pontos, caixas, tolerancia=TOLERANCIA_ENCAIXE_MM):
    """Puxa o traçado de um eletroduto para as caixas próximas.

    Um vértice a até ``tolerancia`` de uma caixa vai para cima dela; uma caixa
    a até ``tolerancia`` do meio de um trecho ganha um vértice novo nesse trecho.

    Args:
        pontos: vértices do eletroduto, (x, y), em ordem.
        caixas: posições (x, y) das caixas.
    Returns:
        (novos vértices, índices das caixas encaixadas, em ordem).
    """
    novos = [tuple(p) for p in pontos]
    usadas = set()
    for i, vertice in enumerate(novos):
        livres = [(distancia(vertice, caixa), j) for j, caixa in enumerate(caixas) if j not in usadas]
        if livres:
            d, j = min(livres)
            if d <= tolerancia:
                novos[i] = tuple(caixas[j])
                usadas.add(j)

    insercoes = {}
    for j, caixa in enumerate(caixas):
        if j in usadas:
            continue
        melhor = None
        for i in range(len(novos) - 1):
            _, t, d = projetar(caixa, novos[i], novos[i + 1])
            if 0 < t < 1 and d <= tolerancia and (melhor is None or d < melhor[2]):
                melhor = (i, t, d)
        if melhor is not None:
            insercoes.setdefault(melhor[0], []).append((melhor[1], j))
            usadas.add(j)

    resultado = []
    for i, vertice in enumerate(novos):
        resultado.append(vertice)
        resultado += [tuple(caixas[j]) for _, j in sorted(insercoes.get(i, []))]
    return resultado, sorted(usadas)


class Rede:
    """Grafo dos eletrodutos: nós nos vértices, arestas nos trechos, peso = comprimento [mm]."""

    def __init__(self, tolerancia=TOLERANCIA_CONEXAO_MM):
        self.tolerancia = tolerancia
        self.nos = []
        self.altura = []
        self.diametro = []
        self.vizinhos = []
        self.chegando = []  # (altura, diâmetro) de cada eletroduto com vértice no nó
        self.dono = {}  # {frozenset(nó, nó): (nome, tipo)} de cada trecho, quando o caminho tem ``nome``
        self.diametro_aresta = {}  # {frozenset(nó, nó): diâmetro do caminho do trecho}
        self.altura_aresta = {}  # {frozenset(nó, nó): altura do caminho do trecho}
        self.ordem_aresta = {}  # {frozenset(nó, nó): (caminho, trecho)}: ordem em que foi desenhado
        self.pavimento = []  # pavimento de cada nó (None: sem pavimento, junta-se com qualquer um)
        self.verticais = set()  # arestas das ligações entre pavimentos (subidas)

    @classmethod
    def construir(cls, caminhos, tolerancia=TOLERANCIA_CONEXAO_MM, ligacoes=()):
        """Monta a rede.

        Args:
            caminhos: dicionários com ``pontos`` [(x, y)], ``altura`` [mm] e ``diametro``;
                opcionalmente ``nome`` (dono dos trechos, em ``dono``), ``largura`` [mm],
                que faz do caminho uma eletrocalha: a ponta de eletroduto a até meia
                largura (mais a tolerância) da linha de centro dela se liga a ela por um
                trecho do próprio eletroduto (a saída na borda), e ``pavimento``: os nós
                só se juntam com os do mesmo pavimento (vários pavimentos numa rede só).
            ligacoes: subidas entre pavimentos: {``nome``, ``tipo`` ('eletroduto' ou 'bandeja'),
                ``pontos`` [(pavimento, (x, y), altura)] de baixo para cima e ``comprimentos``
                [mm] entre eles}. Cada ponto entra no nó do pavimento que estiver ali (também no
                meio de um trecho, como derivação) ou num nó novo, e os pontos seguidos são
                ligados por uma aresta vertical com o comprimento dado.
        """
        rede = cls(tolerancia)
        indices = [[rede._no(p, c["altura"], c.get("diametro", ""), c.get("pavimento")) for p in c["pontos"]]
                   for c in caminhos]
        nos_das_ligacoes = [[rede._no(ponto, altura, "", pavimento, chegando=False)
                             for pavimento, ponto, altura in ligacao["pontos"]] for ligacao in ligacoes]
        saidas = rede._saidas_nas_bandejas(caminhos, indices)
        for ordem, (caminho, sequencia) in enumerate(zip(caminhos, indices)):
            dono = (caminho["nome"], "bandeja" if caminho.get("largura") else "eletroduto") \
                if caminho.get("nome") else None
            for trecho, (a, b) in enumerate(zip(sequencia, sequencia[1:])):
                if a != b:
                    rede._ligar_trecho(a, b, dono, float(caminho["altura"]), (ordem, trecho),
                                       str(caminho.get("diametro", "")) if not caminho.get("largura") else "")
        for ponta, no, dono in saidas:
            if ponta != no and no not in rede.vizinhos[ponta]:
                comprimento = distancia(rede.nos[ponta], rede.nos[no])
                rede.vizinhos[ponta][no] = rede.vizinhos[no][ponta] = comprimento
                if dono:
                    rede.dono[frozenset((ponta, no))] = dono
        for ligacao, nos in zip(ligacoes, nos_das_ligacoes):
            dono = (ligacao["nome"], ligacao.get("tipo", "eletroduto")) if ligacao.get("nome") else None
            for (a, b), comprimento in zip(zip(nos, nos[1:]), ligacao["comprimentos"]):
                if a == b:
                    continue
                rede.vizinhos[a][b] = rede.vizinhos[b][a] = max(float(comprimento), 1.0)
                rede.verticais.add(frozenset((a, b)))
                if dono:
                    rede.dono[frozenset((a, b))] = dono
        return rede

    def _saidas_nas_bandejas(self, caminhos, indices):
        """Nós na linha de centro das eletrocalhas para as pontas de eletroduto que chegam na borda delas."""
        bandejas = [c for c in caminhos if c.get("largura")]
        if not bandejas:
            return []
        saidas = []
        for caminho, sequencia in zip(caminhos, indices):
            if caminho.get("largura") or not sequencia:
                continue
            dono = (caminho["nome"], "eletroduto") if caminho.get("nome") else None
            for ponta in {sequencia[0], sequencia[-1]}:
                melhor = None
                for bandeja in bandejas:
                    if bandeja.get("pavimento") != caminho.get("pavimento"):
                        continue
                    alcance = float(bandeja["largura"]) / 2.0 + self.tolerancia
                    for a, b in zip(bandeja["pontos"], bandeja["pontos"][1:]):
                        projecao, t, d = projetar(self.nos[ponta], a, b)
                        if 0 <= t <= 1 and d <= alcance and (melhor is None or d < melhor[0]):
                            melhor = (d, projecao, bandeja)
                if melhor is not None and melhor[0] > self.tolerancia:
                    no = self._no(melhor[1], melhor[2]["altura"], "", melhor[2].get("pavimento"))
                    saidas.append((ponta, no, dono))
        return saidas

    def _mesmo_pavimento(self, indice, pavimento):
        return self.pavimento[indice] is None or pavimento is None or self.pavimento[indice] == pavimento

    def _no(self, ponto, altura, diametro, pavimento=None, chegando=True):
        """Nó a até a tolerância do ponto, no mesmo pavimento, ou um novo. ``chegando`` False (a ponta de
        uma subida) não conta a altura no nó: a vertical já é a própria subida, não uma transição."""
        for indice, existente in enumerate(self.nos):
            if self._mesmo_pavimento(indice, pavimento) and distancia(ponto, existente) <= self.tolerancia:
                if chegando:
                    self.chegando[indice].append((float(altura), str(diametro)))
                return indice
        self.nos.append(tuple(ponto))
        self.altura.append(float(altura))
        self.diametro.append(str(diametro))
        self.vizinhos.append({})
        self.chegando.append([(float(altura), str(diametro))])
        self.pavimento.append(pavimento)
        return len(self.nos) - 1

    def eletrodutos_no_no(self, no):
        """[(altura, diâmetro)] de cada eletroduto que chega ou sai do nó, com a dele; sem nenhum
        (só uma subida entre pavimentos ou uma eletrocalha), a do próprio nó."""
        arestas = [frozenset((no, vizinho)) for vizinho in self.vizinhos[no]]
        chegam = [(self.altura_aresta[a], self.diametro_aresta[a]) for a in arestas if self.diametro_aresta.get(a)]
        return chegam or [(self.altura[no], self.diametro[no])]

    def transicoes(self, distancias=None, com_caixa=()):
        """Nós onde chegam eletrodutos de alturas diferentes (ex.: do teto para o piso).

        Args:
            distancias: {nó: distância pela rede até o quadro mais perto}, para o sentido.
            com_caixa: nós com caixa: ficam de fora, porque cada eletroduto vai até a caixa.
        Returns:
            Lista de {'x', 'y', 'de', 'ate' [mm], 'comprimento' [m], 'diametro', 'sentido'}:
            a vertical entre a menor e a maior altura, no maior diâmetro que chega, e o
            sentido de ``sentido_no_no``.
        """
        resultado = []
        for indice, ((x, y), chegando) in enumerate(zip(self.nos, self.chegando)):
            if indice in com_caixa:
                continue
            alturas = [altura for altura, _ in chegando]
            if max(alturas) - min(alturas) <= TOLERANCIA_ALTURA_MM:
                continue
            diametro = max((d for _, d in chegando), key=lambda d: DIAMETROS_EXTERNOS.get(d, 0.0))
            transicao = {"x": float(x), "y": float(y), "de": min(alturas), "ate": max(alturas),
                         "comprimento": round((max(alturas) - min(alturas)) / 1000.0, 2), "diametro": diametro,
                         "sentido": self.sentido_no_no(indice, distancias)}
            if self.pavimento[indice] is not None:
                transicao["pavimento"] = self.pavimento[indice]
            resultado.append(transicao)
        return resultado

    def sentido_no_no(self, no, distancias=None):
        """'desce', 'sobe' ou 'sobe_desce': para onde o eletroduto vai, seguindo o caminho.

        O trecho de chegada é o que vem do quadro pela rede (``distancias``); sem quadro
        que chegue ao nó, o desenhado primeiro (a ordem dos caminhos e dos trechos, como os
        lances de um mesmo eletroduto). Se todos os outros trechos estão mais baixos que o
        de chegada, desce; mais altos, sobe; uns e outros, sobe_desce.
        """
        trechos = [(vizinho, frozenset((no, vizinho))) for vizinho in self.vizinhos[no]]
        trechos = [(v, a) for v, a in trechos if a in self.altura_aresta]
        if len(trechos) < 2:
            return "sobe_desce"
        if distancias and no in distancias and all(v in distancias for v, _ in trechos):
            chegada = min(trechos, key=lambda t: distancias[t[0]])
        else:
            chegada = min(trechos, key=lambda t: self.ordem_aresta[t[1]])
        altura = self.altura_aresta[chegada[1]]
        outras = [self.altura_aresta[a] for v, a in trechos if a != chegada[1]
                  and abs(self.altura_aresta[a] - altura) > TOLERANCIA_ALTURA_MM]
        if outras and all(h < altura for h in outras):
            return "desce"
        if outras and all(h > altura for h in outras):
            return "sobe"
        return "sobe_desce"

    def _ligar_trecho(self, a, b, dono=None, altura=None, ordem=None, diametro=""):
        """Liga A a B passando pelos nós que caem sobre o trecho (derivações em T)."""
        meio = []
        for k, ponto in enumerate(self.nos):
            if k in (a, b) or not self._mesmo_pavimento(k, self.pavimento[a]):
                continue
            _, t, d = projetar(ponto, self.nos[a], self.nos[b])
            if 0 < t < 1 and d <= self.tolerancia:
                meio.append((t, k))
        sequencia = [a] + [k for _, k in sorted(meio)] + [b]
        for u, v in zip(sequencia, sequencia[1:]):
            comprimento = distancia(self.nos[u], self.nos[v])
            self.vizinhos[u][v] = comprimento
            self.vizinhos[v][u] = comprimento
            if dono:
                self.dono[frozenset((u, v))] = dono
            if altura is not None:
                self.altura_aresta[frozenset((u, v))] = altura
                self.ordem_aresta[frozenset((u, v))] = ordem
                self.diametro_aresta[frozenset((u, v))] = diametro

    def no_mais_proximo(self, ponto, pavimento=None):
        """Nó a até a tolerância do ponto (no pavimento, se dado), ou None."""
        candidatos = [(distancia(ponto, no), i) for i, no in enumerate(self.nos) if self._mesmo_pavimento(i, pavimento)]
        if not candidatos:
            return None
        d, indice = min(candidatos)
        return indice if d <= self.tolerancia else None

    def distancias(self, origem):
        """Caminhos mais curtos a partir da origem (Dijkstra): (distância por nó, nó anterior)."""
        dist, anterior = {origem: 0.0}, {}
        fila = [(0.0, origem)]
        while fila:
            atual, no = heapq.heappop(fila)
            if atual > dist[no]:
                continue
            for vizinho, peso in self.vizinhos[no].items():
                novo = atual + peso
                if novo < dist.get(vizinho, math.inf):
                    dist[vizinho], anterior[vizinho] = novo, no
                    heapq.heappush(fila, (novo, vizinho))
        return dist, anterior

    def arvore(self, origem, destinos):
        """União dos caminhos mais curtos da origem até os destinos.

        Returns:
            (comprimento horizontal [mm], destinos sem caminho).
        """
        comprimento, sem_caminho, _ = self.arvore_com_arestas(origem, destinos)
        return comprimento, sem_caminho

    def arvore_com_arestas(self, origem, destinos):
        """Como ``arvore``, e também as arestas usadas (conjuntos {nó, nó})."""
        dist, anterior = self.distancias(origem)
        arestas, sem_caminho = set(), []
        for destino in destinos:
            if destino not in dist:
                sem_caminho.append(destino)
                continue
            no = destino
            while no != origem:
                arestas.add(frozenset((no, anterior[no])))
                no = anterior[no]
        comprimento = sum(self.vizinhos[a][b] for a, b in (tuple(aresta) for aresta in arestas))
        return comprimento, sem_caminho, arestas

    def rota(self, origem, destino, anterior=None):
        """Donos dos trechos, em ordem, da origem ao destino pelo caminho mais curto.

        Returns:
            Lista de (nome, tipo) sem repetições seguidas; None se não há caminho.
        """
        if anterior is None:
            _, anterior = self.distancias(origem)
        if destino != origem and destino not in anterior:
            return None
        donos, no = [], destino
        while no != origem:
            dono = self.dono.get(frozenset((no, anterior[no])))
            if dono and (not donos or donos[-1] != dono):
                donos.append(dono)
            no = anterior[no]
        return donos[::-1]


def comprimentos_entre(caminhos, pontas, passagens=(), ligacoes=()):
    """Comprimento [m] pela rede entre cada par de pontas (quadros e medidores), com as verticais do caminho.

    Args:
        caminhos: como em ``Rede.construir``.
        pontas: dicionários com ``id``, ``x``, ``y``, ``altura`` [mm] e ``pavimento``.
        passagens: outras caixas, por onde o cabo desce e sobe ao passar (``x``, ``y``, ``altura``, ``pavimento``).
        ligacoes: subidas entre pavimentos, como em ``Rede.construir``.
    Returns:
        {(id, id): metros} nos dois sentidos, só dos pares ligados.
    """
    rede = Rede.construir(caminhos, ligacoes=ligacoes)
    varios = bool(ligacoes)

    def no_de(caixa):
        return rede.no_mais_proximo((caixa["x"], caixa["y"]), caixa.get("pavimento") if varios else None)

    nos = {}
    for ponta in pontas:
        no = no_de(ponta)
        if no is not None:
            nos[ponta["id"]] = (no, float(ponta["altura"]))
    alturas = {}
    for caixa in list(pontas) + list(passagens):
        no = no_de(caixa)
        if no is not None:
            alturas.setdefault(no, []).append(float(caixa["altura"]))

    resultado = {}
    for a, (origem, altura_a) in nos.items():
        dist, anterior = rede.distancias(origem)
        for b, (destino, altura_b) in nos.items():
            if a == b or destino not in dist:
                continue
            vertical, altura, no = 0.0, altura_b, destino
            while no != origem:
                aresta = frozenset((no, anterior[no]))
                chega = rede.altura_aresta.get(aresta, rede.altura[no])
                caixas = alturas.get(no, ()) if no != destino else ()
                vertical += min((abs(altura - h) + abs(h - chega) for h in caixas), default=abs(altura - chega))
                no = anterior[no]
                # a subida já é a vertical: do outro lado, o cabo sai na altura de lá
                altura = rede.altura_aresta.get(aresta, rede.altura[no])
            vertical += abs(altura - altura_a)
            resultado[(a, b)] = (dist[destino] + vertical) / 1000.0
    return resultado


def _rotulo_condutores(fases, neutro, terra):
    """Condutores do circuito, como 'F+N+T' ou 'F+F+F+T'."""
    return "+".join(["F"] * fases + (["N"] if neutro else []) + (["T"] if terra else []))


def analisar(caminhos, caixas, info_circuito, folga=FOLGA_PONTA_MM, tolerancia=TOLERANCIA_CONEXAO_MM, ligacoes=()):
    """Fios por seção e função, fiação por circuito e verticais de um pavimento (ou de vários,
    ligados por subidas: ``ligacoes`` de ``Rede.construir``, com ``pavimento`` nos caminhos e nas caixas).

    Args:
        caminhos: eletrodutos, como em ``Rede.construir``.
        caixas: dicionários com ``id``, ``nome``, ``x``, ``y``, ``altura`` [mm] e
            ``tipo`` ('ponto', 'interruptor' ou 'quadro'). Pontos e interruptores
            têm ``circuito`` e ``comando``, e os pontos ``quadro`` (referência ao
            quadro, ou vazio para o mais próximo pela rede). Quadros têm ``refs``,
            os nomes pelos quais podem ser referidos.
        info_circuito: função (caixa do quadro, número do circuito, caixas do circuito)
            que devolve {'secao': mm², 'fases': 1 a 3, 'neutro': bool, 'terra': bool}.
    Returns:
        dict com ``fios`` {(seção, função): m}, ``circuitos`` (lista), ``verticais``
        (lista), ``avisos`` (textos), ``trechos`` (cada trecho com dono: ``dono``,
        ``tipo`` 'eletroduto' ou 'bandeja', ``de`` e ``ate`` (x, y), ``comprimento`` [m] e ``condutores``
        [{'secao', 'funcao', 'circuito'}] que passam nele) e ``rotas`` (por circuito:
        ``quadro``, ``circuito``, ``infraestrutura`` [(nome, tipo)] do quadro aos pontos,
        em ordem, e ``por_ponto`` {nome do ponto: [(nome, tipo)]}). Com ``ligacoes``, também
        ``fios_por_pavimento`` (os fios de cada circuito no pavimento do quadro dele), o ``pavimento``
        de cada trecho (os da subida com ``vertical``), transição, circuito e rota.
    """
    rede = Rede.construir(caminhos, tolerancia, ligacoes)
    varios_pavimentos = bool(ligacoes)
    ligadas, verticais, avisos = {}, [], []
    no_no = {}  # {nó: caixas nele}
    for caixa in caixas:
        no = rede.no_mais_proximo((caixa["x"], caixa["y"]), caixa.get("pavimento") if varios_pavimentos else None)
        if no is None:
            if caixa["tipo"] != "quadro" and (caixa.get("circuito") or caixa.get("comando")):
                avisos.append(f"{caixa['nome']}: sem eletroduto chegando na caixa.")
            continue
        no_no.setdefault(no, []).append(caixa)

    def vertical_ate(caixa, altura, diametro):
        if abs(altura - caixa["altura"]) > 1:
            verticais.append({
                "pavimento": caixa.get("pavimento", ""),
                "caixa": caixa["nome"],
                "x": caixa["x"],
                "y": caixa["y"],
                "circuito": str(caixa.get("circuito", "")),
                "altura_eletroduto": float(altura),
                "altura_caixa": float(caixa["altura"]),
                "comprimento": abs(altura - caixa["altura"]) / 1000.0,
                "sentido": "descida" if caixa["altura"] < altura else "subida",
                "diametro": diametro,
            })

    alturas_no_no = {no: [float(c["altura"]) for c in do_no] for no, do_no in no_no.items()}
    for no, do_no in no_no.items():
        chegam = rede.eletrodutos_no_no(no)
        for altura, diametro in chegam:
            vertical_ate(min(do_no, key=lambda c: abs(c["altura"] - altura)), altura, diametro)
        maior = max((d for _, d in chegam), key=lambda d: DIAMETROS_EXTERNOS.get(d, 0.0))
        empilhadas = sorted(do_no, key=lambda c: -c["altura"])
        for cima, baixo in zip(empilhadas, empilhadas[1:]):  # o tubo entre as caixas na mesma posição
            vertical_ate(baixo, float(cima["altura"]), maior)
        # a caixa por onde a fiação entra no nó; as outras ficam a mais esta distância
        entrada = min(alturas_no_no[no], key=lambda h: abs(h - chegam[0][0]))
        for caixa in do_no:
            ligadas[caixa["id"]] = (no, abs(caixa["altura"] - entrada))

    def nas_caixas(arestas):
        """Descidas e subidas [mm] de um condutor nas caixas das pontas de cada trecho."""
        total = 0.0
        for aresta in arestas:
            for no in aresta:
                if no in alturas_no_no:
                    altura = rede.altura_aresta.get(aresta, rede.altura[no])
                    total += min(abs(altura - h) for h in alturas_no_no[no])
        return total

    quadros = [c for c in caixas if c["tipo"] == "quadro" and c["id"] in ligadas]
    fios, circuitos, fios_por_pavimento = {}, [], {}

    def somar(secao, funcao, metros, pavimento=""):
        if metros > 0:
            fios[(float(secao), funcao)] = fios.get((float(secao), funcao), 0.0) + metros
            do_pav = fios_por_pavimento.setdefault(pavimento or "", {})
            do_pav[(float(secao), funcao)] = do_pav.get((float(secao), funcao), 0.0) + metros

    def quadro_de(caixa):
        referencia = str(caixa.get("quadro", "")).strip()
        if referencia:
            return next((q for q in quadros if referencia in q.get("refs", ())), None)
        if caixa["tipo"] == "interruptor":  # ele não informa o quadro: é o da luz que ele comanda
            luz = luz_do_interruptor(caixa, [c for c in caixas if c["id"] in ligadas])
            if luz:
                return quadro_de(luz)
        dist, _ = rede.distancias(ligadas[caixa["id"]][0])
        alcancaveis = [(dist[ligadas[q["id"]][0]], q["id"]) for q in quadros if ligadas[q["id"]][0] in dist]
        if not alcancaveis:
            return None
        return next(q for q in quadros if q["id"] == min(alcancaveis)[1])

    def mais_longe(origem, membros):
        """Do quadro ao ponto mais distante pela rede [m], com as descidas e subidas nas caixas do caminho."""
        no_origem, vertical_origem = ligadas[origem["id"]]
        dist, anterior = rede.distancias(no_origem)
        trechos = []
        for no, vertical in (ligadas[m["id"]] for m in membros):
            if no in dist:
                caminho, atual = [], no
                while atual != no_origem:
                    caminho.append(frozenset((atual, anterior[atual])))
                    atual = anterior[atual]
                trechos.append(dist[no] + vertical + nas_caixas(caminho))
        return (max(trechos) + vertical_origem) / 1000.0 if trechos else 0.0

    por_aresta = {}

    def passar(arestas, secao, funcao, circuito, quantidade=1, **extra):
        """Registra ``quantidade`` condutores nos trechos das arestas (``extra``: o comando do retorno)."""
        for aresta in arestas:
            por_aresta.setdefault(aresta, []).extend(
                dict({"secao": float(secao), "funcao": funcao, "circuito": circuito}, **extra)
                for _ in range(quantidade))

    def lance(origem, membros):
        """Comprimento de um condutor [m] da origem até todos os membros, com verticais e folgas.

        Returns:
            (total [m], horizontal [m], membros sem caminho, arestas usadas).
        """
        no_origem, vertical_origem = ligadas[origem["id"]]
        horizontal, sem_caminho, arestas = rede.arvore_com_arestas(no_origem, [ligadas[m["id"]][0] for m in membros])
        alcancados = [m for m in membros if ligadas[m["id"]][0] not in sem_caminho]
        total = horizontal + nas_caixas(arestas) + vertical_origem + sum(ligadas[m["id"]][1] for m in alcancados)
        total += folga * (len(alcancados) + 1)
        return total / 1000.0, horizontal / 1000.0, [m for m in membros if m not in alcancados], arestas

    grupos, info_por_circuito = {}, {}
    for caixa in caixas:
        if caixa["tipo"] == "quadro" or caixa["id"] not in ligadas or not str(caixa.get("circuito", "")).strip():
            continue
        quadro = quadro_de(caixa)
        if quadro is None:
            avisos.append(f"{caixa['nome']}: nenhum quadro ligado pela rede ao circuito {caixa['circuito']}.")
            continue
        grupos.setdefault((quadro["id"], str(caixa["circuito"]).strip()), []).append(caixa)

    arestas_por_circuito, circuitos_por_aresta = {}, {}
    for (quadro_id, numero), membros in grupos.items():
        quadro = next(q for q in quadros if q["id"] == quadro_id)
        _, _, arestas = rede.arvore_com_arestas(ligadas[quadro["id"]][0], [ligadas[m["id"]][0] for m in membros])
        arestas_por_circuito[(quadro_id, numero)] = arestas
        for aresta in arestas:
            circuitos_por_aresta[aresta] = circuitos_por_aresta.get(aresta, 0) + 1

    varios_quadros = len({quadro_id for quadro_id, _ in grupos}) > 1
    rotas, rotulo_por_circuito = [], {}
    for (quadro_id, numero), membros in sorted(grupos.items(), key=lambda item: (item[0][0], item[0][1])):
        quadro = next(q for q in quadros if q["id"] == quadro_id)
        rotulo = (f"{quadro['nome']} " if varios_quadros else "") + (f"C{numero}" if numero.isdigit() else numero)
        # na planta sai só o número; o rótulo com o quadro separa os circuitos de mesmo número
        nome = {"numero": f"C{numero}" if numero.isdigit() else numero} if varios_quadros else {}
        rotulo_por_circuito[(quadro_id, numero)] = rotulo, nome
        info = info_circuito(quadro, numero, membros)
        pontos = [m for m in membros if m["tipo"] != "interruptor"] or membros
        fase, trajeto, sem_caminho, arestas_fase = lance(quadro, membros)
        neutro_terra, _, _, arestas_pontos = lance(quadro, pontos)
        avisos += [f"{m['nome']}: a rede não chega até ele a partir de {quadro['nome']}." for m in sem_caminho]
        pav_quadro = quadro.get("pavimento", "")
        somar(info["secao"], "fase", fase * info["fases"], pav_quadro)
        passar(arestas_fase, info["secao"], "fase", rotulo, info["fases"], **nome)
        if info["neutro"]:
            somar(info["secao"], "neutro", neutro_terra, pav_quadro)
            passar(arestas_pontos, info["secao"], "neutro", rotulo, **nome)
        if info["terra"]:
            somar(info["secao"], "terra", neutro_terra, pav_quadro)
            passar(arestas_pontos, info["secao"], "terra", rotulo, **nome)
        info_por_circuito[(quadro_id, numero)] = info
        _, anterior = rede.distancias(ligadas[quadro["id"]][0])
        por_ponto, ordem = {}, []
        for membro in membros:
            trajeto_membro = rede.rota(ligadas[quadro["id"]][0], ligadas[membro["id"]][0], anterior)
            if trajeto_membro is None:
                continue
            por_ponto[membro["nome"]] = trajeto_membro
            ordem += [dono for dono in trajeto_membro if dono not in ordem]
        rotas.append({"quadro": quadro["nome"], "circuito": numero, "rotulo": rotulo, "infraestrutura": ordem,
                      "por_ponto": por_ponto})
        if varios_pavimentos:
            rotas[-1]["pavimento"] = pav_quadro
        total = fase * info["fases"] + neutro_terra * (int(info["neutro"]) + int(info["terra"]))
        circuitos.append({
            "quadro": quadro["nome"],
            "circuito": numero,
            "secao": float(info["secao"]),
            "pontos": len(membros),
            "condutores": _rotulo_condutores(info["fases"], info["neutro"], info["terra"]),
            "trajeto": round(trajeto, 2),
            "comprimento": round(mais_longe(quadro, pontos), 2),
            "agrupados": max((circuitos_por_aresta[a] for a in arestas_por_circuito[(quadro_id, numero)]), default=1),
            "fio": round(total, 2),
        })
        if varios_pavimentos:
            circuitos[-1]["pavimento"] = pav_quadro

    # Retornos: um por letra de comando, do primeiro interruptor até as luminárias.
    comandos = {}
    for caixa in caixas:
        if caixa["id"] in ligadas and caixa["tipo"] in ("ponto", "interruptor"):
            for letra in letras_do_comando(caixa.get("comando", "")):  # várias no interruptor de mais de uma seção
                comandos.setdefault((caixa.get("pavimento", ""), letra), []).append(caixa)
    for (_, letra), membros in sorted(comandos.items()):
        interruptores = [m for m in membros if m["tipo"] == "interruptor"]
        luzes = [m for m in membros if m["tipo"] == "ponto"]
        if not interruptores or not luzes:
            continue
        secao, rotulo, nome = 1.5, "", {}
        for luz in luzes:
            quadro = quadro_de(luz) if str(luz.get("circuito", "")).strip() else None
            info = info_por_circuito.get((quadro["id"], str(luz["circuito"]).strip())) if quadro else None
            if info:
                secao = info["secao"]
                rotulo, nome = rotulo_por_circuito[(quadro["id"], str(luz["circuito"]).strip())]
                break
        retorno, _, _, arestas = lance(interruptores[0], interruptores[1:] + luzes)
        pav_comando = interruptores[0].get("pavimento", "")
        somar(secao, "retorno", retorno, pav_comando)
        passar(arestas, secao, "retorno", rotulo, comando=letra, **nome)
        if len(interruptores) > 1:  # paralelo e intermediário: dois condutores entre os interruptores
            entre, _, _, arestas = lance(interruptores[0], interruptores[1:])
            somar(secao, "retorno", 2 * entre, pav_comando)
            passar(arestas, secao, "retorno", rotulo, 2, comando=letra, **nome)

    trechos = [
        {"dono": dono[0], "tipo": dono[1], "comprimento": round(rede.vizinhos[a][b] / 1000.0, 3),
         "condutores": por_aresta.get(aresta, []), "de": tuple(rede.nos[a]), "ate": tuple(rede.nos[b])}
        for aresta, dono in rede.dono.items() for a, b in [tuple(aresta)]
    ]
    if varios_pavimentos:
        for trecho, aresta in zip(trechos, rede.dono):
            a, b = tuple(aresta)
            trecho["pavimento"] = rede.pavimento[a] if rede.pavimento[a] is not None else ""
            if aresta in rede.verticais:  # a subida: liga dois pavimentos, sem posição em planta própria
                trecho["vertical"] = True
    distancias = {}
    for quadro in quadros:  # distância de cada nó ao quadro mais perto, para o sentido das transições
        for no, d in rede.distancias(ligadas[quadro["id"]][0])[0].items():
            distancias[no] = min(d, distancias.get(no, math.inf))
    resultado = {"fios": fios, "circuitos": circuitos, "verticais": verticais, "avisos": avisos,
                 "transicoes": rede.transicoes(distancias, com_caixa=set(alturas_no_no)), "trechos": trechos, "rotas": rotas}
    if varios_pavimentos:
        resultado["fios_por_pavimento"] = fios_por_pavimento
    return resultado


def juntar(resultados):
    """Soma os resultados de vários pavimentos.

    ``fios_por_pavimento`` guarda os fios de cada um, pela chave ``pavimento``
    do resultado ('' quando não informada).
    """
    total = {"fios": {}, "circuitos": [], "verticais": [], "avisos": [], "fios_por_pavimento": {}, "transicoes": [],
             "trechos": [], "rotas": []}
    for resultado in resultados:
        pavimento = resultado.get("pavimento", "")
        por_pav = resultado.get("fios_por_pavimento") or {pavimento: resultado["fios"]}  # vários pavimentos juntos
        for pav, fios in por_pav.items():
            do_pav = total["fios_por_pavimento"].setdefault(pav, {})
            for chave, metros in fios.items():
                do_pav[chave] = do_pav.get(chave, 0.0) + metros
        for chave, metros in resultado["fios"].items():
            total["fios"][chave] = total["fios"].get(chave, 0.0) + metros
        for campo in ("circuitos", "verticais", "avisos"):
            total[campo] += resultado[campo]
        # o pavimento do resultado vale para o que não traz o próprio (análise de um pavimento só)
        total["transicoes"] += [dict({"pavimento": pavimento}, **t) for t in resultado.get("transicoes", [])]
        total["trechos"] += [dict({"pavimento": pavimento}, **t) for t in resultado.get("trechos", [])]
        total["rotas"] += [dict({"pavimento": pavimento}, **r) for r in resultado.get("rotas", [])]
    return total
