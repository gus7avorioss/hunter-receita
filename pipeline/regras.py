"""Regras de negócio da prospecção de Novos (Sankhya Filial BH).

Tudo que é decisão comercial fica aqui: região, segmentos, faixa e nota.
A especificação completa está no documento prospeccao/01-especificacao.md do projeto.
"""
from datetime import date

# ---------------------------------------------------------------- região
# Mesorregiões do IBGE da área de atuação (Campo das Vertentes fica fora).
MESORREGIOES = {
    3107: "Metropolitana de Belo Horizonte",
    3109: "Oeste de Minas",
    3112: "Zona da Mata",
}
# Nomes que a Receita grafa diferente do IBGE: nome normalizado na Receita → nome normalizado no IBGE.
ALIASES_MUNICIPIO = {
    "AMPARODASERRA": "AMPARODOSERRA",
}
# Municípios-polo: +10 na nota. Nomes no formato normalizado (ver normalizar_nome).
POLOS = {"BELOHORIZONTE", "CONTAGEM", "BETIM", "DIVINOPOLIS", "JUIZDEFORA"}

# ---------------------------------------------------------------- filtros
SITUACAO_ATIVA = "02"
# Natureza jurídica: só entidades empresariais (códigos 2xxx).
# Ficam fora administração pública (1xxx), sem fins lucrativos (3xxx) e pessoas físicas (4xxx).
NATUREZAS_ACEITAS = ("2",)
# Porte mínimo: EPP para cima (decisão de 13/12/2026). Porte declarado à Receita:
# 00 não informado · 01 ME (até R$ 360 mil/ano) · 03 EPP (até R$ 4,8 mi) · 05 Demais.
PORTE_ME, PORTE_NAO_INFORMADO, PORTE_DEMAIS = "01", "00", "05"

# ---------------------------------------------------------------- faixa
CAPITAL_SMB = 1_000_000.0      # capital social a partir do qual a empresa vai para SMB
ESTAB_SMB = 2                  # nº de estabelecimentos ativos a partir do qual vai para SMB

# ---------------------------------------------------------------- nota
PONTOS = {
    "filial_recente": 25,      # abriu estabelecimento nos últimos 12 meses
    "saiu_simples": 20,        # excluída do Simples nos últimos 24 meses
    "segmento_foco": 20,       # manufatura ou atacado/distribuição
    "segmento_outros": 10,
    "idade": 15,               # empresa com 3 a 15 anos
    "polo": 10,                # sede (ou unidade da região) num município-polo
}
MESES_FILIAL = 12
MESES_SIMPLES = 24
IDADE_MIN, IDADE_MAX = 3, 15
SEGMENTOS_FOCO = {"Manufatura", "Atacado/Distribuidor"}

# ---------------------------------------------------------------- segmentos
# Ordem importa: a primeira regra que casar com o CNAE vence.
# Cada regra: (prefixo do CNAE de 7 dígitos, segmento, subsegmento)
_REGRAS_CNAE = [
    # Tecnologia (antes de atacado, para distribuidores de TI terem subsegmento próprio)
    ("4651601", "Atacado/Distribuidor", "Distribuidores de TI"),
    ("4651602", "Atacado/Distribuidor", "Distribuidores de TI"),
    ("4652400", "Atacado/Distribuidor", "Distribuidores de TI"),
    ("6204", "Tecnologia", "Consultorias de TI"),
    ("6311", "Tecnologia", "Data Centers e Cloud"),
    ("6319", "Tecnologia", "Data Centers e Cloud"),
    ("6209", "Tecnologia", "Integradores de Sistemas"),
    ("6201", "Tecnologia", "Software Houses / ISVs"),
    ("6202", "Tecnologia", "Software Houses / ISVs"),
    ("6203", "Tecnologia", "Software Houses / ISVs"),
    ("61", "Tecnologia", "Telecoms Regionais"),
    ("62", "Tecnologia", "TI (outros)"),
    ("63", "Tecnologia", "TI (outros)"),
    # Serviços
    ("6920601", "Serviços", "Contabilidade e Consultoria"),
    ("6920602", "Serviços", "Contabilidade e Consultoria"),
    ("7020400", "Serviços", "Contabilidade e Consultoria"),
    ("85", "Serviços", "Educação e Treinamento"),
    ("7112", "Serviços", "Engenharia e Manutenção"),
    ("7119", "Serviços", "Engenharia e Manutenção"),
    ("331", "Serviços", "Engenharia e Manutenção"),   # manutenção de máquinas (grupo 33.1)
    ("332", "Serviços", "Engenharia e Manutenção"),   # instalação de máquinas (grupo 33.2)
    ("4321", "Serviços", "Engenharia e Manutenção"),
    ("4322", "Serviços", "Engenharia e Manutenção"),
    ("8111", "Serviços", "Facilities e Terceirização"),
    ("8121", "Serviços", "Facilities e Terceirização"),
    ("8011", "Serviços", "Facilities e Terceirização"),
    ("781", "Serviços", "Facilities e Terceirização"),
    ("782", "Serviços", "Facilities e Terceirização"),
    ("783", "Serviços", "Facilities e Terceirização"),
    ("5620101", "Serviços", "Facilities e Terceirização"),
    ("77", "Serviços", "Locação e Rental"),
    ("86", "Serviços", "Saúde e Bem-estar"),
    ("9313100", "Serviços", "Saúde e Bem-estar"),
    # Atacado, varejo, agro
    ("46", "Atacado/Distribuidor", "Atacado"),
    ("47", "Varejo", "Varejo"),
    # Veículos e autopeças (divisão 45, incluído em 14/12/2026): concessionárias no varejo, distribuidores no atacado
    ("4511101", "Varejo", "Concessionárias e veículos"),
    ("4511102", "Varejo", "Concessionárias e veículos"),
    ("4511", "Atacado/Distribuidor", "Veículos (atacado)"),
    ("4530703", "Varejo", "Autopeças"),
    ("4530704", "Varejo", "Autopeças"),
    ("4530", "Atacado/Distribuidor", "Autopeças"),
    ("4541203", "Varejo", "Concessionárias e veículos"),
    ("4541204", "Varejo", "Concessionárias e veículos"),
    ("4541206", "Varejo", "Autopeças"),
    ("4541", "Atacado/Distribuidor", "Veículos (atacado)"),
    # Construção (divisões 41 a 43, incluído em 14/12/2026); 4321/4322 já ficaram em Engenharia e Manutenção
    ("41", "Serviços", "Construção"),
    ("42", "Serviços", "Construção"),
    ("43", "Serviços", "Construção"),
    # Transporte de passageiros (incluído em 14/12/2026)
    ("4921", "Logística", "Transporte de passageiros"),
    ("4922", "Logística", "Transporte de passageiros"),
    ("4929", "Logística", "Transporte de passageiros"),
    # Logística e transporte de cargas (incluído em 13/12/2026)
    ("4930", "Logística", "Transporte rodoviário de cargas"),
    ("5211", "Logística", "Armazéns e centros de distribuição"),
    ("5212", "Logística", "Armazéns e centros de distribuição"),
    ("5250", "Logística", "Operadores logísticos e agenciamento de cargas"),
    ("5320202", "Logística", "Entregas rápidas"),
    ("01", "Agro", "Agro"),
    ("02", "Agro", "Agro"),
    ("03", "Agro", "Agro"),
]
# Manufatura: divisões 10 a 33 (o grupo 33.x já foi capturado acima como serviço)
_MANUFATURA = {f"{d:02d}" for d in range(10, 34)}
# Mineração (indústria extrativa, divisões 05 a 09): subsegmento de Manufatura (incluído em 14/12/2026)
_MINERACAO = {f"{d:02d}" for d in range(5, 10)}


