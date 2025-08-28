"""
Integration tests for Invoice API endpoints.
"""

import pytest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from infirma_ksef.main import app
from infirma_ksef.models.ksef_session import KSeFSession, SessionStatus
from infirma_ksef.models.invoice import Invoice, InvoiceType, InvoiceStatus


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_db_session():
    """Mock database session."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def sample_ksef_session():
    """Sample KSeF session for testing."""
    session = KSeFSession(
        user_id="test-user",
        authentication_method="token",
        status=SessionStatus.ACTIVE,
        access_token="test-access-token",
        refresh_token="test-refresh-token",
        access_token_expires_at=datetime.utcnow().replace(hour=23, minute=59),
        refresh_token_expires_at=datetime.utcnow().replace(day=31)
    )
    session.id = "test-session-id"
    return session


@pytest.fixture
def sample_invoice():
    """Sample invoice for testing."""
    return Invoice(
        id="test-invoice-id",
        ksef_number="1234567890123456789012345678901234567890",
        invoice_number="FV/2024/001",
        invoice_type=InvoiceType.PURCHASE,
        status=InvoiceStatus.ACCEPTED,
        issue_date=date(2024, 1, 15),
        seller_name="Test Seller Sp. z o.o.",
        seller_nip="1234567890",
        buyer_name="Test Buyer Sp. z o.o.",
        buyer_nip="0987654321",
        net_amount=Decimal("100.00"),
        vat_amount=Decimal("23.00"),
        gross_amount=Decimal("123.00"),
        currency="PLN",
        xml_content="<Invoice>Test XML</Invoice>",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )


class TestInvoiceQueryAPI:
    """Test cases for invoice query API endpoints."""
    
    @patch('infirma_ksef.core.database.get_db_session')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.query_invoices')
    def test_query_invoices_success(self, mock_query, mock_get_db, client, mock_db_session, sample_ksef_session):
        """Test successful invoice querying via API."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock session lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = sample_ksef_session
        mock_db_session.execute.return_value = mock_result
        
        # Mock invoice query response
        mock_query.return_value = {
            "invoices": [
                {
                    "ksefNumber": "1234567890123456789012345678901234567890",
                    "invoiceNumber": "FV/2024/001",
                    "seller": {"identifier": "1234567890", "name": "Test Seller"},
                    "buyer": {"identifier": "0987654321", "name": "Test Buyer"},
                    "amount": {"brutto": 123.00, "netto": 100.00, "vat": 23.00}
                }
            ],
            "totalCount": 1
        }
        
        # Make API request
        response = client.post("/api/invoices/query", json={
            "session_id": "test-session-id",
            "subject_type": "Subject1",
            "date_from": "2024-01-01",
            "date_to": "2024-01-31"
        })
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert len(data["invoices"]) == 1
        assert data["total_count"] == 1
        assert data["has_more"] is False
    
    @patch('infirma_ksef.core.database.get_db_session')
    def test_query_invoices_session_not_found(self, mock_get_db, client, mock_db_session):
        """Test invoice querying with non-existent session."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock session lookup - return None
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        # Make API request
        response = client.post("/api/invoices/query", json={
            "session_id": "non-existent-session",
            "subject_type": "Subject1",
            "date_from": "2024-01-01",
            "date_to": "2024-01-31"
        })
        
        # Verify response
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_query_invoices_invalid_request(self, client):
        """Test invoice querying with invalid request data."""
        # Make API request with missing required fields
        response = client.post("/api/invoices/query", json={
            "session_id": "test-session-id"
            # Missing required fields
        })
        
        # Verify response
        assert response.status_code == 422  # Validation error


class TestInvoiceRetrievalAPI:
    """Test cases for invoice retrieval API endpoints."""
    
    @patch('infirma_ksef.core.database.get_db_session')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.get_invoice_by_ksef_number')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.parse_invoice_xml')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.store_invoice')
    def test_retrieve_invoice_success(self, mock_store, mock_parse, mock_get_invoice, mock_get_db, 
                                    client, mock_db_session, sample_ksef_session, sample_invoice):
        """Test successful invoice retrieval via API."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock session lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = sample_ksef_session
        mock_db_session.execute.return_value = mock_result
        
        # Mock invoice retrieval
        xml_content = "<Invoice>Test XML</Invoice>"
        mock_get_invoice.return_value = xml_content
        mock_parse.return_value = {"invoice_number": "FV/2024/001"}
        mock_store.return_value = sample_invoice
        
        # Make API request
        response = client.post("/api/invoices/retrieve", json={
            "session_id": "test-session-id",
            "ksef_number": "1234567890123456789012345678901234567890",
            "store_locally": True,
            "invoice_type": "purchase"
        })
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["ksef_number"] == "1234567890123456789012345678901234567890"
        assert data["xml_content"] == xml_content
        assert data["stored_locally"] is True
        assert data["local_invoice_id"] == sample_invoice.id
    
    @patch('infirma_ksef.core.database.get_db_session')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.get_invoice_by_ksef_number')
    def test_retrieve_invoice_no_storage(self, mock_get_invoice, mock_get_db, 
                                       client, mock_db_session, sample_ksef_session):
        """Test invoice retrieval without local storage."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock session lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = sample_ksef_session
        mock_db_session.execute.return_value = mock_result
        
        # Mock invoice retrieval
        xml_content = "<Invoice>Test XML</Invoice>"
        mock_get_invoice.return_value = xml_content
        
        # Make API request
        response = client.post("/api/invoices/retrieve", json={
            "session_id": "test-session-id",
            "ksef_number": "1234567890123456789012345678901234567890",
            "store_locally": False
        })
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["stored_locally"] is False
        assert data["local_invoice_id"] is None


class TestLocalInvoiceAPI:
    """Test cases for local invoice management API endpoints."""
    
    @patch('infirma_ksef.core.database.get_db_session')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.get_local_invoices')
    def test_get_local_invoices_success(self, mock_get_invoices, mock_get_db, 
                                      client, mock_db_session, sample_invoice):
        """Test successful retrieval of local invoices."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        mock_get_invoices.return_value = [sample_invoice]
        
        # Make API request
        response = client.get("/api/invoices/local")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == sample_invoice.id
        assert data[0]["ksef_number"] == sample_invoice.ksef_number
        assert data[0]["invoice_number"] == sample_invoice.invoice_number
    
    @patch('infirma_ksef.core.database.get_db_session')
    @patch('infirma_ksef.services.invoice_service.InvoiceService.get_local_invoices')
    def test_get_local_invoices_with_filters(self, mock_get_invoices, mock_get_db, 
                                           client, mock_db_session):
        """Test retrieval of local invoices with filters."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        mock_get_invoices.return_value = []
        
        # Make API request with filters
        response = client.get("/api/invoices/local", params={
            "invoice_type": "sales",
            "status": "accepted",
            "date_from": "2024-01-01",
            "date_to": "2024-01-31",
            "limit": 50,
            "offset": 10
        })
        
        # Verify response
        assert response.status_code == 200
        assert response.json() == []
    
    @patch('infirma_ksef.core.database.get_db_session')
    def test_get_local_invoice_by_id_success(self, mock_get_db, client, mock_db_session, sample_invoice):
        """Test successful retrieval of specific local invoice."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock invoice lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = sample_invoice
        mock_db_session.execute.return_value = mock_result
        
        # Make API request
        response = client.get(f"/api/invoices/local/{sample_invoice.id}")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sample_invoice.id
        assert data["ksef_number"] == sample_invoice.ksef_number
    
    @patch('infirma_ksef.core.database.get_db_session')
    def test_get_local_invoice_by_id_not_found(self, mock_get_db, client, mock_db_session):
        """Test retrieval of non-existent local invoice."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock invoice lookup - return None
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute.return_value = mock_result
        
        # Make API request
        response = client.get("/api/invoices/local/non-existent-id")
        
        # Verify response
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    @patch('infirma_ksef.core.database.get_db_session')
    def test_get_local_invoice_xml_success(self, mock_get_db, client, mock_db_session, sample_invoice):
        """Test successful retrieval of invoice XML content."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Mock invoice lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = sample_invoice
        mock_db_session.execute.return_value = mock_result
        
        # Make API request
        response = client.get(f"/api/invoices/local/{sample_invoice.id}/xml")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["invoice_id"] == sample_invoice.id
        assert data["ksef_number"] == sample_invoice.ksef_number
        assert data["xml_content"] == sample_invoice.xml_content
    
    @patch('infirma_ksef.core.database.get_db_session')
    def test_get_local_invoice_xml_no_content(self, mock_get_db, client, mock_db_session):
        """Test retrieval of invoice XML when no content is available."""
        # Setup mocks
        mock_get_db.return_value = mock_db_session
        
        # Create invoice without XML content
        invoice_no_xml = Invoice(
            id="test-invoice-id",
            ksef_number="123",
            invoice_number="FV/001",
            invoice_type=InvoiceType.PURCHASE,
            status=InvoiceStatus.ACCEPTED,
            issue_date=date.today(),
            seller_name="Seller",
            seller_nip="1234567890",
            buyer_name="Buyer",
            net_amount=Decimal("100.00"),
            vat_amount=Decimal("23.00"),
            gross_amount=Decimal("123.00"),
            xml_content=None  # No XML content
        )
        
        # Mock invoice lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = invoice_no_xml
        mock_db_session.execute.return_value = mock_result
        
        # Make API request
        response = client.get(f"/api/invoices/local/{invoice_no_xml.id}/xml")
        
        # Verify response
        assert response.status_code == 404
        assert "XML content not available" in response.json()["detail"]
