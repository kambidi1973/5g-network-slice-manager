"""
Network Slice Template (NEST) management.

Implements the Network Slice Type (NEST) concept from GSMA NG.116 and
3GPP TS 28.541 for defining reusable slice blueprints.

References:
    - GSMA NG.116: Generic Network Slice Template
    - 3GPP TS 28.541: 5G NRM — Network slice NRM fragment
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from src.utils.constants import SST_EMBB, SST_URLLC, SST_MMTC, SST_LABELS

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "config" / "slice_templates"


@dataclass
class QosRequirements:
    """QoS requirements per GSMA NG.116 Service Level Attributes."""
    latency_ms: float = 10.0
    jitter_ms: float = 5.0
    throughput_dl_mbps: float = 100.0
    throughput_ul_mbps: float = 50.0
    reliability_pct: float = 99.9
    availability_pct: float = 99.9
    max_ue_count: int = 10000


@dataclass
class ResourceRequirements:
    """Compute and network resource requirements for the slice."""
    cpu_cores: int = 4
    memory_gb: float = 8.0
    storage_gb: float = 50.0
    bandwidth_gbps: float = 1.0


@dataclass
class SliceTemplate:
    """
    Network Slice Template (NEST).

    A NEST defines the characteristics and requirements for a particular
    type of network slice instance, including the NF chain, QoS targets,
    and resource requirements.
    """
    template_id: str = ""
    name: str = ""
    description: str = ""
    sst: int = SST_EMBB
    sd: str = "000001"
    qos_requirements: QosRequirements = field(default_factory=QosRequirements)
    resource_requirements: ResourceRequirements = field(default_factory=ResourceRequirements)
    nf_chain: List[str] = field(default_factory=lambda: ["AMF", "SMF", "UPF", "PCF", "NRF"])
    isolation_level: str = "shared"  # shared | dedicated
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "description": self.description,
            "s_nssai": {"sst": self.sst, "sd": self.sd},
            "qos_requirements": self.qos_requirements.__dict__,
            "resource_requirements": self.resource_requirements.__dict__,
            "nf_chain": self.nf_chain,
            "isolation_level": self.isolation_level,
            "tags": self.tags,
        }


class TemplateManager:
    """
    Manages Network Slice Templates (NEST).

    Loads templates from YAML files, validates them, and provides
    template instantiation for the slice manager.
    """

    def __init__(self, templates_dir: Optional[Path] = None):
        self._templates_dir = templates_dir or TEMPLATES_DIR
        self._templates: Dict[str, SliceTemplate] = {}

    def load_templates(self) -> int:
        """Load all YAML templates from the templates directory."""
        if not self._templates_dir.exists():
            logger.warning("Templates directory not found: %s", self._templates_dir)
            return 0

        count = 0
        for yaml_file in self._templates_dir.glob("*.yaml"):
            try:
                template = self._parse_template(yaml_file)
                if self.validate(template):
                    self._templates[template.template_id] = template
                    count += 1
                    logger.info("Loaded template: %s (%s)", template.name, template.template_id)
            except Exception as e:
                logger.error("Failed to load template %s: %s", yaml_file.name, e)
        return count

    def _parse_template(self, yaml_path: Path) -> SliceTemplate:
        """Parse a single YAML file into a SliceTemplate."""
        with open(yaml_path, "r") as f:
            data = yaml.safe_load(f)

        qos_data = data.get("qos_requirements", {})
        res_data = data.get("resource_requirements", {})

        return SliceTemplate(
            template_id=data.get("template_id", yaml_path.stem),
            name=data.get("name", ""),
            description=data.get("description", ""),
            sst=data.get("sst", SST_EMBB),
            sd=data.get("sd", "000001"),
            qos_requirements=QosRequirements(**qos_data) if qos_data else QosRequirements(),
            resource_requirements=ResourceRequirements(**res_data) if res_data else ResourceRequirements(),
            nf_chain=data.get("nf_chain", ["AMF", "SMF", "UPF", "PCF", "NRF"]),
            isolation_level=data.get("isolation_level", "shared"),
            tags=data.get("tags", []),
        )

    def validate(self, template: SliceTemplate) -> bool:
        """Validate a slice template against 3GPP constraints."""
        if template.sst not in SST_LABELS:
            logger.error("Invalid SST %d in template %s", template.sst, template.template_id)
            return False
        if template.qos_requirements.latency_ms <= 0:
            logger.error("Latency must be positive in template %s", template.template_id)
            return False
        if not template.nf_chain:
            logger.error("NF chain cannot be empty in template %s", template.template_id)
            return False
        if "AMF" not in template.nf_chain or "SMF" not in template.nf_chain:
            logger.error("NF chain must include AMF and SMF in template %s", template.template_id)
            return False
        return True

    def get_template(self, template_id: str) -> Optional[SliceTemplate]:
        return self._templates.get(template_id)

    def list_templates(self) -> List[SliceTemplate]:
        return list(self._templates.values())
