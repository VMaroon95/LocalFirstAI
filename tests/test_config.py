"""Tests for configuration management."""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch, mock_open

from localfirst.config import (
    Config,
    get_app_dir,
    get_data_dir,
    get_config_dir,
    get_config_file,
    get_models_dir,
    get_plugins_dir,
    get_config,
    reload_config,
)


class TestConfig:
    """Test suite for Config class."""

    def test_config_defaults(self):
        """Test that Config initializes with correct defaults."""
        config = Config()
        
        assert config.lemonade_host == "localhost"
        assert config.lemonade_port == 8080
        assert config.lemonade_api_key is None
        assert config.default_model == "gemma-4-e4b"
        assert config.fallback_model == "gemma-4-e2b"
        assert config.full_model == "gemma-4-31b"
        assert config.max_turns == 20
        assert config.temperature == 0.7
        assert config.max_tokens == 2048
        assert config.network_monitoring is True
        assert config.data_retention_days == 30
        assert config.audit_mode is False
        assert config.dashboard_host == "localhost"
        assert config.dashboard_port == 8000

    def test_lemonade_base_url_property(self):
        """Test that lemonade_base_url property works correctly."""
        config = Config()
        assert config.lemonade_base_url == "http://localhost:8080"
        
        config.lemonade_host = "127.0.0.1"
        config.lemonade_port = 9090
        assert config.lemonade_base_url == "http://127.0.0.1:9090"

    def test_config_save_and_load(self):
        """Test saving and loading configuration."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            config_path = Path(tmp_dir) / "config.json"
            
            # Create a config with non-default values
            original_config = Config(
                lemonade_host="custom-host",
                lemonade_port=9999,
                temperature=0.5,
                max_tokens=4096,
                audit_mode=True
            )
            
            # Save config
            original_config.save(config_path)
            assert config_path.exists()
            
            # Load config
            loaded_config = Config.load(config_path)
            
            # Verify loaded config matches original
            assert loaded_config.lemonade_host == "custom-host"
            assert loaded_config.lemonade_port == 9999
            assert loaded_config.temperature == 0.5
            assert loaded_config.max_tokens == 4096
            assert loaded_config.audit_mode is True

    def test_config_load_nonexistent_file(self):
        """Test loading config from nonexistent file returns defaults."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            nonexistent_path = Path(tmp_dir) / "nonexistent.json"
            
            config = Config.load(nonexistent_path)
            
            # Should return default config
            assert config.lemonade_host == "localhost"
            assert config.lemonade_port == 8080
            
            # Should create the file
            assert nonexistent_path.exists()

    def test_config_load_invalid_json(self):
        """Test loading config with invalid JSON returns defaults."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            invalid_config_path = Path(tmp_dir) / "invalid.json"
            
            # Write invalid JSON
            with open(invalid_config_path, 'w') as f:
                f.write("{ invalid json }")
            
            config = Config.load(invalid_config_path)
            
            # Should return default config
            assert config.lemonade_host == "localhost"
            assert config.lemonade_port == 8080

    def test_config_save_creates_directory(self):
        """Test that saving config creates parent directory if it doesn't exist."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            nested_path = Path(tmp_dir) / "nested" / "config" / "config.json"
            
            config = Config()
            config.save(nested_path)
            
            assert nested_path.exists()
            assert nested_path.parent.exists()


class TestConfigDirectories:
    """Test suite for configuration directory functions."""

    @patch('os.name', 'nt')  # Windows
    @patch.dict('os.environ', {'APPDATA': 'C:\\Users\\Test\\AppData\\Roaming'})
    def test_get_app_dir_windows(self):
        """Test app directory on Windows."""
        with patch('pathlib.Path.expanduser', return_value=Path('C:/Users/Test/AppData/Roaming')):
            app_dir = get_app_dir()
            assert str(app_dir) == "C:\\Users\\Test\\AppData\\Roaming"

    @patch('os.name', 'posix')  # Unix/Linux/macOS
    @patch.dict('os.environ', {'XDG_DATA_HOME': '/home/user/.local/share'}, clear=True)
    def test_get_app_dir_unix_with_xdg(self):
        """Test app directory on Unix with XDG_DATA_HOME set."""
        with patch('pathlib.Path.expanduser', return_value=Path('/home/user/.local/share')):
            app_dir = get_app_dir()
            assert str(app_dir) == "/home/user/.local/share"

    @patch('os.name', 'posix')
    def test_get_app_dir_unix_default(self):
        """Test app directory on Unix with default location."""
        with patch.dict('os.environ', {}, clear=True):
            with patch('pathlib.Path.expanduser') as mock_expand:
                mock_expand.return_value = Path('/home/user/.localfirst')
                app_dir = get_app_dir()
                mock_expand.assert_called_once()

    def test_directory_functions(self):
        """Test that directory functions return correct subdirectories."""
        with patch('localfirst.config.get_app_dir') as mock_app_dir:
            mock_app_dir.return_value = Path('/test/app')
            
            assert get_data_dir() == Path('/test/app/data')
            assert get_config_dir() == Path('/test/app/config')
            assert get_config_file() == Path('/test/app/config/config.json')
            assert get_models_dir() == Path('/test/app/models')
            assert get_plugins_dir() == Path('/test/app/plugins')


class TestGlobalConfig:
    """Test suite for global configuration management."""

    def test_get_config_singleton(self):
        """Test that get_config returns the same instance."""
        with patch('localfirst.config.Config.load') as mock_load:
            mock_load.return_value = Config(lemonade_host="test-host")
            
            # Reset global config
            import localfirst.config
            localfirst.config._config = None
            
            config1 = get_config()
            config2 = get_config()
            
            # Should return the same instance
            assert config1 is config2
            assert config1.lemonade_host == "test-host"
            
            # Config.load should only be called once
            mock_load.assert_called_once()

    def test_reload_config(self):
        """Test that reload_config forces a reload."""
        with patch('localfirst.config.Config.load') as mock_load:
            mock_load.side_effect = [
                Config(lemonade_host="first-load"),
                Config(lemonade_host="second-load")
            ]
            
            # Reset global config
            import localfirst.config
            localfirst.config._config = None
            
            config1 = get_config()
            assert config1.lemonade_host == "first-load"
            
            config2 = reload_config()
            assert config2.lemonade_host == "second-load"
            
            # Config.load should be called twice
            assert mock_load.call_count == 2


if __name__ == "__main__":
    pytest.main([__file__])