"""Allowlist HTTPS CONNECT proxy for sandboxed checks; it lives only while one manager command runs.

Only package registries on port 443 at global addresses pass. The proxy resolves each name
itself and connects to the address it checked, so DNS cannot point a check at the LAN.
"""
import ipaddress
import socket
import threading

from .sandbox_relay import pipe

ALLOWED_HOSTS = ("registry.npmjs.org", "pypi.org", "files.pythonhosted.org", "galaxy.ansible.com")
PORT = 443
RELAY_PORT = 3128
SOCKET_NAME = "proxy.sock"
HEADER_LIMIT = 8192
TIMEOUT_SECONDS = 30
FORBIDDEN = b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
ESTABLISHED = b"HTTP/1.1 200 Connection Established\r\n\r\n"


def target(header):
    """(host, port) of a `CONNECT host:port HTTP/1.x` request line, else None."""
    parts = header.split(b"\r\n", 1)[0].decode("ascii", "replace").split()
    if len(parts) != 3 or parts[0] != "CONNECT" or not parts[2].startswith("HTTP/1."):
        return None
    host, sep, port = parts[1].rpartition(":")
    if not sep or not host or not port.isdigit():
        return None
    return host.lower().rstrip("."), int(port)


def allowed(host, port, hosts=ALLOWED_HOSTS):
    return port == PORT and host in hosts


def global_address(host, port, resolver=socket.getaddrinfo):
    """(family, sockaddr) to connect to, or None unless every resolved address is global."""
    try:
        infos = resolver(host, port, type=socket.SOCK_STREAM)
        if not infos or not all(ipaddress.ip_address(info[4][0].split("%")[0]).is_global for info in infos):
            return None
    except (OSError, UnicodeError, ValueError):
        return None
    return infos[0][0], infos[0][4]


def connect(family, sockaddr):
    upstream = socket.socket(family, socket.SOCK_STREAM)
    upstream.settimeout(TIMEOUT_SECONDS)
    try:
        upstream.connect(sockaddr)
    except OSError:
        upstream.close()
        raise
    return upstream


def read_header(client):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = client.recv(4096)
        if not chunk or len(data) + len(chunk) > HEADER_LIMIT:
            return None, b""
        data += chunk
    header, _, rest = data.partition(b"\r\n\r\n")
    return header, rest


class Proxy:
    def __init__(self, path, hosts=ALLOWED_HOSTS, resolver=socket.getaddrinfo, connector=connect):
        self.path, self.hosts, self.resolver, self.connector = path, tuple(hosts), resolver, connector
        self.listener, self.closed = None, threading.Event()
        self.lock, self.log = threading.Lock(), []

    def start(self):
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(self.path)
        self.listener.listen(64)
        self.listener.settimeout(0.2)
        threading.Thread(target=self.serve, daemon=True).start()
        return self

    def close(self):
        self.closed.set()
        if self.listener is not None:
            self.listener.close()

    def serve(self):
        while not self.closed.is_set():
            try:
                client, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self.handle, args=(client,), daemon=True).start()

    def refused(self):
        """Refusals since the last call, so each check reports its own."""
        with self.lock:
            taken, self.log = self.log, []
        return taken

    def _refuse(self, client, name, reason):
        with self.lock:
            self.log.append(name + " (" + reason + ")")
        try:
            client.sendall(FORBIDDEN)
        except OSError:
            pass

    def handle(self, client):
        with client:
            client.settimeout(TIMEOUT_SECONDS)
            try:
                header, rest = read_header(client)
            except OSError:
                return
            found = target(header) if header is not None else None
            if not found or not allowed(found[0], found[1], self.hosts):
                name = "%s:%d" % found if found else "malformed request"
                return self._refuse(client, name, "not allowlisted")
            name = "%s:%d" % found
            address = global_address(found[0], found[1], self.resolver)
            if address is None:
                return self._refuse(client, name, "non-global address")
            try:
                upstream = self.connector(*address)
            except OSError:
                return self._refuse(client, name, "unreachable")
            with upstream:
                try:
                    client.sendall(ESTABLISHED)
                    if rest:
                        upstream.sendall(rest)
                except OSError:
                    return
                client.settimeout(None)
                upstream.settimeout(None)
                pipe(client, upstream)
