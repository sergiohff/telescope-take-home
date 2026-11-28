"""Typed errors raised by the query pipeline."""


class PipelineError(Exception):
    """Base class for every error the pipeline raises on purpose."""


class TemplateError(PipelineError):
    """The SQL template has unknown placeholders, bad params or missing includes."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("SQL template problems:\n  - " + "\n  - ".join(problems))


class GuardError(PipelineError):
    """The SQL or its result breaks a read-only or cost guard rule."""


class ResultTooLargeError(GuardError):
    """The warehouse returned more rows than the pipeline accepts."""


class WarehouseError(PipelineError):
    """Base class for warehouse client failures."""


class WarehouseConfigError(WarehouseError):
    """The client is missing its URL or token configuration."""


class WarehouseAuthError(WarehouseError):
    """The warehouse rejected the credentials (HTTP 401/403)."""


class WarehouseQueryError(WarehouseError):
    """The warehouse reported an error for the request or the query."""
