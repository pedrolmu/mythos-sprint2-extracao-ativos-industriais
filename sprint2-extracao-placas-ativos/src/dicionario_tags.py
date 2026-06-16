"""Dicionário de TAGs padrão por tipo de ativo industrial."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class TagDefinicao:
    """Metadados de uma TAG de extração."""

    nome: str
    descricao: str
    unidade: str
    padrao_regex: str
    grupo: int = 1


# Estratégia Sprint 2: manter EasyOCR + regex (melhor custo/benefício na Sprint 1).
TIPOS_ATIVO_SUPORTADOS = [
    "Motor",
    "Bomba",
    "Válvula",
    "Atuador",
    "Braço Robótico",
    "Prensa",
]

TAGS_MOTOR: Dict[str, TagDefinicao] = {
    "fabricante": TagDefinicao(
        "fabricante",
        "Fabricante do equipamento",
        "",
        r"(?:MFG|MANUFACTURER|FABRICANTE|MAKE)\s*[:\-]?\s*([A-Z][A-Z0-9\-\s&\.]{2,30})",
    ),
    "modelo": TagDefinicao(
        "modelo",
        "Modelo comercial",
        "",
        r"(?:MODEL|MODELO|TYPE|MOD\.?)\s*[:\-]?\s*([A-Z0-9\-\./]{2,30})",
    ),
    "numero_serie": TagDefinicao(
        "numero_serie",
        "Número de série",
        "",
        r"(?:SERIAL|S/?N|SN|N[ºO°])\s*[:\-]?\s*([A-Z0-9\-/]{3,25})",
        grupo=1,
    ),
    "potencia_kw": TagDefinicao(
        "potencia_kw",
        "Potência em quilowatts",
        "kW",
        r"(\d+[\.,]?\d*)\s*KW",
    ),
    "potencia_cv": TagDefinicao(
        "potencia_cv",
        "Potência em cavalo-vapor",
        "CV",
        r"(\d+[\.,]?\d*)\s*(?:CV|HP)",
    ),
    "tensao_v": TagDefinicao(
        "tensao_v",
        "Tensão nominal",
        "V",
        r"(\d{2,4})\s*V(?:\s|$|/|,)",
    ),
    "corrente_a": TagDefinicao(
        "corrente_a",
        "Corrente nominal",
        "A",
        r"(\d+[\.,]?\d*)\s*A(?:\s|$|/|,)",
    ),
    "frequencia_hz": TagDefinicao(
        "frequencia_hz",
        "Frequência de operação",
        "Hz",
        r"(\d{2,3})\s*HZ",
    ),
    "rotacao_rpm": TagDefinicao(
        "rotacao_rpm",
        "Rotação nominal",
        "RPM",
        r"(\d{3,5})\s*RPM",
    ),
    "grau_protecao_ip": TagDefinicao(
        "grau_protecao_ip",
        "Grau de proteção IP",
        "IP",
        r"IP\s?(\d{2}(?:\s?[A-Z])?)",
    ),
    "frame": TagDefinicao(
        "frame",
        "Frame NEMA / carcaça",
        "",
        r"(?:FRAME|CARCA[CÇ]A)\s*[:\-]?\s*([A-Z0-9]{2,8})",
    ),
    "classe_isolamento": TagDefinicao(
        "classe_isolamento",
        "Classe de isolamento",
        "",
        r"(?:CLASS|CLASSE|INS(?:ULATION)?)\s*[:\-]?\s*([A-H])",
        grupo=1,
    ),
}

TAGS_BOMBA: Dict[str, TagDefinicao] = {
    "fabricante": TagDefinicao(
        "fabricante",
        "Fabricante da bomba",
        "",
        r"(?:MFG|MANUFACTURER|FABRICANTE)\s*[:\-]?\s*([A-Z][A-Z0-9\-\s&\.]{2,30})",
    ),
    "modelo": TagDefinicao(
        "modelo",
        "Modelo da bomba",
        "",
        r"(?:MODEL|MODELO)\s*[:\-#]?\s*([A-Z0-9][A-Z0-9\-\./]{1,29})",
    ),
    "numero_serie": TagDefinicao(
        "numero_serie",
        "Número de série",
        "",
        r"(?:SERIAL|S/?N|SN)\s*[:\-]?\s*([A-Z0-9\-/]{3,25})",
    ),
    "potencia_kw": TagDefinicao(
        "potencia_kw",
        "Potência do motor acoplado",
        "kW",
        r"(\d+[\.,]?\d*)\s*KW",
    ),
    "vazao": TagDefinicao(
        "vazao",
        "Vazão nominal",
        "m³/h",
        r"(\d+[\.,]?\d*)\s*(?:M3/?H|M³/?H|GPM|L/MIN)",
    ),
    "pressao": TagDefinicao(
        "pressao",
        "Pressão de operação",
        "bar",
        r"(\d+[\.,]?\d*)\s*(?:BAR|PSI|KPA)",
    ),
    "altura_manometrica": TagDefinicao(
        "altura_manometrica",
        "Altura manométrica total",
        "m",
        r"(\d+[\.,]?\d*)\s*(?:M(?:\s*H)?|FT)",
    ),
    "rotacao_rpm": TagDefinicao(
        "rotacao_rpm",
        "Rotação do eixo",
        "RPM",
        r"(\d{3,5})\s*RPM",
    ),
    "temperatura_maxima": TagDefinicao(
        "temperatura_maxima",
        "Temperatura máxima de operação",
        "°C",
        r"(\-?\d{1,3})\s*(?:°C|°\s*C|DEG\s*C)\b",
    ),
}

TAGS_VALVULA: Dict[str, TagDefinicao] = {
    "fabricante": TagDefinicao(
        "fabricante",
        "Fabricante da válvula",
        "",
        r"(?:MFG|MANUFACTURER|FABRICANTE)\s*[:\-]?\s*([A-Z][A-Z0-9\-\s&\.]{2,30})",
    ),
    "modelo": TagDefinicao(
        "modelo",
        "Modelo / tag da válvula",
        "",
        r"(?:MODEL|MODELO|TAG|TYPE)\s*[:\-]?\s*([A-Z0-9\-\./]{2,30})",
    ),
    "numero_serie": TagDefinicao(
        "numero_serie",
        "Número de série",
        "",
        r"(?:SERIAL|S/?N|SN)\s*[:\-]?\s*([A-Z0-9\-/]{3,25})",
    ),
    "diametro": TagDefinicao(
        "diametro",
        "Diâmetro nominal",
        "mm",
        r"(\d+[\.,]?\d*)\s*(?:MM|IN|\")",
    ),
    "pressao_nominal": TagDefinicao(
        "pressao_nominal",
        "Pressão nominal PN",
        "bar",
        r"(?:PN|CLASS)\s*[:\-]?\s*(\d+[\.,]?\d*)",
    ),
    "material": TagDefinicao(
        "material",
        "Material do corpo",
        "",
        r"(?:MATERIAL|BODY)\s*[:\-]?\s*([A-Z0-9\-\s]{2,20})",
    ),
    "temperatura_operacao": TagDefinicao(
        "temperatura_operacao",
        "Temperatura de operação",
        "°C",
        r"(\-?\d{1,3})\s*(?:°C|°\s*C|DEG\s*C)\b",
    ),
    "norma": TagDefinicao(
        "norma",
        "Norma técnica aplicável",
        "",
        r"(?:ANSI|API|ISO|ASME|ABNT)\s*[:\-]?\s*([A-Z0-9\-\./]{2,20})",
    ),
}

# TAGs genéricas reutilizadas por outros tipos de ativo.
TAGS_GENERICAS: Dict[str, TagDefinicao] = {
    "fabricante": TAGS_MOTOR["fabricante"],
    "modelo": TAGS_MOTOR["modelo"],
    "numero_serie": TAGS_MOTOR["numero_serie"],
    "potencia_kw": TAGS_MOTOR["potencia_kw"],
    "tensao_v": TAGS_MOTOR["tensao_v"],
    "corrente_a": TAGS_MOTOR["corrente_a"],
}

DICIONARIO_TAGS: Dict[str, Dict[str, TagDefinicao]] = {
    "Motor": TAGS_MOTOR,
    "Bomba": TAGS_BOMBA,
    "Válvula": TAGS_VALVULA,
    "Atuador": TAGS_GENERICAS,
    "Braço Robótico": TAGS_GENERICAS,
    "Prensa": TAGS_GENERICAS,
}


def normalizar_tipo_ativo(tipo: str) -> str:
    """Normaliza entrada do usuário para um tipo suportado."""
    mapa = {t.lower(): t for t in TIPOS_ATIVO_SUPORTADOS}
    chave = tipo.strip().lower()
    if chave not in mapa:
        suportados = ", ".join(TIPOS_ATIVO_SUPORTADOS)
        raise ValueError(f"Tipo de ativo '{tipo}' não suportado. Opções: {suportados}")
    return mapa[chave]


def obter_tags_padrao(tipo_ativo: str) -> Dict[str, TagDefinicao]:
    """Retorna o dicionário de TAGs padrão para o tipo informado."""
    tipo = normalizar_tipo_ativo(tipo_ativo)
    return DICIONARIO_TAGS[tipo]


def listar_tags_padrao(tipo_ativo: str) -> List[str]:
    """Lista os nomes das TAGs padrão de um tipo de ativo."""
    return list(obter_tags_padrao(tipo_ativo).keys())
