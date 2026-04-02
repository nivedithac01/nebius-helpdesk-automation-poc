"""Tests for Jira SLA Monitor."""
import pytest
from datetime import datetime, timedelta
from jira_itsm.sla_monitor import SLATicket, SLAMonitor, SLAReport, make_sample_tickets


@pytest.fixture
def base_time():
    return datetime(2026, 4, 2, 10, 0, 0)


@pytest.fixture
def sample_tickets(base_time):
    return make_sample_tickets(base_time)


@pytest.fixture
def monitor(sample_tickets):
    return SLAMonitor(sample_tickets)


class TestSLATicket:
    def test_response_deadline_p1(self, base_time):
        t = SLATicket("T1", "Critical", "P1", base_time)
        assert t.response_deadline == base_time + timedelta(minutes=15)

    def test_response_deadline_p2(self, base_time):
        t = SLATicket("T1", "High", "P2", base_time)
        assert t.response_deadline == base_time + timedelta(minutes=30)

    def test_response_deadline_p3(self, base_time):
        t = SLATicket("T1", "Medium", "P3", base_time)
        assert t.response_deadline == base_time + timedelta(minutes=60)

    def test_resolution_deadline_p1(self, base_time):
        t = SLATicket("T1", "Critical", "P1", base_time)
        assert t.resolution_deadline == base_time + timedelta(minutes=60)

    def test_response_sla_met_when_responded_in_time(self, base_time):
        t = SLATicket("T1", "Test", "P2", base_time,
                      first_response_at=base_time + timedelta(minutes=25))
        assert t.response_sla_met() is True

    def test_response_sla_breached_when_responded_late(self, base_time):
        t = SLATicket("T1", "Test", "P2", base_time,
                      first_response_at=base_time + timedelta(minutes=45))
        assert t.response_sla_met() is False

    def test_resolution_sla_met_when_resolved_in_time(self, base_time):
        t = SLATicket("T1", "Test", "P3", base_time,
                      resolved_at=base_time + timedelta(minutes=400))
        assert t.resolution_sla_met() is True

    def test_resolution_sla_breached_when_resolved_late(self, base_time):
        t = SLATicket("T1", "Test", "P3", base_time,
                      resolved_at=base_time + timedelta(minutes=600))
        assert t.resolution_sla_met() is False

    def test_open_ticket_evaluated_at_given_time(self, base_time):
        t = SLATicket("T1", "Test", "P1", base_time)
        # Evaluated 10 minutes after creation — still within P1 response window (15min)
        still_ok = t.response_sla_met(as_of=base_time + timedelta(minutes=10))
        assert still_ok is True
        # Evaluated 20 minutes after — P1 response window exceeded
        now_breached = t.response_sla_met(as_of=base_time + timedelta(minutes=20))
        assert now_breached is False

    def test_minutes_overdue_zero_when_not_overdue(self, base_time):
        t = SLATicket("T1", "Test", "P3", base_time)
        overdue = t.minutes_overdue(base_time + timedelta(minutes=90),
                                    as_of=base_time + timedelta(minutes=30))
        assert overdue == 0.0

    def test_minutes_overdue_positive_when_overdue(self, base_time):
        t = SLATicket("T1", "Test", "P3", base_time)
        overdue = t.minutes_overdue(base_time + timedelta(minutes=30),
                                    as_of=base_time + timedelta(minutes=90))
        assert overdue == 60.0


class TestSLAMonitor:
    def test_report_has_correct_total(self, monitor, sample_tickets):
        report = monitor.generate_report(as_of=datetime(2026, 4, 2, 10, 0, 0))
        assert report.total_tickets == len(sample_tickets)

    def test_open_tickets_count(self, monitor, sample_tickets, base_time):
        report = monitor.generate_report(as_of=base_time)
        open_count = sum(1 for t in sample_tickets if t.resolved_at is None)
        assert report.open_tickets == open_count

    def test_response_compliance_pct_range(self, monitor, base_time):
        report = monitor.generate_report(as_of=base_time)
        assert 0.0 <= report.response_compliance_pct <= 100.0

    def test_resolution_compliance_pct_range(self, monitor, base_time):
        report = monitor.generate_report(as_of=base_time)
        assert 0.0 <= report.resolution_compliance_pct <= 100.0

    def test_breach_check_returns_list(self, monitor, base_time):
        breached = monitor.check_breaches(as_of=base_time)
        assert isinstance(breached, list)

    def test_breach_has_required_fields(self, monitor, base_time):
        breached = monitor.check_breaches(as_of=base_time)
        for b in breached:
            assert "ticket_id" in b
            assert "priority" in b
            assert "issues" in b

    def test_fully_resolved_tickets_not_breached(self, base_time):
        t = SLATicket("T1", "Resolved fast", "P3", base_time,
                      first_response_at=base_time + timedelta(minutes=10),
                      resolved_at=base_time + timedelta(minutes=200))
        monitor = SLAMonitor([t])
        report = monitor.generate_report(as_of=base_time + timedelta(minutes=300))
        assert report.response_met == 1
        assert report.resolution_met == 1

    def test_export_csv_contains_header(self, monitor):
        csv_output = monitor.export_csv()
        assert "ticket_id" in csv_output
        assert "priority" in csv_output
        assert "response_sla_met" in csv_output

    def test_export_csv_row_count(self, monitor, sample_tickets):
        csv_output = monitor.export_csv()
        lines = [l for l in csv_output.strip().split("\n") if l]
        assert len(lines) == len(sample_tickets) + 1  # +1 for header
