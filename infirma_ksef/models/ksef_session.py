"""
KSeF session and authentication models.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import DateTime, String, Text, Boolean
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SessionStatus(str, Enum):
    """KSeF session status."""
    AUTHENTICATING = "authenticating"
    AUTHENTICATED = "authenticated"
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    FAILED = "failed"


class AuthenticationMethod(str, Enum):
    """KSeF authentication method."""
    XADES = "xades"
    TOKEN = "token"


class KSeFSession(Base):
    """KSeF authentication session model."""
    
    __tablename__ = "ksef_sessions"
    
    # Session identification
    user_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="User ID associated with this session"
    )

    reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        comment="KSeF session reference number"
    )
    
    # Authentication details
    authentication_method: Mapped[AuthenticationMethod] = mapped_column(
        String(50),
        nullable=False,
        comment="Method used for authentication"
    )
    
    # Token information
    access_token: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Encrypted access token"
    )
    
    refresh_token: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Encrypted refresh token"
    )
    
    # Token expiration
    access_token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Access token expiration time"
    )
    
    refresh_token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Refresh token expiration time"
    )
    
    # Session status
    status: Mapped[SessionStatus] = mapped_column(
        String(20),
        default=SessionStatus.ACTIVE,
        comment="Current session status"
    )
    
    # Challenge information
    challenge: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        comment="Authentication challenge"
    )
    
    challenge_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Challenge generation timestamp"
    )
    
    # Operation token (temporary)
    operation_token: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Temporary operation token for authentication process"
    )

    operation_token_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Operation token expiration time"
    )

    # Token refresh tracking
    last_token_refresh: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When access token was last refreshed"
    )
    
    # Session metadata
    user_agent: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="User agent used for authentication"
    )
    
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),
        nullable=True,
        comment="IP address used for authentication"
    )
    
    # Error information
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if authentication failed"
    )

    error_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed error information"
    )

    error_count: Mapped[int] = mapped_column(
        default=0,
        comment="Number of consecutive errors"
    )
    
    # Additional session data
    session_data: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Additional session metadata"
    )
    
    # Timestamps
    authenticated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When authentication was completed"
    )
    
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When session was last used"
    )
    
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When session was revoked"
    )
    
    @property
    def is_active(self) -> bool:
        """Check if session is active and tokens are valid."""
        if self.status != SessionStatus.ACTIVE:
            return False
        
        if not self.access_token or not self.access_token_expires_at:
            return False
        
        return self.access_token_expires_at > datetime.utcnow()
    
    @property
    def can_refresh(self) -> bool:
        """Check if session can be refreshed."""
        if self.status != SessionStatus.ACTIVE:
            return False
        
        if not self.refresh_token or not self.refresh_token_expires_at:
            return False
        
        return self.refresh_token_expires_at > datetime.utcnow()
    
    def mark_as_used(self) -> None:
        """Mark session as recently used."""
        self.last_used_at = datetime.utcnow()
    
    def mark_as_error(self, error_message: str) -> None:
        """Mark session as having an error."""
        self.last_error = error_message
        self.error_count += 1
        if self.error_count >= 5:  # Too many errors
            self.status = SessionStatus.ERROR
    
    def revoke(self) -> None:
        """Revoke the session."""
        self.status = SessionStatus.REVOKED
        self.revoked_at = datetime.utcnow()
        self.access_token = None
        self.refresh_token = None
    
    def __repr__(self) -> str:
        return (
            f"<KsefSession(ref={self.reference_number}, "
            f"status={self.status}, "
            f"method={self.authentication_method})>"
        )
