"""Tests for Jira ITSM Ticket Classifier."""
import pytest
from datetime import datetime
from jira_itsm.ticket_classifier import Ticket, TicketClassifier, create_mock_tickets


@pytest.fixture
def classifier():
    return TicketClassifier()


@pytest.fixture
def base_time():
    return datetime(2026, 4, 2, 9, 0, 0)


class TestCategoryDetection:
    def test_hardware_category(self, classifier):
        t = Ticket("T1", "Laptop keyboard not working", "The keyboard is broken", "u@e.com")
        classifier.classify(t)
        assert t.category == "hardware"

    def test_connectivity_category(self, classifier):
        t = Ticket("T2", "Cannot connect to VPN", "VPN client fails dns lookup", "u@e.com")
        classifier.classify(t)
        assert t.category == "connectivity"

    def test_access_category(self, classifier):
        t = Ticket("T3", "Password reset needed", "Account locked out of azure ad", "u@e.com")
        classifier.classify(t)
        assert t.category == "access"

    def test_av_category(self, classifier):
        t = Ticket("T4", "Projector not working in meeting room", "av equipment fault", "u@e.com")
        classifier.classify(t)
        assert t.category == "av"

    def test_onboarding_category(self, classifier):
        t = Ticket("T5", "New starter laptop setup", "new employee joining Monday provision", "u@e.com")
        classifier.classify(t)
        assert t.category == "onboarding"

    def test_offboarding_category(self, classifier):
        t = Ticket("T6", "Employee leaving Friday offboard", "revoke access last day", "u@e.com")
        classifier.classify(t)
        assert t.category == "offboarding"

    def test_software_category(self, classifier):
        t = Ticket("T7", "Outlook keeps crashing", "Software crash after update", "u@e.com")
        classifier.classify(t)
        assert t.category == "software"

    def test_asset_category(self, classifier):
        t = Ticket("T8", "MDM device asset inventory request", "need serial number", "u@e.com")
        classifier.classify(t)
        assert t.category == "asset"

    def test_general_fallback(self, classifier):
        t = Ticket("T9", "General enquiry", "no specific keywords here", "u@e.com")
        classifier.classify(t)
        assert t.category == "general"


class TestPriorityDetection:
    def test_p1_all_staff(self, classifier):
        t = Ticket("T10", "All staff cannot access systems", "business critical", "u@e.com")
        classifier.classify(t)
        assert t.priority == "P1"

    def test_p2_urgent(self, classifier):
        t = Ticket("T11", "Locked out urgent asap meeting now", "no access", "u@e.com")
        classifier.classify(t)
        assert t.priority == "P2"

    def test_p3_default(self, classifier):
        t = Ticket("T12", "Monitor not displaying correctly", "display issue on second screen", "u@e.com")
        classifier.classify(t)
        assert t.priority == "P3"

    def test_p4_minor(self, classifier):
        t = Ticket("T13", "App sometimes slow", "workaround available", "u@e.com")
        classifier.classify(t)
        assert t.priority == "P4"

    def test_sla_deadline_set(self, classifier):
        t = Ticket("T14", "Hardware request", "keyboard replacement needed", "u@e.com")
        classifier.classify(t)
        assert t.response_sla_deadline is not None
        assert t.response_sla_deadline > t.created_at


class TestEscalation:
    def test_escalates_complex_connectivity(self, classifier):
        t = Ticket("T15", "DHCP server not working", "dhcp server not responding", "u@e.com")
        classifier.classify(t)
        assert t.escalate_to_tier2 is True
        assert "L2" in t.assigned_queue

    def test_escalates_complex_access(self, classifier):
        t = Ticket("T16", "Conditional access policy broken", "azure ad conditional access failing", "u@e.com")
        classifier.classify(t)
        assert t.escalate_to_tier2 is True

    def test_no_escalation_simple_hardware(self, classifier):
        t = Ticket("T17", "Mouse not working", "USB mouse broken", "u@e.com")
        classifier.classify(t)
        assert t.escalate_to_tier2 is False


class TestQueueAssignment:
    def test_hardware_queue(self, classifier):
        t = Ticket("T18", "Laptop broken", "keyboard not working hardware issue", "u@e.com")
        classifier.classify(t)
        assert t.assigned_queue == "L1-Hardware"

    def test_av_queue(self, classifier):
        t = Ticket("T19", "Meeting room AV fault", "projector no signal av", "u@e.com")
        classifier.classify(t)
        assert t.assigned_queue == "L1-AV"

    def test_network_queue(self, classifier):
        t = Ticket("T20", "No internet connectivity", "cannot connect network tcp", "u@e.com")
        classifier.classify(t)
        assert t.assigned_queue == "L1-Network"


class TestMockTickets:
    def test_mock_tickets_created(self):
        tickets = create_mock_tickets()
        assert len(tickets) == 8

    def test_all_mock_tickets_classifiable(self, classifier):
        for t in create_mock_tickets():
            classifier.classify(t)
            assert t.category != ""
            assert t.priority in ("P1", "P2", "P3", "P4")
            assert t.assigned_queue != ""
