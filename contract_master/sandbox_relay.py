"""Inside the check sandbox: forward 127.0.0.1:3128 to the manager's proxy socket, then run the check.

bwrap mounts this one file read-only and runs it with `python3 -I`, so it imports only the
standard library. The proxy on the host enforces the allowlist; this relay grants nothing.
"""
import select
import socket
import subprocess
import sys
import threading

SOCKET = "/run/cm/proxy.sock"
PORT = 3128
IDLE_SECONDS = 300


def pipe(left, right, idle=IDLE_SECONDS):
    """Copy bytes both ways until either side closes, errors or stays idle."""
    sockets = (left, right)
    while True:
        try:
            ready, _, _ = select.select(sockets, (), (), idle)
            if not ready:
                return
            for source in ready:
                data = source.recv(65536)
                if not data:
                    return
                (right if source is left else left).sendall(data)
        except OSError:
            return


def forward(client, path):
    with client:
        upstream = socket.socket(socket.AF_UNIX)
        with upstream:
            try:
                upstream.connect(path)
            except OSError:
                return
            pipe(client, upstream)


def serve(listener, path=SOCKET):
    while True:
        try:
            client, _ = listener.accept()
        except OSError:
            return
        threading.Thread(target=forward, args=(client, path), daemon=True).start()


def run_check(argv):
    try:
        return subprocess.call(argv)
    except OSError as error:
        print("check could not start: " + str(error), file=sys.stderr)
        return 127


def main(args):
    if args[:1] != ["--"] or len(args) < 2:
        print("usage: sandbox_relay.py -- CHECK...", file=sys.stderr)
        return 2
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", PORT))
    listener.listen(64)
    threading.Thread(target=serve, args=(listener,), daemon=True).start()
    return run_check(args[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
