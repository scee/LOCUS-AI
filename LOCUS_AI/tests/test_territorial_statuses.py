from pipeline.normalization import compare_territorial_code_name


REFERENCES = {
    "2025": {
        "030293": {
            "official_name": "União das freguesias de Barcelos, Vila Boa e Vila Frescainha",
            "simplified_name": "Barcelos Vila Boa Vila Frescainha",
            "municipality": "Barcelos",
        }
    }
}


def test_missing_territorial_name_is_separate_status():
    result = compare_territorial_code_name("030293", "", REFERENCES)
    assert result["status"] == "MISSING_TERRITORIAL_NAME"


def test_placeholder_code_is_detected_even_without_name():
    result = compare_territorial_code_name("03----", "", REFERENCES)
    assert result["status"] == "AGGREGATE_OR_PLACEHOLDER_CODE"


def test_aggregate_name_is_detected():
    result = compare_territorial_code_name("03----", "OUTROS BRAGA", REFERENCES)
    assert result["status"] == "AGGREGATE_OR_PLACEHOLDER_CODE"


def test_normalized_name_matches_reference():
    result = compare_territorial_code_name(
        "030293", "Barcelos, V. Boa, V. Frescainha", REFERENCES
    )
    assert result["status"] == "MATCH_NORMALIZED_NAME"


def test_real_name_mismatch_is_not_silently_corrected():
    result = compare_territorial_code_name("030293", "Nome divergente", REFERENCES)
    assert result["status"] == "CODE_FOUND_NAME_MISMATCH"


def test_unknown_code_is_not_in_reference():
    result = compare_territorial_code_name("999999", "Freguesia inventada", REFERENCES)
    assert result["status"] == "CODE_NOT_IN_REFERENCE"
