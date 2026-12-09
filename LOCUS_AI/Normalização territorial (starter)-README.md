# LOCUS AI — Normalização territorial (starter)

## Conteúdo
- `pipeline/normalization.py`: funções independentes para códigos administrativos e postais.
- `tests/test_normalization.py`: testes automatizados com pytest.

## Limites importantes
1. O módulo valida estrutura, preservação de zeros à esquerda e consistência hierárquica.
2. A validação de pertença oficial exige listas de códigos provenientes de uma versão identificada da CAOP/CDA.
3. A validação de formato postal não confirma atribuição/validade do código na base dos CTT.
4. Não altera datasets em lote nem sobrescreve `data/raw/`.

## Referências normativas usadas
- Deliberação n.º 660/2025, de 21 de maio — Código da Divisão Administrativa/Revisão 2025.
- DGT — CAOP2025.
- CTT — estrutura da parte numérica do código postal português (NNNN-NNN).

## Executar testes
Na raiz do projeto:

```bash
python -m pytest tests/test_normalization.py -q
```

## Próximo requisito
Obter e colocar a referência oficial CAOP2025 (GeoPackage ou tabela exportada com códigos e designações)
em `data/reference/`. Depois, criar carregamento da referência e validar os códigos observados nos datasets.
Para validar atribuição postal, é necessária uma base CTT licenciada ou consulta oficial por morada.
