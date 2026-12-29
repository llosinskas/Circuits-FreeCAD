# Roteiro de apresentação da bancada Circuits

Roteiro para apresentar a bancada em partes: uma série de vídeos curtos, aulas ou uma demonstração ao vivo dividida em blocos. Cada parte tem começo, meio e fim, e pode ser apresentada sozinha. Os nomes dos botões são os que aparecem embaixo dos ícones (▾ é um grupo com lista suspensa).

## Sumário

| Parte | Tema | Tempo |
|---|---|---|
| 0 | Preparação (antes de gravar) | – |
| 1 | O que é a bancada e como ela está organizada | 5 min |
| 2 | Novo projeto e pavimentos | 8 min |
| 3 | Pontos na planta, à mão | 10 min |
| 4 | Ambientes e pontos automáticos | 10 min |
| 5 | Circuitos, comandos e identificação | 8 min |
| 6 | Infraestrutura: fiação automática, eletrodutos e eletrocalhas | 15 min |
| 7 | Quadro: planilhas e dimensionamento pela NBR 5410 | 12 min |
| 8 | Diagramas unifilar e multifilar | 8 min |
| 9 | Cálculos | 12 min |
| 10 | Edifícios: centro de medição e prumadas | 15 min |
| 11 | Modelo 3D, BIM e IFC | 10 min |
| 12 | Documentos: quantitativos, memorial e folhas | 12 min |
| 13 | Encerramento | 3 min |
| – | Versão curta: demonstração de 10 minutos | 10 min |

Em cada parte: **objetivo**, **prepare antes**, **roteiro** (o que clicar e o que falar), **resultado para mostrar**, **cuidados** e o **gancho** para a próxima.

---

## Parte 0 – Preparação (antes de gravar)

**Programa**
- FreeCAD 1.1 com a bancada instalada pelo Gerenciador de Addons (ou a pasta em `Mod/`).
- Bibliotecas Python: na primeira ativação a bancada pergunta se pode instalar o `reportlab` (relatório e quantitativos em PDF). Responda antes de gravar, para a pergunta não aparecer no vídeo.
- Para a Parte 11, o IfcOpenShell (vem com o FreeCAD 1.1 na maioria das instalações).
- Ative a bancada pelo seletor: **Engenharia**.

**Arquivos de exemplo** (um por parte, para cada vídeo começar pronto)

1. `casa_00_arquitetura.FCStd`: casa térrea desenhada com a bancada BIM: paredes, portas (*Door*) e espaços (*Space*) de sala, cozinha, dois quartos, banheiro e área de serviço.
2. Ao fim de cada parte, salve com o número da parte (`casa_02_projeto.FCStd`, `casa_03_pontos.FCStd`...). Se algo der errado durante a gravação, você abre o arquivo da parte anterior e continua.
3. `predio_00.FCStd` para a Parte 10: só o projeto criado com *Residencial multifamiliar* (subsolo, 4 andares, cobertura, 4 apartamentos por andar).

**Tela**
- Vista de cima (tecla `2` ou *Top*), fundo claro, zoom na planta.
- Painel de propriedades visível: várias partes mostram propriedades (circuito, comando, potência, IFC).
- Ctrl+Z desfaz o comando inteiro: use sem medo durante a gravação.
- Se mudar o código no meio do caminho: **Elétrica > Outros > Reiniciar Bancada**.

---

## Parte 1 – O que é a bancada e como ela está organizada (5 min)

**Objetivo:** mostrar o que a bancada faz e onde está cada coisa.

**Prepare antes:** `casa_00_arquitetura.FCStd` aberto, bancada ativa.

