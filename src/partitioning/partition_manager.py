"""
Gerenciador de particionamento de tabelas
"""

import psycopg2
from typing import Dict, Any, List
from loguru import logger
from src.ml_models.recommender import PartitioningRecommendation
from src.partitioning.strategies import RangeStrategy, ListStrategy, HashStrategy


class PartitionManager:
    """
    Gerencia a criação e manutenção de particionamento de tabelas.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Inicializa o gerenciador de partições.

        Args:
            config: Configuração de conexão ao banco
        """
        self.config = config
        self.connection = None
        self.strategies = {
            'range': RangeStrategy(),
            'list': ListStrategy(),
            'hash': HashStrategy(),
        }

    def connect(self):
        """Estabelece conexão com o banco."""
        try:
            self.connection = psycopg2.connect(
                host=self.config.get('host', 'localhost'),
                port=self.config.get('port', 5432),
                database=self.config.get('database'),
                user=self.config.get('user'),
                password=self.config.get('password')
            )
            self.connection.autocommit = False
            logger.info(f"Conectado ao banco {self.config.get('database')}")
        except Exception as e:
            logger.error(f"Erro ao conectar: {e}")
            raise

    def disconnect(self):
        """Fecha conexão."""
        if self.connection:
            self.connection.close()
            logger.info("Conexão fechada")

    def apply_partitioning(
        self,
        table_name: str,
        recommendation: PartitioningRecommendation,
        schema: str = 'public',
        execute: bool = False
    ) -> List[str]:
        """
        Aplica particionamento em uma tabela.

        Args:
            table_name: Nome da tabela
            recommendation: Recomendação de particionamento
            schema: Schema da tabela
            execute: Se True, executa os comandos. Se False, apenas retorna SQL.

        Returns:
            Lista de comandos SQL gerados
        """
        if recommendation.strategy not in self.strategies:
            raise ValueError(f"Estratégia inválida: {recommendation.strategy}")

        strategy = self.strategies[recommendation.strategy]

        logger.info(f"Aplicando particionamento {recommendation.strategy} em {table_name}")

        # Gera comandos SQL
        sql_commands = strategy.generate_partition_sql(
            table_name=table_name,
            schema=schema,
            partition_key=recommendation.partition_key,
            num_partitions=recommendation.num_partitions
        )

        if execute:
            if not self.connection:
                self.connect()

            self._execute_partitioning(sql_commands, table_name)

        return sql_commands

    def _execute_partitioning(self, sql_commands: List[str], table_name: str):
        """
        Executa comandos de particionamento.

        Args:
            sql_commands: Lista de comandos SQL
            table_name: Nome da tabela
        """
        try:
            cursor = self.connection.cursor()

            for i, command in enumerate(sql_commands, 1):
                logger.info(f"Executando comando {i}/{len(sql_commands)}")
                logger.debug(f"SQL: {command}")

                cursor.execute(command)

            self.connection.commit()
            logger.info(f"Particionamento de {table_name} concluído com sucesso")

        except Exception as e:
            self.connection.rollback()
            logger.error(f"Erro ao aplicar particionamento: {e}")
            raise

        finally:
            cursor.close()

    def generate_migration_script(
        self,
        table_name: str,
        recommendation: PartitioningRecommendation,
        schema: str = 'public',
        output_file: str = None
    ) -> str:
        """
        Gera script completo de migração para particionamento.

        Args:
            table_name: Nome da tabela
            recommendation: Recomendação de particionamento
            schema: Schema
            output_file: Arquivo de saída (opcional)

        Returns:
            Script SQL completo
        """
        strategy = self.strategies[recommendation.strategy]

        script_header = f"""
-- ================================================================
-- Script de Migração para Particionamento
-- Tabela: {schema}.{table_name}
-- Estratégia: {recommendation.strategy.upper()}
-- Chave de Partição: {recommendation.partition_key}
-- Número de Partições: {recommendation.num_partitions}
-- Melhoria Estimada: {recommendation.estimated_improvement:.1f}%
-- ================================================================

-- ATENÇÃO: Execute este script em ambiente de testes primeiro!
-- Faça backup da tabela antes de executar em produção.

BEGIN;

"""

        # Gera comandos de particionamento
        partition_commands = strategy.generate_partition_sql(
            table_name=table_name,
            schema=schema,
            partition_key=recommendation.partition_key,
            num_partitions=recommendation.num_partitions
        )

        script_body = "\n\n".join(partition_commands)

        script_footer = """

COMMIT;

-- Verificar partições criadas:
-- SELECT * FROM pg_partitions WHERE tablename = '{table_name}';

-- Verificar distribuição de dados:
-- SELECT tableoid::regclass, COUNT(*) FROM {table_name} GROUP BY 1;
"""

        full_script = script_header + script_body + script_footer

        if output_file:
            with open(output_file, 'w') as f:
                f.write(full_script)
            logger.info(f"Script salvo em {output_file}")

        return full_script

    def list_partitions(self, table_name: str, schema: str = 'public') -> List[Dict[str, Any]]:
        """
        Lista partições existentes de uma tabela.

        Args:
            table_name: Nome da tabela
            schema: Schema

        Returns:
            Lista de partições
        """
        if not self.connection:
            self.connect()

        query = """
        SELECT
            nmsp_child.nspname AS partition_schema,
            child.relname AS partition_name,
            pg_get_expr(child.relpartbound, child.oid) AS partition_expression,
            pg_size_pretty(pg_total_relation_size(child.oid)) AS size
        FROM pg_inherits
        JOIN pg_class parent ON pg_inherits.inhparent = parent.oid
        JOIN pg_class child ON pg_inherits.inhrelid = child.oid
        JOIN pg_namespace nmsp_parent ON parent.relnamespace = nmsp_parent.oid
        JOIN pg_namespace nmsp_child ON child.relnamespace = nmsp_child.oid
        WHERE parent.relname = %s
        AND nmsp_parent.nspname = %s
        ORDER BY partition_name
        """

        cursor = self.connection.cursor()
        cursor.execute(query, (table_name, schema))

        partitions = []
        for row in cursor.fetchall():
            partitions.append({
                'schema': row[0],
                'name': row[1],
                'expression': row[2],
                'size': row[3]
            })

        cursor.close()
        return partitions
