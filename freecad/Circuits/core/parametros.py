"""Parâmetros do projeto elétrico, sem FreeCAD.

Os valores ficam na planilha "Parâmetros do projeto" e chegam aqui como
{nome: texto}. ``ler`` completa o que faltar com ``PADROES``, converte os
números (aceita vírgula decimal) e troca valores inválidos pelo padrão.

Unidades: tensões em V, temperaturas em °C, quedas em %, sensibilidade do DR
em mA, corrente de curto em kA, resistência de aterramento em Ω.
"""

ESQUEMAS = ("TN-S", "TN-C-S", "TT")
ISOLACOES = ("PVC", "EPR", "XLPE")
MATERIAIS = ("cobre", "aluminio")
ELETRODUTOS = ("PVC", "PVC reforçado", "PEAD")

# nome -> (padrão, rótulo na planilha, dica)
CAMPOS = {
    "tipo_edificacao": ("", "Tipo de edificação", "Residencial unifamiliar, residencial multifamiliar, comercial ou industrial"),
    "fornecimento": ("", "Fornecimento", "Monofásico, bifásico ou trifásico, conforme a categoria de atendimento"),
    "concessionaria": ("", "Concessionária", "Distribuidora de energia; define as tabelas de demanda e o padrão de entrada"),
    "tensao_fn": (127.0, "Tensão fase-neutro [V]", "127 ou 220 V, conforme a rede da concessionária"),
    "tensao_ff": (220.0, "Tensão fase-fase [V]", "220 ou 380 V, conforme a rede da concessionária"),
    "icc_entrada_ka": (5.0, "Corrente de curto na entrada [kA]", "Informada pela concessionária no ponto de entrega"),
    "esquema": ("TN-S", "Esquema de aterramento", "TN-S, TN-C-S ou TT"),
    "resistencia_terra": (10.0, "Resistência de aterramento [Ω]", "Medida ou calculada; usada no esquema TT"),
    "material": ("cobre", "Material dos condutores", "cobre ou aluminio"),
    "isolacao": ("PVC", "Isolação dos condutores", "PVC (70 °C), EPR ou XLPE (90 °C)"),
    "temperatura_ambiente": (30.0, "Temperatura ambiente [°C]", "Temperatura do ar onde passam os cabos"),
    "temperatura_solo": (20.0, "Temperatura do solo [°C]", "Para linhas enterradas"),
    "queda_terminal": (4.0, "Queda máxima nos circuitos terminais [%]", "NBR 5410: 4 % a partir do quadro"),
    "queda_total": (7.0, "Queda máxima total [%]", "NBR 5410, 6.2.7: 7 % a partir do transformador; 5 % a partir do ponto de entrega em baixa tensão da concessionária"),
    "tempo_curto": (0.0, "Tempo de atuação no curto [s]",
                    "0 não verifica: disjuntores limitadores têm I²t menor que I²·t; confira no catálogo. "
                    "Preencha (ex.: 0,1 s) para verificar S ≥ I·√t / k"),
    "sensibilidade_dr": (30.0, "Sensibilidade do DR [mA]", "30 mA para proteção de pessoas"),
    "curva_iluminacao": ("B", "Curva dos disjuntores de iluminação", "B ou C"),
    "curva_tomadas": ("C", "Curva dos disjuntores de tomadas e uso específico", "B, C ou D"),
    "simbolos_descida_caixas": ("S", "Símbolo de descida em cada caixa",
                                "S: símbolo de subida/descida em toda caixa fora da altura do eletroduto; "
                                "N: só nas mudanças de altura entre eletrodutos e nas eletrocalhas"),
    "eletroduto_teto": ("PVC", "Eletroduto no teto e na parede",
                        "Material do flexível na Fiação automática e na janela Eletroduto: PVC (normal), "
                        "PVC reforçado ou PEAD"),
    "eletroduto_piso": ("PVC reforçado", "Eletroduto no piso",
                        "Material do flexível no piso: PVC reforçado, PEAD ou PVC (normal)"),
    "eletroduto_nas_notas": ("S", "Eletroduto mais usado nas notas",
                             "S: nas folhas, o eletroduto que mais se repete vai para as notas e a planta só mostra "
                             "os diferentes; N: a planta mostra todos"),
    "raio_encaixe": (100.0, "Raio de encaixe (mm)",
                     "Ao marcar eletrodutos e eletrocalhas, só o que está a até esta distância da caixa, de outro "
                     "eletroduto ou da borda da eletrocalha é puxado; aumente para puxar de mais longe"),
    # carimbo das folhas (``core.folhas.CARIMBO_DO_PROJETO``): mudar aqui muda todas as folhas
    "projeto": ("", "Carimbo: projeto", "Nome do projeto nas folhas; em branco, o nome do documento"),
    "obra": ("", "Carimbo: obra / endereço", "Aparece no carimbo de todas as folhas"),
    "cliente": ("", "Carimbo: cliente", "Aparece no carimbo de todas as folhas"),
    "desenhista": ("", "Carimbo: desenho (desenhista)", "Quem desenhou; aparece no carimbo de todas as folhas"),
    "responsavel": ("", "Carimbo: responsável técnico", "Aparece no carimbo de todas as folhas"),
    "registro": ("", "Carimbo: CREA / CFT", "Registro do responsável técnico"),
    "logo": ("", "Carimbo: logotipo (arquivo)",
             "Imagem PNG, JPG ou SVG da empresa de projeto, no quadro do canto esquerdo do carimbo de todas as "
             "folhas; caminho completo ou relativo à pasta do projeto. Em branco, o quadro fica vazio"),
    # faixa de destaque do carimbo, com fundo colorido (``core.folhas.DISCIPLINAS`` e ``FASES``)
    "disciplina": ("Elétrico", "Carimbo: disciplina",
                   "Elétrico, Hidráulico, Sanitário, Águas pluviais, Arquitetônico, Estrutural, Climatização, "
                   "Incêndio, Gás, Telecomunicações, SPDA ou Paisagismo; cada uma com a sua cor no carimbo"),
    "fase": ("Projeto executivo", "Carimbo: fase do projeto",
             "Estudo preliminar, Pré-projeto, Anteprojeto, Para aprovação, Projeto básico, Projeto executivo, "
             "Para execução ou As built; cada uma com a sua cor no carimbo"),
    "espessura_linha": (0.35, "Folhas: espessura das linhas (mm)",
                        "Da linha normal dos desenhos no papel impresso; as mais finas e as mais grossas mudam na "
                        "mesma proporção. Cada folha e cada desenho podem ter a sua (propriedade Espessura Linha)"),
}
PADROES = {nome: dados[0] for nome, dados in CAMPOS.items()}
_ESCOLHAS = {
    "esquema": ESQUEMAS,
    "isolacao": ISOLACOES,
    "material": MATERIAIS,
    "curva_iluminacao": ("B", "C", "D"),
    "curva_tomadas": ("B", "C", "D"),
    "simbolos_descida_caixas": ("S", "N"),
    "eletroduto_teto": ELETRODUTOS,
    "eletroduto_piso": ELETRODUTOS,
    "eletroduto_nas_notas": ("S", "N"),
}


