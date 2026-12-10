# LOCUS AI — validação territorial e postal

## Conteúdo
- `pipeline/normalization.py`: normalização conservadora de códigos, nomes territoriais e códigos postais.
- `pipeline/territorial_validation.py`: carregamento das referências CAOP e comparação código/designação.
- `tests/test_normalization.py`: testes automatizados.
- `data/reference/caop/referencias/`: tabelas CSV de freguesias CAOP 2012.1, 2013 e 2025.
- `data/reference/codigos_postais/codigos_postais.csv`: referência postal pública recebida no projeto.

## Integração
Copiar os ficheiros `pipeline/` e `tests/` para a raiz do projeto LOCUS_AI, preservando módulos existentes.
Colocar os CSV CAOP em `data/reference/caop/referencias/` e o CSV postal em `data/reference/codigos_postais/`.

Exemplo:
```python
from pipeline.territorial_validation import load_caop_references, validate_territorial_row

refs = load_caop_references("data/reference/caop/referencias")
result = validate_territorial_row("110411", "Cadaval e Pêro Moniz", refs)
print(result)
```

Para códigos postais:
```python
from pipeline.normalization import load_postal_reference, validate_postal_value

full_codes, prefixes4 = load_postal_reference(
    "data/reference/codigos_postais/codigos_postais.csv"
)
print(validate_postal_value("1750-382", full_codes, prefixes4))
print(validate_postal_value("1750", full_codes, prefixes4))
```

Executar testes na raiz do projeto:
```bash
python -m pytest tests/test_normalization.py -q
```

## Regras
- Nunca converter códigos administrativos ou postais para inteiros.
- Não completar zeros ou sufixos em falta.
- Não substituir nomes automaticamente.
- `CODE_FOUND_NAME_MISMATCH` exige revisão; não significa necessariamente erro.
- Código postal completo `NNNN-NNN` e prefixo `NNNN` são classes distintas.
- Ausência na referência postal pública não prova invalidade atual.
- A referência postal incluída no pacote foi minimizada para conter apenas pares únicos `num_cod_postal`/`ext_cod_postal`; não inclui nomes de clientes, portas ou moradas.

## Limitações
- A referência postal pública é histórica e não substitui uma base CTT atualizada/licenciada.
- A normalização de nomes é deliberadamente conservadora.
- A pertença a CAOP é sempre relativa à versão carregada.
