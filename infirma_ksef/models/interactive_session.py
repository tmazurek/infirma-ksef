"""
Interactive session models for KSeF invoice submission.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, List
from decimal import Decimal

from sqlalchemy import DateTime, String, Text, Boolean, Integer, Numeric, ForeignKey
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class InteractiveSessionStatus(str, Enum):
    """Interactive session status."""
    OPENING = "opening"
    ACTIVE = "active"
    CLOSING = "closing"
    CLOSED = "closed"
    FAILED = "failed"


class InvoiceSubmissionStatus(str, Enum):
    """Invoice submission status within interactive session."""
    PENDING = "pending"
    ENCRYPTING = "encrypting"
    SUBMITTING = "submitting"
    SUBMITTED = "submitted"
    PROCESSING = "processing"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    FAILED = "failed"


class InteractiveSession(Base):
    """Interactive session model for KSeF invoice submission."""
    
    __tablename__ = "interactive_sessions"
    
    # Session identification
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        comment="User ID who owns this session"
    )
    
    ksef_session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ksef_sessions.id"),
        nullable=False,
        comment="Associated KSeF authentication session"
    )
    
    reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        comment="KSeF interactive session reference number"
    )
    
    # Session configuration
    form_code_system: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="FA (2)",
        comment="Form code system (e.g., 'FA (2)')"
    )
    
    form_code_schema_version: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="1-0E",
        comment="Form code schema version"
    )
    
    form_code_value: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="FA",
        comment="Form code value"
    )
    
    # Encryption information
    symmetric_key: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Encrypted symmetric key for invoice encryption"
    )
    
    encrypted_symmetric_key: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Symmetric key encrypted with KSeF public key"
    )
    
    initialization_vector: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Initialization vector for AES encryption"
    )
    
    # Session status and timing
    status: Mapped[InteractiveSessionStatus] = mapped_column(
        String(20),
        default=InteractiveSessionStatus.OPENING,
        comment="Current session status"
    )
    
    opened_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the session was opened"
    )
    
    closed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the session was closed"
    )
    
    # Statistics
    total_invoices_submitted: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Total number of invoices submitted in this session"
    )
    
    successful_invoices: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Number of successfully processed invoices"
    )
    
    failed_invoices: Mapped[int] = mapped_column(
        Integer,
        default=0,
        comment="Number of failed invoices"
    )
    
    # Error information
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if session failed"
    )
    
    error_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed error information"
    )
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="interactive_sessions")
    ksef_session: Mapped["KSeFSession"] = relationship("KSeFSession")
    invoice_submissions: Mapped[List["InvoiceSubmission"]] = relationship(
        "InvoiceSubmission",
        back_populates="interactive_session",
        cascade="all, delete-orphan"
    )


class InvoiceSubmission(Base):
    """Invoice submission within an interactive session."""
    
    __tablename__ = "invoice_submissions"
    
    # Session reference
    interactive_session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interactive_sessions.id"),
        nullable=False,
        comment="Interactive session this submission belongs to"
    )
    
    # Invoice reference (optional - for local invoices)
    invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("invoices.id"),
        nullable=True,
        comment="Local invoice ID if available"
    )
    
    # Submission identification
    reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        comment="KSeF submission reference number"
    )
    
    ordinal_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Ordinal number within the session"
    )
    
    # Invoice content and metadata
    invoice_xml_content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Original invoice XML content"
    )
    
    invoice_hash: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="SHA256 hash of original invoice (Base64)"
    )
    
    invoice_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Size of original invoice in bytes"
    )
    
    # Encrypted content
    encrypted_invoice_content: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Encrypted invoice content (Base64)"
    )
    
    encrypted_invoice_hash: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="SHA256 hash of encrypted invoice (Base64)"
    )
    
    encrypted_invoice_size: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Size of encrypted invoice in bytes"
    )
    
    # Submission configuration
    offline_mode: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        comment="Whether this is an offline mode submission"
    )
    
    hash_of_corrected_invoice: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Hash of corrected invoice for technical corrections"
    )
    
    # Status and timing
    status: Mapped[InvoiceSubmissionStatus] = mapped_column(
        String(20),
        default=InvoiceSubmissionStatus.PENDING,
        comment="Current submission status"
    )
    
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the invoice was submitted to KSeF"
    )
    
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the invoice processing was completed"
    )
    
    # KSeF response information
    ksef_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="KSeF number assigned to the invoice"
    )
    
    receive_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Date when KSeF received the invoice"
    )
    
    # Status information from KSeF
    ksef_status_code: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Status code from KSeF API"
    )
    
    ksef_status_description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Status description from KSeF API"
    )
    
    ksef_status_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed status information from KSeF"
    )
    
    # Error information
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if submission failed"
    )
    
    error_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed error information"
    )
    
    # Relationships
    interactive_session: Mapped["InteractiveSession"] = relationship(
        "InteractiveSession",
        back_populates="invoice_submissions"
    )
    invoice: Mapped[Optional["Invoice"]] = relationship("Invoice")
