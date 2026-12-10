import pandas as pd
from pipeline.territorial_validation import load_caop_references, validate_territorial_row
from pipeline.normalization import load_postal_reference

def test_load_caop_references(tmp_path):
    pd.DataFrame([{
        "code":"110411","official_name":"União das freguesias do Cadaval e Pêro Moniz",
        "simplified_name":"Cadaval e Pêro Moniz","municipality":"Cadaval","version":"2025"
    }]).to_csv(tmp_path/"caop_freguesias_2025.csv",index=False)
    refs=load_caop_references(tmp_path)
    result=validate_territorial_row("110411","Cadaval e Pêro Moniz",refs)
    assert result["status"]=="MATCH_NORMALIZED_NAME"
    assert result["matched_versions"]==["2025"]

def test_load_postal_reference_uses_only_code_fields(tmp_path):
    source=tmp_path/"postal.csv"
    pd.DataFrame([
        {"num_cod_postal":"1750","ext_cod_postal":"382","cliente":"PRIVATE NAME"},
        {"num_cod_postal":"1750","ext_cod_postal":"491","cliente":"OTHER PRIVATE NAME"},
        {"num_cod_postal":"1750","ext_cod_postal":"" ,"cliente":"IGNORED"},
    ]).to_csv(source,index=False)
    full,prefixes=load_postal_reference(source)
    assert full=={"1750-382","1750-491"}
    assert prefixes=={"1750"}
