import os
import json
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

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

    PORT: int = 8000
    HOST: str = "0.0.0.0"
    DEBUG_MODE: bool = True
    STORAGE_DIRECTORY: str = "./data/metrics"
    RETENTION_DAYS: int = 7
    ALLOW_MOCK_FALLBACK: bool = False
    SECRET_KEY: str = "change_this_to_a_secure_random_string_in_production"

    @property
    def profiles_file_path(self) -> str:
        """
        Returns the absolute path to the profiles storage file.
        """
        return os.path.join(self.STORAGE_DIRECTORY, "profiles.json")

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
