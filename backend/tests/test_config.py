import pytest
import os
import json
from unittest.mock import patch, mock_open
from backend.app.config import Settings, CONFIG_FILE_PATH

# Fixture to provide a clean settings instance for each test
@pytest.fixture
def clean_settings():
    # Ensure the config file doesn't exist before each test
    if os.path.exists(CONFIG_FILE_PATH):
        os.remove(CONFIG_FILE_PATH)
    return Settings()

# Test _load_config_value for default behavior
def test_load_config_value_default(clean_settings):
    value = clean_settings._load_config_value("non_existent_key", "default_val")
    assert value == "default_val"

# Test _load_config_value with config file present
def test_load_config_value_from_file(clean_settings):
    test_config_data = {"backend_host": "192.168.1.1", "backend_port": 9000, "allow_mock_fallback": True}
    os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
    with open(CONFIG_FILE_PATH, "w") as f:
        json.dump(test_config_data, f)

    settings = clean_settings
    assert settings._load_config_value("backend_host", "0.0.0.0") == "192.168.1.1"
    assert settings._load_config_value("backend_port", 8001) == 9000
    assert settings._load_config_value("allow_mock_fallback", False) == True

# Test _load_config_value with environment variable override
def test_load_config_value_env_override(clean_settings):
    with patch.dict(os.environ, {"BACKEND_HOST": "10.0.0.1", "BACKEND_PORT": "9001", "ALLOW_MOCK_FALLBACK": "true"}):
        settings = clean_settings
        assert settings._load_config_value("backend_host", "0.0.0.0") == "10.0.0.1"
        assert settings._load_config_value("backend_port", 8001) == 9001
        assert settings._load_config_value("allow_mock_fallback", False) == True

# Test _load_config_value with malformed config file
def test_load_config_value_malformed_file(clean_settings):
    os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
    with open(CONFIG_FILE_PATH, "w") as f:
        f.write("{\"malformed")
    
    settings = clean_settings
    with patch("builtins.print") as mock_print:
        value = settings._load_config_value("backend_port", 8001)
        assert value == 8001
        mock_print.assert_called_with(f"Warning: Error decoding {CONFIG_FILE_PATH}. Using default for backend_port.")

# Test save_config_value method
def test_save_config_value(clean_settings):
    settings = clean_settings
    settings.save_config_value("test_key", "test_value")
    
    with open(CONFIG_FILE_PATH, "r") as f:
        config_data = json.load(f)
        assert config_data["test_key"] == "test_value"

    settings.save_config_value("another_key", 123)
    with open(CONFIG_FILE_PATH, "r") as f:
        config_data = json.load(f)
        assert config_data["test_key"] == "test_value"
        assert config_data["another_key"] == 123

# Test initial config file creation if it doesn't exist
def test_initial_config_file_creation(clean_settings):
    settings = clean_settings
    # Access a setting to trigger file creation
    settings._load_config_value("backend_port", 8001)
    assert os.path.exists(CONFIG_FILE_PATH)
    with open(CONFIG_FILE_PATH, "r") as f:
        config_data = json.load(f)
        assert config_data["backend_port"] == 8001
        assert config_data["backend_host"] == "127.0.0.1"
