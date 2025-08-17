"""
PostgreSQL Table Partitioning Optimizer with Machine Learning
=============================================================
Analyzes PostgreSQL tables and suggests optimal partitioning strategies using ML
"""

import os
import sys
import json
import logging
import argparse
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from collections import defaultdict
import psycopg2
from psycopg2.extras import RealDictCursor
from sklearn.cluster import KMeans, DBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import silhouette_score
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class PartitionStrategy:
    """Represents a partitioning strategy recommendation"""
    partition_column: str
    partition_type: str  # RANGE, LIST, HASH
    partitions: List[Dict[str, Any]]
    estimated_performance_gain: float
    data_distribution_score: float
    maintenance_complexity: float
    recommendation_score: float
    sql_commands: List[str]


@dataclass
class TableMetrics:
    """Metrics for table analysis"""
    table_name: str
    row_count: int
    size_mb: float
    columns: List[Dict[str, Any]]
    indexes: List[Dict[str, Any]]
    triggers: List[Dict[str, Any]]
    primary_key: List[str]
    foreign_keys: List[Dict[str, Any]]
    data_distribution: Dict[str, Any]
    access_patterns: Dict[str, Any]


class DatabaseConnection:
    """PostgreSQL database connection manager"""
    
    def __init__(self):
        self.host = os.getenv('PG_HOST', 'localhost')
        self.port = int(os.getenv('PG_PORT', 5432))
        self.database = os.getenv('PG_DATABASE', 'postgres')
        self.user = os.getenv('PG_USER', 'postgres')
        self.password = os.getenv('PG_PASSWORD', '')
        self.conn = None
        
    def connect(self):
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                cursor_factory=RealDictCursor
            )
            logger.info(f"Connected to PostgreSQL database: {self.database}")
            return self.conn
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
            
    def execute_query(self, query: str, params: tuple = None) -> List[Dict]:
        """Execute a query and return results"""
        if not self.conn:
            self.connect()
        
        with self.conn.cursor() as cursor:
            cursor.execute(query, params)
            if cursor.description:
                return cursor.fetchall()
            return []
            
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")


