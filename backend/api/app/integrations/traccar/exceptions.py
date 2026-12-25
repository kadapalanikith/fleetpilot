class TraccarError(Exception):
    """Base exception for Traccar integration failures."""


class TraccarConnectionError(TraccarError):
    """Raised when Traccar is unreachable or times out."""


class TraccarAuthError(TraccarError):
    """Raised when authentication with Traccar fails."""


class TraccarAPIError(TraccarError):
    """Raised when Traccar returns a non-success HTTP status."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"Traccar API error ({status_code}): {message}")
        self.status_code = status_code
        self.message = message
