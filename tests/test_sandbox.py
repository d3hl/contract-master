"""D3S-154: candidate checks run in bwrap with no coordinator credentials, state, sockets or LAN.

docs/plans/verification-sandbox.md. The argv and probe tests run everywhere; the
RealSandboxTests run only where rootless bwrap works (the coordinator host), never in CI.
"""
import os
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from contract_master import egress, sandbox, sandbox_relay
from contract_master.contracts import ContractError


def flag_values(args, flag):
    return [args[i + 1] for i, word in enumerate(args) if word == flag]


def pairs(args, flag):
    return [(args[i + 1], args[i + 2]) for i, word in enumerate(args) if word == flag]


def echo_upper(conn):
    with conn:
        conn.sendall(conn.recv(64).upper())


class ArgvTests(unittest.TestCase):
    def setUp(self):
        self.args = sandbox.argv("/host/clone", "/host/run", ["npm", "ci"])

    def test_isolates_every_namespace_and_drops_privileges(self):
        for flag in ("--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent",
                     "--new-session", "--clearenv"):
            self.assertIn(flag, self.args)
        self.assertEqual(flag_values(self.args, "--cap-drop"), ["ALL"])
        self.assertEqual(self.args[0], sandbox.BWRAP)

    def test_mounts_only_usr_the_etc_allowlist_the_clone_and_the_proxy_socket(self):
        read_only = pairs(self.args, "--ro-bind") + pairs(self.args, "--ro-bind-try")
        sources = {source for source, _ in read_only}
        self.assertEqual(sources, {"/usr", "/host/run", str(sandbox.RELAY)} | {"/etc/" + n for n in sandbox.ETC})
        self.assertEqual(pairs(self.args, "--bind"), [("/host/clone", "/work")])
        self.assertIn(("/host/run", "/run/cm"), read_only)
        self.assertEqual(flag_values(self.args, "--tmpfs"), ["/tmp", "/home/sandbox"])
        self.assertEqual(flag_values(self.args, "--chdir"), ["/work"])
        for secret in ("/etc/shadow", "/home", "/run/user", "/root", "/var", "/.state"):
            self.assertFalse(any(source.startswith(secret) for source in sources - {str(sandbox.RELAY)}), secret)

    def test_environment_is_the_fixed_set_and_nothing_inherited_survives(self):
        with mock.patch.dict(os.environ, {"SSH_AUTH_SOCK": "/run/agent", "OP_SESSION_x": "s", "GH_TOKEN": "t"}):
            args = sandbox.argv("/c", "/r", ["true"])
        env = dict(pairs(args, "--setenv"))
        self.assertEqual(env, sandbox.ENV)
        self.assertEqual(env["HTTPS_PROXY"], "http://127.0.0.1:" + str(egress.RELAY_PORT))
        self.assertEqual(env["NO_PROXY"], "localhost,127.0.0.1,::1")
        for word in args:
            self.assertNotIn(word, ("/run/agent", "s", "t"))

    def test_check_argv_runs_last_through_the_relay(self):
        tail = self.args[self.args.index("--") + 1:]
        self.assertEqual(tail, [sandbox.PYTHON, "-I", sandbox.RELAY_PATH, "--", "npm", "ci"])

    def test_relay_and_proxy_agree_on_the_socket_and_port(self):
        self.assertEqual(sandbox_relay.SOCKET, sandbox.RUN + "/" + egress.SOCKET_NAME)
        self.assertEqual(sandbox_relay.PORT, egress.RELAY_PORT)


class ProbeTests(unittest.TestCase):
    def test_missing_bwrap_is_unavailable(self):
        def runner(argv, **kwargs):
            raise FileNotFoundError(argv[0])
        with self.assertRaises(ContractError) as caught:
            sandbox.Sandbox(runner=runner).probe()
        self.assertIn("Check sandbox unavailable", str(caught.exception))

    def test_failed_probe_is_unavailable(self):
        def runner(argv, **kwargs):
            if argv[1:] == ["--version"]:
                return subprocess.CompletedProcess(argv, 0, "bubblewrap 0.10.0\n", "")
            return subprocess.CompletedProcess(argv, 1, "", "bwrap: setting up uid map: Permission denied")
        with self.assertRaises(ContractError) as caught:
            sandbox.Sandbox(runner=runner).probe()
        self.assertIn("Permission denied", str(caught.exception))

    def test_probe_runs_true_in_the_real_sandbox_shape_and_reports_isolation(self):
        seen = []

        def runner(argv, **kwargs):
            seen.append(argv)
            out = "bubblewrap 0.10.0\n" if argv[1:] == ["--version"] else ""
            return subprocess.CompletedProcess(argv, 0, out, "")
        isolation = sandbox.Sandbox(runner=runner).probe()
        self.assertEqual(seen[1][-1], "/usr/bin/true")
        self.assertIn("--disable-userns", seen[1])
        self.assertEqual(isolation, {"mechanism": "bwrap", "version": "0.10.0", "network": "proxy",
                                     "allowed_hosts": list(egress.ALLOWED_HOSTS), "tree": "clone"})


