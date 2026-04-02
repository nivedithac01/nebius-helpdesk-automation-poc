"""Tests for Network Connectivity Checker."""
import pytest
from network.connectivity_checker import (
    ConnectivityChecker, MockDNSResolver, MockDHCPChecker,
    DiagnosticResult, ConnectivityReport
)


@pytest.fixture
def dns_resolver():
    return MockDNSResolver()


@pytest.fixture
def dhcp_checker():
    return MockDHCPChecker()


@pytest.fixture
def checker(dns_resolver, dhcp_checker):
    return ConnectivityChecker(dns_resolver, dhcp_checker)


class TestDNSResolution:
    def test_known_host_resolves(self, checker):
        result = checker.check_dns_resolution("nebius.com")
        assert result.passed is True
        assert "185.22.153.1" in result.detail

    def test_internal_host_resolves(self, checker):
        result = checker.check_dns_resolution("internal.nebius.net")
        assert result.passed is True

    def test_unknown_host_fails(self, checker):
        result = checker.check_dns_resolution("unknown.notreal.xyz")
        assert result.passed is False
        assert "failed" in result.detail.lower()

    def test_fail_host_fails(self):
        dns = MockDNSResolver(fail_hosts=["blocked.host.com"])
        checker = ConnectivityChecker(dns, MockDHCPChecker())
        result = checker.check_dns_resolution("blocked.host.com")
        assert result.passed is False

    def test_result_has_check_name(self, checker):
        result = checker.check_dns_resolution("nebius.com")
        assert result.check_name == "DNS_RESOLUTION"

    def test_result_has_host(self, checker):
        result = checker.check_dns_resolution("nebius.com")
        assert result.host == "nebius.com"


class TestTCPPort:
    def test_private_ip_reachable(self, checker):
        result = checker.check_tcp_port("internal.nebius.net", 443, "10.0.1.10")
        assert result.passed is True

    def test_loopback_reachable(self, checker):
        result = checker.check_tcp_port("localhost", 8080, "127.0.0.1")
        assert result.passed is True

    def test_public_ip_blocked(self, checker):
        result = checker.check_tcp_port("nebius.com", 443, "185.22.153.1")
        assert result.passed is False

    def test_result_has_latency_for_private(self, checker):
        result = checker.check_tcp_port("test", 443, "10.0.0.1")
        assert result.latency_ms is not None


class TestDHCP:
    def test_dhcp_lease_obtained(self, checker):
        result = checker.check_dhcp_server("10.0.0.1", "aa:bb:cc:dd:ee:ff")
        assert result.passed is True
        assert "10.0.1." in result.detail

    def test_dhcp_server_unreachable(self):
        dhcp = MockDHCPChecker(server_reachable=False)
        checker = ConnectivityChecker(MockDNSResolver(), dhcp)
        result = checker.check_dhcp_server("10.0.0.1", "aa:bb:cc:dd:ee:ff")
        assert result.passed is False
        assert "unreachable" in result.detail.lower()

    def test_dhcp_pool_exhausted(self):
        dhcp = MockDHCPChecker(available_pool=[])
        checker = ConnectivityChecker(MockDNSResolver(), dhcp)
        result = checker.check_dhcp_server("10.0.0.1", "cc:dd:ee:ff:00:11")
        assert result.passed is False
        assert "exhausted" in result.detail.lower()

    def test_multiple_leases_unique(self):
        dhcp = MockDHCPChecker(available_pool=["10.0.1.1", "10.0.1.2", "10.0.1.3"])
        checker = ConnectivityChecker(MockDNSResolver(), dhcp)
        r1 = checker.check_dhcp_server("10.0.0.1", "aa:00:00:00:00:01")
        r2 = checker.check_dhcp_server("10.0.0.1", "aa:00:00:00:00:02")
        assert r1.passed and r2.passed
        ip1 = r1.detail.split("lease obtained: ")[-1].split(" ")[0]
        ip2 = r2.detail.split("lease obtained: ")[-1].split(" ")[0]
        assert ip1 != ip2


class TestIPFormat:
    def test_valid_ipv4(self, checker):
        result = checker.check_ip_format("192.168.1.100")
        assert result.passed is True

    def test_valid_private_ipv4(self, checker):
        result = checker.check_ip_format("10.0.0.1")
        assert result.passed is True
        assert "private=True" in result.detail

    def test_invalid_ip(self, checker):
        result = checker.check_ip_format("999.999.999.999")
        assert result.passed is False

    def test_not_an_ip(self, checker):
        result = checker.check_ip_format("not-an-ip")
        assert result.passed is False


class TestSubnetMembership:
    def test_ip_in_subnet(self, checker):
        result = checker.check_subnet_membership("10.0.1.50", "10.0.1.0/24")
        assert result.passed is True

    def test_ip_not_in_subnet(self, checker):
        result = checker.check_subnet_membership("192.168.1.1", "10.0.1.0/24")
        assert result.passed is False

    def test_invalid_ip_returns_fail(self, checker):
        result = checker.check_subnet_membership("invalid", "10.0.1.0/24")
        assert result.passed is False


class TestFullDiagnostic:
    def test_internal_host_full_pass(self, checker):
        report = checker.run_full_diagnostic("internal.nebius.net",
                                              dhcp_server="10.0.0.1",
                                              client_mac="aa:bb:cc:dd:00:01",
                                              subnet="10.0.1.0/24")
        assert isinstance(report, ConnectivityReport)
        assert len(report.checks) > 0

    def test_unknown_host_has_failures(self, checker):
        report = checker.run_full_diagnostic("does.not.exist.xyz",
                                              dhcp_server="10.0.0.1",
                                              client_mac="aa:bb:cc:dd:00:02")
        assert len(report.failed_checks) > 0

    def test_report_summary_contains_host(self, checker):
        report = checker.run_full_diagnostic("nebius.com",
                                              dhcp_server="10.0.0.1",
                                              client_mac="aa:bb:cc:dd:00:03")
        assert "nebius.com" in report.summary()