**Roteiro**
1. *Fala:* "Circuits é uma bancada do FreeCAD para projeto elétrico residencial, comercial e industrial: planta, eletrodutos, quadros, diagramas, cálculos pela NBR 5410, 3D, IFC e o memorial em PDF. É gratuita, de código aberto e toda em português."
2. Mostre as quatro barras próprias, da esquerda para a direita, na ordem do trabalho:
   - **Planta elétrica**: Projeto, Ambientes, Tomadas, Energia, Iluminação, Comandos, Circuitos, Aterramento.
   - **Infraestrutura**: Eletrodutos, Eletrocalhas, Verticais, Fios e rotas.
   - **Quadros e documentos**: Quadros, Medição, Dados do quadro, Montar circuitos, Diagramas, Cálculos, Documentos, Folhas.
   - **Modelo e biblioteca**: Modelo 3D, BIM e IFC, Biblioteca, Apoiar.
3. Abra um grupo pela seta (▾) e mostre que o botão passa a exibir o último comando usado.
4. Mostre o menu **Elétrica**: os mesmos comandos, nos mesmos grupos.
5. Mostre as barras nativas enxutas (*Desenho*, *Modificador*, *Snap*, *Arquitetura*): só o que se usa em planta.
6. *Fala:* "Todo comando é um passo do Desfazer, os botões ficam apagados sem documento aberto e as mensagens dizem o que fazer quando falta alguma coisa."

**Resultado para mostrar:** as barras e o menu Elétrica.

**Gancho:** "Vamos começar um projeto."

---

## Parte 2 – Novo projeto e pavimentos (8 min)

**Objetivo:** criar o projeto com os dados que vão para o carimbo, os cálculos e os pavimentos.

**Prepare antes:** `casa_00_arquitetura.FCStd`.

**Roteiro**
1. **Projeto ▾ > Novo projeto**. Percorra as quatro abas:
   - **Identificação**: projeto, obra, cliente, responsável, registro, desenhista. *Fala:* "Isto vai sozinho para o carimbo de todas as folhas."
   - **Edificação e pavimentos**: escolha *Residencial unifamiliar* e mostre que ele sugere os pavimentos. Troque para *Residencial multifamiliar* para mostrar subsolo, andares, cobertura e unidades por andar; volte para unifamiliar.
   - Deixe marcada **Pavimentos como níveis da bancada BIM**. *Fala:* "Os pavimentos viram níveis do BIM, que no IFC viram andares."
   - **Fornecimento de energia**: concessionária, sistema 127/220 V, bifásico, esquema TN-S, curto na entrada.
   - **Condutores e proteção**: cobre, PVC, temperatura, curvas, DR.
2. Aceite. Mostre a árvore: edifício do BIM com o nível *Térreo* e as pastas *Planilhas*, e mais tarde *Diagramas*, *Documentos* e *Folhas*.
3. **Projeto ▾ > Parâmetros**: abra a planilha de parâmetros e mostre que dá para editar depois.
4. Clique de novo em **Novo projeto**: ele abre como *Editar projeto elétrico*, com tudo preenchido.
5. Mencione: **Pavimento** (definir ou ativar), **Nível do BIM**, **Mover para pavimento**, **Importar DWG/DXF** (a planta de arquitetura no pavimento selecionado) e **Importar QET** (QElectroTech).

**Resultado para mostrar:** árvore organizada e planilha de parâmetros.

**Cuidados:** pavimentos que saem da lista do diálogo não são apagados (de propósito).

**Gancho:** "Com o projeto criado, vamos colocar os pontos."

---

## Parte 3 – Pontos na planta, à mão (10 min)

**Objetivo:** mostrar a inserção com o mouse e as teclas de produtividade.

**Prepare antes:** `casa_02_projeto.FCStd`, vista de cima.

**Roteiro**
1. **Tomadas ▾ > Tomada baixa**. Mostre que o símbolo segue o mouse e:
   - **clique** fixa e já começa a próxima (insere em sequência);
   - **R** gira 90° (Shift+R, 45°), e a rotação passa para a próxima;
   - **Espaço** alinha com o vizinho mais próximo (um eixo, depois o outro, depois solta);
   - **L** liga ou desliga o alinhamento automático;
   - **ESC** encerra.
