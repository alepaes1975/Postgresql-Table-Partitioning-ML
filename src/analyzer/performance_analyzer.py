"""
Analisador de performance de particionamento
"""

import time
from typing import Dict, Any, List
from loguru import logger
import pandas as pd


class PerformanceAnalyzer:
    """
    Analisa o impacto de performance do particionamento.
    """

    def __init__(self, connection):
        """
        Inicializa o analisador de performance.

        Args:
            connection: Conexão psycopg2 com o banco
        """
        self.connection = connection

    def benchmark_query(self, query: str, runs: int = 5) -> Dict[str, float]:
        """
        Executa benchmark de uma query.

        Args:
            query: Query SQL para testar
            runs: Número de execuções

        Returns:
            Estatísticas de performance
        """
        execution_times = []

        for i in range(runs):
            start_time = time.time()

            with self.connection.cursor() as cursor:
                cursor.execute(query)
                cursor.fetchall()

            execution_time = time.time() - start_time
            execution_times.append(execution_time)

            logger.debug(f"Run {i+1}/{runs}: {execution_time:.4f}s")

        return {
            'min': min(execution_times),
            'max': max(execution_times),
            'mean': sum(execution_times) / len(execution_times),
            'total_runs': runs
        }

    def compare_performance(
        self,
        original_query: str,
        partitioned_query: str,
        runs: int = 5
    ) -> Dict[str, Any]:
        """
        Compara performance entre query original e particionada.

        Args:
            original_query: Query na tabela original
            partitioned_query: Query na tabela particionada
            runs: Número de execuções

        Returns:
            Comparação de performance
        """
        logger.info("Benchmarking query original...")
        original_stats = self.benchmark_query(original_query, runs)

        logger.info("Benchmarking query particionada...")
        partitioned_stats = self.benchmark_query(partitioned_query, runs)

        improvement = (
            (original_stats['mean'] - partitioned_stats['mean']) /
            original_stats['mean'] * 100
        )

        return {
            'original': original_stats,
            'partitioned': partitioned_stats,
            'improvement_percent': improvement,
            'faster': improvement > 0
        }

    def analyze_query_plan(self, query: str) -> Dict[str, Any]:
        """
        Analisa o plano de execução de uma query.

        Args:
            query: Query SQL para analisar

        Returns:
            Informações do plano de execução
        """
        explain_query = f"EXPLAIN (FORMAT JSON, ANALYZE) {query}"

        with self.connection.cursor() as cursor:
            cursor.execute(explain_query)
            plan = cursor.fetchone()[0]

        execution_time = plan[0]['Execution Time']
        planning_time = plan[0]['Planning Time']

        return {
            'execution_time_ms': execution_time,
            'planning_time_ms': planning_time,
            'total_time_ms': execution_time + planning_time,
            'full_plan': plan
        }
