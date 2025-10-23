"""
PostgreSQL Table Partitioning ML
Sistema inteligente de recomendação de particionamento usando Machine Learning
"""

__version__ = "0.1.0"
__author__ = "alepaes1975"

from src.data_collector import MetricsCollector
from src.analyzer import PatternAnalyzer
from src.ml_models import PartitioningRecommender
from src.partitioning import PartitionManager

__all__ = [
    "MetricsCollector",
    "PatternAnalyzer",
    "PartitioningRecommender",
    "PartitionManager",
]
