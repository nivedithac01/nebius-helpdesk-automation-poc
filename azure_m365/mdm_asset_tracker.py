"""
MDM Asset Tracker (Intune / JAMF)
Tracks enrolled devices, compliance status, and asset inventory.
Generates reports for hardware audits and onboarding/offboarding workflows.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
import csv
import io


COMPLIANCE_POLICIES = {
    "os_version_min": {"windows": "10.0.19045", "macos": "13.0", "ios": "16.0", "android": "12"},
    "encryption_required": True,
    "antivirus_required": True,
    "firewall_required": True,
    "max_days_since_checkin": 7,
}


@dataclass
class Device:
    device_id: str
    device_name: str
    os_type: str       # windows / macos / ios / android
    os_version: str
    serial_number: str
    assigned_user_email: str
    last_check_in: datetime
    is_encrypted: bool = True
    antivirus_enabled: bool = True
    firewall_enabled: bool = True
    model: str = ""
    manufacturer: str = ""
    enrolled_at: Optional[datetime] = None
    is_corporate: bool = True
    status: str = "active"   # active / retired / lost / offboarded

    @property
    def days_since_checkin(self) -> float:
        return (datetime.now() - self.last_check_in).total_seconds() / 86400

    def is_compliant(self) -> tuple[bool, list[str]]:
        issues = []
        if self.is_encrypted is False:
            issues.append("Encryption not enabled")
        if self.antivirus_enabled is False:
            issues.append("Antivirus not enabled")
        if self.firewall_enabled is False:
            issues.append("Firewall not enabled")
        if self.days_since_checkin > COMPLIANCE_POLICIES["max_days_since_checkin"]:
            issues.append(f"Not checked in for {self.days_since_checkin:.0f} days")
        return len(issues) == 0, issues


@dataclass
class AssetInventoryReport:
    generated_at: datetime
    total_devices: int
    compliant: int
    non_compliant: int
    os_breakdown: dict[str, int]
    unassigned_devices: list[str]
    non_compliant_devices: list[dict]
    inactive_devices: list[str]

    @property
    def compliance_pct(self) -> float:
        return (self.compliant / self.total_devices * 100) if self.total_devices else 0.0


class MDMAssetTracker:
    """Manages device inventory and compliance reporting for Tier 1 IT support."""

    def __init__(self, devices: list[Device]):
        self.devices = {d.device_id: d for d in devices}

    def enrol_device(self, device: Device) -> Device:
        device.enrolled_at = datetime.now()
        device.status = "active"
        self.devices[device.device_id] = device
        return device

    def retire_device(self, device_id: str) -> Optional[Device]:
        device = self.devices.get(device_id)
        if device:
            device.status = "retired"
            device.assigned_user_email = ""
        return device

    def reassign_device(self, device_id: str, new_user_email: str) -> Optional[Device]:
        device = self.devices.get(device_id)
        if device:
            device.assigned_user_email = new_user_email
            device.last_check_in = datetime.now()
        return device

    def get_user_devices(self, email: str) -> list[Device]:
        return [d for d in self.devices.values() if d.assigned_user_email == email]

    def offboard_user_devices(self, email: str) -> list[Device]:
        devices = self.get_user_devices(email)
        for d in devices:
            d.status = "offboarded"
            d.assigned_user_email = ""
        return devices

    def generate_inventory_report(self) -> AssetInventoryReport:
        compliant_count = 0
        non_compliant_count = 0
        os_breakdown: dict[str, int] = {}
        unassigned: list[str] = []
        non_compliant_devices: list[dict] = []
        inactive: list[str] = []

        for d in self.devices.values():
            if d.status != "active":
                continue

            os_breakdown[d.os_type] = os_breakdown.get(d.os_type, 0) + 1

            if not d.assigned_user_email:
                unassigned.append(d.device_name)

            if d.days_since_checkin > 14:
                inactive.append(d.device_name)

            compliant, issues = d.is_compliant()
            if compliant:
                compliant_count += 1
            else:
                non_compliant_count += 1
                non_compliant_devices.append({
                    "device_name": d.device_name,
                    "assigned_user": d.assigned_user_email,
                    "issues": issues,
                })

        active_total = compliant_count + non_compliant_count
        return AssetInventoryReport(
            generated_at=datetime.now(),
            total_devices=active_total,
            compliant=compliant_count,
            non_compliant=non_compliant_count,
            os_breakdown=os_breakdown,
            unassigned_devices=unassigned,
            non_compliant_devices=non_compliant_devices,
            inactive_devices=inactive,
        )

    def export_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["device_id", "device_name", "os_type", "os_version",
                         "assigned_user", "compliant", "status", "days_since_checkin"])
        for d in self.devices.values():
            compliant, _ = d.is_compliant()
            writer.writerow([
                d.device_id, d.device_name, d.os_type, d.os_version,
                d.assigned_user_email, compliant, d.status,
                f"{d.days_since_checkin:.1f}",
            ])
        return output.getvalue()


def make_sample_devices() -> list[Device]:
    now = datetime.now()
    return [
        Device("DEV-001", "NEBIUS-WIN-001", "windows", "10.0.19045",
               "SN-001-ABC", "eng01@nebius.com", now - timedelta(hours=2), model="Dell Latitude"),
        Device("DEV-002", "NEBIUS-MAC-001", "macos", "14.2",
               "SN-002-XYZ", "eng02@nebius.com", now - timedelta(hours=6), model="MacBook Pro"),
        Device("DEV-003", "NEBIUS-WIN-002", "windows", "11.0.22631",
               "SN-003-DEF", "sales01@nebius.com", now - timedelta(days=10), model="Dell Latitude"),
        Device("DEV-004", "NEBIUS-IOS-001", "ios", "17.2",
               "SN-004-GHI", "ops01@nebius.com", now - timedelta(hours=1), model="iPhone 15"),
        Device("DEV-005", "NEBIUS-WIN-003", "windows", "10.0.19045",
               "SN-005-JKL", "", now - timedelta(days=3),
               is_encrypted=False, model="HP EliteBook"),
        Device("DEV-006", "NEBIUS-MAC-002", "macos", "13.6",
               "SN-006-MNO", "hr01@nebius.com", now - timedelta(hours=12),
               antivirus_enabled=False, model="MacBook Air"),
    ]


if __name__ == "__main__":
    tracker = MDMAssetTracker(make_sample_devices())
    report = tracker.generate_inventory_report()
    print(f"Total active devices: {report.total_devices}")
    print(f"Compliance: {report.compliance_pct:.1f}%")
    print(f"OS breakdown: {report.os_breakdown}")
    if report.non_compliant_devices:
        print("Non-compliant:")
        for d in report.non_compliant_devices:
            print(f"  {d['device_name']}: {'; '.join(d['issues'])}")
