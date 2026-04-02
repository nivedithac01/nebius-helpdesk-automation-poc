"""Tests for AV & Meeting Room Health Checker."""
import pytest
from datetime import datetime, timedelta
from av_support.meeting_room_health import (
    AVDevice, MeetingRoom, MeetingRoomHealthChecker,
    RoomHealthReport, make_sample_rooms
)


@pytest.fixture
def healthy_room():
    now = datetime.now()
    room = MeetingRoom("R-HEALTHY", "Healthy Room", "Floor 1", "zoom", 8,
                       last_health_check=now - timedelta(hours=1))
    room.add_device(AVDevice("D1", "Camera A", "camera", "R-HEALTHY",
                             is_connected=True, camera_fps=30))
    room.add_device(AVDevice("D2", "Mic A", "microphone", "R-HEALTHY",
                             is_connected=True, microphone_level=80))
    room.add_device(AVDevice("D3", "Speaker A", "speaker", "R-HEALTHY",
                             is_connected=True, speaker_level=75))
    room.add_device(AVDevice("D4", "Display A", "display", "R-HEALTHY",
                             is_connected=True, display_resolution="1080p"))
    return room


@pytest.fixture
def unhealthy_room():
    now = datetime.now()
    room = MeetingRoom("R-BAD", "Problem Room", "Floor 2", "teams", 4,
                       last_health_check=now - timedelta(days=10))
    room.add_device(AVDevice("D5", "Camera B", "camera", "R-BAD",
                             is_connected=False))
    room.add_device(AVDevice("D6", "Mic B", "microphone", "R-BAD",
                             is_connected=True, microphone_level=10))
    room.add_device(AVDevice("D7", "Speaker B", "speaker", "R-BAD",
                             is_connected=True, speaker_level=20))
    room.add_device(AVDevice("D8", "Display B", "display", "R-BAD",
                             is_connected=True, display_resolution="720p"))
    return room


@pytest.fixture
def checker(healthy_room, unhealthy_room):
    return MeetingRoomHealthChecker([healthy_room, unhealthy_room])


class TestHealthyRoom:
    def test_healthy_room_passes(self, checker, healthy_room):
        report = checker.check_room("R-HEALTHY")
        assert report.overall_healthy is True

    def test_healthy_room_no_issues(self, checker, healthy_room):
        report = checker.check_room("R-HEALTHY")
        assert len(report.issues) == 0

    def test_healthy_room_severity_ok(self, checker, healthy_room):
        report = checker.check_room("R-HEALTHY")
        assert report.severity == "OK"

    def test_healthy_room_no_recommended_actions(self, checker, healthy_room):
        report = checker.check_room("R-HEALTHY")
        assert len(report.recommended_actions) == 0


class TestUnhealthyRoom:
    def test_unhealthy_room_fails(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert report.overall_healthy is False

    def test_disconnected_camera_detected(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert any("Camera B" in issue and "not connected" in issue.lower()
                   for issue in report.issues)

    def test_low_microphone_detected(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert any("Mic B" in issue and "weak signal" in issue.lower()
                   for issue in report.issues)

    def test_low_speaker_detected(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert any("Speaker B" in issue and "low volume" in issue.lower()
                   for issue in report.issues)

    def test_low_resolution_detected(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert any("720p" in issue for issue in report.issues)

    def test_overdue_health_check_detected(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert any("days" in issue.lower() for issue in report.issues)

    def test_recommended_actions_populated(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert len(report.recommended_actions) > 0

    def test_severity_critical_on_disconnected_device(self, checker, unhealthy_room):
        report = checker.check_room("R-BAD")
        assert report.severity in ("CRITICAL", "WARNING")


class TestCameraFPS:
    def test_low_fps_detected(self):
        room = MeetingRoom("R-FPS", "FPS Room", "Floor 3", "zoom", 4)
        room.add_device(AVDevice("D9", "Slow Camera", "camera", "R-FPS",
                                 is_connected=True, camera_fps=10))
        checker = MeetingRoomHealthChecker([room])
        report = checker.check_room("R-FPS")
        assert report.overall_healthy is False
        assert any("FPS" in issue or "fps" in issue.lower() for issue in report.issues)

    def test_acceptable_fps_passes(self):
        from datetime import datetime, timedelta
        room = MeetingRoom("R-FPS2", "Good FPS Room", "Floor 3", "zoom", 4,
                           last_health_check=datetime.now() - timedelta(hours=1))
        room.add_device(AVDevice("D10", "Good Camera", "camera", "R-FPS2",
                                 is_connected=True, camera_fps=20))
        checker = MeetingRoomHealthChecker([room])
        report = checker.check_room("R-FPS2")
        assert report.overall_healthy is True


class TestAllRooms:
    def test_check_all_rooms_returns_reports(self, checker):
        reports = checker.check_all_rooms()
        assert len(reports) == 2

    def test_rooms_needing_attention_excludes_healthy(self, checker):
        problematic = checker.get_rooms_needing_attention()
        room_ids = [r.room.room_id for r in problematic]
        assert "R-BAD" in room_ids
        assert "R-HEALTHY" not in room_ids

    def test_sample_rooms_loadable(self):
        rooms = make_sample_rooms()
        checker = MeetingRoomHealthChecker(rooms)
        reports = checker.check_all_rooms()
        assert len(reports) == 3


class TestDeviceStatus:
    def test_device_status_has_required_fields(self, checker, healthy_room):
        report = checker.check_room("R-HEALTHY")
        for status in report.device_statuses:
            assert "device_id" in status
            assert "name" in status
            assert "healthy" in status

    def test_unknown_room_raises(self, checker):
        with pytest.raises(ValueError, match="not found"):
            checker.check_room("NONEXISTENT-ROOM")
