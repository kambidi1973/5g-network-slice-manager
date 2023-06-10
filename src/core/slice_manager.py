"""
Network Slice Lifecycle Manager.

Manages the full lifecycle of 5G network slice instances (NSI) as defined
in 3GPP TS 28.530 and TS 28.531. Handles instantiation, configuration,
activation, modification, and termination of network slices.

References:
    - 3GPP TS 28.530: Management and orchestration — Concepts, use cases and requirements
    - 3GPP TS 28.531: Provisioning (procedures for network slicing management)
    - 3GPP TS 23.501: System architecture for the 5G System
"""

import uuid
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from src.utils.constants import SST_EMBB, SST_URLLC, SST_MMTC, SST_LABELS

logger = logging.getLogger(__name__)


class SliceState(str, Enum):
    """
    Network Slice Instance lifecycle states per 3GPP TS 28.530.

    State transitions:
        INSTANTIATING -> CONFIGURING -> ACTIVE -> MODIFYING -> ACTIVE
                                                 -> TERMINATING -> TERMINATED
    """
    INSTANTIATING = "INSTANTIATING"
    CONFIGURING = "CONFIGURING"
    ACTIVE = "ACTIVE"
    MODIFYING = "MODIFYING"
    TERMINATING = "TERMINATING"
    TERMINATED = "TERMINATED"


class NetworkSliceInstance:
    """Represents a 5G Network Slice Instance (NSI)."""

    def __init__(
        self,
        nsi_id: str,
        name: str,
        sst: int,
        sd: str,
        state: SliceState,
        qos_profile: Optional[Dict[str, Any]] = None,
        resource_allocation: Optional[Dict[str, Any]] = None,
    ):
        self.nsi_id = nsi_id
        self.name = name
        self.s_nssai = {"sst": sst, "sd": sd}  # Single-NSSAI per TS 23.501
        self.state = state
        self.qos_profile = qos_profile or {}
        self.resource_allocation = resource_allocation or {}
        self.nf_instances: List[str] = []
        self.nssi_ids: List[str] = []  # Network Slice Subnet Instances
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.updated_at = self.created_at
        self.operational_state = "DISABLED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nsi_id": self.nsi_id,
            "name": self.name,
            "s_nssai": self.s_nssai,
            "state": self.state.value,
            "qos_profile": self.qos_profile,
            "resource_allocation": self.resource_allocation,
            "nf_instances": self.nf_instances,
            "nssi_ids": self.nssi_ids,
            "operational_state": self.operational_state,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# Default QoS profiles per slice type (3GPP TS 23.501 Section 5.7)
DEFAULT_QOS_PROFILES = {
    SST_EMBB: {
        "max_throughput_dl_mbps": 1000,
        "max_throughput_ul_mbps": 500,
        "latency_ms": 10,
        "reliability_pct": 99.9,
        "priority": 50,
    },
    SST_URLLC: {
        "max_throughput_dl_mbps": 100,
        "max_throughput_ul_mbps": 50,
        "latency_ms": 1,
        "reliability_pct": 99.999,
        "priority": 10,
    },
    SST_MMTC: {
        "max_throughput_dl_mbps": 10,
        "max_throughput_ul_mbps": 10,
        "latency_ms": 100,
        "reliability_pct": 99.0,
        "priority": 80,
        "max_device_density_per_km2": 1_000_000,
    },
}


