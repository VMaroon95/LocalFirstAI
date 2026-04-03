"""Network monitoring for LocalFirst AI privacy."""

import asyncio
import socket
import time
from typing import Dict, Any, List, Set, Optional, Callable
from datetime import datetime, timedelta
from urllib.parse import urlparse
import psutil
import threading

from ..config import get_config
from ..utils.logger import get_logger, log_privacy_event, log_warning

logger = get_logger(__name__)

class NetworkConnection:
    """Represents a network connection."""
    
    def __init__(
        self,
        pid: int,
        process_name: str,
        local_addr: tuple,
        remote_addr: tuple,
        status: str,
        family: str,
        type: str,
    ):
        self.pid = pid
        self.process_name = process_name
        self.local_addr = local_addr
        self.remote_addr = remote_addr
        self.status = status
        self.family = family
        self.type = type
        self.timestamp = datetime.now()
        self.data_sent = 0
        self.data_received = 0

class NetworkEvent:
    """Represents a network event."""
    
    def __init__(
        self,
        event_type: str,  # "connection", "dns", "data_transfer"
        process_name: str,
        destination: str,
        data_size: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.event_type = event_type
        self.process_name = process_name
        self.destination = destination
        self.data_size = data_size
        self.metadata = metadata or {}
        self.timestamp = datetime.now()

class NetworkMonitor:
    """Monitors network activity for privacy compliance."""
    
    def __init__(self):
        """Initialize the network monitor."""
        self.config = get_config()
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        # Tracking
        self.connections: Dict[str, NetworkConnection] = {}
        self.events: List[NetworkEvent] = []
        self.dns_queries: List[Dict[str, Any]] = []
        
        # Whitelist for allowed connections
        self.allowed_hosts: Set[str] = {
            "127.0.0.1",
            "localhost",
            "::1",
        }
        
        # Process whitelist
        self.allowed_processes: Set[str] = {
            "lemonade-server",
            "localfirst",
            "python",
            "python3",
        }
        
        # Callbacks
        self.on_suspicious_connection: Optional[Callable[[NetworkConnection], None]] = None
        self.on_dns_query: Optional[Callable[[str], None]] = None
        self.on_data_transfer: Optional[Callable[[NetworkEvent], None]] = None
        
        # Statistics
        self.stats = {
            "total_connections": 0,
            "allowed_connections": 0,
            "blocked_connections": 0,
            "data_sent": 0,
            "data_received": 0,
            "dns_queries": 0,
        }
    
    def start_monitoring(self) -> bool:
        """Start network monitoring."""
        if self.is_monitoring:
            log_warning("Network monitoring is already running")
            return False
        
        if not self.config.network_monitoring:
            log_privacy_event("Network monitoring is disabled in configuration")
            return False
        
        try:
            self.is_monitoring = True
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            
            log_privacy_event("Network monitoring started")
            return True
        
        except Exception as e:
            logger.error(f"Failed to start network monitoring: {e}")
            self.is_monitoring = False
            return False
    
    def stop_monitoring(self) -> bool:
        """Stop network monitoring."""
        if not self.is_monitoring:
            return False
        
        self.is_monitoring = False
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)
        
        log_privacy_event("Network monitoring stopped")
        return True
    
    def _monitor_loop(self):
        """Main monitoring loop (runs in separate thread)."""
        while self.is_monitoring:
            try:
                self._check_connections()
                self._check_dns_activity()
                self._update_stats()
                time.sleep(1)  # Check every second
            
            except Exception as e:
                logger.error(f"Network monitoring error: {e}")
                time.sleep(5)  # Wait before retrying
    
    def _check_connections(self):
        """Check current network connections."""
        try:
            # Get all network connections
            connections = psutil.net_connections(kind='inet')
            current_time = time.time()
            
            for conn in connections:
                if not conn.raddr:  # Skip connections without remote address
                    continue
                
                try:
                    # Get process info
                    process = psutil.Process(conn.pid) if conn.pid else None
                    process_name = process.name() if process else "unknown"
                    
                    # Create connection key
                    conn_key = f"{conn.pid}:{conn.laddr}:{conn.raddr}:{conn.status}"
                    
                    if conn_key not in self.connections:
                        # New connection
                        net_conn = NetworkConnection(
                            pid=conn.pid or 0,
                            process_name=process_name,
                            local_addr=conn.laddr,
                            remote_addr=conn.raddr,
                            status=conn.status,
                            family=conn.family.name if hasattr(conn.family, 'name') else str(conn.family),
                            type=conn.type.name if hasattr(conn.type, 'name') else str(conn.type),
                        )
                        
                        self.connections[conn_key] = net_conn
                        self.stats["total_connections"] += 1
                        
                        # Check if connection is allowed
                        self._analyze_connection(net_conn)
                
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        
        except Exception as e:
            logger.debug(f"Error checking connections: {e}")
    
    def _analyze_connection(self, connection: NetworkConnection):
        """Analyze a network connection for privacy compliance."""
        remote_host = connection.remote_addr[0]
        
        # Check if host is allowed
        if self._is_host_allowed(remote_host):
            self.stats["allowed_connections"] += 1
            return
        
        # Check if process is allowed
        if connection.process_name.lower() in self.allowed_processes:
            self.stats["allowed_connections"] += 1
            return
        
        # Log suspicious connection
        log_privacy_event(
            f"Suspicious connection detected",
            f"Process: {connection.process_name}, Destination: {remote_host}"
        )
        
        self.stats["blocked_connections"] += 1
        
        # Create event
        event = NetworkEvent(
            event_type="connection",
            process_name=connection.process_name,
            destination=remote_host,
            metadata={
                "local_addr": connection.local_addr,
                "remote_addr": connection.remote_addr,
                "status": connection.status,
                "pid": connection.pid,
            }
        )
        self.events.append(event)
        
        # Trigger callback
        if self.on_suspicious_connection:
            self.on_suspicious_connection(connection)
    
    def _check_dns_activity(self):
        """Monitor DNS queries (simplified implementation)."""
        # This is a simplified implementation
        # A full implementation would require packet capture or DNS proxy
        try:
            # Check for new DNS-related network activity
            # For now, we'll detect connections to DNS ports
            connections = psutil.net_connections(kind='inet')
            
            for conn in connections:
                if (conn.raddr and 
                    conn.raddr[1] == 53 and  # DNS port
                    conn.status == 'ESTABLISHED'):
                    
                    dns_server = conn.raddr[0]
                    
                    # Log DNS query
                    event = NetworkEvent(
                        event_type="dns",
                        process_name="system",
                        destination=dns_server,
                        metadata={
                            "dns_server": dns_server,
                            "query_time": datetime.now().isoformat(),
                        }
                    )
                    self.events.append(event)
                    self.stats["dns_queries"] += 1
                    
                    if self.on_dns_query:
                        self.on_dns_query(dns_server)
        
        except Exception as e:
            logger.debug(f"Error monitoring DNS activity: {e}")
    
    def _update_stats(self):
        """Update network statistics."""
        try:
            # Get network I/O stats
            net_io = psutil.net_io_counters()
            if net_io:
                self.stats["data_sent"] = net_io.bytes_sent
                self.stats["data_received"] = net_io.bytes_recv
        
        except Exception as e:
            logger.debug(f"Error updating network stats: {e}")
    
    def _is_host_allowed(self, host: str) -> bool:
        """Check if a host is in the allowed list."""
        # Check exact match
        if host in self.allowed_hosts:
            return True
        
        # Check for localhost variations
        if host in ["127.0.0.1", "::1", "localhost"]:
            return True
        
        # Check for local network (192.168.x.x, 10.x.x.x, 172.16-31.x.x)
        try:
            import ipaddress
            ip = ipaddress.ip_address(host)
            
            if ip.is_private or ip.is_loopback:
                return True
        
        except ValueError:
            pass  # Not a valid IP address
        
        return False
    
    def add_allowed_host(self, host: str):
        """Add a host to the allowed list."""
        self.allowed_hosts.add(host)
        log_privacy_event(f"Added allowed host: {host}")
    
    def remove_allowed_host(self, host: str):
        """Remove a host from the allowed list."""
        if host in self.allowed_hosts:
            self.allowed_hosts.remove(host)
            log_privacy_event(f"Removed allowed host: {host}")
    
    def add_allowed_process(self, process_name: str):
        """Add a process to the allowed list."""
        self.allowed_processes.add(process_name.lower())
        log_privacy_event(f"Added allowed process: {process_name}")
    
    def get_suspicious_activity(self, hours: int = 24) -> List[NetworkEvent]:
        """Get suspicious network activity from the last N hours."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        return [
            event for event in self.events
            if event.timestamp >= cutoff_time and event.event_type == "connection"
        ]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get network monitoring statistics."""
        active_connections = len([
            conn for conn in self.connections.values()
            if (datetime.now() - conn.timestamp).seconds < 60
        ])
        
        return {
            "monitoring_active": self.is_monitoring,
            "active_connections": active_connections,
            "total_connections": self.stats["total_connections"],
            "allowed_connections": self.stats["allowed_connections"],
            "blocked_connections": self.stats["blocked_connections"],
            "data_sent_bytes": self.stats["data_sent"],
            "data_received_bytes": self.stats["data_received"],
            "dns_queries": self.stats["dns_queries"],
            "events_logged": len(self.events),
            "allowed_hosts": list(self.allowed_hosts),
            "allowed_processes": list(self.allowed_processes),
        }
    
    def export_events(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Export network events for analysis."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        events = [
            event for event in self.events
            if event.timestamp >= cutoff_time
        ]
        
        return [
            {
                "timestamp": event.timestamp.isoformat(),
                "type": event.event_type,
                "process": event.process_name,
                "destination": event.destination,
                "data_size": event.data_size,
                "metadata": event.metadata,
            }
            for event in events
        ]
    
    def clear_old_events(self, hours: int = 168):  # Default: 1 week
        """Clear old network events."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        old_count = len(self.events)
        self.events = [
            event for event in self.events
            if event.timestamp >= cutoff_time
        ]
        
        cleared_count = old_count - len(self.events)
        if cleared_count > 0:
            log_privacy_event(f"Cleared {cleared_count} old network events")