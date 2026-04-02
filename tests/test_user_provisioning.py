"""Tests for Azure AD / M365 User Provisioning."""
import pytest
from azure_m365.user_provisioning import (
    UserAccount, UserProvisioner, GraphAPIClient, M365_LICENSES, DEFAULT_GROUPS
)


@pytest.fixture
def graph_client():
    return GraphAPIClient()


@pytest.fixture
def provisioner(graph_client):
    return UserProvisioner(graph_client)


@pytest.fixture
def eng_user():
    return UserAccount(
        display_name="Bob Smith",
        email="bob.smith@nebius.com",
        department="engineering",
        job_title="Software Engineer",
        manager_email="mgr@nebius.com",
        license_sku="E3",
    )


@pytest.fixture
def hr_user():
    return UserAccount(
        display_name="Carol Jones",
        email="carol.jones@nebius.com",
        department="hr",
        job_title="HR Coordinator",
        license_sku="E3",
    )


class TestOnboarding:
    def test_onboard_success(self, provisioner, eng_user):
        result = provisioner.onboard(eng_user)
        assert result.success is True
        assert result.action == "ONBOARD"

    def test_onboard_creates_azure_id(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        assert eng_user.azure_object_id != ""

    def test_onboard_sets_active(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        assert eng_user.is_active is True

    def test_onboard_enables_mfa(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        assert eng_user.mfa_enabled is True

    def test_onboard_assigns_groups(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        expected_groups = DEFAULT_GROUPS["engineering"]
        assert eng_user.groups == expected_groups

    def test_onboard_hr_groups(self, provisioner, hr_user):
        provisioner.onboard(hr_user)
        assert "HR" in hr_user.groups
        assert "All-Staff" in hr_user.groups

    def test_onboard_steps_logged(self, provisioner, eng_user):
        result = provisioner.onboard(eng_user)
        assert any("create_azure_ad_account" in step for step in result.steps_completed)
        assert any("license" in step for step in result.steps_completed)
        assert any("mfa" in step for step in result.steps_completed)

    def test_onboard_graph_calls_made(self, graph_client, provisioner, eng_user):
        provisioner.onboard(eng_user)
        assert graph_client.call_count > 0

    def test_onboard_fails_gracefully_on_create_user_error(self, eng_user):
        client = GraphAPIClient(fail_on=["create_user"])
        prov = UserProvisioner(client)
        result = prov.onboard(eng_user)
        assert result.success is False
        assert len(result.steps_failed) > 0

    def test_onboard_fails_gracefully_on_license_error(self, eng_user):
        client = GraphAPIClient(fail_on=["assign_license"])
        prov = UserProvisioner(client)
        result = prov.onboard(eng_user)
        assert result.success is False


class TestOffboarding:
    def test_offboard_success(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        result = provisioner.offboard(eng_user)
        assert result.success is True
        assert result.action == "OFFBOARD"

    def test_offboard_disables_account(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        provisioner.offboard(eng_user)
        assert eng_user.is_active is False

    def test_offboard_clears_groups(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        assert len(eng_user.groups) > 0
        provisioner.offboard(eng_user)
        assert eng_user.groups == []

    def test_offboard_sets_offboarded_at(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        provisioner.offboard(eng_user)
        assert eng_user.offboarded_at is not None

    def test_offboard_fails_without_azure_id(self, provisioner):
        user = UserAccount("No ID User", "no@nebius.com", "it", "Support")
        result = provisioner.offboard(user)
        assert result.success is False
        assert "azure_object_id not set" in result.error_message

    def test_offboard_steps_include_session_revoke(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        result = provisioner.offboard(eng_user)
        assert any("revoke" in step for step in result.steps_completed)

    def test_offboard_steps_include_license_removal(self, provisioner, eng_user):
        provisioner.onboard(eng_user)
        result = provisioner.offboard(eng_user)
        assert any("remove" in step and "license" in step for step in result.steps_completed)


class TestProvisioningResult:
    def test_summary_contains_status(self, provisioner, eng_user):
        result = provisioner.onboard(eng_user)
        assert "SUCCESS" in result.summary or "FAILED" in result.summary

    def test_summary_contains_user_name(self, provisioner, eng_user):
        result = provisioner.onboard(eng_user)
        assert "Bob Smith" in result.summary
