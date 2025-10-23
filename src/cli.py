"""
Interface de linha de comando (CLI) para o PostgreSQL Partitioning ML
"""

import click
from pathlib import Path
from loguru import logger

from src.data_collector import MetricsCollector
from src.analyzer import PatternAnalyzer
from src.ml_models import PartitioningRecommender
from src.partitioning import PartitionManager
from src.utils import ConfigLoader, setup_logger


@click.group()
@click.option('--config', default='config/config.yaml', help='Caminho para arquivo de configuração')
@click.option('--verbose', is_flag=True, help='Modo verbose (DEBUG)')
@click.pass_context
def cli(ctx, config, verbose):
    """PostgreSQL Table Partitioning ML - Sistema inteligente de particionamento"""
    ctx.ensure_object(dict)

    # Setup logging
    log_level = "DEBUG" if verbose else "INFO"
    setup_logger(log_level=log_level)

    # Carrega configuração
    try:
        ctx.obj['config'] = ConfigLoader.load_config(config)
    except Exception as e:
        logger.error(f"Erro ao carregar configuração: {e}")
        raise click.Abort()


@cli.command()
@click.argument('table_name')
@click.option('--schema', default='public', help='Schema da tabela')
@click.pass_context
def analyze(ctx, table_name, schema):
    """Analisa uma tabela e recomenda estratégia de particionamento"""

    config = ctx.obj['config']
    db_config = config['database']

    click.echo(f"\n{'='*60}")
    click.echo(f"Analisando tabela: {schema}.{table_name}")
    click.echo(f"{'='*60}\n")

    # Coleta métricas
    click.echo("📊 Coletando métricas...")
    collector = MetricsCollector(db_config)
    collector.connect()
    metrics = collector.collect_table_metrics(table_name, schema)
    collector.disconnect()

    # Analisa padrões
    click.echo("🔍 Analisando padrões...")
    analyzer = PatternAnalyzer(metrics)
    analysis = analyzer.analyze()

    # Gera recomendação
    click.echo("🤖 Gerando recomendação...\n")
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(analysis)

    # Exibe resultado
    click.echo(analyzer.get_summary())

    click.echo(f"\n{'='*60}")
    click.echo("RECOMENDAÇÃO")
    click.echo(f"{'='*60}")
    click.echo(f"Estratégia: {recommendation.strategy.upper()}")
    click.echo(f"Chave: {recommendation.partition_key}")
    click.echo(f"Partições: {recommendation.num_partitions}")
    click.echo(f"Confiança: {recommendation.confidence * 100:.1f}%")
    click.echo(f"Melhoria estimada: {recommendation.estimated_improvement:.1f}%\n")


@cli.command()
@click.argument('table_name')
@click.option('--schema', default='public', help='Schema da tabela')
@click.option('--output', default=None, help='Arquivo de saída para o script SQL')
@click.pass_context
def generate(ctx, table_name, schema, output):
    """Gera script SQL de particionamento para uma tabela"""

    config = ctx.obj['config']
    db_config = config['database']

    click.echo(f"Gerando script de particionamento para {schema}.{table_name}...\n")

    # Análise completa
    collector = MetricsCollector(db_config)
    collector.connect()
    metrics = collector.collect_table_metrics(table_name, schema)
    collector.disconnect()

    analyzer = PatternAnalyzer(metrics)
    analysis = analyzer.analyze()

    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(analysis)

    # Gera script
    manager = PartitionManager(db_config)

    if not output:
        output = f"migration_{table_name}_partitioning.sql"

    script = manager.generate_migration_script(
        table_name=table_name,
        recommendation=recommendation,
        schema=schema,
        output_file=output
    )

    click.echo(f"✅ Script gerado com sucesso: {output}")
    click.echo(f"\nEstrutura: {recommendation.strategy.upper()}")
    click.echo(f"Partições: {recommendation.num_partitions}")


@cli.command()
@click.option('--schema', default='public', help='Schema a analisar')
@click.pass_context
def batch(ctx, schema):
    """Analisa todas as tabelas de um schema"""

    config = ctx.obj['config']
    db_config = config['database']

    click.echo(f"Analisando todas as tabelas do schema: {schema}\n")

    collector = MetricsCollector(db_config)
    collector.connect()

    tables = collector.get_all_tables(schema)
    click.echo(f"Encontradas {len(tables)} tabelas\n")

    recommender = PartitioningRecommender()
    results = []

    with click.progressbar(tables, label='Analisando tabelas') as bar:
        for table in bar:
            try:
                metrics = collector.collect_table_metrics(table, schema)
                analyzer = PatternAnalyzer(metrics)
                analysis = analyzer.analyze()
                recommendation = recommender.recommend(analysis)

                rec_score = analysis['recommendation_score']

                if rec_score['score'] >= 40:  # Apenas recomendações relevantes
                    results.append({
                        'table': table,
                        'recommendation': rec_score['recommendation'],
                        'score': rec_score['score'],
                        'strategy': recommendation.strategy,
                    })
            except Exception as e:
                logger.error(f"Erro ao analisar {table}: {e}")

    collector.disconnect()

    # Exibe resultados
    click.echo(f"\n{'='*60}")
    click.echo("TABELAS RECOMENDADAS PARA PARTICIONAMENTO")
    click.echo(f"{'='*60}\n")

    if results:
        results.sort(key=lambda x: x['score'], reverse=True)

        click.echo(f"{'Tabela':<30} {'Score':<10} {'Estratégia':<12} {'Recomendação'}")
        click.echo("-" * 80)

        for r in results:
            click.echo(f"{r['table']:<30} {r['score']:>5}/100   {r['strategy']:<12} {r['recommendation']}")
    else:
        click.echo("Nenhuma tabela com recomendação forte de particionamento.")


@cli.command()
@click.argument('table_name')
@click.option('--schema', default='public', help='Schema da tabela')
@click.pass_context
def list_partitions(ctx, table_name, schema):
    """Lista partições existentes de uma tabela"""

    config = ctx.obj['config']
    db_config = config['database']

    manager = PartitionManager(db_config)
    manager.connect()

    partitions = manager.list_partitions(table_name, schema)

    manager.disconnect()

    if not partitions:
        click.echo(f"Tabela {schema}.{table_name} não possui partições.")
        return

    click.echo(f"\nPartições de {schema}.{table_name}:\n")
    click.echo(f"{'Nome':<40} {'Expressão':<30} {'Tamanho'}")
    click.echo("-" * 100)

    for p in partitions:
        click.echo(f"{p['name']:<40} {p['expression']:<30} {p['size']}")

    click.echo(f"\nTotal: {len(partitions)} partições")


def main():
    """Entry point para CLI"""
    cli(obj={})


if __name__ == '__main__':
    main()
