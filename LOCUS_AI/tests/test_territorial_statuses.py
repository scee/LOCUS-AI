from pipeline.normalization import compare_territorial_code_name

REFS = {"2025": {"030293": {
    "official_name": "União das freguesias de Barcelos, Vila Boa e Vila Frescainha",
    "simplified_name": "Barcelos, Vila Boa e Vila Frescainha",
}}}

def test_missing_name_is_not_mismatch():
    result = compare_territorial_code_name("030293", "", REFS)
    assert result["status"] == "MISSING_TERRITORIAL_NAME"

def test_aggregate_placeholder_is_separate():
    result = compare_territorial_code_name("03----", "OUTROS BRAGA", REFS)
    assert result["status"] == "AGGREGATE_OR_PLACEHOLDER_CODE"

def test_real_name_difference_remains_for_review():
    result = compare_territorial_code_name("030293", "Barcelos, V. Boa, V. Frescainha", REFS)
    assert result["status"] == "CODE_FOUND_NAME_MISMATCH"
