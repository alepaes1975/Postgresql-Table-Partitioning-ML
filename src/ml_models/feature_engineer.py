"""
Engenharia de features para modelos ML
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, List
from loguru import logger


class FeatureEngineer:
    """
    Cria features para modelos de Machine Learning.
    """

    def __init__(self):
        self.feature_names = []

    def create_features(self, metrics: Dict[str, Any]) -> pd.DataFrame:
        """
        Cria features a partir das métricas coletadas.

        Args:
            metrics: Métricas da tabela

        Returns:
            DataFrame com features
        """
        features = {}

        # Features de tamanho
        features.update(self._size_features(metrics))

        # Features de acesso
        features.update(self._access_features(metrics))

        # Features de distribuição
        features.update(self._distribution_features(metrics))

        # Features de performance
        features.update(self._performance_features(metrics))

        return pd.DataFrame([features])

    def _size_features(self, metrics: Dict[str, Any]) -> Dict[str, float]:
        """Cria features relacionadas ao tamanho."""
        size_metrics = metrics.get('size_metrics', {})
        tuple_metrics = metrics.get('tuple_metrics', {})

        total_bytes = size_metrics.get('total_bytes', 0)
        table_bytes = size_metrics.get('table_bytes', 0)
        index_bytes = size_metrics.get('indexes_bytes', 0)

        return {
            'size_gb': total_bytes / (1024**3),
            'table_size_gb': table_bytes / (1024**3),
            'index_size_gb': index_bytes / (1024**3),
            'index_ratio': index_bytes / total_bytes if total_bytes > 0 else 0,
            'tuple_count': tuple_metrics.get('live_tuples', 0),
            'avg_row_size': table_bytes / tuple_metrics.get('live_tuples', 1),
        }

    def _access_features(self, metrics: Dict[str, Any]) -> Dict[str, float]:
        """Cria features relacionadas a padrões de acesso."""
        io_metrics = metrics.get('io_metrics', {})

        seq_scan = io_metrics.get('seq_scan', 0)
        idx_scan = io_metrics.get('idx_scan', 0)
        total_scans = seq_scan + idx_scan

        inserts = io_metrics.get('inserts', 0)
        updates = io_metrics.get('updates', 0)
        deletes = io_metrics.get('deletes', 0)
        total_writes = inserts + updates + deletes

        return {
            'seq_scan': seq_scan,
            'idx_scan': idx_scan,
            'total_scans': total_scans,
            'seq_scan_ratio': seq_scan / total_scans if total_scans > 0 else 0,
            'inserts': inserts,
            'updates': updates,
            'deletes': deletes,
            'total_writes': total_writes,
            'read_write_ratio': total_scans / total_writes if total_writes > 0 else float('inf'),
        }

    def _distribution_features(self, metrics: Dict[str, Any]) -> Dict[str, float]:
        """Cria features relacionadas à distribuição de dados."""
        column_stats = metrics.get('column_stats', [])

        if not column_stats:
            return {
                'avg_n_distinct': 0,
                'max_n_distinct': 0,
                'avg_correlation': 0,
                'max_correlation': 0,
                'avg_null_frac': 0,
            }

        n_distincts = [c.get('n_distinct', 0) for c in column_stats if c.get('n_distinct', 0) > 0]
        correlations = [abs(c.get('correlation', 0)) for c in column_stats]
        null_fracs = [c.get('null_frac', 0) for c in column_stats]

        return {
            'avg_n_distinct': np.mean(n_distincts) if n_distincts else 0,
            'max_n_distinct': max(n_distincts) if n_distincts else 0,
            'avg_correlation': np.mean(correlations),
            'max_correlation': max(correlations),
            'avg_null_frac': np.mean(null_fracs),
            'columns_with_high_correlation': sum(1 for c in correlations if c > 0.8),
        }

    def _performance_features(self, metrics: Dict[str, Any]) -> Dict[str, float]:
        """Cria features relacionadas à performance."""
        tuple_metrics = metrics.get('tuple_metrics', {})

        live = tuple_metrics.get('live_tuples', 1)
        dead = tuple_metrics.get('dead_tuples', 0)

        return {
            'dead_tuple_ratio': dead / live if live > 0 else 0,
            'bloat_score': (dead / live) * 100 if live > 0 else 0,
        }
