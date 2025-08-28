"""
Tax calculation API endpoints.
"""

from datetime import date
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db_session
from ..services.tax_calculation_service import TaxCalculationService
from ..models.tax_calculation import TaxType, TaxPeriod


router = APIRouter()


# Request/Response Models

class TaxCalculationRequest(BaseModel):
    """Request model for tax calculations."""
    user_id: str = Field(..., description="User ID")
    year: int = Field(..., ge=2020, le=2030, description="Tax year")
    month: int = Field(..., ge=1, le=12, description="Tax month")


class VATCalculationResponse(BaseModel):
    """Response model for VAT calculations."""
    period: str
    sales_net_amount: float
    sales_vat_amount: float
    purchase_net_amount: float
    purchase_vat_amount: float
    vat_to_pay: float
    vat_to_refund: float
    calculation_details: Dict[str, Any]
    calculated_at: Optional[date]


class PITCalculationResponse(BaseModel):
    """Response model for PIT calculations."""
    period: str
    revenue_amount: float
    flat_rate_percentage: float
    pit_advance_payment: float
    deductible_costs: float
    calculation_details: Dict[str, Any]
    calculated_at: Optional[date]


class ZUSCalculationResponse(BaseModel):
    """Response model for ZUS calculations."""
    period: str
    monthly_revenue: float
    yearly_revenue_to_date: float
    health_insurance_base: float
    health_insurance_amount: float
    social_insurance_base: float
    pension_insurance: float
    disability_insurance: float
    sickness_insurance: float
    accident_insurance: float
    total_social_insurance: float
    total_zus_payment: float
    current_threshold_level: int
    threshold_crossed_this_month: bool
    calculation_details: Dict[str, Any]
    calculated_at: Optional[date]


class TaxSummaryResponse(BaseModel):
    """Response model for comprehensive tax summary."""
    period: str
    vat: Dict[str, float]
    pit: Dict[str, float]
    zus: Dict[str, Any]
    totals: Dict[str, float]


class TaxHistoryResponse(BaseModel):
    """Response model for tax calculation history."""
    calculations: List[Dict[str, Any]]
    total_count: int
    period_from: str
    period_to: str


# API Endpoints

@router.post("/vat/calculate", response_model=VATCalculationResponse)
async def calculate_vat(
    request: TaxCalculationRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """Calculate monthly VAT for a user."""
    try:
        service = TaxCalculationService()
        calculation = await service.calculate_monthly_vat(
            db, request.user_id, request.year, request.month
        )
        
        return VATCalculationResponse(
            period=f"{request.year}-{request.month:02d}",
            sales_net_amount=float(calculation.sales_net_amount),
            sales_vat_amount=float(calculation.sales_vat_amount),
            purchase_net_amount=float(calculation.purchase_net_amount),
            purchase_vat_amount=float(calculation.purchase_vat_amount),
            vat_to_pay=float(calculation.vat_to_pay),
            vat_to_refund=float(calculation.vat_to_refund),
            calculation_details=calculation.calculation_details or {},
            calculated_at=calculation.calculated_at
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tax calculation failed: {e}")


@router.post("/pit/calculate", response_model=PITCalculationResponse)
async def calculate_pit(
    request: TaxCalculationRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """Calculate monthly PIT for a user."""
    try:
        service = TaxCalculationService()
        calculation = await service.calculate_monthly_pit(
            db, request.user_id, request.year, request.month
        )
        
        return PITCalculationResponse(
            period=f"{request.year}-{request.month:02d}",
            revenue_amount=float(calculation.revenue_amount),
            flat_rate_percentage=float(calculation.flat_rate_percentage),
            pit_advance_payment=float(calculation.pit_advance_payment),
            deductible_costs=float(calculation.deductible_costs),
            calculation_details=calculation.calculation_details or {},
            calculated_at=calculation.calculated_at
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tax calculation failed: {e}")


@router.post("/zus/calculate", response_model=ZUSCalculationResponse)
async def calculate_zus(
    request: TaxCalculationRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """Calculate monthly ZUS for a user."""
    try:
        service = TaxCalculationService()
        calculation = await service.calculate_monthly_zus(
            db, request.user_id, request.year, request.month
        )
        
        return ZUSCalculationResponse(
            period=f"{request.year}-{request.month:02d}",
            monthly_revenue=float(calculation.monthly_revenue),
            yearly_revenue_to_date=float(calculation.yearly_revenue_to_date),
            health_insurance_base=float(calculation.health_insurance_base),
            health_insurance_amount=float(calculation.health_insurance_amount),
            social_insurance_base=float(calculation.social_insurance_base),
            pension_insurance=float(calculation.pension_insurance),
            disability_insurance=float(calculation.disability_insurance),
            sickness_insurance=float(calculation.sickness_insurance),
            accident_insurance=float(calculation.accident_insurance),
            total_social_insurance=float(calculation.total_social_insurance),
            total_zus_payment=float(calculation.total_zus_payment),
            current_threshold_level=calculation.current_threshold_level,
            threshold_crossed_this_month=calculation.threshold_crossed_this_month,
            calculation_details=calculation.calculation_details or {},
            calculated_at=calculation.calculated_at
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tax calculation failed: {e}")


@router.post("/summary", response_model=TaxSummaryResponse)
async def get_tax_summary(
    request: TaxCalculationRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """Get comprehensive tax summary for a period."""
    try:
        service = TaxCalculationService()
        summary = await service.get_tax_summary(
            db, request.user_id, request.year, request.month
        )
        
        return TaxSummaryResponse(**summary)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Tax calculation failed: {e}")


@router.get("/history/{user_id}", response_model=TaxHistoryResponse)
async def get_tax_history(
    user_id: str,
    year_from: int = Query(..., ge=2020, le=2030, description="Start year"),
    month_from: int = Query(..., ge=1, le=12, description="Start month"),
    year_to: int = Query(..., ge=2020, le=2030, description="End year"),
    month_to: int = Query(..., ge=1, le=12, description="End month"),
    tax_type: Optional[TaxType] = Query(None, description="Filter by tax type"),
    db: AsyncSession = Depends(get_db_session)
):
    """Get tax calculation history for a user."""
    try:
        service = TaxCalculationService()
        history = await service.get_tax_history(
            db, user_id, year_from, month_from, year_to, month_to, tax_type
        )
        
        return TaxHistoryResponse(
            calculations=history["calculations"],
            total_count=history["total_count"],
            period_from=f"{year_from}-{month_from:02d}",
            period_to=f"{year_to}-{month_to:02d}"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get tax history: {e}")


@router.get("/rates", response_model=Dict[str, Any])
async def get_tax_rates():
    """Get current tax rates and thresholds."""
    service = TaxCalculationService()
    return {
        "vat_rates": service.settings.vat_rates,
        "zus_thresholds": service.settings.zus_health_insurance_thresholds,
        "social_insurance_rates": {
            "pension": 0.1952,
            "disability": 0.08,
            "sickness": 0.0245,
            "accident": 0.0167
        },
        "year": 2025,
        "last_updated": "2025-01-01"
    }
