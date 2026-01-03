"""
Configuration Management
Handles loading and accessing configuration from YAML file
"""

import yaml
import os
from pathlib import Path
from typing import Any, Dict


class Config:
    """Configuration manager for the arbitrage system"""

    def __init__(self, config_path: str = 'config/config.yaml'):
        """
        Initialize configuration from YAML file

        Args:
            config_path: Path to config.yaml file
        """
        self.config_path = config_path
        self._config = self._load_config()
        self._load_env_overrides()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        config_file = Path(self.config_path)

        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")

        with open(config_file, 'r') as f:
            return yaml.safe_load(f)

    def _load_env_overrides(self):
        """Override config with environment variables if present"""
        # Kalshi credentials from env
        if os.getenv('KALSHI_EMAIL'):
            self._config['api']['kalshi']['email'] = os.getenv('KALSHI_EMAIL')
        if os.getenv('KALSHI_PASSWORD'):
            self._config['api']['kalshi']['password'] = os.getenv('KALSHI_PASSWORD')

        # Discord webhook from env
        if os.getenv('DISCORD_WEBHOOK_URL'):
            self._config['alerts']['discord']['webhook_url'] = os.getenv('DISCORD_WEBHOOK_URL')

    def __getitem__(self, key: str) -> Any:
        """Allow dict-style access: config['api']"""
        return self._config[key]

    def get(self, key: str, default: Any = None) -> Any:
        """Get config value with default"""
        return self._config.get(key, default)

    @property
    def api(self) -> Dict[str, Any]:
        """Get API configuration"""
        return self._config['api']

    @property
    def scanning(self) -> Dict[str, Any]:
        """Get scanning configuration"""
        return self._config['scanning']

    @property
    def matching(self) -> Dict[str, Any]:
        """Get matching configuration"""
        return self._config['matching']

    @property
    def arbitrage(self) -> Dict[str, Any]:
        """Get arbitrage configuration"""
        return self._config['arbitrage']

    @property
    def alerts(self) -> Dict[str, Any]:
        """Get alerts configuration"""
        return self._config['alerts']

    @property
    def database(self) -> Dict[str, Any]:
        """Get database configuration"""
        return self._config['database']

    @property
    def logging(self) -> Dict[str, Any]:
        """Get logging configuration"""
        return self._config['logging']