2. Coloque tomadas na sala, uma tomada média na cozinha e uma de piso.
3. **Energia ▾ > Chuveiro** no banheiro; **Iluminação ▾ > Luz de teto** nos ambientes.
4. **Comandos ▾ > Interruptor simples**, **paralelo** e **intermed.**, e **Interruptor + tomada** (as duas peças na mesma caixa, em circuitos diferentes); mencione botão de campainha, cigarra e fotocélula.
5. Selecione um ponto e mostre o painel de propriedades: potência, tensão, ligação, circuito, comando, altura 3D.
6. Selecione três tomadas desalinhadas: **Alinhar** (atalho A, L; o primeiro selecionado é a referência) e **Distribuir** (A, D).
7. **Escala dos símbolos**: mostre que ajusta o tamanho de todos de uma vez.
8. **Documentos ▾ > Legenda**: a legenda só com os símbolos usados.
9. Mencione o **Aterramento ▾**: haste, caixa de inspeção, BEP e condutor de cobre nu.

**Resultado para mostrar:** planta com pontos alinhados e a legenda.

**Cuidados:** cada símbolo vai para a pasta do tipo dele dentro do pavimento ativo (*Térreo > Tomadas*...). Mostre isso na árvore.

**Gancho:** "Dá para fazer tudo isso em um clique, pela NBR 5410."

---

## Parte 4 – Ambientes e pontos automáticos (10 min)

**Objetivo:** gerar tomadas, luzes e interruptores pela norma a partir da arquitetura.

**Prepare antes:** `casa_02_projeto.FCStd` (sem os pontos da Parte 3). A arquitetura precisa ter os *Space* e as portas (*Door*) do BIM.

**Roteiro**
1. **Ambientes ▾ > Ambientes**: sem seleção, cria um contorno por espaço do BIM, com nome, tipo (sugerido pelo nome: "Cozinha", "WC"...), área e perímetro.
2. **Ambientes ▾ > Pontos automáticos**: mostre a prévia, uma linha por ambiente com portas, tomadas, potências, iluminação e equipamentos.
3. Clique num ambiente e responda as perguntas ao lado:
   - **porta**: a do BIM, sem porta ou a parede da porta;
   - **pia/bancada** (cozinha e área de serviço) ou **lavatório** (banheiro);
   - **chuveiro** (banheiro), **ar-condicionado** (quartos e sala);
   - **lâmpada e pé-direito** do luminotécnico.
4. *Fala sobre a norma:* "As tomadas seguem o item 9.5.2 da NBR 5410: na cozinha, uma a cada 3,5 m de perímetro, com as de 600 VA em cima da bancada; na sala e nos quartos, uma a cada 5 m."
5. *Fala sobre a iluminação:* "As luminárias saem pelo método dos lúmens, mas com espaçamento mínimo: o banheiro e o quarto pequeno ficam com uma luminária, e a prévia diz quantos lúmens ela precisa ter." Mostre esse texto no resumo do ambiente.
6. Confirme. Mostre na planta:
   - tomadas espalhadas, fugindo das portas e dos cantos;
   - **interruptor ao lado da porta**, a 15 cm do batente, do lado da fechadura;
   - luzes e interruptor já ligados pela mesma letra de comando.
7. Repita o comando num ambiente: os pontos gerados antes são substituídos, e os que você colocou à mão ficam.

**Resultado para mostrar:** a casa inteira com pontos em menos de um minuto.

**Cuidados:**
- Os pontos saem **sem circuito** (próxima parte).
- Sem porta do BIM, o interruptor vai para um canto e a prévia avisa; informe a parede da porta.
- O espaçamento mínimo é uma regra prática da bancada, não da norma: diga isso se o público for técnico.

**Gancho:** "Agora vamos dizer de que circuito é cada ponto."

---

## Parte 5 – Circuitos, comandos e identificação (8 min)

**Objetivo:** atribuir circuitos e mostrar a identificação na planta.

**Prepare antes:** `casa_04_automaticos.FCStd`.

