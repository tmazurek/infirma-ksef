"""
Custom exceptions for the Infirma KSeF application.
"""


class InfirmaKSeFError(Exception):
    """Base exception for all Infirma KSeF errors."""
    pass


class DatabaseError(InfirmaKSeFError):
    """Database operation error."""
    pass


class AuthenticationError(InfirmaKSeFError):
    """Authentication error."""
    pass


class KSeFAPIError(InfirmaKSeFError):
    """KSeF API error."""
    
    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data


class EncryptionError(InfirmaKSeFError):
    """Encryption/decryption error."""
    pass


class ValidationError(InfirmaKSeFError):
    """Data validation error."""
    pass


class SessionError(InfirmaKSeFError):
    """Session management error."""
    pass


class InvoiceError(InfirmaKSeFError):
    """Invoice processing error."""
    pass


class TaxCalculationError(InfirmaKSeFError):
    """Tax calculation error."""
    pass


class SyncError(InfirmaKSeFError):
    """Sync operation error."""
    pass
