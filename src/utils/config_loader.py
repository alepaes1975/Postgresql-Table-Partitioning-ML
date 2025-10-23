"""
Carregador de configurações
"""

import yaml
from typing import Dict, Any
from pathlib import Path
from loguru import logger


class ConfigLoader:
    """
    Carrega e valida configurações do sistema.
    """

    @staticmethod
    def load_config(config_path: str) -> Dict[str, Any]:
        """
        Carrega arquivo de configuração YAML.

        Args:
            config_path: Caminho para o arquivo de configuração

        Returns:
            Dicionário com configurações

        Raises:
            FileNotFoundError: Se arquivo não existe
            ValueError: Se configuração inválida
        """
        path = Path(config_path)

        if not path.exists():
            raise FileNotFoundError(f"Arquivo de configuração não encontrado: {config_path}")

        with open(path, 'r') as f:
            config = yaml.safe_load(f)

        # Valida configurações obrigatórias
        ConfigLoader._validate_config(config)

        logger.info(f"Configuração carregada de {config_path}")
        return config

    @staticmethod
    def _validate_config(config: Dict[str, Any]):
        """Valida se configuração possui campos obrigatórios."""
        required_fields = ['database']

        for field in required_fields:
            if field not in config:
                raise ValueError(f"Campo obrigatório ausente: {field}")

        # Valida configuração de banco
        db_config = config['database']
        required_db_fields = ['host', 'port', 'database', 'user', 'password']

        for field in required_db_fields:
            if field not in db_config:
                raise ValueError(f"Campo de banco obrigatório ausente: {field}")
