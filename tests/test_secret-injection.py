import pytest
import sys
import os
from unittest.mock import patch, MagicMock, call
import secret_injection


@pytest.fixture
def valid_secret():
    return "super_secret_password_123"


@pytest.fixture
def env_config():
    return {
        "DB_HOST": "localhost",
        "DB_PASSWORD": "secret_pass",
        "API_KEY": "key_123",
        "FEATURE_FLAG": "true"
    }


@pytest.fixture
def mock_requests_post():
    with patch('requests.post') as mock_post:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "success", "synced": True}
        mock_post.return_value = mock_response
        yield mock_post


@pytest.fixture
def mock_os_environ():
    with patch.dict(os.environ, {"SECRET_INJECT_ENV": "prod"}):
        yield


class TestSecretMasking:
    
    def test_mask_secret_replaces_chars(self, valid_secret):
        masked = secret_injection.mask_secret(valid_secret)
        assert masked == "**************************"
        assert len(masked) == len(valid_secret)

    def test_mask_secret_with_custom_char(self, valid_secret):
        masked = secret_injection.mask_secret(valid_secret, char='#')
        assert masked == "########################"
        assert '#' in masked

    def test_mask_secret_empty_string(self):
        masked = secret_injection.mask_secret("")
        assert masked == ""

    def test_mask_secret_none_input_raises(self):
        with pytest.raises(ValueError):
            secret_injection.mask_secret(None)


class TestSecretInjection:

    def test_inject_secrets_merges_config(self, env_config, valid_secret):
        env_config['SECRET'] = valid_secret
        result = secret_injection.inject_secrets(env_config, 'production')
        assert 'SECRET' in result
        assert result['SECRET'] == valid_secret

    def test_inject_secrets_uses_default_env_values(self, mock_os_environ):
        base_config = {"HOST": "dev_host"}
        result = secret_injection.inject_secrets(base_config, 'development')
        assert 'HOST' in result
        # Simulating default injection logic from module
        assert result['HOST'] == 'dev_host' 

    def test_inject_secrets_validates_missing_required_key(self, env_config):
        env_config.pop('DB_HOST', None)
        env_config.pop('DB_PASSWORD', None)
        env_config['API_KEY'] = 'valid_key'
        with pytest.raises(KeyError):
            secret_injection.inject_secrets(env_config, 'production')


class TestEnvironmentConfig:

    def test_load_env_config_production(self, mock_os_environ):
        with patch.object(secret_injection, 'load_json_file') as mock_load:
            mock_load.return_value = {"SECRET_KEY": "env_prod_key"}
            result = secret_injection.load_environment_config('prod')
            assert result['SECRET_KEY'] == 'env_prod_key'

    def test_load_env_config_missing_file_raises(self):
        with patch.object(secret_injection, 'load_json_file') as mock_load:
            mock_load.side_effect = FileNotFoundError("config.json")
            with pytest.raises(FileNotFoundError):
                secret_injection.load_environment_config('test')

    def test_load_env_config_invalid_format_raises(self):
        with patch.object(secret_injection, 'load_json_file') as mock_load:
            mock_load.return_value = "invalid_json_string"
            with pytest.raises(ValueError):
                secret_injection.load_environment_config('prod')


class TestSecretValidation:

    def test_validate_secret_valid(self, valid_secret):
        assert secret_injection.validate_secret(valid_secret) is True

    def test_validate_secret_empty(self):
        assert secret_injection.validate_secret("") is False

    def test_validate_secret_too_short(self):
        # Assuming minimum length logic exists in module
        assert secret_injection.validate_secret("ab") is False

    def test_validate_secret_special_chars_allowed(self, valid_secret):
        # Special chars usually allowed in secrets
        assert secret_injection.validate_secret(valid_secret) is True


class TestSyncRuntimeConfig:

    def test_sync_config_success(self, mock_requests_post):
        result = secret_injection.sync_config("http://localhost:8000/config")
        assert result is True
        mock_requests_post.assert_called_once()

    def test_sync_config_network_error(self, mock_requests_post):
        mock_requests_post.side_effect = Exception("Network Failure")
        with pytest.raises(ConnectionError):
            secret_injection.sync_config("http://localhost:8000/config")

    def test_sync_config_status_check(self, mock_requests_post):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_requests_post.return_value = mock_response
        with pytest.raises(RuntimeError):
            secret_injection.sync_config("http://localhost:8000/config")


class TestClassBasedInjector:

    def test_injector_init(self):
        injector = secret_injection.SecretInjector(env_name='staging')
        assert injector.env_name == 'staging'

    def test_injector_mask_all_secrets(self):
        injector = secret_injection.SecretInjector(env_name='prod')
        secret = "my_secret"
        masked = injector._mask_secret(secret)
        assert '*' in masked

    def test_injector_sync_no_network(self):
        injector = secret_injection.SecretInjector(env_name='dev')
        with patch('secret_injection.requests.post') as mock_post:
            mock_post.return_value.status_code = 200
            result = injector.sync()
            assert result is True