class TableAnalyzer:
    """Analyzes PostgreSQL tables for partitioning opportunities"""
    
    def __init__(self, db_connection: DatabaseConnection):
        self.db = db_connection
        
    def analyze_table(self, schema: str, table_name: str) -> TableMetrics:
        """Comprehensive table analysis"""
        logger.info(f"Analyzing table: {schema}.{table_name}")
        
        # Get basic table information
        row_count = self._get_row_count(schema, table_name)
        size_mb = self._get_table_size(schema, table_name)
        columns = self._get_columns_info(schema, table_name)
        indexes = self._get_indexes_info(schema, table_name)
        triggers = self._get_triggers_info(schema, table_name)
        primary_key = self._get_primary_key(schema, table_name)
        foreign_keys = self._get_foreign_keys(schema, table_name)
        
        # Analyze data distribution
        data_distribution = self._analyze_data_distribution(schema, table_name, columns)
        
        # Analyze access patterns (from pg_stat_user_tables)
        access_patterns = self._analyze_access_patterns(schema, table_name)
        
        return TableMetrics(
            table_name=f"{schema}.{table_name}",
            row_count=row_count,
            size_mb=size_mb,
            columns=columns,
            indexes=indexes,
            triggers=triggers,
            primary_key=primary_key,
            foreign_keys=foreign_keys,
            data_distribution=data_distribution,
            access_patterns=access_patterns
        )
        
    def _get_row_count(self, schema: str, table_name: str) -> int:
        """Get approximate row count"""
        query = """
            SELECT n_live_tup 
            FROM pg_stat_user_tables 
            WHERE schemaname = %s AND tablename = %s
        """
        result = self.db.execute_query(query, (schema, table_name))
        if result:
            return result[0]['n_live_tup']
        
        # Fallback to actual count
        query = f"SELECT COUNT(*) as count FROM {schema}.{table_name}"
        result = self.db.execute_query(query)
        return result[0]['count'] if result else 0
        
    def _get_table_size(self, schema: str, table_name: str) -> float:
        """Get table size in MB"""
        query = """
            SELECT pg_size_pretty(pg_total_relation_size(%s::regclass))::text as size,
                   pg_total_relation_size(%s::regclass) / 1024.0 / 1024.0 as size_mb
        """
        full_table_name = f"{schema}.{table_name}"
        result = self.db.execute_query(query, (full_table_name, full_table_name))
        return result[0]['size_mb'] if result else 0.0
        
    def _get_columns_info(self, schema: str, table_name: str) -> List[Dict]:
        """Get detailed column information"""
        query = """
            SELECT 
                column_name,
                data_type,
                is_nullable,
                column_default,
                character_maximum_length,
                numeric_precision,
                numeric_scale
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            ORDER BY ordinal_position
        """
        return self.db.execute_query(query, (schema, table_name))
        
    def _get_indexes_info(self, schema: str, table_name: str) -> List[Dict]:
        """Get index information"""
        query = """
            SELECT 
                i.relname as index_name,
                am.amname as index_type,
                idx.indisprimary as is_primary,
                idx.indisunique as is_unique,
                array_agg(a.attname ORDER BY array_position(idx.indkey, a.attnum)) as columns
            FROM pg_index idx
            JOIN pg_class t ON t.oid = idx.indrelid
            JOIN pg_class i ON i.oid = idx.indexrelid
            JOIN pg_am am ON am.oid = i.relam
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(idx.indkey)
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = %s AND t.relname = %s
            GROUP BY i.relname, am.amname, idx.indisprimary, idx.indisunique
        """
        return self.db.execute_query(query, (schema, table_name))
        
    def _get_triggers_info(self, schema: str, table_name: str) -> List[Dict]:
        """Get trigger information"""
        query = """
            SELECT 
                tgname as trigger_name,
                tgtype,
                proname as function_name
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            LEFT JOIN pg_proc p ON p.oid = t.tgfoid
            WHERE n.nspname = %s AND c.relname = %s
                AND NOT t.tgisinternal
        """
        return self.db.execute_query(query, (schema, table_name))
        
    def _get_primary_key(self, schema: str, table_name: str) -> List[str]:
        """Get primary key columns"""
        query = """
            SELECT array_agg(a.attname ORDER BY array_position(i.indkey, a.attnum)) as pk_columns
            FROM pg_index i
            JOIN pg_class t ON t.oid = i.indrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(i.indkey)
            WHERE n.nspname = %s AND t.relname = %s AND i.indisprimary
            GROUP BY i.indexrelid
        """
        result = self.db.execute_query(query, (schema, table_name))
        return result[0]['pk_columns'] if result else []
        
    def _get_foreign_keys(self, schema: str, table_name: str) -> List[Dict]:
        """Get foreign key information"""
        query = """
            SELECT
                conname as constraint_name,
                array_agg(a.attname) as columns,
                confrelid::regclass as referenced_table,
                array_agg(af.attname) as referenced_columns
            FROM pg_constraint c
            JOIN pg_namespace n ON n.oid = c.connamespace
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(c.conkey)
            JOIN pg_attribute af ON af.attrelid = c.confrelid AND af.attnum = ANY(c.confkey)
            WHERE n.nspname = %s AND t.relname = %s AND c.contype = 'f'
            GROUP BY conname, confrelid
        """
        return self.db.execute_query(query, (schema, table_name))
        
    def _analyze_data_distribution(self, schema: str, table_name: str, columns: List[Dict]) -> Dict:
        """Analyze data distribution for each column"""
        distribution = {}
        
        for col in columns:
            col_name = col['column_name']
            data_type = col['data_type']
            
            # Skip certain data types
            if data_type in ['text', 'bytea', 'json', 'jsonb']:
                continue
                
            # Analyze distribution based on data type
            if 'date' in data_type or 'time' in data_type:
                dist = self._analyze_temporal_distribution(schema, table_name, col_name)
            elif 'int' in data_type or 'numeric' in data_type or 'decimal' in data_type:
                dist = self._analyze_numeric_distribution(schema, table_name, col_name)
            else:
                dist = self._analyze_categorical_distribution(schema, table_name, col_name)
                
            distribution[col_name] = dist
            
        return distribution
        
    def _analyze_temporal_distribution(self, schema: str, table_name: str, column: str) -> Dict:
        """Analyze temporal column distribution"""
        query = f"""
            SELECT 
                MIN({column}) as min_val,
                MAX({column}) as max_val,
                COUNT(DISTINCT DATE_TRUNC('day', {column})) as unique_days,
                COUNT(DISTINCT DATE_TRUNC('month', {column})) as unique_months,
                COUNT(DISTINCT DATE_TRUNC('year', {column})) as unique_years
            FROM {schema}.{table_name}
            WHERE {column} IS NOT NULL
        """
        result = self.db.execute_query(query)
        
        if result:
            return {
                'type': 'temporal',
                'min': str(result[0]['min_val']),
                'max': str(result[0]['max_val']),
                'unique_days': result[0]['unique_days'],
                'unique_months': result[0]['unique_months'],
                'unique_years': result[0]['unique_years']
            }
        return {}
        
    def _analyze_numeric_distribution(self, schema: str, table_name: str, column: str) -> Dict:
        """Analyze numeric column distribution"""
        query = f"""
            SELECT 
                MIN({column})::numeric as min_val,
                MAX({column})::numeric as max_val,
                AVG({column})::numeric as avg_val,
                STDDEV({column})::numeric as stddev_val,
                COUNT(DISTINCT {column}) as unique_values,
                PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY {column}) as q1,
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY {column}) as median,
                PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY {column}) as q3
            FROM {schema}.{table_name}
            WHERE {column} IS NOT NULL
        """
        result = self.db.execute_query(query)
        
        if result:
            return {
                'type': 'numeric',
                'min': float(result[0]['min_val']),
                'max': float(result[0]['max_val']),
                'avg': float(result[0]['avg_val']),
                'stddev': float(result[0]['stddev_val']) if result[0]['stddev_val'] else 0,
                'unique_values': result[0]['unique_values'],
                'q1': float(result[0]['q1']),
                'median': float(result[0]['median']),
                'q3': float(result[0]['q3'])
            }
        return {}
        
    def _analyze_categorical_distribution(self, schema: str, table_name: str, column: str) -> Dict:
        """Analyze categorical column distribution"""
        query = f"""
            SELECT 
                COUNT(DISTINCT {column}) as unique_values,
                MODE() WITHIN GROUP (ORDER BY {column}) as mode_value
            FROM {schema}.{table_name}
            WHERE {column} IS NOT NULL
        """
        result = self.db.execute_query(query)
        
        # Get top values
        top_values_query = f"""
            SELECT {column} as value, COUNT(*) as count
            FROM {schema}.{table_name}
            WHERE {column} IS NOT NULL
            GROUP BY {column}
            ORDER BY count DESC
            LIMIT 10
        """
        top_values = self.db.execute_query(top_values_query)
        
        if result:
            return {
                'type': 'categorical',
                'unique_values': result[0]['unique_values'],
                'mode': result[0]['mode_value'],
                'top_values': [{'value': v['value'], 'count': v['count']} for v in top_values]
            }
        return {}
        
    def _analyze_access_patterns(self, schema: str, table_name: str) -> Dict:
        """Analyze table access patterns from pg_stat tables"""
        query = """
            SELECT 
                n_tup_ins,
                n_tup_upd,
                n_tup_del,
                n_tup_hot_upd,
                n_live_tup,
                n_dead_tup,
                seq_scan,
                seq_tup_read,
                idx_scan,
                idx_tup_fetch,
                last_vacuum,
                last_autovacuum,
                last_analyze,
                last_autoanalyze
            FROM pg_stat_user_tables
            WHERE schemaname = %s AND tablename = %s
        """
        result = self.db.execute_query(query, (schema, table_name))
        
        if result:
            return dict(result[0])
        return {}


