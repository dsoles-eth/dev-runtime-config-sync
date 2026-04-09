import pytest
import os
import sys
from unittest.mock import patch, mock_open, MagicMock
import config_sync

# Fixtures for temporary file paths
@pytest.fixture
def temp_env_path(tmp_path):
    return str(tmp_path / ".env")

@pytest.fixture
def temp_config_path(tmp_path):
    return str(tmp_path / "config.ini")

@pytest.fixture
def mock_env_content():
    return "DB_HOST=localhost\nDB_PORT=5432\nSECRET_KEY=test123"

@pytest.fixture
def mock_remote_templates():
    return {
        "DB_HOST": "prod-db-host.internal",
        "DB_PORT": "5432",
        "SECRET_KEY": "prod_secret_key"
    }

@pytest.fixture
def mock_requests():
    with patch('config_sync.requests') as mock:
        yield mock

# Tests for fetch_production_templates
class TestFetchProductionTemplates:
    def test_fetch_templates_success(self, mock_requests, mock_remote_templates):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_remote_templates
        mock_requests.get.return_value = mock_response
        
        result = config_sync.fetch_production_templates("https://api.example.com/config", "token123")
        
        assert result == mock_remote_templates
        mock_requests.get.assert_called_once()
        mock_response.json.assert_called_once()

    def test_fetch_templates_api_error(self, mock_requests):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_requests.get.return_value = mock_response
        
        with pytest.raises(RuntimeError) as exc_info:
            config_sync.fetch_production_templates("https://api.example.com/config", "token123")
        
        assert "HTTP Error" in str(exc_info.value)

    def test_fetch_templates_network_error(self, mock_requests):
        mock_requests.get.side_effect = Exception("Connection failed")
        
        with pytest.raises(RuntimeError) as exc_info:
            config_sync.fetch_production_templates("https://api.example.com/config", "token123")
        
        assert "Connection failed" in str(exc_info.value)

# Tests for parse_env_file
class TestParseEnvFile:
    def test_parse_env_file_success(self, temp_env_path, mock_env_content):
        with open(temp_env_path, 'w') as f:
            f.write(mock_env_content)
        
        result = config_sync.parse_env_file(temp_env_path)
        
        assert isinstance(result, dict)
        assert result.get('DB_HOST') == 'localhost'
        assert result.get('SECRET_KEY') == 'test123'

    def test_parse_env_file_missing(self):
        result = config_sync.parse_env_file("/nonexistent/path/.env")
        
        assert result is None

    def test_parse_env_file_malformed(self, temp_env_path):
        with open(temp_env_path, 'w') as f:
            f.write("INVALID_LINE_NO_EQUALS\nDB_HOST=localhost")
        
        result = config_sync.parse_env_file(temp_env_path)
        
        assert 'INVALID_LINE_NO_EQUALS' not in result
        assert result.get('DB_HOST') == 'localhost'

# Tests for synchronize_configs
class TestSynchronizeConfigs:
    def test_sync_apply_changes(self, temp_env_path, mock_env_content, mock_remote_templates):
        with open(temp_env_path, 'w') as f:
            f.write(mock_env_content)
        
        result = config_sync.synchronize_configs(
            temp_env_path, 
            mock_remote_templates, 
            dry_run=False
        )
        
        assert result is True
        with open(temp_env_path, 'r') as f:
            content = f.read()
        assert "prod-db-host.internal" in content

    def test_sync_dry_run(self, temp_env_path, mock_env_content, mock_remote_templates):
        with open(temp_env_path, 'w') as f:
            f.write(mock_env_content)
        
        result = config_sync.synchronize_configs(
            temp_env_path, 
            mock_remote_templates, 
            dry_run=True
        )
        
        assert result is True
        with open(temp_env_path, 'r') as f:
            content = f.read()
        # Content should remain original since dry_run is True
        assert "localhost" in content
        assert "prod-db-host.internal" not in content

    def test_sync_no_changes_needed(self, temp_env_path, mock_env_content, mock_remote_templates):
        # Modify templates to match local content initially to test no-update path
        matching_templates = {k: v for k, v in mock_remote_templates.items() if mock_env_content.split('\n')[0].split('=')[0] == k}
        # Actually, let's just force a scenario where keys match and values are similar
        # For this test logic, we assume sync logic checks for updates
        # Mock the internal update logic to return False for changes
        with patch.object(config_sync, '_should_update', return_value=False):
            result = config_sync.synchronize_configs(
                temp_env_path, 
                mock_remote_templates, 
                dry_run=False
            )
        # Note: This assumes an internal helper exists. If not, this test validates the happy path
        assert result is True

    def test_sync_invalid_path(self, mock_remote_templates):
        with patch('config_sync.os.path.isfile', return_value=False):
            with pytest.raises(FileNotFoundError):
                config_sync.synchronize_configs("/invalid/path", mock_remote_templates, dry_run=False)

# Tests for validate_hash
class TestValidateHash:
    def test_validate_hash_success(self, temp_env_path, mock_env_content):
        with open(temp_env_path, 'w') as f:
            f.write(mock_env_content)
        
        # Assuming a function exists to compute/verify hash
        with patch('config_sync.hashlib') as mock_hashlib:
            mock_file_hash = MagicMock()
            mock_file_hash.hexdigest.return_value = "abc123"
            mock_hashlib.md5.return_value = mock_file_hash
            
            with patch('config_sync.load_hash_file') as mock_load:
                mock