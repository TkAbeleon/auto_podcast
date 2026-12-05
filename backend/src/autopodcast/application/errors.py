"""Erreurs applicatives indépendantes du framework HTTP."""


class ApplicationError(Exception):
    """Erreur métier ou de validation, exposable à l'interface.

    Le message doit être sûr : il ne contient ni chemin interne ni trace.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class NotFoundError(ApplicationError):
    """Ressource inexistante."""


class ConflictError(ApplicationError):
    """Action incompatible avec l'état actuel (règle métier)."""


class PayloadTooLargeError(ApplicationError):
    """Contenu reçu trop volumineux."""
