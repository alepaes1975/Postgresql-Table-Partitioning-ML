"""
Coletor de métricas de tabelas PostgreSQL
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Dict, List, Optional, Any
from loguru import logger
import pandas as pd


class MetricsCollector:
    """
    Coleta métricas e estatísticas de tabelas PostgreSQL para análise de particionamento.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa o coletor de métricas.

        Args:
            config: Dicionário com configurações de conexão ao banco
        """
        self.config = config
        self.connection = None

    def connect(self):
        """Estabelece conexão com o banco de dados."""
        try:
            self.connection = psycopg2.connect(
                host=self.config.get('host', 'localhost'),
                port=self.config.get('port', 5432),
                database=self.config.get('database'),
                user=self.config.get('user'),
                password=self.config.get('password')
            )
            logger.info(f"Conectado ao banco {self.config.get('database')}")
        except Exception as e:
            logger.error(f"Erro ao conectar ao banco: {e}")
            raise

    def disconnect(self):
        """Fecha a conexão com o banco de dados."""
        if self.connection:
            self.connection.close()
            logger.info("Conexão fechada")

    def collect_table_metrics(self, table_name: str, schema: str = 'public') -> Dict[str, Any]:
        """
        Coleta métricas completas de uma tabela.

        Args:
            table_name: Nome da tabela
            schema: Schema da tabela (padrão: public)

        Returns:
            Dicionário com métricas coletadas
        """
        if not self.connection:
            self.connect()

        metrics = {
            'table_name': table_name,
            'schema': schema,
            'size_metrics': self._get_size_metrics(table_name, schema),
            'tuple_metrics': self._get_tuple_metrics(table_name, schema),
            'io_metrics': self._get_io_metrics(table_name, schema),
            'column_stats': self._get_column_statistics(table_name, schema),
            'index_usage': self._get_index_usage(table_name, schema),
        }

        logger.info(f"Métricas coletadas para {schema}.{table_name}")
        return metrics

    def _get_size_metrics(self, table_name: str, schema: str) -> Dict[str, Any]:
        """Coleta métricas de tamanho da tabela."""
        query = """
        SELECT
            pg_size_pretty(pg_total_relation_size(c.oid)) as total_size,
            pg_size_pretty(pg_relation_size(c.oid)) as table_size,
            pg_size_pretty(pg_indexes_size(c.oid)) as indexes_size,
            pg_total_relation_size(c.oid) as total_bytes,
            pg_relation_size(c.oid) as table_bytes,
            pg_indexes_size(c.oid) as indexes_bytes
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relname = %s AND n.nspname = %s
        """

        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, (table_name, schema))
            result = cursor.fetchone()
            return dict(result) if result else {}

    def _get_tuple_metrics(self, table_name: str, schema: str) -> Dict[str, Any]:
        """Coleta métricas de tuplas (linhas) da tabela."""
        query = """
        SELECT
            schemaname,
            relname as table_name,
            n_live_tup as live_tuples,
            n_dead_tup as dead_tuples,
            n_mod_since_analyze as modifications_since_analyze,
            last_vacuum,
            last_autovacuum,
            last_analyze,
            last_autoanalyze
        FROM pg_stat_user_tables
        WHERE schemaname = %s AND relname = %s
        """

        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, (schema, table_name))
            result = cursor.fetchone()
            return dict(result) if result else {}

    def _get_io_metrics(self, table_name: str, schema: str) -> Dict[str, Any]:
        """Coleta métricas de I/O da tabela."""
        query = """
        SELECT
            seq_scan,
            seq_tup_read,
            idx_scan,
            idx_tup_fetch,
            n_tup_ins as inserts,
            n_tup_upd as updates,
            n_tup_del as deletes,
            n_tup_hot_upd as hot_updates
        FROM pg_stat_user_tables
        WHERE schemaname = %s AND relname = %s
        """

        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, (schema, table_name))
            result = cursor.fetchone()
            return dict(result) if result else {}

    def _get_column_statistics(self, table_name: str, schema: str) -> List[Dict[str, Any]]:
        """Coleta estatísticas de colunas da tabela."""
        query = """
        SELECT
            attname as column_name,
            n_distinct,
            correlation,
            null_frac,
            avg_width
        FROM pg_stats
        WHERE schemaname = %s AND tablename = %s
        ORDER BY attnum
        """

        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, (schema, table_name))
            results = cursor.fetchall()
            return [dict(row) for row in results]

    def _get_index_usage(self, table_name: str, schema: str) -> List[Dict[str, Any]]:
        """Coleta estatísticas de uso de índices."""
        query = """
        SELECT
            indexrelname as index_name,
            idx_scan as scans,
            idx_tup_read as tuples_read,
            idx_tup_fetch as tuples_fetched,
            pg_size_pretty(pg_relation_size(indexrelid)) as index_size
        FROM pg_stat_user_indexes
        WHERE schemaname = %s AND relname = %s
        ORDER BY idx_scan DESC
        """

        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, (schema, table_name))
            results = cursor.fetchall()
            return [dict(row) for row in results]

    def collect_query_patterns(self, table_name: str, limit: int = 100) -> pd.DataFrame:
        """
        Coleta padrões de queries executadas na tabela (requer pg_stat_statements).

        Args:
            table_name: Nome da tabela
            limit: Número máximo de queries a coletar

        Returns:
            DataFrame com padrões de queries
        """
        query = """
        SELECT
            query,
            calls,
            total_exec_time,
            mean_exec_time,
            rows
        FROM pg_stat_statements
        WHERE query ILIKE %s
        ORDER BY calls DESC
        LIMIT %s
        """

        try:
            df = pd.read_sql_query(
                query,
                self.connection,
                params=(f'%{table_name}%', limit)
            )
            logger.info(f"Coletados {len(df)} padrões de queries")
            return df
        except Exception as e:
            logger.warning(f"pg_stat_statements não disponível: {e}")
            return pd.DataFrame()

    def get_all_tables(self, schema: str = 'public') -> List[str]:
        """
        Lista todas as tabelas em um schema.

        Args:
            schema: Nome do schema

        Returns:
            Lista de nomes de tabelas
        """
        query = """
        SELECT tablename
        FROM pg_tables
        WHERE schemaname = %s
        ORDER BY tablename
        """

        if not self.connection:
            self.connect()

        with self.connection.cursor() as cursor:
            cursor.execute(query, (schema,))
            tables = [row[0] for row in cursor.fetchall()]

        logger.info(f"Encontradas {len(tables)} tabelas no schema {schema}")
        return tables
