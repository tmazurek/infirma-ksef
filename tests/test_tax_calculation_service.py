"""
Tests for tax calculation service.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from infirma_ksef.services.tax_calculation_service import TaxCalculationService
from infirma_ksef.models.user import User
from infirma_ksef.models.invoice import Invoice, InvoiceType, InvoiceStatus
from infirma_ksef.models.tax_calculation import TaxCalculation, ZusCalculation, TaxType


class TestTaxCalculationService:
    """Test cases for TaxCalculationService."""
    
    @pytest.fixture
    def tax_service(self):
        """Create tax calculation service instance."""
        return TaxCalculationService()
    
    @pytest.fixture
    def sample_user(self):
        """Create sample user for testing."""
        user = User(
            email="test@example.com",
            company_name="Test Company",
            nip="1234567890",
            flat_rate_percentage=Decimal("0.12"),
            is_vat_payer=True,
            pays_social_insurance=False
        )
        user.id = "test-user-id"
        return user
    
    @pytest.fixture
    def sample_sales_invoices(self):
        """Create sample sales invoices."""
        invoices = []

        # Create first invoice
        inv1 = Invoice(
            user_id="test-user-id",
            ksef_number="123456789012345678901234567890123456789",
            invoice_number="FV/001/2024",
            invoice_type=InvoiceType.SALES,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 15),
            seller_name="Test Company",
            seller_nip="1234567890",
            buyer_name="Customer 1",
            net_amount=Decimal("1000.00"),
            vat_amount=Decimal("230.00"),
            gross_amount=Decimal("1230.00")
        )
        inv1.id = "inv-1"
        invoices.append(inv1)

        # Create second invoice
        inv2 = Invoice(
            user_id="test-user-id",
            ksef_number="123456789012345678901234567890123456790",
            invoice_number="FV/002/2024",
            invoice_type=InvoiceType.SALES,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 20),
            seller_name="Test Company",
            seller_nip="1234567890",
            buyer_name="Customer 2",
            net_amount=Decimal("500.00"),
            vat_amount=Decimal("115.00"),
            gross_amount=Decimal("615.00")
        )
        inv2.id = "inv-2"
        invoices.append(inv2)

        return invoices
    
    @pytest.fixture
    def sample_purchase_invoices(self):
        """Create sample purchase invoices."""
        inv = Invoice(
            user_id="test-user-id",
            ksef_number="123456789012345678901234567890123456791",
            invoice_number="FZ/001/2024",
            invoice_type=InvoiceType.PURCHASE,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 10),
            seller_name="Supplier 1",
            seller_nip="0987654321",
            buyer_name="Test Company",
            net_amount=Decimal("300.00"),
            vat_amount=Decimal("69.00"),
            gross_amount=Decimal("369.00")
        )
        inv.id = "inv-3"
        return [inv]
    
    @pytest.mark.asyncio
    async def test_calculate_monthly_vat_success(
        self, tax_service, sample_user, sample_sales_invoices, sample_purchase_invoices
    ):
        """Test successful VAT calculation."""
        mock_db = AsyncMock()
        
        # Mock user retrieval
        with patch.object(tax_service, '_get_user', return_value=sample_user):
            # Mock invoice retrieval
            with patch.object(tax_service, '_get_invoices_for_period') as mock_get_invoices:
                mock_get_invoices.side_effect = [sample_sales_invoices, sample_purchase_invoices]
                
                # Mock tax calculation retrieval/creation
                with patch.object(tax_service, '_get_or_create_tax_calculation') as mock_get_calc:
                    mock_calc = TaxCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        tax_type=TaxType.VAT
                    )
                    mock_get_calc.return_value = mock_calc
                    
                    # Execute calculation
                    result = await tax_service.calculate_monthly_vat(
                        mock_db, "test-user-id", 2024, 1
                    )
                    
                    # Verify calculations
                    assert result.sales_net_amount == Decimal("1500.00")  # 1000 + 500
                    assert result.sales_vat_amount == Decimal("345.00")   # 230 + 115
                    assert result.purchase_net_amount == Decimal("300.00")
                    assert result.purchase_vat_amount == Decimal("69.00")
                    assert result.vat_to_pay == Decimal("276.00")  # 345 - 69
                    assert result.vat_to_refund == Decimal("0.00")
                    assert result.calculated_at == date.today()
    
    @pytest.mark.asyncio
    async def test_calculate_monthly_vat_refund_scenario(
        self, tax_service, sample_user
    ):
        """Test VAT calculation with refund scenario."""
        mock_db = AsyncMock()
        
        # Create scenario where purchase VAT > sales VAT
        # Create sales invoice
        sales_inv = Invoice(
            user_id="test-user-id",
            invoice_number="FV/001/2024",
            invoice_type=InvoiceType.SALES,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 15),
            seller_name="Test Company",
            seller_nip="1234567890",
            buyer_name="Customer",
            net_amount=Decimal("100.00"),
            vat_amount=Decimal("23.00"),
            gross_amount=Decimal("123.00")
        )
        sales_inv.id = "inv-1"
        sales_invoices = [sales_inv]

        # Create purchase invoice
        purchase_inv = Invoice(
            user_id="test-user-id",
            invoice_number="FZ/001/2024",
            invoice_type=InvoiceType.PURCHASE,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 10),
            seller_name="Supplier",
            seller_nip="0987654321",
            buyer_name="Test Company",
            net_amount=Decimal("1000.00"),
            vat_amount=Decimal("230.00"),
            gross_amount=Decimal("1230.00")
        )
        purchase_inv.id = "inv-2"
        purchase_invoices = [purchase_inv]
        
        with patch.object(tax_service, '_get_user', return_value=sample_user):
            with patch.object(tax_service, '_get_invoices_for_period') as mock_get_invoices:
                mock_get_invoices.side_effect = [sales_invoices, purchase_invoices]
                
                with patch.object(tax_service, '_get_or_create_tax_calculation') as mock_get_calc:
                    mock_calc = TaxCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        tax_type=TaxType.VAT
                    )
                    mock_get_calc.return_value = mock_calc
                    
                    result = await tax_service.calculate_monthly_vat(
                        mock_db, "test-user-id", 2024, 1
                    )
                    
                    # Verify refund scenario
                    assert result.vat_to_pay == Decimal("0.00")
                    assert result.vat_to_refund == Decimal("207.00")  # 230 - 23
    
    @pytest.mark.asyncio
    async def test_calculate_monthly_pit_success(
        self, tax_service, sample_user, sample_sales_invoices
    ):
        """Test successful PIT calculation."""
        mock_db = AsyncMock()
        
        with patch.object(tax_service, '_get_user', return_value=sample_user):
            with patch.object(tax_service, '_get_invoices_for_period', return_value=sample_sales_invoices):
                with patch.object(tax_service, '_get_or_create_tax_calculation') as mock_get_calc:
                    mock_calc = TaxCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        tax_type=TaxType.PIT
                    )
                    mock_get_calc.return_value = mock_calc
                    
                    result = await tax_service.calculate_monthly_pit(
                        mock_db, "test-user-id", 2024, 1
                    )
                    
                    # Verify PIT calculation
                    total_revenue = Decimal("1845.00")  # 1230 + 615
                    expected_pit = total_revenue * Decimal("0.12")  # 12% flat rate
                    
                    assert result.revenue_amount == total_revenue
                    assert result.flat_rate_percentage == Decimal("0.12")
                    assert result.pit_advance_payment == expected_pit
                    assert result.calculated_at == date.today()
    
    @pytest.mark.asyncio
    async def test_calculate_monthly_zus_threshold_1(
        self, tax_service, sample_user, sample_sales_invoices
    ):
        """Test ZUS calculation below first threshold."""
        mock_db = AsyncMock()
        
        with patch.object(tax_service, '_get_user', return_value=sample_user):
            with patch.object(tax_service, '_get_invoices_for_period', return_value=sample_sales_invoices):
                with patch.object(tax_service, '_get_yearly_revenue_to_date', return_value=Decimal("30000.00")):
                    with patch.object(tax_service, '_check_threshold_crossed', return_value=False):
                        with patch.object(tax_service, '_get_or_create_zus_calculation') as mock_get_calc:
                            mock_calc = ZusCalculation(
                                user_id="test-user-id",
                                calculation_year=2024,
                                calculation_month=1
                            )
                            mock_get_calc.return_value = mock_calc
                            
                            result = await tax_service.calculate_monthly_zus(
                                mock_db, "test-user-id", 2024, 1
                            )
                            
                            # Verify ZUS calculation for threshold 1
                            assert result.current_threshold_level == 1
                            assert result.yearly_revenue_to_date == Decimal("30000.00")
                            assert result.threshold_crossed_this_month == False
                            assert result.total_social_insurance == Decimal("0.00")  # User doesn't pay social
                            assert result.calculated_at == date.today()
    
    @pytest.mark.asyncio
    async def test_calculate_monthly_zus_with_social_insurance(self, tax_service):
        """Test ZUS calculation with social insurance."""
        # Create user who pays social insurance
        user_with_social = User(
            email="test@example.com",
            company_name="Test Company",
            nip="1234567890",
            flat_rate_percentage=Decimal("0.12"),
            is_vat_payer=True,
            pays_social_insurance=True
        )
        user_with_social.id = "test-user-id"
        
        mock_db = AsyncMock()
        sales_inv = Invoice(
            user_id="test-user-id",
            invoice_number="FV/001/2024",
            invoice_type=InvoiceType.SALES,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date(2024, 1, 15),
            seller_name="Test Company",
            seller_nip="1234567890",
            buyer_name="Customer",
            net_amount=Decimal("4065.04"),  # Calculated from gross
            vat_amount=Decimal("934.96"),   # 23% VAT
            gross_amount=Decimal("5000.00")
        )
        sales_inv.id = "inv-1"
        sales_invoices = [sales_inv]
        
        with patch.object(tax_service, '_get_user', return_value=user_with_social):
            with patch.object(tax_service, '_get_invoices_for_period', return_value=sales_invoices):
                with patch.object(tax_service, '_get_yearly_revenue_to_date', return_value=Decimal("5000.00")):
                    with patch.object(tax_service, '_check_threshold_crossed', return_value=False):
                        with patch.object(tax_service, '_get_or_create_zus_calculation') as mock_get_calc:
                            mock_calc = ZusCalculation(
                                user_id="test-user-id",
                                calculation_year=2024,
                                calculation_month=1
                            )
                            mock_get_calc.return_value = mock_calc
                            
                            result = await tax_service.calculate_monthly_zus(
                                mock_db, "test-user-id", 2024, 1
                            )
                            
                            # Verify social insurance is calculated
                            assert result.total_social_insurance > Decimal("0.00")
                            assert result.pension_insurance > Decimal("0.00")
                            assert result.disability_insurance > Decimal("0.00")
    
    @pytest.mark.asyncio
    async def test_get_tax_summary_success(self, tax_service):
        """Test comprehensive tax summary."""
        mock_db = AsyncMock()
        
        # Mock all calculation methods
        with patch.object(tax_service, 'calculate_monthly_vat') as mock_vat:
            with patch.object(tax_service, 'calculate_monthly_pit') as mock_pit:
                with patch.object(tax_service, 'calculate_monthly_zus') as mock_zus:
                    # Setup mock returns
                    mock_vat_calc = TaxCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        tax_type=TaxType.VAT,
                        sales_net_amount=Decimal("1000.00"),
                        sales_vat_amount=Decimal("230.00"),
                        purchase_net_amount=Decimal("300.00"),
                        purchase_vat_amount=Decimal("69.00"),
                        vat_to_pay=Decimal("161.00"),
                        vat_to_refund=Decimal("0.00")
                    )
                    
                    mock_pit_calc = TaxCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        tax_type=TaxType.PIT,
                        revenue_amount=Decimal("1230.00"),
                        flat_rate_percentage=Decimal("0.12"),
                        pit_advance_payment=Decimal("147.60")
                    )
                    
                    mock_zus_calc = ZusCalculation(
                        user_id="test-user-id",
                        calculation_year=2024,
                        calculation_month=1,
                        monthly_revenue=Decimal("1230.00"),
                        yearly_revenue_to_date=Decimal("1230.00"),
                        health_insurance_amount=Decimal("374.49"),
                        total_social_insurance=Decimal("0.00"),
                        total_zus_payment=Decimal("374.49"),
                        current_threshold_level=1,
                        threshold_crossed_this_month=False
                    )
                    
                    mock_vat.return_value = mock_vat_calc
                    mock_pit.return_value = mock_pit_calc
                    mock_zus.return_value = mock_zus_calc
                    
                    result = await tax_service.get_tax_summary(
                        mock_db, "test-user-id", 2024, 1
                    )
                    
                    # Verify summary structure
                    assert result["period"] == "2024-01"
                    assert "vat" in result
                    assert "pit" in result
                    assert "zus" in result
                    assert "totals" in result
                    
                    # Verify VAT data
                    assert result["vat"]["vat_to_pay"] == 161.00
                    
                    # Verify PIT data
                    assert result["pit"]["advance_payment"] == 147.60
                    
                    # Verify ZUS data
                    assert result["zus"]["total_payment"] == 374.49
                    assert result["zus"]["threshold_level"] == 1
                    
                    # Verify totals
                    expected_total = 161.00 + 147.60 + 374.49
                    assert result["totals"]["total_taxes"] == expected_total
    
    def test_calculate_health_insurance_threshold_levels(self, tax_service):
        """Test health insurance calculation for different threshold levels."""
        # Test threshold 1 (below 60,000)
        level, base, amount = tax_service._calculate_health_insurance(
            Decimal("30000.00"), Decimal("2500.00")
        )
        assert level == 1
        assert base == Decimal("4161.00")  # base_amount_1
        assert amount == base * Decimal("0.09")
        
        # Test threshold 2 (between 60,000 and 300,000)
        level, base, amount = tax_service._calculate_health_insurance(
            Decimal("150000.00"), Decimal("12500.00")
        )
        assert level == 2
        assert base == Decimal("12483.00")  # base_amount_2
        
        # Test threshold 3 (above 300,000)
        level, base, amount = tax_service._calculate_health_insurance(
            Decimal("400000.00"), Decimal("35000.00")
        )
        assert level == 3
        assert base == Decimal("20805.00")  # base_amount_3
    
    def test_calculate_social_insurance(self, tax_service):
        """Test social insurance calculation."""
        base, pension, disability, sickness, accident, total = (
            tax_service._calculate_social_insurance(Decimal("5000.00"))
        )
        
        # Verify base amount (should be at least minimum wage)
        assert base >= Decimal("4300.00")
        
        # Verify individual contributions
        assert pension == base * Decimal("0.1952")
        assert disability == base * Decimal("0.08")
        assert sickness == base * Decimal("0.0245")
        assert accident == base * Decimal("0.0167")
        
        # Verify total
        assert total == pension + disability + sickness + accident
