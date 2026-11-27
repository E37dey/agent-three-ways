"""Child-process entry point for scripts and agent-written code.

    python -I -X utf8 _bootstrap.py --path DIR [--path DIR ...] -- target.py [args...]

Best-effort guards only (this is NOT a sandbox, see common/sandbox.py):
* outbound sockets to anything other than loopback raise PermissionError
  (loopback stays open because asyncio on Windows needs a local socketpair);
* DNS lookups for non-local names raise PermissionError.
"""

import runpy
import socket
import sys

LOCAL = {"127.0.0.1", "::1", "localhost", None, ""}


def _host(addr):
    return addr[0] if isinstance(addr, tuple) and addr else addr


def _deny(what):
    raise PermissionError(f"network access is disabled in this runner ({what})")


_connect, _connect_ex, _getaddrinfo = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo


def connect(self, addr):
    if _host(addr) not in LOCAL:
        _deny(f"connect {_host(addr)}")
    return _connect(self, addr)


def connect_ex(self, addr):
    if _host(addr) not in LOCAL:
        _deny(f"connect {_host(addr)}")
    return _connect_ex(self, addr)


def getaddrinfo(host, *a, **k):
    if host not in LOCAL:
        _deny(f"resolve {host}")
    return _getaddrinfo(host, *a, **k)


socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, getaddrinfo


def main():
    argv = sys.argv[1:]
    paths = []
    while argv and argv[0] == "--path":
        paths.append(argv[1])
        argv = argv[2:]
    if not argv or argv[0] != "--":
        sys.exit("usage: _bootstrap.py --path DIR -- target.py [args]")
    target, args = argv[1], argv[2:]
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.path[:0] = paths
    sys.argv = [target, *args]
    runpy.run_path(target, run_name="__main__")


if __name__ == "__main__":
    main()