**Roteiro**
1. Selecione as luzes da casa: **Circuitos ▾ > Definir circuito** → circuito 1.
2. Tomadas da sala e dos quartos: circuito 2; cozinha e área de serviço: circuito 3; chuveiro: circuito 4.
3. **Ligar interruptor**: selecione um interruptor e as luzes dele, e mostre a letra de comando gravada nos dois.
4. **Identificar pontos**: o circuito, o comando e a potência aparecem em cada símbolo (nas luminárias, dentro do círculo); os cabos e a bitola, nos eletrodutos, depois da fiação automática.
5. Mude o circuito de um ponto com **Definir circuito**: a identificação se atualiza sozinha.
6. **Fios e rotas ▾ > Fiação**: as marcas da NBR 5444 em cada ponto (fase, neutro com bolinha, retorno com bandeirinha, terra com barra em T). Mostre a legenda com as marcas usadas.

**Resultado para mostrar:** planta identificada com a simbologia de fiação.

**Gancho:** "Falta o caminho dos fios: os eletrodutos."

---

## Parte 6 – Infraestrutura: fiação automática, eletrodutos e eletrocalhas (15 min)

**Objetivo:** mostrar a rede de eletrodutos, automática e à mão.

**Prepare antes:** `casa_05_circuitos.FCStd` com o símbolo do quadro: **Quadros ▾ > Quadro de distribuição** (sigla QD1).

**Bloco A – Fiação automática (5 min)**
1. **Fios e rotas ▾ > Fiação automática**. Leia a pergunta em voz alta: ela explica o que vai acontecer.
2. *Fala:* "Ela traça a árvore de eletrodutos de menor comprimento a partir do quadro: pelo teto entre o quadro e as luzes, descendo para interruptores e tomadas, as tomadas baixas ligadas pelo piso, e cada interruptor saindo da luz que ele comanda."
3. Mostre o resultado: eletrodutos de caixa a caixa, o `Ø3/4"` de um lado e os fios do outro (`C1 #1,5 F+R`), e o resumo com metros pelo teto e pelo piso.
4. Apague um eletroduto, desenhe outro caminho à mão e rode de novo: o seu é mantido e usado.

**Bloco B – Eletroduto à mão (4 min)**
1. **Eletrodutos ▾ > Eletroduto** sem seleção: abre a linha do Draft. Mostre o **snap de ligação** prendendo a ponta na caixa do símbolo.
2. Selecione as linhas e clique de novo: diâmetro, flexível ou rígido, material, instalação e altura.
3. Mostre as caixas de passagem criadas nas derivações e as siglas das curvas (C90, C45).
4. **Mudar altura** num vértice: a descida com as curvas, o símbolo de subida/descida e o 3D se refazem sozinhos.
5. Mencione **Editar descidas**, **Dividir trecho** e **Conectar às caixas**.

**Bloco C – Eletrocalhas (3 min)**
1. Desenhe uma linha, selecione e use **Eletrocalhas ▾ > Bandeja/leito**: tipo, largura, aba, altura.
2. Mostre a linha dupla com curvas e tês, as siglas e, com uma segunda eletrocalha mais estreita, a redução.
3. **Suportes**: suportes 2D e 3D a cada vão.
4. Leve um eletroduto até a borda da eletrocalha: vira uma saída `SH Ø3/4"`.

**Bloco D – Conferências (3 min)**
1. **Rota do circuito**: selecione um ponto e veja por onde passa o cabo (`QD1 → Eletroduto → ... → T4`).
2. **Ocupação eletrodutos**: a taxa da NBR 5410 (53/31/40 %), a planilha e a oferta de aumentar os pequenos.
3. **Verticais ▾ > Subidas e descidas** e **Detalhar verticais**: símbolos e detalhes em elevação.

**Resultado para mostrar:** a planta com a infraestrutura completa e os fios em cada trecho.

