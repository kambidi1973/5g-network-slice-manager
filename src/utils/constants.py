"""
3GPP-defined constants for 5G network slicing.

References:
    - 3GPP TS 23.501: System architecture for the 5G System
    - 3GPP TS 28.530: Management and orchestration of networks and network slicing
    - 3GPP TS 28.541: 5G NRM (Network Resource Model)
"""

# Slice/Service Type (SST) values per 3GPP TS 23.501 Table 5.15.2.2-1
SST_EMBB = 1    # Enhanced Mobile Broadband
SST_URLLC = 2   # Ultra-Reliable Low-Latency Communications
SST_MMTC = 3    # Massive Machine-Type Communications
SST_V2X = 4     # Vehicle-to-Everything (operator-specific)

SST_LABELS = {
    SST_EMBB: "eMBB",
    SST_URLLC: "URLLC",
    SST_MMTC: "mMTC",
    SST_V2X: "V2X",
}

# Default Slice Differentiator (SD) values
SD_DEFAULT = "000001"

# 5G Core Network Function types (3GPP TS 23.501 Section 6)
NF_TYPES = ["AMF", "SMF", "UPF", "NRF", "NSSF", "PCF", "UDM", "AUSF", "NEF", "AF"]

# QoS Identifier (5QI) values per 3GPP TS 23.501 Table 5.7.4-1
QOS_5QI_CONVERSATIONAL_VOICE = 1
QOS_5QI_IMS_SIGNALLING = 5
QOS_5QI_VIDEO_GAMING = 8
QOS_5QI_TCP_DEFAULT = 9

# PLMN ID format
DEFAULT_MCC = "001"
DEFAULT_MNC = "01"
