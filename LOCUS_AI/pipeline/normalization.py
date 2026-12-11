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


# ---------------------------------------------------------------------------
# Extended LOCUS AI validation: names and postal references
# ---------------------------------------------------------------------------
import unicodedata
from typing import Mapping

def normalize_territorial_name(value: object) -> Optional[str]:
    """
    Normalização conservadora para comparação de designações territoriais.
    Remove diacríticos/pontuação e prefixos administrativos iniciais.
    Expande apenas abreviaturas observadas nos datasets. Não corrige topónimos.
    """
    text = _clean_identifier(value)
    if text is None:
        return None
    text = text.casefold().strip()
    text = re.sub(r"^uf\s+", "", text)
    text = re.sub(r"\bn\.\s*s\.(?=\s|,|$)", "nossa senhora", text)
    text = re.sub(r"\bs\.(?=\s|,|$)", "sao", text)
    text = re.sub(r"\bv\.\s*boa\b", "vila boa", text)
    text = re.sub(r"\bv\.\s*frescainha\b", "vila frescainha", text)
    text = re.sub(r"\ba\.\s*joanes\b", "aldeia de joanes", text)
    text = re.sub(r"\ba\.\s*nova\b", "aldeia nova", text)
    text = re.sub(r"\bo\.\s*azemeis\b", "oliveira de azemeis", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("&", " e ")
    text = re.sub(r"[,.;:()\-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    prefixes = (
        r"^uniao das freguesias de ", r"^uniao das freguesias do ",
        r"^uniao das freguesias da ", r"^uniao das freguesias dos ",
        r"^uniao das freguesias das ", r"^uniao de freguesias de ",
        r"^uniao de freguesias do ", r"^uniao de freguesias da ",
        r"^uniao de freguesias dos ", r"^uniao de freguesias das ",
    )
    for prefix in prefixes:
        text = re.sub(prefix, "", text)
    return re.sub(r"\s+", " ", text).strip()


def compare_territorial_code_name(
    code: object,
    name: object,
    references: Mapping[str, Mapping[str, Mapping[str, str]]],
) -> dict:
    """
    Compara um código/designação com referências versionadas.
    `references` usa versão -> código -> official_name/simplified_name.
    """
    normalized_code = normalize_admin_code(code)
    normalized_name = normalize_territorial_name(name)

    # Categorias agregadas/placeholders não representam freguesias individuais.
    raw_name = _clean_identifier(name)
    placeholder_code = bool(
        normalized_code and re.fullmatch(r"\\d{2}[- ]{4}", normalized_code)
    )
    aggregate_name = bool(
        normalized_name and (
            normalized_name == "outros" or normalized_name.startswith("outros ")
        )
    )
    if placeholder_code or aggregate_name:
        return {
            "code": normalized_code,
            "name": raw_name,
            "normalized_name": normalized_name,
            "status": "AGGREGATE_OR_PLACEHOLDER_CODE",
            "matched_versions": [],
            "reference_name_candidates": [],
        }

    # Ausência de designação é uma condição própria, não uma divergência.
    if normalized_name is None:
        return {
            "code": normalized_code,
            "name": raw_name,
            "normalized_name": None,
            "status": "MISSING_TERRITORIAL_NAME",
            "matched_versions": [],
            "reference_name_candidates": [],
        }

    matched_versions, candidates = [], []
    for version, by_code in references.items():
        ref = by_code.get(normalized_code) if normalized_code else None
        if not ref:
            continue
        names = [ref.get("official_name"), ref.get("simplified_name")]
        names = [n for n in names if n]
        if any(normalize_territorial_name(n) == normalized_name for n in names):
            matched_versions.append(version)
        candidates.extend(names)
    if matched_versions:
        status = "MATCH_NORMALIZED_NAME"
    elif candidates:
        status = "CODE_FOUND_NAME_MISMATCH"
    else:
        status = "CODE_NOT_IN_REFERENCE"
    return {
        "code": normalized_code,
        "name": _clean_identifier(name),
        "normalized_name": normalized_name,
        "status": status,
        "matched_versions": matched_versions,
        "reference_name_candidates": list(dict.fromkeys(candidates)),
    }


def validate_postal_value(
    value: object,
    full_codes: Iterable[str],
    prefixes4: Iterable[str] = (),
) -> dict:
    """Distingue código completo NNNN-NNN de prefixo CP4 NNNN."""
    text = _clean_identifier(value)
    if text is None or text.casefold() in {"-1", "outros", "outro", "n/a", "na"}:
        return {"value": text, "status": "SPECIAL_OR_MISSING_VALUE", "reference_match": None}
    normalized = normalize_postal_code(text)
    full_set, prefix_set = set(full_codes), set(prefixes4)
    if POSTAL_PREFIX_PATTERN.fullmatch(normalized or ""):
        found = normalized in prefix_set
        return {
            "value": normalized,
            "status": "FOUR_DIGIT_PREFIX_MATCH" if found else "FOUR_DIGIT_PREFIX_NOT_IN_REFERENCE",
            "reference_match": found,
        }
    if re.fullmatch(r"\d{4}-\d{3}", normalized or ""):
        found = normalized in full_set
        return {
            "value": normalized,
            "status": "FULL_CODE_REFERENCE_MATCH" if found else "FULL_CODE_NOT_IN_REFERENCE",
            "reference_match": found,
        }
    return {"value": normalized, "status": "INVALID_FORMAT", "reference_match": False}


def load_postal_reference(path: str) -> tuple[set[str], set[str]]:
    """Carrega apenas num_cod_postal/ext_cod_postal, sem campos de cliente/morada."""
    import pandas as pd
    df = pd.read_csv(path, dtype=str, usecols=["num_cod_postal", "ext_cod_postal"])
    prefix = df["num_cod_postal"].fillna("").str.strip()
    suffix = df["ext_cod_postal"].fillna("").str.strip()
    valid = prefix.str.fullmatch(r"\d{4}") & suffix.str.fullmatch(r"\d{3}")
    full = set((prefix[valid] + "-" + suffix[valid]).tolist())
    prefixes = set(prefix[valid].tolist())
    return full, prefixes
