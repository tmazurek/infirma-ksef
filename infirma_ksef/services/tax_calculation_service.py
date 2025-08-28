"""
Tax calculation service for VAT, PIT, and ZUS calculations.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple

from sqlalchemy import select, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..models.invoice import Invoice, InvoiceType, InvoiceStatus
from ..models.tax_calculation import TaxCalculation, ZusCalculation, TaxType, TaxPeriod
from ..models.user import User


class TaxCalculationService:
    """Service for calculating VAT, PIT, and ZUS taxes."""
    
    def __init__(self):
        self.settings = get_settings()
    
    async def calculate_monthly_vat(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> TaxCalculation:
        """
        Calculate monthly VAT for a user.
        
        Args:
            db: Database session
            user_id: User ID
            year: Tax year
            month: Tax month (1-12)
            
        Returns:
            TaxCalculation object with VAT calculations
        """
        # Get user settings
        user = await self._get_user(db, user_id)
        if not user.is_vat_payer:
            raise ValueError("User is not a VAT payer")
        
        # Get invoices for the period
        sales_invoices = await self._get_invoices_for_period(
            db, user_id, year, month, InvoiceType.SALES
        )
        purchase_invoices = await self._get_invoices_for_period(
            db, user_id, year, month, InvoiceType.PURCHASE
        )
        
        # Calculate sales VAT (output VAT)
        sales_net = sum(inv.net_amount for inv in sales_invoices)
        sales_vat = sum(inv.vat_amount for inv in sales_invoices)
        
        # Calculate purchase VAT (input VAT)
        purchase_net = sum(inv.net_amount for inv in purchase_invoices)
        purchase_vat = sum(inv.vat_amount for inv in purchase_invoices)
        
        # Calculate VAT to pay or refund
        vat_balance = sales_vat - purchase_vat
        vat_to_pay = max(vat_balance, Decimal("0.00"))
        vat_to_refund = abs(min(vat_balance, Decimal("0.00")))
        
        # Create or update tax calculation
        calculation = await self._get_or_create_tax_calculation(
            db, user_id, year, month, TaxType.VAT
        )
        
        calculation.sales_net_amount = sales_net
        calculation.sales_vat_amount = sales_vat
        calculation.purchase_net_amount = purchase_net
        calculation.purchase_vat_amount = purchase_vat
        calculation.vat_to_pay = vat_to_pay
        calculation.vat_to_refund = vat_to_refund
        calculation.calculated_at = date.today()
        calculation.calculation_details = {
            "sales_invoices_count": len(sales_invoices),
            "purchase_invoices_count": len(purchase_invoices),
            "vat_balance": float(vat_balance),
            "calculation_method": "standard"
        }
        
        db.add(calculation)
        await db.commit()
        await db.refresh(calculation)
        
        return calculation
    
    async def calculate_monthly_pit(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> TaxCalculation:
        """
        Calculate monthly PIT (flat rate) for a user.
        
        Args:
            db: Database session
            user_id: User ID
            year: Tax year
            month: Tax month (1-12)
            
        Returns:
            TaxCalculation object with PIT calculations
        """
        # Get user settings
        user = await self._get_user(db, user_id)
        
        # Get sales invoices for revenue calculation
        sales_invoices = await self._get_invoices_for_period(
            db, user_id, year, month, InvoiceType.SALES
        )
        
        # Calculate revenue (gross amount for flat rate)
        revenue = sum(inv.gross_amount for inv in sales_invoices)
        
        # Calculate PIT advance payment
        flat_rate = user.flat_rate_percentage
        pit_advance = revenue * flat_rate
        
        # Create or update tax calculation
        calculation = await self._get_or_create_tax_calculation(
            db, user_id, year, month, TaxType.PIT
        )
        
        calculation.revenue_amount = revenue
        calculation.flat_rate_percentage = flat_rate
        calculation.pit_advance_payment = pit_advance
        calculation.calculated_at = date.today()
        calculation.calculation_details = {
            "sales_invoices_count": len(sales_invoices),
            "flat_rate_percentage": float(flat_rate),
            "calculation_method": "flat_rate"
        }
        
        db.add(calculation)
        await db.commit()
        await db.refresh(calculation)
        
        return calculation
    
    async def calculate_monthly_zus(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> ZusCalculation:
        """
        Calculate monthly ZUS (health insurance) for a user.
        
        Args:
            db: Database session
            user_id: User ID
            year: Tax year
            month: Tax month (1-12)
            
        Returns:
            ZusCalculation object with ZUS calculations
        """
        # Get user settings
        user = await self._get_user(db, user_id)
        
        # Get sales invoices for revenue calculation
        sales_invoices = await self._get_invoices_for_period(
            db, user_id, year, month, InvoiceType.SALES
        )
        
        # Calculate monthly revenue
        monthly_revenue = sum(inv.gross_amount for inv in sales_invoices)
        
        # Get yearly revenue to date
        yearly_revenue = await self._get_yearly_revenue_to_date(
            db, user_id, year, month
        )
        
        # Determine threshold level and calculate health insurance
        threshold_level, health_base, health_amount = self._calculate_health_insurance(
            yearly_revenue, monthly_revenue
        )
        
        # Calculate social insurance if applicable
        social_base = Decimal("0.00")
        pension = Decimal("0.00")
        disability = Decimal("0.00")
        sickness = Decimal("0.00")
        accident = Decimal("0.00")
        total_social = Decimal("0.00")
        
        if user.pays_social_insurance:
            social_base, pension, disability, sickness, accident, total_social = (
                self._calculate_social_insurance(monthly_revenue)
            )
        
        # Total ZUS payment
        total_zus = health_amount + total_social
        
        # Check if threshold was crossed this month
        threshold_crossed = await self._check_threshold_crossed(
            db, user_id, year, month, yearly_revenue
        )
        
        # Create or update ZUS calculation
        calculation = await self._get_or_create_zus_calculation(
            db, user_id, year, month
        )
        
        calculation.monthly_revenue = monthly_revenue
        calculation.yearly_revenue_to_date = yearly_revenue
        calculation.health_insurance_base = health_base
        calculation.health_insurance_amount = health_amount
        calculation.social_insurance_base = social_base
        calculation.pension_insurance = pension
        calculation.disability_insurance = disability
        calculation.sickness_insurance = sickness
        calculation.accident_insurance = accident
        calculation.total_social_insurance = total_social
        calculation.total_zus_payment = total_zus
        calculation.current_threshold_level = threshold_level
        calculation.threshold_crossed_this_month = threshold_crossed
        calculation.calculated_at = date.today()
        calculation.calculation_details = {
            "sales_invoices_count": len(sales_invoices),
            "threshold_level": threshold_level,
            "pays_social_insurance": user.pays_social_insurance,
            "calculation_method": "progressive_thresholds"
        }
        
        db.add(calculation)
        await db.commit()
        await db.refresh(calculation)
        
        return calculation
    
    async def get_tax_summary(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> Dict[str, Any]:
        """
        Get comprehensive tax summary for a period.
        
        Args:
            db: Database session
            user_id: User ID
            year: Tax year
            month: Tax month (1-12)
            
        Returns:
            Dictionary with VAT, PIT, and ZUS calculations
        """
        # Calculate all taxes
        vat_calc = await self.calculate_monthly_vat(db, user_id, year, month)
        pit_calc = await self.calculate_monthly_pit(db, user_id, year, month)
        zus_calc = await self.calculate_monthly_zus(db, user_id, year, month)
        
        return {
            "period": f"{year}-{month:02d}",
            "vat": {
                "sales_net": float(vat_calc.sales_net_amount),
                "sales_vat": float(vat_calc.sales_vat_amount),
                "purchase_net": float(vat_calc.purchase_net_amount),
                "purchase_vat": float(vat_calc.purchase_vat_amount),
                "vat_to_pay": float(vat_calc.vat_to_pay),
                "vat_to_refund": float(vat_calc.vat_to_refund)
            },
            "pit": {
                "revenue": float(pit_calc.revenue_amount),
                "flat_rate_percentage": float(pit_calc.flat_rate_percentage),
                "advance_payment": float(pit_calc.pit_advance_payment)
            },
            "zus": {
                "monthly_revenue": float(zus_calc.monthly_revenue),
                "yearly_revenue_to_date": float(zus_calc.yearly_revenue_to_date),
                "health_insurance": float(zus_calc.health_insurance_amount),
                "social_insurance": float(zus_calc.total_social_insurance),
                "total_payment": float(zus_calc.total_zus_payment),
                "threshold_level": zus_calc.current_threshold_level,
                "threshold_crossed": zus_calc.threshold_crossed_this_month
            },
            "totals": {
                "total_taxes": float(vat_calc.vat_to_pay + pit_calc.pit_advance_payment + zus_calc.total_zus_payment),
                "net_revenue": float(vat_calc.sales_net_amount),
                "gross_revenue": float(pit_calc.revenue_amount)
            }
        }

    # Helper methods

    async def _get_user(self, db: AsyncSession, user_id: str) -> User:
        """Get user by ID."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise ValueError(f"User {user_id} not found")
        return user

    async def _get_invoices_for_period(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int,
        invoice_type: InvoiceType
    ) -> List[Invoice]:
        """Get invoices for a specific period and type."""
        start_date = date(year, month, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1)
        else:
            end_date = date(year, month + 1, 1)

        result = await db.execute(
            select(Invoice).where(
                and_(
                    Invoice.user_id == user_id,
                    Invoice.invoice_type == invoice_type,
                    Invoice.status == InvoiceStatus.ACCEPTED,
                    Invoice.issue_date >= start_date,
                    Invoice.issue_date < end_date
                )
            )
        )
        return result.scalars().all()

    async def _get_or_create_tax_calculation(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int,
        tax_type: TaxType
    ) -> TaxCalculation:
        """Get existing or create new tax calculation."""
        result = await db.execute(
            select(TaxCalculation).where(
                and_(
                    TaxCalculation.user_id == user_id,
                    TaxCalculation.calculation_year == year,
                    TaxCalculation.calculation_month == month,
                    TaxCalculation.tax_type == tax_type
                )
            )
        )
        calculation = result.scalar_one_or_none()

        if not calculation:
            calculation = TaxCalculation(
                user_id=user_id,
                calculation_year=year,
                calculation_month=month,
                tax_type=tax_type,
                period_type=TaxPeriod.MONTHLY
            )

        return calculation

    async def _get_or_create_zus_calculation(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> ZusCalculation:
        """Get existing or create new ZUS calculation."""
        result = await db.execute(
            select(ZusCalculation).where(
                and_(
                    ZusCalculation.user_id == user_id,
                    ZusCalculation.calculation_year == year,
                    ZusCalculation.calculation_month == month
                )
            )
        )
        calculation = result.scalar_one_or_none()

        if not calculation:
            calculation = ZusCalculation(
                user_id=user_id,
                calculation_year=year,
                calculation_month=month,
                threshold_1=Decimal(str(self.settings.zus_health_insurance_thresholds["threshold_1"])),
                threshold_2=Decimal(str(self.settings.zus_health_insurance_thresholds["threshold_2"])),
                health_insurance_rate=Decimal(str(self.settings.zus_health_insurance_thresholds["rate"]))
            )

        return calculation

    async def _get_yearly_revenue_to_date(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int
    ) -> Decimal:
        """Calculate yearly revenue up to the specified month."""
        start_date = date(year, 1, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1)
        else:
            end_date = date(year, month + 1, 1)

        result = await db.execute(
            select(func.sum(Invoice.gross_amount)).where(
                and_(
                    Invoice.user_id == user_id,
                    Invoice.invoice_type == InvoiceType.SALES,
                    Invoice.status == InvoiceStatus.ACCEPTED,
                    Invoice.issue_date >= start_date,
                    Invoice.issue_date < end_date
                )
            )
        )
        total = result.scalar()
        return total or Decimal("0.00")

    def _calculate_health_insurance(
        self,
        yearly_revenue: Decimal,
        monthly_revenue: Decimal
    ) -> Tuple[int, Decimal, Decimal]:
        """
        Calculate health insurance based on revenue thresholds.

        Returns:
            Tuple of (threshold_level, base_amount, insurance_amount)
        """
        thresholds = self.settings.zus_health_insurance_thresholds
        threshold_1 = Decimal(str(thresholds["threshold_1"]))
        threshold_2 = Decimal(str(thresholds["threshold_2"]))
        rate = Decimal(str(thresholds["rate"]))

        if yearly_revenue <= threshold_1:
            # Below first threshold - 60% of average salary
            base_amount = Decimal(str(thresholds["base_amount_1"]))
            threshold_level = 1
        elif yearly_revenue <= threshold_2:
            # Between thresholds - 180% of average salary
            base_amount = Decimal(str(thresholds["base_amount_2"]))
            threshold_level = 2
        else:
            # Above second threshold - 300% of average salary
            base_amount = Decimal(str(thresholds["base_amount_3"]))
            threshold_level = 3

        insurance_amount = base_amount * rate
        return threshold_level, base_amount, insurance_amount

    def _calculate_social_insurance(
        self,
        monthly_revenue: Decimal
    ) -> Tuple[Decimal, Decimal, Decimal, Decimal, Decimal, Decimal]:
        """
        Calculate social insurance contributions.

        Returns:
            Tuple of (base, pension, disability, sickness, accident, total)
        """
        # Social insurance rates (2025 values)
        pension_rate = Decimal("0.1952")  # 19.52%
        disability_rate = Decimal("0.08")  # 8%
        sickness_rate = Decimal("0.0245")  # 2.45%
        accident_rate = Decimal("0.0167")  # 1.67% (average)

        # Base amount for social insurance (minimum wage or revenue)
        min_base = Decimal("4300.00")  # 2025 minimum wage
        base_amount = max(min_base, monthly_revenue)

        # Calculate contributions
        pension = base_amount * pension_rate
        disability = base_amount * disability_rate
        sickness = base_amount * sickness_rate
        accident = base_amount * accident_rate

        total = pension + disability + sickness + accident

        return base_amount, pension, disability, sickness, accident, total

    async def _check_threshold_crossed(
        self,
        db: AsyncSession,
        user_id: str,
        year: int,
        month: int,
        current_yearly_revenue: Decimal
    ) -> bool:
        """Check if a ZUS threshold was crossed this month."""
        if month == 1:
            return False  # No previous month to compare

        # Get previous month's yearly revenue
        prev_month = month - 1 if month > 1 else 12
        prev_year = year if month > 1 else year - 1

        prev_yearly_revenue = await self._get_yearly_revenue_to_date(
            db, user_id, prev_year, prev_month
        )

        thresholds = self.settings.zus_health_insurance_thresholds
        threshold_1 = Decimal(str(thresholds["threshold_1"]))
        threshold_2 = Decimal(str(thresholds["threshold_2"]))

        # Check if any threshold was crossed
        prev_level = self._get_threshold_level(prev_yearly_revenue, threshold_1, threshold_2)
        current_level = self._get_threshold_level(current_yearly_revenue, threshold_1, threshold_2)

        return current_level > prev_level

    def _get_threshold_level(
        self,
        yearly_revenue: Decimal,
        threshold_1: Decimal,
        threshold_2: Decimal
    ) -> int:
        """Get threshold level for given yearly revenue."""
        if yearly_revenue <= threshold_1:
            return 1
        elif yearly_revenue <= threshold_2:
            return 2
        else:
            return 3

    async def get_tax_history(
        self,
        db: AsyncSession,
        user_id: str,
        year_from: int,
        month_from: int,
        year_to: int,
        month_to: int,
        tax_type: Optional[TaxType] = None
    ) -> Dict[str, Any]:
        """
        Get tax calculation history for a user.

        Args:
            db: Database session
            user_id: User ID
            year_from: Start year
            month_from: Start month
            year_to: End year
            month_to: End month
            tax_type: Optional filter by tax type

        Returns:
            Dictionary with calculation history
        """
        # Build query conditions
        conditions = [
            TaxCalculation.user_id == user_id,
            and_(
                TaxCalculation.calculation_year >= year_from,
                TaxCalculation.calculation_year <= year_to
            )
        ]

        # Add month filtering
        if year_from == year_to:
            conditions.append(
                and_(
                    TaxCalculation.calculation_month >= month_from,
                    TaxCalculation.calculation_month <= month_to
                )
            )
        else:
            # Handle multi-year ranges
            conditions.append(
                or_(
                    and_(
                        TaxCalculation.calculation_year == year_from,
                        TaxCalculation.calculation_month >= month_from
                    ),
                    and_(
                        TaxCalculation.calculation_year == year_to,
                        TaxCalculation.calculation_month <= month_to
                    ),
                    and_(
                        TaxCalculation.calculation_year > year_from,
                        TaxCalculation.calculation_year < year_to
                    )
                )
            )

        if tax_type:
            conditions.append(TaxCalculation.tax_type == tax_type)

        # Execute query
        result = await db.execute(
            select(TaxCalculation).where(and_(*conditions))
            .order_by(
                TaxCalculation.calculation_year.desc(),
                TaxCalculation.calculation_month.desc(),
                TaxCalculation.tax_type
            )
        )
        calculations = result.scalars().all()

        # Also get ZUS calculations
        zus_conditions = [
            ZusCalculation.user_id == user_id,
            and_(
                ZusCalculation.calculation_year >= year_from,
                ZusCalculation.calculation_year <= year_to
            )
        ]

        if year_from == year_to:
            zus_conditions.append(
                and_(
                    ZusCalculation.calculation_month >= month_from,
                    ZusCalculation.calculation_month <= month_to
                )
            )
        else:
            zus_conditions.append(
                or_(
                    and_(
                        ZusCalculation.calculation_year == year_from,
                        ZusCalculation.calculation_month >= month_from
                    ),
                    and_(
                        ZusCalculation.calculation_year == year_to,
                        ZusCalculation.calculation_month <= month_to
                    ),
                    and_(
                        ZusCalculation.calculation_year > year_from,
                        ZusCalculation.calculation_year < year_to
                    )
                )
            )

        zus_result = await db.execute(
            select(ZusCalculation).where(and_(*zus_conditions))
            .order_by(
                ZusCalculation.calculation_year.desc(),
                ZusCalculation.calculation_month.desc()
            )
        )
        zus_calculations = zus_result.scalars().all()

        # Format results
        formatted_calculations = []

        # Add tax calculations
        for calc in calculations:
            formatted_calculations.append({
                "id": calc.id,
                "type": calc.tax_type.value,
                "period": f"{calc.calculation_year}-{calc.calculation_month:02d}",
                "year": calc.calculation_year,
                "month": calc.calculation_month,
                "sales_net": float(calc.sales_net_amount) if calc.tax_type == TaxType.VAT else None,
                "sales_vat": float(calc.sales_vat_amount) if calc.tax_type == TaxType.VAT else None,
                "purchase_net": float(calc.purchase_net_amount) if calc.tax_type == TaxType.VAT else None,
                "purchase_vat": float(calc.purchase_vat_amount) if calc.tax_type == TaxType.VAT else None,
                "vat_to_pay": float(calc.vat_to_pay) if calc.tax_type == TaxType.VAT else None,
                "vat_to_refund": float(calc.vat_to_refund) if calc.tax_type == TaxType.VAT else None,
                "revenue": float(calc.revenue_amount) if calc.tax_type == TaxType.PIT else None,
                "pit_advance": float(calc.pit_advance_payment) if calc.tax_type == TaxType.PIT else None,
                "flat_rate": float(calc.flat_rate_percentage) if calc.tax_type == TaxType.PIT else None,
                "calculated_at": calc.calculated_at.isoformat() if calc.calculated_at else None,
                "is_final": calc.is_final,
                "details": calc.calculation_details
            })

        # Add ZUS calculations
        for calc in zus_calculations:
            formatted_calculations.append({
                "id": calc.id,
                "type": "zus",
                "period": f"{calc.calculation_year}-{calc.calculation_month:02d}",
                "year": calc.calculation_year,
                "month": calc.calculation_month,
                "monthly_revenue": float(calc.monthly_revenue),
                "yearly_revenue": float(calc.yearly_revenue_to_date),
                "health_insurance": float(calc.health_insurance_amount),
                "social_insurance": float(calc.total_social_insurance),
                "total_zus": float(calc.total_zus_payment),
                "threshold_level": calc.current_threshold_level,
                "threshold_crossed": calc.threshold_crossed_this_month,
                "calculated_at": calc.calculated_at.isoformat() if calc.calculated_at else None,
                "details": calc.calculation_details
            })

        # Sort by period descending
        formatted_calculations.sort(
            key=lambda x: (x["year"], x["month"], x["type"]),
            reverse=True
        )

        return {
            "calculations": formatted_calculations,
            "total_count": len(formatted_calculations)
        }