class NetworkSliceManager:
    """
    Manages the lifecycle of 5G Network Slice Instances.

    Implements slice CRUDL operations following 3GPP TS 28.531
    management service procedures.
    """

    def __init__(self):
        self._slices: Dict[str, NetworkSliceInstance] = {}

    def create_slice(
        self,
        name: str,
        sst: int,
        sd: str = "000001",
        qos_profile: Optional[Dict[str, Any]] = None,
        resource_requirements: Optional[Dict[str, Any]] = None,
    ) -> NetworkSliceInstance:
        """
        Create and instantiate a new Network Slice Instance.

        Per 3GPP TS 28.531 clause 6.3.1 — createSliceInstance operation.
        """
        if sst not in SST_LABELS:
            raise ValueError(f"Invalid SST value: {sst}. Must be one of {list(SST_LABELS.keys())}")

        nsi_id = f"NSI-{uuid.uuid4().hex[:12].upper()}"
        slice_qos = qos_profile or DEFAULT_QOS_PROFILES.get(sst, {})

        nsi = NetworkSliceInstance(
            nsi_id=nsi_id,
            name=name,
            sst=sst,
            sd=sd,
            state=SliceState.INSTANTIATING,
            qos_profile=slice_qos,
            resource_allocation=resource_requirements or {},
        )
        self._slices[nsi_id] = nsi
        logger.info(
            "Slice instance created: nsi_id=%s, type=%s, state=%s",
            nsi_id, SST_LABELS.get(sst, "Unknown"), nsi.state.value,
        )

        # Transition through configuration to active
        self._configure_slice(nsi)
        return nsi

    def _configure_slice(self, nsi: NetworkSliceInstance) -> None:
        """Apply configuration and activate the slice."""
        nsi.state = SliceState.CONFIGURING
        nsi.updated_at = datetime.now(timezone.utc).isoformat()

        # Determine required NF chain based on slice type
        sst = nsi.s_nssai["sst"]
        if sst == SST_URLLC:
            nsi.nf_instances = ["AMF", "SMF", "UPF-LL", "PCF", "NRF"]
        elif sst == SST_MMTC:
            nsi.nf_instances = ["AMF", "SMF", "UPF", "PCF", "NRF", "NEF"]
        else:
            nsi.nf_instances = ["AMF", "SMF", "UPF", "PCF", "NRF"]

        nsi.state = SliceState.ACTIVE
        nsi.operational_state = "ENABLED"
        nsi.updated_at = datetime.now(timezone.utc).isoformat()
        logger.info("Slice %s is now ACTIVE", nsi.nsi_id)

    def modify_slice(
        self, nsi_id: str, updates: Dict[str, Any]
    ) -> NetworkSliceInstance:
        """
        Modify an active Network Slice Instance.

        Per 3GPP TS 28.531 clause 6.3.3 — modifySliceInstance operation.
        """
        nsi = self._get_or_raise(nsi_id)
        if nsi.state != SliceState.ACTIVE:
            raise RuntimeError(f"Slice {nsi_id} cannot be modified in state {nsi.state.value}")

        nsi.state = SliceState.MODIFYING
        nsi.updated_at = datetime.now(timezone.utc).isoformat()

        if "qos_profile" in updates:
            nsi.qos_profile.update(updates["qos_profile"])
        if "resource_allocation" in updates:
            nsi.resource_allocation.update(updates["resource_allocation"])
        if "name" in updates:
            nsi.name = updates["name"]

        nsi.state = SliceState.ACTIVE
        nsi.updated_at = datetime.now(timezone.utc).isoformat()
        logger.info("Slice %s modified successfully", nsi_id)
        return nsi

    def scale_slice(
        self, nsi_id: str, direction: str, factor: float = 1.5
    ) -> NetworkSliceInstance:
        """
        Scale slice resources horizontally or vertically.

        Args:
            nsi_id: Network Slice Instance identifier.
            direction: 'out' for scale-out, 'in' for scale-in.
            factor: Scaling multiplier.
        """
        nsi = self._get_or_raise(nsi_id)
        if nsi.state != SliceState.ACTIVE:
            raise RuntimeError(f"Slice {nsi_id} is not ACTIVE, cannot scale")

        nsi.state = SliceState.MODIFYING
        current = nsi.resource_allocation

        if direction == "out":
            current["cpu_cores"] = int(current.get("cpu_cores", 4) * factor)
            current["memory_gb"] = round(current.get("memory_gb", 8) * factor, 1)
        elif direction == "in":
            current["cpu_cores"] = max(1, int(current.get("cpu_cores", 4) / factor))
            current["memory_gb"] = max(1.0, round(current.get("memory_gb", 8) / factor, 1))

        nsi.state = SliceState.ACTIVE
        nsi.updated_at = datetime.now(timezone.utc).isoformat()
        logger.info("Slice %s scaled %s by factor %.1f", nsi_id, direction, factor)
        return nsi

    def terminate_slice(self, nsi_id: str) -> NetworkSliceInstance:
        """
        Terminate a Network Slice Instance and release resources.

        Per 3GPP TS 28.531 clause 6.3.4 — terminateSliceInstance operation.
        """
        nsi = self._get_or_raise(nsi_id)
        if nsi.state == SliceState.TERMINATED:
            raise RuntimeError(f"Slice {nsi_id} is already terminated")

        nsi.state = SliceState.TERMINATING
        nsi.updated_at = datetime.now(timezone.utc).isoformat()

        nsi.nf_instances.clear()
        nsi.nssi_ids.clear()
        nsi.resource_allocation = {}
        nsi.operational_state = "DISABLED"

        nsi.state = SliceState.TERMINATED
        nsi.updated_at = datetime.now(timezone.utc).isoformat()
        logger.info("Slice %s terminated", nsi_id)
        return nsi

    def get_slice(self, nsi_id: str) -> NetworkSliceInstance:
        """Get a single Network Slice Instance by ID."""
        return self._get_or_raise(nsi_id)

    def list_slices(
        self, state: Optional[SliceState] = None, sst: Optional[int] = None
    ) -> List[NetworkSliceInstance]:
        """List all slice instances, optionally filtered by state or SST."""
        slices = list(self._slices.values())
        if state:
            slices = [s for s in slices if s.state == state]
        if sst is not None:
            slices = [s for s in slices if s.s_nssai["sst"] == sst]
        return slices

    def _get_or_raise(self, nsi_id: str) -> NetworkSliceInstance:
        nsi = self._slices.get(nsi_id)
        if nsi is None:
            raise KeyError(f"Slice instance {nsi_id} not found")
        return nsi
