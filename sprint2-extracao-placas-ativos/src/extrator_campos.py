"""Extração estruturada de campos via regex e dicionário de TAGs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from .dicionario_tags import TagDefinicao, obter_tags_padrao


@dataclass
class CampoExtraido:
    """Campo técnico extraído do texto OCR."""

    tag: str
    valor: str
    unidade: str
    origem: str  # 'padrao' ou 'customizada'


@dataclass
class TagCustomizada:
    """TAG definida pelo usuário para um tipo de ativo."""

    nome: str
    padrao_regex: str
    unidade: str = ""
    descricao: str = ""


def _aplicar_regex(texto: str, tag: TagDefinicao) -> Optional[str]:
    match = re.search(tag.padrao_regex, texto, flags=re.IGNORECASE)
    if not match:
        return None
    grupo = tag.grupo if tag.grupo <= len(match.groups()) else 1
    valor = match.group(grupo)
    return valor.strip() if valor else None


def extrair_campos(
    texto_ocr: str,
    tipo_ativo: str,
    tags_customizadas: Optional[List[TagCustomizada]] = None,
) -> List[CampoExtraido]:
    """
    Extrai campos técnicos do texto OCR usando TAGs padrão do tipo de ativo
    e TAGs customizadas informadas pelo usuário.
    """
    texto = texto_ocr.upper()
    campos: List[CampoExtraido] = []
    tags_usadas: set[str] = set()

    for nome, definicao in obter_tags_padrao(tipo_ativo).items():
        valor = _aplicar_regex(texto, definicao)
        if valor:
            campos.append(
                CampoExtraido(
                    tag=nome,
                    valor=valor,
                    unidade=definicao.unidade,
                    origem="padrao",
                )
            )
            tags_usadas.add(nome)

    # Heurísticas herdadas da Sprint 1 para motores (complementam o dicionário).
    if tipo_ativo == "Motor":
        campos.extend(_heuristicas_motor_sprint1(texto, tags_usadas))

    campos.extend(_heuristicas_planta(texto, tags_usadas))

    for tag_custom in tags_customizadas or []:
        definicao = TagDefinicao(
            nome=tag_custom.nome,
            descricao=tag_custom.descricao,
            unidade=tag_custom.unidade,
            padrao_regex=tag_custom.padrao_regex,
        )
        valor = _aplicar_regex(texto, definicao)
        if valor:
            campos.append(
                CampoExtraido(
                    tag=tag_custom.nome,
                    valor=valor,
                    unidade=tag_custom.unidade,
                    origem="customizada",
                )
            )

    return campos


def _heuristicas_planta(texto: str, tags_usadas: set[str]) -> List[CampoExtraido]:
    """Identifica TAG de planta no formato 020-M-0502 quando modelo não foi encontrado."""
    extras: List[CampoExtraido] = []
    if "modelo" not in tags_usadas:
        match = re.search(r"\b(\d{3}-[A-Z]-\d{4})\b", texto)
        if match:
            extras.append(CampoExtraido("modelo", match.group(1), "", "padrao"))
    return extras


def _heuristicas_motor_sprint1(texto: str, tags_usadas: set[str]) -> List[CampoExtraido]:
    """Padrões adicionais validados na Sprint 1 (identificação por contexto)."""
    extras: List[CampoExtraido] = []

    if "rotacao_rpm" not in tags_usadas:
        match = re.search(r"(\d{3,5})\s*RPM", texto)
        if match:
            extras.append(CampoExtraido("rotacao_rpm", match.group(1), "RPM", "padrao"))

    if "frame" not in tags_usadas:
        match = re.search(r"FRAME\s*[:\-]?\s*(\d{2,4})", texto)
        if match:
            extras.append(CampoExtraido("frame", match.group(1), "", "padrao"))

    if "modelo" not in tags_usadas:
        match = re.search(r"\b(\d{3}-[A-Z]-\d{4})\b", texto)
        if match:
            extras.append(CampoExtraido("modelo", match.group(1), "", "padrao"))

    if "fabricante" not in tags_usadas:
        for fabricante in ("SIEMENS", "WEG", "ABB", "BALDOR", "TOSHIBA"):
            if fabricante in texto:
                extras.append(CampoExtraido("fabricante", fabricante, "", "padrao"))
                break

    return extras


def campos_para_dict(campos: List[CampoExtraido]) -> Dict[str, str]:
    """Converte lista de campos em dicionário tag -> valor."""
    return {c.tag: c.valor for c in campos}
