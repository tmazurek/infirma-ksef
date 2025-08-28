"""
Tests for tax calculation API endpoints.
"""

import pytest
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from infirma_ksef.main import app
from infirma_ksef.models.tax_calculation import TaxCalculation, ZusCalculation, TaxType


class TestTaxCalculationAPI:
    """Test cases for tax calculation API endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def sample_vat_calculation(self):
        """Create sample VAT calculation."""
        return TaxCalculation(
            id="calc-1",
            user_id="test-user-id",
            calculation_year=2024,
            calculation_month=1,
            tax_type=TaxType.VAT,
            sales_net_amount=Decimal("1000.00"),
            sales_vat_amount=Decimal("230.00"),
            purchase_net_amount=Decimal("300.00"),
            purchase_vat_amount=Decimal("69.00"),
            vat_to_pay=Decimal("161.00"),
            vat_to_refund=Decimal("0.00"),
            calculated_at=date(2024, 1, 31)
        )
    
    @pytest.fixture
    def sample_pit_calculation(self):
        """Create sample PIT calculation."""
        return TaxCalculation(
            id="calc-2",
            user_id="test-user-id",
            calculation_year=2024,
            calculation_month=1,
            tax_type=TaxType.PIT,
            revenue_amount=Decimal("1230.00"),
            flat_rate_percentage=Decimal("0.12"),
            pit_advance_payment=Decimal("147.60"),
            deductible_costs=Decimal("0.00"),
            calculated_at=date(2024, 1, 31)
        )
    
    @pytest.fixture
    def sample_zus_calculation(self):
        """Create sample ZUS calculation."""
        return ZusCalculation(
            id="zus-1",
            user_id="test-user-id",
            calculation_year=2024,
            calculation_month=1,
            monthly_revenue=Decimal("1230.00"),
            yearly_revenue_to_date=Decimal("1230.00"),
            health_insurance_base=Decimal("4161.00"),
            health_insurance_amount=Decimal("374.49"),
            social_insurance_base=Decimal("4300.00"),
            pension_insurance=Decimal("839.36"),
            disability_insurance=Decimal("344.00"),
            sickness_insurance=Decimal("105.35"),
            accident_insurance=Decimal("71.81"),
            total_social_insurance=Decimal("1360.52"),
            total_zus_payment=Decimal("1735.01"),
            current_threshold_level=1,
            threshold_crossed_this_month=False,
            calculated_at=date(2024, 1, 31)
        )
    
    def test_calculate_vat_success(self, client, sample_vat_calculation):
        """Test successful VAT calculation endpoint."""
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.calculate_monthly_vat.return_value = sample_vat_calculation

            response = client.post(
                "/api/tax/vat/calculate",
                json={
                    "user_id": "test-user-id",
                    "year": 2024,
                    "month": 1
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["period"] == "2024-01"
            assert data["sales_net_amount"] == 1000.00
            assert data["sales_vat_amount"] == 230.00
            assert data["purchase_net_amount"] == 300.00
            assert data["purchase_vat_amount"] == 69.00
            assert data["vat_to_pay"] == 161.00
            assert data["vat_to_refund"] == 0.00
            assert data["calculated_at"] == "2024-01-31"
    
    def test_calculate_vat_invalid_year(self, client):
        """Test VAT calculation with invalid year."""
        response = client.post(
            "/api/tax/vat/calculate",
            json={
                "user_id": "test-user-id",
                "year": 2019,  # Below minimum
                "month": 1
            }
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_calculate_vat_invalid_month(self, client):
        """Test VAT calculation with invalid month."""
        response = client.post(
            "/api/tax/vat/calculate",
            json={
                "user_id": "test-user-id",
                "year": 2024,
                "month": 13  # Above maximum
            }
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_calculate_vat_service_error(self, client):
        """Test VAT calculation with service error."""
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.calculate_monthly_vat.side_effect = ValueError("User not found")

            response = client.post(
                "/api/tax/vat/calculate",
                json={
                    "user_id": "invalid-user-id",
                    "year": 2024,
                    "month": 1
                }
            )
            
            assert response.status_code == 400
            assert "User not found" in response.json()["detail"]
    
    def test_calculate_pit_success(self, client, sample_pit_calculation):
        """Test successful PIT calculation endpoint."""
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.calculate_monthly_pit.return_value = sample_pit_calculation

            response = client.post(
                "/api/tax/pit/calculate",
                json={
                    "user_id": "test-user-id",
                    "year": 2024,
                    "month": 1
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["period"] == "2024-01"
            assert data["revenue_amount"] == 1230.00
            assert data["flat_rate_percentage"] == 0.12
            assert data["pit_advance_payment"] == 147.60
            assert data["deductible_costs"] == 0.00
            assert data["calculated_at"] == "2024-01-31"
    
    def test_calculate_zus_success(self, client, sample_zus_calculation):
        """Test successful ZUS calculation endpoint."""
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.calculate_monthly_zus.return_value = sample_zus_calculation

            response = client.post(
                "/api/tax/zus/calculate",
                json={
                    "user_id": "test-user-id",
                    "year": 2024,
                    "month": 1
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["period"] == "2024-01"
            assert data["monthly_revenue"] == 1230.00
            assert data["yearly_revenue_to_date"] == 1230.00
            assert data["health_insurance_base"] == 4161.00
            assert data["health_insurance_amount"] == 374.49
            assert data["social_insurance_base"] == 4300.00
            assert data["pension_insurance"] == 839.36
            assert data["disability_insurance"] == 344.00
            assert data["sickness_insurance"] == 105.35
            assert data["accident_insurance"] == 71.81
            assert data["total_social_insurance"] == 1360.52
            assert data["total_zus_payment"] == 1735.01
            assert data["current_threshold_level"] == 1
            assert data["threshold_crossed_this_month"] == False
            assert data["calculated_at"] == "2024-01-31"
    
    def test_get_tax_summary_success(self, client):
        """Test successful tax summary endpoint."""
        mock_summary = {
            "period": "2024-01",
            "vat": {
                "sales_net": 1000.00,
                "sales_vat": 230.00,
                "purchase_net": 300.00,
                "purchase_vat": 69.00,
                "vat_to_pay": 161.00,
                "vat_to_refund": 0.00
            },
            "pit": {
                "revenue": 1230.00,
                "flat_rate": 0.12,
                "advance_payment": 147.60,
                "deductible_costs": 0.00
            },
            "zus": {
                "monthly_revenue": 1230.00,
                "yearly_revenue": 1230.00,
                "health_insurance": 374.49,
                "social_insurance": 1360.52,
                "total_payment": 1735.01,
                "threshold_level": 1,
                "threshold_crossed": False
            },
            "totals": {
                "total_taxes": 2043.61,
                "vat_component": 161.00,
                "pit_component": 147.60,
                "zus_component": 1735.01
            }
        }
        
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.get_tax_summary.return_value = mock_summary
            
            response = client.post(
                "/api/tax/summary",
                json={
                    "user_id": "test-user-id",
                    "year": 2024,
                    "month": 1
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["period"] == "2024-01"
            assert "vat" in data
            assert "pit" in data
            assert "zus" in data
            assert "totals" in data
            assert data["totals"]["total_taxes"] == 2043.61
    
    def test_get_tax_history_success(self, client):
        """Test successful tax history endpoint."""
        mock_history = {
            "calculations": [
                {
                    "id": "calc-1",
                    "type": "vat",
                    "period": "2024-01",
                    "year": 2024,
                    "month": 1,
                    "vat_to_pay": 161.00,
                    "calculated_at": "2024-01-31T00:00:00",
                    "is_final": True
                },
                {
                    "id": "calc-2",
                    "type": "pit",
                    "period": "2024-01",
                    "year": 2024,
                    "month": 1,
                    "pit_advance": 147.60,
                    "calculated_at": "2024-01-31T00:00:00",
                    "is_final": True
                }
            ],
            "total_count": 2
        }
        
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.get_tax_history.return_value = mock_history
            
            response = client.get(
                "/api/tax/history/test-user-id",
                params={
                    "year_from": 2024,
                    "month_from": 1,
                    "year_to": 2024,
                    "month_to": 12
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["total_count"] == 2
            assert data["period_from"] == "2024-01"
            assert data["period_to"] == "2024-12"
            assert len(data["calculations"]) == 2
            assert data["calculations"][0]["type"] == "vat"
            assert data["calculations"][1]["type"] == "pit"
    
    def test_get_tax_history_with_filter(self, client):
        """Test tax history with tax type filter."""
        mock_history = {
            "calculations": [
                {
                    "id": "calc-1",
                    "type": "vat",
                    "period": "2024-01",
                    "year": 2024,
                    "month": 1,
                    "vat_to_pay": 161.00,
                    "calculated_at": "2024-01-31T00:00:00",
                    "is_final": True
                }
            ],
            "total_count": 1
        }
        
        with patch("infirma_ksef.api.tax_calculations.TaxCalculationService") as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            mock_service.get_tax_history.return_value = mock_history
            
            response = client.get(
                "/api/tax/history/test-user-id",
                params={
                    "year_from": 2024,
                    "month_from": 1,
                    "year_to": 2024,
                    "month_to": 12,
                    "tax_type": "vat"
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["total_count"] == 1
            assert data["calculations"][0]["type"] == "vat"
    
    def test_get_tax_rates_success(self, client):
        """Test tax rates endpoint."""
        response = client.get("/api/tax/rates")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "vat_rates" in data
        assert "zus_thresholds" in data
        assert "social_insurance_rates" in data
        assert "year" in data
        assert "last_updated" in data
        
        # Verify VAT rates structure
        assert "standard" in data["vat_rates"]
        assert "reduced" in data["vat_rates"]
        assert "super_reduced" in data["vat_rates"]
        
        # Verify ZUS thresholds structure
        assert "threshold_1" in data["zus_thresholds"]
        assert "threshold_2" in data["zus_thresholds"]
        assert "base_amount_1" in data["zus_thresholds"]
        assert "base_amount_2" in data["zus_thresholds"]
        assert "base_amount_3" in data["zus_thresholds"]
        assert "rate" in data["zus_thresholds"]
        
        # Verify social insurance rates
        assert "pension" in data["social_insurance_rates"]
        assert "disability" in data["social_insurance_rates"]
        assert "sickness" in data["social_insurance_rates"]
        assert "accident" in data["social_insurance_rates"]
