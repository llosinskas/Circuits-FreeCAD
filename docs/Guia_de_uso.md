# Guia de uso da bancada Circuits

Este guia mostra, passo a passo, como fazer o projeto elétrico de uma casa na bancada **Engenharia** do FreeCAD: da planta com os pontos até as folhas finais com o diagrama unifilar, o quadro de cargas e a lista de materiais. Cada etapa diz qual botão usar, o que preencher e o que conferir.

O [README](../README.md) descreve cada ferramenta em detalhe. Aqui o foco é a ordem de trabalho.

## Sumário

1. [Antes de começar](#1-antes-de-começar)
2. [Criar o projeto e os pavimentos](#2-criar-o-projeto-e-os-pavimentos)
3. [Colocar os pontos na planta](#3-colocar-os-pontos-na-planta)
4. [Circuitos e comandos](#4-circuitos-e-comandos)
5. [Eletrodutos e eletrocalhas](#5-eletrodutos-e-eletrocalhas)
6. [Quadro: planilhas e dimensionamento](#6-quadro-planilhas-e-dimensionamento)
7. [DR por grupo de circuitos](#7-dr-por-grupo-de-circuitos)
8. [Fases, quadro de cargas e componentes](#8-fases-quadro-de-cargas-e-componentes)
9. [Diagramas: unifilar e multifilar](#9-diagramas-unifilar-e-multifilar)
10. [Cálculos](#10-cálculos)
11. [Documentos e folhas finais](#11-documentos-e-folhas-finais)
12. [Problemas comuns](#12-problemas-comuns)

---

## 1. Antes de começar

- Use o **FreeCAD 1.1** ou mais novo (testado até o 26.3) e escolha a bancada **Engenharia** na lista de bancadas.
- As barras próprias da bancada seguem a ordem do trabalho, e todo comando também está no menu **Elétrica**, nos mesmos grupos. Os botões com seta (▾) abrem uma lista; o botão mostra o último comando usado.

  | Barra | Grupos |
  |---|---|
  | Planta elétrica | Projeto, Ambientes, Tomadas, Energia, Iluminação, Comandos, Circuitos, Aterramento |
  | Infraestrutura | Eletrodutos, Eletrocalhas, Verticais (subidas, descidas, prumadas), Fios e rotas |
  | Quadros e documentos | Quadros, Medição, Dados do quadro, Montar circuitos, Diagramas, Cálculos, Documentos, Folhas |
  | Modelo e biblioteca | Modelo 3D, BIM e IFC, Biblioteca, Apoiar |

- Todos os botões se comportam igual:
  - sem projeto aberto, os que precisam dele ficam apagados;
  - cada um é um passo só do **Desfazer** (Ctrl+Z);
  - o resultado aparece na **barra de status**, embaixo da janela (por exemplo, `Alinhar: concluído.`), e só os resumos que valem a leitura abrem uma janela (Montar circuitos, Quantitativos, Relatório...);
  - quando falta selecionar algo, a mensagem é sempre "Selecione ... e clique de novo em <botão>";
  - quando falta um passo antes (por exemplo, não há pontos na planta), um aviso diz qual;
  - se algum falhar no meio, o que ele fez é desfeito e uma janela explica o motivo. Tudo fica também em *Ver > Painéis > Visualização de relatório*.
- Na primeira ativação, a bancada pode pedir para instalar a biblioteca `reportlab` (para os PDFs). Aceite, ou instale depois pelo botão do relatório.
- **Tensão dos símbolos:** os pontos novos seguem as tensões do projeto (*Novo projeto* ou *Parâmetros do projeto*). Em 127/220 V, a tomada entra em 127 V; em 220/380 V, em 220 V, e o chuveiro fica em 220 V entre fase e neutro. Defina as tensões **antes** de inserir: os pontos que já estão na planta não mudam sozinhos.
- **Tomada baixa, média ou alta:** mude a propriedade *Altura3D* da tomada (ou a coluna de altura da Revisão de componentes) e o símbolo muda sozinho: abaixo de 0,80 m é baixa, até 1,65 m é média, daí para cima é alta. Em projetos antigos, use **Projeto ▾ > Ajustar cotas** uma vez.
- **Cor dos símbolos:** cada ponto tem a cor da tensão dele: **127 V azul**, **220 V vermelho**, 380 V roxo. Mude a propriedade *Tensao* (ou a coluna da Revisão de componentes) e a cor muda junto; a legenda mostra cada símbolo na cor da planta (uma linha por cor, se ele aparece em duas tensões) e explica as cores. Quadros são azul-petróleo, interruptores e fotocélula verdes, SPDA e aterramento cor de cobre. Para escolher outra cor num símbolo, desligue *CorPorTensao* (*CorAutomatica* no interruptor) e use a aba Vista.
- Se você atualizou a bancada com o FreeCAD aberto, use **Elétrica > Outros > Reiniciar Bancada**.

> **Dica:** salve o projeto (`.FCStd`) logo no começo. Algumas funções, como o link para os componentes da biblioteca, precisam do arquivo salvo.

> **Biblioteca:** **Biblioteca ▾ > Equipamento** mostra à esquerda as pastas da biblioteca, uma por categoria (Tomadas, Interruptores, Iluminação, Quadros e proteção, Caixas, Equipamentos, Outros). Para acrescentar os seus componentes, ponha o `.FCStd` na pasta da categoria (**Abrir pasta**) ou use **Criar modelo**. Projetos antigos que usam componentes como link são religados sozinhos ao abrir, porque os arquivos agora ficam nas pastas das categorias; salve o projeto depois. Alguns arquivos da biblioteca (tomadas, interruptores, caixa de distribuição) foram salvos só com o símbolo 2D: a bancada desenha o corpo 3D deles ao inserir e, nos projetos antigos, ao abrir.

## 2. Criar o projeto e os pavimentos

1. **Projeto ▾ > Novo projeto.** Abre o formulário do projeto, em quatro abas:
   - **Identificação:** nome do projeto, obra/endereço, cliente, responsável técnico, CREA/CFT, desenhista, logotipo da empresa (arquivo PNG, JPG ou SVG, escolhido pelo botão …, que aparece no quadro à esquerda do carimbo de todas as folhas), disciplina (Elétrico, Hidráulico...) e fase do projeto (Pré-projeto, Projeto executivo, Para execução, As built...), que vão para o carimbo das folhas; a disciplina e a fase saem numa faixa com fundo colorido no alto do carimbo e o tipo de edificação (residencial unifamiliar, multifamiliar, comercial ou industrial). Trocar o tipo sugere os pavimentos, as tensões, o fornecimento e o curto na entrada.
   - **Edificação e pavimentos:** quantos subsolos, quantos andares acima do térreo, se tem cobertura, o piso a piso do térreo e dos andares, a cota do térreo e as unidades (apartamentos ou salas) por andar. A tabela embaixo mostra os pavimentos que serão criados (Subsolo 1, Térreo, 1º Pavimento... Cobertura), com a cota, o piso a piso e as unidades, e deixa mudar tudo, andar por andar. As unidades vão para as prumadas (uma seta por apartamento) e para a planilha do centro de medição. A opção **Pavimentos como níveis da bancada BIM** já vem marcada: cada pavimento vira um nível, igual ao que o botão **Nível do BIM** cria, dentro de um edifício do BIM com o nome do projeto, e as pastas (*Tomadas*, *Iluminação*, *Quadros e medição*...) ficam dentro do nível. Desmarque só se quiser os pavimentos como pastas simples da bancada. Num projeto antigo com pavimentos em pasta, abra o botão de novo e marque a opção: cada pavimento vira um nível, levando tudo o que está dentro, sem mudar a posição de nada.
   - **Fornecimento de energia:** concessionária, sistema de tensões (127/220 V, 220/380 V...), monofásico, bifásico ou trifásico, curto-circuito na entrada, esquema de aterramento e resistência de terra.
   - **Condutores e proteção:** cobre ou alumínio, isolação, temperatura ambiente, curvas dos disjuntores e sensibilidade do DR.

   Embaixo aparece o resumo do que será criado. **Criar projeto** cria a estrutura do documento (sem documento aberto, um novo com o nome do projeto), os pavimentos, com o Térreo ativo, e a planilha *Parâmetros do projeto* já preenchida. Clicar de novo no botão num projeto existente abre o formulário preenchido para editar (os pavimentos que saírem da lista não são apagados). Se o arquivo já tiver níveis da bancada BIM, eles aparecem na tabela e mantêm a cota deles.
2. **Projeto ▾ > Parâmetros.** Abre a planilha de parâmetros, com os valores do formulário e os outros (limites de queda, tempo de curto...). Edite só a coluna *Valor*; em branco vale o padrão. Confira principalmente:
   - tensões fase-neutro e fase-fase (127/220 V ou 220/380 V);
   - esquema de aterramento (TN-S, TN-C-S ou TT);
   - isolação dos cabos e temperatura ambiente;
   - queda de tensão máxima;
   - sensibilidade do DR (30 mA).
3. **Projeto ▾ > Pavimento.** Escolhe o pavimento ativo ou cria um novo, com a cota do piso e a altura de piso a piso. Para usar os níveis do BIM, **Projeto ▾ > Nível do BIM**.

Tudo o que você inserir vai para a pasta do pavimento ativo, separado por tipo (*Tomadas*, *Iluminação*, *Interruptores*, *Quadros e medição*, *Eletrodutos*...).

**Pastas do projeto:** a árvore fica com no máximo cinco pastas, e cada uma só aparece quando há algo para ela:

```
Residencial Alfa
├── Pavimentos     Térreo, 1º Pavimento... (cada um com Tomadas, Iluminação, Quadros e medição...)
├── Planilhas      Parâmetros do projeto, notas, centro de medição, curto, gerador, listas
├── Diagramas      unifilares e multifilares dos quadros que não têm símbolo na planta
├── Documentos     legenda, notas desenhadas, detalhes das verticais
└── Folhas         as pranchas
```

O que os botões criam vai sozinho para a pasta certa (a planilha e o diagrama de um quadro com símbolo ficam junto do símbolo, na pasta *Quadros e medição* do pavimento). Num projeto antigo, clique em **Novo projeto** de novo e confirme: as pastas antigas vazias somem e o que estava solto na raiz é arrumado; as pastas antigas com alguma coisa dentro ficam. Com níveis da bancada BIM (o padrão), os pavimentos ficam no edifício do BIM, e a pasta Pavimentos não é criada:

```
Residencial Alfa                  (edifício do BIM)
├── Térreo                        (nível)
│   ├── Tomadas
│   ├── Iluminação
│   └── Quadros e medição
└── 1º Pavimento                  (nível)
Planilhas
Diagramas, Documentos, Folhas     (quando houver)
``` Para não arrumar sozinho, desligue a preferência `OrganizarPastas` em `BaseApp/Preferences/Mod/Circuits`.

**Planta de arquitetura:** desenhe ou importe a arquitetura antes (paredes, portas e espaços da bancada BIM, ou um DWG/DXF importado). Os pontos são desenhados por cima dela.

## 3. Colocar os pontos na planta

### Manualmente

Escolha o símbolo nos grupos **Tomadas ▾**, **Energia ▾**, **Iluminação ▾**, **Comandos ▾** ou **Quadros ▾**. O símbolo acompanha o cursor:

| Tecla | O que faz |
|---|---|
| Clique | Fixa o símbolo e já traz o próximo |
| R / Shift+R | Gira 90° / 45° |
| Espaço (ou A) | Alinha com o símbolo mais próximo |
| L | Liga ou desliga o alinhamento automático |
| ESC | Termina |

Cada ponto já vem com potência, tensão, ligação (F+N, F+F, 3F) e altura de montagem. Para mudar, selecione e edite no painel de propriedades.

### Importar a planta em DWG ou DXF

1. Selecione o pavimento na árvore (sem seleção, vale o ativo) e clique em **Projeto ▾ > Importar DWG/DXF**. Escolha o arquivo.
2. Confira a **unidade** pelo tamanho mostrado ao lado ("O desenho fica com 12,40 × 8,10 m"). A bancada já sugere a que dá um tamanho de planta, mesmo que o arquivo diga outra.
3. **Posição:** *Coordenadas do arquivo*, *Canto do desenho na origem do projeto* (sugerida se o desenho está muito longe da origem) ou *A mesma do desenho...*, para o pavimento seguinte ficar em cima do primeiro.
4. Desmarque as **camadas** que não interessam (as desligadas no CAD já vêm desmarcadas) e clique em **Importar**.

O desenho fica no piso do pavimento, em *Desenhos importados > nome do arquivo*: um objeto por camada, que você esconde ou pinta à parte, e os textos numa pasta. No fim ele fica todo selecionado, pronto para o **Mover** do Draft. Os símbolos e os eletrodutos prendem nas linhas dele, e ele sai nas folhas com o pavimento.

**Revisão da arquitetura.** Importe o arquivo novo, com o mesmo nome, no mesmo pavimento: ele substitui o anterior e mantém o lugar, as cores e as camadas escondidas.

**Plantas grandes.** A camada com muitas linhas vira uma pasta com o nome dela e várias partes (*PAREDES - parte 1, 2...*), uma por região da planta. Assim o FreeCAD só percorre a parte que está na tela, e desenhar por cima fica bem mais leve. O olho da pasta esconde a camada inteira; para mudar a cor, selecione todas as partes. Nos projetos antigos, importe o mesmo arquivo de novo no mesmo pavimento: ele substitui o anterior já dividido, no mesmo lugar e com as mesmas cores.

**DWG.** O FreeCAD não lê DWG sozinho: instale o ODA File Converter (gratuito) ou salve o desenho como DXF no CAD. Hachuras, imagens e sólidos 3D não são importados. Paredes do AutoCAD Architecture só saem depois do comando `EXPORTTOAUTOCAD`, no AutoCAD.

### Paredes por sketch

1. Ative o pavimento e clique em **Paredes por sketch** (barra *Arquitetura*). Escolha espessura, altura (começa com a do pavimento) e alinhamento.
2. No Sketch que se abre, desenhe as linhas das paredes e dê as medidas com as cotas do Sketcher. Linhas de construção não viram parede.
3. Clique em **Fechar**: as paredes aparecem no pavimento, prontas para as portas, para *Ambiente nas paredes* e para os pontos automáticos.
4. Para mudar uma medida, selecione a parede, clique de novo no botão, altere a cota e feche.

A espessura vale para o Sketch inteiro: para paredes de outra espessura, faça outro Sketch.

### Automaticamente, por ambiente

1. Crie os ambientes. Com as paredes desenhadas pela bancada BIM, o jeito mais rápido é **Ambientes ▾ > Ambiente nas paredes**, como o Room do Revit: passe o mouse dentro de um cômodo (o contorno fica verde), escolha o nome no painel e clique; ou use **Todos os ambientes fechados**. Cada ambiente ganha uma etiqueta com nome e área. Onde não há parede (sala e cozinha integradas), desenhe uma linha de parede a parede e use **Separador de ambiente** antes. Mudou as paredes? Clique de novo no ambiente para atualizar o contorno e a área. Os ambientes vão para o pavimento ativo: o nível ativo do BIM (dois cliques no nível) ou o pavimento selecionado na árvore, na cota do piso dele. Ambientes de versões antigas que ficaram acima do pavimento voltam ao piso com **Projeto ▾ > Ajustar cotas**.
   - Outra forma: **Ambientes ▾ > Ambientes** transforma cada espaço do BIM (ou cada retângulo/polilinha fechada selecionada) em um ambiente com nome, tipo, área e perímetro; sem espaços nem seleção, cria pelos contornos das paredes.
2. **Ambientes ▾ > Pontos automáticos** mostra uma prévia por ambiente com as tomadas pela NBR 5410 (9.5.2), as luminárias pelo luminotécnico (com espaçamento mínimo: um ambiente pequeno fica com uma luminária, e a prévia diz quantos lúmens ela precisa ter), o interruptor ao lado da porta (a 15 cm do batente, fora do vão) e, se você pedir, chuveiro e ar-condicionado. Responda as perguntas do lado (porta, pia, chuveiro, ar-condicionado, lâmpada) e confirme.

Os pontos automáticos saem **sem circuito**: o passo seguinte é definir os circuitos.

### O quadro

Coloque o quadro de distribuição com **Quadros ▾ > Quadro de distribuição**. A sigla (QD1, QD2...) fica na propriedade `Descricao`.

## 4. Circuitos e comandos

1. Selecione os pontos de um circuito e clique em **Circuitos ▾ > Definir circuito**. A bancada sugere o próximo número livre; informe também o quadro, se o projeto tiver mais de um. Em **DR do circuito**, deixe *Automático (pela norma)* ou escolha *Com DR* ou *Sem DR* (se contrariar a norma, o **Montar circuitos** avisa).
2. Selecione um interruptor e as luminárias que ele acende e clique em **Circuitos ▾ > Ligar interruptor**. Eles recebem a mesma letra (a, b, c...). Para interruptores paralelos, selecione os dois junto com as luminárias.
   - **Interruptor e tomada na mesma caixa:** use **Comandos ▾ > Interruptor + tomada**. A tomada é desenhada junto da parede e o interruptor na frente dela; cada um tem o seu circuito. Para juntar os que já estão na planta, selecione o interruptor e a tomada e clique no botão. Para mudar ou retirar as tomadas, selecione a caixa e clique de novo.
   - **Exaustor do banheiro:** ponha o **Exaustor** (**Energia ▾**) no teto, selecione o interruptor e o exaustor e use **Ligar interruptor**: na tecla da luz, os dois ligam juntos; num interruptor duplo, escolha a outra tecla.
   - **Campainha:** ponha a **Campainha** ou a **Cigarra** (**Energia ▾**) e o **Botão de campainha** (**Comandos ▾**), selecione os dois e use **Ligar interruptor**.
   - **Mais de um interruptor na caixa:** use **Comandos ▾ > Interruptor 2 seções** ou **3 seções** (ou mude a propriedade *Secoes*, até 6). O círculo sai cortado em tantas partes quantos são os interruptores. Ligue uma seção por vez: selecione o interruptor com o primeiro grupo de luzes e clique em **Ligar interruptor**; a janela mostra o que cada tecla já comanda e sugere uma. Repita com o segundo grupo. O interruptor fica com as letras `a,b`. Para passar luzes de uma tecla para a outra, selecione-as com o interruptor e escolha a outra tecla. Para refazer o conjunto de uma tecla, marque **A tecla passa a comandar só os pontos selecionados**.
   - **Circuito e tecla de uma vez:** selecione o interruptor junto com as luzes e clique em **Definir circuito**. A janela mostra o campo *Tecla de ...*: o interruptor entra no circuito e a tecla comanda essas luzes. Escolha *(não alterar)* para mudar só o circuito.
   - **Letras repetidas:** clique em **Circuitos ▾ > Renumerar teclas**. Cada tecla recebe uma letra só dela (a, b, c...) e as luzes acompanham. Se dois interruptores tinham a mesma letra, cada luz fica com o mais perto do mesmo circuito: confira o resultado na planta e, se alguma ficou com o errado, use **Ligar interruptor**. A janela lista as teclas sem luz e as luzes sem interruptor.
   - **Tipo:** a sigla ao lado do círculo é **S** (simples), **P** (paralelo) ou **FW** (four-way). Para trocar, mude a propriedade *Tipo*.
   - **Posição:** ao inserir, clique na linha da parede: a ponta da linha do símbolo fica nela. **R** gira o símbolo para o lado do ambiente.
3. **Circuitos ▾ > Conferir circuitos** liga com linhas coloridas os elementos de cada circuito, a partir do quadro. Confira assim:
   - cada circuito tem uma cor e um texto com o número, os pontos e a potência (`C2 · 4 pontos · 400 VA`): um ponto no circuito errado aparece como uma linha que atravessa a planta;
   - **círculo vermelho** é elemento sem circuito. A janela no fim lista esses e o que não bate com a planilha do quadro;
   - para ver **um circuito só**, selecione um ponto dele (ou a linha dele) e clique no botão de novo; com um **quadro** selecionado, todos os circuitos dele; com um **pavimento** selecionado na árvore, só os do pavimento;
   - corrija com **Definir circuito**: as linhas se refazem sozinhas. Se você moveu um símbolo ou mudou o circuito no editor de propriedades, clique duas vezes no botão;
   - para **apagar as linhas**, clique no botão sem nada selecionado. Elas não vão para as folhas nem para os quantitativos.
4. **Circuitos ▾ > Identificar pontos** escreve ao lado de cada símbolo o circuito, a letra e a potência (`C2 · 600 VA`). Nas luminárias, eles já estão dentro do círculo: potência em cima, circuito e comando embaixo. Os cabos e a bitola (`C1`, `#2,5`) ficam nos eletrodutos: se eles ainda não existem, clique de novo depois de desenhá-los.

> **Regra prática:** separe iluminação e tomadas em circuitos diferentes, e dê um circuito próprio a cada equipamento acima de 10 A (chuveiro, forno, ar-condicionado), como pede a NBR 5410.

## 5. Eletrodutos e eletrocalhas

### Eletrodutos

**Pelo atalho:** com os pontos e o quadro na planta (e, de preferência, os circuitos definidos), clique em **Fios e rotas ▾ > Fiação automática**. Ela traça os eletrodutos do quadro a todos os pontos do pavimento: pelo teto entre o quadro e as luzes, descendo para interruptores e tomadas, as tomadas baixas ligadas pelo piso e cada interruptor saindo da luz que comanda. Também cria as caixas de passagem, aumenta o diâmetro pela ocupação e escreve os fios de cada trecho. Os eletrodutos que você desenhou ficam e são usados; repetir o botão refaz só os da fiação automática. Depois ajuste à mão o que quiser (passos 1 a 3).

**À mão:**

1. Com nada selecionado, **Eletrodutos ▾ > Eletroduto** abre a ferramenta de linha. Desenhe do quadro até as caixas. O **snap de ligação** prende a ponta direto na caixa do símbolo quando o cursor chega perto do ponto de ligação dele (poucos pixels, o mesmo raio de snap do Draft); passar sobre a borda do símbolo não puxa a linha. Se ele atrapalhar, desligue no botão **Snap nos componentes**, na barra *Snap* (dá para clicar no meio da linha). O botão ao lado, **Controle do snap**, muda o raio em pixels e escolhe onde a linha prende; com muita coisa no desenho, use a escolha pronta **Só componentes**. A tomada prende mesmo com a parede ou a caixa 3D por cima dela.
2. Selecione as linhas desenhadas e clique de novo em **Eletroduto**. Escolha diâmetro, tipo (flexível ou rígido), material (PVC normal, reforçado, PEAD, aço, alumínio), instalação e altura. A bancada:
   - junta as pontas próximas e prende os vértices nas caixas, só a até 10 cm; para mudar essa distância, edite o *Raio de encaixe (mm)* em **Projeto ▾ > Parâmetros** (vale também para as eletrocalhas);
   - cria caixas de passagem nas derivações embutidas;
   - escreve o diâmetro (`Ø3/4"`) e as siglas das curvas e conduletes;
   - desenha a linha pela instalação: **teto ou parede, linha cheia; piso, linha pontilhada; aparente, traço e ponto**. Os diâmetros maiores ficam com a linha mais grossa, e a **Legenda** explica os tipos usados.
3. Para um trecho em outra altura (por exemplo, descer do teto para o piso), use **Eletrodutos ▾ > Mudar altura** no trecho ou no vértice. A descida, as curvas, o símbolo na planta e o 3D se atualizam sozinhos.
4. O tipo de linha segue a altura: o eletroduto que desce para o piso fica pontilhado, e o que sobe para o teto fica cheio. Se você trocar a **Instalacao** no painel de propriedades, a altura vai para a padrão dela (2,80 m no teto, −0,05 m no piso). Um eletroduto com trechos no teto e no piso é uma linha só e fica com o tipo da parte mais comprida: para ver os dois tipos, desenhe-o em duas linhas.

### Eletrocalhas e leitos

Desenhe o trajeto com linhas, selecione e clique em **Eletrocalhas ▾ > Bandeja/leito**. A bancada faz as curvas, tês, cruzetas e reduções, desenha em linha dupla e gera o 3D. **Eletrocalhas ▾ > Suportes** coloca os suportes. Um eletroduto que termina na borda da eletrocalha vira uma saída (`SH` ou `SV`).

### Conferências

- **Fios e rotas ▾ > Rota do circuito:** mostra e seleciona por onde passa o cabo de cada circuito.
- **Fios e rotas ▾ > Ocupação eletrodutos:** confere a taxa de ocupação (53/31/40 %) e oferece aumentar os eletrodutos pequenos.
- **Fios e rotas ▾ > Fiação nos eletrodutos:** desenha em cada eletroduto os traços da fiação (fase, neutro, retorno e terra), separados por circuito, com o número (`C1`) e a seção (`#2,5`) de cada um e a letra do comando (`a`, `b`) embaixo de cada retorno. O nome do quadro não é escrito. Refaz-se sozinha quando o circuito ou o eletroduto muda.
- **Fios e rotas ▾ > Ajustar fiação** (`A, F`): para limpar a planta antes de imprimir. Clique na fiação, clique no lugar novo, passe para a próxima e termine com ESC (**R** gira, **V** volta ao automático). O lugar fica guardado. Depois, **Folhas ▾ > Atualizar folhas**.

### Descida até as caixas

Desenhe o eletroduto no teto (2,80 m, por exemplo) até o símbolo da tomada, mesmo que ela esteja a 0,30 m. A bancada liga os dois por uma descida:

- no 3D (**Modelo 3D ▾ > Modelo 3D completo**), o tubo faz a curva de 90° na ponta e desce até o topo da caixa; o eletroduto do piso sobe até a base dela;
- **a caixa é a passagem:** se o caminho continua, um eletroduto entra na caixa e outro sai dela, lado a lado, cada um com a sua curva. O eletroduto precisa ter um vértice na caixa (use **Conectar às caixas**);
- uma derivação embutida sem caixa ganha uma caixa de passagem ao gerar o Modelo 3D completo;
- a tomada embaixo do interruptor é ligada a ele por um tubo;
- no rígido, cada curva entra nos quantitativos como *Curva 90° vertical*, e o comprimento vertical entra nos metros de eletroduto;
- **Eletrodutos ▾ > Editar descidas** lista também essas descidas (*Até a caixa de …*), onde dá para mudar a altura do eletroduto.

Depois de mudar a altura de um símbolo, gere o Modelo 3D de novo.

Desenhe a rede **antes** de montar os circuitos: assim o comprimento (queda de tensão) e o agrupamento entram no dimensionamento dos cabos.

## 6. Quadro: planilhas e dimensionamento

1. Selecione o símbolo do quadro na planta e clique em **Dados do quadro ▾ > Planilha do quadro**. Preencha os dados: tensão, número de fases, DPS, neutro e terra; a corrente do disjuntor geral pode ficar em branco, que ela é calculada. A bancada cria também a planilha de circuitos do quadro.
2. Clique em **Montar circuitos**. Para cada circuito, ele soma os pontos, escolhe o disjuntor e o menor cabo que atende à NBR 5410 (seção mínima, capacidade de condução, queda de tensão e, se configurado, curto-circuito) e grava uma linha na planilha *Circuitos_<quadro>*. A coluna *Critério* diz o que decidiu o cabo.
3. Abra a planilha com **Dados do quadro ▾ > Circuitos do quadro** e confira. Você pode editar qualquer linha à mão: o que for digitado é respeitado, e o que ficar em branco (corrente, cabo, disjuntor) é calculado no unifilar e nos componentes.

Colunas da planilha de circuitos:

| Coluna | Conteúdo |
|---|---|
| A, B | Circuito e descrição |
| C, D | Potência [W] e tensão [V] |
| E | Fases: `R`, `RS`, `RST` (`R*` prende na fase) |
| F a I | Corrente, cabo, disjuntor e curva (podem ficar em branco) |
| J, K | DR (S/N) e sensibilidade |
| L, M | Neutro e terra (S/N) |
| N a P | Comprimento, queda e critério (preenchidos pelo Montar circuitos) |
| **Q** | **Grupo do DR** (veja a seção 7) |

## 7. DR por grupo de circuitos

Em vez de um DR por circuito, é comum proteger vários circuitos com **um DR só**: por exemplo, um DR para as tomadas da área molhada e outro para as tomadas dos quartos. A bancada faz isso pela coluna **Q – Grupo do DR** da planilha de circuitos.

### Como usar

1. Abra a planilha de circuitos do quadro (**Dados do quadro ▾ > Circuitos do quadro**).
2. Na coluna **Q**, escreva o **mesmo nome** em todos os circuitos que ficam sob o mesmo DR. Exemplo:

   | Circuito | Descrição | Fases | DR | Grupo do DR |
   |---|---|---|---|---|
   | 1 | Iluminação | R | N | |
   | 2 | Tomadas sala | S | S | **DR1** |
   | 3 | Tomadas cozinha | T | S | **DR1** |
   | 4 | Chuveiro | RS | S | |
   | 5 | Tomadas banheiro | S | S | **DR1** |
   | 6 | Tomadas quartos | R | N | **DR2** |
   | 7 | Lavanderia | T | N | **DR2** |

3. Gere o diagrama: **Diagramas ▾ > Unifilar**.

### O que a bancada faz com isso

| Situação na planilha | Resultado |
|---|---|
| Nome na coluna Q | O circuito fica sob o DR do grupo, mesmo com a coluna DR em `N`. Ele não tem DR próprio. |
| Coluna Q vazia e DR = `S` | DR só do circuito, como antes (no exemplo, o chuveiro). |
| Coluna Q vazia e DR = `N` | Sem DR (no exemplo, a iluminação). |

**No unifilar,** os circuitos do grupo são desenhados juntos, na posição do primeiro deles: um ramo sai do barramento, passa pelo DR do grupo e chega a um **sub-barramento** vertical, de onde sai cada circuito com o seu disjuntor e sem DR próprio. Embaixo do DR ficam o nome do grupo (`DR1`) e a especificação (`4P 25 A, 30mA`). Os circuitos 2, 3 e 5 do exemplo aparecem um embaixo do outro, mesmo que na planilha estejam separados.

```
 barramento
     │
     ├──[DR]──┬──●⌒●──┼┤││──►  C2 Tomadas sala
     │  DR1   ├──●⌒●──┼┤││──►  C3 Tomadas cozinha
     │        └──●⌒●──┼┤││──►  C5 Tomadas banheiro
     │
     ├──●⌒●──[DR]──┼┤││──►  C4 Chuveiro   (DR próprio)
```

**Especificação do DR do grupo:**

- **Polos:** bipolar (2P) se todos os circuitos do grupo estão na mesma fase; tetrapolar (4P) se estão em fases diferentes.
- **Corrente nominal:** a corrente comercial (25, 40, 63, 80, 100 ou 125 A) igual ou acima do maior destes valores: a soma das correntes dos circuitos do grupo na fase mais carregada e o maior disjuntor do grupo.
- **Sensibilidade:** a da coluna K do primeiro circuito que a tiver; senão, 30 mA.

**No multifilar,** cada circuito do grupo mostra o DR com o nome do grupo (`DR1`), porque os condutores de todos eles passam pelo mesmo DR.

**Nos componentes do quadro** (**Dados do quadro ▾ > Componentes**), o grupo conta um DR só, com essa especificação, e os circuitos dele não contam DR próprio. O tamanho da caixa em módulos DIN já considera isso.

**No quadro de cargas** (seção 8), a tabela lista os DRs do quadro e os circuitos de cada um.

### Dicas

- Use nomes curtos: `DR1`, `DR2`, `IDR-A`. Maiúsculas e minúsculas contam como nomes diferentes.
- O **Montar circuitos** não apaga a coluna Q: você pode montar de novo à vontade.
- Para tirar um circuito do grupo, apague o nome na coluna Q e, se ele precisar de DR próprio, ponha `S` na coluna J.
- Agrupe circuitos de um mesmo tipo de área (molhada, quartos, externa). Um DR com muitos circuitos soma as correntes de fuga e pode desarmar sem defeito.
- Para um DR geral na entrada do quadro, use o **IDR** (abaixo) em vez de um grupo com todos os circuitos.

### DR geral do quadro (IDR)

Para pôr um DR na entrada do quadro, que protege todos os circuitos:

1. Ao criar o quadro (**Dados do quadro ▾ > Planilha do quadro**), marque **Tem DR geral (IDR)** e escolha a sensibilidade (30 mA para pessoas; 100 a 500 mA para proteção contra incêndio).
2. Num quadro já criado, abra a planilha do quadro e ponha `S` na linha 3 da coluna **IDR** (coluna T). Se o título da coluna não aparecer, gere o Unifilar uma vez: ele escreve os títulos que faltam.
3. Gere o Unifilar.

O IDR aparece na entrada, depois do disjuntor geral e do DPS, com a especificação em cima: bipolar no quadro monofásico, tetrapolar nos outros, com corrente nominal igual ou acima da do disjuntor geral. O multifilar o desenha abraçando as fases e o neutro, e a lista de **Componentes** ganha o *Interruptor DR geral (IDR)*.

> O IDR não substitui os DRs dos circuitos de áreas molhadas quando você quer seletividade: com IDR e DR no mesmo circuito, use no IDR um modelo seletivo (tipo S) ou uma sensibilidade maior. A bancada não confere essa coordenação.

## 8. Fases, quadro de cargas e componentes

1. **Dados do quadro ▾ > Balancear fases:** redistribui os circuitos entre R, S e T para a carga ficar o mais igual possível. Mostra antes e depois e pergunta antes de gravar. Para prender um circuito numa fase, escreva `*` depois dela (`R*`).
2. **Dados do quadro ▾ > Quadro de cargas:** monta a planilha *Quadro de cargas* com a carga de cada circuito por fase, o total, o desequilíbrio, os DRs (inclusive os grupos) e os circuitos sem fase. Se faltarem as reservas da NBR 5410, oferece acrescentá-las.
3. **Dados do quadro ▾ > Componentes:** lista o que vai dentro do quadro (disjuntor geral, DPS, disjuntores, DRs, barramentos e a caixa em módulos DIN) na planilha *Componentes_<quadro>*.
4. **Modelo 3D ▾ > Quadro 3D:** desenha o quadro em 3D com os componentes montados: a caixa no tamanho comercial (12, 18 ou 24 módulos por fileira), os trilhos DIN, o disjuntor geral, os DPS, o IDR, cada DR seguido dos disjuntores dos circuitos dele, os disjuntores com a alavanca, o barramento de fases (pentes ou espinha de peixe), o neutro (azul) e o terra (verde) embaixo e a porta transparente. Selecione o símbolo do quadro na planta (ou a planilha dele); sem seleção, faz todos os quadros ligados a uma planilha. O **Modelo 3D completo** também desenha os quadros assim. Cada peça tem a especificação e os circuitos nas propriedades e as propriedades IFC (disjuntor e DR como `IfcProtectiveDevice`).
5. **Quadro paramétrico:** selecione o símbolo do quadro e mude as propriedades do grupo *Quadro paramétrico* (barramento, disjuntor geral, IDR, DPS, reservas, módulos por fileira, fileiras, medidas da caixa, instalação, porta, IP). A planilha, o 3D, o detalhe e a folha do quadro se refazem sozinhos; mudar a planilha também atualiza o símbolo. Zero é automático. *QuadroResumo* e *QuadroAvisos* mostram o resultado.
6. **Folhas ▾ > Detalhe do quadro:** desenha o quadro para a folha e deixa você editar a montagem vendo o resultado na hora:
   - Selecione o símbolo do quadro (ou a planilha) e clique no botão.
   - Em **Montagem**, escolha o **barramento**: *Pente* (disjuntores em fileiras, um pente ligando os vizinhos) ou *Espinha de peixe* (barras no meio e disjuntores dos dois lados; os circuitos com DR ficam em fileira, embaixo). Arraste os disjuntores na lista para mudar a ordem, ou clique num deles na prévia e use *Antes*, *Depois*, *Nova fileira aqui* e *Trocar de lado*. *Ordem automática* volta ao começo. Embaixo ficam a caixa, a porta e o grau de proteção; em *Automática*, a bancada calcula as medidas.
   - Em **Apresentação na folha**, escolha a escala, a folha (própria ou junto com os outros detalhes), colorido ou preto e branco e o que sai além da vista frontal: corte, porta, dados do quadro, relação de circuitos com a posição de cada um, lista de componentes e notas.
   - **Gerar detalhe** põe o desenho na folha e refaz o quadro 3D, se ele já existe. Para mudar, clique de novo com o quadro ou a folha selecionados: a janela abre com o que você deixou.

## 9. Diagramas: unifilar e multifilar

- **Diagramas ▾ > Unifilar** desenha um diagrama por quadro: entrada, disjuntor geral, DPS, barramentos, os circuitos com disjuntor, DR, condutores, seção, potência e descrição, os grupos de DR (seção 7), as reservas e as barras de neutro e de terra. Antes de desenhar, pergunta **quantos circuitos de reserva** cada quadro deve ter (sugere o mínimo da NBR 5410) e os grava na planilha de circuitos. O **disjuntor geral** deixado em branco é calculado pelos circuitos; o que você digitou é mantido, com aviso se for pequeno.
- **Diagramas ▾ > Multifilar** desenha cada condutor separado, com os barramentos R, S, T, N e PE na vertical e os circuitos distribuídos dos dois lados: C1, C3, C5... à esquerda e C2, C4... à direita. O **ponto cheio** marca em qual barramento o condutor está ligado; linha que cruza um barramento sem ponto não está ligada a ele. Diagramas gerados antes desta versão podem mostrar o neutro de um circuito emendado na fase do circuito da frente: clique de novo em **Multifilar** para refazer.
- **Diagramas ▾ > Legenda do unifilar** desenha, à direita dos diagramas, a legenda só com os símbolos usados neles (disjuntores, DR, IDR, DPS, reservas, barramentos, condutores e, com gerador, o GMG e o QTA) e a leitura dos textos de um circuito. Gere o unifilar antes; quando você gerar o unifilar de novo, a legenda é atualizada no mesmo lugar. Ela entra na folha dos diagramas (**Folhas do projeto**) e no relatório PDF.
- Os símbolos seguem a prática brasileira: disjuntor com dois terminais e o arco, com um traço por polo sobre o arco (um no monopolar, dois no bipolar, três no tripolar), DR como retângulo, DPS com a seta para a terra. Nos condutores, a fase é um traço simples, o neutro um L invertido e o terra (PE) um T, as mesmas marcas da fiação na planta.
- Depois de mudar a planilha de circuitos, gere o diagrama de novo: ele é recriado no mesmo lugar.
- Os diagramas ficam na pasta do quadro (*Térreo > Quadros e medição*).

## 10. Cálculos

Todos ficam em **Cálculos ▾**. Os formulários mostram poucas perguntas, com listas prontas; o resto fica em **Opções avançadas**. O resultado é recalculado a cada mudança.

| Botão | Para quê |
|---|---|
| Demanda | Grava a potência instalada e a demanda no quadro (aparecem no unifilar) |
| Alimentadores | Cabo do medidor até cada quadro, com a queda de tensão somada até o último ponto |
| Gerador diesel | Potência do gerador, disjuntor, cabos e tanque; desenha a transferência rede/gerador |
| Curto-circuito | Estudo pela IEC 60909: I″k3, pico, fase-terra e capacidade de interrupção por quadro |
| Fator de potência | Banco de capacitores em estágios e risco de ressonância |
| Partida de motor | Contatores, relé térmico e disjuntor-motor; insere o motor na planta |
| Pressurização, Bomba de recalque | Pré-dimensionamento do ventilador e da bomba |

### Alimentadores e queda de tensão total

1. Desenhe os eletrodutos do quadro de medição até o quadro geral e dele até os outros quadros (ou só anote os comprimentos).
2. Clique em **Cálculos ▾ > Alimentadores**. Cada linha é um quadro; escolha em *Alimentado por* o quadro de cima ou o medidor.
3. Confira o *Comprimento*: `auto` veio dos eletrodutos; em *sem comprimento*, digite os metros.
4. Veja a coluna *Situação*. Se algum quadro passa do limite, clique em **Usar os cabos que atendem**.
5. **Gravar** guarda nas planilhas dos quadros e na planilha *Alimentadores*. Gere de novo o unifilar para mostrar os cabos e a queda.

O limite é o parâmetro *Queda máxima total* (7 %). Se a concessionária entrega em baixa tensão, a NBR 5410 usa 5 % a partir do ponto de entrega: mude em **Projeto ▾ > Parâmetros**.

### Centro de medição (Enel SP)

Fica em **Medição ▾** (barra *Quadros e documentos*), nesta ordem:

1. **Centro de medição** (primeiro clique): cria a planilha *Centro de medição* com os pavimentos do projeto. Num projeto só com o Térreo, as unidades ficam nele; com andares, o mais baixo fica sem unidades. Preencha por andar a cota do piso (B), as unidades (C), a demanda de cada unidade em A (D) e as fases (E).
2. **Centro de medição** (segundo clique): compara medição agrupada, descentralizada e busway, com o custo de cada uma. **Gravar na planilha** guarda os valores do formulário.
3. **Gerar centro de medição:** escolha *agrupada* ou *descentralizada*. As colunas de medição, o abrigo e, na descentralizada, o ramal de cada centro são criados na pasta *Busway e medição* do pavimento, ficam selecionados e a vista enquadra neles. Ponha antes um símbolo de **Medição agrupada** na planta para eles nascerem ali.
4. **Mural de medição:** com as colunas selecionadas (ou todas), desenha a elevação frontal cotada, como na norma: caixas numeradas com medidor, disjuntor e suporte L, CDPM com os barramentos, disjuntor geral e DPS, eletroduto de entrada, piso, cotas e notas. Leve-o para a prancha com **Inserir na folha**; ele também sai no relatório PDF.
5. **Coluna de medição:** insere uma coluna avulsa (clique na planta para posicionar) ou, com uma coluna selecionada, edita a quantidade de medidores, o modelo e o desenho 3D.
6. **Busway:** com o caminho do QDC ao shaft desenhado e selecionado.

No relatório, a seção *Centro de medição* mostra a solução que está desenhada (o busway, se houver; senão a gerada; senão a mais barata) e a seção *Busway* traz a queda de tensão trecho a trecho e as caixas MEC. Deixe desenhada só uma solução: com duas, o relatório avisa.

A **descentralizada** põe um conjunto de medição **em cada andar** com unidades, com um medidor por unidade: um andar com 10 apartamentos ganha uma caixa coletiva com 10 medidores, no próprio andar. Nas opções avançadas, *Caixa no andar* troca a caixa coletiva pelas caixas P ou E, e *Andares por centro* junta vários andares num centro só. Ela precisa de pelo menos 2 andares com unidades; com *Andares por centro* = 0, fica de fora.

### Subida vertical (eletroduto, eletrocalha ou busway)

**Verticais ▾ > Subida vertical** leva um eletroduto, uma eletrocalha ou um busway de um pavimento a outro:

1. Crie antes os pavimentos. Se quiser que a subida comece na ponta de um eletroduto ou de uma eletrocalha, selecione o vértice dela.
2. Clique no botão e escolha na janela o tipo, **do pavimento** e **ao pavimento**, a altura de saída (do piso da origem: 0 no piso, 2800 no teto) e a de chegada (do piso do destino), e as medidas. A prévia mostra o comprimento e as lajes atravessadas.
3. Confirme e clique na planta no ponto da subida (R gira; com uma ponta selecionada, ela vai direto para lá). Cada pavimento recebe o símbolo e o texto (*sobe ao*, *passa*, *desce ao*); o 3D mostra a subida e uma barreira corta-fogo em cada laje.
4. Para mudar, selecione a subida (ou um símbolo dela) e clique de novo no botão, ou mude as propriedades no painel: os símbolos se refazem.

Os materiais (eletroduto vertical, luvas, abraçadeiras, eletrocalha com curvas e suportes, busway com junções e suportes, selagem corta-fogo) entram nos quantitativos do pavimento de baixo.

**Na rota dos circuitos:** desenhe em cada pavimento o eletroduto (ou a eletrocalha) até o ponto da subida. O circuito do quadro de um pavimento passa a chegar aos pontos do outro pela subida: a **Rota do circuito** mostra o caminho com ela, o **Montar circuitos** usa o comprimento com a subida (e a queda de tensão), e a **Ocupação** confere o diâmetro da subida. O busway não entra (é alimentador).

### SPDA (proteção contra descargas atmosféricas)

Tudo fica no botão **SPDA e aterramento ▾** da barra *Planta elétrica*:

1. Desenhe o contorno da cobertura (retângulo ou linha fechada) ou selecione o edifício. Se o projeto tiver um BEP, ponha o símbolo dele no Térreo: o anel é ligado a ele.
2. **Projeto SPDA:** escolha o nível de proteção (NP I a IV, pela análise de risco da NBR 5419-2:2026), o método de captação (malha ou captores pela esfera rolante), o material e, nas outras abas, os terminais aéreos, as hastes, o anel, a resistividade do solo e a densidade de descargas (**Ng: digite o valor do município no anexo F da NBR 5419-2:2026**; o 5 que vem no campo é só um exemplo). A prévia mostra as descidas, os comprimentos, Nd e a verificação do anel.
   Em **alumínio**, escolha a barra chata (70 ou 120 mm²) e a **fixação** (parafuso e bucha, isolador ou suporte colado): elas definem os parafusos, buchas e isoladores do quantitativo, com os códigos da Termotécnica (TEL), e os detalhes. Para os desenhos de fixação, emenda, conexões, curvas e conector de medição, use **Folhas ▾ > Detalhamentos**.
3. Confirme: a captação vai para a cobertura, e as descidas, as caixas de inspeção, as hastes e o anel para o Térreo, cada um na pasta *SPDA* do pavimento, com o 3D.
4. Para mudar, selecione o SPDA (ou um desenho dele) e clique de novo no botão. Os materiais entram nos quantitativos (grupo *SPDA*) e o memorial ganha a seção do SPDA.

Para desenhar o SPDA à mão (ou completar o gerado), o grupo tem também os componentes, que funcionam como as tomadas e os eletrodutos:

- **Explodir SPDA:** selecione o SPDA gerado e clique para transformá-lo em elementos soltos (símbolos e condutores marcados). Depois mova, apague ou acrescente o que quiser; os quantitativos acompanham. Desfazer volta o SPDA.
- **Captor Franklin**, **Terminal aéreo**, **Conector de cruzamento**, **Suporte do cabo**, **Descida do SPDA**, **Proteção da descida** e **Conector de medição:** clique no botão e depois na planta, como numa tomada (R gira, ESC encerra). Ponha os captores, terminais, conectores de cruzamento e descidas na Cobertura, e o conector de medição e a proteção no Térreo. Os suportes são contados sozinhos a cada metro de cabo; se desenhar suportes num pavimento, valem os desenhados.
- **Condutor SPDA:** desenhe as linhas (captação na cobertura, anel em volta do edifício no Térreo), selecione-as e clique. Escolha a função, o material e a seção (a mínima da norma vem sugerida). A linha fica cor de cobre, com o tipo de linha da função, e ganha o cabo 3D; o anel fica 0,5 m abaixo, enterrado. Em alumínio, a captação e a descida são em barra chata, em cinza.

Os metros de cabo, os suportes e os componentes entram nos quantitativos (grupo *SPDA*), e a legenda mostra os símbolos e os tipos de linha usados.

Os outros botões do grupo (haste, caixa de inspeção, BEP, BEL, condutor de cobre nu e resistência de terra) servem para o aterramento das instalações elétricas.

### Prumadas verticais

**Verticais ▾ > Prumadas verticais** projeta as prumadas de energia, dados e telefonia, interfone e iluminação de emergência pelo shaft:

1. Crie antes os pavimentos (e, se quiser, a planilha do centro de medição: as unidades de cada andar vêm dela).
2. Clique no botão, marque os sistemas, confira a tabela de andares e as quantidades por unidade e veja a prévia de cada trecho.
3. Confirme e clique na planta, no ponto do shaft. Cada pavimento recebe o símbolo das prumadas, com uma seta para cada apartamento e o número dele numa bolinha, metade de cada lado da prumada (B101 no subsolo, 01 no térreo, 101 no 1º pavimento; o número do andar vem do nome do pavimento), e o esquema vertical fica ao lado, também com as bolinhas em cada andar e o cabo da energia em cada trecho (`12 × (4 × 16 mm²)`: 12 alimentadores de 4 condutores). Gire o objeto (tecla R na inserção, ou mudando a rotação dele) e os símbolos giram junto, com os textos sempre legíveis. Vistos de cima com todos os pavimentos à mostra, os símbolos dos andares ficam um em cima do outro: deixe visível só o pavimento que está desenhando.
4. Para mudar, selecione as prumadas e clique de novo no botão: o 3D, os símbolos e o esquema são refeitos.

O 3D mostra os eletrodutos e as caixas de passagem de cada andar; os materiais entram nos quantitativos e o relatório traz uma seção própria.

O luminotécnico fica em **Iluminação ▾ > Luminotécnico** (com o retângulo do ambiente selecionado), e a resistência de terra em **SPDA e aterramento ▾ > Resistência de terra**. Os dois entram no memorial do relatório: o luminotécnico guarda o cálculo no retângulo do ambiente, e a resistência de terra, ao clicar em **Gravar no projeto**, na planilha *Cálculo de aterramento*.

## 11. Documentos e folhas finais

1. **Documentos ▾ > Legenda** e **Notas:** desenham a legenda dos símbolos usados e as notas numeradas. O eletroduto que mais se repete entra sozinho nas notas, e a planta impressa mostra só os diferentes.
2. **Documentos ▾ > Quantitativos:** grava a lista de materiais em CSV, XLSX e PDF, no total e por pavimento. **Planilha quantitativos** põe a mesma lista numa planilha dentro do projeto (pasta *Planilhas*); clique de novo para atualizar.
   - **Revisão de componentes:** cria a planilha com todos os componentes e a coluna *Verificação* (sem circuito, sem comando, fora de pavimento, símbolos sobrepostos...). Corrija nas colunas em amarelo e clique de novo: *Sim* leva as mudanças aos objetos.
3. **Modelo 3D ▾ > Modelo 3D completo:** gera as caixas, os eletrodutos e as eletrocalhas em 3D (necessário para os cortes).
4. **Folhas ▾ > Folhas do projeto:** monta de uma vez a planta de cada pavimento (com legenda e notas), os diagramas, os detalhes e o quantitativo, com carimbo e escala. O quantitativo que não cabe numa folha é dividido em colunas e, se preciso, em mais folhas, com o cabeçalho repetido. Clique de novo depois de mudar o projeto. Para escolher os detalhes, use antes **Folhas ▾ > Detalhamentos**: ele lista os detalhes típicos que o projeto usa (alturas de montagem, eletrodutos embutidos, caixa de passagem, eletrocalha, quadros (como você os editou em **Detalhe do quadro**), aterramento, SPDA), desenha-os cotados ao lado da planta, grava a planilha *Detalhamentos* e monta as folhas de detalhes.
   A janela também pergunta a disciplina e a fase do projeto, que aparecem em destaque, com fundo colorido, no carimbo de todas as folhas. Para mudar depois, edite as linhas *Carimbo: disciplina* e *Carimbo: fase do projeto* em **Projeto > Parâmetros**; numa folha só (por exemplo, uma folha *As built*), preencha a propriedade *CarimboFase* (ou *CarimboDisciplina*) da folha.
   Para uma folha avulsa: **Folhas ▾ > Nova folha** cria uma prancha (A0 a A4) com carimbo.
5. Selecione o que vai na prancha (o pavimento, o diagrama unifilar, a legenda, a planilha do quadro de cargas) e clique em **Folhas ▾ > Inserir na folha**. A escala é escolhida sozinha.
6. **Folhas ▾ > Corte na folha** e **Detalhe na folha:** a partir de uma linha ou de um círculo desenhados na planta.
7. **Folhas ▾ > Atualizar folhas** depois de qualquer mudança no projeto.

**Carimbo:** preencha uma vez, em **Projeto ▾ > Parâmetros**, as linhas *Carimbo: projeto, obra, cliente, desenho, responsável técnico e CREA/CFT*: elas aparecem em todas as folhas e mudam em todas quando você as muda. O conteúdo, a data e a revisão de cada folha ficam nas propriedades dela (grupo *Carimbo*). A numeração (01/03...) e a escala são automáticas. Também dá para editar o campo com dois cliques na própria folha: o texto vai para o parâmetro e para as outras folhas.
8. **Documentos ▾ > Relatório PDF:** o memorial descritivo e de cálculo completo, com capa, sumário, parâmetros e normas, previsão de cargas e luminotécnico por ambiente, quadro de cargas, demanda, cada circuito verificado passo a passo (fórmula e valores), DR, curto-circuito, gerador, centro de medição e busway (comparação de custos, solução adotada, alimentadores, queda trecho a trecho e caixas MEC), luminotécnico dos ambientes, aterramento (hastes, BEP, cabo de cobre nu e a resistência de terra com as contas), SPDA (Nd, captação, descidas e a verificação do anel), ocupação dos eletrodutos, avisos, materiais, diagramas e a vista 3D. Gere antes os diagramas e, se quiser essas seções, o estudo de curto, o gerador e a resistência de terra gravada. O que não atende sai em vermelho e é listado em *Avisos e limitações*.

Para imprimir, use os botões de exportação do TechDraw com a folha aberta.

**BIM e IFC:** todo objeto da bancada recebe a classe IFC e as propriedades para a exportação (veja no painel de propriedades, grupos *IFC* e *IFC Attributes*): a tomada é `IfcOutlet`, a luminária `IfcLightFixture`, o interruptor `IfcSwitchingDevice`, a caixa de passagem `IfcJunctionBox`, o quadro `IfcElectricDistributionBoard`, o eletroduto e a eletrocalha `IfcCableCarrierSegment`, o busway `IfcCableSegment`. As propriedades seguem os conjuntos do IFC4 (tensão, potência, fator de potência, polos, diâmetro, largura...) e o conjunto *Circuits_Eletrica* (circuito, quadro, comando, pavimento, altura de montagem); o `Tag` é o circuito (`QD1-C3`). Elas se atualizam sozinhas quando o objeto muda. **BIM e IFC ▾ > Propriedades BIM** grava tudo de uma vez (use em projetos antigos), e **BIM e IFC ▾ > Exportar IFC** grava o arquivo `.ifc`: gere antes o **Modelo 3D completo**, porque no IFC vão os sólidos (as caixas, os tubos, as eletrocalhas, os quadros); os símbolos 2D viram anotações. Para os pavimentos virarem andares no IFC, use níveis da bancada BIM.

### Esconder e mostrar o 3D

O botão **Esconder/mostrar 3D**, na barra *Modelo e biblioteca* (e em **Modelo 3D ▾**), esconde de uma vez todos os 3D da bancada (caixas, eletrodutos, eletrocalhas, quadros, prumadas, medição, SPDA e o corpo dos componentes da biblioteca) e deixa a planta livre. Clique de novo para mostrar. As paredes e os símbolos continuam visíveis, o que você já tinha escondido continua escondido, e os cortes das folhas não mudam. Enquanto o 3D está escondido, dá para editar a planta: o que a bancada refaz sozinha continua escondido. O **Modelo 3D completo** mostra tudo outra vez.

### Vista GPU (teste)

**Modelo 3D ▾ > Vista GPU (teste)** abre uma aba com o mesmo modelo, desenhado pela placa de vídeo com uma tecnologia mais nova (wgpu). É um protótipo para trabalhar em projetos pesados: os botões da bancada, do Draft e do BIM funcionam nela, com os snaps. No primeiro clique, a bancada pergunta se pode instalar as bibliotecas (cerca de 11 MB).

| Ação | Efeito |
|---|---|
| Girar, mover e aproximar | Como na vista normal: os mesmos botões do seu estilo de navegação (no estilo CAD: botão do meio move, meio + esquerdo gira, roda aproxima) |
| Clicar no cubo de navegação, no canto | Topo, Frente, Direita, isométrica pelos cantos do cubo, setas para girar |
| Botão direito | Menu da vista do FreeCAD |
| Arrastar com o botão esquerdo sobre um objeto **já selecionado** | Move todos os selecionados, com snap |
| Clique | Seleciona a face, a aresta ou o vértice sob o cursor (fica verde), também no FreeCAD |
| Clicar de novo no mesmo lugar | Seleciona o objeto inteiro |
| Ctrl + clique | Soma à seleção ou tira dela |
| Arrastar um retângulo **da esquerda para a direita** (azul) | Seleciona só o que está inteiro dentro |
| Arrastar um retângulo **da direita para a esquerda** (verde tracejado) | Seleciona tudo o que o retângulo toca |

**Selecionar área.** No estilo CAD e nos outros em que o botão esquerdo sozinho não gira a vista, basta arrastar no vazio ou sobre um objeto não selecionado. Nos estilos em que ele gira (Inventor, Gesture e OpenSCAD), ou para começar sobre um objeto já selecionado, clique antes em **Selecionar área** ou use **Shift+B**. Ctrl soma à seleção e ESC cancela. Os textos também entram, e os objetos atrás de outros também.

**Inserir e desenhar.** Clique em Tomadas, Iluminação, Comandos, Biblioteca, Eletroduto, Linha, Mover do Draft, Ambientes nas paredes e outros, e use o mouse na própria aba. As teclas são as de sempre (R gira, Espaço alinha, S, L e G mudam o snap, ESC encerra), e o marcador rosa mostra o ponto em que o snap prendeu.

**Em que ponto prendeu.** Ao lado do cursor aparece o nome do snap, e o marcador muda com ele: quadrado (Extremidade), triângulo (Meio), círculo (Centro), xis (Interseção), ampulheta (Próximo), círculo com xis (Ligação: a caixa do símbolo ou a borda da eletrocalha). Sem nome, o ponto está livre. Os snaps ligados são os da barra *Snap* e do **Controle do snap**.

**Escolher um trecho ou uma ponta.** O que está sob o cursor fica amarelo, e o nome aparece embaixo (por exemplo, `Eletroduto.Edge3`). Assim, **Mudar altura** vale só para o trecho clicado, ou do vértice clicado em diante, e a **Subida vertical** sai da ponta clicada.

**Mover arrastando.** Enquanto arrasta: R gira 90° (Shift+R, 45°), Shift mantém a direção, S, L e G mudam o snap e ESC cancela. A altura do objeto não muda, e tudo é um passo do Desfazer. Funciona olhando de cima ou inclinado; de frente ou de lado, ele não move o objeto.

**Navegação.** O estilo é o escolhido no FreeCAD (canto inferior direito da janela, ou *Editar > Preferências > Exibição > Navegação*), assim como o canto e o tamanho do cubo, a animação e o centro do giro. Dá para mover e aproximar a vista no meio de um comando, por exemplo entre os dois pontos de um eletroduto.

**O que ainda é na vista normal:** editar um Sketch (a bancada passa para ela sozinha). Para voltar a ela a qualquer momento, clique na aba do projeto, embaixo.

A aba acompanha as mudanças do projeto. **Comparar** gira o modelo nas duas vistas e mostra o tempo de cada quadro: quanto menor, mais leve. Os componentes da biblioteca aparecem também quando são links. As cotas do Draft ainda não aparecem nela.

### Folha GPU (teste)

**Folhas ▾ > Folha GPU (teste)** faz o mesmo com as folhas: mostra a prancha do TechDraw, com carimbo, desenhos, tabelas e títulos, desenhada pela placa de vídeo. Não precisa abrir a página do TechDraw. Se uma folha ou vista estiver selecionada, a janela abre nela; a lista em cima troca de folha.

| Ação | Efeito |
|---|---|
| Arrastar | Move a folha |
| Roda | Aproxima no ponto do cursor |
| Clique (Ctrl soma) | Seleciona a vista também no FreeCAD |
| **Vista selecionada** | Enquadra a vista clicada |
| **Abrir no TechDraw** | Abre a página normal, para editar ou exportar o PDF |
| **Comparar** | Mostra o tempo de cada quadro aqui e no TechDraw |

A janela acompanha as mudanças da folha. Cotas, balões, hachuras, cortes, linhas ocultas e imagens do TechDraw aparecem como na página dele, e clicar numa cota a seleciona. Se algo ficar de fora, a linha de baixo diz o quê. Muito de perto, as letras perdem nitidez; no PDF, não.

## 12. Problemas comuns

| Sintoma | O que fazer |
|---|---|
| O comprimento ou a queda não aparecem na planilha de circuitos | A rede de eletrodutos não chega ao símbolo do quadro. Use **Conectar às caixas** e confira com **Rota do circuito**. |
| O grupo de DR não aparece no unifilar | Confira se o nome na coluna Q é exatamente igual (sem espaço a mais) e gere o unifilar de novo. |
| Um circuito do grupo continua com DR próprio | Gere o diagrama de novo: a coluna Q manda mais que a coluna J. |
| O símbolo entrou no pavimento errado | Ative o pavimento certo (**Projeto ▾ > Pavimento** ou duplo clique no nível do BIM) ou use **Mover para pavimento**. |
| O 3D dos eletrodutos não acompanha a mudança | Confira a preferência `AtualizarVerticais` ou use **Modelo 3D completo**. |
| A folha mostra a planta antiga | **Folhas ▾ > Atualizar folhas**. |
| As linhas saem grossas ou finas demais na impressão | Mude a **Espessura das linhas** em **Folhas do projeto** ou, na folha ou no desenho selecionado na árvore, a propriedade **Espessura Linha** (grupo *Impressão*), em mm no papel. O padrão é 0,35; 0,13 a 0,25 deixa os símbolos pequenos mais nítidos. |
| A tabela da folha (quantitativo, circuitos) sai com símbolos no lugar das letras | **Folhas ▾ > Atualizar folhas** troca a fonte da tabela por uma comum. |
| Os diagramas ficaram brancos depois de abrir o projeto | Projetos gravados antes desta versão: **Documentos ▾ > Sketches em preto** uma vez e salve. |
| A descida até a tomada não aparece no 3D | Gere o **Modelo 3D**: ela sai junto com o tubo do eletroduto. |
| O centro de medição diz "Nenhum andar com unidades" | Preencha a coluna C (unidades) da planilha *Centro de medição*. |
| A medição descentralizada não aparece na lista | Precisa de 2 andares com unidades e *Andares por centro* maior que 0 (opções avançadas do Centro de medição). |
| A coluna de medição é criada mas não aparece (FreeCAD 1.1) | Corrigido nesta versão: o 1.1 lê a cor das peças de outro jeito e a coluna ficava transparente. Atualize a bancada e reabra o projeto: a cor é refeita ao abrir. |
| A coluna de medição se dividia em grupos de 4 caixas | Era a soma das unidades sem diversidade passando de 300 A. Agora cada agrupamento recebe até 30 caixas; informe a *Demanda total* do cálculo de demanda para o disjuntor geral e o ramal saírem certos. |
| Onde informo a demanda das colunas de medição? | No formulário da coluna, logo abaixo de *Medidores*: **Demanda total (diversificada)**, ou a **demanda média por unidade**, que calcula a total. |
| Não acho o centro de medição gerado | Ele fica na pasta *Busway e medição* do pavimento, sobre o símbolo de medição agrupada (ou na origem). Depois de gerar, os objetos ficam selecionados: use **Ver seleção**. |
| O PDF não é gerado | Falta a biblioteca `reportlab`: aceite a instalação que o botão oferece. |

> **Atenção:** os dimensionamentos são simplificados e usam tabelas e valores de catálogo genéricos. Confira os resultados com as normas (NBR 5410, NBR 5419) e com os catálogos dos fabricantes antes de usar em um projeto real. Veja a seção *Limitações* do [README](../README.md).
