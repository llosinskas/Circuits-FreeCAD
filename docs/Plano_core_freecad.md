# Plano: melhorias no núcleo do FreeCAD

Atualizado em 28/12/2026. O que dá para melhorar no próprio FreeCAD, a partir dos gargalos que a
bancada encontrou. São duas frentes: **o desenho pela placa de vídeo (GPU)**, com os protótipos da bancada
como prova, e **os pontos pequenos**, que rendem correções aceitas logo. Código conferido no `main` do
FreeCAD (27 e 28/12/2026); tempos medidos no 1.0.0, no 1.1.3 e no 26.3.0, sem placa de vídeo. Nada foi
compilado nem alterado no FreeCAD ainda.

## Antes de tudo: as regras deles

O FreeCAD tem uma [política de IA](https://github.com/FreeCAD/FreeCAD/blob/main/AI_POLICY.md):

- quem contribui precisa **entender, revisar e testar** o código e responder por ele;
- título, descrição, mensagens de commit e respostas são **escritos por você**, não pela IA;
- o uso de IA é **declarado** no PR e no commit (`Assisted-by:`);
- PR com código claramente gerado por IA é recusado, e para novos contribuidores o uso é tolerado, mas desencorajado.

A divisão do trabalho fica assim: a IA mede, acha a causa, explica o código e prepara testes e
protótipos; você decide, escreve a versão final, testa no seu computador e conversa com eles. Cada PR
resolve **um** problema, pequeno, com a issue antes.

## Frente 1: desenhar pela placa de vídeo

### O que os protótipos mostraram
Os dois leem o documento e desenham numa janela própria, sem mexer no FreeCAD.

| | Desenho do FreeCAD | Protótipo na GPU |
|---|---|---|
| Modelo 3D (192 pontos, 1526 objetos) | 148 a 183 ms por quadro | 52 a 58 ms, 0,6 ms do processador |
| Folha A1 do TechDraw (planta, quantitativo ou corte) | 127 a 215 ms por quadro | 12 a 47 ms, 0,5 a 0,8 ms do processador |
| Abrir uma folha vazia com carimbo | 0,6 a 0,9 s | 0,02 s |

Nestas medidas a "placa" era o próprio processador imitando uma (Vulkan por software). O número que vale para
um computador com placa é a coluna do processador: menos de 1 ms por quadro. **Falta medir no seu Windows**
com o botão **Comparar** das duas janelas.

### Por que o desenho atual é lento
- **Vista 3D (Coin3D):** percorre os nós de cada objeto a cada quadro, cerca de 25 por objeto, e chama a placa
  muitas vezes. O protótipo junta tudo em três blocos e chama quatro vezes.
- **Folha (TechDraw):** é uma `QGraphicsView`. Em `src/Mod/TechDraw/Gui/QGVPage.cpp`, `setRenderer` usa
  `FullViewportUpdate`: cada movimento redesenha a janela inteira, item por item, no processador, e as vistas
  usam `NoCache` (`QGIView.cpp`). Há uma opção OpenGL no código, desligada com o comentário "gives rotten
  quality".

### Qual tecnologia usar no núcleo
| Opção | A favor | Contra |
|---|---|---|
| **QRhi / `QRhiWidget` do Qt 6** (C++) | Já vem no Qt que o FreeCAD usa (6.12 no `main`); DirectX, Vulkan, Metal e OpenGL; nenhuma dependência nova; convive com os outros painéis | O Qt promete menos estabilidade para essa parte da API; só Qt 6.7 em diante |
| wgpu (Rust), pela API em C | É o que os protótipos usam; API estável entre plataformas | Dependência nova e grande, com Rust na compilação de todos os sistemas: difícil de aceitarem |
| Continuar no OpenGL do Coin3D | Nada muda | O gargalo fica |

**Recomendação:** wgpu nos protótipos da bancada e **QRhi na proposta para o núcleo**. A parte que importa não é a
linguagem, é a forma: poucos blocos na placa, a câmera como uma matriz e a seleção como um estado por objeto.
Isso passa quase igual de um para o outro.

### Etapas
| Etapa | O que fazer | Pronto quando |
|---|---|---|
| G0 | Protótipos na bancada: *Vista GPU* e *Folha GPU* | **Feito**, com inserção, snaps, mover, seleção de faces e a navegação do FreeCAD (com o cubo) na *Vista GPU*. Falta medir com placa de vídeo |
| G1 | Medir em três computadores (placa integrada, dedicada e um antigo), com o mesmo projeto | Tabela com os tempos e os defeitos de cada um |
| G2 | Conversar antes de codificar: levar as medidas e a proposta ao fórum e ouvir os mantenedores | Eles dizem se querem, e por onde começar |
| G3 | **Folha do TechDraw primeiro:** um modo de visualização em QRhi, opcional, ao lado do atual | A mesma folha nos dois, igual ao PDF, e a página abre e se move sem travar |
| G4 | Editar na folha da GPU: mover vistas, cotas, hachuras | O modo atual só é necessário para exportar |
| G5 | Vista 3D: uma vista em QRhi só para navegar, ligada por preferência | Projetos pesados giram sem travar; a edição continua no Coin3D |
| G6 | Seleção de faces e arestas, transparência ordenada, cortes, sombras | Só se o G5 for aceito |

A folha vem antes da vista 3D porque é menor (só 2D), tem o PDF como gabarito e poucas bancadas dependem dela.
**Trocar o Coin3D inteiro não entra:** muitas bancadas e o `pivy` falam direto com ele; a vista nova tem de
viver ao lado.

### O que o protótipo da vista já ensinou para o G5
- As ferramentas do FreeCAD escutam o mouse da vista do Coin3D. Entregar a ela o evento, com a câmera posta no
  ponto certo, faz a inserção, o Draft, o BIM e os snaps funcionarem na vista nova sem reescrever nenhum.
- No núcleo isso pede uma interface pequena, comum às duas vistas: cursor para ponto, objeto sob o cursor e
  desenho provisório por cima. Os comandos passariam a usá-la no lugar do Coin3D direto.

### O que o protótipo da folha já ensinou para o G3
- O SVG de cada vista vira linhas, triângulos e textos em mm; a ordem de pintura vira a profundidade.
- A folha é lida sem abrir a página, em 0,01 a 0,3 s, e só a vista mudada é relida.
- Os textos ficam numa imagem: muito de perto perdem nitidez. No núcleo, usar letras em campo de distância (SDF)
  ou os contornos delas.
- Cotas, balões, hachuras e linhas ocultas vêm dos itens que o TechDraw já desenhou (pintados em SVG): fiel, mas depende do
  Qt e da página dele. No core, a folha da GPU deve receber a geometria direto das vistas.

## Frente 2: os pontos pequenos, por ordem

| # | Onde | Problema confirmado | Medida | Linguagem | Tamanho |
|---|---|---|---|---|---|
| 1 | Draft | Cada objeto criado por script é selecionado | 300 textos: 1,1 s com seleção, 0,33 a 0,44 s sem | Python | pequeno |
| 2 | App | Observador em Python não recebe o fim da abertura do arquivo | não é de tempo: falta o aviso | C++ | pequeno |
| 3 | TechDraw | O corte processa todos os sólidos, até os que o plano não toca | 561 sólidos: 0,67 s; só os 30 cruzados: 0,13 s, mesmo volume | C++ | médio |
| 4 | Part (vista 3D) | A malha é refeita a cada gravação da forma, no meio do comando | 200 tubos: 1,5 s visíveis, 0,02 s ocultos | C++ | grande |
| 5 | Coin3D / Part | Cerca de 25 a 28 nós de cena por objeto, mesmo para três linhas | 1000 objetos: 25 mil nós; num só: cerca de 100 | C++ | diagnóstico |
| 8 | App (Desfazer) | Apagar fora de uma transação deixa um passo aberto, que engole o comando seguinte | 26.3.0: `UndoNames` sem o nome do comando; 1.0 e 1.1, certo | C++ | pequeno |
| 7 | TechDraw (tela) | Cada aresta posta na vista mede de novo todas as anteriores | corte com 722 arestas no 1.1.3: 10 a 15 s de tela travada por desenho; 1.0.0: menos de 1 s | C++ | já mexido no `main`: só conferir |
| 9 | TechDraw (tela) | Mover ou aproximar redesenha a página inteira, sem guardar nada | folha A1: 127 a 215 ms por quadro | C++ | médio (ou a etapa G3) |
| 6 | Gui | Um observador da interface em Python derruba o FreeCAD ao ler `.Object` de uma vista em construção | falha certa no 1.0.0 e no 1.1.3 | C++ | pequeno |

### 1. Draft: não selecionar cada objeto criado
- **Onde:** `src/Mod/Draft/draftmake/*.py` (21 arquivos), com `gui_utils.select(obj)` no fim, por
  exemplo `make_text.py` e `make_wire.py`.
- **Ideia:** a seleção é útil no comando com o mouse, não num script que cria centenas de objetos.
  Levar a seleção para os comandos (`draftguitools`), ou um modo de lote que a suspende.
- **Cuidado:** macros e bancadas podem contar com o objeto selecionado. A forma de manter isso é
  decisão deles: perguntar na issue antes de codificar.
- **Teste:** criar por script não muda a seleção; o comando com o mouse continua selecionando.
- **Por que primeiro:** é Python, não precisa compilar, e ajuda toda bancada que usa o Draft.

### 2. App: avisar em Python que o arquivo terminou de abrir
- **Onde:** `src/App/DocumentObserverPython.h` e `.cpp`. O sinal `signalFinishRestoreDocument` já
  existe em C++; falta a ligação, no mesmo padrão das vizinhas (`FC_PY_ELEMENT_ARG1`).
- **Ideia:** `slotFinishRestoreDocument(self, doc)` para os observadores.
- **Ganho na bancada:** `UI/observador_biblioteca.py` deixa de adivinhar o fim da abertura por
  temporizador.
- **Teste:** gravar, fechar e abrir um documento com um observador, e conferir uma chamada só, com
  os objetos já prontos.

### 3. TechDraw: cortar só o que o plano atravessa
- **Onde:** `DrawViewSection::makeSectionCut` (`src/Mod/TechDraw/App/DrawViewSection.cpp`): o laço
  chama `FCBRepAlgoAPI_Cut` para cada sólido.
- **Ideia:** comparar antes a caixa envolvente do sólido com a do volume de corte. Sem contato, o
  sólido passa inteiro; inteiramente dentro, sai; só os que cruzam vão para a operação booleana.
- **Expectativa honesta:** o ganho cresce com o número de sólidos. No teste da bancada, o corte
  inteiro leva de 5 a 6 s, e esta parte é cerca de um décimo disso; o resto não foi separado, e inclui
  o cálculo de linhas ocultas (há uma issue aberta sobre ele, a
  [19442](https://github.com/FreeCAD/FreeCAD/issues/19442)).
- **Cuidado:** corte alinhado e complexo (`DrawComplexSection`), sólidos encostados no plano, tolerância.
- **Teste:** mesmo volume e mesmas arestas com e sem o filtro, com sólidos dos dois lados, cruzando e
  encostando no plano.

### 4. Part: malha uma vez só, no fim
- **Onde:** `ViewProviderPartExt::updateData` e `onChanged` (`src/Mod/Part/Gui/ViewProviderExt.cpp`).
  Com o objeto visível, cada `Shape`, `Deviation` ou `AngularDeflection` gravado chama `updateVisual`
  na hora, que limpa e refaz a malha. Para objetos ocultos já existe o adiamento (`VisualTouched`).
- **Ideia:** usar o mesmo adiamento durante comandos longos e fazer a malha uma vez, antes de desenhar.
- **Cuidado:** muita coisa lê a cena logo depois de mudar a forma (seleção, enquadrar, exportar
  imagem). É mudança de comportamento do núcleo: discutir o desenho antes. Só começar depois de dois
  ou três PRs aceitos.
- **Limite do ganho:** quando cada objeto é gravado uma vez só, a malha continua sendo necessária. O
  ganho está nas gravações repetidas; os 1,5 s contra 0,02 s da tabela são o teto, não a previsão.

### 5. Coin3D: vista lenta com muitos objetos
- **Já é problema conhecido deles, sem causa achada:**
  [27153](https://github.com/FreeCAD/FreeCAD/issues/27153) (muitos objetos do Draft, talvez os textos,
  lentos no Windows e bem no Linux) e [17185](https://github.com/FreeCAD/FreeCAD/issues/17185)
  (realce sob o cursor em arquivos grandes, prioridade alta). As duas estão com "falta diagnóstico".
- **Onde você ajuda já, sem programar:** uma planta da bancada tem centenas de textos e linhas do Draft.
  Medir no seu Windows, com o mesmo arquivo, a vista completa, sem os textos, sem a fiação e com o
  realce desligado. O que falta a eles é justamente esse diagnóstico.
- **Medida daqui (Linux, sem placa de vídeo):** com 1000 objetos de linha, o quadro levou de 49 a 64 ms,
  contra 30 a 46 ms com tudo num objeto só. A variação foi grande (a cena vazia deu de 45 a 59 ms):
  é indício, não prova.
- O remédio de fundo é a etapa G5 da frente 1; o diagnóstico ajuda a justificá-la.

### 6. Gui: observador recebe a vista ainda em construção
- **O que acontece:** `Gui.addDocumentObserver` com um `slotChangedObject(vista, prop)` que lê `vista.Object`
  derruba o programa assim que um objeto novo é criado. O construtor da vista grava as cores padrão, o aviso
  sai, e `ViewProviderDocumentObjectPy::getObject` usa o objeto que ainda não foi ligado.
- **Onde:** `src/Gui/ViewProviderDocumentObjectPyImp.cpp`, `getObject`: falta conferir se o ponteiro é nulo.
  O código continua igual no `main` de 27/12/2026.
- **Correção:** devolver `None` quando não há objeto. É a menor mudança de todas, e fácil de mostrar.
- **Teste:** um observador que lê `.Object` e a criação de um `Part::Box`.
- Falta procurar no GitHub deles se já existe uma issue.

### 7. TechDraw: não medir a vista a cada aresta
- **O que acontece:** `QGIViewPart::drawAllEdges` e `drawAllVertexes` chamam `addToGroup` para cada item; o Qt
  chama `prepareGeometryChange`, que pede o `boundingRect` da vista, e `QGIView::customChildrenBoundingRect`
  percorre todos os filhos. Em cada aresta, `QGIEdge::boundingRect` chama `shape()`, que lê a preferência
  `EdgeFuzz` de novo (busca no XML). O tempo cresce com o quadrado do número de arestas.
- **Como foi visto:** pilha do processo travado (`eu-stack`), 5 amostras em pontos diferentes, todas aí.
- **Ideias:** ler `EdgeFuzz` uma vez por desenho; guardar o retângulo da vista enquanto os itens entram.
- **Ganho:** qualquer corte ou vista com centenas de arestas, em qualquer bancada. É o melhor ponto para
  começar no TechDraw: a causa está localizada e a medida é grande.
- **No `main` de 28/12/2026 já mudou:** `drawAllEdges` usa `addToGroupWithoutUpdate`, e a preferência é lida uma vez
  por item (`QGIPrimPath`). Falta medir numa versão de desenvolvimento; se estiver rápido, não há o que propor.
- **Na bancada:** o corte da folha já não usa essa vista (é um símbolo SVG).

### 8. App: o passo "Delete" que não fecha
- **O que acontece:** apagar, fora de uma transação, um objeto que está no Desfazer faz
  `Document::_checkTransaction` abrir um passo "Delete" sem reservá-lo (`_openTransaction("Delete")`). Ele
  fica aberto e, no 26.3, `doc.commitTransaction()` não o fecha. O comando seguinte entra nele: um Ctrl+Z
  desfaz a remoção e o comando de uma vez. No 1.0 e no 1.1, o comando seguinte o fecha.
- **Como mostrar:** no console do Python, criar um objeto numa transação, apagá-lo fora dela e criar outro em
  nova transação; `doc.UndoNames` não traz o nome da segunda.
- **Ideia:** `_checkTransaction` reservar a transação, ou `openTransaction` fechar a que estiver aberta.
- **Falta:** ver se o `main` ainda faz assim e procurar issue igual no GitHub deles.
- **Na bancada:** contornado em `services/transacao.py`.

### 9. TechDraw: não redesenhar a página inteira a cada movimento
- **Onde:** `QGVPage::setRenderer` (`FullViewportUpdate`) e `QGIView` (`NoCache`).
- **Ideia, se a GPU demorar:** guardar cada vista já desenhada (cache do próprio Qt) enquanto a página só é movida,
  e refazer com nitidez quando o movimento para.
- **Cuidado:** folha A0 com zoom gasta muita memória no cache; o limite precisa de medida. Ainda não foi testado.

## O que não entra
- **Malha fina do 1.0** (6,4°): o `main` já usa 28,5°. A bancada já corrige no 1.0. Há quem ache a malha
  atual grossa demais em curvas pequenas ([13433](https://github.com/FreeCAD/FreeCAD/issues/13433)).
- **`get_svg` do Draft:** parecia pesado no perfil, mas custa cerca de 0,1 ms por objeto. A lentidão da
  planta na folha era da bancada, que gerava o desenho várias vezes: corrigido aqui.
- **Travamento do corte fora do modelo:** suspeita levantada lendo o código, testada e não confirmada.
- **Reescrever em Rust:** o núcleo é C++ sobre OCCT e Qt. O ganho dos protótipos vem da placa de vídeo, não da
  linguagem: o código deles que prepara os blocos é Python.

Busca no GitHub deles em 27/12/2026: não achei issue nem PR igual aos pontos 1, 2 e 3. Repita a busca
antes de abrir uma issue.

## Por onde começar
1. **Preparar:** conta no GitHub, fork do FreeCAD, ler `CONTRIBUTING.md` e `contrib/guidelines/`, e
   compilar com o `pixi` (o repositório já traz o `pixi.toml`).
2. **Ponto 1:** procurar issue igual; se não houver, abrir com a medida e a pergunta da
   compatibilidade. Depois teste, código e PR.
3. **Ponto 2:** primeiro contato com C++, seguindo um padrão que já existe no arquivo.
4. **Ponto 3:** teste com sólidos dos dois lados, filtro, e medida no projeto de 374 objetos com sólidos da bancada.
5. **Ponto 5 e etapa G1:** as medidas no Windows podem ser feitas a qualquer momento, em paralelo. Comece por elas:
   são o argumento da etapa G2.
6. **Ponto 4 e etapas G3 em diante:** só depois de alguns PRs pequenos aceitos, em conversa com os mantenedores.

Enquanto um PR não sai numa versão, a bancada continua com as soluções próprias, porque atende o 1.1.
