"""
Jira ITSM Ticket Classifier
Tier 1 helpdesk automation: auto-categorise and prioritise incoming tickets,
assign to appropriate queue, and generate escalation recommendations.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import re


CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "hardware": ["laptop", "monitor", "keyboard", "mouse", "printer", "headset",
                 "dock", "usb", "screen", "workstation", "desktop", "cable"],
    "software": ["install", "update", "crash", "error", "freeze", "slow", "app",
                 "application", "license", "software", "outlook", "teams", "zoom"],
    "connectivity": ["wifi", "vpn", "network", "internet", "ethernet", "dns",
                     "dhcp", "tcp", "ip", "connection", "offline", "cannot connect"],
    "access": ["password", "reset", "locked", "mfa", "2fa", "azure ad", "login",
               "account", "permission", "entra", "okta", "sso", "access denied"],
    "av": ["projector", "zoom room", "teams room", "microphone", "speaker",
           "webcam", "camera", "meeting room", "av", "display", "hdmi"],
    "onboarding": ["new starter", "new employee", "onboard", "setup", "provision",
                   "new user", "new joiner", "first day", "laptop setup"],
    "offboarding": ["leaver", "offboard", "leaving", "last day", "return laptop",
                    "deactivate", "revoke access", "exit"],
    "asset": ["asset", "inventory", "serial number", "hardware request", "replacement",
              "device", "mobile", "phone", "ipad", "tablet", "mdm"],
}

PRIORITY_RULES: list[dict] = [
    {"keywords": ["cannot work", "business critical", "production down", "all staff"],
     "priority": "P1", "response_sla_minutes": 15},
    {"keywords": ["no access", "locked out", "urgent", "asap", "deadline"],
     "priority": "P2", "response_sla_minutes": 30},
    {"keywords": ["slow", "intermittent", "sometimes", "workaround"],
     "priority": "P4", "response_sla_minutes": 240},
]
DEFAULT_PRIORITY = {"priority": "P3", "response_sla_minutes": 60}

ESCALATION_TIER2_TRIGGERS = {
    "connectivity": ["routing", "dhcp server", "firewall", "vlan", "switch", "bgp"],
    "access": ["azure ad sync", "group policy", "conditional access", "entitlement"],
    "software": ["deployment", "msi", "group policy", "registry", "intune policy"],
}


@dataclass
class Ticket:
    ticket_id: str
    summary: str
    description: str
    reporter_email: str
    created_at: datetime = field(default_factory=datetime.now)
    category: str = ""
    priority: str = ""
    response_sla_deadline: Optional[datetime] = None
    escalate_to_tier2: bool = False
    escalation_reason: str = ""
    assigned_queue: str = "L1-General"
    status: str = "Open"
    resolution_notes: str = ""

    @property
    def full_text(self) -> str:
        return f"{self.summary} {self.description}".lower()


class TicketClassifier:
    """Classifies Jira tickets for Tier 1 routing and SLA assignment."""

    def classify(self, ticket: Ticket) -> Ticket:
        ticket.category = self._detect_category(ticket.full_text)
        priority_rule = self._detect_priority(ticket.full_text)
        ticket.priority = priority_rule["priority"]
        ticket.response_sla_deadline = (
            ticket.created_at + timedelta(minutes=priority_rule["response_sla_minutes"])
        )
        ticket.escalate_to_tier2, ticket.escalation_reason = self._check_escalation(
            ticket.full_text, ticket.category
        )
        ticket.assigned_queue = self._assign_queue(ticket.category, ticket.escalate_to_tier2)
        return ticket

    def _detect_category(self, text: str) -> str:
        scores: dict[str, int] = {}
        for cat, keywords in CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score:
                scores[cat] = score
        return max(scores, key=scores.get) if scores else "general"

    def _detect_priority(self, text: str) -> dict:
        for rule in PRIORITY_RULES:
            if any(kw in text for kw in rule["keywords"]):
                return rule
        return DEFAULT_PRIORITY

    def _check_escalation(self, text: str, category: str) -> tuple[bool, str]:
        triggers = ESCALATION_TIER2_TRIGGERS.get(category, [])
        for trigger in triggers:
            if trigger in text:
                return True, f"Complex {category} issue: '{trigger}' detected — Tier 2 required"
        return False, ""

    def _assign_queue(self, category: str, escalate: bool) -> str:
        if escalate:
            return "L2-Escalation"
        queue_map = {
            "hardware": "L1-Hardware",
            "software": "L1-Software",
            "connectivity": "L1-Network",
            "access": "L1-Access",
            "av": "L1-AV",
            "onboarding": "L1-Onboarding",
            "offboarding": "L1-Onboarding",
            "asset": "L1-Asset",
        }
        return queue_map.get(category, "L1-General")


def create_mock_tickets() -> list[Ticket]:
    return [
        Ticket("TKT-001", "Cannot connect to VPN from home",
               "Getting error: unable to reach vpn.nebius.com, checked wifi ok",
               "dev01@nebius.com"),
        Ticket("TKT-002", "New starter laptop setup needed",
               "New employee joining Monday, need MacBook provisioned with M365 and Zoom",
               "hr@nebius.com"),
        Ticket("TKT-003", "Projector in Conf Room B not displaying",
               "HDMI connected but projector showing no signal, meeting room av issue",
               "eng02@nebius.com"),
        Ticket("TKT-004", "Azure AD account locked - cannot work",
               "Locked out of Azure AD, all staff presentation in 10 mins, urgent",
               "exec01@nebius.com"),
        Ticket("TKT-005", "Outlook slow after latest update",
               "Outlook has been slow since the software update last week",
               "ops03@nebius.com"),
        Ticket("TKT-006", "DHCP server not assigning IPs in office",
               "Multiple machines cannot get dhcp ip address, looks like dhcp server issue",
               "netadmin@nebius.com"),
        Ticket("TKT-007", "Mobile phone MDM enrolment failed",
               "New iPhone cannot enrol in Intune MDM, getting certificate error",
               "sales01@nebius.com"),
        Ticket("TKT-008", "Employee leaving Friday - offboard access",
               "John Smith leaving Friday, need to offboard and revoke access to all systems",
               "hr@nebius.com"),
    ]


if __name__ == "__main__":
    classifier = TicketClassifier()
    tickets = create_mock_tickets()

    print(f"{'ID':<10} {'Category':<14} {'Priority':<6} {'Queue':<18} {'Escalate'}")
    print("-" * 70)
    for t in tickets:
        classifier.classify(t)
        esc = f"Yes — {t.escalation_reason[:30]}" if t.escalate_to_tier2 else "No"
        print(f"{t.ticket_id:<10} {t.category:<14} {t.priority:<6} {t.assigned_queue:<18} {esc}")