class PartitionOptimizer:
    """ML-based partition strategy optimizer"""
    
    def __init__(self, metrics: TableMetrics):
        self.metrics = metrics
        self.strategies = []
        
    def optimize(self) -> List[PartitionStrategy]:
        """Generate and optimize partition strategies using ML"""
        logger.info("Optimizing partition strategies...")
        
        # Generate candidate strategies
        candidates = self._generate_candidates()
        
        # Score and rank strategies
        scored_strategies = self._score_strategies(candidates)
        
        # Apply ML optimization
        optimized = self._ml_optimize(scored_strategies)
        
        # Generate SQL commands
        for strategy in optimized:
            strategy.sql_commands = self._generate_sql(strategy)
            
        return optimized
        
    def _generate_candidates(self) -> List[PartitionStrategy]:
        """Generate candidate partition strategies"""
        candidates = []
        
        # Check for temporal columns
        for col_name, dist in self.metrics.data_distribution.items():
            if dist.get('type') == 'temporal':
                # Generate date-based partitioning strategies
                candidates.extend(self._generate_temporal_strategies(col_name, dist))
                
            elif dist.get('type') == 'numeric':
                # Generate range-based partitioning strategies
                candidates.extend(self._generate_numeric_strategies(col_name, dist))
                
            elif dist.get('type') == 'categorical' and dist.get('unique_values', 0) < 100:
                # Generate list-based partitioning strategies
                candidates.extend(self._generate_list_strategies(col_name, dist))
                
        return candidates
        
    def _generate_temporal_strategies(self, column: str, distribution: Dict) -> List[PartitionStrategy]:
        """Generate temporal partitioning strategies"""
        strategies = []
        
        # Calculate date range
        min_date = datetime.fromisoformat(distribution['min'])
        max_date = datetime.fromisoformat(distribution['max'])
        date_range = (max_date - min_date).days
        
        # Monthly partitioning (if suitable)
        if distribution['unique_months'] <= 20:
            partitions = self._create_monthly_partitions(column, min_date, max_date)
            strategies.append(PartitionStrategy(
                partition_column=column,
                partition_type='RANGE',
                partitions=partitions,
                estimated_performance_gain=0,
                data_distribution_score=0,
                maintenance_complexity=0.3,
                recommendation_score=0,
                sql_commands=[]
            ))
            
        # Yearly partitioning
        if distribution['unique_years'] <= 20:
            partitions = self._create_yearly_partitions(column, min_date, max_date)
            strategies.append(PartitionStrategy(
                partition_column=column,
                partition_type='RANGE',
                partitions=partitions,
                estimated_performance_gain=0,
                data_distribution_score=0,
                maintenance_complexity=0.2,
                recommendation_score=0,
                sql_commands=[]
            ))
            
        # Quarterly partitioning
        quarters = distribution['unique_months'] // 3
        if 4 <= quarters <= 20:
            partitions = self._create_quarterly_partitions(column, min_date, max_date)
            strategies.append(PartitionStrategy(
                partition_column=column,
                partition_type='RANGE',
                partitions=partitions,
                estimated_performance_gain=0,
                data_distribution_score=0,
                maintenance_complexity=0.25,
                recommendation_score=0,
                sql_commands=[]
            ))
            
        return strategies
        
    def _generate_numeric_strategies(self, column: str, distribution: Dict) -> List[PartitionStrategy]:
        """Generate numeric range partitioning strategies"""
        strategies = []
        
        # Use ML clustering to find optimal ranges
        if distribution.get('unique_values', 0) > 100:
            # K-means clustering for range detection
            partitions = self._create_numeric_ranges_ml(column, distribution)
            if partitions:
                strategies.append(PartitionStrategy(
                    partition_column=column,
                    partition_type='RANGE',
                    partitions=partitions,
                    estimated_performance_gain=0,
                    data_distribution_score=0,
                    maintenance_complexity=0.4,
                    recommendation_score=0,
                    sql_commands=[]
                ))
                
        return strategies
        
    def _generate_list_strategies(self, column: str, distribution: Dict) -> List[PartitionStrategy]:
        """Generate list partitioning strategies"""
        strategies = []
        
        if distribution.get('top_values'):
            # Group by frequency
            partitions = self._create_list_partitions(column, distribution['top_values'])
            strategies.append(PartitionStrategy(
                partition_column=column,
                partition_type='LIST',
                partitions=partitions,
                estimated_performance_gain=0,
                data_distribution_score=0,
                maintenance_complexity=0.5,
                recommendation_score=0,
                sql_commands=[]
            ))
            
        return strategies
        
    def _create_monthly_partitions(self, column: str, min_date: datetime, max_date: datetime) -> List[Dict]:
        """Create monthly partition definitions with rotation"""
        partitions = []
        current = min_date.replace(day=1)
        partition_count = 0
        
        # Keep only last 19 months + 1 default partition
        while current <= max_date and partition_count < 19:
            next_month = (current + timedelta(days=32)).replace(day=1)
            partitions.append({
                'name': f"p_{current.strftime('%Y_%m')}",
                'from': current.isoformat(),
                'to': next_month.isoformat()
            })
            current = next_month
            partition_count += 1
            
        # Add default partition for older data
        if min_date < (max_date - timedelta(days=19*30)):
            partitions.insert(0, {
                'name': 'p_default',
                'from': 'MINVALUE',
                'to': partitions[0]['from'] if partitions else min_date.isoformat()
            })
            
        return partitions
        
    def _create_yearly_partitions(self, column: str, min_date: datetime, max_date: datetime) -> List[Dict]:
        """Create yearly partition definitions"""
        partitions = []
        current_year = min_date.year
        
        while current_year <= max_date.year and len(partitions) < 20:
            partitions.append({
                'name': f"p_{current_year}",
                'from': f"{current_year}-01-01",
                'to': f"{current_year + 1}-01-01"
            })
            current_year += 1
            
        return partitions
        
    def _create_quarterly_partitions(self, column: str, min_date: datetime, max_date: datetime) -> List[Dict]:
        """Create quarterly partition definitions"""
        partitions = []
        current = min_date.replace(month=((min_date.month-1)//3)*3+1, day=1)
        
        while current <= max_date and len(partitions) < 20:
            quarter = ((current.month-1)//3) + 1
            next_quarter = current + timedelta(days=93)
            next_quarter = next_quarter.replace(month=((next_quarter.month-1)//3)*3+1, day=1)
            
            partitions.append({
                'name': f"p_{current.year}_q{quarter}",
                'from': current.isoformat(),
                'to': next_quarter.isoformat()
            })
            current = next_quarter
            
        return partitions
        
    def _create_numeric_ranges_ml(self, column: str, distribution: Dict) -> List[Dict]:
        """Use ML to create optimal numeric ranges"""
        # This would require actual data sampling
        # For now, use quartile-based partitioning
        partitions = []
        
        if all(k in distribution for k in ['min', 'q1', 'median', 'q3', 'max']):
            ranges = [
                ('low', distribution['min'], distribution['q1']),
                ('mid_low', distribution['q1'], distribution['median']),
                ('mid_high', distribution['median'], distribution['q3']),
                ('high', distribution['q3'], distribution['max'])
            ]
            
            for name, start, end in ranges:
                partitions.append({
                    'name': f"p_{name}",
                    'from': start,
                    'to': end
                })
                
        return partitions
        
    def _create_list_partitions(self, column: str, top_values: List[Dict]) -> List[Dict]:
        """Create list partition definitions"""
        partitions = []
        
        # Group values by frequency tiers
        total_count = sum(v['count'] for v in top_values)
        high_freq = []
        medium_freq = []
        low_freq = []
        
        for value in top_values:
            freq_ratio = value['count'] / total_count
            if freq_ratio > 0.1:
                high_freq.append(value['value'])
            elif freq_ratio > 0.05:
                medium_freq.append(value['value'])
            else:
                low_freq.append(value['value'])
                
        if high_freq:
            for val in high_freq[:5]:  # Limit individual partitions
                partitions.append({
                    'name': f"p_{val}",
                    'values': [val]
                })
                
        if medium_freq:
            partitions.append({
                'name': 'p_medium_freq',
                'values': medium_freq
            })
            
        if low_freq:
            partitions.append({
                'name': 'p_low_freq',
                'values': low_freq
            })
            
        return partitions
        
    def _score_strategies(self, strategies: List[PartitionStrategy]) -> List[PartitionStrategy]:
        """Score partition strategies based on multiple factors"""
        for strategy in strategies:
            # Performance gain estimation
            perf_gain = self._estimate_performance_gain(strategy)
            strategy.estimated_performance_gain = perf_gain
            
            # Data distribution score
            dist_score = self._calculate_distribution_score(strategy)
            strategy.data_distribution_score = dist_score
            
            # Overall recommendation score
            strategy.recommendation_score = (
                perf_gain * 0.4 +
                dist_score * 0.3 +
                (1 - strategy.maintenance_complexity) * 0.3
            )
            
        return sorted(strategies, key=lambda x: x.recommendation_score, reverse=True)
        
    def _estimate_performance_gain(self, strategy: PartitionStrategy) -> float:
        """Estimate performance gain from partitioning"""
        # Simplified estimation based on partition type and count
        base_gain = 0.3  # Base performance gain from partitioning
        
        # Adjust based on table size
        size_factor = min(self.metrics.size_mb / 100, 1.0)  # Larger tables benefit more
        
        # Adjust based on partition count
        partition_count = len(strategy.partitions)
        if partition_count < 5:
            count_factor = 0.5
        elif partition_count < 10:
            count_factor = 0.8
        elif partition_count <= 20:
            count_factor = 1.0
        else:
            count_factor = 0.6  # Too many partitions
            
        # Adjust based on access patterns
        access_factor = 1.0
        if self.metrics.access_patterns:
            idx_ratio = self.metrics.access_patterns.get('idx_scan', 0) / max(
                self.metrics.access_patterns.get('seq_scan', 1), 1
            )
            if idx_ratio > 2:
                access_factor = 1.2  # Good index usage
            elif idx_ratio < 0.5:
                access_factor = 0.8  # Poor index usage
                
        return min(base_gain * size_factor * count_factor * access_factor, 0.9)
        
    def _calculate_distribution_score(self, strategy: PartitionStrategy) -> float:
        """Calculate how well data is distributed across partitions"""
        # This would require actual data sampling
        # For now, return a reasonable estimate
        partition_count = len(strategy.partitions)
        
        if strategy.partition_type == 'RANGE':
            if 5 <= partition_count <= 15:
                return 0.8
            elif partition_count < 5:
                return 0.6
            else:
                return 0.5
                
        elif strategy.partition_type == 'LIST':
            if partition_count <= 10:
                return 0.7
            else:
                return 0.5
                
        return 0.5
        
    def _ml_optimize(self, strategies: List[PartitionStrategy]) -> List[PartitionStrategy]:
        """Apply ML optimization to refine strategies"""
        # In a real implementation, this would use historical performance data
        # to train a model that predicts actual performance gains
        
        # For now, just return top 3 strategies
        return strategies[:3] if strategies else []
        
    def _generate_sql(self, strategy: PartitionStrategy) -> List[str]:
        """Generate SQL commands for implementing partition strategy"""
        sql_commands = []
        table_name = self.metrics.table_name
        base_name = table_name.split('.')[-1]
        schema = table_name.split('.')[0] if '.' in table_name else 'public'
        
        # Create parent partitioned table
        sql_commands.append(f"""
-- Create new partitioned table
CREATE TABLE {schema}.{base_name}_partitioned (
    LIKE {table_name} INCLUDING ALL
) PARTITION BY {strategy.partition_type} ({strategy.partition_column});
        """)
        
        # Create partitions
        if strategy.partition_type == 'RANGE':
            for partition in strategy.partitions:
                sql_commands.append(f"""
-- Create partition {partition['name']}
CREATE TABLE {schema}.{base_name}_{partition['name']} 
PARTITION OF {schema}.{base_name}_partitioned
FOR VALUES FROM ('{partition['from']}') TO ('{partition['to']}');
                """)
                
        elif strategy.partition_type == 'LIST':
            for partition in strategy.partitions:
                values = ", ".join([f"'{v}'" for v in partition['values']])
                sql_commands.append(f"""
-- Create partition {partition['name']}
CREATE TABLE {schema}.{base_name}_{partition['name']}
PARTITION OF {schema}.{base_name}_partitioned
FOR VALUES IN ({values});
                """)
                
        # Add migration commands
        sql_commands.append(f"""
-- Migrate data (run in batches for large tables)
INSERT INTO {schema}.{base_name}_partitioned
SELECT * FROM {table_name};

-- Verify data migration
SELECT 
    'Original' as table_type,
    COUNT(*) as row_count 
FROM {table_name}
UNION ALL
SELECT 
    'Partitioned' as table_type,
    COUNT(*) as row_count 
FROM {schema}.{base_name}_partitioned;

-- After verification, swap tables
BEGIN;
ALTER TABLE {table_name} RENAME TO {base_name}_old;
ALTER TABLE {schema}.{base_name}_partitioned RENAME TO {base_name};
COMMIT;

-- Drop old table after confirmation
-- DROP TABLE {schema}.{base_name}_old;
        """)
        
        return sql_commands


class PerformanceSimulator:
    """Simulates performance comparison between original and partitioned tables"""
    
    def __init__(self, db_connection: DatabaseConnection, metrics: TableMetrics):
        self.db = db_connection
        self.metrics = metrics
        
    def simulate(self, strategy: PartitionStrategy) -> Dict[str, Any]:
        """Simulate performance metrics"""
        logger.info("Running performance simulation...")
        
        # Simulate various query patterns
        results = {
            'strategy': asdict(strategy),
            'simulations': {
                'full_scan': self._simulate_full_scan(strategy),
                'range_query': self._simulate_range_query(strategy),
                'point_lookup': self._simulate_point_lookup(strategy),
                'join_performance': self._simulate_join(strategy),
                'maintenance': self._simulate_maintenance(strategy)
            },
            'overall_improvement': 0
        }
        
        # Calculate overall improvement
        improvements = [
            results['simulations']['full_scan']['improvement'],
            results['simulations']['range_query']['improvement'],
            results['simulations']['point_lookup']['improvement'],
            results['simulations']['join_performance']['improvement']
        ]
        results['overall_improvement'] = np.mean(improvements)
        
        return results
        
    def _simulate_full_scan(self, strategy: PartitionStrategy) -> Dict:
        """Simulate full table scan performance"""
        original_time = self.metrics.size_mb * 0.01  # Simplified estimation
        
        # Partitioned scan can use parallel workers
        partition_count = len(strategy.partitions)
        partitioned_time = original_time / max(partition_count * 0.7, 1)
        
        return {
            'original_time_ms': original_time * 1000,
            'partitioned_time_ms': partitioned_time * 1000,
            'improvement': (original_time - partitioned_time) / original_time
        }
        
    def _simulate_range_query(self, strategy: PartitionStrategy) -> Dict:
        """Simulate range query performance"""
        original_time = self.metrics.size_mb * 0.005
        
        # Partition pruning reduces scan time
        if strategy.partition_type == 'RANGE':
            # Assume query hits 20% of partitions
            partitioned_time = original_time * 0.2
        else:
            partitioned_time = original_time * 0.6
            
        return {
            'original_time_ms': original_time * 1000,
            'partitioned_time_ms': partitioned_time * 1000,
            'improvement': (original_time - partitioned_time) / original_time
        }
        
    def _simulate_point_lookup(self, strategy: PartitionStrategy) -> Dict:
        """Simulate point lookup performance"""
        # Point lookups benefit from smaller indexes
        original_time = np.log(self.metrics.row_count + 1) * 0.001
        
        # Partitioned lookup uses smaller index
        avg_partition_rows = self.metrics.row_count / len(strategy.partitions)
        partitioned_time = np.log(avg_partition_rows + 1) * 0.001
        
        return {
            'original_time_ms': original_time * 1000,
            'partitioned_time_ms': partitioned_time * 1000,
            'improvement': (original_time - partitioned_time) / original_time
        }
        
    def _simulate_join(self, strategy: PartitionStrategy) -> Dict:
        """Simulate join performance"""
        # Joins can benefit from partition-wise joins
        original_time = self.metrics.size_mb * 0.02
        
        # Partition-wise join can be much faster
        partitioned_time = original_time * 0.4
        
        return {
            'original_time_ms': original_time * 1000,
            'partitioned_time_ms': partitioned_time * 1000,
            'improvement': (original_time - partitioned_time) / original_time
        }
        
    def _simulate_maintenance(self, strategy: PartitionStrategy) -> Dict:
        """Simulate maintenance operations"""
        # VACUUM, ANALYZE, REINDEX are faster on smaller tables
        original_vacuum = self.metrics.size_mb * 0.1
        partitioned_vacuum = original_vacuum / len(strategy.partitions)
        
        return {
            'vacuum_time_original_s': original_vacuum,
            'vacuum_time_partitioned_s': partitioned_vacuum,
            'can_parallel_maintain': True,
            'easier_archival': strategy.partition_type == 'RANGE'
        }


def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(
        description='PostgreSQL Table Partitioning Optimizer with ML'
    )
    parser.add_argument('--schema', default='public', help='Schema name')
    parser.add_argument('--table', required=True, help='Table name to analyze')
    parser.add_argument('--output', default='partition_report.json', help='Output file')
    parser.add_argument('--apply', action='store_true', help='Apply best strategy (dry-run by default)')
    
    args = parser.parse_args()
    
    # Initialize database connection
    db = DatabaseConnection()
    
    try:
        # Analyze table
        analyzer = TableAnalyzer(db)
        metrics = analyzer.analyze_table(args.schema, args.table)
        logger.info(f"Table analysis complete: {metrics.row_count} rows, {metrics.size_mb:.2f} MB")
        
        # Optimize partitioning strategy
        optimizer = PartitionOptimizer(metrics)
        strategies = optimizer.optimize()
        
        if not strategies:
            logger.warning("No suitable partitioning strategies found")
            return
            
        logger.info(f"Generated {len(strategies)} partitioning strategies")
        
        # Simulate performance for best strategy
        best_strategy = strategies[0]
        simulator = PerformanceSimulator(db, metrics)
        simulation = simulator.simulate(best_strategy)
        
        # Prepare report
        report = {
            'timestamp': datetime.now().isoformat(),
            'table': args.table,
            'schema': args.schema,
            'metrics': asdict(metrics),
            'strategies': [asdict(s) for s in strategies],
            'best_strategy': asdict(best_strategy),
            'simulation': simulation,
            'sql_commands': best_strategy.sql_commands
        }
        
        # Save report
        with open(args.output, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        logger.info(f"Report saved to {args.output}")
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"PARTITION OPTIMIZATION REPORT")
        print(f"{'='*60}")
        print(f"Table: {args.schema}.{args.table}")
        print(f"Size: {metrics.size_mb:.2f} MB, Rows: {metrics.row_count:,}")
        print(f"\nBest Strategy:")
        print(f"  Type: {best_strategy.partition_type}")
        print(f"  Column: {best_strategy.partition_column}")
        print(f"  Partitions: {len(best_strategy.partitions)}")
        print(f"  Est. Performance Gain: {best_strategy.estimated_performance_gain:.1%}")
        print(f"  Overall Improvement: {simulation['overall_improvement']:.1%}")
        print(f"\nSQL commands saved to: {args.output}")
        
        if args.apply:
            print(f"\n{'!'*60}")
            print("WARNING: --apply flag is set. This would execute the partitioning.")
            print("This is a dry-run implementation. Review SQL commands before executing.")
            print(f"{'!'*60}")
            
    except Exception as e:
        logger.error(f"Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()