**Cuidados:**
- A fiação automática precisa do símbolo do quadro na planta.
- Os eletrodutos automáticos são retos e não desviam de paredes nem separam circuitos: use-a como ponto de partida e ajuste à mão.

**Gancho:** "Com o comprimento real de cada circuito, dá para dimensionar o quadro."

---

## Parte 7 – Quadro: planilhas e dimensionamento pela NBR 5410 (12 min)

**Objetivo:** do ponto na planta ao quadro dimensionado.

**Prepare antes:** `casa_06_infra.FCStd`.

**Roteiro**
1. Selecione o símbolo QD1: **Dados do quadro ▾ > Planilha do quadro**. Preencha disjuntor geral, fases, origem; mostre a planilha de circuitos criada junto.
2. **Montar circuitos**: soma os pontos de cada circuito e dimensiona pela NBR 5410. Mostre a janela de resumo e a planilha de circuitos:
   - corrente, cabo, disjuntor, curva (B na iluminação, C nas tomadas), DR;
   - **comprimento** (vem da rede de eletrodutos), **queda** e o **critério** que definiu o cabo.
3. **Balancear fases**: distribui os circuitos entre as fases com o menor desequilíbrio; mostre o antes e o depois.
4. **Quadro de cargas**: oferece criar as reservas da norma e monta a tabela de carga por fase.
5. DR por grupo: na coluna Q da planilha de circuitos, escreva `DR1` em três circuitos (explique já que aparece na Parte 8). Mostre a coluna IDR na planilha do quadro.
6. **Componentes**: lista de disjuntores, DRs, DPS, barramentos e módulos.

**Resultado para mostrar:** planilha de circuitos dimensionada e a lista de componentes.

**Cuidados:** as tabelas da NBR 5410 foram transcritas e devem ser conferidas; o método de instalação é B1. Diga isso se o público for técnico.

**Gancho:** "Com o quadro pronto, os diagramas saem sozinhos."

---

## Parte 8 – Diagramas unifilar e multifilar (8 min)

**Objetivo:** gerar os diagramas a partir das planilhas.

**Prepare antes:** `casa_07_quadro.FCStd`.

**Roteiro**
1. **Diagramas ▾ > Unifilar**: disjuntor geral, DPS, IDR, barramento, neutro e terra, um circuito por linha com proteção, fases, seção e potência.
2. Mostre o DR do grupo `DR1`: um DR alimentando os três circuitos por um sub-barramento.
3. Mude o disjuntor de um circuito na planilha e gere de novo: o diagrama acompanha.
4. **Diagramas ▾ > Multifilar**: um condutor por fase, os polos dos disjuntores e o DR abraçando fases e neutro.
5. Mova um diagrama e gere de novo: ele volta para onde você deixou.

**Resultado para mostrar:** unifilar e multifilar lado a lado.

**Gancho:** "Agora os cálculos que completam o projeto."

---

## Parte 9 – Cálculos (12 min)

**Objetivo:** mostrar os formulários de cálculo.

**Prepare antes:** `casa_08_diagramas.FCStd`.

**Roteiro**
1. Mostre como funciona um formulário: no máximo quatro campos principais, as listas prontas que preenchem o resto, as **opções avançadas**, o recálculo a cada mudança e **Restaurar padrões**.
2. **Cálculos ▾ > Demanda**: potência instalada e demandada no quadro, que o unifilar mostra.
3. **Curto-circuito**: o primeiro clique cria a planilha das barras (entrada e quadros), o segundo calcula pela IEC 60909 e grava o I″k3 em cada quadro.
4. **Gerador diesel**: planilha de cargas no primeiro clique, dimensionamento no segundo e **Gravar e gerar diagrama** com o QTA.
5. **Fator de potência** e **Partida de motor**: só mostram o resultado; a partida pode inserir o motor na planta.
6. **Pressurização** e **Bomba de recalque**: inserem o motor como ponto de força.
7. **Iluminação ▾ > Luminotécnico**: com um retângulo selecionado, distribui as luminárias e grava o cálculo para o memorial.
8. **Aterramento ▾ > Resistência de terra**: hastes em linha e **Gravar no projeto**.

