# LOCUS AI — Integração e previsão inicial de consumo

## Conteúdo

- `pipeline/integration.py`: integra o dataset de consumo observado com variáveis auxiliares mensais.
- `pipeline/machine_learning.py`: compara baseline sazonal (lag 12) com regressão linear.
- `pipeline/normalization.py`: versão atualizada da normalização territorial, incluindo a correção do padrão de códigos placeholder.
- `tests/`: testes unitários dos módulos e dos novos estados territoriais.
- `requirements.txt`: dependências mínimas para estes módulos.

## Datasets usados

Base da integração e variável-alvo:
- `3-consumos-faturados-por-municipio-ultimos-10-anos.csv`
  - Data: 2020-11 a 2026-08 no ficheiro analisado.
  - 315 554 registos.
  - Chave: mês × código de freguesia × nível de tensão.
  - Alvo: `Energia Ativa` (kWh).

Variáveis auxiliares agregadas por mês e código de freguesia:
- `8-total-upac-mensal.csv`: instalações UPAC e potência instalada.
- `20-caracterizacao-pes-contrato-ativo.csv`: soma de `cpes`.
- `clientes-por-escalao-de-potencia.csv`: contratos agregados por escalão.
- `potencia-contratada-contratos-ativos-municipio.csv`: potência contratada e contratos.

Decisões de integração:
- As tabelas auxiliares são agregadas antes do merge para evitar joins muitos-para-muitos.
- O merge é left join sobre a base de consumo.
- Ausência de registo auxiliar fica como `NaN`; não é convertida em zero.
- `consumos-faturados-por-periodo-tarifario.csv` fica fora das features iniciais por conter desagregações do próprio consumo, com risco de leakage.
- `postos_carregamento_ves.csv` é trimestral e é preparado separadamente por `build_quarterly_ev_features`.
- `cadastro_iluminacao_publica.csv` tem apenas cobertura de 2026 no ficheiro analisado; não entra ainda como série histórica mensal.

## Utilização

A partir da raiz `LOCUS_AI/`:

```python
from pipeline.integration import build_integrated_dataset

df = build_integrated_dataset(
    data_dir="data/raw/eredes",
    output_path="data/processed/consumo_integrado.csv",
)
```

A função procura os quatro datasets auxiliares na mesma pasta `data/raw/eredes/`.
Se algum estiver ausente, mantém as colunas correspondentes como valores em falta.
Por omissão, apresenta no terminal o avanço por dataset, número de chaves agregadas
e dimensão da tabela após cada integração (`verbose=True`). Pode ser silenciado
com `verbose=False`.

Treino e avaliação:

```python
from pipeline.machine_learning import run_consumption_forecast

result = run_consumption_forecast(
    data="data/processed/consumo_integrado.csv",
    test_months=12,
    output_dir="reports/machine_learning/consumo",
)

print(result["metrics"])
```

A validação é temporal: os últimos 12 meses são teste; os meses anteriores são treino.
As variáveis auxiliares são desfasadas um mês para não usar informação do próprio mês
que se pretende prever. O treino também apresenta no terminal as dimensões das séries,
a divisão temporal e o início da avaliação (`verbose=True`). A previsão da E-REDES
(`previsao-de-consumo.csv`) não é usada como variável-alvo nem como preditor.

## Resultado experimental inicial (ficheiros fornecidos)

Execução com os dados completos incluídos no ZIP:
- Integração: 315 554 linhas × 13 colunas.
- Treino: 205 385 observações elegíveis.
- Teste: 53 336 observações, de 2025-09 a 2026-08.

| Modelo | MAE (kWh) | RMSE (kWh) |
|---|---:|---:|
| Baseline sazonal (lag 12) | 89 899,76 | 658 221,81 |
| Regressão linear | 103 322,68 | 621 064,93 |

A regressão linear tem RMSE inferior, mas MAE superior ao baseline sazonal.
Logo, **não demonstrou superioridade global**. A diferença sugere que a regressão
reduz alguns erros extremos, mas comete erros absolutos maiores em termos médios.
Este resultado é preliminar e deve ser analisado por nível de tensão, território e
mês antes de selecionar um modelo.

## Testes

Na estrutura deste pacote:

```bash
python -m pytest tests -q
```

Resultado nesta versão: 10 testes aprovados.

## Dependências

Este `requirements.txt` contém apenas as dependências destes módulos. Se o projeto já
tiver outras dependências, combinar as linhas em vez de substituir um ficheiro mais
completo.
