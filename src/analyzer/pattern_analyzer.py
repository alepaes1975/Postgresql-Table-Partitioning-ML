"""
Analisador de padrões de acesso a dados
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Tuple
from loguru import logger


class PatternAnalyzer:
    """
    Analisa padrões de acesso e uso de tabelas para determinar
    a melhor estratégia de particionamento.
    """

    def __init__(self, metrics: Dict[str, Any]):
        """
        Inicializa o analisador com métricas coletadas.

        Args:
            metrics: Dicionário de métricas da tabela
        """
        self.metrics = metrics
        self.analysis_results = {}

    def analyze(self) -> Dict[str, Any]:
        """
        Executa análise completa dos padrões.

        Returns:
            Dicionário com resultados da análise
        """
        logger.info(f"Analisando padrões para {self.metrics.get('table_name')}")

        self.analysis_results = {
            'table_info': self._get_table_info(),
            'access_patterns': self._analyze_access_patterns(),
            'data_distribution': self._analyze_data_distribution(),
            'performance_indicators': self._analyze_performance(),
            'partitioning_candidates': self._identify_partition_candidates(),
            'recommendation_score': self._calculate_recommendation_score()
        }

        return self.analysis_results

    def _get_table_info(self) -> Dict[str, Any]:
        """Extrai informações básicas da tabela."""
        size_metrics = self.metrics.get('size_metrics', {})
        tuple_metrics = self.metrics.get('tuple_metrics', {})

        return {
            'table_name': self.metrics.get('table_name'),
            'schema': self.metrics.get('schema'),
            'total_size_bytes': size_metrics.get('total_bytes', 0),
            'live_tuples': tuple_metrics.get('live_tuples', 0),
            'dead_tuples': tuple_metrics.get('dead_tuples', 0),
        }

    def _analyze_access_patterns(self) -> Dict[str, Any]:
        """Analisa padrões de acesso (seq scan vs index scan)."""
        io_metrics = self.metrics.get('io_metrics', {})

        seq_scan = io_metrics.get('seq_scan', 0)
        idx_scan = io_metrics.get('idx_scan', 0)
        total_scans = seq_scan + idx_scan

        if total_scans == 0:
            scan_ratio = 0
        else:
            scan_ratio = idx_scan / total_scans

        # Padrão de operações
        inserts = io_metrics.get('inserts', 0)
        updates = io_metrics.get('updates', 0)
        deletes = io_metrics.get('deletes', 0)
        total_writes = inserts + updates + deletes

        return {
            'sequential_scans': seq_scan,
            'index_scans': idx_scan,
            'index_scan_ratio': scan_ratio,
            'total_inserts': inserts,
            'total_updates': updates,
            'total_deletes': deletes,
            'write_heavy': total_writes > total_scans,
            'read_heavy': total_scans > total_writes,
        }

    def _analyze_data_distribution(self) -> Dict[str, Any]:
        """Analisa distribuição de dados nas colunas."""
        column_stats = self.metrics.get('column_stats', [])

        if not column_stats:
            return {}

        # Analisa cardinalidade e correlação
        high_cardinality_cols = []
        low_cardinality_cols = []
        high_correlation_cols = []

        for col in column_stats:
            n_distinct = col.get('n_distinct', 0)
            correlation = abs(col.get('correlation', 0))
            col_name = col.get('column_name')

            # Cardinalidade alta indica boa distribuição
            if n_distinct > 100 or n_distinct == -1:  # -1 = único
                high_cardinality_cols.append(col_name)
            elif n_distinct > 0 and n_distinct < 50:
                low_cardinality_cols.append(col_name)

            # Correlação alta indica dados ordenados fisicamente
            if correlation > 0.8:
                high_correlation_cols.append({
                    'column': col_name,
                    'correlation': correlation
                })

        return {
            'high_cardinality_columns': high_cardinality_cols,
            'low_cardinality_columns': low_cardinality_cols,
            'high_correlation_columns': high_correlation_cols,
            'total_columns_analyzed': len(column_stats)
        }

    def _analyze_performance(self) -> Dict[str, Any]:
        """Analisa indicadores de performance."""
        tuple_metrics = self.metrics.get('tuple_metrics', {})
        size_metrics = self.metrics.get('size_metrics', {})

        live_tuples = tuple_metrics.get('live_tuples', 1)
        dead_tuples = tuple_metrics.get('dead_tuples', 0)

        # Taxa de bloat
        bloat_ratio = dead_tuples / live_tuples if live_tuples > 0 else 0

        # Tamanho em GB
        size_gb = size_metrics.get('total_bytes', 0) / (1024**3)

        return {
            'bloat_ratio': bloat_ratio,
            'needs_vacuum': bloat_ratio > 0.2,
            'size_gb': size_gb,
            'is_large_table': size_gb > 10,
            'is_very_large_table': size_gb > 100,
        }

    def _identify_partition_candidates(self) -> List[Dict[str, Any]]:
        """Identifica colunas candidatas para particionamento."""
        column_stats = self.metrics.get('column_stats', [])
        candidates = []

        for col in column_stats:
            col_name = col.get('column_name', '')
            n_distinct = col.get('n_distinct', 0)
            correlation = abs(col.get('correlation', 0))
            null_frac = col.get('null_frac', 0)

            score = 0
            reasons = []

            # Colunas de data são excelentes candidatas
            if any(keyword in col_name.lower() for keyword in ['date', 'time', 'created', 'updated']):
                score += 40
                reasons.append("Coluna temporal")

            # Alta correlação indica dados ordenados
            if correlation > 0.8:
                score += 30
                reasons.append(f"Alta correlação ({correlation:.2f})")

            # Cardinalidade moderada é ideal
            if 50 < n_distinct < 5000 or n_distinct == -1:
                score += 20
                reasons.append("Boa cardinalidade")

            # Poucos nulos
            if null_frac < 0.1:
                score += 10
                reasons.append("Poucos valores nulos")

            if score > 30:
                candidates.append({
                    'column_name': col_name,
                    'score': score,
                    'reasons': reasons,
                    'statistics': {
                        'n_distinct': n_distinct,
                        'correlation': correlation,
                        'null_fraction': null_frac
                    }
                })

        # Ordena por score
        candidates.sort(key=lambda x: x['score'], reverse=True)
        return candidates

    def _calculate_recommendation_score(self) -> Dict[str, Any]:
        """Calcula score geral para recomendação de particionamento."""
        perf = self.analysis_results.get('performance_indicators', {})
        access = self.analysis_results.get('access_patterns', {})

        score = 0
        reasons = []

        # Tabela muito grande
        if perf.get('is_very_large_table'):
            score += 40
            reasons.append("Tabela muito grande (>100GB)")
        elif perf.get('is_large_table'):
            score += 25
            reasons.append("Tabela grande (>10GB)")

        # Muitos sequential scans
        if access.get('sequential_scans', 0) > 1000:
            score += 20
            reasons.append("Muitos sequential scans")

        # Read-heavy
        if access.get('read_heavy'):
            score += 15
            reasons.append("Predominantemente leitura")

        # Bloat alto
        if perf.get('bloat_ratio', 0) > 0.3:
            score += 10
            reasons.append("Alto bloat")

        # Determina recomendação
        if score >= 60:
            recommendation = "ALTAMENTE RECOMENDADO"
        elif score >= 40:
            recommendation = "RECOMENDADO"
        elif score >= 20:
            recommendation = "CONSIDERAR"
        else:
            recommendation = "NÃO RECOMENDADO"

        return {
            'score': score,
            'recommendation': recommendation,
            'reasons': reasons
        }

    def get_summary(self) -> str:
        """Retorna um resumo textual da análise."""
        if not self.analysis_results:
            self.analyze()

        info = self.analysis_results.get('table_info', {})
        rec = self.analysis_results.get('recommendation_score', {})
        candidates = self.analysis_results.get('partitioning_candidates', [])

        summary = f"""
╔══════════════════════════════════════════════════════════════╗
║  ANÁLISE DE PARTICIONAMENTO - {info.get('table_name', 'N/A')}
╚══════════════════════════════════════════════════════════════╝

Recomendação: {rec.get('recommendation', 'N/A')}
Score: {rec.get('score', 0)}/100

Razões:
"""
        for reason in rec.get('reasons', []):
            summary += f"  • {reason}\n"

        if candidates:
            summary += f"\nMelhores colunas candidatas para particionamento:\n"
            for i, cand in enumerate(candidates[:3], 1):
                summary += f"  {i}. {cand['column_name']} (score: {cand['score']})\n"
                for reason in cand['reasons']:
                    summary += f"     - {reason}\n"

        return summary
