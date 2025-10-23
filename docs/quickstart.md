# Guia de Início Rápido

Este guia mostra como começar a usar o PostgreSQL Partitioning ML em minutos.

## Pré-requisitos

- Python 3.8 ou superior
- PostgreSQL 10 ou superior
- Acesso de leitura às tabelas de estatísticas do PostgreSQL

## Instalação

### 1. Clone o repositório

```bash
git clone https://github.com/alepaes1975/Postgresql-Table-Partitioning-ML.git
cd Postgresql-Table-Partitioning-ML
```

### 2. Crie um ambiente virtual

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
pip install -e .
```

## Configuração

### 1. Copie o arquivo de configuração

```bash
cp config/config.example.yaml config/config.yaml
```

### 2. Edite a configuração

Abra `config/config.yaml` e configure suas credenciais do PostgreSQL:

```yaml
database:
  host: localhost
  port: 5432
  database: seu_banco
  user: seu_usuario
  password: sua_senha
```

## Primeiro Uso

### Via CLI

Analise uma tabela usando a interface de linha de comando:

```bash
pg-partition-ml analyze nome_da_tabela
```

Gere um script SQL de particionamento:

```bash
pg-partition-ml generate nome_da_tabela --output migration.sql
```

### Via Python

```python
from src.data_collector import MetricsCollector
from src.analyzer import PatternAnalyzer
from src.ml_models import PartitioningRecommender

# Configuração
config = {
    'host': 'localhost',
    'port': 5432,
    'database': 'seu_banco',
    'user': 'seu_usuario',
    'password': 'sua_senha'
}

# Coleta métricas
collector = MetricsCollector(config)
collector.connect()
metrics = collector.collect_table_metrics('sua_tabela')
collector.disconnect()

# Analisa padrões
analyzer = PatternAnalyzer(metrics)
analysis = analyzer.analyze()

# Gera recomendação
recommender = PartitioningRecommender()
recommendation = recommender.recommend(analysis)

print(f"Estratégia: {recommendation.strategy}")
print(f"Chave: {recommendation.partition_key}")
print(f"Partições: {recommendation.num_partitions}")
```

## Próximos Passos

- Leia o [Guia do Usuário](user_guide.md) para funcionalidades avançadas
- Veja os [Exemplos](../examples/) para casos de uso completos
- Consulte a [Referência da API](api_reference.md) para detalhes técnicos

## Solução de Problemas

### Erro de conexão ao banco

Verifique se:
- O PostgreSQL está rodando
- As credenciais estão corretas
- O usuário tem permissão para acessar `pg_stat_*` views

### pg_stat_statements não encontrado

Execute no PostgreSQL:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

E adicione ao `postgresql.conf`:

```
shared_preload_libraries = 'pg_stat_statements'
```

Depois reinicie o PostgreSQL.
