"""
Invoice-related data models.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    Date, DateTime, ForeignKey, Numeric, String, Text, Boolean
)
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class InvoiceStatus(str, Enum):
    """Invoice processing status."""
    DRAFT = "draft"
    SENT = "sent"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class InvoiceType(str, Enum):
    """Type of invoice."""
    SALES = "sales"  # Faktura sprzedażowa
    PURCHASE = "purchase"  # Faktura kosztowa


class Invoice(Base):
    """Invoice model representing both sales and purchase invoices."""

    __tablename__ = "invoices"

    # User reference
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        comment="User ID who owns this invoice"
    )

    # Basic invoice information
    invoice_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Invoice number from the document"
    )
    
    ksef_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        comment="KSeF system number"
    )
    
    invoice_type: Mapped[InvoiceType] = mapped_column(
        String(20),
        nullable=False,
        comment="Type of invoice: sales or purchase"
    )
    
    status: Mapped[InvoiceStatus] = mapped_column(
        String(20),
        default=InvoiceStatus.DRAFT,
        comment="Current processing status"
    )
    
    # Dates
    issue_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Invoice issue date"
    )
    
    sale_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Sale/service date"
    )
    
    due_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Payment due date"
    )
    
    # Seller information
    seller_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Seller company name"
    )
    
    seller_nip: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Seller NIP (tax number)"
    )
    
    seller_address: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Seller address"
    )
    
    # Buyer information
    buyer_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Buyer company name"
    )
    
    buyer_nip: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        comment="Buyer NIP (tax number)"
    )
    
    buyer_address: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Buyer address"
    )
    
    # Financial amounts
    net_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Net amount (without VAT)"
    )
    
    vat_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="VAT amount"
    )
    
    gross_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Gross amount (with VAT)"
    )
    
    # Currency
    currency: Mapped[str] = mapped_column(
        String(3),
        default="PLN",
        comment="Currency code (ISO 4217)"
    )
    
    # KSeF specific data
    ksef_reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="KSeF session reference number"
    )
    
    upo_reference_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="UPO (official receipt) reference number"
    )
    
    # Raw XML data from KSeF
    xml_content: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Original XML content from KSeF"
    )
    
    # Additional metadata
    invoice_metadata: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Additional invoice metadata"
    )
    
    # Processing information
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the invoice was processed by KSeF"
    )
    
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if processing failed"
    )
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="invoices")
    items: Mapped[List["InvoiceItem"]] = relationship(
        "InvoiceItem",
        back_populates="invoice",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return (
            f"<Invoice(number={self.invoice_number}, "
            f"type={self.invoice_type}, "
            f"amount={self.gross_amount} {self.currency})>"
        )


class InvoiceItem(Base):
    """Individual line item on an invoice."""
    
    __tablename__ = "invoice_items"
    
    # Foreign key to invoice
    invoice_id: Mapped[str] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to parent invoice"
    )
    
    # Item details
    line_number: Mapped[int] = mapped_column(
        nullable=False,
        comment="Line number on the invoice"
    )
    
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Item description"
    )
    
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(10, 3),
        nullable=False,
        comment="Quantity"
    )
    
    unit: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Unit of measurement"
    )
    
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Unit price (net)"
    )
    
    net_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Net amount for this line"
    )
    
    vat_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        comment="VAT rate (e.g., 0.23 for 23%)"
    )
    
    vat_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="VAT amount for this line"
    )
    
    gross_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Gross amount for this line"
    )
    
    # Relationships
    invoice: Mapped["Invoice"] = relationship(
        "Invoice",
        back_populates="items"
    )
    
    def __repr__(self) -> str:
        return (
            f"<InvoiceItem(line={self.line_number}, "
            f"description={self.description[:30]}..., "
            f"amount={self.gross_amount})>"
        )
