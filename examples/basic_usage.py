"""
Exemplo básico de uso do PostgreSQL Partitioning ML

Este script demonstra o fluxo completo de:
1. Coleta de métricas
2. Análise de padrões
3. Recomendação de particionamento
4. Geração de script SQL
"""

import sys
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_collector import MetricsCollector
from src.analyzer import PatternAnalyzer
from src.ml_models import PartitioningRecommender
from src.partitioning import PartitionManager
from src.utils import ConfigLoader, setup_logger
from loguru import logger


def main():
    # 1. Configuração
    setup_logger(log_level="INFO")

    config = ConfigLoader.load_config('config/config.yaml')
    db_config = config['database']

    # Nome da tabela a analisar
    TABLE_NAME = "sua_tabela"
    SCHEMA = "public"

    logger.info(f"Analisando tabela: {SCHEMA}.{TABLE_NAME}")

    # 2. Coleta de Métricas
    logger.info("=" * 60)
    logger.info("ETAPA 1: Coletando métricas da tabela")
    logger.info("=" * 60)

    collector = MetricsCollector(db_config)
    collector.connect()

    metrics = collector.collect_table_metrics(TABLE_NAME, SCHEMA)

    logger.info(f"Tamanho total: {metrics['size_metrics'].get('total_size', 'N/A')}")
    logger.info(f"Tuplas vivas: {metrics['tuple_metrics'].get('live_tuples', 'N/A')}")
    logger.info(f"Sequential scans: {metrics['io_metrics'].get('seq_scan', 'N/A')}")

    collector.disconnect()

    # 3. Análise de Padrões
    logger.info("\n" + "=" * 60)
    logger.info("ETAPA 2: Analisando padrões de acesso")
    logger.info("=" * 60)

    analyzer = PatternAnalyzer(metrics)
    analysis = analyzer.analyze()

    # Exibe resumo
    print(analyzer.get_summary())

    # 4. Recomendação de Particionamento
    logger.info("\n" + "=" * 60)
    logger.info("ETAPA 3: Gerando recomendação de particionamento")
    logger.info("=" * 60)

    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(analysis)

    logger.info(f"Estratégia recomendada: {recommendation.strategy.upper()}")
    logger.info(f"Chave de particionamento: {recommendation.partition_key}")
    logger.info(f"Número de partições: {recommendation.num_partitions}")
    logger.info(f"Confiança: {recommendation.confidence * 100:.1f}%")
    logger.info(f"Melhoria estimada: {recommendation.estimated_improvement:.1f}%")

    logger.info("\nRazões da recomendação:")
    for reason in recommendation.reasoning:
        logger.info(f"  • {reason}")

    # 5. Gera Script de Migração
    logger.info("\n" + "=" * 60)
    logger.info("ETAPA 4: Gerando script de migração")
    logger.info("=" * 60)

    manager = PartitionManager(db_config)

    script_file = f"migration_{TABLE_NAME}_partitioning.sql"
    script = manager.generate_migration_script(
        table_name=TABLE_NAME,
        recommendation=recommendation,
        schema=SCHEMA,
        output_file=script_file
    )

    logger.info(f"Script de migração salvo em: {script_file}")

    # 6. Visualiza preview do script
    logger.info("\n" + "=" * 60)
    logger.info("PREVIEW DO SCRIPT (primeiras linhas)")
    logger.info("=" * 60)

    lines = script.split('\n')[:30]
    for line in lines:
        print(line)

    logger.info("\n...")
    logger.info(f"\nScript completo em: {script_file}")

    # 7. Próximos passos
    logger.info("\n" + "=" * 60)
    logger.info("PRÓXIMOS PASSOS")
    logger.info("=" * 60)
    logger.info("1. Revise o script de migração gerado")
    logger.info("2. Teste em ambiente de desenvolvimento")
    logger.info("3. Faça backup da tabela original")
    logger.info("4. Execute o script em produção durante janela de manutenção")
    logger.info("5. Monitore a performance após a migração")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"Erro durante execução: {e}")
        raise
