"""D3S-154: the allowlist proxy admits only package registries over 443 at global addresses."""
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from contract_master import egress, sandbox_relay


def resolver_for(address):
    def resolve(host, port, **kwargs):
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 6, "", (address, port))]
    return resolve


def echo_upper(conn):
    with conn:
        conn.sendall(conn.recv(64).upper())


class TargetTests(unittest.TestCase):
    def test_parses_connect_lines_only(self):
        self.assertEqual(egress.target(b"CONNECT PyPI.org.:443 HTTP/1.1\r\nHost: pypi.org\r\n\r\n"), ("pypi.org", 443))
        for header in (b"GET http://pypi.org/ HTTP/1.1\r\n\r\n", b"CONNECT pypi.org HTTP/1.1\r\n\r\n",
                       b"CONNECT pypi.org:x HTTP/1.1\r\n\r\n", b"CONNECT pypi.org:443\r\n\r\n", b"\xff\r\n\r\n"):
            self.assertIsNone(egress.target(header), header)

    def test_allowlist_is_exact_host_and_port_443(self):
        self.assertTrue(egress.allowed("registry.npmjs.org", 443))
        for host, port in (("registry.npmjs.org", 80), ("evil.registry.npmjs.org", 443), ("pypi.org.evil", 443),
                           ("151.101.0.223", 443), ("[::1]", 443)):
            self.assertFalse(egress.allowed(host, port), (host, port))

    def test_only_global_addresses_resolve(self):
        self.assertEqual(egress.global_address("pypi.org", 443, resolver_for("151.101.0.223")),
                         (socket.AF_INET, ("151.101.0.223", 443)))
        for address in ("10.0.0.5", "127.0.0.1", "169.254.169.254", "192.168.1.10", "100.64.0.1", "::1",
                        "fe80::1", "::ffff:10.0.0.5", "fd00::1"):
            self.assertIsNone(egress.global_address("pypi.org", 443, resolver_for(address)), address)

    def test_any_private_answer_refuses_the_whole_name(self):
        def mixed(host, port, **kwargs):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("151.101.0.223", port)),
                    (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", port))]
        self.assertIsNone(egress.global_address("pypi.org", 443, mixed))

    def test_resolution_failure_refuses(self):
        def broken(host, port, **kwargs):
            raise socket.gaierror("no name")
        self.assertIsNone(egress.global_address("pypi.org", 443, broken))


class ProxyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / egress.SOCKET_NAME)
        self.connected = []

    def start(self, address="151.101.0.223"):
        def connector(family, sockaddr):
            self.connected.append(sockaddr)
            ours, theirs = socket.socketpair()
            threading.Thread(target=echo_upper, args=(theirs,), daemon=True).start()
            return ours
        proxy = egress.Proxy(self.path, resolver=resolver_for(address), connector=connector)
        proxy.start()
        self.addCleanup(proxy.close)
        return proxy

    def ask(self, request):
        client = socket.socket(socket.AF_UNIX)
        client.settimeout(10)
        client.connect(self.path)
        with client:
            client.sendall(request)
            data = b""
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    return data
                data += chunk
                if b"\r\n\r\n" in data and (not request.endswith(b"ping") or data.endswith(b"PING")):
                    return data

    def test_tunnels_an_allowlisted_host_to_the_checked_address(self):
        proxy = self.start()
        reply = self.ask(b"CONNECT pypi.org:443 HTTP/1.1\r\nHost: pypi.org\r\n\r\nping")
        self.assertTrue(reply.startswith(b"HTTP/1.1 200"), reply)
        self.assertTrue(reply.endswith(b"PING"), reply)
        self.assertEqual(self.connected, [("151.101.0.223", 443)])
        self.assertEqual(proxy.refused(), [])

    def test_refuses_and_logs_everything_else(self):
        proxy = self.start()
        for request in (b"CONNECT evil.example:443 HTTP/1.1\r\n\r\n", b"CONNECT pypi.org:22 HTTP/1.1\r\n\r\n",
                        b"GET http://pypi.org/simple/ HTTP/1.1\r\n\r\n", b"CONNECT 151.101.0.223:443 HTTP/1.1\r\n\r\n"):
            self.assertTrue(self.ask(request).startswith(b"HTTP/1.1 403"), request)
        self.assertEqual(self.connected, [])
        self.assertEqual(proxy.refused(), ["evil.example:443 (not allowlisted)", "pypi.org:22 (not allowlisted)",
                                           "malformed request (not allowlisted)",
                                           "151.101.0.223:443 (not allowlisted)"])
        self.assertEqual(proxy.refused(), [], "the log is taken once per check")

    def test_refuses_an_allowlisted_name_that_resolves_to_the_lan(self):
        proxy = self.start("192.168.1.10")
        self.assertTrue(self.ask(b"CONNECT pypi.org:443 HTTP/1.1\r\n\r\n").startswith(b"HTTP/1.1 403"))
        self.assertEqual(self.connected, [])
        self.assertEqual(proxy.refused(), ["pypi.org:443 (non-global address)"])


class RelayTests(unittest.TestCase):
    def test_forwards_a_tcp_connection_to_the_unix_socket(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "proxy.sock")
            upstream = socket.socket(socket.AF_UNIX)
            upstream.bind(path)
            upstream.listen(1)
            self.addCleanup(upstream.close)

            def echo():
                conn, _ = upstream.accept()
                with conn:
                    conn.sendall(conn.recv(64)[::-1])
            threading.Thread(target=echo, daemon=True).start()
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            self.addCleanup(listener.close)
            threading.Thread(target=sandbox_relay.serve, args=(listener, path), daemon=True).start()
            client = socket.create_connection(listener.getsockname(), timeout=10)
            with client:
                client.sendall(b"abc")
                self.assertEqual(client.recv(64), b"cba")
                self.assertEqual(client.recv(64), b"", "the relay closes when the proxy side closes")

    def test_main_runs_the_check_and_returns_its_exit_code(self):
        self.assertEqual(sandbox_relay.run_check(["python3", "-c", "raise SystemExit(3)"]), 3)
        self.assertEqual(sandbox_relay.run_check(["/nonexistent/check"]), 127)
        self.assertEqual(sandbox_relay.main(["no-separator"]), 2)


if __name__ == "__main__":
    unittest.main()
