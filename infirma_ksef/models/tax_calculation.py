"""
Tax calculation models for PIT, VAT, and ZUS.
"""

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from sqlalchemy import Date, ForeignKey, Numeric, String, Integer
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class TaxPeriod(str, Enum):
    """Tax calculation period."""
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class TaxType(str, Enum):
    """Type of tax calculation."""
    VAT = "vat"
    PIT = "pit"
    ZUS = "zus"


class TaxCalculation(Base):
    """Monthly tax calculations (VAT, PIT)."""

    __tablename__ = "tax_calculations"

    # User reference
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        comment="User ID"
    )

    # Period information
    calculation_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Tax year"
    )
    
    calculation_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Tax month (1-12)"
    )
    
    tax_type: Mapped[TaxType] = mapped_column(
        String(10),
        nullable=False,
        comment="Type of tax calculation"
    )
    
    period_type: Mapped[TaxPeriod] = mapped_column(
        String(20),
        default=TaxPeriod.MONTHLY,
        comment="Calculation period"
    )
    
    # VAT Calculations
    sales_net_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total sales net amount"
    )
    
    sales_vat_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total sales VAT amount (output VAT)"
    )
    
    purchase_net_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total purchase net amount"
    )
    
    purchase_vat_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total purchase VAT amount (input VAT)"
    )
    
    vat_to_pay: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="VAT amount to pay (output - input)"
    )
    
    vat_to_refund: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="VAT amount to refund (if negative)"
    )
    
    # PIT Calculations (Flat Rate)
    revenue_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total revenue for flat rate calculation"
    )
    
    flat_rate_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        default=Decimal("0.12"),
        comment="Flat rate percentage (e.g., 0.12 for 12%)"
    )
    
    pit_advance_payment: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="PIT advance payment amount"
    )
    
    # Deductible costs (if applicable)
    deductible_costs: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Deductible costs amount"
    )
    
    # Calculation metadata
    calculation_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed calculation breakdown"
    )
    
    # Status
    is_final: Mapped[bool] = mapped_column(
        default=False,
        comment="Whether this calculation is final"
    )
    
    calculated_at: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="When calculation was performed"
    )
    
    def __repr__(self) -> str:
        return (
            f"<TaxCalculation({self.tax_type}, "
            f"{self.calculation_year}-{self.calculation_month:02d}, "
            f"VAT: {self.vat_to_pay}, PIT: {self.pit_advance_payment})>"
        )


class ZusCalculation(Base):
    """ZUS (social security) calculations."""

    __tablename__ = "zus_calculations"

    # User reference
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        comment="User ID"
    )

    # Period information
    calculation_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Calculation year"
    )
    
    calculation_month: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Calculation month (1-12)"
    )
    
    # Income tracking
    monthly_revenue: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Revenue for this month"
    )
    
    yearly_revenue_to_date: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Cumulative yearly revenue"
    )
    
    # Health insurance thresholds
    threshold_1: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("60000.00"),
        comment="First threshold (60,000 PLN)"
    )
    
    threshold_2: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("300000.00"),
        comment="Second threshold (300,000 PLN)"
    )
    
    # Base amounts for health insurance
    health_insurance_base: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Base amount for health insurance calculation"
    )
    
    health_insurance_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        default=Decimal("0.09"),
        comment="Health insurance rate (9%)"
    )
    
    health_insurance_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Health insurance amount to pay"
    )
    
    # Social insurance (if applicable)
    social_insurance_base: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Base for social insurance"
    )
    
    pension_insurance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Pension insurance amount"
    )
    
    disability_insurance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Disability insurance amount"
    )
    
    sickness_insurance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Sickness insurance amount"
    )
    
    accident_insurance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Accident insurance amount"
    )
    
    # Total amounts
    total_social_insurance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        comment="Total social insurance amount"
    )
    
    total_zus_payment: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Total ZUS payment (social + health)"
    )
    
    # Threshold status
    current_threshold_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Current threshold level (1, 2, or 3)"
    )
    
    threshold_crossed_this_month: Mapped[bool] = mapped_column(
        default=False,
        comment="Whether a threshold was crossed this month"
    )
    
    # Calculation details
    calculation_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed calculation breakdown"
    )
    
    calculated_at: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="When calculation was performed"
    )
    
    def __repr__(self) -> str:
        return (
            f"<ZusCalculation({self.calculation_year}-{self.calculation_month:02d}, "
            f"revenue: {self.monthly_revenue}, "
            f"total: {self.total_zus_payment}, "
            f"threshold: {self.current_threshold_level})>"
        )
