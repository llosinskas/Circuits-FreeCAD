# Circuits: bancada de projeto elétrico predial para o FreeCAD

Bancada **Engenharia** para o FreeCAD 1.1: do desenho dos pontos na planta até o quadro de cargas, o diagrama unifilar e a lista de materiais, sem sair do FreeCAD.

- Planta elétrica com símbolos de tomadas, iluminação, interruptores, pontos de energia e quadros, organizados por pavimento.
- Circuitos montados a partir dos pontos, com cabo, disjuntor, DR e equilíbrio de fases.
- Planilha de circuitos por quadro, diagrama unifilar e lista de componentes do quadro.
- Rede de eletrodutos ligada às caixas, com contagem de fios e lista de verticais.
- Quantitativo de materiais em CSV, XLSX e PDF.
- Cálculos prediais: demanda, gerador diesel, luminotécnico, pressurização de escada e bomba de recalque.
- Integração com os níveis da bancada BIM e geração 3D de caixas e eletrodutos.

[![Apoiar com Pix](freecad/Circuits/Resources/Icons/apoiar_botao.svg)](https://livepix.gg/freecadcircuits)

> **Estado do projeto:** em desenvolvimento. A lógica tem testes automáticos, mas boa parte das funções novas ainda não foi validada no FreeCAD por um usuário. Os dimensionamentos são simplificados: leia [Limitações](#limitações) antes de usar um resultado em projeto real.

## Apoie o projeto

A bancada é gratuita e de código aberto. Se ela ajuda nos seus projetos, apoie o desenvolvimento com um Pix de qualquer valor pelo LivePix: clique no botão ou escaneie o QR code com o app do banco.

[![Apoiar com Pix](freecad/Circuits/Resources/Icons/apoiar_botao.svg)](https://livepix.gg/freecadcircuits)

[![QR code do LivePix: escaneie para apoiar](freecad/Circuits/Resources/Icons/apoiar_qrcode.png)](https://livepix.gg/freecadcircuits)

Dentro do FreeCAD, o botão **Apoiar** (barra *Modelo e biblioteca* e menu **Elétrica**) abre o mesmo QR code e o link.

## Instalação

Requer **FreeCAD 1.1** ou mais novo (testado até o 26.3).

Clone o repositório na pasta `Mod` do FreeCAD, com o nome `Circuits`. No Windows, pelo Git Bash:

```bash
cd "$APPDATA/FreeCAD/v1-1/Mod"
```

```bash
git clone -b master https://github.com/llosinskas/Circuits-FreeCAD.git Circuits
```

No Linux, a pasta costuma ser `~/.local/share/FreeCAD/v1-1/Mod`. Reabra o FreeCAD e escolha a bancada **Engenharia**.

Para atualizar:

```bash
cd "$APPDATA/FreeCAD/v1-1/Mod/Circuits"
```

```bash
git pull origin master
```

Depois use **Elétrica > Outros > Reiniciar Bancada** ou reabra o FreeCAD. Mantenha uma única cópia da bancada em `Mod`: duas cópias registram os mesmos comandos e uma substitui a outra.

O relatório e o quantitativo em PDF usam a biblioteca `reportlab`. Pelo **Addon Manager**, o FreeCAD pede para instalá-la junto com a bancada. Instalando pelo `git clone`, a bancada confere ao ser ativada e, se faltar, pergunta se pode instalar com o pip do FreeCAD, na mesma pasta que o Addon Manager usa (`AdditionalPythonPackages`). O botão **Não perguntar de novo** desliga a pergunta, mas o botão do relatório ainda oferece a instalação. Se o pip falhar (sem internet, por exemplo), a mensagem mostra o comando para rodar no terminal. O XLSX e o CSV não dependem de nada.

## Um projeto do começo ao fim

O [Guia de uso](docs/Guia_de_uso.md) mostra este caminho passo a passo, com o que preencher em cada etapa. Para apresentar a bancada em partes (vídeos, aulas ou demonstração), use o [Roteiro de apresentação](docs/Roteiro_apresentacao.md).

1. **Projeto > Novo projeto** abre o formulário do projeto: identificação (carimbo) e tipo de edificação, pavimentos (subsolos, andares acima do térreo, cobertura, piso a piso e cota do térreo, numa tabela editável; como pastas ou como níveis da bancada BIM), fornecimento de energia (concessionária, 127/220 ou 220/380 V, fases, curto na entrada, esquema e resistência de terra) e condutores e proteção (material, isolação, temperatura, curvas, DR). O tipo de edificação sugere os valores. A tabela de pavimentos tem as unidades (apartamentos) de cada andar, que vão para as prumadas e o centro de medição; os dados de identificação (com a disciplina e a fase do projeto, que aparecem em destaque colorido) vão para o carimbo de todas as folhas. Os pavimentos são criados como níveis da bancada BIM (como o botão **Nível do BIM**), dentro de um edifício com o nome do projeto, com as pastas de cada tipo dentro de cada nível; num projeto antigo, a mesma opção converte os pavimentos em pasta em níveis, levando o que está dentro. Ao confirmar, cria as pastas do projeto (só *Planilhas* de início, e *Pavimentos* se você desmarcar os níveis; *Diagramas*, *Documentos* e *Folhas* aparecem quando há algo para elas, e o que os botões criam vai sozinho para a pasta certa), os pavimentos com o Térreo ativo e a planilha *Parâmetros do projeto* preenchida; num projeto existente, o formulário abre preenchido para editar. O resto (limites de queda, tempo de curto) fica em **Projeto > Parâmetros**.
2. **Projeto > Pavimento** ou **Nível do BIM** escolhe ou cria o pavimento em que você vai desenhar.
3. **Tomadas, Energia, Iluminação e Interruptores**: insira os pontos na planta. Cada símbolo vai sozinho para a pasta do tipo dele no pavimento ativo.
4. **Iluminação > Luminotécnico**: com um retângulo do ambiente selecionado, calcula e distribui as luminárias.
5. **Circuitos > Definir circuito** e **Ligar interruptor**: agrupe os pontos em circuitos e ligue cada interruptor às suas luminárias.
6. **Quadros**: coloque na planta o quadro de distribuição, o de comando e a medição. Com o quadro selecionado, **Dados do quadro > Planilha do quadro** cria os dados dele e a planilha de circuitos.
7. **Montar circuitos**: soma os pontos de cada circuito, dimensiona cabo e disjuntor pela NBR 5410 e grava na planilha de circuitos do quadro. Desenhe e conecte os eletrodutos antes (passo 8) para a queda de tensão e o agrupamento entrarem no cálculo.
8. **Eletrodutos > Eletroduto** e **Conectar às caixas**: desenhe a rede de eletrodutos e prenda-a nas caixas. Em áreas técnicas e prumadas, **Bandeja/leito** e **Suportes**. Depois dos circuitos, **Ocupação eletrodutos** confere o diâmetro de cada eletroduto pelos cabos que passam nele, e **Rota do circuito** mostra o caminho de cada cabo até o quadro.
9. **Dados do quadro ▾ > Componentes** e **Diagramas ▾ > Unifilar**: lista o que vai dentro de cada quadro e desenha o diagrama.
10. **Cálculos > Demanda**: grava a demanda do quadro, que aparece no unifilar.
11. **Documentos**: quantitativos, legenda, notas e relatório PDF.
12. **Folhas**: monte as pranchas finais com carimbo, planta, diagramas, cortes e detalhes (veja "Folhas de desenho").

## Planta elétrica

### Pontos e símbolos

| Botão | Símbolos |
|---|---|
| Tomadas | Tomada baixa, média, alta, de piso |
| Energia | Chuveiro, ar-condicionado, ventilador, exaustor de teto, ponto de força, campainha, cigarra |
| Iluminação | Luz de teto, arandela, luminária tubular, luz embutida, luz de emergência |
| Comandos | Interruptor simples, de 2 e 3 seções, paralelo, four-way (intermediário), interruptor + tomada na mesma caixa, botão de campainha, fotocélula |
| Eletrodutos (barra *Infraestrutura*) | Caixa de passagem (além das ferramentas de eletroduto, altura e descidas) |
| Aterramento | Haste de aterramento, caixa de inspeção, BEP |
| Quadros | Quadro de distribuição (QD), de comando (QC), de medição (QM), medição agrupada (CM), grupo gerador (GMG) e quadro de transferência (QTA) |

- **Interruptor + tomada:** as peças da mesma caixa são desenhadas uma na frente da outra: da parede para o ambiente, as tomadas (1 a 3) e o interruptor (1 a 6 seções), até 6 módulos.
  - **Inserir:** sem seleção, o botão abre a janela e insere a caixa com o mouse. A tomada e o interruptor têm cada um o seu circuito.
  - **Mudar:** selecione a caixa e clique de novo; com 0 tomadas, fica só o interruptor.
  - **Juntar:** selecione um interruptor e uma tomada que já estão na planta e clique no botão. A tomada vai para a caixa do interruptor, na altura dele.
  - A caixa anda, gira e muda de pavimento inteira. No 3D, na fiação automática e no quantitativo ela é uma caixa só (4x2 até 3 módulos, 4x4 acima).
- **Exaustor de teto (banheiro):** fica no teto, a 2,80 m, com 30 VA; ajuste a potência pela do aparelho. É ligado como uma luminária: selecione o interruptor e o exaustor e use **Ligar interruptor**. Com a mesma tecla da luz, os dois ligam juntos; num interruptor duplo, cada um fica com a sua tecla.
- **Campainha e cigarra:** ficam apoiadas na parede, viradas para o ambiente. O botão de campainha, preso à parede por uma linha como os interruptores, comanda as duas: selecione o botão e a campainha (ou a cigarra) e use **Ligar interruptor**. A **fotocélula** também: ligue-a às luminárias que ela acende ao anoitecer.
- **Caixa de passagem:** é um nó da rede de eletrodutos, encaixado por **Conectar às caixas**; não tem carga nem circuito.
- A **tomada TUG antiga** saiu da barra; use as tomadas baixa, média, alta e de piso. Ela continua em **Elétrica > Outros**, e as já desenhadas continuam funcionando.

Cada ponto já nasce com potência, tensão, ligação (F+N, F+F ou 3F), altura de montagem e circuito, editáveis no painel de propriedades. Os quadros guardam a sigla em `Descricao` e, na medição, a quantidade de medidores em `Medidores`; eles não entram na soma de carga.

Enquanto um símbolo acompanha o cursor:

| Tecla | Efeito |
|---|---|
| Clique | Fixa o símbolo e já traz o próximo do mesmo tipo |
| **Espaço** (ou A) | Alinha com o símbolo mais próximo: um eixo, o outro eixo, solta |
| **R** | Gira 90° (**Shift+R**, 45°); os próximos símbolos da sequência já vêm girados |
| **L** | Liga ou desliga o alinhamento automático com os vizinhos |
| **ESC** | Encerra |

Para símbolos já colocados, selecione-os e use **Alinhar**, **Distribuir** ou **Escala dos símbolos**, no fim da barra *Modificador*. Sem seleção, a escala vale para todos os símbolos e para os próximos.

### Ambientes e pontos automáticos

**Ambientes pelas paredes (como o Room do Revit).** **Ambientes ▾ > Ambiente nas paredes** reconhece o espaço interno cercado pelas paredes da bancada BIM no pavimento ativo:

- passe o mouse dentro de um cômodo: o contorno dele aparece em verde;
- escolha o nome no painel lateral (Sala, Cozinha, Dormitório...) e clique: o ambiente é criado com uma etiqueta de nome e área; um nome repetido ganha número (Dormitório 2);
- **Todos os ambientes fechados**, no painel, cria todos de uma vez;
- portas e janelas não abrem o ambiente (a bancada usa a planta das paredes sem os vãos); pilares no meio descontam a área e a etiqueta foge deles;
- onde não há parede (sala e cozinha integradas, varanda aberta), desenhe uma linha de parede a parede e use **Separador de ambiente**;
- depois de mudar as paredes, clique de novo no ambiente (ou use *Todos*): o contorno, a área e a etiqueta se atualizam, e o nome, o tipo e os pontos ligados a ele ficam. Se dois ambientes passarem a ficar na mesma região (a parede ou o separador entre eles sumiu), nada muda e a bancada avisa.

Sem espaços do BIM e sem seleção, **Ambientes** faz o mesmo que *Todos*.

1. **Ambientes ▾ > Ambientes** transforma em polilinha cada espaço da bancada BIM (**Arquitetura > Espaço**) ou, com uma seleção, cada retângulo, polilinha ou face fechada selecionada. A polilinha vai para a pasta *Ambientes* do pavimento, com nome, tipo (sugerido pelo nome: "Cozinha 01" vira Cozinha, "WC" vira Banheiro), área e perímetro. Se o tipo vier errado, corrija na propriedade *TipoAmbiente*.
2. **Ambientes ▾ > Pontos automáticos** mostra antes uma prévia por ambiente, com o tipo (que dá para trocar ali), portas, tomadas, potências, iluminação e equipamentos, e só gera os pontos se você confirmar. Ao lado da tabela, para o ambiente selecionado, ele pergunta:
   - **Porta:** as portas do projeto (BIM), a parede dela (com a posição em % da parede) ou "Sem porta". As paredes aparecem pelo lado na planta, por exemplo *Parede 2 – da direita, 3,00 m*.
   - **Pia / bancada** (cozinha, copa, área de serviço, lavanderia): as tomadas de 600 VA vão acima dela, no mínimo duas (NBR 5410 9.5.2.2.1 b). **Lavatório** (banheiro): a tomada de 600 VA junto a ele.
   - **Chuveiro** (banheiro), com a potência: no canto mais longe da porta.
   - **Ar-condicionado** (sala, dormitório, escritório), pela capacidade: na parede mais comprida sem porta.
   - Embaixo, para todos: a lâmpada e o pé-direito do **luminotécnico**, que sempre calcula as luminárias.

   Pelo mínimo da NBR 5410 (9.5.2):

| Ambiente | Tomadas (TUG) | Potência |
|---|---|---|
| Cozinha, copa, área de serviço, lavanderia | 1 a cada 3,5 m de perímetro | 600 VA nas 3 primeiras (2, se forem mais de 6), 100 VA nas outras; as de 600 VA ficam a meia altura |
| Banheiro | 1, junto ao lavatório | 600 VA, a meia altura |
| Sala e dormitório | 1 a cada 5 m de perímetro | 100 VA |
| Varanda | 1 | 100 VA |
| Demais | 1 até 6 m²; acima, 1 a cada 5 m | 100 VA |

- **Tomadas:** espaçadas pelo perímetro, fora das portas, a pelo menos 30 cm dos cantos e do interruptor, viradas para dentro.
- **Interruptor:** ao lado da porta, a 15 cm do batente e fora do vão, do lado com mais parede livre (o da fechadura, quando a porta está junto de um canto). As portas são as do BIM, lidas pela posição real (a porta pré-definida do BIM guarda a posição no esboço, e antes o interruptor podia cair no meio dela). Sem porta, fica no primeiro canto e a prévia avisa.
- **Luminárias:** sempre pelo luminotécnico (método dos lúmens), com a iluminância mantida do tipo (sala e dormitório 150 lx, cozinha, área de serviço e banheiro 200 lx, escritório 500 lx no plano de 0,75 m; corredor e varanda 100 lx e garagem 75 lx no piso), numa malha dentro do ambiente (também em L) com espaçamento de no máximo 1,5 × e no mínimo 1 × a altura útil. O mínimo evita encher um ambiente pequeno de luminárias fracas: banheiro e quarto pequenos ficam com uma, e a prévia diz o fluxo que cada luminária precisa ter para a iluminância (por exemplo, "use luminárias de cerca de 3000 lm"). Cada ponto entra no circuito com o maior entre a potência da lâmpada e a parte dele na carga mínima da NBR 5410 (100 VA até 6 m² e mais 60 VA a cada 4 m² inteiros). Todas saem ligadas ao interruptor pela mesma letra.
- Os pontos saem **sem circuito**: use **Circuitos ▾ > Definir circuito**. Repetir o comando no mesmo ambiente substitui os pontos gerados antes por ele; os que você inseriu à mão ficam.

### Prumadas verticais: energia, dados, interfone e emergência

O botão **Prumadas verticais** (grupo **Verticais ▾**, na barra *Infraestrutura*) projeta as prumadas do edifício pelo shaft, do pavimento mais baixo (centro de medição, DG de telecomunicações, portaria e central de iluminação de emergência) a cada andar:

- **Formulário:** escolha os sistemas, confira os andares e as unidades (vêm dos pavimentos do projeto e da planilha do centro de medição) e as quantidades por unidade: alimentador (seção e condutores), cabos UTP, cabos de interfone e circuitos de emergência. A prévia mostra cada trecho.
- **Cálculo:** em cada trecho, os cabos dos andares de cima e os eletrodutos pela taxa de ocupação da NBR 5410 (40 % com três cabos ou mais). A energia vai num eletroduto por unidade ou numa eletrocalha vertical; dados e interfone em eletrodutos do tamanho escolhido, quantos forem precisos.
- **2D:** depois de clicar no ponto do shaft, cada pavimento ganha o símbolo das prumadas (um círculo por sistema com a sigla E, D, I ou IE, a seta quando continua, o texto do trecho com *sobe*, *passa* ou *chega* e uma seta para cada apartamento, com o número dele numa bolinha, metade à esquerda e metade à direita da prumada: subsolo 1 B101, B102; subsolo 2 B201; térreo 01, 02; 1º pavimento 101, 102; 2º 201, 202; na energia e na emergência, o texto do trecho traz o cabo: `12 × Ø1" · 12 × (4 × 16 mm²)` são 12 alimentadores de 4 condutores de 16 mm²), na pasta *Prumadas* dele; e o **esquema vertical** (fora de escala, um andar por linha e uma coluna por sistema, com as origens, os trechos e, em cada andar, uma seta por apartamento) fica ao lado. O símbolo gira com o objeto e se refaz sozinho quando a prumada é movida ou girada.
- **3D:** os eletrodutos (ou a eletrocalha) de cada trecho e uma caixa de passagem por andar, nas cores de cada sistema. O objeto é paramétrico: mude as propriedades ou selecione-o e clique de novo no botão para editar; o 2D é refeito.
- **Quantitativos e relatório:** eletrodutos, eletrocalhas, caixas e cabos entram no grupo *Prumadas verticais*; o relatório traz a tabela de cada sistema, os materiais e o esquema.

### Subida vertical: eletroduto, eletrocalha ou busway entre pavimentos

O botão **Subida vertical** (grupo **Verticais ▾**) abre uma janela: escolha o **tipo** (eletroduto, eletrocalha ou leito, busway), **do pavimento** e **ao pavimento** (o destino pode estar acima ou abaixo), a altura de **saída** (do piso da origem) e de **chegada** (do piso do destino) e as medidas do tipo (diâmetro, tipo, material e quantidade de eletrodutos lado a lado; tipo, largura e aba da eletrocalha; corrente do busway). A prévia mostra o comprimento, as lajes atravessadas e o texto de cada pavimento. Depois de confirmar, clique na planta no ponto da subida (R gira) ou, antes de clicar no botão, selecione a ponta de um eletroduto ou de uma eletrocalha: a subida vai direto para ela.

- **2D:** cada pavimento que ela toca ganha o símbolo (eletroduto com círculo duplo; eletrocalha e busway com a seção e as duas diagonais) e o texto: `Ø1" sobe ao 3º Pavimento 11,80 m` no de baixo, `passa (Térreo → 3º Pavimento)` nos do meio e `desce ao Térreo` no de cima, na pasta *Eletrodutos*, *Bandejas e leitos* ou *Busway e medição* do pavimento. A legenda explica os símbolos usados.
- **3D:** os tubos, o perfil da eletrocalha ou o invólucro do busway com as junções a cada 3 m, e uma barreira corta-fogo (em vermelho) em cada laje atravessada.
- **Paramétrica:** mova ou gire a subida, ou mude as propriedades (pavimentos, alturas, medidas), e os símbolos se refazem sozinhos; para editar pela janela, selecione a subida (ou um símbolo dela) e clique de novo no botão.
- **Rota dos circuitos:** a subida de eletroduto ou de eletrocalha liga os pavimentos na rede: desenhe o eletroduto de cada pavimento até o ponto da subida, e o circuito do quadro do Térreo chega à tomada do 1º Pavimento por ela. A rota (**Rota do circuito**), o comprimento do **Montar circuitos** (com a queda), os fios, a ocupação (que pode aumentar o diâmetro da subida) e a fiação nos eletrodutos passam a contar a subida; as pontas que chegam a ela não são pontas soltas nem viram prumada automática. O busway fica fora (é alimentador).
- **Quantitativos e IFC:** os metros verticais de eletroduto, luvas, abraçadeiras, a eletrocalha com as curvas verticais, emendas e suportes de parede, o busway com emendas e suportes, e a selagem (ou barreira) corta-fogo de cada laje, no pavimento de baixo; no IFC, conduíte, eletrocalha ou barramento.

### Centro de medição Enel SP: busway ou medição agrupada

Pela especificação Enel 0018 (conexão coletiva, versão 2 de 2025), no grupo **Medição ▾**:

1. **Centro de medição**: no primeiro clique cria a planilha *Centro de medição* com os pavimentos do projeto (o mais baixo sem unidades; num projeto só com o Térreo, as unidades ficam nele). Preencha unidades, demanda por unidade (A) e fases de cada andar, e troque os preços de referência (colunas G a I) pelas suas cotações. No segundo clique, informe a tensão, o uso (queda de 2 % residencial ou 1 % comercial), a distância do QDC à prumada e a demanda do edifício. A janela compara:
   - **Medição agrupada**: agrupamentos de caixas P com a CDPM (até 30 caixas e 300 A cada), o tamanho do centro de medição abrigado e o cabo de cada unidade do térreo até o andar.
   - **Busway com medição centralizada**: corrente nominal do barramento blindado, queda trecho a trecho pela fórmula da Enel (outra linha se não atender), caixas MEC por andar, shaft mínimo, emendas, suportes e barreiras corta-fogo.
   - **Medição descentralizada**: um conjunto de medição **em cada andar** com unidades, no próprio andar, com um medidor por unidade do andar: um andar com 10 apartamentos recebe uma caixa coletiva metálica com 10 medidores (a caixa N, de 12 medições; 6 apartamentos, a H). Cada conjunto tem o seu ramal de distribuição a partir do QDC, chave vertical com fusíveis no QDC e, a mais de 15 m da entrada, QDC próprio (item 7.18.2). Os cabos das unidades ficam curtos. Nas opções avançadas: *Caixa no andar* troca a caixa coletiva pelas caixas P ou E agrupadas com a CDPM, e *Andares por centro* junta vários andares num centro só (no andar de baixo do grupo); precisa de pelo menos 2 andares com unidades e fica de fora com 0. Os valores do formulário guardados de versões anteriores (4 andares por centro) não voltam: o padrão agora é 1.
   - O custo estimado de cada uma e a recomendada pelo menor custo. O resultado fica gravado na planilha.
   - **Gerar centro de medição** desenha a solução escolhida (agrupada ou descentralizada): as colunas paramétricas de cada centro, o contorno do abrigo com a área e, no descentralizado, o ramal de cada centro, nos pavimentos certos. Rodar de novo, depois de mudar a planilha, recria tudo e mantém no lugar o que você moveu. Os novos ficam sobre o símbolo de medição agrupada do pavimento, se houver (senão, na origem do pavimento). No fim, os objetos criados ficam selecionados e enquadrados na vista, e uma janela diz quantos são e onde ficaram. Pode clicar direto em **Gerar centro de medição**, sem calcular antes: ele usa os valores padrão do formulário.
2. **Coluna de medição**: insere as colunas de medição **paramétricas**. No formulário, logo abaixo dos medidores, ficam a **Demanda total (diversificada)** e o atalho **demanda média por unidade** (a total vira a média × os medidores). Cada agrupamento de caixas P recebe até 30 caixas antes de abrir outro (32 medições = 30 + 2). Com a *Demanda total* do edifício informada (com a diversidade), o limite de 300 A por agrupamento (7.20.1) também divide; sem ela, a soma das unidades não tem diversidade, então o agrupamento é dimensionado no limite de 300 A, com aviso para informar a demanda. Pelas medições, demanda e fases, escolhe a caixa: P em agrupamento modular (mono e bifásicas até 100 A; até 3 por coluna e 30 por agrupamento, como 10 colunas de 3 com a CDPM no meio) caixas E com CDPM (até 4 trifásicas e 125 A) ou as caixas metálicas K, L, H, M, N e O (mais trifásicas); acima de 100 A, medição indireta no padrão Enel SP: até 300 A no agrupamento de policarbonato (chave seccionadora, caixa dos TCs, proteção geral, medidor e bloco de aferição) e de 300 a 600 A na caixa M, com dois circuitos de entrada. Em cada conjunto, dimensiona o disjuntor geral, o barramento (Tabela 23) e o ramal de distribuição, e o disjuntor de cada unidade. Nas propriedades do objeto dá para mudar medidores, medidores por coluna, demanda, fases, modelo da caixa e CDPM: o dimensionamento e o 3D detalhado se refazem. Com 3 medidores por coluna, as colunas saem cheias (4 medidores: uma coluna de 3 e uma de 1, uma de cada lado da CDPM). O 3D é **sólido** por padrão, em todos os tipos (caixas P, E, metálicas K a O e medição indireta): cada caixa é um bloco fechado com a tampa opaca, e o medidor com o visor, o disjuntor com a alavanca, os barramentos nas cores da Enel e os DPS aparecem em relevo na frente, sem as arestas pretas. Em **Desenho 3D** (no diálogo ou na propriedade *Representacao*), *Interna* volta às caixas ocas com a tampa transparente, para ver o interior. A **caixa P** segue o Desenho 23 da ET 0018: furos pré-marcados em cima e embaixo, torres dos cantos, nervuras laterais, fendas de ventilação, pino de lacre, janela de manobra com moldura e trava, barra de fixação do medidor, suporte "L" com o disjuntor DIN e os condutores do medidor ao disjuntor; a CDPM tem 140 mm de fundo (Desenho 55) e as medições são numeradas da esquerda para a direita, como na norma. Você posiciona com o mouse. No FreeCAD 1.1 a cor das peças é gravada do jeito novo (o 1.1 lê a transparência ao contrário do 1.0); projetos em que a coluna ficou invisível voltam a mostrá-la ao serem abertos.
   - **Mural de medição**: desenha a elevação frontal cotada das colunas selecionadas (ou de todas), como nos desenhos 8.24 a 8.33 da norma: caixas com o medidor numerado, o disjuntor e o suporte L, a CDPM com as barras R, S, T, N e PE, o disjuntor geral e os DPS, o eletroduto de entrada, o piso, as cotas (260, 520, base ao piso, totais) e as notas. Fica na pasta *Busway e medição*, acima das colunas na planta; mova à vontade, que o próximo Mural mantém o lugar, e ele é refeito quando você edita as colunas. Para a prancha, selecione o grupo e use **Inserir na folha**. O mural de cada coluna também sai no relatório PDF, na seção *Mural de medição*, desenhado em vetor.
3. **Busway**: desenhe com Linha ou Polilinha o caminho do QDC até o shaft, selecione e clique. O caminho vira busway e, do último ponto, sobe a prumada pelos andares com os plug-ins e as caixas MEC, em 3D, e um texto por andar na pasta *Busway e medição*.

O busway, as caixas MEC e as colunas entram nos **Quantitativos**, no grupo *Busway e medição* (metros por corrente, cotovelos, emendas, suportes, corta-fogo, fitas, caixas MEC, plug-ins, caixas P, CDPM, barramentos, DPS), por pavimento.

Os k e as medidas dos busways e das caixas MEC e os preços são valores típicos: confirme com o fabricante homologado e com a Enel.

### BIM e IFC

Todo objeto da bancada recebe a classe IFC e as propriedades para a exportação: `IfcType` (tomada `IfcOutlet`, luminária `IfcLightFixture`, interruptor `IfcSwitchingDevice`, caixa `IfcJunctionBox`, quadro e colunas de medição `IfcElectricDistributionBoard`, disjuntores e DR do quadro 3D `IfcProtectiveDevice`, eletroduto e eletrocalha `IfcCableCarrierSegment`, busway `IfcCableSegment`...), `PredefinedType`, `ObjectType` e `Tag` (o circuito, `QD1-C3`) e `IfcProperties` com os conjuntos do IFC4 (`Pset_ElectricalDeviceCommon`, `Pset_OutletTypeCommon`, `Pset_LightFixtureTypeCommon`, `Pset_CableCarrierSegmentTypeConduitSegment`...) e o conjunto *Circuits_Eletrica* (circuito, quadro, comando, pavimento, altura de montagem, potência). O 3D gerado de cada símbolo, eletroduto ou eletrocalha recebe as mesmas propriedades, e elas se atualizam sozinhas quando o objeto muda. **BIM e IFC > Propriedades BIM** grava tudo de uma vez, e **BIM e IFC > Exportar IFC** grava o arquivo com o exportador da bancada BIM (precisa do IfcOpenShell). Para os pavimentos virarem andares (`IfcBuildingStorey`), use níveis da bancada BIM.

### Pavimentos

Na raiz do documento ficam no máximo cinco pastas, cada uma criada quando há algo para ela: **Pavimentos**, **Planilhas** (parâmetros, notas, centro de medição, curto, gerador, listas), **Diagramas** (dos quadros sem símbolo na planta), **Documentos** (legenda, notas, detalhes) e **Folhas**. O que os botões criam vai sozinho para a pasta certa (preferência `OrganizarPastas`). Cada pavimento é uma pasta com os símbolos separados por tipo:

```
Pavimentos
├── Térreo
│   ├── Tomadas
│   │   └── Tomadas 3D        (caixas geradas pelo Modelo 3D)
│   ├── Pontos de energia
│   ├── Iluminação
│   ├── Interruptores
│   ├── Quadros e medição     (símbolos, planilhas do quadro e diagrama unifilar)
│   ├── Eletrodutos
│   ├── Bandejas e leitos     (bandejas, conexões e suportes)
│   ├── Circuitos             (textos de identificação dos pontos)
│   └── Fiação                (traços de fase, neutro, retorno e terra)
└── 1º Pavimento
    └── ...
```

- **Níveis do BIM:** se o projeto tem níveis da bancada BIM, eles são os pavimentos, e as pastas ficam dentro do próprio nível. A cota vem do nível; a bancada não altera níveis do BIM.
- **Onde o símbolo entra:** no nível ativo da bancada BIM (o que você ativou com duplo clique), ou no pavimento selecionado na árvore, ou no pavimento ativo.
- **Altura no desenho:** o símbolo 2D fica no plano do piso do pavimento, então todos os símbolos de um pavimento estão no mesmo Z. A altura de montagem (`Altura3D`), sempre medida a partir do piso, só vale para o 3D: uma tomada alta tem 2,00 m em qualquer pavimento; no pavimento de cota 3,00 m o símbolo fica em Z 3,00 m e a caixa 3D em 5,00 m.
- **Tomada pela altura:** a `Altura3D` da tomada define o símbolo: abaixo de 0,80 m, **baixa**; de 0,80 m até 1,65 m, **média**; a partir de 1,65 m, **alta**. O desenho, o nome, a legenda e os quantitativos acompanham. Se você trocar o *Simbolo* à mão, a altura vai para a usual dele (0,30, 1,30 ou 2,00 m). A tomada de piso não muda pela altura.
- **Projeto > Ajustar cotas** recoloca todos os símbolos no piso do pavimento deles e acerta as tomadas (baixa, média ou alta) pela altura; use uma vez em projetos feitos antes destas regras.
- **Projeto > Pavimento** escolhe o pavimento ativo ou cria um novo, com cota e altura de piso a piso, e sugere o próximo.
- **Projeto > Nível do BIM** cria um nível da bancada BIM e o ativa.
- **Projeto > Mover para pavimento** leva os símbolos selecionados (ou a pasta de um desenho importado) para outro pavimento, já na cota do piso dele.
- **Projeto > Importar DWG/DXF** põe a planta de arquitetura no piso do pavimento selecionado na árvore, na pasta *Desenhos importados* dele, com um objeto por camada. A camada grande é dividida em partes por lugar na planta, para o FreeCAD pular o que está fora da tela e o desenho não travar. A janela mostra o tamanho em metros para conferir a unidade, deixa escolher as camadas e pode pôr tudo em cinza. O mesmo arquivo de novo substitui o anterior no mesmo lugar. O DXF abre direto; o DWG precisa de um conversor instalado, como o ODA File Converter (gratuito).

As caixas e os eletrodutos 3D somam a cota do pavimento à altura de montagem e ficam numa subpasta 3D dentro da pasta do elemento, por exemplo *Térreo > Tomadas > Tomadas 3D*.

**Modelo 3D > Modelo 3D completo** gera ou refaz todo o 3D num clique: as caixas de todos os símbolos, os tubos de todos os eletrodutos, de caixa a caixa (com uma caixa de passagem criada em cada derivação embutida sem caixa), as eletrocalhas com curvas, tês e reduções, e os suportes. Os botões separados (caixas, eletrodutos, tomadas TUG antigas) continuam no mesmo grupo.

**Esconder/mostrar 3D**, na barra *Modelo e biblioteca*, esconde todos os 3D da bancada e deixa a planta; clique de novo para mostrar. As paredes e os símbolos continuam visíveis.

**Modelo 3D > Vista GPU (teste)** abre uma aba com o modelo desenhado pela placa de vídeo, mais leve em projetos pesados. Nela dá para inserir símbolos, desenhar com os snaps, usar os comandos do Draft e do BIM, selecionar faces, arestas e vértices, ou vários objetos com uma área (arraste um retângulo), e mover o que está selecionado arrastando (R gira, Shift mantém a direção, ESC cancela). A navegação é a do FreeCAD, no estilo que você usa, com o cubo de navegação no canto. O Sketch continua na vista normal. O nome do snap (Extremidade, Meio, Ligação...) aparece ao lado do cursor, e cada tipo tem o seu marcador.

A caixa 3D da **tomada de parede** fica atrás do ponto de inserção, dentro da parede: insira a tomada com o traço encostado na face da parede e o triângulo apontando para o ambiente (gire com **R**), e a caixa entra na parede com a largura ao longo dela. A **tomada de piso** tem a caixa embaixo do piso. Os outros símbolos continuam com a caixa centrada no ponto.

Tudo o que é gerado a partir dos símbolos fica no pavimento deles: a identificação vai para a pasta *Circuitos*, a fiação para *Fiação*, e as planilhas do quadro (dados, circuitos e componentes) e o diagrama unifilar ficam junto do símbolo do quadro, em *Quadros e medição*. O que está fora de um pavimento continua nos grupos da raiz.

### Circuitos e interruptores

- **Definir circuito:** dá o mesmo circuito (e, se quiser, o quadro) aos pontos selecionados; sugere o próximo número livre. Em **DR do circuito**, escolha *Automático (pela norma)*, *Com DR* ou *Sem DR*: a escolha vale para todos os pontos do circuito e chega à planilha, ao unifilar e aos componentes; se contrariar a NBR 5410, o **Montar circuitos** avisa.
- **Ligar interruptor:** dá a mesma letra de comando (a, b, c...) ao interruptor e às luminárias selecionadas. Para paralelos, selecione os dois interruptores junto. No interruptor de 2 ou mais seções, uma janela pergunta qual tecla comanda as luzes selecionadas: repita com cada conjunto (o interruptor fica com `a,b`). Serve também para passar luzes de uma tecla para a outra ou trocar as que a tecla comanda. O **Definir circuito** faz a mesma ligação quando o interruptor está na seleção com as luzes: a tecla aparece na janela e pode ser trocada.
- **Renumerar teclas:** dá letras em sequência (a, b, c...) às teclas de todos os interruptores, sem repetir, e às luzes de cada uma. Use nos projetos antigos, em que todo interruptor nascia com a letra `a`: cada luz fica com o interruptor mais perto do mesmo circuito. Paralelos e intermediários ligados continuam com a mesma letra. Os interruptores novos já entram com letras livres.
- **Símbolo do interruptor:** o círculo é cortado pelo número de interruptores na caixa (propriedade *Secoes*, de 1 a 6), e a sigla ao lado diz o tipo: **S** simples, **P** paralelo, **FW** four-way (desligue em *MostrarTipo*). O símbolo é fixado pela ponta da linha: clique na parede e o círculo fica para dentro do ambiente (**R** gira). Interruptores de projetos antigos continuam fixados pelo centro; mude *Fixacao* para *Linha* se quiser.
- **Cor pela tensão:** o símbolo de cada ponto de carga tem a cor da propriedade *Tensao*: 127 V azul, 220 V vermelho, 380 V roxo. A cor muda junto com a tensão, sai nas folhas, e a legenda ganha uma linha por tensão usada. A legenda mostra cada símbolo na cor em que ele está na planta; a mesma tomada em 127 V e em 220 V aparece em duas linhas, uma de cada cor. Clique de novo em **Legenda** depois de mudar tensões. As outras tensões do Novo projeto usam a cor da faixa: 115 V azul, 230 V e 254 V vermelho, 440 V roxo. Projetos antigos são pintados ao abrir. Para escolher outra cor num símbolo, desligue *CorPorTensao* nele.
- **Cor pelo tipo:** os símbolos que não são carga também têm cor: quadros e medição em azul-petróleo; interruptores, botão de campainha e fotocélula em verde; SPDA e aterramento em cobre. A caixa de passagem continua preta. Para escolher outra cor, desligue *CorPorTensao* no símbolo (*CorAutomatica* no interruptor). Ao abrir um projeto antigo, só os que ainda estão em preto são pintados.
- **Fiação:** o botão **Fiação** desenha ao lado de cada ponto os condutores que chegam à caixa, no estilo da NBR 5444: uma linha cruzada por um traço por condutor; fase é o traço simples, neutro um L invertido, retorno uma bandeirinha e terra (PE) um T. Os condutores são os mesmos da identificação: tomada F+N+T, luminária comandada R+N+T, chuveiro 2F+T, interruptor simples F+R, paralelo F+2R, intermediário 4R. A legenda explica as marcas usadas.
- **Conferir circuitos** (atalho `C, F`): liga com linhas coloridas, a partir do quadro, todos os elementos do mesmo circuito, com uma cor por circuito e um texto com o número, os pontos e a potência (`C2 · 4 pontos · 400 VA`). O que está sem circuito ganha um círculo vermelho, e uma janela lista o que não fecha: pontos sem circuito ou sem quadro, circuito que está na planta e não está na planilha, e o contrário. Com pontos, um quadro ou um pavimento selecionados, mostra só os circuitos deles. Corrigiu com *Definir circuito*, as linhas se refazem. Outro clique, sem seleção, apaga tudo. As linhas são só de conferência: não vão para as folhas nem para os quantitativos.
- **Identificar pontos:** escreve o circuito nos símbolos e os cabos nos eletrodutos. Ao lado de cada símbolo ficam o circuito, a letra e a potência (`C2 · 600 VA`, `C1 · a`); nas **luminárias**, eles ficam dentro do círculo: a potência (VA) em cima, o número do circuito embaixo à esquerda e a letra do comando embaixo à direita, e mudam sozinhos quando você muda o ponto. Em cada eletroduto ficam as marcas dos cabos, a bitola (`#2,5`) e o circuito (`C1`), como em **Fiação nos eletrodutos**: para isso, os eletrodutos precisam estar desenhados. Em projetos antigos, este botão passa as luminárias para o desenho novo. O contorno diz o tipo: só o círculo é a luz de teto; preso à parede por uma haste, a arandela; no meio de uma barra, a tubular; num quadrado, a embutida; num retângulo com diagonais, a de emergência.

## Quadros e unifilar

### Planilha de circuitos

Cada quadro tem uma planilha de dados (tensão, fases, disjuntor geral, DPS) e uma planilha de circuitos, aberta por **Dados do quadro > Circuitos do quadro**, com um circuito por linha:

| Coluna | Conteúdo |
|---|---|
| Circuito, Descrição | Identificação |
| Potência [W], Tensão [V] | Carga do circuito |
| Fases (R, S, T) | `R`, `RS` ou `RST` |
| Corrente, Cabo, Disjuntor, Curva | Podem ficar em branco |
| DR, Sensibilidade, Neutro, Terra | `S` ou `N` |
| Grupo do DR (coluna Q) | Mesmo nome = um DR só para esses circuitos (veja abaixo) |
| Comprimento [m], Queda de tensão [%], Critério determinante | Preenchidos pelo Montar circuitos |

**Montar circuitos** preenche essa planilha a partir da planta, mas ela também pode ser preenchida à mão. O Unifilar e os Componentes calculam o que ficar em branco e respeitam o que foi digitado.

### Dimensionamento pela NBR 5410

O **Montar circuitos** escolhe o disjuntor (Ib ≤ In) e o menor cabo que atende a todos os critérios, e escreve na planilha qual deles decidiu:

| Critério | Como é verificado |
|---|---|
| Seção mínima | 1,5 mm² na iluminação, 2,5 mm² nos outros (tabela 47) |
| Capacidade de condução | Iz corrigida pela temperatura dos parâmetros (tabela 40) e pelo número de circuitos no trecho mais cheio do trajeto (tabela 42), com In ≤ Iz |
| Queda de tensão | Até o ponto mais distante, com as descidas, limitada pelo valor dos parâmetros (4 %). Fórmula do anexo G da IEC 60364-5-52: resistividade do condutor quente (0,0225 Ω·mm²/m no cobre, 0,036 no alumínio), fator de potência do circuito e reatância de 0,08 mΩ/m |
| Curto-circuito | S ≥ I·√t / k, só quando o tempo de atuação é preenchido nos parâmetros |
| Contatos indiretos | No esquema TN, o comprimento máximo para o disjuntor seccionar, com o condutor de proteção da tabela 58 (igual à fase até 16 mm², 16 mm² até 35 mm², metade acima); acima dele, aviso para usar DR. No TT, DR em todos os circuitos |

O comprimento e o agrupamento vêm da rede de eletrodutos e só entram quando ela chega ao símbolo do quadro ligado à planilha. Sem rede, valem a seção mínima e a capacidade de condução. A sobrecarga (I2 ≤ 1,45·Iz) fica atendida com Ib ≤ In ≤ Iz e disjuntores da NBR NM 60898.

O cabo que o Unifilar e os Componentes calculam para as linhas digitadas com corrente, cabo ou disjuntor em branco usa o mesmo cálculo, com os parâmetros do projeto e, se preenchida, a coluna *Comprimento* da linha.

### Balanceamento de fases

**Dados do quadro ▾ > Balancear fases** redistribui os circuitos da planilha de circuitos entre as fases do quadro (R, S e T, ou só R e S num quadro bifásico) para a carga ficar o mais igual possível:

- Mostra a potência e a corrente de cada fase antes e depois, o desequilíbrio ((maior − menor) / maior; o usual é até 10 %) e os circuitos que mudam de fase, e pergunta antes de gravar.
- Circuitos bifásicos dividem a potência entre as duas fases; trifásicos não mudam.
- Para prender um circuito numa fase, escreva `*` depois dela na coluna *Fases* (ex.: `R*`).
- Sem potência na linha, usa corrente × tensão.
- O **Montar circuitos** usa o mesmo método ao distribuir as fases dos circuitos novos.

Depois de gravar, gere o Unifilar de novo para atualizar as fases no diagrama.

**Projeto > Parâmetros** abre a planilha *Parâmetros do projeto*. Edite a coluna *Valor*; em branco vale o padrão:

| Parâmetro | Padrão |
|---|---|
| Tensão fase-neutro e fase-fase | 127 V e 220 V |
| Esquema de aterramento | TN-S (TN-C-S e TT também) |
| Material e isolação | Cobre, PVC (EPR e XLPE também) |
| Temperatura ambiente | 30 °C |
| Queda máxima nos terminais e total | 4 % e 7 % |
| Curva dos disjuntores | B na iluminação, C nas tomadas e no uso específico |
| Sensibilidade do DR | 30 mA |
| Raio de encaixe dos eletrodutos (nas caixas, em outros eletrodutos e nas eletrocalhas) e das eletrocalhas entre si | 100 mm |
| Corrente de curto na entrada e tempo de atuação | 5 kA e 0 (0 não verifica o curto) |

### Quadro de cargas

**Dados do quadro > Quadro de cargas** monta a planilha *Quadro de cargas* do quadro: a carga de cada circuito em R, S e T (o bifásico dividido entre as fases), o total, o desequilíbrio e os DRs. Circuitos com o mesmo nome na coluna **Grupo do DR** (coluna Q da planilha de circuitos) ficam sob um DR só; com DR e sem grupo, cada um tem o seu. Se faltarem as reservas da NBR 5410, o botão oferece acrescentá-las. Com desequilíbrio acima de 10 %, mostra as fases sugeridas (grave com **Balancear fases**). A planilha vai para a folha final com **Inserir na folha**.

### Unifilar e componentes

- **Unifilar:** um diagrama por quadro, com disjuntor geral, DPS, barramentos de fases, neutro e terra, e, em cada circuito, o disjuntor com os terminais e o arco, a proteção (`C16A`) e as fases, o DR com a sensibilidade, os traços de terra, neutro e fases, a seção (`#2,5 mm²`), a potência, o número e a descrição.
- **Disjuntores no unifilar:** cada disjuntor tem os dois terminais e o arco, com um traço por polo sobre o arco: um no monopolar, dois no bipolar, três no tripolar (as fases ligadas ficam embaixo: `R`, `RS`, `RST`).
- **Circuitos de reserva:** ao clicar em **Unifilar**, a janela *Circuitos de reserva* pergunta quantos cada quadro deve ter; já vem com o mínimo da NBR 5410 (6.5.4.7) ou com o número que você usou da última vez. As reservas entram no fim da planilha de circuitos e do diagrama, só com o disjuntor e a saída livre. Ao diminuir o número, só saem as que você não preencheu; **Cancelar** não muda nada.
- **Disjuntor geral:** deixe a corrente em branco na planilha do quadro que o diagrama a calcula pela demanda e pela fase mais carregada, sempre acima do maior disjuntor de circuito; curva, capacidade de interrupção (pelo nível de curto) e cabo de entrada em branco também são preenchidos no desenho. O que você digitou é mantido e, se não atende, aparece um aviso ao gerar. O mesmo valor vale no multifilar, nos Componentes, no Quadro 3D e no relatório.
- **DR geral (IDR):** marque **Tem DR geral (IDR)** e a sensibilidade nos dados do quadro (colunas *IDR* e *sensibilidade_IDR* da planilha do quadro; nos quadros antigos, o Unifilar escreve os títulos dessas colunas na linha 2, e basta pôr `S` embaixo de *IDR*). O unifilar desenha o IDR na entrada, depois do disjuntor geral e do DPS, com a especificação em cima (`4P 63 A, 30mA`: bipolar no quadro monofásico, tetrapolar nos outros; a corrente comercial igual ou acima do disjuntor geral); o multifilar o desenha abraçando as fases e o neutro, com o PE passando ao lado; os Componentes contam o *Interruptor DR geral (IDR)*.
- **DR por grupo:** os circuitos com o mesmo nome na coluna **Grupo do DR** (Q) da planilha de circuitos saem juntos, na posição do primeiro deles, de um ramo do barramento com o DR do grupo e um sub-barramento; cada um tem o seu disjuntor e nenhum DR próprio. Embaixo do DR ficam o nome do grupo e a especificação (`4P 25 A, 30mA`): bipolar se todos estão na mesma fase, tetrapolar se não; a corrente comercial acima da soma das correntes na fase mais carregada e do maior disjuntor do grupo. Com a coluna Q vazia, o circuito com DR continua com o DR dele. No multifilar, o DR de cada circuito do grupo leva o nome do grupo; nos Componentes, o grupo conta um DR só. O passo a passo está no [Guia de uso](docs/Guia_de_uso.md#7-dr-por-grupo-de-circuitos).
- **Legenda do unifilar:** o botão **Legenda do unifilar**, no grupo **Diagramas ▾**, desenha a legenda dos símbolos usados nos diagramas desenhados: disjuntores monopolar, bipolar e tripolar, DR do circuito, DR de grupo com o sub-barramento, IDR, DPS, circuito de reserva, barramento, barras de neutro e de terra, as marcas dos condutores (fase, neutro e terra) e o circuito terminal; com o gerador, o GMG, os contatores, o intertravamento e o QTA. Embaixo, a leitura de um circuito de exemplo explica cada texto (proteção, fases, sensibilidade do DR, seção, potência, número e destino). Ela fica à direita dos diagramas, dentro de um retângulo, e entra na folha dos diagramas e no relatório PDF. Gerar o unifilar de novo atualiza a legenda no lugar em que você a deixou.
- **Multifilar:** o botão **Multifilar**, no grupo **Diagramas ▾** junto com o Unifilar, desenha um diagrama por quadro, na vertical, com cada condutor separado: os barramentos R, S, T (conforme o número de fases do quadro), N e PE descem lado a lado, e os circuitos saem deles para os dois lados, alternados (C1, C3, C5... à esquerda e C2, C4... à direita, como os circuitos ímpares e pares no quadro; os da direita ficam um pouco abaixo, para o condutor de um lado nunca encostar no do outro), cada um com um condutor por fase, o neutro e o terra. Cada fase tem um polo do disjuntor (os polos de um mesmo disjuntor ligados por tracejado), o DR abraça as fases e o neutro, e o terra segue direto. Cada circuito termina num retângulo com o número e a descrição; em cima dos condutores ficam a proteção, a sensibilidade do DR, a seção e a potência. A entrada vem por cima, pelo disjuntor geral. Os multifilares ficam à direita dos unifilares e, se você os mover, voltam no mesmo lugar ao gerar de novo.
- **Gerador e transferência:** se o projeto tiver o gerador calculado (planilha *Cargas do gerador* com o resultado gravado), o Unifilar também desenha, à esquerda dos quadros, a entrada com gerador: rede e gerador, cada um com disjuntor, os contatores K1 e K2 intertravados do QTA, a saída para as cargas do gerador e os dados do gerador e dos cabos. O botão Gerador diesel redesenha esse diagrama ao gravar o resultado. Se você mover o diagrama, ele é recriado no mesmo lugar.
- **Ligação ao quadro geral:** a saída do QTA vai até a entrada do diagrama do quadro geral, na mesma altura, com o texto "Alimenta QGBT". O quadro geral é o que tem a origem começando com **QTA** (ou igual à sigla do símbolo de QTA da planta) na planilha do quadro; sem isso, o único quadro que está entre as cargas do gerador. Gere o Unifilar para refazer a ligação depois de mudar os quadros.
- **Componentes:** disjuntor geral, DPS, disjuntores e DR dos circuitos (um por grupo de DR), barramentos com o número de terminais e o tamanho da caixa em módulos DIN, com a reserva de circuitos da NBR 5410. A lista fica numa planilha `Componentes <quadro>`.
- **Quadro paramétrico:** com o símbolo do quadro selecionado, mude no painel de propriedades (grupo *Quadro paramétrico*) o barramento, o disjuntor geral, o IDR, o DPS, as reservas, as fileiras, as medidas da caixa, a instalação, a porta e o IP. A planilha, o 3D, o detalhe e a folha dele acompanham, e a mudança na planilha volta para o símbolo. Zero é automático. A preferência `QuadrosParametricos` desliga.
- **Tipo de barramento:** escolha **Pente** ou **Espinha de peixe** ao criar o quadro, na coluna `tipo_barramento` da planilha ou em **Folhas > Detalhe do quadro**. No pente, os disjuntores ficam em fileiras, com um pente ligando os vizinhos. Na espinha de peixe, as barras de fase descem no meio e os disjuntores ficam deitados dos dois lados, na posição em que a barra dá a fase deles; os circuitos com DR ficam numa fileira embaixo, alimentados pelo DR. Vale no detalhe da folha, no 3D e na lista de componentes.
- **Quadro 3D:** **Modelo 3D > Quadro 3D** (e o Modelo 3D completo) desenha o quadro ligado a uma planilha com os componentes montados nos trilhos DIN: disjuntor geral, DPS, IDR, cada DR com os disjuntores dos circuitos dele, barramentos de fases, neutro e terra e a porta transparente, na caixa comercial em módulos. Cada peça guarda a especificação, os circuitos e as propriedades IFC.

## Eletrodutos, fios e verticais

1. Desenhe os eletrodutos com **Eletrodutos > Eletroduto** (sem nada selecionado, abre a ferramenta de linha). O snap do Draft pode prender no ponto de inserção de cada símbolo (a caixa).
2. Selecione as linhas e clique de novo em **Eletroduto**. No formulário, escolha diâmetro, tipo (flexível ou rígido), material (no flexível: PVC normal, PVC reforçado, PEAD ou aço; no rígido: PVC, aço galvanizado ou alumínio; a janela avisa quando o material não é o usual para o lugar), instalação (teto ou parede, piso ou aparente) e altura. A bancada, como nas eletrocalhas:
   - guarda as linhas na pasta *Eletrodutos* do pavimento e muda o tipo de linha pela instalação (NBR 5444): teto ou parede com linha cheia, piso com linha pontilhada, aparente com traço e ponto; a espessura cresce com o diâmetro. O tipo acompanha a altura: ao baixar um eletroduto para o piso (**Mudar altura**), ele fica pontilhado; ao trocar a *Instalacao* no painel de propriedades, a altura vai para a padrão dela. A legenda explica os tipos usados;
   - junta a ponta solta a até 10 cm de outro eletroduto (no vértice, ou no meio do trecho, como derivação) e puxa para a caixa os vértices e trechos a até 10 cm dela; mais longe, o eletroduto fica como foi desenhado (a distância é o *Raio de encaixe* dos **Parâmetros do projeto**);
   - cria uma **caixa de passagem** em cada derivação embutida sem caixa; no aparente, a derivação leva condulete;
   - escreve o diâmetro (`Ø3/4"`) em cada eletroduto, com o material nos que são diferentes do mais usado (`Ø3/4" PEAD`), e a sigla das curvas e conduletes (C90, C45, CT, CX), e avisa das pontas soltas.

   **Nas folhas**, o eletroduto que mais se repete no projeto sai do desenho e vai para as notas (*Eletrodutos sem indicação na planta: PVC flexível reforçado Ø3/4".*); a planta mostra só os diferentes. **Folhas do projeto** e **Atualizar folhas** cuidam disso. Para a planta mostrar todos, ponha `N` em *Eletroduto mais usado nas notas*, nos **Parâmetros do projeto**, onde também se escolhe o material da **Fiação automática** no teto (padrão: PVC normal) e no piso (padrão: PVC reforçado). Os símbolos têm fundo branco e ficam por cima da linha do eletroduto.

   **Conectar às caixas** continua servindo para encaixar nas caixas os eletrodutos já marcados, todos de uma vez.

   | Peça | Quando |
   |---|---|
   | Curva 90° / 45° | rígido mudando de direção (o flexível só dobra) |
   | Luva | rígido entre barras de 3 m e em trechos alinhados |
   | Bucha e arruela | cada rígido que entra numa caixa |
   | Condulete T / X | derivação aparente sem caixa |
   | Abraçadeira tipo D | aparente, a cada 1,5 m e na ponta de cada trecho |

   Todas entram nos quantitativos, no total e por pavimento. No 3D, o rígido faz a curva com raio de 3 diâmetros.
3. **Lista de verticais** cria a planilha *Verticais*, com a descida ou subida de cada caixa: altura do eletroduto, altura da caixa, comprimento e diâmetro.

**Snap de ligação:** ao desenhar um eletroduto (ou qualquer linha do Draft), chegue com o cursor perto do ponto de ligação de uma tomada, luminária, interruptor, quadro ou caixa de passagem (poucos pixels, o raio de snap do Draft; passar pela borda do símbolo não puxa): o ponto prende direto na caixa do símbolo, com o marcador do snap especial, como o conector de um dispositivo no Revit. Sobre uma **eletrocalha ou leito** (a linha de centro ou o contorno em linha dupla), o ponto prende na **borda** dela, do lado do cursor, na perpendicular: ali a ponta do eletroduto vira uma saída de eletrocalha (`SH`, ou `SV` se o eletroduto estiver em outra altura). O botão **Snap nos componentes**, na barra *Snap* (ao lado do cadeado), liga e desliga esse snap, também no meio de uma linha: pressionado, ligado. Desligado, valem só os outros snaps da barra; o ponto de inserção do símbolo ainda é uma *Extremidade* para o Draft, se ela estiver ligada. A escolha fica guardada para as próximas vezes (preferência `SnapConexao`). Vale também para o símbolo encoberto pela parede ou pela caixa 3D: vista de cima, a tomada tem preferência sobre a parede.

**Controle do snap:** o botão ao lado, na barra *Snap*, abre uma janela que fica aberta enquanto você desenha; tudo vale na hora. Nela você muda o **raio** (em pixels; vale também para a inserção de símbolos), escolhe se a linha prende em *Símbolos e quadros* e em *Eletrocalhas* e liga ou desliga cada snap do desenho. Há três escolhas prontas: **Só componentes** (a linha prende só nas caixas e nas eletrocalhas), **Planta** (componentes, extremidade, ponto médio, interseção e ortogonal) e **Todos**. O cadeado da barra desliga todos, inclusive os dos componentes. Em plantas importadas grandes, *Extensão* e *Paralela* valem só para a última linha por onde o cursor passou.

Os fios são contados pelo caminho mais curto na rede, do quadro até os pontos de cada circuito:

- fase até pontos e interruptores; neutro e terra até os pontos;
- retorno do interruptor até as luminárias da mesma letra, e dois condutores a mais entre interruptores paralelos e intermediários;
- seção e fases pela planilha de circuitos do quadro;
- verticais e 30 cm de folga em cada caixa.

O botão **Fiação** desenha na planta os traços de fase, neutro e terra ao lado de cada ponto.

### Fiação automática

**Fios e rotas ▾ > Fiação automática** traça os eletrodutos do quadro de distribuição a todos os pontos do pavimento (o dos símbolos selecionados ou, sem seleção, todos):

- uma árvore de menor comprimento a partir do quadro, de caixa a caixa, em linha reta;
- pelo teto entre o quadro, as luzes e as caixas de passagem, descendo para interruptores e tomadas;
- as tomadas baixas ligadas entre si pelo piso;
- cada interruptor sai de uma luz que ele comanda (mesma letra);
- os eletrodutos que você desenhou ficam e são usados (as caixas que já estão neles não ganham outro).

Depois ela cria as caixas de passagem nas derivações, aumenta o diâmetro pela taxa de ocupação, escreve o `Ø` e desenha a fiação de cada trecho, um grupo de traços por circuito com o número e a seção. Cada caixa vai para o quadro dela (propriedade *Quadro*) ou para o mais perto. Repetir o botão refaz só os eletrodutos da fiação automática; para mudar um caminho, edite ou apague o eletroduto (ou desenhe o seu, que é mantido). Defina os circuitos antes, para os fios aparecerem.

### Rota dos cabos e diâmetro dos eletrodutos

- **Fios e rotas > Rota do circuito** segue o cabo de cada circuito do quadro até os pontos, pelos eletrodutos e pelas eletrocalhas (a ponta do eletroduto que chega na borda de uma eletrocalha entra nela), seleciona tudo por onde ele passa e mostra o caminho de cada ponto (`QD1 → Eletroduto 3 → calha Bandeja → Eletroduto 7 → T4`). Selecione pontos (o circuito deles), um quadro (todos os circuitos dele) ou um eletroduto (os circuitos que passam nele); sem seleção, escolha o circuito numa lista.
- **Fios e rotas > Ocupação eletrodutos** conta os condutores de cada trecho (fases, neutro, terra e retornos de todos os circuitos que passam ali) e confere o diâmetro pela taxa de ocupação da NBR 5410 (6.2.11.1.6): no máximo 53 % da seção interna com um cabo, 31 % com dois e 40 % com três ou mais. Vale o trecho mais cheio de cada eletroduto. Grava a planilha *Ocupação dos eletrodutos* (desenhado, cabos, condutores, circuitos, área, ocupação, sugerido) e oferece aumentar os eletrodutos pequenos para o diâmetro sugerido, refazendo os rótulos `Ø`; se você recusar, eles ficam selecionados. O flexível corrugado tem seção livre menor que o rígido.
- Nas eletrocalhas a norma não dá uma taxa: a planilha mostra a área ocupada sobre a seção útil (largura × aba) e a largura de uma camada única de cabos, com 40 % só como referência.
- **Fios e rotas > Fiação nos eletrodutos** desenha sobre cada eletroduto a simbologia da NBR 5444, um grupo de traços por circuito: fase (traço simples), neutro (L invertido), retorno (bandeirinha) e terra (T), com o número do circuito (`C1`) e a seção (`#2,5`) embaixo do grupo e, embaixo de cada retorno, a letra do comando dele (`a`, `b`). No trecho curto, ou onde o texto cairia em cima de uma parede ou de um símbolo, os grupos vão para uma linha de chamada ao lado. Na eletrocalha ficam os circuitos e o total de cabos (`C1, C2 · 9 cabos`). Trechos do mesmo eletroduto com os mesmos fios levam um desenho só. Tudo fica na pasta *Fiação* do pavimento e se refaz sozinho quando o circuito, o comando ou o eletroduto muda; repetir o comando apaga e desenha de novo, e a legenda explica as marcas.
- **Fios e rotas > Ajustar fiação** (atalho `A, F`) tira da frente a fiação que atrapalha a leitura da planta ou da folha: clique nela, leve ao lugar novo e clique de novo; continue com as outras e termine com ESC. A linha de chamada até o eletroduto é refeita sozinha; em cima do eletroduto, a fiação corre por ele, sem chamada. **R** gira, **V** volta ao lugar automático. O lugar fica guardado, mesmo quando o circuito muda ou a fiação é refeita. Também dá para mover o desenho como qualquer objeto. Nas folhas já montadas, use depois **Atualizar folhas**.

### Mudar a altura no meio do eletroduto (como no Revit)

- **Eletrodutos > Mudar altura**: selecione o eletroduto inteiro, um ou mais trechos dele (as arestas) ou um vértice, e digite a altura do piso até o eletroduto, em metros. Com um vértice, escolha se a altura muda dali até o fim ou do início até ali.
- Onde a altura muda, o eletroduto **sobe ou desce naquele vértice**: duas curvas de 90° e a vertical no 3D, o símbolo de subida/descida na planta, a vertical nos quantitativos. Cada lance passa a mostrar a altura no rótulo: `Ø3/4" +2,80`, `Ø3/4" +0,30`.
- Para mudar no meio de um trecho, crie antes um vértice com **Add Node**.
- O símbolo mostra o **sentido**: seguindo o eletroduto a partir do quadro, ele **desce** (seta para dentro do círculo, `Ø3/4" desce 2,50 m`) ou **sobe** (seta para fora). Sem quadro ligado pela rede, vale o sentido em que o eletroduto foi desenhado.
- **Tudo se atualiza sozinho**: ao mudar a altura, os pontos ou o diâmetro de um eletroduto (pelo botão, pelas propriedades ou arrastando os vértices), os símbolos de subida e descida, os rótulos e o 3D que já existem são atualizados um segundo depois. Só o que mudou é redesenhado, então o projeto grande não trava; se preferir, desligue pela preferência `AtualizarVerticais` em `BaseApp/Preferences/Mod/Circuits`.
- **Editar descidas** muda só o lance que chega na descida, não o eletroduto inteiro.

### Subidas, descidas e detalhes das verticais

- **Verticais > Subidas e descidas** desenha na planta o símbolo de cada vertical, com o texto ao lado (`Ø3/4" desce 2,50 m`, `EL 200x50 sobe 0,50 m`):
  - eletroduto: círculo com seta; a seta aponta para o círculo quando desce, para fora quando sobe, e para os dois lados onde um eletroduto do teto encontra um do piso;
  - eletrocalha e leito: a seção da bandeja com a diagonal e a seta.
  
  Entram as descidas até as caixas, os encontros de eletrodutos em alturas diferentes e os trechos verticais das bandejas. Para não desenhar o símbolo em toda caixa, mude *Símbolo de descida em cada caixa* para `N` em **Projeto > Parâmetros**.
- **Verticais > Detalhar verticais** desenha ao lado da planta um detalhe em elevação por tipo de vertical (V1, V2...): piso, laje, cotas de altura, trecho horizontal, caixa ou curvas verticais em arco (CVE e CVI; raio de 6 diâmetros no eletroduto e igual à largura na eletrocalha), a quantidade e onde ficam. Verticais iguais (mesmo diâmetro ou seção, sentido e alturas) dividem o mesmo detalhe.

O encontro de dois eletrodutos em alturas diferentes entra nos quantitativos como eletroduto vertical.

**As caixas são a passagem:** no 3D, como na obra, cada eletroduto termina numa caixa e outro sai dela. O do teto desce e entra pelo topo, o do piso sobe e entra pela base, e o que está na altura da caixa (a luminária no teto) para na lateral. Vários eletrodutos na mesma caixa descem lado a lado, cada um com a sua curva de 90°. Uma tomada embaixo do interruptor é ligada a ele por um tubo. Para uma caixa ser passagem, o eletroduto precisa ter um vértice nela (é o que o **Conectar às caixas** faz); quem só cruza por cima segue direto. A curva do rígido entra nos quantitativos como *Curva 90° vertical*, e os metros de eletroduto e de fio contam a descida e a subida em cada caixa do caminho. Cada descida aparece em **Editar descidas** como *Até a caixa de …*, onde dá para mudar a altura do eletroduto. Mudar a altura do símbolo pede gerar o 3D de novo.

### Descidas entre eletrodutos de alturas diferentes

Ligue no mesmo ponto da planta dois eletrodutos com alturas diferentes (por exemplo, um no teto e outro no piso) e marque-os com o botão **Eletroduto**. A bancada faz a descida sozinha:

- **3D:** cada eletroduto que termina no ponto faz uma curva de 90° até a vertical, e o tubo horizontal é encurtado pelo raio da curva. O raio é de 3 diâmetros no rígido (curva pré-fabricada) e maior no flexível, reduzido se a vertical ou o trecho forem curtos. Se o 3D dos eletrodutos já existe, ele é refeito; se não, só a descida aparece.
- **Planta:** o símbolo de subida ou descida é desenhado no ponto.
- **Quantitativos:** a vertical entra como eletroduto, e cada curva do rígido como "Curva 90° vertical".

Para mudar uma descida depois, use **Eletrodutos ▾ > Editar descidas**. A tabela mostra cada descida (pavimento, posição, eletrodutos e diâmetro) com a altura de cima e a de baixo, que você pode mudar. Clicar numa linha seleciona os eletrodutos dela. Na coluna *Ligação*, **Caixa de passagem** troca as curvas por uma caixa no ponto. Mudar a altura muda o eletroduto inteiro, inclusive a outra ponta dele. O 3D e os símbolos que já existiam são refeitos.

### Prumadas entre pavimentos (pelo teto ou pelo piso)

Para levar um eletroduto ou uma eletrocalha de um pavimento a outro, desenhe o trecho de cada pavimento normalmente e deixe uma **ponta solta no mesmo ponto em planta** nos dois (a até 10 cm; use o snap). No eletroduto, ponta solta é a que não chega a uma caixa; na eletrocalha, a ponta que seria terminal. A bancada liga as duas pontas como prumada, com a vertical calculada pelas cotas dos pavimentos e pelas alturas de cada trecho, e trata cada pavimento assim:

| Onde | Eletroduto | Eletrocalha | Texto |
|---|---|---|---|
| No pavimento (sobe ou desce até a caixa, teto ↔ piso) | círculo com seta | seção com uma diagonal e seta | `Ø3/4" desce 2,50 m` |
| Pavimento de baixo: sai pelo **teto** | círculo duplo, seta saindo | seção com X, seta saindo | `Ø1" sobe ao 1º Pavimento 3,20 m` |
| Pavimento de cima: entra pelo **piso** | círculo duplo, seta entrando | seção com X, seta entrando | `Ø1" desce ao Térreo 3,20 m` |
| Pavimentos do meio: só **passa** | círculo duplo, seta atravessando | seção com X, seta atravessando | `Ø1" passa (Térreo → 2º Pavimento)` |

- **Legenda:** ganha uma linha para cada um desses casos que aparece no projeto.
- **Detalhar verticais:** desenha a prumada uma vez, com os pisos de todos os pavimentos que ela atravessa.
- **Quantitativo:** conta a prumada uma vez, no pavimento de baixo: eletroduto vertical; na eletrocalha, metros, curvas verticais, emendas e suportes de parede. A ponta da eletrocalha que vira prumada deixa de contar terminal.
- **Modelo 3D completo:** desenha a prumada atravessando a laje.
- **Avisos:** o Eletroduto deixa de avisar "ponta solta" para as pontas que são prumada.

## Bandejas e leitos

1. Desenhe o trajeto com linhas (o botão **Bandeja/leito** sem nada selecionado abre a ferramenta de linha). Um ramal que sai do meio de outra bandeja é desenhado com a ponta sobre ela.
2. Selecione as linhas e clique em **Eletrocalhas > Bandeja/leito**: escolha eletrocalha perfurada, lisa ou leito para cabos, largura, aba, altura de instalação (do piso à base) e tampa.
   - **Junções automáticas:** a ponta de uma bandeja a até 10 cm da borda de outra (o *Raio de encaixe* dos **Parâmetros do projeto**) é levada até ela: para o vértice mais próximo (vira curva ou cruzeta) ou, sem vértice perto, para o meio do trecho (vira tê). Não é preciso acertar o encontro com o snap.
   - **Cruzamentos:** duas bandejas na mesma altura que se cruzam viram cruzeta; em alturas diferentes, uma passa sob a outra.
3. A bancada guarda as linhas na pasta *Bandejas e leitos* do pavimento, desenha a bandeja em linha dupla na planta, gera o modelo 3D (fundo e abas, ou longarinas e travessas no leito) com as peças montadas, e escreve na planta a sigla de cada conexão. As curvas são em arco, com raio igual à largura da bandeja; os tês e as cruzetas têm o fundo quadrado na largura da principal, fechado nos lados sem ramal e dos dois lados de um ramal mais estreito. Os trechos retos são recortados para as peças encaixarem:

| Sigla | Peça | Quando |
|---|---|---|
| C90, C45 | Curva horizontal 90° ou 45° (outros ângulos com o valor medido) | dois trechos com mudança de direção |
| T | Tê horizontal | três trechos no mesmo nó, ou a ponta de um ramal sobre outra bandeja |
| X | Cruzeta horizontal | quatro trechos no mesmo nó |
| TF | Terminal de fechamento | ponta solta |
| R | Redução | trecho de seção menor que a bandeja principal do nó: mais estreito ou, na mesma largura, com aba mais baixa. Numa emenda ou depois de uma curva, é uma peça de 30 cm com as bordas inclinadas, na planta e no 3D; num tê, a boca do tê já sai na largura do ramal |
| CVE + CVI | Curvas verticais externa e interna 90°, com o trecho vertical entre elas | trecho em outra altura de instalação |

Para subir ou descer, desenhe os trechos com alturas diferentes e com as pontas no mesmo ponto: a bancada conta as duas curvas verticais, o trecho vertical (que entra nos metros e no 3D) e os suportes de parede dele. As siglas de um mesmo ponto aparecem juntas, por exemplo `T + R` ou `C90 + CVE + CVI`.

**Eletrocalhas > Suportes** coloca um suporte suspenso a 50 cm de cada conexão e os intermediários com vão de até 1,5 m (eletrocalha) ou 2,0 m (leito). Cada suporte é um perfilado 38x38 sob a bandeja e dois tirantes de 3/8" até a laje (altura de piso a piso do pavimento); aparece como um traço na planta e no modelo 3D. Repetir o comando refaz os suportes.

Nos quantitativos, entram no total e em cada pavimento:

- *Bandejas e leitos*: metros por tipo e seção com 5 % de perdas (inclusive os verticais), curvas horizontais e verticais, tês, cruzetas, reduções, terminais, emendas e tampa;
- *Suportes*: suportes suspensos, perfilado, vergalhão roscado, chumbadores, porcas e arruelas, e os suportes de parede dos trechos verticais;
- *Fixação*: parafusos cabeça lentilha 1/4" x 5/8" com porca e arruela (8 por emenda, 4 por terminal, 2 por suporte de parede) e 2 grampos da bandeja no perfilado por suporte.


### Saídas de eletroduto nas eletrocalhas

Termine o eletroduto na eletrocalha (ou a até 10 cm da borda dela) e marque-o com o botão **Eletroduto**; ou desenhe a eletrocalha depois, por cima das pontas. A bancada leva a ponta até a eletrocalha e cria a saída:

| Altura do eletroduto | Saída | Na planta |
|---|---|---|
| Entre a base e o topo da aba da eletrocalha | **Horizontal**, pela lateral: a ponta vai para a borda | ponto cheio e `SH Ø3/4"` |
| Abaixo (ou acima) da eletrocalha | **Vertical**, pelo fundo (ou por cima): o eletroduto faz curva de 90° e sobe até o fundo | ponto cheio e `SV Ø3/4"` |

- A saída entra nos quantitativos (grupo *Bandejas e leitos*, "Saída horizontal/vertical para eletroduto" com o diâmetro); no rígido, também bucha e arruela e, na vertical, a curva. A vertical soma nos metros de eletroduto.
- No 3D, cada saída ganha a peça: uma flange quadrada encostada na eletrocalha (na aba, do lado de fora, na horizontal; embaixo do fundo, na vertical) e a luva com anel por onde entra o eletroduto. A saída vertical aparece também com a curva e o tubo até o fundo da eletrocalha, e em **Editar descidas**.
- A ponta que chega à eletrocalha deixa de ser avisada como ponta solta.

## Folhas de desenho

Botão **Folhas ▾** (barra *Quadros e documentos*). As folhas são do TechDraw, com as margens da NBR 10068 e um carimbo editável (projeto, conteúdo, obra, cliente, desenho, responsável técnico, CREA/CFT, data, escala, folha e revisão). No alto do carimbo, uma faixa em destaque, com fundo colorido, mostra a **disciplina** (Elétrico em amarelo, Hidráulico em azul, Sanitário, Águas pluviais, Arquitetônico, Estrutural, Climatização, Incêndio, Gás, Telecomunicações, SPDA, Paisagismo, cada uma com a sua cor) e a **fase do projeto** (Estudo preliminar, Pré-projeto, Anteprojeto, Para aprovação, Projeto básico, Projeto executivo, Para execução, As built, também cada uma com a sua cor; o texto sai em preto ou branco, o que se lê melhor). À esquerda do projeto e do conteúdo da folha fica o quadro do **logotipo da empresa de projeto** (50 × 28 mm): indique o arquivo (PNG, JPG ou SVG) no campo *Logotipo da empresa* do **Novo projeto**, ou na linha *Carimbo: logotipo (arquivo)* de **Projeto > Parâmetros**, e ele aparece em todas as folhas, centrado e sem deformar; o projeto guarda uma cópia da imagem, então o logotipo continua nas folhas mesmo se o arquivo mudar de lugar. Para mudar um campo, dê dois cliques nele na folha.

- **Folhas do projeto** (o jeito rápido): escolha o formato, o que entra, a disciplina e a fase do projeto (vão para o carimbo de todas as folhas), e a bancada monta o jogo de folhas inteiro, na ordem: a **planta de cada pavimento** com a legenda e as notas, os **diagramas** (unifilares, multifilares e do gerador), as **folhas de detalhes** e o **quantitativo** em tabela. Cada folha sai com o carimbo preenchido e a maior escala que cabe; quando os detalhes não cabem numa folha, abre outra. Clique de novo depois de mudar o projeto: as folhas que a bancada montou são apagadas e montadas de novo, na ordem (as que você criou à mão não mudam; não ponha vistas à mão nas folhas da bancada).
- **Espessura das linhas na impressão:** em mm no papel, da linha normal (0,35 mm); as mais finas e as mais grossas mudam na mesma proporção. Para o projeto todo, em **Folhas do projeto** (campo *Espessura das linhas*) ou nos **Parâmetros do projeto**; para uma folha ou um desenho só, selecione-o na árvore e mude a propriedade **Espessura Linha** (grupo *Impressão*; 0 = a da folha ou a do projeto). O desenho muda sozinho, sem sair do lugar, e a escolha continua ao refazer as folhas. Letras escritas em traços ficam mais legíveis com 0,13 a 0,25 mm.
- **Detalhamentos**: a bancada acha os **detalhes típicos que o projeto usa** e os desenha cotados, com as medidas do projeto, à direita da planta:
  - alturas de montagem dos pontos usados (a elevação da parede com cada altura e o pé-direito);
  - eletrodutos embutidos na laje e no contrapiso;
  - caixa de passagem (planta e corte);
  - eletrocalha suspensa, uma por seção usada (largura, aba, altura, tirante e perfilado);
  - cada quadro com planilha: vista frontal sem a porta, corte, porta, dados, relação de circuitos com a posição de cada disjuntor e notas (edite em **Detalhe do quadro**, abaixo);
  - haste de aterramento com a caixa de inspeção, BEP;
  - captor Franklin, terminal aéreo e descida do SPDA (com o conector de medição, a proteção, a caixa e o anel). No SPDA também a fixação do condutor, a emenda, as conexões e as curvas da barra chata e o conector de medição com a proteção, com os códigos TEL e a fixação do projeto.
  Também puxa os detalhes que outros botões já desenham (verticais, mural de medição, esquema das prumadas). A janela lista o que achou, para marcar o que entra. Cada detalhe ganha o código DT-01, DT-02... e a escala dele (1:5 a 1:50), entra na planilha **Detalhamentos** (código, detalhe, descrição, onde se aplica, ocorrências, escala, referência, desenho e folha) e, se pedir, nas **folhas de detalhes**, cada um na escala dele. Os detalhes ficam no projeto como grupos que você pode mover; no próximo clique são refeitos onde você os deixou.
- **Detalhe do quadro**: selecione o quadro (o símbolo, a planilha, o detalhe ou a folha dele) e edite o detalhe com **prévia ao vivo**, igual ao que sai na folha:
  - *Montagem*: barramento **tipo pente** ou **espinha de peixe**; a ordem dos disjuntores (arraste na lista ou use *Antes* e *Depois*; clicar no disjuntor na prévia o acha na lista), *Nova fileira aqui*, *Trocar de lado* (na espinha), módulos por fileira, medidas da caixa, embutir ou sobrepor, porta cega, com visor ou sem porta, e o grau de proteção;
  - *Apresentação na folha*: escala (1:2 a 1:20), folha própria (A3 ou maior, se precisar) ou junto com os outros detalhes, colorido ou preto e branco, e o que sai: corte A-A, porta com a sigla e a advertência, dados do quadro, relação de circuitos, lista de componentes e notas (as da bancada ou as suas).

  O quadro 3D usa a mesma montagem e é refeito junto. As escolhas ficam guardadas no quadro: **Atualizar folhas**, **Detalhamentos** e **Folhas do projeto** refazem o detalhe com elas e com os circuitos atuais.
1. **Nova folha**: escolha o formato (A0 a A4) e o conteúdo. O carimbo já vem com o nome do projeto, a data e os dados da última folha (obra, cliente, responsável); a numeração 01/03, 02/03... é refeita em todas.
2. **Inserir na folha**: selecione na árvore o que vai para a folha e clique. Um **pavimento** vira a planta baixa (sem o modelo 3D); o **diagrama unifilar**, o multifilar, a **legenda**, as **notas**, os **detalhes das verticais** ou qualquer grupo viram desenhos; uma **planilha** (circuitos, quadro de cargas, componentes, quantitativo) vira tabela, com o tamanho das colunas da planilha e uma fonte comum (Arial no Windows); tabelas de antes ficam legíveis com **Atualizar folhas**. A tabela que **não cabe inteira** na folha (o quantitativo, quase sempre) é dividida: colunas lado a lado, acima ou ao lado do carimbo, com o cabeçalho e o grupo repetidos (*Pontos (continuação)*), e o que sobrar vai para outras folhas (*Quantitativo de materiais (1/2)*). Selecione a folha junto para escolher em qual entra; senão vai para a última. A bancada escolhe a maior escala normalizada (1:20, 1:25, 1:50, 1:75, 1:100...) em que tudo cabe, arruma as vistas sem invadir o carimbo, põe o título com a escala embaixo de cada uma e escreve a escala no carimbo.
3. **Corte na folha**: desenhe na planta uma linha onde o corte passa, selecione e clique. Sai o corte do modelo 3D (gere o **Modelo 3D** antes), com a letra (Corte A-A) e as setas na planta. Quem olha fica à esquerda da linha, do primeiro para o segundo ponto, e olha para a direita dela.
4. **Detalhe na folha**: desenhe um círculo (ou retângulo) em volta do que quer ampliar, selecione e clique. Sai o detalhe D1, D2... da planta, recortado no retângulo em volta da forma, em pelo menos o dobro da escala da folha, e o nome dele aparece na planta.
5. **Organizar folha**: arruma de novo as vistas da folha, na escala que você escolher ou na maior que couber.
6. **Atualizar folhas**: depois de mudar o projeto, redesenha as plantas, diagramas, detalhes e cortes de todas as folhas no mesmo lugar e escala (as tabelas inteiras o TechDraw atualiza sozinho; as divididas são refeitas aqui, com folhas a mais ou a menos se a planilha cresceu ou diminuiu). Os cortes de versões anteriores, que travavam o FreeCAD 1.1 por vários segundos, viram desenho leve no mesmo lugar, a não ser que tenham cotas.

**Carimbo paramétrico:** os campos do carimbo vêm de fontes, como os rótulos de informações do projeto no Revit, e se atualizam sozinhos em todas as folhas:

| Campo | De onde vem |
|---|---|
| Projeto, obra / endereço, cliente, desenho, responsável técnico, CREA / CFT | Planilha **Parâmetros do projeto** (linhas *Carimbo: …*); o projeto em branco é o nome do documento |
| Disciplina e fase do projeto (faixa colorida) | Linhas *Carimbo: disciplina* e *Carimbo: fase do projeto* dos **Parâmetros do projeto** (também no Novo projeto e em Folhas do projeto); aceita os nomes sem acento ou abreviados (*eletrica*, *asbuilt*, *pre projeto*) e outro nome qualquer, que sai em cinza. Para uma folha só, preencha *CarimboDisciplina* ou *CarimboFase* dela (ex.: uma folha *As built* num projeto executivo) |
| Conteúdo da folha, data, revisão | Propriedades *CarimboTitulo*, *CarimboData* e *CarimboRevisao* de cada folha (grupo *Carimbo*) |
| Folha | Numeração automática (01/03, 02/03...), refeita ao criar ou apagar folhas |
| Escala | A escala da folha, escrita ao organizar |

Editar um campo direto na folha (dois cliques) também vale: o texto volta para a fonte e aparece nas outras folhas (a numeração e a escala não mudam assim). Em projetos antigos, o que estava escrito no carimbo vai para os parâmetros na primeira atualização, e o carimbo ganha a faixa de disciplina e fase (ele fica 14 mm mais alto: use **Organizar folha** se uma vista encostar nele). Para desligar, use a preferência `CarimboParametrico` em `BaseApp/Preferences/Mod/Circuits`.

**Folha GPU (teste)**, no mesmo botão, mostra as folhas numa janela desenhada pela placa de vídeo, sem abrir a página do TechDraw: arraste para mover, use a roda para aproximar e clique para selecionar uma vista. Mostra também as cotas, os balões, as hachuras e os cortes do TechDraw. É só para ver.

Para imprimir ou exportar em PDF, use os botões do próprio TechDraw com a folha aberta.

## Documentação

### Quantitativos

**Documentos > Quantitativos** levanta os materiais do desenho e grava, com o mesmo nome:

- `Quantitativo_<projeto>.csv`, separado por ponto e vírgula, abre no Excel com os acentos certos;
- `Quantitativo_<projeto>.xlsx`, com as abas *Quantitativo* (total do projeto), *Por pavimento*, *Verticais* e *Fiação por circuito*;
- `Quantitativo_<projeto>.pdf`, com as mesmas tabelas, uma por pavimento, e os avisos;
- `_pavimentos.csv`, `_verticais.csv` e `_circuitos.csv`, com as tabelas auxiliares.

**Documentos > Planilha quantitativos** faz o mesmo levantamento dentro do projeto: cria (ou atualiza) a planilha *Quantitativos* na pasta *Planilhas*, com o total por grupo e, embaixo, o de cada pavimento. Clique de novo depois de mudar o projeto; o que for editado nela não volta ao desenho.

### Revisão de componentes

**Documentos > Revisão de componentes** cria (ou atualiza) a planilha *Revisão de componentes*, na pasta *Planilhas*, com uma linha por componente do projeto: pontos, quadros, interruptores, eletrodutos, eletrocalhas, condutores do SPDA e do aterramento, colunas de medição, prumadas, subidas, SPDA e equipamentos da biblioteca. Cada linha traz o objeto, o pavimento, o grupo, o tipo, a descrição, o quadro, o circuito, o comando, a potência, a tensão, a ligação, a altura, o comprimento, a posição e a **Verificação**, em vermelho quando há algo a conferir:

- carga sem circuito ou com potência zero;
- luz sem comando, interruptor sem comando, comando sem luz ou sem interruptor no pavimento;
- quadro sem planilha;
- componente fora de um pavimento;
- dois símbolos no mesmo ponto.

As colunas em amarelo são editáveis (descrição, quadro, circuito, comando, potência, tensão, ligação e altura dos pontos; circuito, comando e altura dos interruptores). Edite-as e clique de novo no botão: ele mostra as alterações e pergunta. *Sim* grava nos objetos (e atualiza a identificação dos pontos); *Não* descarta as edições e relê o projeto. Um valor que não serve (texto na potência, tensão fora da lista) é apontado e nada é gravado. Tudo é um passo só do Desfazer.

O quantitativo por pavimento soma em cada um os pontos, caixas, eletrodutos, verticais, fios, aterramento e os componentes dos quadros que estão nele; o que está fora de um pavimento aparece como *Sem pavimento*.

| Grupo | Como é contado |
|---|---|
| Pontos | Por tipo, tensão e potência |
| Interruptores | Simples, paralelo, intermediário, botão de campainha, fotocélula |
| Caixas | Uma por ponto: 4x2" na parede, octogonal 4x4" no teto, de piso; e as caixas de passagem |
| Eletrodutos | Trechos horizontais e verticais por diâmetro, com 10 % de perdas |
| Bandejas e leitos | Metros por tipo e seção, conexões, emendas e tampa |
| Suportes | Suporte suspenso por posição, com perfilado, tirantes até a laje e chumbadores |
| Fios e cabos | Metros por seção e função: fase, neutro, terra, retorno |
| Quadros | Símbolos de quadro e componentes de cada quadro |
| Aterramento | Hastes, caixas de inspeção, BEP, conectores haste-cabo e cabo de cobre nu por seção, com 10 % de perdas |

### Legenda, notas e relatório

- **Legenda:** desenha ao lado da planta os símbolos usados, inclusive os tipos de interruptor.
- **Planilha de notas** e **Notas:** escreva as notas numa planilha, uma por linha; o botão as desenha numeradas embaixo da legenda.
- **Sketches em preto:** os Sketches da bancada já nascem pretos, com a cor gravada no arquivo (o FreeCAD 1.0 voltava os Sketches para o branco ao abrir o projeto, porque a cor automática deles fica ligada; a bancada a desliga). O botão repinta os de projetos antigos; o relatório PDF repinta sozinho os dos diagramas.
- **Relatório PDF:** um **memorial descritivo e de cálculo** completo, com capa (dados do carimbo dos Parâmetros do projeto), sumário, seções numeradas, cabeçalho e rodapé com a página:
  1. identificação do projeto e contagem dos elementos; objetivo e normas; parâmetros e premissas de cálculo;
  2. previsão de cargas por ambiente (NBR 5410, 9.5.2) e o luminotécnico de cada um (K = 2A/(Hu·P), N = E·A/(Φ·Fu·Fm)); os ambientes calculados com **Luminotécnico** (Hu, K, Fu, N, malha, espaçamento, Em ≥ E e W/m², com aviso se a planta tiver outra quantidade de luminárias);
  3. por quadro: dados, quadro de cargas com o desequilíbrio, demanda (fatores, Id e disjuntor geral), a tabela resumo dos circuitos e a **memória de cálculo de cada circuito** com a fórmula e os valores substituídos: Ib, Ib ≤ In, Iz = Iz0·FCT·FCA ≥ In (com o agrupamento do trajeto na rede), ΔV pelo anexo G (com o comprimento da rede de eletrodutos), seção mínima, curto (S ≥ I·√t/k), condutor de proteção (tabela 58) e contatos indiretos (DR ou Lmáx no TN); DRs, IDR e componentes;
  4. curto-circuito (IEC 60909: R, X, |Z|, I″k3, κ, ip, I″k1 mín e Icu, com aviso quando o disjuntor do quadro não aguenta), **aterramento** (hastes, caixas de inspeção, BEP e metros de cabo de cobre nu por seção da planta; R1 pela fórmula de Dwight, α, λ e Rn das hastes em linha, comparadas com a resistência desejada), grupo gerador, **centro de medição** (andares e corrente de cada um, entrada, comparação de custo das três soluções e a adotada: a do busway desenhado, a gerada no desenho ou a mais barata; conjuntos, abrigo, alimentadores das unidades com a queda, ramais e chaves da descentralizada, colunas desenhadas e o orçamento), **busway** (ΔV = k·L·I/100 trecho a trecho com o ramal de entrada, limite da Tabela 41, caixas MEC por andar, shaft, materiais, os trechos desenhados e aviso se a corrente desenhada não é a do cálculo) e ocupação dos eletrodutos, quando existem no projeto;
  5. avisos (o que não atende aparece em vermelho e é listado no fim) e limitações dos cálculos;
  6. quantitativo de materiais, diagramas e vista 3D.

  Os circuitos são **verificados** com o cabo e o disjuntor da planilha (o que você adotou), não redimensionados. As fórmulas usam a fonte DejaVu (ou Arial) para os símbolos ≤, √, Δ, Φ; sem ela, aparecem por extenso. Cada diagrama gerado (unifilar e multifilar de cada quadro e a transferência rede/gerador) sai numa página: na hora de capturar, a bancada mostra só aquele diagrama, vira a vista para o topo e enquadra nele, grava a imagem com fundo branco na proporção do desenho e depois devolve a vista e a visibilidade como estavam. Gere os diagramas antes do relatório. A captura desliga por um instante a animação da câmera do FreeCAD, para a imagem não sair no meio do giro para o topo.

## SPDA e aterramento

O botão **SPDA e aterramento** da barra *Planta elétrica* reúne tudo o que o projeto de proteção contra descargas atmosféricas precisa:

- **Projeto SPDA** (NBR 5419:2026): selecione o contorno da cobertura (uma linha fechada, um retângulo ou uma face; ou o próprio edifício, que vale pelo retângulo envolvente; sem seleção, as paredes da bancada BIM) e clique. A janela traz a cota da cobertura e a do terreno dos pavimentos do projeto e pede o nível de proteção (NP I a IV, a antiga classe do SPDA), o método de captação (**malha** de 5, 10, 15 ou 20 m, ou **captores** tipo Franklin posicionados pela esfera rolante de 20 a 60 m de raio), o material (cobre, alumínio ou aço galvanizado, com as seções mínimas da norma), os terminais aéreos, as hastes, o anel (afastamento e profundidade), a resistividade do solo e, para a frequência de descargas, a densidade Ng e a localização. A prévia mostra tudo antes de confirmar. A bancada gera:
  - na **cobertura** (pasta *SPDA* do pavimento de cima): a captação (perímetro e malha, ou os captores com o raio protegido tracejado e as ligações), os terminais aéreos e as descidas D1, D2...;
  - no **terreno** (pasta *SPDA* do Térreo): as descidas, uma caixa de inspeção e uma haste em cada uma, o anel de aterramento tracejado e a ligação ao BEP (se houver o símbolo de BEP na planta);
  - o **3D** com os cabos, captores, terminais, descidas, anel, hastes e caixas;
  - as verificações: descidas nos cantos e no máximo a cada 10, 10, 15 ou 20 m, Nd = Ng·Ad·Cd·10⁻⁶ e o raio equivalente do anel contra o comprimento mínimo l1 (com as hastes que faltam);
  - os **materiais** (grupo *SPDA* dos quantitativos: cabos de captação, descida e aterramento, captores, terminais, suportes, conectores, conectores de medição, eletrodutos de proteção, caixas, hastes e conexões) e a seção **SPDA** do memorial.
  - em **alumínio**, a captação e as descidas são em **barra chata** (7/8" x 1/8", 70 mm², ou 3/4" x 1/4", 120 mm²), no 3D, na planta (cinza), nos textos e no memorial. A barra desce até o conector bimetálico, na caixa suspensa a 2,5 m do piso; dali ao anel segue cabo de cobre 50 mm², porque o alumínio não pode ser enterrado;
  - o quantitativo usa as famílias da **Termotécnica** (códigos TEL do catálogo 2023-1): barras com ou sem furos, parafusos, porcas e pasta das emendas, curvas, grampos das conexões, mastro, base e estais do captor, conector de medição, caixas, eletroduto e abraçadeiras, hastes. A **fixação** escolhida na janela (parafuso e bucha, isolador FIXATEL com parafusos, isolador colado ou ADERIBASE) define parafusos, arruelas, buchas, isoladores e vedante, a cada 1 m na cobertura e 1,5 m na fachada;
  O objeto é paramétrico: mude as propriedades, ou selecione o SPDA (ou um desenho dele) e clique de novo para editar pela janela.
- **Componentes do SPDA, um a um** (para desenhar o SPDA à mão ou completar o gerado), como as tomadas e os eletrodutos:
  - **Explodir SPDA**: selecione o SPDA gerado (ou um desenho dele) e clique. Ele vira elementos soltos para mover, apagar e acrescentar um a um: cada captor, terminal aéreo, conector de cruzamento, descida, conector de medição, proteção, haste e caixa de inspeção vira um símbolo, e a captação, o anel e as ligações viram condutores marcados (com o cabo 3D). Os materiais continuam os mesmos, agora contados pelos elementos. Desfazer volta o SPDA paramétrico.
  - **Captor Franklin**, **Terminal aéreo**, **Conector de cruzamento**, **Suporte do cabo**, **Descida do SPDA**, **Proteção da descida** e **Conector de medição**: símbolos inseridos com o mouse (clique, R gira, ESC encerra), como as tomadas, na pasta *SPDA* do pavimento; caixa 3D (o captor com o mastro de 3 m), legenda, IFC e quantitativos. Cada descida desenhada na cobertura conta o cabo até o anel enterrado (35 mm² de cobre). Os suportes são contados sozinhos a cada 1 m de cabo; se você desenhar símbolos de suporte num pavimento, valem os desenhados. O captor Franklin já inclui o mastro.
  - **Condutor SPDA**: desenhe o caminho com linhas (barra *Desenho*), selecione e clique, como no Eletroduto. Escolha a função (captação, descida, anel de aterramento ou ligação ao BEP), o material e a seção (a janela sugere a mínima da NBR 5419-3:2026 e avisa se ficar abaixo). A linha fica cor de cobre, com o tipo da função (captação cheia, descida traço e ponto, anel tracejado, equipotencialização pontilhada), vai para a pasta *SPDA* do pavimento e ganha o cabo 3D (o anel 0,5 m abaixo da linha, enterrado). Os metros, com 10 % de perdas, e os suportes a cada 1 m entram no grupo *SPDA* dos quantitativos; a legenda mostra os tipos de linha usados. Selecione de novo e clique para mudar a função ou a seção. Em alumínio, a captação e a descida são em barra chata (linha cinza, 3D da barra), e a janela pede a fixação.
- **Haste de aterramento**, **Caixa de inspeção**, **BEP** (barramento de equipotencialização principal) e **BEL** (barramento de equipotencialização local): símbolos na planta, guardados na pasta *Aterramento* do pavimento. A haste fica abaixo do piso no modelo 3D.
- **Condutor de aterramento:** desenhe o caminho do cabo com uma linha, selecione-a e escolha a seção (16 a 70 mm²). A linha fica verde, vai para a pasta *Aterramento* e o comprimento entra nos quantitativos como cabo de cobre nu.
- **Resistência de terra:** calcula a resistência de uma haste e de várias hastes em linha (fórmulas da IEEE 142) e o menor número de hastes que atinge a resistência desejada. Escolha o tipo de solo ou informe a resistividade medida. **Gravar no projeto** guarda as entradas na planilha *Cálculo de aterramento* (pasta *Aterramento*), e o memorial do relatório refaz a conta com elas; sem o cálculo gravado, o memorial usa as hastes da planta e 100 Ω·m, com aviso.

## Cálculos prediais

| Cálculo | O que faz |
|---|---|
| Demanda | Aplica fatores de demanda residenciais aos circuitos e grava no quadro |
| Alimentadores | Cabo do medidor até cada quadro e a queda de tensão somada até o último ponto |
| Gerador diesel | Potência do gerador pelas cargas, demanda, diversidade e partida do maior motor; disjuntor, cabos, neutro, PE e tanque de diesel |
| Luminotécnico | Método dos lúmens: quantidade, malha e iluminância; distribui as luminárias no retângulo selecionado e guarda o cálculo nele para o memorial |
| Pressurização | Vazão de ar da escada (portas fechadas e abertas), ventilador e motor |
| Bomba de recalque | Vazão, tubo, altura manométrica e motor |
| Resistência de terra | Resistência das hastes em linha e número de hastes (no botão SPDA e aterramento) |

### Alimentadores e queda de tensão total

**Cálculos > Alimentadores** mostra uma linha por quadro: quem o alimenta, a corrente (a demanda dele mais a dos quadros abaixo), o comprimento, o cabo, a queda até o quadro, o pior circuito e a queda total. Tudo é recalculado enquanto você edita.

- **Origem:** o quadro de cima ou o medidor. Quem já é um circuito do quadro de cima não é somado de novo.
- **Comprimento:** com 0, vale o dos eletrodutos, eletrocalhas e subidas entre os dois símbolos; sem ligação, digite.
- **Cabo:** *Automático* é o que suporta o disjuntor geral. **Usar os cabos que atendem** engrossa só os alimentadores que precisam.
- Quadro sem disjuntor geral que alimenta outros quadros recebe o disjuntor calculado pela soma deles.
- **Gravar** leva a origem, o comprimento e o cabo para a planilha de cada quadro e refaz a planilha *Alimentadores*. O resultado aparece no unifilar, no memorial e, em metros de cabo, no quantitativo.
- **Limite:** o parâmetro *Queda máxima total*, 7 % por padrão. A NBR 5410 (6.2.7) usa 7 % a partir do transformador; quando a concessionária entrega em baixa tensão, são 5 % a partir do ponto de entrega: confira o seu caso.

### Curto-circuito, fator de potência e partida de motor

- **Cálculos > Curto-circuito** (IEC 60909): no primeiro clique cria a planilha *Estudo de curto* com a entrada (rede e transformador, com valores de exemplo) e uma barra por quadro, com o cabo de entrada dele. Acerte a potência de curto da rede (ou a da concessionária), o transformador, a tensão e o cabo e o comprimento de cada quadro, e clique de novo: sai o I″k3, a corrente de pico, a fase-terra mínima e a capacidade de interrupção mínima de cada barra. O curto vai para o campo de curto de cada quadro (aparece no unifilar), e há aviso quando o disjuntor geral do quadro não aguenta.
- **Cálculos > Fator de potência**: com a potência ativa e o FP atual, dá os kvar para chegar a 0,92, o banco em estágios comerciais, a corrente de projeto do banco (× 1,35) e o risco de ressonância com a rede.
- **Cálculos > Partida de motor**: com a potência e a partida (direta, estrela-triângulo, soft-starter ou inversor), dá os contatores em AC-3, o relé térmico e o disjuntor-motor, e insere o motor na planta.

### Gerador diesel

1. Clique em **Cálculos > Gerador diesel**. Na primeira vez, a bancada cria a planilha **Cargas do gerador**, com uma linha por quadro do projeto (a potência instalada e o fator de demanda vêm do botão Demanda; sem ele, da soma dos circuitos) ou, sem quadros, com cargas de exemplo.
2. Revise a planilha, uma carga por linha: descrição, tipo, quantidade, potência de cada uma, unidade (kW, kVA ou cv), fator de potência, fator de demanda, partida do motor e se vai no gerador (S/N). Em branco valem quantidade 1, o fator de potência típico do tipo, demanda 1 e partida direta. Ponha N nas cargas que não são essenciais.
3. Clique de novo. O formulário pede tensão, regime (emergência ou prime), fator de diversidade e comprimento do cabo até o quadro de transferência; o resto fica nas opções avançadas.

O gerador escolhido é o primeiro da lista comercial que atende os três critérios, e o relatório mostra qual decidiu:

| Critério | Conta |
|---|---|
| Demanda em kVA | soma das demandas ÷ diversidade, com as cargas não lineares (nobreak, eletrônica, inversores) valendo 1,5 vez, dividida pelo carregamento máximo (80 % em emergência, 70 % em prime) |
| Demanda em kW | o gerador é de FP 0,8: kW da demanda ÷ (0,8 × carregamento) |
| Partida do maior motor | afundamento de tensão ΔV = x″d·Sp/(Sg + x″d·Sp) até o admissível (20 %); Sp = kVA do motor × 6 (direta), 2 (estrela-triângulo), 2,6 (compensadora), 3 (soft-starter) ou 1 (inversor) |

A altitude acima de 1000 m e a temperatura da sala acima de 40 °C reduzem a potência disponível. Com o gerador, o cálculo dá a corrente nominal, o disjuntor, os cabos de cobre por fase (cabos em paralelo acima de 300 mm²; capacidade da NBR 5410 com temperatura e agrupamento, e queda até a transferência), neutro igual à fase, PE pela tabela 58, o curto estimado nos terminais e o tanque para a autonomia escolhida. **Gravar e gerar diagrama** escreve o resumo nas colunas K e L e desenha o diagrama da transferência rede/gerador (veja *Unifilar e componentes*). Para mostrar o gerador e o QTA na planta, use **Quadros ▾ > Grupo gerador** e **Quadro transferência**.

Os formulários mostram poucas perguntas, com listas de opções prontas; o resto fica em **Opções avançadas**. O resultado é recalculado a cada mudança, e os valores usados voltam na próxima vez. Pressurização e bomba podem inserir o ponto de força do motor na planta, para entrar nos circuitos.

## Biblioteca

**Biblioteca ▾ > Equipamento** (ou **Componente**) abre a biblioteca:

- À esquerda, a **árvore das pastas da biblioteca**, que são as próprias categorias: *Tomadas*, *Interruptores*, *Iluminação*, *Quadros e proteção*, *Caixas*, *Equipamentos* e *Outros*, com as subpastas que você criar dentro delas e quantos itens cada uma tem. **Abrir pasta** abre no explorador a pasta escolhida. Em cima, a busca (por palavras, no nome e na descrição).
- No meio, os componentes com prévia e nome legível ("Tomada alta 1 módulo 110 V"). Dois cliques inserem.
- A lista, a árvore e a prévia têm fundo claro próprio, legível também no tema escuro do FreeCAD. A prévia de cada arquivo é a imagem `<nome>.png` ao lado dele (vista isométrica, ou de cima no símbolo 2D, fundo branco); sem ela, a miniatura gravada no arquivo, com o fundo escuro da vista trocado por branco.
- À direita, a prévia maior, os detalhes e o modo: **Link** (acompanha a biblioteca; o projeto precisa estar salvo, senão a bancada oferece cópia) ou **Cópia** (independente).
- **Exemplos da bancada**, desenhados sem arquivo, com medidas típicas e potência: quadros de embutir e de sobrepor, caixas 4×2, 4×4 e octogonal, plafon, luminária tubular, arandela, ar-condicionado split, chuveiro, motor de 3 cv, motobomba, gerador diesel e transformador.

Cada componente inserido vira uma **pasta própria dentro de *<pavimento> > Equipamentos***, no piso do pavimento ativo (ou do selecionado na árvore). Depois clique na planta para posicioná-lo (R gira 90°). Os exemplos ficam na altura de montagem deles, a partir do piso.

## Barras de ferramentas

Os botões com seta (▾) abrem uma lista; o botão mostra o último item usado.

| Barra | Botões |
|---|---|
| Planta elétrica | Projeto ▾, Ambientes ▾, Tomadas ▾, Energia ▾, Iluminação ▾, Comandos ▾, Circuitos ▾, SPDA e aterramento ▾ |
| Infraestrutura | Eletrodutos ▾, Eletrocalhas ▾, Verticais ▾ (subidas, descidas e prumadas), Fios e rotas ▾ (fiação automática, fiação, fiação nos eletrodutos, ajustar fiação, rota, ocupação) |
| Quadros e documentos | Quadros ▾, Medição ▾, Dados do quadro ▾ (planilhas, fases, quadro de cargas, componentes), Montar circuitos, Diagramas ▾, Cálculos ▾, Documentos ▾, Folhas ▾ |
| Modelo e biblioteca | Modelo 3D ▾, BIM e IFC ▾, Biblioteca ▾, Apoiar |

As barras seguem a ordem do trabalho: planta, infraestrutura, quadros e documentos, modelo. O menu **Elétrica** tem os mesmos grupos na mesma ordem.

**Comportamento padrão de todos os botões:**

- sem projeto aberto, os botões que precisam dele ficam apagados (só Novo projeto, Importar QET, os cálculos avulsos e Apoiar funcionam sem documento);
- cada botão que muda o projeto é um passo só do **Desfazer** (Ctrl+Z), com o nome do botão;
- o resultado aparece na barra de status (embaixo da janela), e só os resumos que valem a leitura abrem uma janela;
- quando falta selecionar algo, a mensagem é sempre "Selecione ... e clique de novo em <botão>", e quando falta um passo antes, um aviso diz qual;
- se um botão falhar no meio, o que ele tinha feito é desfeito e uma janela mostra o motivo (o detalhe fica em *Ver > Painéis > Visualização de relatório*).

As barras *Desenho*, *Modificador*, *Snap* e *Arquitetura* trazem as ferramentas do FreeCAD mais usadas em planta. O primeiro botão de *Arquitetura* é **Paredes por sketch**: pede espessura, altura e alinhamento, abre um Sketch no piso do pavimento ativo e, ao fechar, gera as paredes do BIM a partir das linhas, arcos e círculos. As cotas do Sketch comandam as paredes: selecione a parede e clique de novo no botão para mudá-las. Com um Sketch seu selecionado, gera as paredes dele. O primeiro botão de *Desenho* é o **plano de trabalho** (`Draft_SelectPlane`): mostra o plano atual e troca para planta (topo), frente, lateral, a vista atual ou a face selecionada, para desenhar em elevação ou corte. Todos os comandos estão nos menus **Elétrica** e **Desenho 2D**. O texto embaixo dos ícones pode ser desligado pela preferência `LegendaBotoes` em `BaseApp/Preferences/Mod/Circuits`.

## Limitações

- **Dimensionamento:** o método de instalação é sempre B1 (eletroduto), porque as bandejas ainda não entram na rede dos circuitos. A capacidade de interrupção dos disjuntores não é verificada, e o curto-circuito só quando o tempo de atuação é informado (disjuntores limitadores: confira o I²t no catálogo). Tabelas transcritas da NBR 5410:2004, a conferir com a norma.
- **Folhas de desenho:** conferidas no FreeCAD 1.0.2 e 1.1 (folhas exportadas em PDF: um quadrado de 100 mm sai com 100 mm nas duas; o 1.1 lê o desenho em outra unidade, e a bancada compensa pela versão). Os textos saem na folha com a altura que têm no desenho (antes, todos saíam com uns 6 mm). O detalhe é retangular e sai recortado no PDF, mas não no SVG exportado. As plantas e os diagramas na folha não se atualizam sozinhos: use **Atualizar folhas**.
- **Ocupação dos eletrodutos:** diâmetros internos dos eletrodutos e externos dos cabos (450/750 V, unipolares) aproximados, de catálogos de mercado; a rota é o caminho mais curto do quadro, não necessariamente o que você quer: confira com **Rota do circuito**.
- **Altura por trecho:** a altura muda só nos vértices; o eletroduto com mais de uma altura usa no 3D as curvas do raio do tipo (não as do Draft).
- **Fios e verticais:** dependem de a rede de eletrodutos estar conectada às caixas. Os fios não são roteados pelas prumadas entre pavimentos (cada pavimento é calculado à parte).
- **Demanda:** fatores de guias residenciais, não conferidos com a fonte; cada concessionária tem a sua tabela, e a demanda do edifício inteiro não é calculada.
- **Aterramento:** resistividades de solo típicas e fórmulas para hastes em linha; meça o solo e confira o valor máximo com a NBR 5410 e a NBR 5419.
- **Gerador diesel:** pré-dimensionamento com valores típicos (x″d, redução por altitude e temperatura, consumo, fator das cargas não lineares, potências comerciais): confirme com o catálogo do fabricante. Não calcula a sequência de partida de vários motores, o paralelismo de geradores nem a transferência (QTA); a capacidade dos cabos acima de 120 mm² é da NBR 5410, a conferir.
- **Pressurização, recalque e luminotécnico:** pré-dimensionamentos com parâmetros genéricos, a conferir com as normas, o Corpo de Bombeiros, o projeto hidráulico e os catálogos. No luminotécnico, o fator de utilização vem de uma curva genérica (luminária direta, teto e paredes claros); com o do catálogo da luminária o resultado é o certo.
- **Padrões:** os pontos novos usam as tensões dos parâmetros do projeto: tomadas e luzes na fase-neutro, chuveiro, ar-condicionado e ponto de força em 220 V (entre fases em 127/220 V, fase e neutro em 220/380 V); sem a planilha de parâmetros, 127/220 V. Mudar os parâmetros não altera os pontos já inseridos; DR marcado em todos os circuitos de tomadas e de uso específico.
- **Símbolos:** convenção da bancada, não cópia de uma norma.
- **Bandejas e leitos:** curvas verticais sempre de 90° e a altura de cada linha é única (para subir, divida em duas linhas); a redução tem sempre 30 cm e é concêntrica, e o tê é um quadrado na largura da principal, não o desenho do catálogo; o raio da curva é a largura da bandeja. Vão dos suportes, parafusos e materiais por regras usuais de catálogo, não de um fabricante.

A lista completa está em "Problemas conhecidos" do [AGENTS.md](AGENTS.md), e o plano das próximas etapas em [docs/Plano_proximas_etapas.md](docs/Plano_proximas_etapas.md).

## Desenvolvimento

```
Circuits/
├── AGENTS.md              arquitetura, regras e problemas conhecidos
├── docs/                  roadmap e guias
├── tests/unit/            testes sem FreeCAD
├── tests/gui/             regressão com o FreeCAD real
├── tools/                 gerador dos ícones dos símbolos
└── freecad/Circuits/
    ├── init_gui.py        bancada, barras e menus
    ├── commands/          comandos (botões)
    ├── UI/                diálogos
    ├── services/          operações no documento
    ├── objects/           objetos paramétricos
    ├── core/              regras, cálculos e tabelas, sem FreeCAD
    ├── Componentes/       biblioteca de modelos .FCStd
    └── Resources/         ícones e dados
```

Testes unitários, a partir da raiz do repositório:

```bash
python -B -m unittest discover -s tests/unit -t .
```

O [AGENTS.md](AGENTS.md) explica as camadas, como criar um comando, um símbolo ou um cálculo novo, e como rodar a regressão no FreeCAD real.

Os modelos da biblioteca ficam em `freecad/Circuits/Componentes/Eletrica/`, numa pasta por categoria (`Tomadas/`, `Interruptores/`, `Iluminação/`, `Quadros e proteção/`, `Caixas/`, `Equipamentos/`, `Outros/`); a categoria de um arquivo é a da pasta dele. Para acrescentar um componente, ponha o `.FCStd` na pasta da categoria (ou use **Biblioteca ▾ > Criar modelo**, que pergunta a pasta) e gere a prévia com `freecad tools/gerar_previas_biblioteca.py`. Não renomeie a pasta `Componentes`. Se um arquivo mudar de pasta, os projetos que o usam como link são religados sozinhos ao abrir (pelo nome do arquivo); salve o projeto depois.

## Licença e autor

MIT, conforme `package.xml`; o arquivo `LICENSE` ainda não foi adicionado ao repositório.

Autor: Lucas Losinskas.
