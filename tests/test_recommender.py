"""
Testes para o PartitioningRecommender
"""

import pytest
from src.ml_models import PartitioningRecommender
from src.ml_models.recommender import PartitioningRecommendation


@pytest.fixture
def sample_analysis():
    """Análise de exemplo para testes."""
    return {
        'table_info': {
            'table_name': 'test_table',
            'schema': 'public',
            'total_size_bytes': 50 * 1024**3,  # 50 GB
            'live_tuples': 5000000,
        },
        'access_patterns': {
            'sequential_scans': 2000,
            'index_scans': 800,
            'index_scan_ratio': 0.28,
            'total_inserts': 50000,
            'total_updates': 20000,
            'total_deletes': 5000,
            'read_heavy': True,
            'write_heavy': False,
        },
        'performance_indicators': {
            'bloat_ratio': 0.1,
            'size_gb': 50.0,
            'is_large_table': True,
            'is_very_large_table': False,
            'needs_vacuum': False,
        },
        'data_distribution': {
            'high_cardinality_columns': ['id', 'created_at'],
            'low_cardinality_columns': ['status', 'type'],
            'high_correlation_columns': [
                {'column': 'created_at', 'correlation': 0.92}
            ],
        },
        'partitioning_candidates': [
            {
                'column_name': 'created_at',
                'score': 90,
                'reasons': ['Coluna temporal', 'Alta correlação'],
                'statistics': {
                    'n_distinct': -1,
                    'correlation': 0.92,
                    'null_fraction': 0.0
                }
            }
        ],
        'recommendation_score': {
            'score': 65,
            'recommendation': 'RECOMENDADO',
            'reasons': ['Tabela grande', 'Read-heavy']
        }
    }


def test_recommender_initialization():
    """Testa inicialização do recommender."""
    recommender = PartitioningRecommender()
    assert recommender.model is not None
    assert recommender.scaler is not None


def test_recommend_returns_recommendation(sample_analysis):
    """Testa se recommend retorna PartitioningRecommendation."""
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(sample_analysis)

    assert isinstance(recommendation, PartitioningRecommendation)
    assert recommendation.strategy in ['range', 'list', 'hash']
    assert recommendation.partition_key != ''
    assert recommendation.num_partitions > 0


def test_temporal_column_uses_range(sample_analysis):
    """Testa se coluna temporal usa estratégia RANGE."""
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(sample_analysis)

    # created_at deve resultar em RANGE
    assert recommendation.strategy == 'range'
    assert recommendation.partition_key == 'created_at'


def test_recommendation_confidence(sample_analysis):
    """Testa se confiança está entre 0 e 1."""
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(sample_analysis)

    assert 0.0 <= recommendation.confidence <= 1.0


def test_estimated_improvement(sample_analysis):
    """Testa se melhoria estimada é razoável."""
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(sample_analysis)

    assert 0.0 <= recommendation.estimated_improvement <= 100.0


def test_num_partitions_calculation(sample_analysis):
    """Testa cálculo de número de partições."""
    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(sample_analysis)

    # Para tabela de 50GB, deve recomendar pelo menos 12 partições
    assert recommendation.num_partitions >= 12


def test_low_cardinality_uses_list():
    """Testa se baixa cardinalidade usa LIST."""
    analysis = {
        'table_info': {'total_size_bytes': 5 * 1024**3, 'live_tuples': 100000},
        'access_patterns': {'read_heavy': True, 'write_heavy': False},
        'performance_indicators': {'size_gb': 5.0, 'is_large_table': False},
        'data_distribution': {},
        'partitioning_candidates': [
            {
                'column_name': 'status',
                'score': 80,
                'reasons': ['Boa cardinalidade'],
                'statistics': {'n_distinct': 10, 'correlation': 0.2, 'null_fraction': 0.0}
            }
        ],
        'recommendation_score': {'score': 50, 'recommendation': 'RECOMENDADO'}
    }

    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(analysis)

    assert recommendation.strategy == 'list'


def test_high_cardinality_uses_hash():
    """Testa se alta cardinalidade usa HASH."""
    analysis = {
        'table_info': {'total_size_bytes': 20 * 1024**3, 'live_tuples': 2000000},
        'access_patterns': {'read_heavy': True, 'write_heavy': False},
        'performance_indicators': {'size_gb': 20.0, 'is_large_table': True},
        'data_distribution': {},
        'partitioning_candidates': [
            {
                'column_name': 'user_id',
                'score': 70,
                'reasons': ['Alta cardinalidade'],
                'statistics': {'n_distinct': -1, 'correlation': 0.1, 'null_fraction': 0.0}
            }
        ],
        'recommendation_score': {'score': 60, 'recommendation': 'RECOMENDADO'}
    }

    recommender = PartitioningRecommender()
    recommendation = recommender.recommend(analysis)

    assert recommendation.strategy == 'hash'
