from abc import ABC, abstractmethod
from typing import Dict, Any, List
from datetime import datetime
from backend.app.config import DBProfile

class DatabaseMonitor(ABC):
    """
    Abstract base class for all database collectors.
    Defines the contract for telemetry collection and engine-specific polling.
    """
    def __init__(self, profile: DBProfile):
        self.profile = profile

    @abstractmethod
    async def ping(self) -> bool:
        """
        Pings the target database engine to verify connection health.
        Returns True if reachable, False otherwise.
        """
        pass

    @abstractmethod
    async def collect_metrics(self) -> Dict[str, Any]:
        """
        Collects real-time engine metrics including:
        - cpu_utilization
        - memory_pct
        - active_connections
        - buffer_cache_hit_ratio
        - page_life_expectancy

        Returns a dictionary containing these fields.
        """
        pass

    @abstractmethod
    async def collect_expensive_queries(self) -> List[Dict[str, Any]]:
        """
        Retrieves a list of resource-intensive queries executed on the database instance.
        Each entry must contain:
        - timestamp (ISO 8601 string)
        - profile_id (str)
        - execution_count (int)
        - cpu_time_ms (int)
        - logical_reads (int)
        - query_text (str)
        """
        pass

    @abstractmethod
    def generate_mock_metrics(self) -> Dict[str, Any]:
        """
        Generates realistic, fluctuating mock metrics for the specific engine.
        Used as a fallback when the target engine is unreachable.
        """
        pass

    @abstractmethod
    def generate_mock_expensive_queries(self) -> List[Dict[str, Any]]:
        """
        Generates realistic mock expensive queries for the specific engine.
        Used as a fallback when the target engine is unreachable.
        """
        pass
