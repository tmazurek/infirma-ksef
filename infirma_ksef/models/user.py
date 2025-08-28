"""
User model for application authentication and settings.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Numeric, String, Text
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class User(Base):
    """User model for application users."""
    
    __tablename__ = "users"
    
    # Basic user information
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        comment="User email address"
    )
    
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="User full name"
    )
    
    # Business information
    company_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Company/business name"
    )
    
    nip: Mapped[Optional[str]] = mapped_column(
        String(10),
        unique=True,
        nullable=True,
        comment="NIP (tax identification number)"
    )
    
    regon: Mapped[Optional[str]] = mapped_column(
        String(14),
        nullable=True,
        comment="REGON number"
    )
    
    # Address information
    address: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Business address"
    )
    
    postal_code: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        comment="Postal code"
    )
    
    city: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="City"
    )
    
    # Tax settings
    flat_rate_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        default=Decimal("0.12"),
        comment="Flat rate tax percentage (e.g., 0.12 for 12%)"
    )
    
    is_vat_payer: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        comment="Whether user is a VAT payer"
    )
    
    # ZUS settings
    pays_social_insurance: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Whether user pays social insurance"
    )
    
    zus_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Type of ZUS: preferential, standard, etc."
    )
    
    # Account status
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        comment="Whether user account is active"
    )
    
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Whether user email is verified"
    )
    
    # Authentication
    password_hash: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Hashed password"
    )
    
    # Timestamps
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last login timestamp"
    )
    
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Email verification timestamp"
    )
    
    # User preferences
    preferences: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="User preferences and settings"
    )

    # KSeF integration settings
    ksef_settings: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="KSeF integration settings"
    )

    # Relationships
    invoices: Mapped[List["Invoice"]] = relationship(
        "Invoice",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    interactive_sessions: Mapped[List["InteractiveSession"]] = relationship(
        "InteractiveSession",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User(email={self.email}, company={self.company_name})>"
    
    @property
    def display_name(self) -> str:
        """Get display name for the user."""
        return self.company_name or self.full_name
    
    def update_last_login(self) -> None:
        """Update last login timestamp."""
        self.last_login_at = datetime.utcnow()
    
    def verify_email(self) -> None:
        """Mark email as verified."""
        self.is_verified = True
        self.email_verified_at = datetime.utcnow()
