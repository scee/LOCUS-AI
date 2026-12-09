import pytest

from pipeline.normalization import (
    normalize_admin_code,
    validate_admin_code_format,
    validate_admin_hierarchy,
    validate_admin_code_reference,
    normalize_postal_code,
    validate_postal_code_format,
    normalize_postal_component,
)


def test_admin_code_preserves_leading_zeroes():
    assert normalize_admin_code("09") == "09"
    assert normalize_admin_code(" 0101 ") == "0101"


@pytest.mark.parametrize(
    "value,level,expected",
    [
        ("09", "district", True),
        ("0101", "municipality", True),
        ("010103", "parish", True),
        ("9", "district", False),
        ("101", "municipality", False),
        ("01010", "parish", False),
        ("01-01", "municipality", False),
    ],
)
def test_admin_code_format(value, level, expected):
    assert validate_admin_code_format(value, level)["valid_format"] is expected


def test_admin_hierarchy_consistent():
    result = validate_admin_hierarchy("01", "0101", "010103")
    assert result["hierarchy_consistent"] is True
    assert result["issues"] == []


def test_admin_hierarchy_inconsistent():
    result = validate_admin_hierarchy("01", "0201", "020103")
    assert result["hierarchy_consistent"] is False
    assert "municipality_does_not_match_district_prefix" in result["issues"]


def test_reference_validation():
    result = validate_admin_code_reference(
        "0101", "municipality", {"0101", "0102"}
    )
    assert result["reference_match"] is True

    missing = validate_admin_code_reference(
        "0199", "municipality", {"0101", "0102"}
    )
    assert missing["reference_match"] is False
    assert missing["status"] == "not_in_reference"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1234-567", "1234-567"),
        ("1234567", "1234-567"),
        (" 1234-567 ", "1234-567"),
        ("-1", "-1"),
        ("1234", "1234"),
        ("", None),
    ],
)
def test_postal_normalization(value, expected):
    assert normalize_postal_code(value) == expected


def test_postal_format():
    assert validate_postal_code_format("1234-567")["valid_format"] is True
    assert validate_postal_code_format("1234567")["valid_format"] is True
    assert validate_postal_code_format("-1")["valid_format"] is False
    assert validate_postal_code_format("1234")["valid_format"] is False


def test_postal_components_are_not_combined():
    assert normalize_postal_component("1234", "prefix4") == "1234"
    assert normalize_postal_component("567", "suffix3") == "567"
    assert normalize_postal_component("12", "prefix4") == "12"
