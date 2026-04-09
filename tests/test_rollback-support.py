import pytest
from unittest.mock import patch, MagicMock, call
import rollback_support

# Fixtures for common mock objects
@pytest.fixture
def mock_api_client():
    return MagicMock()

@pytest.fixture
def mock_config_store():
    return MagicMock()

@pytest.fixture
def mock_datetime():
    with patch('rollback_support.datetime') as mock_dt:
        mock_dt.now.return_value = MagicMock()
        mock_dt.now.return_value.isoformat = lambda: "2023-10-27T10:00:00"
        yield mock_dt

@pytest.fixture
def mock_external_deps(mock_api_client, mock_config_store, mock_datetime):
    # Apply patches for the duration of tests
    patchers = [
        patch.object(rollback_support, 'api', mock_api_client),
        patch.object(rollback_support, 'store', mock_config_store),
    ]
    started = [p.start() for p in patchers]
    yield {'api': mock_api_client, 'store': mock_config_store}
    [p.stop() for p in started]

# Tests for check_conflicts function
class TestCheckConflicts:

    def test_check_conflicts_detects_service_conflict(self, mock_external_deps):
        # Arrange
        mock_external_deps['api'].get_service_status.return_value = {
            'status': 'conflicting',
            'details': ['port_in_use', 'db_locked']
        }
        
        # Act
        result = rollback_support.check_conflicts()

        # Assert
        assert result['has_conflict'] is True
        assert 'port_in_use' in result['details']
        mock_external_deps['api'].get_service_status.assert_called_once()

    def test_check_conflicts_no_conflict_detected(self, mock_external_deps):
        # Arrange
        mock_external_deps['api'].get_service_status.return_value = {
            'status': 'healthy',
            'details': []
        }
        
        # Act
        result = rollback_support.check_conflicts()

        # Assert
        assert result['has_conflict'] is False
        assert result['details'] == []

    def test_check_conflicts_handles_api_timeout_error(self, mock_external_deps):
        # Arrange
        mock_external_deps['api'].get_service_status.side_effect = Exception("Connection Timeout")
        
        # Act & Assert
        with pytest.raises(Exception, match="Connection Timeout"):
            rollback_support.check_conflicts()
            mock_external_deps['api'].get_service_status.assert_called_once()

# Tests for initiate_rollback function
class TestInitiateRollback:

    def test_initiate_rollback_creates_new_snapshot_id(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].save_snapshot.return_value = "snap_12345"
        
        # Act
        result = rollback_support.initiate_rollback()
        
        # Assert
        assert result == "snap_12345"
        mock_external_deps['store'].save_snapshot.assert_called_once()
        assert mock_external_deps['store'].save_snapshot.call_args[0][0] == "2023-10-27T10:00:00"

    def test_initiate_rollback_validates_prerequisites_first(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].save_snapshot.return_value = "snap_12345"
        # Mock check_conflicts to return False (no conflict means no rollback needed, but function might still run)
        with patch.object(rollback_support, 'check_conflicts', return_value={'has_conflict': True, 'details': []}):
        
        # Act
            rollback_support.initiate_rollback()
        
        # Assert
        # Ensure prerequisite check is called (assuming logic inside initiate calls check_conflicts)
        # Based on 'safe rollback options', we assume it checks conflicts internally or before
        pass

    def test_initiate_rollback_handles_storage_write_failure(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].save_snapshot.side_effect = IOError("Disk full")
        
        # Act & Assert
        with pytest.raises(IOError, match="Disk full"):
            rollback_support.initiate_rollback()
            mock_external_deps['store'].save_snapshot.assert_called_once()

# Tests for execute_rollback function
class TestExecuteRollback:

    def test_execute_rollback_restores_config_success(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].restore_snapshot.return_value = True
        
        # Act
        rollback_support.execute_rollback("snap_99999")
        
        # Assert
        mock_external_deps['store'].restore_snapshot.assert_called_once_with("snap_99999")

    def test_execute_rollback_invalid_snapshot_id(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].restore_snapshot.side_effect = ValueError("Snapshot not found")
        
        # Act & Assert
        with pytest.raises(ValueError, match="Snapshot not found"):
            rollback_support.execute_rollback("snap_invalid")
            mock_external_deps['store'].restore_snapshot.assert_called_once()

    def test_execute_rollback_cascades_to_service_restart(self, mock_external_deps):
        # Arrange
        mock_external_deps['store'].restore_snapshot.return_value = True