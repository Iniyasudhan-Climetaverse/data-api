"""
Error types. Raise one of these anywhere; main.py turns it into an HTTP answer:

    {"detail": "<message you can show to a person>"}
"""


class AppError(Exception):
    """Base class. status_code becomes the HTTP status."""
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class BadRequestError(AppError):
    """The request itself is wrong (wrong file type, empty file, bad value)."""
    status_code = 400


class NotFoundError(AppError):
    """The job or question does not exist."""
    status_code = 404


class ConflictError(AppError):
    """Steps are done in the wrong order (for example step 3 before step 2)."""
    status_code = 409
