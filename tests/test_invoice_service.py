"""
Tests for the Invoice Service.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from infirma_ksef.services.invoice_service import InvoiceService, KSeFInvoiceError
from infirma_ksef.models.ksef_session import KSeFSession, SessionStatus
from infirma_ksef.models.invoice import Invoice, InvoiceType, InvoiceStatus


@pytest.fixture
def invoice_service():
    """Create an InvoiceService instance for testing."""
    return InvoiceService()


@pytest.fixture
def mock_session():
    """Create a mock KSeF session."""
    session = KSeFSession(
        user_id="test-user",
        authentication_method="token",
        status=SessionStatus.ACTIVE,
        access_token="test-access-token",
        refresh_token="test-refresh-token",
        access_token_expires_at=datetime.utcnow().replace(hour=23, minute=59),
        refresh_token_expires_at=datetime.utcnow().replace(day=31)
    )
    session.id = "test-session-id"  # Set ID after creation
    return session


@pytest.fixture
def sample_invoice_query_response():
    """Sample response from KSeF invoice query API."""
    return {
        "invoices": [
            {
                "ksefNumber": "1234567890123456789012345678901234567890",
                "invoiceNumber": "FV/2024/001",
                "seller": {
                    "identifier": "1234567890",
                    "name": "Test Seller Sp. z o.o."
                },
                "buyer": {
                    "identifier": "0987654321",
                    "name": "Test Buyer Sp. z o.o."
                },
                "amount": {
                    "brutto": 123.00,
                    "netto": 100.00,
                    "vat": 23.00
                },
                "issueDate": "2024-01-15",
                "invoicingDate": "2024-01-15"
            }
        ],
        "totalCount": 1,
        "pageOffset": 0,
        "pageSize": 10
    }


@pytest.fixture
def sample_invoice_xml():
    """Sample invoice XML content."""
    return """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="http://ksef.mf.gov.pl/schema/gtw/svc/online/types/common/2021/10/01/0001">
    <InvoiceNumber>FV/2024/001</InvoiceNumber>
    <IssueDate>2024-01-15</IssueDate>
    <Seller>
        <Name>Test Seller Sp. z o.o.</Name>
        <TaxNumber>1234567890</TaxNumber>
    </Seller>
    <Buyer>
        <Name>Test Buyer Sp. z o.o.</Name>
        <TaxNumber>0987654321</TaxNumber>
    </Buyer>
    <TotalAmount>123.00</TotalAmount>
