"""Errors that map to documented exit codes."""

OK, FAILED, USAGE, BLOCKED, CONFLICT = 0, 1, 2, 3, 4


class NvcError(Exception):
    def __init__(self, message: str, exit_code: int = USAGE) -> None:
        super().__init__(message)
        self.exit_code = exit_code
