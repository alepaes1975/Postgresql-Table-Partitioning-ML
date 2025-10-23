"""
Analisador de padrões de queries
"""

import re
from typing import List, Dict, Any
from collections import Counter
import pandas as pd
from loguru import logger


class QueryAnalyzer:
    """
    Analisa padrões de queries para identificar oportunidades de particionamento.
    """

    def __init__(self):
        self.query_patterns = []

    def analyze_queries(self, queries_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analisa um DataFrame de queries para identificar padrões.

        Args:
            queries_df: DataFrame com colunas query, calls, mean_exec_time

        Returns:
            Dicionário com análise de padrões
        """
        if queries_df.empty:
            logger.warning("Nenhuma query para analisar")
            return {}

        analysis = {
            'total_queries': len(queries_df),
            'where_clauses': self._analyze_where_clauses(queries_df),
            'date_filters': self._analyze_date_filters(queries_df),
            'join_patterns': self._analyze_joins(queries_df),
            'most_used_columns': self._extract_most_used_columns(queries_df),
        }

        return analysis

    def _analyze_where_clauses(self, queries_df: pd.DataFrame) -> Dict[str, int]:
        """Analisa cláusulas WHERE para identificar colunas mais filtradas."""
        where_columns = []

        for query in queries_df['query']:
            # Extrai colunas de cláusulas WHERE
            matches = re.findall(r'WHERE\s+(\w+)', query, re.IGNORECASE)
            where_columns.extend(matches)

        return dict(Counter(where_columns).most_common(10))

    def _analyze_date_filters(self, queries_df: pd.DataFrame) -> Dict[str, Any]:
        """Analisa filtros de data para identificar padrões temporais."""
        date_patterns = {
            'range_queries': 0,
            'specific_date': 0,
            'date_columns': []
        }

        for query in queries_df['query']:
            # Busca por BETWEEN com datas
            if re.search(r'BETWEEN.*\d{4}-\d{2}-\d{2}', query, re.IGNORECASE):
                date_patterns['range_queries'] += 1

            # Busca por comparações com datas
            if re.search(r'[<>=].*\d{4}-\d{2}-\d{2}', query):
                date_patterns['specific_date'] += 1

            # Extrai nomes de colunas de data
            date_cols = re.findall(r'(\w*date\w*|\w*time\w*)', query, re.IGNORECASE)
            date_patterns['date_columns'].extend(date_cols)

        date_patterns['date_columns'] = list(set(date_patterns['date_columns']))
        return date_patterns

    def _analyze_joins(self, queries_df: pd.DataFrame) -> Dict[str, int]:
        """Analisa padrões de JOIN."""
        join_types = {
            'inner_join': 0,
            'left_join': 0,
            'right_join': 0,
            'full_join': 0
        }

        for query in queries_df['query']:
            if re.search(r'INNER\s+JOIN', query, re.IGNORECASE):
                join_types['inner_join'] += 1
            if re.search(r'LEFT\s+JOIN', query, re.IGNORECASE):
                join_types['left_join'] += 1
            if re.search(r'RIGHT\s+JOIN', query, re.IGNORECASE):
                join_types['right_join'] += 1
            if re.search(r'FULL\s+JOIN', query, re.IGNORECASE):
                join_types['full_join'] += 1

        return join_types

    def _extract_most_used_columns(self, queries_df: pd.DataFrame) -> List[str]:
        """Extrai as colunas mais utilizadas nas queries."""
        all_columns = []

        for query in queries_df['query']:
            # Extrai colunas de SELECT
            select_match = re.search(r'SELECT\s+(.*?)\s+FROM', query, re.IGNORECASE | re.DOTALL)
            if select_match:
                columns = select_match.group(1)
                # Remove *, COUNT, etc
                cols = re.findall(r'\b(\w+)\b', columns)
                all_columns.extend(cols)

        # Retorna top 15 colunas mais usadas
        return [col for col, _ in Counter(all_columns).most_common(15)]
