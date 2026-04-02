"""
Azure AD / Entra ID User Provisioning
Simulates onboarding and offboarding workflows via Microsoft Graph API.
Covers: account creation, M365 license assignment, group membership, device MDM enrolment.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import json


M365_LICENSES = {
    "E3": "6fd2c87f-b296-42f0-b197-1e91e994b900",
    "E5": "c7df2760-2c81-4ef7-b578-5b5392b571df",
    "F1": "50f60901-3181-4b75-8a2c-4c8e4c1d5a72",
    "Intune": "061f9ace-7d42-4136-88ac-31dc755f143f",
}

DEFAULT_GROUPS = {
    "engineering": ["All-Staff", "Engineering", "GitHub-Access", "Jira-Users"],
    "sales": ["All-Staff", "Sales", "Salesforce-Users", "Zoom-Pro"],
    "hr": ["All-Staff", "HR", "HRis-Access", "Workday-Users"],
    "operations": ["All-Staff", "Operations", "Confluence-Users"],
    "it": ["All-Staff", "IT", "Admin-Tools", "Azure-Admin", "Intune-Admin"],
}


@dataclass
class UserAccount:
    display_name: str
    email: str
    department: str
    job_title: str
    manager_email: str = ""
    employee_id: str = ""
    license_sku: str = "E3"
    azure_object_id: str = ""
    created_at: Optional[datetime] = None
    is_active: bool = True
    mfa_enabled: bool = False
    groups: list[str] = field(default_factory=list)
    assigned_devices: list[str] = field(default_factory=list)
    offboarded_at: Optional[datetime] = None


@dataclass
class ProvisioningResult:
    user: UserAccount
    action: str
    success: bool
    steps_completed: list[str] = field(default_factory=list)
    steps_failed: list[str] = field(default_factory=list)
    error_message: str = ""
    completed_at: datetime = field(default_factory=datetime.now)

    @property
    def summary(self) -> str:
        status = "SUCCESS" if self.success else "FAILED"
        return (f"[{status}] {self.action} — {self.user.display_name} "
                f"({len(self.steps_completed)} steps completed, "
                f"{len(self.steps_failed)} failed)")


class GraphAPIClient:
    """Mock Microsoft Graph API client for unit testing without real credentials."""

    def __init__(self, fail_on: list[str] | None = None):
        self._fail_on = fail_on or []
        self._users: dict[str, UserAccount] = {}
        self._call_log: list[dict] = []

    def create_user(self, user: UserAccount) -> dict:
        self._log("POST", f"/users", user.email)
        if "create_user" in self._fail_on:
            raise RuntimeError("Graph API: createUser failed — quota exceeded")
        import uuid
        user.azure_object_id = str(uuid.uuid4())
        user.created_at = datetime.now()
        self._users[user.email] = user
        return {"id": user.azure_object_id, "userPrincipalName": user.email}

    def assign_license(self, object_id: str, sku_id: str) -> dict:
        self._log("POST", f"/users/{object_id}/assignLicense", sku_id)
        if "assign_license" in self._fail_on:
            raise RuntimeError("Graph API: assignLicense failed — no available licenses")
        return {"addLicenses": [{"skuId": sku_id}], "removeLicenses": []}

    def add_to_group(self, object_id: str, group_name: str) -> dict:
        self._log("POST", f"/groups/{group_name}/members/$ref", object_id)
        if "add_to_group" in self._fail_on:
            raise RuntimeError(f"Graph API: addMember to {group_name} failed")
        return {"status": "added", "group": group_name, "member": object_id}

    def enable_mfa(self, object_id: str) -> dict:
        self._log("PATCH", f"/users/{object_id}/authentication/requirements", "MFA")
        if "enable_mfa" in self._fail_on:
            raise RuntimeError("Graph API: enableMFA failed")
        return {"perUserMfaState": "enabled"}

    def disable_user(self, object_id: str) -> dict:
        self._log("PATCH", f"/users/{object_id}", "accountEnabled=false")
        if "disable_user" in self._fail_on:
            raise RuntimeError("Graph API: disableUser failed")
        return {"accountEnabled": False}

    def revoke_sessions(self, object_id: str) -> dict:
        self._log("POST", f"/users/{object_id}/revokeSignInSessions", None)
        return {"value": True}

    def remove_from_group(self, object_id: str, group_name: str) -> dict:
        self._log("DELETE", f"/groups/{group_name}/members/{object_id}/$ref", None)
        return {"status": "removed"}

    def remove_license(self, object_id: str, sku_id: str) -> dict:
        self._log("POST", f"/users/{object_id}/assignLicense", f"remove:{sku_id}")
        return {"removeLicenses": [{"skuId": sku_id}]}

    def get_user(self, email: str) -> Optional[UserAccount]:
        return self._users.get(email)

    def _log(self, method: str, path: str, payload):
        self._call_log.append({"method": method, "path": path, "payload": str(payload)})

    @property
    def call_count(self) -> int:
        return len(self._call_log)


class UserProvisioner:
    """Orchestrates Azure AD onboarding and offboarding workflows."""

    def __init__(self, graph_client: GraphAPIClient):
        self.client = graph_client

    def onboard(self, user: UserAccount) -> ProvisioningResult:
        result = ProvisioningResult(user=user, action="ONBOARD", success=False)
        try:
            self.client.create_user(user)
            result.steps_completed.append("create_azure_ad_account")

            sku_id = M365_LICENSES.get(user.license_sku, M365_LICENSES["E3"])
            self.client.assign_license(user.azure_object_id, sku_id)
            result.steps_completed.append(f"assign_{user.license_sku}_license")

            groups = DEFAULT_GROUPS.get(user.department.lower(), ["All-Staff"])
            for group in groups:
                self.client.add_to_group(user.azure_object_id, group)
            user.groups = groups
            result.steps_completed.append(f"add_to_groups:{','.join(groups)}")

            self.client.enable_mfa(user.azure_object_id)
            user.mfa_enabled = True
            result.steps_completed.append("enable_mfa")

            user.is_active = True
            result.success = True

        except RuntimeError as exc:
            result.steps_failed.append(str(exc))
            result.error_message = str(exc)

        return result

    def offboard(self, user: UserAccount) -> ProvisioningResult:
        result = ProvisioningResult(user=user, action="OFFBOARD", success=False)
        try:
            if not user.azure_object_id:
                raise RuntimeError("Cannot offboard: azure_object_id not set")

            self.client.revoke_sessions(user.azure_object_id)
            result.steps_completed.append("revoke_active_sessions")

            self.client.disable_user(user.azure_object_id)
            user.is_active = False
            result.steps_completed.append("disable_azure_ad_account")

            sku_id = M365_LICENSES.get(user.license_sku, M365_LICENSES["E3"])
            self.client.remove_license(user.azure_object_id, sku_id)
            result.steps_completed.append(f"remove_{user.license_sku}_license")

            for group in list(user.groups):
                self.client.remove_from_group(user.azure_object_id, group)
            result.steps_completed.append(f"remove_from_groups:{','.join(user.groups)}")
            user.groups = []

            user.offboarded_at = datetime.now()
            result.success = True

        except RuntimeError as exc:
            result.steps_failed.append(str(exc))
            result.error_message = str(exc)

        return result


if __name__ == "__main__":
    client = GraphAPIClient()
    provisioner = UserProvisioner(client)

    new_user = UserAccount(
        display_name="Alice Chen",
        email="alice.chen@nebius.com",
        department="engineering",
        job_title="ML Engineer",
        manager_email="manager@nebius.com",
        license_sku="E3",
    )

    result = provisioner.onboard(new_user)
    print(result.summary)
    for step in result.steps_completed:
        print(f"  ✓ {step}")

    result2 = provisioner.offboard(new_user)
    print(result2.summary)
    for step in result2.steps_completed:
        print(f"  ✓ {step}")
