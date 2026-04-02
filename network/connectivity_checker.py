"""
Network Connectivity Checker
Tier 1 diagnostic toolkit for TCP/IP, DNS, and DHCP troubleshooting.
Simulates the checks a helpdesk technician runs to diagnose connectivity issues.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import socket
import ipaddress


@dataclass
class DiagnosticResult:
    check_name: str
    host: str
    passed: bool
    detail: str
    timestamp: datetime = field(default_factory=datetime.now)
    latency_ms: Optional[float] = None


@dataclass
class ConnectivityReport:
    target_host: str
    performed_at: datetime
    checks: list[DiagnosticResult] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def failed_checks(self) -> list[DiagnosticResult]:
        return [c for c in self.checks if not c.passed]

    def summary(self) -> str:
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c.passed)
        status = "HEALTHY" if self.all_passed else "ISSUES DETECTED"
        return (f"[{status}] {self.target_host} — {passed}/{total} checks passed "
                f"({len(self.failed_checks)} failures)")


class MockDNSResolver:
    """Mock DNS resolver for unit testing without live network."""

    def __init__(self, records: dict[str, str] | None = None, fail_hosts: list[str] | None = None):
        self._records = records or {
            "nebius.com": "185.22.153.1",
            "internal.nebius.net": "10.0.1.10",
            "gateway.nebius.net": "10.0.0.1",
        }
        self._fail_hosts = fail_hosts or []

    def resolve(self, hostname: str) -> Optional[str]:
        if hostname in self._fail_hosts:
            return None
        return self._records.get(hostname)


class MockDHCPChecker:
    """Mock DHCP checker for unit testing."""

    def __init__(self, available_pool: list[str] | None = None,
                 server_reachable: bool = True):
        self._pool = available_pool if available_pool is not None else [f"10.0.1.{i}" for i in range(100, 200)]
        self._server_reachable = server_reachable
        self._leases: dict[str, str] = {}

    def check_server_reachable(self, server_ip: str) -> bool:
        return self._server_reachable

    def get_lease(self, mac_address: str) -> Optional[str]:
        if not self._server_reachable:
            return None
        if mac_address not in self._leases and self._pool:
            self._leases[mac_address] = self._pool.pop(0)
        return self._leases.get(mac_address)

    def pool_size(self) -> int:
        return len(self._pool)

    def lease_count(self) -> int:
        return len(self._leases)


class ConnectivityChecker:
    """Runs a suite of Tier 1 network diagnostics against a target host."""

    def __init__(self, dns_resolver: MockDNSResolver, dhcp_checker: MockDHCPChecker):
        self.dns = dns_resolver
        self.dhcp = dhcp_checker

    def check_dns_resolution(self, hostname: str) -> DiagnosticResult:
        ip = self.dns.resolve(hostname)
        if ip:
            return DiagnosticResult("DNS_RESOLUTION", hostname, True,
                                    f"Resolved to {ip}")
        return DiagnosticResult("DNS_RESOLUTION", hostname, False,
                                f"DNS resolution failed for {hostname}")

    def check_tcp_port(self, host: str, port: int, resolved_ip: Optional[str] = None) -> DiagnosticResult:
        # Simulate reachability: treat private IPs as always reachable
        check_ip = resolved_ip or host
        try:
            addr = ipaddress.ip_address(check_ip)
            reachable = addr.is_private or addr.is_loopback
        except ValueError:
            reachable = False

        if reachable:
            return DiagnosticResult("TCP_PORT_CHECK", f"{host}:{port}", True,
                                    f"Port {port} reachable on {check_ip}", latency_ms=2.5)
        return DiagnosticResult("TCP_PORT_CHECK", f"{host}:{port}", False,
                                f"Port {port} unreachable on {check_ip} (public IP — simulated block)")

    def check_dhcp_server(self, server_ip: str, client_mac: str) -> DiagnosticResult:
        reachable = self.dhcp.check_server_reachable(server_ip)
        if not reachable:
            return DiagnosticResult("DHCP_SERVER", server_ip, False,
                                    "DHCP server unreachable — lease cannot be obtained")
        lease = self.dhcp.get_lease(client_mac)
        if lease:
            return DiagnosticResult("DHCP_SERVER", server_ip, True,
                                    f"DHCP lease obtained: {lease} for {client_mac}")
        return DiagnosticResult("DHCP_SERVER", server_ip, False,
                                "DHCP pool exhausted — no lease available")

    def check_ip_format(self, ip_string: str) -> DiagnosticResult:
        try:
            addr = ipaddress.ip_address(ip_string)
            is_private = addr.is_private
            return DiagnosticResult("IP_FORMAT", ip_string, True,
                                    f"Valid IP: {ip_string} (private={is_private})")
        except ValueError:
            return DiagnosticResult("IP_FORMAT", ip_string, False,
                                    f"Invalid IP address format: {ip_string}")

    def check_subnet_membership(self, ip: str, network_cidr: str) -> DiagnosticResult:
        try:
            addr = ipaddress.ip_address(ip)
            net = ipaddress.ip_network(network_cidr, strict=False)
            in_subnet = addr in net
            return DiagnosticResult("SUBNET_CHECK", ip, in_subnet,
                                    f"{ip} {'is' if in_subnet else 'is NOT'} in {network_cidr}")
        except ValueError as exc:
            return DiagnosticResult("SUBNET_CHECK", ip, False, str(exc))

    def run_full_diagnostic(self, hostname: str, dhcp_server: str = "10.0.0.1",
                             client_mac: str = "aa:bb:cc:dd:ee:ff",
                             subnet: str = "10.0.1.0/24") -> ConnectivityReport:
        report = ConnectivityReport(target_host=hostname, performed_at=datetime.now())

        dns_result = self.check_dns_resolution(hostname)
        report.checks.append(dns_result)

        resolved_ip = dns_result.detail.split("Resolved to ")[-1] if dns_result.passed else None
        if resolved_ip:
            report.checks.append(self.check_tcp_port(hostname, 443, resolved_ip))
            report.checks.append(self.check_tcp_port(hostname, 80, resolved_ip))
            if resolved_ip:
                report.checks.append(self.check_subnet_membership(resolved_ip, subnet))

        report.checks.append(self.check_dhcp_server(dhcp_server, client_mac))

        return report


if __name__ == "__main__":
    dns = MockDNSResolver()
    dhcp = MockDHCPChecker()
    checker = ConnectivityChecker(dns, dhcp)

    for hostname in ["internal.nebius.net", "nebius.com", "unknown.host.xyz"]:
        report = checker.run_full_diagnostic(hostname)
        print(report.summary())
        for c in report.failed_checks:
            print(f"  FAIL: {c.check_name} — {c.detail}")
