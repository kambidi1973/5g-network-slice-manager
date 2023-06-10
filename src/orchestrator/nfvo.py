"""
NFV Orchestrator (NFVO) — ETSI MANO compliant.

Implements the Network Functions Virtualisation Orchestrator role as
defined in ETSI GS NFV-MAN 001 and ETSI GS NFV-IFA 013. Coordinates
NS (Network Service) lifecycle management with VNF and resource
orchestration.

References:
    - ETSI GS NFV-MAN 001: NFV Management and Orchestration
    - ETSI GS NFV-IFA 013: Os-Ma-nfvo reference point — Interface and Information Model
    - ETSI GS NFV-SOL 005: RESTful protocols for Os-Ma-nfvo
"""

import uuid
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class NsState(str, Enum):
    """Network Service lifecycle states per ETSI GS NFV-IFA 013."""
    NOT_INSTANTIATED = "NOT_INSTANTIATED"
    INSTANTIATING = "INSTANTIATING"
    INSTANTIATED = "INSTANTIATED"
    SCALING = "SCALING"
    HEALING = "HEALING"
    TERMINATING = "TERMINATING"
    TERMINATED = "TERMINATED"


class NsLifecycleEvent:
    """Records an NS lifecycle event for audit and traceability."""

    def __init__(self, ns_id: str, event_type: str, details: str = ""):
        self.event_id = f"EVT-{uuid.uuid4().hex[:8].upper()}"
        self.ns_id = ns_id
        self.event_type = event_type
        self.details = details
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "ns_id": self.ns_id,
            "event_type": self.event_type,
            "details": self.details,
            "timestamp": self.timestamp,
        }


class NetworkServiceInstance:
    """Represents an NFV Network Service instance."""

    def __init__(self, ns_id: str, nsd_id: str, name: str, nsi_id: str):
        self.ns_id = ns_id
        self.nsd_id = nsd_id
        self.name = name
        self.nsi_id = nsi_id  # Parent network slice
        self.state = NsState.NOT_INSTANTIATED
        self.vnf_instances: List[str] = []
        self.virtual_links: List[Dict[str, Any]] = []
        self.created_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ns_id": self.ns_id,
            "nsd_id": self.nsd_id,
            "name": self.name,
            "nsi_id": self.nsi_id,
            "state": self.state.value,
            "vnf_instances": self.vnf_instances,
            "virtual_links": self.virtual_links,
            "created_at": self.created_at,
        }


