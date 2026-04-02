# Nebius Helpdesk Automation Toolkit

A Python toolkit demonstrating Tier 1 helpdesk automation for an AI cloud platform environment. Built to showcase skills directly relevant to the Nebius Helpdesk Technician (Tier 1) role: Jira ITSM, Azure AD / M365, MDM asset tracking, network diagnostics, and AV room health monitoring.

## Modules

### `jira_itsm/` — Jira ITSM Automation
- **`ticket_classifier.py`** — Auto-categorise and prioritise incoming helpdesk tickets, assign to queues (L1-Hardware, L1-Network, L1-AV, L1-Onboarding, L2-Escalation), detect Tier 2 escalation triggers
- **`sla_monitor.py`** — SLA compliance tracking across P1–P4 priorities, breach detection and alerting, CSV export for reporting

### `azure_m365/` — Azure AD / Entra ID Automation
- **`user_provisioning.py`** — Onboarding and offboarding workflows via Microsoft Graph API: account creation, M365 license assignment, group membership, MFA enablement, session revocation
- **`mdm_asset_tracker.py`** — Intune MDM device inventory, compliance checking (encryption, antivirus, firewall, check-in freshness), offboarding device reclaim

### `network/` — Network Diagnostics
- **`connectivity_checker.py`** — TCP/IP, DNS resolution, DHCP lease, subnet membership checks for Tier 1 troubleshooting

### `av_support/` — AV & Meeting Room Health
- **`meeting_room_health.py`** — Zoom/Teams Room health monitoring: camera FPS, microphone level, speaker volume, display resolution, overdue health check alerts

## Architecture

```
nebius-helpdesk-automation-poc/
├── jira_itsm/
│   ├── ticket_classifier.py   # Ticket categorisation and routing
│   └── sla_monitor.py         # SLA compliance and reporting
├── azure_m365/
│   ├── user_provisioning.py   # Azure AD onboarding/offboarding
│   └── mdm_asset_tracker.py   # MDM device inventory
├── network/
│   └── connectivity_checker.py  # TCP/IP, DNS, DHCP diagnostics
├── av_support/
│   └── meeting_room_health.py  # AV room health checks
└── tests/
    ├── test_ticket_classifier.py  (21 tests)
    ├── test_sla_monitor.py        (12 tests)
    ├── test_user_provisioning.py  (17 tests)
    ├── test_mdm_asset_tracker.py  (17 tests)
    └── test_av_health.py          (19 tests)
```

## Quick Start

```bash
pip install pytest
pytest tests/ -v -p no:asyncio
```

## Test Coverage

86 tests across 5 test modules covering:
- Ticket classification by keyword and priority
- SLA deadline calculation and breach detection
- User onboarding and offboarding lifecycle
- Error handling (API failures, missing IDs, exhausted pools)
- MDM compliance checks and device lifecycle
- AV device health (camera FPS, mic level, speaker volume, resolution)
- Network diagnostics (DNS, TCP, DHCP, subnet)

## Skills Demonstrated

| JD Requirement | Module |
|---|---|
| Jira ITSM ticketing | `jira_itsm/ticket_classifier.py`, `sla_monitor.py` |
| Microsoft Azure / Entra ID | `azure_m365/user_provisioning.py` |
| MDM / Mobile Device Management | `azure_m365/mdm_asset_tracker.py` |
| TCP/IP, DNS, DHCP networking | `network/connectivity_checker.py` |
| AV systems support | `av_support/meeting_room_health.py` |
| Onboarding / offboarding | `azure_m365/user_provisioning.py`, `mdm_asset_tracker.py` |
| Documentation and KB | This README and inline module docstrings |
