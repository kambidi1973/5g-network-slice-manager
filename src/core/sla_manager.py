"""
SLA (Service Level Agreement) enforcement engine.

Validates network slice performance against contracted SLA profiles
and generates violation reports when thresholds are breached.

References:
    - GSMA NG.116: Generic Network Slice Template — SLA attributes
    - 3GPP TS 28.554: 5G End-to-end KPIs
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SlaProfile:
    """
    SLA performance thresholds for a network slice.

    Based on GSMA NG.116 Service Level Specification attributes.
    """
    sla_id: str = ""
    nsi_id: str = ""
    latency_ms: float = 10.0
    throughput_mbps: float = 100.0
    reliability_pct: float = 99.9
    availability_pct: float = 99.9
    jitter_ms: float = 5.0
    packet_loss_pct: float = 0.1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sla_id": self.sla_id,
            "nsi_id": self.nsi_id,
            "latency_ms": self.latency_ms,
            "throughput_mbps": self.throughput_mbps,
            "reliability_pct": self.reliability_pct,
            "availability_pct": self.availability_pct,
            "jitter_ms": self.jitter_ms,
            "packet_loss_pct": self.packet_loss_pct,
        }


@dataclass
class SlaViolation:
    """Record of a single SLA violation event."""
    violation_id: str = ""
    nsi_id: str = ""
    metric: str = ""
    threshold: float = 0.0
    actual: float = 0.0
    severity: str = "WARNING"
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__


class SlaManager:
    """
    Manages SLA profiles and performs compliance checks.

    Compares real-time KPI measurements against contracted SLA
    thresholds and tracks violation history.
    """

    def __init__(self):
        self._profiles: Dict[str, SlaProfile] = {}
        self._violations: List[SlaViolation] = []
        self._violation_counter = 0

    def register_profile(self, profile: SlaProfile) -> None:
        """Register an SLA profile for a network slice."""
        self._profiles[profile.nsi_id] = profile
        logger.info("SLA profile %s registered for slice %s", profile.sla_id, profile.nsi_id)

    def check_compliance(self, nsi_id: str, kpi_data: Dict[str, float]) -> List[SlaViolation]:
        """
        Check current KPIs against the SLA profile for the given slice.

        Returns a list of any new violations detected.
        """
        profile = self._profiles.get(nsi_id)
        if profile is None:
            return []

        new_violations: List[SlaViolation] = []
        now = datetime.now(timezone.utc).isoformat()

        checks = [
            ("latency_ms", kpi_data.get("latency_ms"), profile.latency_ms, "gt"),
            ("jitter_ms", kpi_data.get("jitter_ms"), profile.jitter_ms, "gt"),
            ("packet_loss_pct", kpi_data.get("packet_loss_pct"), profile.packet_loss_pct, "gt"),
            ("throughput_mbps", kpi_data.get("throughput_mbps"), profile.throughput_mbps, "lt"),
            ("reliability_pct", kpi_data.get("reliability_pct"), profile.reliability_pct, "lt"),
            ("availability_pct", kpi_data.get("availability_pct"), profile.availability_pct, "lt"),
        ]

        for metric, actual, threshold, direction in checks:
            if actual is None:
                continue
            violated = (direction == "gt" and actual > threshold) or (
                direction == "lt" and actual < threshold
            )
            if violated:
                self._violation_counter += 1
                severity = "CRITICAL" if abs(actual - threshold) / max(threshold, 0.001) > 0.2 else "WARNING"
                v = SlaViolation(
                    violation_id=f"VIO-{self._violation_counter:06d}",
                    nsi_id=nsi_id,
                    metric=metric,
                    threshold=threshold,
                    actual=actual,
                    severity=severity,
                    timestamp=now,
                )
                new_violations.append(v)
                self._violations.append(v)
                logger.warning("SLA violation: slice=%s metric=%s actual=%.2f threshold=%.2f", nsi_id, metric, actual, threshold)

        return new_violations

    def get_violations(
        self, nsi_id: Optional[str] = None, severity: Optional[str] = None
    ) -> List[SlaViolation]:
        """Retrieve violation history, optionally filtered."""
        result = self._violations
        if nsi_id:
            result = [v for v in result if v.nsi_id == nsi_id]
        if severity:
            result = [v for v in result if v.severity == severity]
        return result

    def get_profile(self, nsi_id: str) -> Optional[SlaProfile]:
        return self._profiles.get(nsi_id)
