"""
Análise em lote de múltiplas tabelas

Este script analisa todas as tabelas de um schema e gera
relatório com recomendações de particionamento.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_collector import MetricsCollector
from src.analyzer import PatternAnalyzer
from src.ml_models import PartitioningRecommender
from src.utils import ConfigLoader, setup_logger
from loguru import logger
import pandas as pd
from datetime import datetime


def analyze_all_tables(schema: str = 'public'):
    """Analisa todas as tabelas de um schema."""

    setup_logger(log_level="INFO")
    config = ConfigLoader.load_config('config/config.yaml')
    db_config = config['database']

    logger.info(f"Iniciando análise em lote do schema: {schema}")

    # Coleta lista de tabelas
    collector = MetricsCollector(db_config)
    collector.connect()

    tables = collector.get_all_tables(schema)
    logger.info(f"Encontradas {len(tables)} tabelas para analisar")

    results = []
    recommender = PartitioningRecommender()

    for i, table in enumerate(tables, 1):
        logger.info(f"\n[{i}/{len(tables)}] Analisando: {table}")

        try:
            # Coleta métricas
            metrics = collector.collect_table_metrics(table, schema)

            # Analisa padrões
            analyzer = PatternAnalyzer(metrics)
            analysis = analyzer.analyze()

            # Gera recomendação
            recommendation = recommender.recommend(analysis)

            # Armazena resultado
            table_info = analysis['table_info']
            rec_score = analysis['recommendation_score']

            results.append({
                'table_name': table,
                'size_gb': table_info['total_size_bytes'] / (1024**3),
                'live_tuples': table_info['live_tuples'],
                'recommendation': rec_score['recommendation'],
                'score': rec_score['score'],
                'strategy': recommendation.strategy,
                'partition_key': recommendation.partition_key,
                'num_partitions': recommendation.num_partitions,
                'estimated_improvement': recommendation.estimated_improvement,
            })

        except Exception as e:
            logger.error(f"Erro ao analisar {table}: {e}")
            continue

    collector.disconnect()

    # Gera relatório
    generate_report(results)

    return results


def generate_report(results: list):
    """Gera relatório consolidado."""

    df = pd.DataFrame(results)

    if df.empty:
        logger.warning("Nenhum resultado para gerar relatório")
        return

    # Ordena por score
    df = df.sort_values('score', ascending=False)

    # Salva CSV
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_file = f"partition_analysis_report_{timestamp}.csv"
    df.to_csv(csv_file, index=False)

    logger.info(f"\nRelatório salvo em: {csv_file}")

    # Exibe resumo
    print("\n" + "=" * 80)
    print("RESUMO DA ANÁLISE EM LOTE")
    print("=" * 80)
    print(f"\nTotal de tabelas analisadas: {len(df)}")

    # Estatísticas por recomendação
    print("\nDistribuição de recomendações:")
    print(df['recommendation'].value_counts())

    # Top 10 tabelas mais recomendadas
    print("\n" + "-" * 80)
    print("TOP 10 TABELAS MAIS RECOMENDADAS PARA PARTICIONAMENTO")
    print("-" * 80)

    top_10 = df.head(10)

    print(f"\n{'Tabela':<30} {'Tamanho (GB)':<15} {'Score':<10} {'Estratégia':<12} {'Melhoria':<10}")
    print("-" * 80)

    for _, row in top_10.iterrows():
        print(f"{row['table_name']:<30} {row['size_gb']:>10.2f} GB   {row['score']:>5}/100   "
              f"{row['strategy']:<12} {row['estimated_improvement']:>6.1f}%")

    # Estatísticas por estratégia
    print("\n" + "-" * 80)
    print("DISTRIBUIÇÃO POR ESTRATÉGIA")
    print("-" * 80)
    strategy_counts = df['strategy'].value_counts()
    for strategy, count in strategy_counts.items():
        print(f"{strategy.upper():<10}: {count} tabelas")

    # Economia total estimada
    total_improvement = df['estimated_improvement'].mean()
    print(f"\nMelhoria média estimada: {total_improvement:.1f}%")


if __name__ == "__main__":
    try:
        schema = sys.argv[1] if len(sys.argv) > 1 else 'public'
        analyze_all_tables(schema)
    except Exception as e:
        logger.error(f"Erro: {e}")
        raise
