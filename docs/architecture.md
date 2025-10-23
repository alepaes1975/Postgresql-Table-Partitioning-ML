# Arquitetura do Sistema

## Visão Geral

O PostgreSQL Partitioning ML é composto por quatro módulos principais que trabalham em conjunto para analisar tabelas e recomendar estratégias de particionamento.

## Componentes

### 1. Data Collector (`src/data_collector/`)

Responsável pela coleta de métricas e estatísticas do PostgreSQL.

**Principais classes:**

- `MetricsCollector`: Coleta métricas de tabelas
  - Tamanho (tabela, índices)
  - Tuplas (vivas, mortas)
  - I/O (seq scans, index scans)
  - Estatísticas de colunas

- `QueryAnalyzer`: Analisa padrões de queries
  - Cláusulas WHERE mais comuns
  - Filtros de data
  - Padrões de JOIN
  - Colunas mais usadas

**Fontes de dados:**
- `pg_class` - Informações de tabelas
- `pg_stat_user_tables` - Estatísticas de uso
- `pg_stats` - Estatísticas de colunas
- `pg_stat_statements` - Queries executadas (opcional)

### 2. Analyzer (`src/analyzer/`)

Analisa os dados coletados para identificar padrões e oportunidades.

**Principais classes:**

- `PatternAnalyzer`: Analisa padrões de acesso
  - Identifica padrões de leitura/escrita
  - Analisa distribuição de dados
  - Calcula score de recomendação
  - Identifica colunas candidatas

- `PerformanceAnalyzer`: Analisa impacto de performance
  - Benchmark de queries
  - Comparação antes/depois
  - Análise de query plans

**Heurísticas principais:**

1. **Identificação de candidatos:**
   - Colunas temporais (+40 pontos)
   - Alta correlação (+30 pontos)
   - Boa cardinalidade (+20 pontos)
   - Poucos nulos (+10 pontos)

2. **Score de recomendação:**
   - Tabela muito grande (>100GB): +40
   - Muitos sequential scans: +20
   - Read-heavy: +15
   - Alto bloat: +10

### 3. ML Models (`src/ml_models/`)

Modelos de Machine Learning para recomendação inteligente.

**Principais classes:**

- `PartitioningRecommender`: Sistema de recomendação
  - Análise heurística (padrão)
  - Predição via ML (quando treinado)
  - Cálculo de confidence
  - Estimativa de melhoria

- `FeatureEngineer`: Engenharia de features
  - Features de tamanho
  - Features de acesso
  - Features de distribuição
  - Features de performance

**Estratégias suportadas:**

1. **RANGE**: Para dados temporais ou sequenciais
2. **LIST**: Para categorias e valores discretos
3. **HASH**: Para distribuição uniforme

**Algoritmo de seleção:**

```
SE coluna_temporal ENTÃO
    estratégia = RANGE
SENÃO SE cardinalidade < 20 ENTÃO
    estratégia = LIST
SENÃO SE cardinalidade > 1000 ENTÃO
    estratégia = HASH
SENÃO
    estratégia = RANGE (default)
```

### 4. Partitioning (`src/partitioning/`)

Gerencia a criação e manutenção de partições.

**Principais classes:**

- `PartitionManager`: Gerenciador principal
  - Aplica particionamento
  - Gera scripts de migração
  - Lista partições existentes

- `RangeStrategy`: Particionamento por range
- `ListStrategy`: Particionamento por list
- `HashStrategy`: Particionamento por hash

**Fluxo de migração:**

1. Renomeia tabela original para `_old`
2. Cria nova tabela particionada
3. Cria partições individuais
4. Migra dados da tabela antiga
5. Valida migração
6. (Manual) Drop da tabela antiga

## Fluxo de Dados

```
┌─────────────────┐
│   PostgreSQL    │
└────────┬────────┘
         │
         │ Coleta métricas
         ▼
┌─────────────────┐
│ MetricsCollector│
└────────┬────────┘
         │
         │ Métricas brutas
         ▼
┌─────────────────┐
│ PatternAnalyzer │
└────────┬────────┘
         │
         │ Análise de padrões
         ▼
┌─────────────────┐
│   Recommender   │
└────────┬────────┘
         │
         │ Recomendação
         ▼
┌─────────────────┐
│ PartitionManager│
└────────┬────────┘
         │
         │ Script SQL
         ▼
┌─────────────────┐
│   PostgreSQL    │
└─────────────────┘
```

## Extensibilidade

### Adicionar nova estratégia

1. Criar classe que herda de `PartitionStrategy`
2. Implementar `generate_partition_sql()`
3. Registrar em `PartitionManager.strategies`

### Adicionar nova feature

1. Adicionar extração em `FeatureEngineer`
2. Atualizar `_extract_features()` no Recommender
3. Re-treinar modelo ML (se usado)

### Customizar heurísticas

Editar `PatternAnalyzer._identify_partition_candidates()` ou
`PartitioningRecommender._determine_strategy()`.

## Dependências Externas

- **psycopg2**: Conexão PostgreSQL
- **pandas**: Manipulação de dados
- **scikit-learn**: Modelos ML
- **xgboost/lightgbm**: Modelos avançados
- **loguru**: Logging

## Performance

**Coleta de métricas:**
- Tempo: 0.5-2 segundos por tabela
- Overhead: Mínimo (apenas queries de catálogo)

**Análise:**
- Tempo: < 1 segundo
- Memória: Proporcional ao número de colunas

**Geração de script:**
- Instantânea (não acessa banco)

## Segurança

- **Credenciais**: Armazenadas em config.yaml (não commitado)
- **SQL Injection**: Uso de prepared statements
- **Permissões**: Apenas leitura necessária para análise
- **Execução**: Scripts gerados para revisão manual

## Limitações Atuais

1. Modelo ML não treinado por padrão (usa heurísticas)
2. Suporte apenas para PostgreSQL
3. Não detecta automaticamente valores para LIST partitioning
4. Migração requer downtime
5. Não gerencia partições automaticamente após criação
