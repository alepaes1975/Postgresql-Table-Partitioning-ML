"""
Estratégias de particionamento
"""

from abc import ABC, abstractmethod
from typing import List
from datetime import datetime, timedelta
from loguru import logger


class PartitionStrategy(ABC):
    """Classe base para estratégias de particionamento."""

    @abstractmethod
    def generate_partition_sql(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """Gera comandos SQL para criar partições."""
        pass


class RangeStrategy(PartitionStrategy):
    """
    Estratégia de particionamento por RANGE.
    Ideal para dados temporais ou sequenciais.
    """

    def generate_partition_sql(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """
        Gera SQL para particionamento por range.

        Args:
            table_name: Nome da tabela
            schema: Schema
            partition_key: Coluna chave
            num_partitions: Número de partições

        Returns:
            Lista de comandos SQL
        """
        commands = []

        # 1. Renomeia tabela original
        old_table = f"{table_name}_old"
        commands.append(
            f"ALTER TABLE {schema}.{table_name} RENAME TO {old_table};"
        )

        # 2. Cria tabela particionada
        commands.append(f"""
CREATE TABLE {schema}.{table_name} (
    LIKE {schema}.{old_table} INCLUDING ALL
) PARTITION BY RANGE ({partition_key});
""".strip())

        # 3. Cria partições
        # Assume particionamento mensal se temporal
        if 'date' in partition_key.lower() or 'time' in partition_key.lower():
            commands.extend(
                self._generate_date_partitions(
                    table_name, schema, partition_key, num_partitions
                )
            )
        else:
            # Particionamento numérico
            commands.extend(
                self._generate_numeric_partitions(
                    table_name, schema, partition_key, num_partitions
                )
            )

        # 4. Migra dados
        commands.append(f"""
INSERT INTO {schema}.{table_name} SELECT * FROM {schema}.{old_table};
""".strip())

        # 5. Comentários
        commands.append(f"""
-- Verificar migração antes de dropar tabela antiga
-- DROP TABLE {schema}.{old_table};
""".strip())

        return commands

    def _generate_date_partitions(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """Gera partições baseadas em data (mensais)."""
        commands = []
        start_date = datetime.now().replace(day=1)

        for i in range(num_partitions):
            partition_start = start_date + timedelta(days=30*i)
            partition_end = start_date + timedelta(days=30*(i+1))

            partition_name = f"{table_name}_{partition_start.strftime('%Y_%m')}"

            commands.append(f"""
CREATE TABLE {schema}.{partition_name} PARTITION OF {schema}.{table_name}
    FOR VALUES FROM ('{partition_start.strftime('%Y-%m-%d')}')
    TO ('{partition_end.strftime('%Y-%m-%d')}');
""".strip())

        return commands

    def _generate_numeric_partitions(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """Gera partições baseadas em valores numéricos."""
        commands = []

        # Assume range de 0 a 1000000, ajustar conforme necessário
        range_size = 1000000 // num_partitions

        for i in range(num_partitions):
            start_val = i * range_size
            end_val = (i + 1) * range_size

            partition_name = f"{table_name}_p{i}"

            commands.append(f"""
CREATE TABLE {schema}.{partition_name} PARTITION OF {schema}.{table_name}
    FOR VALUES FROM ({start_val}) TO ({end_val});
""".strip())

        return commands


class ListStrategy(PartitionStrategy):
    """
    Estratégia de particionamento por LIST.
    Ideal para categorias ou valores discretos.
    """

    def generate_partition_sql(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """Gera SQL para particionamento por list."""
        commands = []

        # 1. Renomeia tabela original
        old_table = f"{table_name}_old"
        commands.append(
            f"ALTER TABLE {schema}.{table_name} RENAME TO {old_table};"
        )

        # 2. Cria tabela particionada
        commands.append(f"""
CREATE TABLE {schema}.{table_name} (
    LIKE {schema}.{old_table} INCLUDING ALL
) PARTITION BY LIST ({partition_key});
""".strip())

        # 3. Cria partições baseadas em valores comuns
        # Nota: Em produção, isso deve ser baseado em valores reais da tabela
        commands.append(f"""
-- ATENÇÃO: Ajuste os valores abaixo baseado nos dados reais da coluna {partition_key}

-- Exemplo de partições por categoria:
CREATE TABLE {schema}.{table_name}_category_1 PARTITION OF {schema}.{table_name}
    FOR VALUES IN ('valor1', 'valor2', 'valor3');

CREATE TABLE {schema}.{table_name}_category_2 PARTITION OF {schema}.{table_name}
    FOR VALUES IN ('valor4', 'valor5', 'valor6');

-- Partição default para outros valores
CREATE TABLE {schema}.{table_name}_default PARTITION OF {schema}.{table_name} DEFAULT;
""".strip())

        # 4. Migra dados
        commands.append(f"""
INSERT INTO {schema}.{table_name} SELECT * FROM {schema}.{old_table};
""".strip())

        commands.append(f"""
-- Verificar migração antes de dropar tabela antiga
-- DROP TABLE {schema}.{old_table};
""".strip())

        return commands


class HashStrategy(PartitionStrategy):
    """
    Estratégia de particionamento por HASH.
    Ideal para distribuição uniforme de dados.
    """

    def generate_partition_sql(
        self,
        table_name: str,
        schema: str,
        partition_key: str,
        num_partitions: int
    ) -> List[str]:
        """Gera SQL para particionamento por hash."""
        commands = []

        # Hash partitioning requer PostgreSQL 11+

        # 1. Renomeia tabela original
        old_table = f"{table_name}_old"
        commands.append(
            f"ALTER TABLE {schema}.{table_name} RENAME TO {old_table};"
        )

        # 2. Cria tabela particionada
        commands.append(f"""
CREATE TABLE {schema}.{table_name} (
    LIKE {schema}.{old_table} INCLUDING ALL
) PARTITION BY HASH ({partition_key});
""".strip())

        # 3. Cria partições hash
        for i in range(num_partitions):
            partition_name = f"{table_name}_hash_{i}"

            commands.append(f"""
CREATE TABLE {schema}.{partition_name} PARTITION OF {schema}.{table_name}
    FOR VALUES WITH (MODULUS {num_partitions}, REMAINDER {i});
""".strip())

        # 4. Migra dados
        commands.append(f"""
INSERT INTO {schema}.{table_name} SELECT * FROM {schema}.{old_table};
""".strip())

        commands.append(f"""
-- Verificar migração antes de dropar tabela antiga
-- DROP TABLE {schema}.{old_table};
""".strip())

        return commands
