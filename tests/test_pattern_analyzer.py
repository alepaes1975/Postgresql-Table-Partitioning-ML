"""
Testes para o PatternAnalyzer
"""

import pytest
from src.analyzer import PatternAnalyzer


@pytest.fixture
def sample_metrics():
    """Métricas de exemplo para testes."""
    return {
        'table_name': 'test_table',
        'schema': 'public',
        'size_metrics': {
            'total_bytes': 10 * 1024**3,  # 10 GB
            'table_bytes': 8 * 1024**3,
            'indexes_bytes': 2 * 1024**3,
        },
        'tuple_metrics': {
            'live_tuples': 1000000,
            'dead_tuples': 50000,
        },
        'io_metrics': {
            'seq_scan': 1500,
            'idx_scan': 500,
            'inserts': 10000,
            'updates': 5000,
            'deletes': 1000,
        },
        'column_stats': [
            {
                'column_name': 'created_at',
                'n_distinct': -1,
                'correlation': 0.95,
                'null_frac': 0.0,
            },
            {
                'column_name': 'status',
                'n_distinct': 5,
                'correlation': 0.1,
                'null_frac': 0.05,
            },
        ],
        'index_usage': []
    }


def test_pattern_analyzer_initialization(sample_metrics):
    """Testa inicialização do PatternAnalyzer."""
    analyzer = PatternAnalyzer(sample_metrics)
    assert analyzer.metrics == sample_metrics
    assert analyzer.analysis_results == {}


def test_analyze_returns_dict(sample_metrics):
    """Testa se analyze() retorna um dicionário."""
    analyzer = PatternAnalyzer(sample_metrics)
    results = analyzer.analyze()

    assert isinstance(results, dict)
    assert 'table_info' in results
    assert 'access_patterns' in results
    assert 'data_distribution' in results
    assert 'performance_indicators' in results
    assert 'partitioning_candidates' in results
    assert 'recommendation_score' in results


def test_table_info_extraction(sample_metrics):
    """Testa extração de informações da tabela."""
    analyzer = PatternAnalyzer(sample_metrics)
    results = analyzer.analyze()

    table_info = results['table_info']
    assert table_info['table_name'] == 'test_table'
    assert table_info['schema'] == 'public'
    assert table_info['total_size_bytes'] == 10 * 1024**3
    assert table_info['live_tuples'] == 1000000


def test_access_patterns_analysis(sample_metrics):
    """Testa análise de padrões de acesso."""
    analyzer = PatternAnalyzer(sample_metrics)
    results = analyzer.analyze()

    access = results['access_patterns']
    assert access['sequential_scans'] == 1500
    assert access['index_scans'] == 500
    assert access['index_scan_ratio'] == 0.25
    assert access['read_heavy'] is True


def test_partition_candidates_identification(sample_metrics):
    """Testa identificação de colunas candidatas."""
    analyzer = PatternAnalyzer(sample_metrics)
    results = analyzer.analyze()

    candidates = results['partitioning_candidates']
    assert len(candidates) > 0

    # created_at deve ser o melhor candidato
    best_candidate = candidates[0]
    assert best_candidate['column_name'] == 'created_at'
    assert best_candidate['score'] > 50


def test_recommendation_score_calculation(sample_metrics):
    """Testa cálculo do score de recomendação."""
    analyzer = PatternAnalyzer(sample_metrics)
    results = analyzer.analyze()

    rec_score = results['recommendation_score']
    assert 'score' in rec_score
    assert 'recommendation' in rec_score
    assert 'reasons' in rec_score
    assert rec_score['score'] > 0


def test_get_summary(sample_metrics):
    """Testa geração de resumo."""
    analyzer = PatternAnalyzer(sample_metrics)
    analyzer.analyze()

    summary = analyzer.get_summary()
    assert isinstance(summary, str)
    assert 'test_table' in summary
    assert 'Recomendação:' in summary