def _numero(texto):
    return float(str(texto).strip().replace(",", "."))


def _escolha(texto, opcoes):
    """A opção que corresponde ao texto, sem diferenciar maiúsculas, ou None."""
    procurado = str(texto).strip().lower()
    return next((opcao for opcao in opcoes if opcao.lower() == procurado), None)


def ler(valores):
    """Parâmetros completos a partir dos textos da planilha.

    Args:
        valores: {nome: texto}; nomes que não estão em ``CAMPOS`` são ignorados.
    Returns:
        Novo dicionário com todos os nomes de ``CAMPOS``.
    """
    resultado = dict(PADROES)
    for nome, texto in (valores or {}).items():
        if nome not in PADROES or str(texto).strip() == "":
            continue
        padrao = PADROES[nome]
        if nome in _ESCOLHAS:
            escolhido = _escolha(texto, _ESCOLHAS[nome])
            if escolhido is not None:
                resultado[nome] = escolhido
        elif isinstance(padrao, float):
            try:
                resultado[nome] = _numero(texto)
            except ValueError:
                pass
        else:
            resultado[nome] = str(texto).strip()
    return resultado


def tensao_do_ponto(parametros, ligacao):
    """(tensão [V], ligação) de um ponto novo na rede do projeto.

    F+N usa a tensão fase-neutro e 3F, a fase-fase. O ponto F+F (chuveiro, ar-condicionado) é um aparelho
    de 220 V: onde a fase-neutro já é dessa faixa (220/380 V), ele vira F+N; senão, usa a fase-fase.
    """
    fn, ff = parametros["tensao_fn"], parametros["tensao_ff"]
    if ligacao == "F+F" and fn >= 200.0:
        ligacao = "F+N"
    return (fn if ligacao == "F+N" else ff), ligacao


def tensao_do_circuito(parametros, n_fases):
    """Tensão entre os condutores do circuito [V]: fase-neutro no monofásico, fase-fase nos outros."""
    return parametros["tensao_fn"] if int(n_fases) <= 1 else parametros["tensao_ff"]
