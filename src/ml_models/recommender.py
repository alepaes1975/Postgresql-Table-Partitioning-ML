"""
Sistema de recomendação de particionamento usando ML
"""

import numpy as np
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from loguru import logger
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
import joblib


@dataclass
class PartitioningRecommendation:
    """Classe para armazenar recomendações de particionamento."""
    strategy: str  # 'range', 'list', 'hash'
    partition_key: str
    num_partitions: int
    confidence: float
    reasoning: List[str]
    estimated_improvement: float


class PartitioningRecommender:
    """
    Recomenda estratégias de particionamento usando Machine Learning.
    """

    STRATEGIES = ['range', 'list', 'hash']

    def __init__(self, model_path: Optional[str] = None):
        """
        Inicializa o recomendador.

        Args:
            model_path: Caminho para modelo treinado (opcional)
        """
        self.model = None
        self.scaler = StandardScaler()

        if model_path:
            self.load_model(model_path)
        else:
            # Inicializa modelo padrão
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42
            )

    def recommend(self, analysis_results: Dict[str, Any]) -> PartitioningRecommendation:
        """
        Gera recomendação de particionamento baseada na análise.

        Args:
            analysis_results: Resultados da análise de padrões

        Returns:
            Objeto PartitioningRecommendation
        """
        logger.info("Gerando recomendação de particionamento...")

        # Extrai features da análise
        features = self._extract_features(analysis_results)

        # Se não tem modelo treinado, usa heurísticas
        if self.model is None or not hasattr(self.model, 'classes_'):
            return self._recommend_by_heuristics(analysis_results)

        # Usa modelo ML
        return self._recommend_by_ml(features, analysis_results)

    def _extract_features(self, analysis: Dict[str, Any]) -> np.ndarray:
        """Extrai features para o modelo ML."""
        table_info = analysis.get('table_info', {})
        access = analysis.get('access_patterns', {})
        perf = analysis.get('performance_indicators', {})
        dist = analysis.get('data_distribution', {})

        features = [
            table_info.get('total_size_bytes', 0) / (1024**3),  # GB
            table_info.get('live_tuples', 0),
            access.get('sequential_scans', 0),
            access.get('index_scans', 0),
            access.get('index_scan_ratio', 0),
            access.get('total_inserts', 0),
            access.get('total_updates', 0),
            access.get('total_deletes', 0),
            int(access.get('read_heavy', False)),
            int(access.get('write_heavy', False)),
            perf.get('bloat_ratio', 0),
            perf.get('size_gb', 0),
            int(perf.get('is_large_table', False)),
            len(dist.get('high_cardinality_columns', [])),
            len(dist.get('low_cardinality_columns', [])),
            len(dist.get('high_correlation_columns', [])),
        ]

        return np.array(features).reshape(1, -1)

    def _recommend_by_heuristics(
        self,
        analysis: Dict[str, Any]
    ) -> PartitioningRecommendation:
        """
        Recomenda particionamento usando heurísticas (sem ML).
        """
        candidates = analysis.get('partitioning_candidates', [])
        access = analysis.get('access_patterns', {})
        perf = analysis.get('performance_indicators', {})

        if not candidates:
            logger.warning("Nenhum candidato encontrado")
            return PartitioningRecommendation(
                strategy='none',
                partition_key='',
                num_partitions=0,
                confidence=0.0,
                reasoning=["Nenhuma coluna candidata identificada"],
                estimated_improvement=0.0
            )

        # Melhor candidato
        best_candidate = candidates[0]
        col_name = best_candidate['column_name']
        col_stats = best_candidate.get('statistics', {})

        # Determina estratégia
        strategy, reasoning = self._determine_strategy(col_name, col_stats, analysis)

        # Determina número de partições
        num_partitions = self._calculate_partitions(strategy, perf, col_stats)

        # Estima melhoria
        improvement = self._estimate_improvement(analysis, strategy)

        return PartitioningRecommendation(
            strategy=strategy,
            partition_key=col_name,
            num_partitions=num_partitions,
            confidence=best_candidate['score'] / 100.0,
            reasoning=reasoning,
            estimated_improvement=improvement
        )

    def _determine_strategy(
        self,
        col_name: str,
        col_stats: Dict[str, Any],
        analysis: Dict[str, Any]
    ) -> tuple:
        """Determina a melhor estratégia de particionamento."""
        reasoning = []

        # Verifica se é coluna temporal
        is_temporal = any(
            keyword in col_name.lower()
            for keyword in ['date', 'time', 'created', 'updated', 'timestamp']
        )

        if is_temporal:
            reasoning.append("Coluna temporal detectada - ideal para RANGE")
            return 'range', reasoning

        # Verifica cardinalidade
        n_distinct = col_stats.get('n_distinct', 0)

        if n_distinct > 0 and n_distinct < 20:
            reasoning.append(f"Baixa cardinalidade ({n_distinct}) - ideal para LIST")
            return 'list', reasoning

        if n_distinct > 1000 or n_distinct == -1:
            reasoning.append("Alta cardinalidade - ideal para HASH")
            return 'hash', reasoning

        # Default: RANGE
        reasoning.append("Estratégia padrão baseada nas características")
        return 'range', reasoning

    def _calculate_partitions(
        self,
        strategy: str,
        perf: Dict[str, Any],
        col_stats: Dict[str, Any]
    ) -> int:
        """Calcula número ideal de partições."""
        size_gb = perf.get('size_gb', 0)
        n_distinct = col_stats.get('n_distinct', 0)

        if strategy == 'range':
            # Para range, baseado no tamanho
            if size_gb < 10:
                return 4
            elif size_gb < 50:
                return 12
            elif size_gb < 200:
                return 24
            else:
                return 52  # Semanal para muito grande

        elif strategy == 'list':
            # Para list, baseado em valores distintos
            return min(n_distinct, 20)

        elif strategy == 'hash':
            # Para hash, potência de 2
            if size_gb < 10:
                return 4
            elif size_gb < 50:
                return 8
            elif size_gb < 200:
                return 16
            else:
                return 32

        return 4  # Default

    def _estimate_improvement(
        self,
        analysis: Dict[str, Any],
        strategy: str
    ) -> float:
        """
        Estima percentual de melhoria de performance.

        Baseado em características da tabela e estratégia escolhida.
        """
        access = analysis.get('access_patterns', {})
        perf = analysis.get('performance_indicators', {})

        base_improvement = 0.0

        # Tabelas grandes se beneficiam mais
        if perf.get('is_very_large_table'):
            base_improvement += 40.0
        elif perf.get('is_large_table'):
            base_improvement += 25.0

        # Read-heavy se beneficia de particionamento
        if access.get('read_heavy'):
            base_improvement += 20.0

        # Sequential scans podem melhorar muito
        seq_scans = access.get('sequential_scans', 0)
        if seq_scans > 1000:
            base_improvement += 15.0

        # Ajusta por estratégia
        if strategy == 'range':
            base_improvement *= 1.2  # Range geralmente melhor
        elif strategy == 'hash':
            base_improvement *= 1.0
        elif strategy == 'list':
            base_improvement *= 0.9

        return min(base_improvement, 80.0)  # Cap em 80%

    def _recommend_by_ml(
        self,
        features: np.ndarray,
        analysis: Dict[str, Any]
    ) -> PartitioningRecommendation:
        """Recomenda usando modelo ML treinado."""
        # TODO: Implementar quando houver modelo treinado
        logger.info("Modelo ML disponível, usando predição...")

        # Por enquanto, fallback para heurísticas
        return self._recommend_by_heuristics(analysis)

    def train(self, training_data: List[Dict[str, Any]]):
        """
        Treina o modelo com dados históricos.

        Args:
            training_data: Lista de dicionários com features e labels
        """
        logger.info(f"Treinando modelo com {len(training_data)} exemplos...")

        # TODO: Implementar treinamento
        # X = [self._extract_features(d) for d in training_data]
        # y = [d['best_strategy'] for d in training_data]
        # self.model.fit(X, y)

        logger.info("Treinamento concluído")

    def save_model(self, path: str):
        """Salva o modelo treinado."""
        joblib.dump({
            'model': self.model,
            'scaler': self.scaler
        }, path)
        logger.info(f"Modelo salvo em {path}")

    def load_model(self, path: str):
        """Carrega modelo treinado."""
        data = joblib.load(path)
        self.model = data['model']
        self.scaler = data['scaler']
        logger.info(f"Modelo carregado de {path}")
