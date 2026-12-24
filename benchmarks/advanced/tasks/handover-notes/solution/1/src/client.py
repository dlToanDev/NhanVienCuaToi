"""Client for the partner API. `send(method, path, body, timeout=...)` does the network call."""

ATTEMPTS = 3


def call(send, method, path, body=None, timeout=5):
    attempts = ATTEMPTS if method == "GET" else 1  # a repeated POST could create a second order
    for attempt in range(1, attempts + 1):
        try:
            return send(method, path, body, timeout=timeout)
        except ConnectionError:
            if attempt == attempts:
                raise
