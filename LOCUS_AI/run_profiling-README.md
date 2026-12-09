# LOCUS AI — Profiling Fase 2

## Conteúdo
- `pipeline/characterization.py`: profiling CSV por blocos (chunks).
- `run_profiling.py`: executa o profiling de todos os CSV em `data/raw/eredes/`.

## Instalação
```powershell
pip install pandas
```

## Estrutura esperada
```text
LOCUS_AI/
├── pipeline/
│   ├── __init__.py
│   └── characterization.py
├── data/
│   └── raw/
│       └── eredes/
│           ├── ficheiro1.csv
│           └── ...
└── run_profiling.py
```

## Execução
Executar a partir da raiz do projeto:
```powershell
python run_profiling.py
```

## Saídas
São criados em `reports/profiling/`:
- `profiling_datasets.csv`: resumo por ficheiro.
- `profiling_colunas.csv`: perfil por variável.
- `profiling_alertas.csv`: situações que merecem investigação.
- `profiling_completo.json`: versão consolidada.
- `profiling_erros.json`: apenas se algum ficheiro falhar.

## Limitações deliberadas da versão inicial
- A leitura é feita em blocos; o ficheiro completo não é carregado na memória.
- A cardinalidade é exata até 50 000 valores distintos por coluna; acima disso é indicada como `>=50000`.
- A deteção de duplicados globais foi deixada de fora para evitar manter milhões de hashes em memória.
- A deteção de datas, unidades, códigos territoriais e outliers semânticos será acrescentada após conhecer os perfis reais.
- Os alertas são sinais para revisão, não decisões automáticas de limpeza.
- O delimitador está configurado como `;`, conforme a estrutura dos CSV E-REDES disponibilizados.