**Resultado para mostrar:** o curto gravado no unifilar e o diagrama do gerador.

**Cuidados:** os valores típicos (gerador, motores, curva de utilização) não são de fabricante; troque o exemplo de entrada do curto pelo da concessionária.

**Gancho:** "Num prédio, a bancada vai além da planta."

---

## Parte 10 – Edifícios: centro de medição e prumadas (15 min)

**Objetivo:** mostrar os recursos para edifícios.

**Prepare antes:** `predio_00.FCStd` (multifamiliar com unidades por andar).

**Bloco A – Centro de medição (Enel SP) (9 min)**
1. **Medição ▾ > Centro de medição**: o primeiro clique cria a planilha com os pavimentos e as unidades do Novo projeto; preencha a demanda por unidade.
2. Clique de novo: o formulário compara **agrupado**, **descentralizado** e **busway**, com custos, e recomenda o mais barato.
3. **Gerar centro de medição**: escolha a solução; aparecem as colunas em 3D, o abrigo e os textos.
4. Selecione uma coluna e mude o número de medições no painel: o 3D se refaz (é paramétrico). Alterne a representação *Sólida* e *Interna*.
5. **Mural de medição**: a elevação frontal cotada, pronta para a folha.
6. Mencione **Coluna de medição** e **Busway** (com a linha do QDC ao shaft selecionada).

**Bloco B – Prumadas verticais (6 min)**
1. **Verticais ▾ > Prumadas verticais**: escolha energia, dados, interfone e emergência; mostre a tabela de andares e a prévia.
2. Clique na planta para posicionar: o símbolo por pavimento, com uma bolinha numerada por apartamento (101, 102...), e o esquema vertical.
3. Gire o objeto: os símbolos acompanham.

**Resultado para mostrar:** colunas de medição em 3D, o mural e o esquema das prumadas.

**Cuidados:** preços, medidas de busway e caixas MEC são de referência; a escolha dos andares do descentralizado deve ser confirmada com a concessionária.

**Gancho:** "Tudo isso também existe em 3D e em BIM."

---

## Parte 11 – Modelo 3D, BIM e IFC (10 min)

**Objetivo:** do 2D ao modelo 3D e ao IFC.

**Prepare antes:** `casa_09_calculos.FCStd`.

**Roteiro**
1. **Modelo 3D ▾ > Modelo 3D completo**: caixas de todos os pontos, tubos dos eletrodutos com as curvas e descidas, eletrocalhas, suportes e o quadro. Gire a vista. **Esconder/mostrar 3D**, ao lado, volta à planta e traz o 3D de novo.
2. Mostre a tomada dentro da parede e a descida do teto até a caixa.
3. **Quadro 3D**: o quadro com os disjuntores, DRs, DPS e barramentos na ordem de montagem, nas fileiras DIN.
4. Selecione uma tomada e mostre os grupos *IFC* e *IFC Attributes*: `IfcOutlet`, `Tag` = `QD1-C2`, os psets com tensão, potência e polos.
5. Mude o circuito: as propriedades BIM se atualizam sozinhas.
6. **BIM e IFC ▾ > Exportar IFC**: grave o arquivo e abra num visualizador IFC (BIMvision, por exemplo), mostrando as classes e propriedades.

**Resultado para mostrar:** o modelo 3D e o IFC aberto fora do FreeCAD.

**Cuidados:** gere o Modelo 3D completo antes de exportar (vão os sólidos); para os pavimentos virarem andares no IFC, use níveis do BIM (o padrão do Novo projeto).

**Gancho:** "Falta entregar: quantitativos, memorial e pranchas."

---

## Parte 12 – Documentos: quantitativos, memorial e folhas (12 min)

**Objetivo:** gerar os entregáveis do projeto.

**Prepare antes:** `casa_11_3d.FCStd`.