</Invoice>"""


class TestInvoiceService:
    """Test cases for InvoiceService."""
    
    @pytest.mark.asyncio
    async def test_query_invoices_success(self, invoice_service, mock_session, sample_invoice_query_response):
        """Test successful invoice querying."""
        with patch('httpx.AsyncClient') as mock_client:
            # Setup mock response
            mock_response = AsyncMock()
            mock_response.json.return_value = sample_invoice_query_response
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.post.return_value = mock_response

            # Call the service
            result = await invoice_service.query_invoices(
                session=mock_session,
                subject_type="Subject1",
                date_from=date(2024, 1, 1),
                date_to=date(2024, 1, 31)
            )

            # Verify the result
            assert result == sample_invoice_query_response
            assert len(result["invoices"]) == 1
            assert result["totalCount"] == 1
    
    @pytest.mark.asyncio
    async def test_query_invoices_inactive_session(self, invoice_service):
        """Test querying invoices with inactive session."""
        inactive_session = KSeFSession(
            user_id="test-user",
            authentication_method="token",
            status=SessionStatus.AUTHENTICATING,  # Not active
            access_token="test-access-token"
        )
        inactive_session.id = "test-session-id"
        
        with pytest.raises(KSeFInvoiceError, match="Session must be active"):
            await invoice_service.query_invoices(
                session=inactive_session,
                subject_type="Subject1",
                date_from=date(2024, 1, 1),
                date_to=date(2024, 1, 31)
            )
    
    @pytest.mark.asyncio
    async def test_query_invoices_no_access_token(self, invoice_service):
        """Test querying invoices without access token."""
        session_no_token = KSeFSession(
            user_id="test-user",
            authentication_method="token",
            status=SessionStatus.ACTIVE,
            access_token=None  # No token
        )
        session_no_token.id = "test-session-id"
        
        with pytest.raises(KSeFInvoiceError, match="Session must have valid access token"):
            await invoice_service.query_invoices(
                session=session_no_token,
                subject_type="Subject1",
                date_from=date(2024, 1, 1),
                date_to=date(2024, 1, 31)
            )
    
    @pytest.mark.asyncio
    async def test_get_invoice_by_ksef_number_success(self, invoice_service, mock_session, sample_invoice_xml):
        """Test successful invoice retrieval by KSeF number."""
        with patch('httpx.AsyncClient') as mock_client:
            # Setup mock response
            mock_response = AsyncMock()
            mock_response.text = sample_invoice_xml
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.get.return_value = mock_response

            # Call the service
            result = await invoice_service.get_invoice_by_ksef_number(
                session=mock_session,
                ksef_number="1234567890123456789012345678901234567890"
            )

            # Verify the result
            assert result == sample_invoice_xml
            assert "FV/2024/001" in result
    
    @pytest.mark.asyncio
    async def test_download_invoice_with_metadata_success(self, invoice_service, mock_session, sample_invoice_xml):
        """Test successful invoice download with metadata verification."""
        with patch('httpx.AsyncClient') as mock_client:
            # Setup mock response
            mock_response = AsyncMock()
            mock_response.text = sample_invoice_xml
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.post.return_value = mock_response

            # Call the service
            metadata = {
                "number": "FV/2024/001",
                "totalAmountDue": 123.00,
                "buyer": {"identifier": "0987654321"}
            }

            result = await invoice_service.download_invoice_with_metadata(
                session=mock_session,
                ksef_number="1234567890123456789012345678901234567890",
                invoice_metadata=metadata
            )

            # Verify the result
            assert result == sample_invoice_xml
    
    def test_parse_invoice_xml_success(self, invoice_service, sample_invoice_xml):
        """Test successful XML parsing."""
        result = invoice_service.parse_invoice_xml(sample_invoice_xml)
        
        assert "xml_content" in result
        assert "parsed_at" in result
        assert "parser_version" in result
        assert result["xml_content"] == sample_invoice_xml
    
    def test_parse_invoice_xml_invalid(self, invoice_service):
        """Test XML parsing with invalid XML."""
        invalid_xml = "This is not valid XML"
        
        with pytest.raises(KSeFInvoiceError, match="Failed to parse invoice XML"):
            invoice_service.parse_invoice_xml(invalid_xml)
    
    @pytest.mark.asyncio
    async def test_store_invoice_success(self, invoice_service, sample_invoice_xml):
        """Test successful invoice storage."""
        # Mock database session
        mock_db = AsyncMock()
        
        invoice_data = {
            "invoice_number": "FV/2024/001",
            "seller_name": "Test Seller Sp. z o.o.",
            "seller_nip": "1234567890",
            "buyer_name": "Test Buyer Sp. z o.o."
        }
        
        # Call the service
        result = await invoice_service.store_invoice(
            db=mock_db,
            invoice_data=invoice_data,
            ksef_number="1234567890123456789012345678901234567890",
            xml_content=sample_invoice_xml,
            invoice_type=InvoiceType.PURCHASE
        )
        
        # Verify database operations were called
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()
        
        # Verify the invoice object
        assert isinstance(result, Invoice)
        assert result.ksef_number == "1234567890123456789012345678901234567890"
        assert result.invoice_type == InvoiceType.PURCHASE
        assert result.status == InvoiceStatus.ACCEPTED
        assert result.xml_content == sample_invoice_xml
    
    @pytest.mark.asyncio
    async def test_get_local_invoices_no_filters(self, invoice_service):
        """Test getting local invoices without filters."""
        # Mock database session and result
        mock_db = AsyncMock()
        mock_result = AsyncMock()
        mock_invoices = [
            Invoice(
                id="invoice-1",
                ksef_number="123",
                invoice_number="FV/001",
                invoice_type=InvoiceType.PURCHASE,
                status=InvoiceStatus.ACCEPTED,
                issue_date=date(2024, 1, 15),
                seller_name="Seller",
                seller_nip="1234567890",
                buyer_name="Buyer",
                net_amount=Decimal("100.00"),
                vat_amount=Decimal("23.00"),
                gross_amount=Decimal("123.00")
            )
        ]
        
        mock_scalars = AsyncMock()
        mock_scalars.all.return_value = mock_invoices
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute.return_value = mock_result
        
        # Call the service
        result = await invoice_service.get_local_invoices(db=mock_db)
        
        # Verify the result
        assert len(result) == 1
        assert result[0].id == "invoice-1"
        assert result[0].ksef_number == "123"
    
    @pytest.mark.asyncio
    async def test_get_local_invoices_with_filters(self, invoice_service):
        """Test getting local invoices with filters."""
        # Mock database session
        mock_db = AsyncMock()
        mock_result = AsyncMock()
        mock_scalars = AsyncMock()
        mock_scalars.all.return_value = []
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute.return_value = mock_result
        
        # Call the service with filters
        result = await invoice_service.get_local_invoices(
            db=mock_db,
            invoice_type=InvoiceType.SALES,
            status=InvoiceStatus.ACCEPTED,
            date_from=date(2024, 1, 1),
            date_to=date(2024, 1, 31),
            limit=50,
            offset=10
        )
        
        # Verify database was called
        mock_db.execute.assert_called_once()
        assert result == []
