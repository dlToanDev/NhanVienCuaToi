"""Client for the partner API. `send(method, path, body)` does the network call."""

ATTEMPTS = 3


def call(send, method, path, body=None):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return send(method, path, body)
        except ConnectionError:
            if attempt == ATTEMPTS:
                raise
