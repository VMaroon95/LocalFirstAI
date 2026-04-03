"""Tests for privacy monitoring and auditing."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

from localfirst.privacy.monitor import NetworkMonitor, NetworkConnection
from localfirst.privacy.auditor import PrivacyAuditor


class TestNetworkConnection:
    """Test suite for NetworkConnection class."""

    def test_network_connection_creation(self):
        """Test creating a NetworkConnection."""
        connection = NetworkConnection(
            pid=1234,
            process_name="test_process",
            local_addr=("127.0.0.1", 8080),
            remote_addr=("192.168.1.1", 80),
            status="ESTABLISHED",
            family="AF_INET",
            type="SOCK_STREAM"
        )
        
        assert connection.pid == 1234
        assert connection.process_name == "test_process"
        assert connection.local_addr == ("127.0.0.1", 8080)
        assert connection.remote_addr == ("192.168.1.1", 80)
        assert connection.status == "ESTABLISHED"
        assert connection.family == "AF_INET"
        assert connection.type == "SOCK_STREAM"

    def test_network_connection_str_representation(self):
        """Test string representation of NetworkConnection."""
        connection = NetworkConnection(
            pid=1234,
            process_name="test_process",
            local_addr=("127.0.0.1", 8080),
            remote_addr=("192.168.1.1", 80),
            status="ESTABLISHED",
            family="AF_INET",
            type="SOCK_STREAM"
        )
        
        str_repr = str(connection)
        assert "test_process" in str_repr
        assert "127.0.0.1:8080" in str_repr
        assert "192.168.1.1:80" in str_repr


class TestNetworkMonitor:
    """Test suite for NetworkMonitor class."""

    @pytest.fixture
    def mock_config(self):
        """Provide a mock config for testing."""
        config = Mock()
        config.network_monitoring = True
        config.audit_mode = False
        return config

    @pytest.fixture
    def network_monitor(self, mock_config):
        """Provide a NetworkMonitor instance for testing."""
        with patch('localfirst.privacy.monitor.get_config', return_value=mock_config):
            return NetworkMonitor()

    def test_network_monitor_init(self, network_monitor):
        """Test NetworkMonitor initialization."""
        assert network_monitor.monitoring is False  # Not started yet
        assert isinstance(network_monitor.blocked_domains, set)
        assert isinstance(network_monitor.allowed_domains, set)

    def test_add_blocked_domain(self, network_monitor):
        """Test adding blocked domains."""
        network_monitor.add_blocked_domain("malicious-site.com")
        network_monitor.add_blocked_domain("spam-site.org")
        
        assert "malicious-site.com" in network_monitor.blocked_domains
        assert "spam-site.org" in network_monitor.blocked_domains

    def test_add_allowed_domain(self, network_monitor):
        """Test adding allowed domains."""
        network_monitor.add_allowed_domain("trusted-api.com")
        network_monitor.add_allowed_domain("safe-service.org")
        
        assert "trusted-api.com" in network_monitor.allowed_domains
        assert "safe-service.org" in network_monitor.allowed_domains

    def test_is_domain_blocked(self, network_monitor):
        """Test domain blocking logic."""
        network_monitor.add_blocked_domain("blocked.com")
        network_monitor.add_allowed_domain("allowed.com")
        
        assert network_monitor.is_domain_blocked("blocked.com") is True
        assert network_monitor.is_domain_blocked("allowed.com") is False
        assert network_monitor.is_domain_blocked("unknown.com") is False

    def test_is_local_address(self, network_monitor):
        """Test local address detection."""
        assert network_monitor._is_local_address("127.0.0.1") is True
        assert network_monitor._is_local_address("::1") is True
        assert network_monitor._is_local_address("localhost") is True
        assert network_monitor._is_local_address("192.168.1.1") is True
        assert network_monitor._is_local_address("10.0.0.1") is True
        assert network_monitor._is_local_address("172.16.0.1") is True
        assert network_monitor._is_local_address("8.8.8.8") is False
        assert network_monitor._is_local_address("google.com") is False

    @patch('localfirst.privacy.monitor.psutil.net_connections')
    def test_get_active_connections(self, mock_net_connections, network_monitor):
        """Test getting active network connections."""
        # Mock psutil network connections
        mock_conn = Mock()
        mock_conn.pid = 1234
        mock_conn.laddr = ("127.0.0.1", 8080)
        mock_conn.raddr = ("192.168.1.1", 80)
        mock_conn.status = "ESTABLISHED"
        mock_conn.family = 2  # AF_INET
        mock_conn.type = 1    # SOCK_STREAM
        
        mock_net_connections.return_value = [mock_conn]
        
        # Mock process info
        with patch('localfirst.privacy.monitor.psutil.Process') as mock_process:
            mock_process.return_value.name.return_value = "test_process"
            
            connections = network_monitor.get_active_connections()
            
            assert len(connections) == 1
            assert connections[0].pid == 1234
            assert connections[0].process_name == "test_process"

    @patch('localfirst.privacy.monitor.psutil.net_connections')
    def test_get_active_connections_with_error(self, mock_net_connections, network_monitor):
        """Test handling errors when getting connections."""
        # Mock psutil raising an exception
        mock_net_connections.side_effect = Exception("Access denied")
        
        connections = network_monitor.get_active_connections()
        
        # Should return empty list on error
        assert connections == []

    def test_start_monitoring(self, network_monitor):
        """Test starting network monitoring."""
        with patch('threading.Thread') as mock_thread:
            network_monitor.start_monitoring()
            
            assert network_monitor.monitoring is True
            mock_thread.assert_called_once()

    def test_stop_monitoring(self, network_monitor):
        """Test stopping network monitoring."""
        network_monitor.monitoring = True
        network_monitor.stop_monitoring()
        
        assert network_monitor.monitoring is False

    def test_check_suspicious_activity(self, network_monitor):
        """Test checking for suspicious network activity."""
        # Add a blocked domain
        network_monitor.add_blocked_domain("malicious.com")
        
        # Create a connection to blocked domain
        connection = NetworkConnection(
            pid=1234,
            process_name="suspicious_app",
            local_addr=("127.0.0.1", 8080),
            remote_addr=("malicious.com", 80),
            status="ESTABLISHED",
            family="AF_INET",
            type="SOCK_STREAM"
        )
        
        # This should be detected as suspicious
        with patch.object(network_monitor, 'get_active_connections', return_value=[connection]):
            suspicious = network_monitor.check_suspicious_activity()
            assert len(suspicious) == 1
            assert suspicious[0] == connection


class TestPrivacyAuditor:
    """Test suite for PrivacyAuditor class."""

    @pytest.fixture
    def mock_config(self):
        """Provide a mock config for testing."""
        config = Mock()
        config.audit_mode = True
        config.data_retention_days = 30
        return config

    @pytest.fixture
    def privacy_auditor(self, mock_config):
        """Provide a PrivacyAuditor instance for testing."""
        with patch('localfirst.privacy.auditor.get_config', return_value=mock_config):
            return PrivacyAuditor()

    def test_privacy_auditor_init(self, privacy_auditor):
        """Test PrivacyAuditor initialization."""
        assert privacy_auditor.audit_enabled is True
        assert len(privacy_auditor.audit_log) == 0

    def test_log_privacy_event(self, privacy_auditor):
        """Test logging privacy events."""
        privacy_auditor.log_privacy_event(
            event_type="network_request",
            description="HTTP request to external API",
            severity="medium",
            metadata={"url": "https://api.example.com", "method": "GET"}
        )
        
        assert len(privacy_auditor.audit_log) == 1
        event = privacy_auditor.audit_log[0]
        assert event["event_type"] == "network_request"
        assert event["description"] == "HTTP request to external API"
        assert event["severity"] == "medium"
        assert "timestamp" in event
        assert "url" in event["metadata"]

    def test_log_multiple_privacy_events(self, privacy_auditor):
        """Test logging multiple privacy events."""
        privacy_auditor.log_privacy_event("file_access", "File read", "low")
        privacy_auditor.log_privacy_event("network_request", "External API call", "high")
        privacy_auditor.log_privacy_event("data_processing", "Model inference", "medium")
        
        assert len(privacy_auditor.audit_log) == 3
        
        # Events should be in chronological order
        timestamps = [event["timestamp"] for event in privacy_auditor.audit_log]
        assert timestamps == sorted(timestamps)

    def test_get_audit_summary(self, privacy_auditor):
        """Test getting audit summary."""
        # Add some events
        privacy_auditor.log_privacy_event("network_request", "API call 1", "low")
        privacy_auditor.log_privacy_event("network_request", "API call 2", "medium")
        privacy_auditor.log_privacy_event("file_access", "File read", "high")
        
        summary = privacy_auditor.get_audit_summary()
        
        assert summary["total_events"] == 3
        assert summary["event_types"]["network_request"] == 2
        assert summary["event_types"]["file_access"] == 1
        assert summary["severities"]["low"] == 1
        assert summary["severities"]["medium"] == 1
        assert summary["severities"]["high"] == 1

    def test_get_events_by_type(self, privacy_auditor):
        """Test filtering events by type."""
        privacy_auditor.log_privacy_event("network_request", "API call 1", "low")
        privacy_auditor.log_privacy_event("file_access", "File read", "medium")
        privacy_auditor.log_privacy_event("network_request", "API call 2", "high")
        
        network_events = privacy_auditor.get_events_by_type("network_request")
        file_events = privacy_auditor.get_events_by_type("file_access")
        
        assert len(network_events) == 2
        assert len(file_events) == 1
        assert all(event["event_type"] == "network_request" for event in network_events)
        assert all(event["event_type"] == "file_access" for event in file_events)

    def test_get_events_by_severity(self, privacy_auditor):
        """Test filtering events by severity."""
        privacy_auditor.log_privacy_event("network_request", "Low priority", "low")
        privacy_auditor.log_privacy_event("file_access", "Medium priority", "medium")
        privacy_auditor.log_privacy_event("data_leak", "High priority", "high")
        privacy_auditor.log_privacy_event("security_issue", "Critical issue", "critical")
        
        high_events = privacy_auditor.get_events_by_severity("high")
        critical_events = privacy_auditor.get_events_by_severity("critical")
        
        assert len(high_events) == 1
        assert len(critical_events) == 1
        assert high_events[0]["severity"] == "high"
        assert critical_events[0]["severity"] == "critical"

    def test_get_recent_events(self, privacy_auditor):
        """Test getting recent events."""
        # Add old event
        old_event_time = datetime.now() - timedelta(hours=2)
        with patch('localfirst.privacy.auditor.datetime') as mock_datetime:
            mock_datetime.now.return_value = old_event_time
            privacy_auditor.log_privacy_event("old_event", "Old event", "low")
        
        # Add recent event
        privacy_auditor.log_privacy_event("recent_event", "Recent event", "medium")
        
        # Get events from last hour
        recent_events = privacy_auditor.get_recent_events(hours=1)
        
        # Should only return the recent event
        assert len(recent_events) == 1
        assert recent_events[0]["event_type"] == "recent_event"

    def test_clear_old_events(self, privacy_auditor):
        """Test clearing old audit events."""
        # Add old events
        old_time = datetime.now() - timedelta(days=35)
        with patch('localfirst.privacy.auditor.datetime') as mock_datetime:
            mock_datetime.now.return_value = old_time
            privacy_auditor.log_privacy_event("old_event1", "Old event 1", "low")
            privacy_auditor.log_privacy_event("old_event2", "Old event 2", "medium")
        
        # Add recent event
        privacy_auditor.log_privacy_event("recent_event", "Recent event", "high")
        
        # Should have 3 events initially
        assert len(privacy_auditor.audit_log) == 3
        
        # Clear old events (older than 30 days)
        privacy_auditor.clear_old_events(days=30)
        
        # Should only have the recent event
        assert len(privacy_auditor.audit_log) == 1
        assert privacy_auditor.audit_log[0]["event_type"] == "recent_event"

    def test_audit_disabled(self):
        """Test behavior when auditing is disabled."""
        mock_config = Mock()
        mock_config.audit_mode = False
        
        with patch('localfirst.privacy.auditor.get_config', return_value=mock_config):
            auditor = PrivacyAuditor()
            
            assert auditor.audit_enabled is False
            
            # Should not log events when disabled
            auditor.log_privacy_event("test_event", "Test", "low")
            assert len(auditor.audit_log) == 0

    def test_export_audit_log(self, privacy_auditor):
        """Test exporting audit log."""
        privacy_auditor.log_privacy_event("event1", "Description 1", "low")
        privacy_auditor.log_privacy_event("event2", "Description 2", "high")
        
        exported_log = privacy_auditor.export_audit_log()
        
        assert len(exported_log) == 2
        assert all(isinstance(event, dict) for event in exported_log)
        assert all("timestamp" in event for event in exported_log)


if __name__ == "__main__":
    pytest.main([__file__])