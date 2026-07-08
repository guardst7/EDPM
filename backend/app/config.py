import os
import json
from typing import Dict, List, Optional
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Define the path to the centralized configuration file
CONFIG_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "settings.json")

class DBProfile(BaseModel):
    """
    Database profile model defining connection parameters for a target instance.
    """
    id: str
    name: str
    engine: str  # "mysql", "postgres", or "mssql"
    host: str
    port: int
    username: str
    password: str
    status: Optional[str] = "ONLINE"

class Settings(BaseSettings):
    """
    Centralized system configuration settings loaded from environment variables or .env file.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Load from config file, allowing env var override
    HOST: str = Field(default_factory=lambda: Settings._load_config_value("backend_host", "0.0.0.0"))
    PORT: int = Field(default_factory=lambda: Settings._load_config_value("backend_port", 8001))
    ALLOW_MOCK_FALLBACK: bool = Field(default_factory=lambda: Settings._load_config_value("allow_mock_fallback", False))
    METRIC_FRESHNESS_THRESHOLD_SECONDS: int = Field(default_factory=lambda: Settings._load_config_value("metric_freshness_threshold_seconds", 30)) # Default to 30 seconds

    # Existing settings...
    DEBUG_MODE: bool = True
    STORAGE_DIRECTORY: str = "./data/metrics"
    RETENTION_DAYS: int = 7
    SECRET_KEY: str = "change_this_to_a_secure_random_string_in_production"

    @property
    def profiles_file_path(self) -> str:
        """
        Returns the absolute path to the profiles storage file.
        """
        return os.path.join(self.STORAGE_DIRECTORY, "profiles.json")

    @staticmethod
    def _load_config_value(key: str, default: Any) -> Any:
        """Helper to load a specific setting from the config file."""
        # First, try to load from environment variables as they take precedence
        env_var = os.environ.get(key.upper()) # Assuming env vars are uppercase
        if env_var is not None: 
            # Attempt to convert to appropriate type, else fallback
            if isinstance(default, bool):
                return env_var.lower() == "true"
            elif isinstance(default, int):
                try: return int(env_var)
                except ValueError: pass
            return env_var

        if not os.path.exists(CONFIG_FILE_PATH):
            # Create default config file if it doesn\"t exist
            os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
            with open(CONFIG_FILE_PATH, "w", encoding="utf-8") as f:
                json.dump({
                    "backend_host": "127.0.0.1",
                    "backend_port": 8001,
                    "allow_mock_fallback": False,
                    "frontend_host": "127.0.0.1",
                    "frontend_port": 5173,
                    "metric_freshness_threshold_seconds": 30 # Add new default here
                }, f, indent=4)
            return default
        try:
            with open(CONFIG_FILE_PATH, "r", encoding="utf-8") as f:
                config_data = json.load(f)
                return config_data.get(key, default)
        except json.JSONDecodeError:
            print(f"Warning: Error decoding {CONFIG_FILE_PATH}. Using default for {key}.")
            return default

    def save_config_value(self, key: str, value: Any) -> None:
        """Helper to save a specific setting to the config file."""
        os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
        config_data = {} 
        if os.path.exists(CONFIG_FILE_PATH):
            try:
                with open(CONFIG_FILE_PATH, "r", encoding="utf-8") as f:
                    config_data = json.load(f)
            except json.JSONDecodeError:
                pass # Will overwrite with new data if corrupt
        config_data[key] = value
        with open(CONFIG_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4)

    def ensure_storage_dirs(self) -> None:
        """
        Ensures that storage directories exist on the filesystem.
        """
        os.makedirs(self.STORAGE_DIRECTORY, exist_ok=True)

    def load_profiles(self) -> Dict[str, DBProfile]:
        """
        Loads database connection profiles from flat-file JSON storage.
        If the storage does not exist, returns default initial mock profiles.
        """
        self.ensure_storage_dirs()
        path = self.profiles_file_path
        
        if not os.path.exists(path):
            # Seed default profiles for demonstration/initial phase
            default_profiles = {
                "srv_mysql_prod_01": {
                    "id": "srv_mysql_prod_01",
                    "name": "Production MySQL Cluster",
                    "engine": "mysql",
                    "host": "127.0.0.1",
                    "port": 3306,
                    "username": "edpm_monitor",
                    "password": "mysql_secret_password",
                    "status": "ONLINE"
                },
                "srv_postgres_prod_01": {
                    "id": "srv_postgres_prod_01",
                    "name": "Production Postgres Primary",
                    "engine": "postgres",
                    "host": "127.0.0.1",
                    "port": 5432,
                    "username": "edpm_monitor",
                    "password": "postgres_secret_password",
                    "status": "ONLINE"
                },
                "srv_mssql_prod_01": {
                    "id": "srv_mssql_prod_01",
                    "name": "Production Core MS SQL",
                    "engine": "mssql",
                    "host": "127.0.0.1",
                    "port": 1433,
                    "username": "edpm_monitor",
                    "password": "mssql_secret_password",
                    "status": "ONLINE"
                }
            }
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(default_profiles, f, indent=4)
            except Exception as e:
                # Fallback in case of write permission issues, though ensure_storage_dirs should handle it
                print(f"Warning: Failed to write default profiles to {path}: {e}")
                return {k: DBProfile(**v) for k, v in default_profiles.items()}

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {k: DBProfile(**v) for k, v in data.items()}
        except Exception as e:
            print(f"Error loading profiles from {path}: {e}. Returning empty dict.")
            return {}

    def save_profile(self, profile: DBProfile) -> None:
        """
        Saves or overrides a database connection profile.
        """
        self.ensure_storage_dirs()
        profiles = self.load_profiles()
        profiles[profile.id] = profile
        
        # Serialize back to JSON
        serializable_data = {k: v.model_dump() for k, v in profiles.items()}
        with open(self.profiles_file_path, "w", encoding="utf-8") as f:
            json.dump(serializable_data, f, indent=4)

    def delete_profile(self, profile_id: str) -> bool:
        """
        Deletes a database connection profile by ID.
        Returns True if deleted, False if not found.
        """
        self.ensure_storage_dirs()
        profiles = self.load_profiles()
        if profile_id in profiles:
            del profiles[profile_id]
            serializable_data = {k: v.model_dump() for k, v in profiles.items()}
            with open(self.profiles_file_path, "w", encoding="utf-8") as f:
                json.dump(serializable_data, f, indent=4)
            return True
        return False

# Export a global settings instance
settings = Settings()
