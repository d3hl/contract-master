"""Run candidate code under bubblewrap: no coordinator credentials, manager state, agent sockets or LAN.

The argv is fixed here; no registry or issue field changes it. Network goes only through
the allowlist proxy (egress.py). Setting the sandbox up is checked first and never skipped.
"""
import contextlib
import subprocess
import tempfile
from pathlib import Path

from . import egress
from .contracts import ContractError

BWRAP = "/usr/bin/bwrap"
PYTHON = "/usr/bin/python3"
RELAY = Path(__file__).resolve().with_name("sandbox_relay.py")
RELAY_PATH = "/opt/cm/relay.py"
WORK, HOME, RUN = "/work", "/home/sandbox", "/run/cm"
ETC = ("alternatives", "crypto-policies", "group", "hosts", "ld.so.cache", "localtime", "nsswitch.conf",
       "passwd", "pki", "ssl")
PROXY_URL = "http://127.0.0.1:" + str(egress.RELAY_PORT)
# Loopback is the sandbox's own network namespace, so local test servers bypass the proxy.
LOCAL = "localhost,127.0.0.1,::1"
ENV = {"PATH": "/usr/bin", "HOME": HOME, "TMPDIR": "/tmp", "LANG": "C.UTF-8", "CI": "1",
       "HTTPS_PROXY": PROXY_URL, "https_proxy": PROXY_URL, "HTTP_PROXY": PROXY_URL, "http_proxy": PROXY_URL,
       "NO_PROXY": LOCAL, "no_proxy": LOCAL}
PROBE_TIMEOUT = 30


def argv(work, run_dir, command):
    args = [BWRAP, "--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--new-session",
            "--cap-drop", "ALL", "--ro-bind", "/usr", "/usr"]
    for name in ("bin", "lib", "lib64", "sbin"):
        args += ["--symlink", "usr/" + name, "/" + name]
    for name in ETC:
        args += ["--ro-bind-try", "/etc/" + name, "/etc/" + name]
    args += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", HOME,
             "--bind", str(work), WORK, "--ro-bind", str(run_dir), RUN, "--ro-bind", str(RELAY), RELAY_PATH,
             "--chdir", WORK, "--clearenv"]
    for key, value in ENV.items():
        args += ["--setenv", key, value]
    return args + ["--", PYTHON, "-I", RELAY_PATH, "--", *command]


def _unavailable(detail):
    return ContractError("Check sandbox unavailable: " + (detail.strip()[-300:] or "no detail")
                         + "; verification stops, never run checks without it")


class Session:
    def __init__(self, runner, run_dir, proxy):
        self.runner, self.run_dir, self.proxy = runner, run_dir, proxy

    def run(self, command, work, timeout):
        return self.runner(argv(work, self.run_dir, command), stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=timeout, check=False)

    def refused(self):
        return self.proxy.refused()


class Sandbox:
    """One bwrap sandbox per check; network only through the allowlist proxy."""
    def __init__(self, runner=subprocess.run, proxy=egress.Proxy):
        self.runner, self.proxy = runner, proxy

    def probe(self):
        """Isolation that will be in force, or ContractError before any candidate code runs."""
        try:
            version = self.runner([BWRAP, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=PROBE_TIMEOUT, check=False)
            if version.returncode:
                raise _unavailable(version.stderr or "bwrap --version failed")
            with tempfile.TemporaryDirectory(prefix="cm-probe-") as temp:
                work, run_dir = Path(temp) / "work", Path(temp) / "run"
                work.mkdir()
                run_dir.mkdir(mode=0o700)
                done = self.runner(argv(work, run_dir, ["/usr/bin/true"]), stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=PROBE_TIMEOUT, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise _unavailable(str(error)) from None
        if done.returncode:
            raise _unavailable(done.stderr or "exit " + str(done.returncode))
        return {"mechanism": "bwrap", "version": (version.stdout.split() or ["unknown"])[-1], "network": "proxy",
                "allowed_hosts": list(egress.ALLOWED_HOSTS), "tree": "clone"}

    @contextlib.contextmanager
    def session(self):
        with tempfile.TemporaryDirectory(prefix="cm-egress-") as temp:
            run_dir = Path(temp) / "run"
            run_dir.mkdir(mode=0o700)
            proxy = self.proxy(str(run_dir / egress.SOCKET_NAME))
            proxy.start()
            try:
                yield Session(self.runner, run_dir, proxy)
            finally:
                proxy.close()
