class PDDLError(Exception):
    """Base exception for all PDDL-related errors."""
    pass


class PDDLParseError(PDDLError):
    """Raised when PDDL parsing fails."""
    pass


class PDDLSemanticError(PDDLError):
    """Raised when PDDL semantic validation fails."""
    pass


class PDDLExecutionError(PDDLError):
    """Raised for general execution errors."""
    pass


class ActionNotFoundError(PDDLExecutionError):
    """Raised when a referenced action does not exist."""
    pass


class PreconditionNotMetError(PDDLExecutionError):
    """Raised when an action's preconditions are not satisfied."""
    pass