**Roteiro**
1. **Documentos ▾ > Quantitativos**: grava CSV, XLSX e PDF. Abra o XLSX: total, por pavimento, verticais e fiação por circuito.
2. **Planilha de notas** e **Notas**: as notas gerais desenhadas embaixo da legenda.
3. **Relatório PDF**: capa, sumário, memorial descritivo e de cálculo com as fórmulas e os valores, verificação de cada circuito, quantitativo, diagramas e vista 3D. Folheie o PDF.
4. **Folhas ▾ > Nova folha**: formato A com carimbo da NBR. Mostre o carimbo já preenchido com os dados do Novo projeto.
5. Selecione o pavimento e use **Inserir na folha**: a planta entra na maior escala que cabe, com título e escala no carimbo.
6. Desenhe uma linha na planta: **Corte na folha**. Desenhe um círculo: **Detalhe na folha**.
7. Insira o unifilar e a planilha de circuitos; **Organizar folha** arruma tudo.
8. Mude o cliente em **Parâmetros**: o carimbo de todas as folhas muda.
9. Mude algo na planta e use **Atualizar folhas**.
10. Opcional: **Folhas ▾ > Folha GPU (teste)** e **Comparar**, para mostrar a folha se movendo sem travar (abra antes da apresentação: na primeira vez ela pede para instalar as bibliotecas).

**Resultado para mostrar:** a prancha pronta e o PDF do memorial.

**Cuidados:** as vistas 2D da folha só se atualizam com **Atualizar folhas**.

**Gancho:** encerramento.

---

## Parte 13 – Encerramento (3 min)

**Roteiro**
1. Recapitule o fluxo em uma frase por parte: projeto → pontos → circuitos → eletrodutos → quadro → diagramas → cálculos → 3D/IFC → documentos.
2. *Fala sobre limites (honestidade gera confiança):* "É um pré-dimensionamento que acelera o trabalho; tabelas e valores típicos estão listados na documentação para conferência, e o responsável técnico continua sendo o projetista."
3. Onde encontrar: repositório no GitHub, o *Guia de uso* em `docs/Guia_de_uso.md`, e onde relatar problemas e sugestões (issues).
4. **Apoiar**: mostre o botão e o QR code do LivePix. *Fala:* "Se a bancada te ajudar, considere apoiar o projeto."

---

## Versão curta: demonstração de 10 minutos

Para uma apresentação única, use os arquivos prontos de cada parte e só mostre os momentos de impacto:

| Minuto | O que mostrar | Arquivo |
|---|---|---|
| 0–1 | As quatro barras na ordem do trabalho | `casa_00` |
| 1–2 | Novo projeto: abas e níveis do BIM | `casa_00` |
| 2–4 | Ambientes + Pontos automáticos (interruptor ao lado da porta, uma luminária no banheiro) | `casa_02` |
| 4–5 | Definir circuito e Identificar pontos | `casa_04` |
| 5–6 | Fiação automática com a fiação nos eletrodutos, separada por circuito | `casa_05` |
| 6–7 | Montar circuitos e o Unifilar | `casa_06` |
| 7–8 | Modelo 3D completo e Quadro 3D | `casa_09` |
| 8–9 | Relatório PDF folheado | `casa_11` |
| 9–10 | Folha com carimbo preenchido; Apoiar | `casa_11` |

## Dicas para a gravação

- Grave cada parte num arquivo separado e salve ao fim: a próxima parte começa do arquivo salvo.
- Antes de gravar, rode a parte uma vez: na primeira execução o FreeCAD carrega módulos e pode demorar.
- As janelas de resumo (Montar circuitos, Quantitativos, Fiação automática...) são boas pausas para explicar; as mensagens curtas vão para a barra de status, embaixo à esquerda.
- Se um comando der erro, Ctrl+Z desfaz tudo o que ele fez.
- Mantenha o painel de propriedades à vista: mostrar a propriedade mudando é a forma mais rápida de explicar o que um botão fez.
