"""Network helpers."""

import socket


def is_connected(timeout: float = 3) -> bool:
    try:
        with socket.create_connection(("www.google.com", 80), timeout=timeout):
            return True
    except OSError:
        return False
