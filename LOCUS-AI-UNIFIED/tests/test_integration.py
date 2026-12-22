import pandas as pd
from pipeline.integration import build_integrated_dataset, build_quarterly_ev_features


def test_build_integrated_dataset_aggregates_before_merge(tmp_path):
    base = pd.DataFrame({
        "Data": ["2024-01", "2024-01"],
        "Distrito": ["A", "A"], "Concelho": ["B", "B"],
        "Freguesia": ["C", "C"], "Nível de Tensão": ["BT", "MT"],
        "Energia Ativa": ["100", "200"],
        "Código Freguesia": ["010101", "010101"],
    })
    base.to_csv(tmp_path / "3-consumos-faturados-por-municipio-ultimos-10-anos.csv",
                sep=";", index=False, encoding="utf-8-sig")
    upac = pd.DataFrame({
        "Data": ["2024-01", "2024-01"], "Código Freguesia": ["010101", "010101"],
        "Número de Instalações": ["2", "3"],
        "Potência Total Instalada UPAC (kW)": ["10", "20"],
    })
    upac.to_csv(tmp_path / "8-total-upac-mensal.csv", sep=";", index=False, encoding="utf-8-sig")
    out = build_integrated_dataset(
        tmp_path, feature_files={
            "upac": "8-total-upac-mensal.csv",
            "pes": "missing.csv", "clients": "missing2.csv",
            "contracted_power": "missing3.csv",
        }
    )
    assert len(out) == 2
    assert out["upac_installations"].tolist() == [5, 5]
    assert out["upac_capacity_kw"].tolist() == [30, 30]
    assert out["active_cpes"].isna().all()


def test_quarterly_ev_features_are_aggregated(tmp_path):
    path = tmp_path / "ev.csv"
    pd.DataFrame({
        "Trimestre": ["2025T1", "2025T1"], "CodDistritoConcelhoFreguesia": ["010101", "010101"],
        "Potência Máxima Admissível (kW)": ["10", "20"],
        "Pontos de ligação para instalações de PCVE": ["1", "2"],
    }).to_csv(path, sep=";", index=False, encoding="utf-8-sig")
    result = build_quarterly_ev_features(path)
    assert result.loc[0, "ev_max_admissible_power_kw"] == 30
    assert result.loc[0, "ev_connection_points"] == 3
