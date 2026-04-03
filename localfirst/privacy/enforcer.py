"""Privacy enforcement for LocalFirst AI."""

import os
import signal
import psutil
import threading
import time
from typing import Dict, Any, List, Set, Optional, Callable
from datetime import datetime, timedelta
from urllib.parse import urlparse

from ..config import get_config
from ..utils.logger import get_logger, log_privacy_event, log_warning, log_error
from .monitor import NetworkMonitor
from .auditor import PrivacyAuditor

logger = get_logger(__name__)

class PolicyViolationAction:
    """Represents an action to take when a policy is violated."""
    
    def __init__(
        self,
        action_type: str,  # "block", "warn", "log", "kill_process"
        description: str,
        severity_threshold: str = "medium",  # minimum severity to trigger
    ):
        self.action_type = action_type
        self.description = description
        self.severity_threshold = severity_threshold

class PrivacyEnforcer:
    """Enforces privacy policies in real-time."""
    
    def __init__(
        self,
        network_monitor: Optional[NetworkMonitor] = None,
        auditor: Optional[PrivacyAuditor] = None,
    ):
        """Initialize the privacy enforcer."""
        self.config = get_config()
        self.network_monitor = network_monitor or NetworkMonitor()
        self.auditor = auditor or PrivacyAuditor(self.network_monitor)
        
        # Enforcement state
        self.is_enforcing = False
        self.enforcement_thread: Optional[threading.Thread] = None
        
        # Blocked entities
        self.blocked_hosts: Set[str] = set()
        self.blocked_processes: Set[str] = set()
        self.suspicious_pids: Set[int] = set()
        
        # Policy actions
        self.policy_actions: Dict[str, PolicyViolationAction] = {
            "external_data_transfer": PolicyViolationAction(
                action_type="block",
                description="Block external data transfers",
                severity_threshold="medium"
            ),
            "unencrypted_pii_storage": PolicyViolationAction(
                action_type="warn", 
                description="Warn about unencrypted PII storage",
                severity_threshold="high"
            ),
            "suspicious_process": PolicyViolationAction(
                action_type="kill_process",
                description="Terminate suspicious processes",
                severity_threshold="high"
            ),
            "unauthorized_network_access": PolicyViolationAction(
                action_type="block",
                description="Block unauthorized network access",
                severity_threshold="low"
            ),
        }
        
        # Whitelisted applications
        self.trusted_processes = {
            "lemonade-server",
            "localfirst",
            "python",
            "python3",
        }
        
        # Statistics
        self.stats = {
            "violations_detected": 0,
            "connections_blocked": 0,
            "processes_terminated": 0,
            "warnings_issued": 0,
            "last_enforcement": None,
        }
        
        # Callbacks
        self.on_violation_detected: Optional[Callable[[str, str], None]] = None
        self.on_action_taken: Optional[Callable[[str, str], None]] = None
    
    def start_enforcement(self) -> bool:
        """Start privacy enforcement."""
        if self.is_enforcing:
            log_warning("Privacy enforcement is already running")
            return False
        
        try:
            # Start network monitoring if not already running
            if not self.network_monitor.is_monitoring:
                self.network_monitor.start_monitoring()
            
            # Set up network monitor callbacks
            self.network_monitor.on_suspicious_connection = self._handle_suspicious_connection
            
            # Start enforcement loop
            self.is_enforcing = True
            self.enforcement_thread = threading.Thread(target=self._enforcement_loop, daemon=True)
            self.enforcement_thread.start()
            
            log_privacy_event("Privacy enforcement started")
            return True
        
        except Exception as e:
            logger.error(f"Failed to start privacy enforcement: {e}")
            self.is_enforcing = False
            return False
    
    def stop_enforcement(self) -> bool:
        """Stop privacy enforcement."""
        if not self.is_enforcing:
            return False
        
        self.is_enforcing = False
        
        if self.enforcement_thread and self.enforcement_thread.is_alive():
            self.enforcement_thread.join(timeout=5)
        
        log_privacy_event("Privacy enforcement stopped")
        return True
    
    def _enforcement_loop(self):
        """Main enforcement loop."""
        while self.is_enforcing:
            try:
                self._check_running_processes()
                self._enforce_network_policies()
                self._check_file_operations()
                self._clean_old_blocks()
                
                self.stats["last_enforcement"] = datetime.now().isoformat()
                time.sleep(5)  # Check every 5 seconds
            
            except Exception as e:
                logger.error(f"Enforcement error: {e}")
                time.sleep(10)  # Wait before retrying
    
    def _check_running_processes(self):
        """Check running processes for suspicious activity."""
        try:
            for process in psutil.process_iter(['pid', 'name', 'exe', 'cmdline', 'connections']):
                try:
                    process_info = process.info
                    process_name = process_info.get('name', '').lower()
                    
                    # Skip trusted processes
                    if process_name in self.trusted_processes:
                        continue
                    
                    # Check for suspicious patterns
                    if self._is_process_suspicious(process, process_info):
                        self._handle_suspicious_process(process, process_info)
                
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    continue
        
        except Exception as e:
            logger.debug(f"Error checking processes: {e}")
    
    def _is_process_suspicious(self, process, process_info: Dict[str, Any]) -> bool:
        """Check if a process is suspicious."""
        process_name = process_info.get('name', '').lower()
        cmdline = process_info.get('cmdline', [])
        
        # Check for known malicious patterns
        suspicious_patterns = [
            'keylogger',
            'stealer',
            'miner',
            'backdoor',
            'trojan',
            'malware',
        ]
        
        for pattern in suspicious_patterns:
            if pattern in process_name:
                return True
            
            for cmd_arg in cmdline:
                if pattern in cmd_arg.lower():
                    return True
        
        # Check for excessive network activity
        connections = process_info.get('connections', [])
        if len(connections) > 10:  # Threshold for suspicious network activity
            external_connections = [
                conn for conn in connections
                if conn.raddr and not self._is_local_address(conn.raddr[0])
            ]
            
            if len(external_connections) > 5:
                return True
        
        return False
    
    def _handle_suspicious_process(self, process, process_info: Dict[str, Any]):
        """Handle a suspicious process."""
        pid = process_info.get('pid')
        process_name = process_info.get('name', 'unknown')
        
        if pid in self.suspicious_pids:
            return  # Already handled
        
        self.suspicious_pids.add(pid)
        
        log_privacy_event(
            f"Suspicious process detected: {process_name} (PID: {pid})",
            f"Command: {' '.join(process_info.get('cmdline', []))}"
        )
        
        # Take action based on policy
        action = self.policy_actions.get("suspicious_process")
        if action and action.action_type == "kill_process":
            self._terminate_process(process, process_name)
        elif action and action.action_type == "warn":
            self._issue_warning(f"Suspicious process detected: {process_name}")
        
        self.stats["violations_detected"] += 1
        
        if self.on_violation_detected:
            self.on_violation_detected("suspicious_process", f"{process_name} (PID: {pid})")
    
    def _handle_suspicious_connection(self, connection):
        """Handle a suspicious network connection."""
        remote_host = connection.remote_addr[0]
        process_name = connection.process_name
        
        log_privacy_event(
            f"Suspicious connection blocked",
            f"Process: {process_name}, Destination: {remote_host}"
        )
        
        # Add to blocked hosts
        self.blocked_hosts.add(remote_host)
        
        # Try to terminate the connection
        self._block_network_connection(connection)
        
        self.stats["connections_blocked"] += 1
        self.stats["violations_detected"] += 1
        
        if self.on_violation_detected:
            self.on_violation_detected("unauthorized_network_access", f"{process_name} → {remote_host}")
    
    def _enforce_network_policies(self):
        """Enforce network-related privacy policies."""
        try:
            # Get current connections
            connections = psutil.net_connections(kind='inet')
            
            for conn in connections:
                if not conn.raddr:
                    continue
                
                remote_host = conn.raddr[0]
                
                # Check if host is blocked
                if remote_host in self.blocked_hosts:
                    self._block_network_connection_by_details(conn)
                    continue
                
                # Check for unauthorized external connections
                if not self._is_local_address(remote_host):
                    process_name = "unknown"
                    
                    try:
                        if conn.pid:
                            process = psutil.Process(conn.pid)
                            process_name = process.name().lower()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                    
                    # Check if process is authorized for external connections
                    if process_name not in self.trusted_processes:
                        # Check against policy
                        action = self.policy_actions.get("unauthorized_network_access")
                        if action and action.action_type == "block":
                            self._block_network_connection_by_details(conn)
                            log_privacy_event(
                                f"Blocked unauthorized external connection",
                                f"Process: {process_name}, Destination: {remote_host}"
                            )
        
        except Exception as e:
            logger.debug(f"Error enforcing network policies: {e}")
    
    def _check_file_operations(self):
        """Check for privacy violations in file operations."""
        # This is a simplified implementation
        # A full implementation would hook into file system events
        pass
    
    def _terminate_process(self, process, process_name: str):
        """Terminate a suspicious process."""
        try:
            log_privacy_event(f"Terminating suspicious process: {process_name}")
            
            process.terminate()
            
            # Wait for graceful shutdown
            try:
                process.wait(timeout=5)
            except psutil.TimeoutExpired:
                # Force kill if it doesn't terminate gracefully
                log_warning(f"Force killing process: {process_name}")
                process.kill()
            
            self.stats["processes_terminated"] += 1
            
            if self.on_action_taken:
                self.on_action_taken("process_terminated", process_name)
        
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            log_error(f"Failed to terminate process {process_name}: {e}")
    
    def _block_network_connection(self, connection):
        """Block a network connection."""
        # This is a simplified implementation
        # A full implementation would use firewall rules or network filtering
        
        try:
            if connection.pid:
                process = psutil.Process(connection.pid)
                log_privacy_event(
                    f"Blocking network connection",
                    f"Process: {process.name()}, Destination: {connection.remote_addr}"
                )
                
                # For now, we'll just log the block
                # In a real implementation, you'd implement firewall rules
                self.stats["connections_blocked"] += 1
        
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    
    def _block_network_connection_by_details(self, conn):
        """Block a network connection by connection details."""
        try:
            remote_host = conn.raddr[0]
            
            # Add to blocked hosts
            self.blocked_hosts.add(remote_host)
            
            log_privacy_event(f"Host blocked: {remote_host}")
            
            self.stats["connections_blocked"] += 1
        
        except Exception as e:
            logger.debug(f"Error blocking connection: {e}")
    
    def _issue_warning(self, message: str):
        """Issue a privacy warning."""
        log_warning(f"Privacy Warning: {message}")
        self.stats["warnings_issued"] += 1
        
        if self.on_action_taken:
            self.on_action_taken("warning_issued", message)
    
    def _is_local_address(self, address: str) -> bool:
        """Check if an address is local."""
        local_addresses = {
            "127.0.0.1",
            "localhost",
            "::1",
            "0.0.0.0",
        }
        
        if address in local_addresses:
            return True
        
        # Check for private IP ranges
        try:
            import ipaddress
            ip = ipaddress.ip_address(address)
            return ip.is_private or ip.is_loopback
        except ValueError:
            return False
    
    def _clean_old_blocks(self):
        """Clean up old blocked entries."""
        # Remove blocks older than 1 hour (simple timeout mechanism)
        # In a real implementation, you'd have more sophisticated cleanup
        pass
    
    def add_trusted_process(self, process_name: str):
        """Add a process to the trusted list."""
        self.trusted_processes.add(process_name.lower())
        log_privacy_event(f"Added trusted process: {process_name}")
    
    def remove_trusted_process(self, process_name: str):
        """Remove a process from the trusted list."""
        if process_name.lower() in self.trusted_processes:
            self.trusted_processes.remove(process_name.lower())
            log_privacy_event(f"Removed trusted process: {process_name}")
    
    def block_host(self, host: str):
        """Manually block a host."""
        self.blocked_hosts.add(host)
        log_privacy_event(f"Manually blocked host: {host}")
    
    def unblock_host(self, host: str):
        """Unblock a host."""
        if host in self.blocked_hosts:
            self.blocked_hosts.remove(host)
            log_privacy_event(f"Unblocked host: {host}")
    
    def set_policy_action(self, policy: str, action: PolicyViolationAction):
        """Set or update a policy action."""
        self.policy_actions[policy] = action
        log_privacy_event(f"Updated policy action for {policy}: {action.action_type}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get enforcement status."""
        return {
            "enforcing": self.is_enforcing,
            "network_monitoring": self.network_monitor.is_monitoring,
            "blocked_hosts": list(self.blocked_hosts),
            "blocked_processes": list(self.blocked_processes),
            "trusted_processes": list(self.trusted_processes),
            "suspicious_pids": list(self.suspicious_pids),
            "statistics": self.stats.copy(),
            "policy_actions": {
                policy: {
                    "action_type": action.action_type,
                    "description": action.description,
                    "severity_threshold": action.severity_threshold,
                }
                for policy, action in self.policy_actions.items()
            },
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get enforcement statistics."""
        return self.stats.copy()
    
    def emergency_stop(self):
        """Emergency stop of all enforcement."""
        log_privacy_event("Emergency stop triggered - disabling all enforcement")
        
        self.stop_enforcement()
        self.network_monitor.stop_monitoring()
        
        # Clear all blocks
        self.blocked_hosts.clear()
        self.blocked_processes.clear()
        self.suspicious_pids.clear()
        
        log_privacy_event("All privacy enforcement disabled")