"""Privacy auditing for LocalFirst AI."""

import os
import json
import hashlib
from typing import Dict, Any, List, Set, Optional
from datetime import datetime, timedelta
from pathlib import Path
import tempfile

from ..config import get_config, get_app_dir
from ..utils.logger import get_logger, log_privacy_event, log_warning
from .monitor import NetworkMonitor

logger = get_logger(__name__)

class DataFlowEvent:
    """Represents a data flow event for auditing."""
    
    def __init__(
        self,
        event_type: str,  # "file_read", "file_write", "network_request", "model_inference"
        source: str,
        destination: str,
        data_classification: str = "unknown",  # "public", "private", "sensitive", "pii"
        data_size: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.event_type = event_type
        self.source = source
        self.destination = destination
        self.data_classification = data_classification
        self.data_size = data_size
        self.metadata = metadata or {}
        self.timestamp = datetime.now()
        self.event_id = hashlib.sha256(
            f"{self.timestamp.isoformat()}:{self.event_type}:{self.source}:{self.destination}".encode()
        ).hexdigest()[:16]

class PrivacyViolation:
    """Represents a privacy violation."""
    
    def __init__(
        self,
        violation_type: str,
        description: str,
        severity: str = "medium",  # "low", "medium", "high", "critical"
        source_event: Optional[DataFlowEvent] = None,
        recommendations: Optional[List[str]] = None,
    ):
        self.violation_type = violation_type
        self.description = description
        self.severity = severity
        self.source_event = source_event
        self.recommendations = recommendations or []
        self.timestamp = datetime.now()
        self.violation_id = hashlib.sha256(
            f"{self.timestamp.isoformat()}:{self.violation_type}:{self.description}".encode()
        ).hexdigest()[:16]

class PrivacyAuditor:
    """Audits data flows and privacy compliance."""
    
    def __init__(self, network_monitor: Optional[NetworkMonitor] = None):
        """Initialize the privacy auditor."""
        self.config = get_config()
        self.network_monitor = network_monitor
        
        # Storage
        self.audit_dir = get_app_dir() / "audit"
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        
        # Tracking
        self.data_flows: List[DataFlowEvent] = []
        self.violations: List[PrivacyViolation] = []
        
        # Privacy rules
        self.privacy_rules = {
            "no_external_data_transfer": True,
            "no_pii_storage_unencrypted": True,
            "require_user_consent_external": True,
            "log_all_data_access": True,
            "require_data_classification": False,
        }
        
        # File patterns that might contain sensitive data
        self.sensitive_file_patterns = {
            r"\.ssh/.*": "ssh_keys",
            r"\.aws/credentials": "aws_credentials", 
            r"\.env": "environment_variables",
            r"password.*": "passwords",
            r"secret.*": "secrets",
            r"key.*": "cryptographic_keys",
            r"token.*": "authentication_tokens",
            r".*\.pem": "certificates",
            r".*\.key": "private_keys",
        }
        
        # Data classification patterns
        self.pii_patterns = [
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",  # Credit card
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
            r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # Phone number
        ]
        
        # Load existing audit data
        self._load_audit_data()
    
    def _load_audit_data(self):
        """Load existing audit data from disk."""
        try:
            # Load data flows
            flows_file = self.audit_dir / "data_flows.json"
            if flows_file.exists():
                with open(flows_file, 'r') as f:
                    flows_data = json.load(f)
                
                for flow_data in flows_data:
                    event = DataFlowEvent(
                        event_type=flow_data["event_type"],
                        source=flow_data["source"],
                        destination=flow_data["destination"],
                        data_classification=flow_data.get("data_classification", "unknown"),
                        data_size=flow_data.get("data_size", 0),
                        metadata=flow_data.get("metadata", {}),
                    )
                    event.timestamp = datetime.fromisoformat(flow_data["timestamp"])
                    event.event_id = flow_data["event_id"]
                    self.data_flows.append(event)
            
            # Load violations
            violations_file = self.audit_dir / "violations.json"
            if violations_file.exists():
                with open(violations_file, 'r') as f:
                    violations_data = json.load(f)
                
                for violation_data in violations_data:
                    violation = PrivacyViolation(
                        violation_type=violation_data["violation_type"],
                        description=violation_data["description"],
                        severity=violation_data.get("severity", "medium"),
                        recommendations=violation_data.get("recommendations", []),
                    )
                    violation.timestamp = datetime.fromisoformat(violation_data["timestamp"])
                    violation.violation_id = violation_data["violation_id"]
                    self.violations.append(violation)
        
        except Exception as e:
            logger.error(f"Failed to load audit data: {e}")
    
    def _save_audit_data(self):
        """Save audit data to disk."""
        try:
            # Save data flows
            flows_data = []
            for flow in self.data_flows[-1000:]:  # Keep last 1000 events
                flows_data.append({
                    "event_id": flow.event_id,
                    "timestamp": flow.timestamp.isoformat(),
                    "event_type": flow.event_type,
                    "source": flow.source,
                    "destination": flow.destination,
                    "data_classification": flow.data_classification,
                    "data_size": flow.data_size,
                    "metadata": flow.metadata,
                })
            
            flows_file = self.audit_dir / "data_flows.json"
            with open(flows_file, 'w') as f:
                json.dump(flows_data, f, indent=2)
            
            # Save violations
            violations_data = []
            for violation in self.violations:
                violations_data.append({
                    "violation_id": violation.violation_id,
                    "timestamp": violation.timestamp.isoformat(),
                    "violation_type": violation.violation_type,
                    "description": violation.description,
                    "severity": violation.severity,
                    "recommendations": violation.recommendations,
                })
            
            violations_file = self.audit_dir / "violations.json"
            with open(violations_file, 'w') as f:
                json.dump(violations_data, f, indent=2)
        
        except Exception as e:
            logger.error(f"Failed to save audit data: {e}")
    
    def log_data_flow(
        self,
        event_type: str,
        source: str,
        destination: str,
        data_size: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Log a data flow event."""
        # Classify the data
        data_classification = self._classify_data(source, destination, metadata)
        
        # Create event
        event = DataFlowEvent(
            event_type=event_type,
            source=source,
            destination=destination,
            data_classification=data_classification,
            data_size=data_size,
            metadata=metadata,
        )
        
        self.data_flows.append(event)
        
        # Check for violations
        self._check_privacy_violations(event)
        
        # Save data periodically
        if len(self.data_flows) % 100 == 0:
            self._save_audit_data()
        
        log_privacy_event(
            f"Data flow logged: {event_type}",
            f"{source} → {destination} ({data_classification})"
        )
    
    def _classify_data(
        self,
        source: str,
        destination: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Classify data based on source, destination, and content."""
        # Check for sensitive file patterns
        import re
        
        for pattern, classification in self.sensitive_file_patterns.items():
            if re.search(pattern, source, re.IGNORECASE):
                return "sensitive"
        
        # Check if it's a local operation
        if self._is_local_path(source) and self._is_local_path(destination):
            return "private"
        
        # Check if it involves external network
        if not self._is_local_path(destination):
            return "sensitive"  # Assume external transfers are sensitive
        
        # Check for PII patterns in metadata
        if metadata:
            content = str(metadata)
            for pattern in self.pii_patterns:
                if re.search(pattern, content):
                    return "pii"
        
        return "private"  # Default for local operations
    
    def _is_local_path(self, path: str) -> bool:
        """Check if a path is local (not a URL or external reference)."""
        return not (
            path.startswith(("http://", "https://", "ftp://", "ssh://")) or
            "." in path and not path.startswith("/") and not Path(path).exists()
        )
    
    def _check_privacy_violations(self, event: DataFlowEvent):
        """Check if an event violates privacy rules."""
        violations = []
        
        # Rule: No external data transfer
        if self.privacy_rules.get("no_external_data_transfer", False):
            if not self._is_local_path(event.destination):
                violations.append(PrivacyViolation(
                    violation_type="external_data_transfer",
                    description=f"Data transfer to external destination: {event.destination}",
                    severity="high",
                    source_event=event,
                    recommendations=[
                        "Review if external transfer is necessary",
                        "Ensure data is encrypted",
                        "Get user consent",
                    ]
                ))
        
        # Rule: No PII storage unencrypted
        if self.privacy_rules.get("no_pii_storage_unencrypted", False):
            if event.data_classification == "pii" and event.event_type == "file_write":
                # Check if file is encrypted (simplified check)
                if not self._is_file_encrypted(event.destination):
                    violations.append(PrivacyViolation(
                        violation_type="unencrypted_pii_storage",
                        description=f"PII stored unencrypted: {event.destination}",
                        severity="critical",
                        source_event=event,
                        recommendations=[
                            "Encrypt files containing PII",
                            "Use secure storage mechanisms",
                            "Consider data anonymization",
                        ]
                    ))
        
        # Rule: Require user consent for external operations
        if self.privacy_rules.get("require_user_consent_external", False):
            if not self._is_local_path(event.destination):
                # Check if consent was given (look for consent in metadata)
                consent_given = (
                    event.metadata and
                    event.metadata.get("user_consent", False)
                )
                
                if not consent_given:
                    violations.append(PrivacyViolation(
                        violation_type="missing_user_consent",
                        description=f"External operation without user consent: {event.destination}",
                        severity="medium",
                        source_event=event,
                        recommendations=[
                            "Request user consent before external operations",
                            "Implement consent tracking",
                        ]
                    ))
        
        # Add violations
        for violation in violations:
            self.violations.append(violation)
            log_privacy_event(
                f"Privacy violation detected: {violation.violation_type}",
                violation.description
            )
    
    def _is_file_encrypted(self, file_path: str) -> bool:
        """Check if a file is encrypted (simplified heuristic)."""
        try:
            path = Path(file_path)
            if not path.exists():
                return False
            
            # Check file extension
            if path.suffix in [".enc", ".gpg", ".aes"]:
                return True
            
            # Check file header for common encryption signatures
            with open(path, 'rb') as f:
                header = f.read(16)
                
                # Common encryption headers
                encrypted_headers = [
                    b'\x85\x01\x0C\x00',  # GPG
                    b'Salted__',  # OpenSSL
                    b'AES',  # Some AES implementations
                ]
                
                for enc_header in encrypted_headers:
                    if header.startswith(enc_header):
                        return True
            
            return False
        
        except Exception:
            return False
    
    def run_audit(self, days: int = 7) -> Dict[str, Any]:
        """Run a comprehensive privacy audit."""
        log_privacy_event("Starting privacy audit")
        
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_flows = [
            flow for flow in self.data_flows
            if flow.timestamp >= cutoff_date
        ]
        
        recent_violations = [
            violation for violation in self.violations
            if violation.timestamp >= cutoff_date
        ]
        
        # Analyze data flows
        flow_analysis = self._analyze_data_flows(recent_flows)
        
        # Check for policy compliance
        compliance_check = self._check_policy_compliance(recent_flows)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(recent_violations)
        
        # Create audit report
        audit_report = {
            "audit_timestamp": datetime.now().isoformat(),
            "audit_period_days": days,
            "summary": {
                "total_data_flows": len(recent_flows),
                "total_violations": len(recent_violations),
                "critical_violations": len([v for v in recent_violations if v.severity == "critical"]),
                "high_violations": len([v for v in recent_violations if v.severity == "high"]),
                "compliance_score": compliance_check["compliance_score"],
            },
            "data_flow_analysis": flow_analysis,
            "policy_compliance": compliance_check,
            "violations": [
                {
                    "id": v.violation_id,
                    "type": v.violation_type,
                    "description": v.description,
                    "severity": v.severity,
                    "timestamp": v.timestamp.isoformat(),
                    "recommendations": v.recommendations,
                }
                for v in recent_violations
            ],
            "recommendations": recommendations,
        }
        
        # Save audit report
        self._save_audit_report(audit_report)
        
        log_privacy_event(
            "Privacy audit completed",
            f"Found {len(recent_violations)} violations, compliance score: {compliance_check['compliance_score']}%"
        )
        
        return audit_report
    
    def _analyze_data_flows(self, flows: List[DataFlowEvent]) -> Dict[str, Any]:
        """Analyze data flows for patterns."""
        if not flows:
            return {"total_flows": 0}
        
        # Categorize flows
        by_type = {}
        by_classification = {}
        external_transfers = []
        
        for flow in flows:
            by_type[flow.event_type] = by_type.get(flow.event_type, 0) + 1
            by_classification[flow.data_classification] = by_classification.get(flow.data_classification, 0) + 1
            
            if not self._is_local_path(flow.destination):
                external_transfers.append(flow)
        
        return {
            "total_flows": len(flows),
            "by_type": by_type,
            "by_classification": by_classification,
            "external_transfers": len(external_transfers),
            "total_data_transferred": sum(flow.data_size for flow in flows),
        }
    
    def _check_policy_compliance(self, flows: List[DataFlowEvent]) -> Dict[str, Any]:
        """Check compliance with privacy policies."""
        violations_count = len([
            v for v in self.violations
            if any(flow.event_id == v.source_event.event_id for flow in flows if v.source_event)
        ])
        
        total_operations = len(flows)
        compliance_score = 100
        
        if total_operations > 0:
            violation_rate = violations_count / total_operations
            compliance_score = max(0, 100 - (violation_rate * 100))
        
        return {
            "compliance_score": round(compliance_score, 2),
            "total_operations": total_operations,
            "violations": violations_count,
            "policies_checked": list(self.privacy_rules.keys()),
            "external_transfers": len([
                flow for flow in flows
                if not self._is_local_path(flow.destination)
            ]),
        }
    
    def _generate_recommendations(self, violations: List[PrivacyViolation]) -> List[str]:
        """Generate privacy improvement recommendations."""
        recommendations = set()
        
        # General recommendations
        recommendations.add("Enable network monitoring for better visibility")
        recommendations.add("Regularly review and update privacy policies")
        recommendations.add("Implement data encryption for sensitive information")
        
        # Violation-specific recommendations
        violation_types = set(v.violation_type for v in violations)
        
        if "external_data_transfer" in violation_types:
            recommendations.add("Minimize external data transfers")
            recommendations.add("Implement user consent for external operations")
        
        if "unencrypted_pii_storage" in violation_types:
            recommendations.add("Encrypt all files containing PII")
            recommendations.add("Implement secure data storage practices")
        
        if "missing_user_consent" in violation_types:
            recommendations.add("Implement consent management system")
            recommendations.add("Always request permission before external operations")
        
        return sorted(list(recommendations))
    
    def _save_audit_report(self, report: Dict[str, Any]):
        """Save audit report to disk."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.audit_dir / f"audit_report_{timestamp}.json"
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        log_privacy_event(f"Audit report saved: {report_file}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get privacy auditing statistics."""
        return {
            "total_data_flows": len(self.data_flows),
            "total_violations": len(self.violations),
            "audit_dir": str(self.audit_dir),
            "privacy_rules": self.privacy_rules,
            "critical_violations": len([v for v in self.violations if v.severity == "critical"]),
            "high_violations": len([v for v in self.violations if v.severity == "high"]),
            "recent_flows_24h": len([
                flow for flow in self.data_flows
                if (datetime.now() - flow.timestamp).days < 1
            ]),
        }