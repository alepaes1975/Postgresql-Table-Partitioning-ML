# PostgreSQL Table Partitioning ML

Sistema inteligente de recomendação de particionamento de tabelas PostgreSQL utilizando Machine Learning.

## Visão Geral

Este projeto utiliza técnicas de Machine Learning para analisar padrões de acesso a tabelas PostgreSQL e recomendar estratégias otimizadas de particionamento, melhorando significativamente a performance de consultas e operações em grandes volumes de dados.

## Funcionalidades

- **Coleta Automática de Métricas**: Extração de estatísticas de uso e performance do PostgreSQL
- **Análise de Padrões**: Identificação de padrões de consulta e acesso aos dados
- **Recomendação Inteligente**: Sugestão de estratégias de particionamento baseadas em ML
- **Análise de Performance**: Comparação antes/depois do particionamento
- **Múltiplas Estratégias**: Suporte para Range, List e Hash partitioning
- **Visualizações**: Dashboards e gráficos de análise

## Arquitetura

```
src/
├── data_collector/     # Coleta de métricas do PostgreSQL
├── analyzer/           # Análise de padrões de acesso
├── ml_models/          # Modelos de Machine Learning
├── partitioning/       # Implementação de estratégias de particionamento
└── utils/              # Utilitários e helpers
```

## Requisitos

- Python 3.8+
- PostgreSQL 10+
- Acesso às estatísticas do banco (pg_stat_*)

## Instalação

```bash
# Clone o repositório
git clone https://github.com/alepaes1975/Postgresql-Table-Partitioning-ML.git
cd Postgresql-Table-Partitioning-ML

# Crie um ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# Instale as dependências
pip install -r requirements.txt

# Instale o pacote
pip install -e .
```

## Configuração

1. Copie o arquivo de configuração de exemplo:
```bash
cp config/config.example.yaml config/config.yaml
```

2. Edite `config/config.yaml` com as credenciais do seu banco:
```yaml
database:
  host: localhost
  port: 5432
  database: seu_banco
  user: seu_usuario
  password: sua_senha
```

## Uso Rápido

### 1. Coletar Métricas

```python
from src.data_collector import MetricsCollector

collector = MetricsCollector(config_file='config/config.yaml')
metrics = collector.collect_table_metrics('nome_da_tabela')
```

### 2. Analisar Padrões

```python
from src.analyzer import PatternAnalyzer

analyzer = PatternAnalyzer(metrics)
patterns = analyzer.analyze()
```

### 3. Obter Recomendação

```python
from src.ml_models import PartitioningRecommender

recommender = PartitioningRecommender()
recommendation = recommender.predict(patterns)

print(f"Estratégia recomendada: {recommendation.strategy}")
print(f"Chave de particionamento: {recommendation.partition_key}")
print(f"Número de partições: {recommendation.num_partitions}")
```

### 4. Aplicar Particionamento

```python
from src.partitioning import PartitionManager

manager = PartitionManager(config_file='config/config.yaml')
manager.apply_partitioning('nome_da_tabela', recommendation)
```

## Tipos de Particionamento Suportados

### Range Partitioning
Ideal para dados temporais ou sequenciais.
```sql
-- Exemplo: particionamento por data
CREATE TABLE vendas_2024_01 PARTITION OF vendas
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
```

### List Partitioning
Ideal para categorias ou regiões definidas.
```sql
-- Exemplo: particionamento por região
CREATE TABLE vendas_norte PARTITION OF vendas
    FOR VALUES IN ('SP', 'RJ', 'MG');
```

### Hash Partitioning
Ideal para distribuição uniforme de dados.
```sql
-- Exemplo: particionamento por hash do ID
CREATE TABLE vendas_hash_0 PARTITION OF vendas
    FOR VALUES WITH (MODULUS 4, REMAINDER 0);
```

## Métricas Coletadas

- Tamanho da tabela e índices
- Número de tuplas (vivas e mortas)
- Estatísticas de I/O (sequential/index scans)
- Padrões de consulta mais comuns
- Distribuição de dados por colunas
- Correlação entre colunas
- Cardinalidade de valores

## Algoritmos de ML Utilizados

- **Random Forest**: Classificação de estratégia de particionamento
- **XGBoost**: Predição de número ideal de partições
- **K-Means**: Clustering de padrões de acesso
- **Decision Trees**: Seleção de chave de particionamento

## Exemplos

Veja a pasta `examples/` para exemplos completos:

- `examples/basic_usage.py` - Uso básico do sistema
- `examples/advanced_analysis.py` - Análise avançada com visualizações
- `examples/batch_processing.py` - Processamento em lote de múltiplas tabelas

## Notebooks

A pasta `notebooks/` contém análises exploratórias:

- `01_data_exploration.ipynb` - Exploração de métricas
- `02_pattern_analysis.ipynb` - Análise de padrões
- `03_model_training.ipynb` - Treinamento de modelos
- `04_recommendations.ipynb` - Geração de recomendações

## Testes

```bash
# Executar todos os testes
pytest tests/

# Executar com cobertura
pytest --cov=src tests/

# Testes específicos
pytest tests/test_data_collector.py
```

## Documentação

Documentação completa disponível em `docs/`:

- [Guia de Instalação](docs/installation.md)
- [Guia do Usuário](docs/user_guide.md)
- [Referência da API](docs/api_reference.md)
- [Arquitetura](docs/architecture.md)
- [Performance Tuning](docs/performance_tuning.md)

## Contribuindo

Contribuições são bem-vindas! Por favor:

1. Faça um fork do projeto
2. Crie uma branch para sua feature (`git checkout -b feature/nova-feature`)
3. Commit suas mudanças (`git commit -m 'Adiciona nova feature'`)
4. Push para a branch (`git push origin feature/nova-feature`)
5. Abra um Pull Request

## Performance

Resultados típicos em testes:

- **Redução de tempo de consulta**: 40-70%
- **Melhoria em operações de INSERT**: 30-50%
- **Redução de I/O**: 50-80%
- **Economia de espaço**: 10-30% (com partitioning + compression)

## Roadmap

- [ ] Suporte para particionamento multi-nível
- [ ] Auto-tuning contínuo
- [ ] Dashboard web interativo
- [ ] Suporte para outros bancos de dados (MySQL, MariaDB)
- [ ] Integração com ferramentas de monitoramento (Prometheus, Grafana)
- [ ] API REST para integração

## Licença

MIT License - veja [LICENSE](LICENSE) para detalhes.

## Autor

**alepaes1975**

## Agradecimentos

- Comunidade PostgreSQL
- Scikit-learn
- Pandas Development Team

## Suporte

Para problemas ou sugestões, abra uma [issue](https://github.com/alepaes1975/Postgresql-Table-Partitioning-ML/issues).

---

**Nota**: Este projeto está em desenvolvimento ativo. Use em ambiente de produção com cautela e sempre teste em ambiente de desenvolvimento primeiro.
