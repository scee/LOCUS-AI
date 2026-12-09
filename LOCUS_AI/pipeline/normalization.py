"""
Normalização territorial do LOCUS AI.

Este módulo:
- preserva identificadores administrativos como strings;
- valida a estrutura dos códigos DT, DTMN e DTMNFR;
- permite validar pertença a uma referência oficial carregada pelo utilizador;
- normaliza a apresentação de códigos postais portugueses;
- distingue validação estrutural de validação de existência/atribuição.

Não contém uma lista oficial de códigos. Para validação de pertença,
é necessário fornecer uma referência CAOP/CDA atualizada.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional


ADMIN_PATTERNS = {
    "district": re.compile(r"^[A-Z0-9]{2}$"),
    "municipality": re.compile(r"^[A-Z0-9]{4}$"),
    "parish": re.compile(r"^[A-Z0-9]{6}$"),
}

POSTAL_FULL_PATTERN = re.compile(r"^(\d{4})-?(\d{3})$")
POSTAL_PREFIX_PATTERN = re.compile(r"^\d{4}$")
POSTAL_SUFFIX_PATTERN = re.compile(r"^\d{3}$")


def _clean_identifier(value: object) -> Optional[str]:
    """Converte um identificador em texto sem remover zeros à esquerda."""
    if value is None:
        return None
    text = str(value).strip().upper()
    if not text or text in {"NAN", "NONE", "NULL"}:
        return None
    return text


def normalize_admin_code(value: object) -> Optional[str]:
    """
    Normaliza apenas a representação superficial de um código administrativo.

    Não converte para inteiro, não acrescenta zeros e não tenta corrigir
    códigos de comprimento inesperado.
    """
    return _clean_identifier(value)


def validate_admin_code_format(
    value: object,
    level: str,
) -> dict:
    """
    Valida o formato de um código administrativo.

    level: 'district', 'municipality' ou 'parish'.
    """
    if level not in ADMIN_PATTERNS:
        raise ValueError(
            "level deve ser 'district', 'municipality' ou 'parish'."
        )

    code = normalize_admin_code(value)
    if code is None:
        return {
            "value": code,
            "valid_format": False,
            "status": "missing",
            "level": level,
        }

    valid = bool(ADMIN_PATTERNS[level].fullmatch(code))
    return {
        "value": code,
        "valid_format": valid,
        "status": "valid_format" if valid else "invalid_format",
        "level": level,
    }


def validate_admin_hierarchy(
    district_code: object = None,
    municipality_code: object = None,
    parish_code: object = None,
) -> dict:
    """
    Verifica consistência estrutural dos prefixos hierárquicos.

    Não confirma a existência oficial dos códigos.
    """
    district = normalize_admin_code(district_code)
    municipality = normalize_admin_code(municipality_code)
    parish = normalize_admin_code(parish_code)

    issues = []

    if district is not None:
        result = validate_admin_code_format(district, "district")
        if not result["valid_format"]:
            issues.append("district_format_invalid")

    if municipality is not None:
        result = validate_admin_code_format(municipality, "municipality")
        if not result["valid_format"]:
            issues.append("municipality_format_invalid")
        if district and len(municipality) == 4 and municipality[:2] != district:
            issues.append("municipality_does_not_match_district_prefix")

    if parish is not None:
        result = validate_admin_code_format(parish, "parish")
        if not result["valid_format"]:
            issues.append("parish_format_invalid")
        if municipality and len(parish) == 6 and parish[:4] != municipality:
            issues.append("parish_does_not_match_municipality_prefix")
        elif district and len(parish) == 6 and parish[:2] != district:
            issues.append("parish_does_not_match_district_prefix")

    return {
        "district_code": district,
        "municipality_code": municipality,
        "parish_code": parish,
        "hierarchy_consistent": not issues,
        "issues": issues,
        "status": "structurally_consistent" if not issues else "review",
    }


def validate_admin_code_reference(
    value: object,
    level: str,
    valid_codes: Iterable[str],
) -> dict:
    """
    Valida pertença a uma lista de códigos de referência fornecida.

    A lista deve provir de uma versão identificada da CAOP/CDA.
    """
    result = validate_admin_code_format(value, level)
    if not result["valid_format"]:
        result["reference_match"] = False
        result["status"] = result["status"]
        return result

    reference = {
        str(code).strip().upper()
        for code in valid_codes
        if code is not None and str(code).strip()
    }
    found = result["value"] in reference
    result["reference_match"] = found
    result["status"] = "reference_match" if found else "not_in_reference"
    return result


def normalize_postal_code(value: object) -> Optional[str]:
    """
    Normaliza a apresentação de um código postal português.

    Aceita NNNN-NNN e NNNNNNN. O hífen é introduzido apenas quando
    existem exatamente sete algarismos. Valores como -1 não são corrigidos.
    """
    text = _clean_identifier(value)
    if text is None:
        return None

    text = re.sub(r"\s+", "", text)
    match = POSTAL_FULL_PATTERN.fullmatch(text)
    if not match:
        return text

    return f"{match.group(1)}-{match.group(2)}"


def validate_postal_code_format(value: object) -> dict:
    """
    Valida apenas a estrutura numérica NNNN-NNN.

    Não confirma que o código postal está atribuído pelos CTT.
    """
    normalized = normalize_postal_code(value)
    if normalized is None:
        return {
            "value": None,
            "valid_format": False,
            "status": "missing",
        }

    valid = bool(re.fullmatch(r"\d{4}-\d{3}", normalized))
    return {
        "value": normalized,
        "valid_format": valid,
        "status": "valid_format" if valid else "invalid_format",
    }


def normalize_postal_component(value: object, component: str) -> Optional[str]:
    """
    Normaliza componentes separados já existentes no dataset:
    component='prefix4' ou component='suffix3'.

    Não combina nem infere um código postal completo.
    """
    if component not in {"prefix4", "suffix3"}:
        raise ValueError("component deve ser 'prefix4' ou 'suffix3'.")

    text = _clean_identifier(value)
    if text is None:
        return None

    pattern = POSTAL_PREFIX_PATTERN if component == "prefix4" else POSTAL_SUFFIX_PATTERN
    return text if pattern.fullmatch(text) else text
