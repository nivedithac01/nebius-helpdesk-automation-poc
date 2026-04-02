"""
AV & Meeting Room Health Checker
Monitors Zoom Rooms / Teams Rooms status, AV equipment inventory,
and generates maintenance alerts for Tier 1 AV support.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional


ALERT_THRESHOLDS = {
    "camera_fps_min": 15,
    "microphone_level_min": 30,
    "speaker_level_min": 50,
    "display_resolution_min": "1080p",
    "max_days_without_check": 7,
}

RESOLUTION_RANK = {"720p": 1, "1080p": 2, "1440p": 3, "4k": 4}


@dataclass
class AVDevice:
    device_id: str
    device_name: str
    device_type: str   # camera / microphone / speaker / display / controller
    room_id: str
    is_connected: bool = True
    firmware_version: str = "1.0.0"
    last_tested: Optional[datetime] = None
    camera_fps: Optional[int] = None        # for cameras
    microphone_level: Optional[int] = None  # 0-100 signal level
    speaker_level: Optional[int] = None     # 0-100 output level
    display_resolution: Optional[str] = None  # for displays


@dataclass
class MeetingRoom:
    room_id: str
    room_name: str
    location: str
    platform: str    # zoom / teams / webex / other
    capacity: int
    devices: list[AVDevice] = field(default_factory=list)
    last_health_check: Optional[datetime] = None
    is_bookable: bool = True

    def add_device(self, device: AVDevice):
        self.devices.append(device)

    @property
    def days_since_check(self) -> float:
        if self.last_health_check is None:
            return float("inf")
        return (datetime.now() - self.last_health_check).total_seconds() / 86400


@dataclass
class RoomHealthReport:
    room: MeetingRoom
    checked_at: datetime
    overall_healthy: bool
    issues: list[str] = field(default_factory=list)
    device_statuses: list[dict] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)

    @property
    def severity(self) -> str:
        if not self.issues:
            return "OK"
        critical_keywords = ["disconnected", "not connected", "no signal"]
        if any(kw in issue.lower() for issue in self.issues for kw in critical_keywords):
            return "CRITICAL"
        return "WARNING"


class MeetingRoomHealthChecker:
    """Performs AV health checks across all meeting rooms."""

    def __init__(self, rooms: list[MeetingRoom]):
        self.rooms = {r.room_id: r for r in rooms}

    def check_room(self, room_id: str) -> RoomHealthReport:
        room = self.rooms.get(room_id)
        if room is None:
            raise ValueError(f"Room {room_id} not found")

        issues: list[str] = []
        device_statuses: list[dict] = []
        actions: list[str] = []

        for device in room.devices:
            status = self._check_device(device, issues, actions)
            device_statuses.append(status)

        if room.days_since_check > ALERT_THRESHOLDS["max_days_without_check"]:
            issues.append(f"No health check in {room.days_since_check:.0f} days — overdue")
            actions.append("Schedule physical AV walkthrough")

        room.last_health_check = datetime.now()
        return RoomHealthReport(
            room=room,
            checked_at=datetime.now(),
            overall_healthy=len(issues) == 0,
            issues=issues,
            device_statuses=device_statuses,
            recommended_actions=actions,
        )

    def _check_device(self, device: AVDevice, issues: list[str], actions: list[str]) -> dict:
        status = {"device_id": device.device_id, "name": device.device_name,
                  "type": device.device_type, "healthy": True, "issue": None}

        if not device.is_connected:
            issue = f"{device.device_name} is not connected"
            issues.append(issue)
            actions.append(f"Check physical connection of {device.device_name}")
            status["healthy"] = False
            status["issue"] = issue
            return status

        if device.device_type == "camera" and device.camera_fps is not None:
            if device.camera_fps < ALERT_THRESHOLDS["camera_fps_min"]:
                issue = f"{device.device_name} low FPS: {device.camera_fps} (min {ALERT_THRESHOLDS['camera_fps_min']})"
                issues.append(issue)
                actions.append(f"Check USB bandwidth and driver for {device.device_name}")
                status["healthy"] = False
                status["issue"] = issue

        if device.device_type == "microphone" and device.microphone_level is not None:
            if device.microphone_level < ALERT_THRESHOLDS["microphone_level_min"]:
                issue = f"{device.device_name} weak signal: {device.microphone_level}% (min {ALERT_THRESHOLDS['microphone_level_min']}%)"
                issues.append(issue)
                actions.append(f"Test microphone gain and cable for {device.device_name}")
                status["healthy"] = False
                status["issue"] = issue

        if device.device_type == "speaker" and device.speaker_level is not None:
            if device.speaker_level < ALERT_THRESHOLDS["speaker_level_min"]:
                issue = f"{device.device_name} low volume: {device.speaker_level}% (min {ALERT_THRESHOLDS['speaker_level_min']}%)"
                issues.append(issue)
                actions.append(f"Check audio output settings for {device.device_name}")
                status["healthy"] = False
                status["issue"] = issue

        if device.device_type == "display" and device.display_resolution is not None:
            min_rank = RESOLUTION_RANK.get(ALERT_THRESHOLDS["display_resolution_min"], 2)
            current_rank = RESOLUTION_RANK.get(device.display_resolution, 0)
            if current_rank < min_rank:
                issue = f"{device.device_name} resolution {device.display_resolution} below minimum {ALERT_THRESHOLDS['display_resolution_min']}"
                issues.append(issue)
                actions.append(f"Update display driver or cable for {device.device_name}")
                status["healthy"] = False
                status["issue"] = issue

        return status

    def check_all_rooms(self) -> list[RoomHealthReport]:
        return [self.check_room(room_id) for room_id in self.rooms]

    def get_rooms_needing_attention(self) -> list[RoomHealthReport]:
        reports = self.check_all_rooms()
        return [r for r in reports if not r.overall_healthy]


def make_sample_rooms() -> list[MeetingRoom]:
    now = datetime.now()
    rooms = []

    # Room 1: healthy Zoom Room
    r1 = MeetingRoom("ROOM-001", "Turing Room", "Floor 3 West", "zoom", 8,
                     last_health_check=now - timedelta(days=2))
    r1.add_device(AVDevice("D-001", "Logitech Rally Camera", "camera", "ROOM-001",
                           is_connected=True, camera_fps=30, firmware_version="2.1.4"))
    r1.add_device(AVDevice("D-002", "Logitech Rally Mic Pod", "microphone", "ROOM-001",
                           is_connected=True, microphone_level=75))
    r1.add_device(AVDevice("D-003", "Dell 65\" Display", "display", "ROOM-001",
                           is_connected=True, display_resolution="4k"))
    rooms.append(r1)

    # Room 2: AV issues
    r2 = MeetingRoom("ROOM-002", "Hopper Room", "Floor 2 East", "teams", 4,
                     last_health_check=now - timedelta(days=10))
    r2.add_device(AVDevice("D-004", "Jabra PanaCast Camera", "camera", "ROOM-002",
                           is_connected=False))
    r2.add_device(AVDevice("D-005", "Jabra Speak 750", "speaker", "ROOM-002",
                           is_connected=True, speaker_level=20))
    r2.add_device(AVDevice("D-006", "Samsung 55\" Display", "display", "ROOM-002",
                           is_connected=True, display_resolution="720p"))
    rooms.append(r2)

    # Room 3: borderline mic
    r3 = MeetingRoom("ROOM-003", "Dijkstra Room", "Floor 1", "zoom", 2,
                     last_health_check=now - timedelta(hours=12))
    r3.add_device(AVDevice("D-007", "Owl Pro Camera", "camera", "ROOM-003",
                           is_connected=True, camera_fps=25))
    r3.add_device(AVDevice("D-008", "Owl Pro Mic", "microphone", "ROOM-003",
                           is_connected=True, microphone_level=25))
    rooms.append(r3)

    return rooms


if __name__ == "__main__":
    checker = MeetingRoomHealthChecker(make_sample_rooms())
    for report in checker.check_all_rooms():
        print(f"[{report.severity}] {report.room.room_name}: "
              f"{'OK' if report.overall_healthy else ', '.join(report.issues)}")
        for action in report.recommended_actions:
            print(f"  → {action}")
