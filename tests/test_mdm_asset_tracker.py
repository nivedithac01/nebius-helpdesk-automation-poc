"""Tests for MDM Asset Tracker."""
import pytest
from datetime import datetime, timedelta
from azure_m365.mdm_asset_tracker import Device, MDMAssetTracker, make_sample_devices


@pytest.fixture
def compliant_device():
    return Device(
        "DEV-TEST-1", "TEST-WIN-001", "windows", "10.0.19045",
        "SN-T-001", "user@nebius.com", datetime.now() - timedelta(hours=2),
        is_encrypted=True, antivirus_enabled=True, firewall_enabled=True,
    )


@pytest.fixture
def non_compliant_device():
    return Device(
        "DEV-TEST-2", "TEST-WIN-002", "windows", "10.0.19045",
        "SN-T-002", "user2@nebius.com", datetime.now() - timedelta(hours=5),
        is_encrypted=False, antivirus_enabled=True, firewall_enabled=False,
    )


@pytest.fixture
def stale_device():
    return Device(
        "DEV-TEST-3", "TEST-MAC-001", "macos", "14.0",
        "SN-T-003", "user3@nebius.com", datetime.now() - timedelta(days=20),
        is_encrypted=True, antivirus_enabled=True, firewall_enabled=True,
    )


@pytest.fixture
def tracker(compliant_device, non_compliant_device, stale_device):
    return MDMAssetTracker([compliant_device, non_compliant_device, stale_device])


class TestDeviceCompliance:
    def test_compliant_device_passes(self, compliant_device):
        ok, issues = compliant_device.is_compliant()
        assert ok is True
        assert len(issues) == 0

    def test_encryption_off_flagged(self, non_compliant_device):
        ok, issues = non_compliant_device.is_compliant()
        assert ok is False
        assert any("Encryption" in issue for issue in issues)

    def test_firewall_off_flagged(self, non_compliant_device):
        _, issues = non_compliant_device.is_compliant()
        assert any("Firewall" in issue for issue in issues)

    def test_antivirus_off_flagged(self):
        device = Device("D1", "TEST", "windows", "11", "SN1", "u@e.com",
                        datetime.now() - timedelta(hours=1), antivirus_enabled=False)
        _, issues = device.is_compliant()
        assert any("Antivirus" in issue for issue in issues)

    def test_stale_check_in_flagged(self, stale_device):
        _, issues = stale_device.is_compliant()
        assert any("checked in" in issue.lower() for issue in issues)

    def test_recent_check_in_passes(self, compliant_device):
        compliant_device.last_check_in = datetime.now() - timedelta(hours=1)
        ok, issues = compliant_device.is_compliant()
        assert ok is True


class TestInventoryReport:
    def test_report_total_active(self, tracker):
        report = tracker.generate_inventory_report()
        assert report.total_devices == 3

    def test_compliance_pct_between_0_100(self, tracker):
        report = tracker.generate_inventory_report()
        assert 0.0 <= report.compliance_pct <= 100.0

    def test_non_compliant_devices_listed(self, tracker):
        report = tracker.generate_inventory_report()
        non_compliant_ids = [d["device_name"] for d in report.non_compliant_devices]
        assert "TEST-WIN-002" in non_compliant_ids

    def test_os_breakdown_populated(self, tracker):
        report = tracker.generate_inventory_report()
        assert len(report.os_breakdown) > 0

    def test_inactive_devices_flagged(self, tracker):
        report = tracker.generate_inventory_report()
        assert "TEST-MAC-001" in report.inactive_devices

    def test_unassigned_devices_empty_when_all_assigned(self, compliant_device):
        tracker = MDMAssetTracker([compliant_device])
        report = tracker.generate_inventory_report()
        assert len(report.unassigned_devices) == 0


class TestDeviceLifecycle:
    def test_enrol_device(self, tracker):
        new_device = Device("DEV-NEW", "NEW-LAPTOP", "windows", "11", "SN-NEW",
                            "new@nebius.com", datetime.now())
        enrolled = tracker.enrol_device(new_device)
        assert enrolled.status == "active"
        assert enrolled.enrolled_at is not None
        assert "DEV-NEW" in tracker.devices

    def test_retire_device(self, tracker, compliant_device):
        retired = tracker.retire_device("DEV-TEST-1")
        assert retired is not None
        assert retired.status == "retired"
        assert retired.assigned_user_email == ""

    def test_retire_nonexistent_returns_none(self, tracker):
        result = tracker.retire_device("NONEXISTENT-ID")
        assert result is None

    def test_reassign_device(self, tracker, compliant_device):
        reassigned = tracker.reassign_device("DEV-TEST-1", "new.owner@nebius.com")
        assert reassigned is not None
        assert reassigned.assigned_user_email == "new.owner@nebius.com"

    def test_get_user_devices(self, tracker, compliant_device):
        devices = tracker.get_user_devices("user@nebius.com")
        assert len(devices) == 1
        assert devices[0].device_id == "DEV-TEST-1"

    def test_offboard_user_devices(self, tracker):
        offboarded = tracker.offboard_user_devices("user@nebius.com")
        assert len(offboarded) == 1
        assert offboarded[0].status == "offboarded"
        assert offboarded[0].assigned_user_email == ""

    def test_offboard_nonexistent_user_returns_empty(self, tracker):
        offboarded = tracker.offboard_user_devices("nobody@nebius.com")
        assert offboarded == []


class TestCSVExport:
    def test_csv_contains_header(self, tracker):
        csv_out = tracker.export_csv()
        assert "device_id" in csv_out
        assert "compliant" in csv_out

    def test_csv_row_count(self, tracker):
        csv_out = tracker.export_csv()
        lines = [l for l in csv_out.strip().split("\n") if l]
        assert len(lines) == 4  # header + 3 devices

    def test_sample_devices_loadable(self):
        devices = make_sample_devices()
        tracker = MDMAssetTracker(devices)
        report = tracker.generate_inventory_report()
        assert report.total_devices > 0