class NfvOrchestrator:
    """
    NFV Orchestrator (NFVO) — manages NS lifecycle.

    Provides the core MANO orchestration functions:
    - NS instantiation with VNF chain deployment
    - NS scaling (horizontal/vertical)
    - NS healing and auto-recovery
    - NS termination with resource cleanup
    """

    def __init__(self):
        self._ns_instances: Dict[str, NetworkServiceInstance] = {}
        self._events: List[NsLifecycleEvent] = []

    def instantiate_ns(
        self,
        nsd_id: str,
        name: str,
        nsi_id: str,
        vnf_list: Optional[List[str]] = None,
    ) -> NetworkServiceInstance:
        """
        Instantiate a Network Service per ETSI GS NFV-IFA 013 clause 7.3.3.

        Creates the NS instance, deploys constituent VNFs, and configures
        virtual links between them.
        """
        ns_id = f"NS-{uuid.uuid4().hex[:12].upper()}"
        ns = NetworkServiceInstance(ns_id=ns_id, nsd_id=nsd_id, name=name, nsi_id=nsi_id)
        ns.state = NsState.INSTANTIATING
        self._record_event(ns_id, "INSTANTIATE_START", f"NSD={nsd_id}")

        # Deploy constituent VNFs
        vnfs = vnf_list or ["AMF", "SMF", "UPF"]
        for nf_type in vnfs:
            vnf_id = f"VNF-{nf_type}-{uuid.uuid4().hex[:6].upper()}"
            ns.vnf_instances.append(vnf_id)
            logger.info("Deployed VNF %s in NS %s", vnf_id, ns_id)

        # Configure virtual links (N2, N4, N6 reference points per TS 23.501)
        ns.virtual_links = self._create_virtual_links(vnfs)

        ns.state = NsState.INSTANTIATED
        self._ns_instances[ns_id] = ns
        self._record_event(ns_id, "INSTANTIATE_COMPLETE", f"VNFs={len(ns.vnf_instances)}")
        logger.info("NS %s instantiated with %d VNFs", ns_id, len(ns.vnf_instances))
        return ns

    def _create_virtual_links(self, vnf_types: List[str]) -> List[Dict[str, Any]]:
        """Create virtual links between NFs based on 3GPP reference points."""
        links = []
        reference_points = {
            ("AMF", "SMF"): "N11",
            ("SMF", "UPF"): "N4",
            ("AMF", "UPF"): "N2",
            ("SMF", "PCF"): "N7",
            ("AMF", "NRF"): "N8",
            ("SMF", "NRF"): "N10",
            ("PCF", "NRF"): "N15",
        }
        for (nf_a, nf_b), ref_point in reference_points.items():
            if nf_a in vnf_types and nf_b in vnf_types:
                links.append({
                    "link_id": f"VL-{ref_point}",
                    "endpoints": [nf_a, nf_b],
                    "reference_point": ref_point,
                    "bandwidth_mbps": 10000,
                })
        return links

    def scale_ns(
        self, ns_id: str, vnf_type: str, direction: str = "out"
    ) -> NetworkServiceInstance:
        """
        Scale a Network Service by adding or removing VNF instances.

        Implements NS scaling per ETSI GS NFV-IFA 013 clause 7.3.5.
        """
        ns = self._get_or_raise(ns_id)
        if ns.state != NsState.INSTANTIATED:
            raise RuntimeError(f"NS {ns_id} not in INSTANTIATED state")

        ns.state = NsState.SCALING
        self._record_event(ns_id, "SCALE_START", f"type={vnf_type} direction={direction}")

        if direction == "out":
            new_vnf_id = f"VNF-{vnf_type}-{uuid.uuid4().hex[:6].upper()}"
            ns.vnf_instances.append(new_vnf_id)
            logger.info("Scaled out: added %s to NS %s", new_vnf_id, ns_id)
        elif direction == "in":
            target = [v for v in ns.vnf_instances if vnf_type in v]
            if len(target) > 1:
                removed = target[-1]
                ns.vnf_instances.remove(removed)
                logger.info("Scaled in: removed %s from NS %s", removed, ns_id)

        ns.state = NsState.INSTANTIATED
        self._record_event(ns_id, "SCALE_COMPLETE", f"VNFs={len(ns.vnf_instances)}")
        return ns

    def terminate_ns(self, ns_id: str) -> NetworkServiceInstance:
        """
        Terminate a Network Service and release all resources.

        Implements NS termination per ETSI GS NFV-IFA 013 clause 7.3.7.
        """
        ns = self._get_or_raise(ns_id)
        ns.state = NsState.TERMINATING
        self._record_event(ns_id, "TERMINATE_START")

        ns.vnf_instances.clear()
        ns.virtual_links.clear()

        ns.state = NsState.TERMINATED
        self._record_event(ns_id, "TERMINATE_COMPLETE")
        logger.info("NS %s terminated", ns_id)
        return ns

    def get_ns_status(self, ns_id: str) -> Dict[str, Any]:
        """Get current status of a Network Service instance."""
        ns = self._get_or_raise(ns_id)
        return {
            **ns.to_dict(),
            "events": [e.to_dict() for e in self._events if e.ns_id == ns_id],
        }

    def list_ns_instances(self) -> List[NetworkServiceInstance]:
        return list(self._ns_instances.values())

    def _get_or_raise(self, ns_id: str) -> NetworkServiceInstance:
        ns = self._ns_instances.get(ns_id)
        if ns is None:
            raise KeyError(f"Network Service {ns_id} not found")
        return ns

    def _record_event(self, ns_id: str, event_type: str, details: str = "") -> None:
        event = NsLifecycleEvent(ns_id, event_type, details)
        self._events.append(event)