def classificar_cnae(cnae: str):
    """Devolve (segmento, subsegmento) ou None se o CNAE estiver fora do ICP."""
    cnae = (cnae or "").strip()
    if len(cnae) != 7:
        return None
    for prefixo, seg, sub in _REGRAS_CNAE:
        if cnae.startswith(prefixo):
            return seg, sub
    if cnae[:2] in _MANUFATURA:
        return "Manufatura", "Manufatura"
    if cnae[:2] in _MINERACAO:
        return "Manufatura", "Mineração"
    return None


# ---------------------------------------------------------------- utilidades
def normalizar_nome(nome: str) -> str:
    """'São João del-Rei' e 'SAO JOAO DEL REI' viram 'SAOJOAODELREI'."""
    import unicodedata
    s = unicodedata.normalize("NFKD", nome or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s.upper() if c.isalnum())


def data_rf(s: str):
    """Datas da Receita vêm como AAAAMMDD; '0', '00000000' ou vazio = sem data."""
    s = (s or "").strip()
    if len(s) != 8 or not s.isdigit() or s == "00000000":
        return None
    try:
        return date(int(s[:4]), int(s[4:6]), int(s[6:]))
    except ValueError:
        return None


def meses_entre(inicio: date, fim: date) -> int:
    return (fim.year - inicio.year) * 12 + (fim.month - inicio.month) - (1 if fim.day < inicio.day else 0)


def capital(s: str) -> float:
    """Capital social vem como '150000,00'."""
    try:
        return float((s or "0").replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- faixa e nota
def faixa(optante_simples: bool, capital_social: float, n_estab: int):
    """Devolve (fila, confirmar_faturamento)."""
    if optante_simples:
        return "Inside", False
    if capital_social >= CAPITAL_SMB or n_estab >= ESTAB_SMB:
        return "SMB", False
    return "Inside", True   # zona cinzenta: não optante sem sinal claro de porte


def porte_aceito(porte: str, optante_simples: bool) -> bool:
    """EPP para cima. Porte não informado só entra se a empresa estiver fora do Simples."""
    if porte == PORTE_ME:
        return False
    if porte == PORTE_NAO_INFORMADO and optante_simples:
        return False
    return True


def nota(*, segmento, ref: date, abertura, ultima_filial, exclusao_simples,
         optante_simples, municipio_norm, porte=""):
    """Devolve (nota, lista de motivos)."""
    pts, motivos = 0, []
    if ultima_filial and 0 <= meses_entre(ultima_filial, ref) < MESES_FILIAL:
        pts += PONTOS["filial_recente"]
        motivos.append(f"abriu unidade em {ultima_filial:%m/%Y}")
    # Saída do Simples só conta como crescimento se a empresa também declara porte "Demais"
    # (acima de EPP). Sem isso, a maioria das exclusões é da própria Receita, por dívida.
    if (not optante_simples and exclusao_simples and porte == PORTE_DEMAIS
            and 0 <= meses_entre(exclusao_simples, ref) < MESES_SIMPLES):
        pts += PONTOS["saiu_simples"]
        motivos.append(f"saiu do Simples em {exclusao_simples:%m/%Y}")
    if segmento in SEGMENTOS_FOCO:
        pts += PONTOS["segmento_foco"]
        motivos.append("segmento foco")
    else:
        pts += PONTOS["segmento_outros"]
    if abertura:
        anos = meses_entre(abertura, ref) // 12
        if IDADE_MIN <= anos <= IDADE_MAX:
            pts += PONTOS["idade"]
            motivos.append(f"{anos} anos de empresa")
    if municipio_norm in POLOS:
        pts += PONTOS["polo"]
        motivos.append("município-polo")
    return min(pts, 100), motivos
