"""
Jira SLA Monitor
Tracks SLA compliance for open Tier 1 tickets, fires alerts for breaches,
and generates a compliance report for Tier 1 helpdesk management.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import csv
import io


@dataclass
class SLATicket:
    ticket_id: str
    summary: str
    priority: str
    created_at: datetime
    first_response_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    category: str = "general"
    reporter: str = ""

    # SLA targets by priority (response / resolution in minutes)
    SLA_TARGETS: dict = field(default_factory=lambda: {
        "P1": {"response": 15, "resolution": 60},
        "P2": {"response": 30, "resolution": 240},
        "P3": {"response": 60, "resolution": 480},
        "P4": {"response": 240, "resolution": 1440},
    })

    @property
    def response_sla_target_minutes(self) -> int:
        return self.SLA_TARGETS.get(self.priority, self.SLA_TARGETS["P3"])["response"]

    @property
    def resolution_sla_target_minutes(self) -> int:
        return self.SLA_TARGETS.get(self.priority, self.SLA_TARGETS["P3"])["resolution"]

    @property
    def response_deadline(self) -> datetime:
        return self.created_at + timedelta(minutes=self.response_sla_target_minutes)

    @property
    def resolution_deadline(self) -> datetime:
        return self.created_at + timedelta(minutes=self.resolution_sla_target_minutes)

    def response_sla_met(self, as_of: Optional[datetime] = None) -> Optional[bool]:
        if self.first_response_at is None:
            ref = as_of or datetime.now()
            return ref <= self.response_deadline
        return self.first_response_at <= self.response_deadline

    def resolution_sla_met(self, as_of: Optional[datetime] = None) -> Optional[bool]:
        if self.resolved_at is None:
            ref = as_of or datetime.now()
            return ref <= self.resolution_deadline
        return self.resolved_at <= self.resolution_deadline

    def minutes_overdue(self, deadline: datetime, as_of: Optional[datetime] = None) -> float:
        ref = as_of or datetime.now()
        delta = (ref - deadline).total_seconds() / 60
        return max(0.0, delta)


@dataclass
class SLAReport:
    generated_at: datetime
    total_tickets: int
    response_met: int
    response_breached: int
    resolution_met: int
    resolution_breached: int
    open_tickets: int
    breached_tickets: list[dict] = field(default_factory=list)

    @property
    def response_compliance_pct(self) -> float:
        total = self.response_met + self.response_breached
        return (self.response_met / total * 100) if total else 0.0

    @property
    def resolution_compliance_pct(self) -> float:
        total = self.resolution_met + self.resolution_breached
        return (self.resolution_met / total * 100) if total else 0.0


class SLAMonitor:
    """Monitors SLA compliance across a set of Tier 1 helpdesk tickets."""

    def __init__(self, tickets: list[SLATicket]):
        self.tickets = tickets

    def check_breaches(self, as_of: Optional[datetime] = None) -> list[dict]:
        """Return list of currently breached or at-risk tickets."""
        ref = as_of or datetime.now()
        breached = []
        for t in self.tickets:
            issues = []
            if not t.response_sla_met(ref):
                overdue = t.minutes_overdue(t.response_deadline, ref)
                issues.append(f"Response SLA breached by {overdue:.0f} min")
            if not t.resolution_sla_met(ref):
                overdue = t.minutes_overdue(t.resolution_deadline, ref)
                issues.append(f"Resolution SLA breached by {overdue:.0f} min")
            if issues:
                breached.append({
                    "ticket_id": t.ticket_id,
                    "priority": t.priority,
                    "summary": t.summary,
                    "issues": issues,
                    "reporter": t.reporter,
                })
        return breached

    def generate_report(self, as_of: Optional[datetime] = None) -> SLAReport:
        ref = as_of or datetime.now()
        resp_met = resp_breach = res_met = res_breach = open_count = 0
        breached = []

        for t in self.tickets:
            if t.resolved_at is None:
                open_count += 1

            r_met = t.response_sla_met(ref)
            if r_met:
                resp_met += 1
            else:
                resp_breach += 1

            rl_met = t.resolution_sla_met(ref)
            if rl_met:
                res_met += 1
            else:
                res_breach += 1

            if not r_met or not rl_met:
                issues = []
                if not r_met:
                    issues.append("Response SLA breached")
                if not rl_met:
                    issues.append("Resolution SLA breached")
                breached.append({"ticket_id": t.ticket_id, "priority": t.priority,
                                  "summary": t.summary, "issues": issues})

        return SLAReport(
            generated_at=ref,
            total_tickets=len(self.tickets),
            response_met=resp_met,
            response_breached=resp_breach,
            resolution_met=res_met,
            resolution_breached=res_breach,
            open_tickets=open_count,
            breached_tickets=breached,
        )

    def export_csv(self, as_of: Optional[datetime] = None) -> str:
        ref = as_of or datetime.now()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ticket_id", "priority", "category", "response_sla_met",
                         "resolution_sla_met", "open", "summary"])
        for t in self.tickets:
            writer.writerow([
                t.ticket_id, t.priority, t.category,
                t.response_sla_met(ref), t.resolution_sla_met(ref),
                t.resolved_at is None, t.summary,
            ])
        return output.getvalue()


def make_sample_tickets(base: datetime) -> list[SLATicket]:
    return [
        SLATicket("TKT-001", "VPN down", "P2", base - timedelta(minutes=25),
                  first_response_at=base - timedelta(minutes=20),
                  resolved_at=base - timedelta(minutes=5), category="connectivity"),
        SLATicket("TKT-002", "New starter setup", "P3", base - timedelta(minutes=90),
                  first_response_at=base - timedelta(minutes=80), category="onboarding"),
        SLATicket("TKT-003", "AV room fault", "P3", base - timedelta(minutes=500),
                  first_response_at=base - timedelta(minutes=490), category="av"),
        SLATicket("TKT-004", "Azure AD lockout — exec", "P1", base - timedelta(minutes=20),
                  category="access"),
        SLATicket("TKT-005", "Outlook slow", "P4", base - timedelta(minutes=300),
                  first_response_at=base - timedelta(minutes=290),
                  resolved_at=base - timedelta(minutes=10), category="software"),
    ]


if __name__ == "__main__":
    now = datetime(2026, 4, 2, 10, 0, 0)
    tickets = make_sample_tickets(now)
    monitor = SLAMonitor(tickets)
    report = monitor.generate_report(as_of=now)
    print(f"Total tickets: {report.total_tickets}")
    print(f"Response compliance: {report.response_compliance_pct:.1f}%")
    print(f"Resolution compliance: {report.resolution_compliance_pct:.1f}%")
    print(f"Open tickets: {report.open_tickets}")
    if report.breached_tickets:
        print("Breached tickets:")
        for b in report.breached_tickets:
            print(f"  {b['ticket_id']} ({b['priority']}): {', '.join(b['issues'])}")