def bwrap_works():
    try:
        sandbox.Sandbox().probe()
    except ContractError:
        return False
    return True


@unittest.skipUnless(bwrap_works(), "rootless bwrap is not available on this host")
class RealSandboxTests(unittest.TestCase):
    def run_in(self, code, box=None):
        with tempfile.TemporaryDirectory() as work, (box or sandbox.Sandbox()).session() as session:
            return session.run(["python3", "-I", "-c", code], Path(work), 60)

    def test_host_home_manager_state_and_agent_sockets_are_absent(self):
        paths = [str(Path.home()), str(Path(__file__).resolve().parents[1] / ".state"), "/run/user"]
        with mock.patch.dict(os.environ, {"SSH_AUTH_SOCK": "/run/user/1000/agent", "GH_TOKEN": "secret"}):
            run = self.run_in("import os; print([p for p in %r if os.path.exists(p)],"
                              " [k for k in ('SSH_AUTH_SOCK', 'GH_TOKEN') if k in os.environ])" % (paths,))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "[] []")

    def test_host_loopback_and_lan_are_unreachable(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]
        run = self.run_in(
            "import socket\n"
            "for address in (('127.0.0.1', %d), ('10.255.255.1', 443), ('192.168.1.1', 22)):\n"
            "    try:\n"
            "        socket.create_connection(address, timeout=2); print('open', address)\n"
            "    except OSError:\n"
            "        pass\n"
            "print('done')\n" % port)
        self.assertEqual(run.stdout.strip(), "done", run.stderr)

    def test_writes_stay_in_the_clone_and_temp(self):
        run = self.run_in("open('planted', 'w').write('x'); open('/tmp/x', 'w').write('x')\n"
                          "try:\n    open('/usr/planted', 'w')\nexcept OSError:\n    print('usr read-only')\n")
        self.assertEqual(run.stdout.strip(), "usr read-only", run.stderr)

    def test_timeout_kills_background_children_that_hold_the_output(self):
        started = time.monotonic()
        with tempfile.TemporaryDirectory() as work, sandbox.Sandbox().session() as session:
            with self.assertRaises(subprocess.TimeoutExpired):
                session.run(["sh", "-c", "sleep 60 & sleep 60"], Path(work), 1)
        self.assertLess(time.monotonic() - started, 20)

    def test_proxy_refuses_other_hosts_and_tunnels_allowlisted_ones(self):
        def connector(family, sockaddr):
            ours, theirs = socket.socketpair()
            threading.Thread(target=echo_upper, args=(theirs,), daemon=True).start()
            return ours

        def resolver(host, port, **kwargs):
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("151.101.0.223", port))]

        def proxy(path):
            return egress.Proxy(path, resolver=resolver, connector=connector)
        box = sandbox.Sandbox(proxy=proxy)
        code = ("import socket\n"
                "def ask(target, body=b''):\n"
                "    s = socket.create_connection(('127.0.0.1', 3128), timeout=10)\n"
                "    s.sendall(b'CONNECT ' + target + b' HTTP/1.1\\r\\nHost: x\\r\\n\\r\\n' + body)\n"
                "    data = b''\n"
                "    while data.count(b'\\r\\n\\r\\n') < 1 or (body and not data.endswith(b'HELLO')):\n"
                "        chunk = s.recv(4096)\n"
                "        if not chunk: break\n"
                "        data += chunk\n"
                "    return data\n"
                "print(ask(b'evil.example:443').split()[1].decode())\n"
                "print(ask(b'pypi.org:443', b'hello').split()[1].decode(), ask(b'pypi.org:443', b'hello')[-5:])\n")
        with tempfile.TemporaryDirectory() as work, box.session() as session:
            run = session.run(["python3", "-I", "-c", code], Path(work), 60)
            refused = session.refused()
        self.assertEqual(run.stdout.split(), ["403", "200", "b'HELLO'"], run.stderr)
        self.assertEqual(refused, ["evil.example:443 (not allowlisted)"])


if __name__ == "__main__":
    unittest.main()
