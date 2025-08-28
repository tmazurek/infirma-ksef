"""
Tests for the invoice submission service.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone

from infirma_ksef.services.invoice_submission_service import InvoiceSubmissionService
from infirma_ksef.models import (
    InteractiveSession,
    InteractiveSessionStatus,
    InvoiceSubmission,
    InvoiceSubmissionStatus,
    KSeFSession,
    SessionStatus,
    AuthenticationMethod
)
from infirma_ksef.core.exceptions import InvoiceError, KSeFAPIError


class TestInvoiceSubmissionService:
    """Test cases for InvoiceSubmissionService."""
    
    @pytest.fixture
    def invoice_submission_service(self):
        """Create invoice submission service instance."""
        return InvoiceSubmissionService()
    
    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = AsyncMock()
        db.execute = AsyncMock()
        db.add = MagicMock()
        db.flush = AsyncMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        return db
    
    @pytest.fixture
    def sample_interactive_session(self):
        """Create sample interactive session."""
        session = InteractiveSession(
            user_id="test-user-id",
            ksef_session_id="test-ksef-session-id",
            reference_number="20250801-SO-123456789-ABCDEF-01",
            form_code_system="FA (2)",
            form_code_schema_version="1-0E",
            form_code_value="FA",
            symmetric_key="dGVzdC1zeW1tZXRyaWMta2V5",
            encrypted_symmetric_key="ZW5jcnlwdGVkLXN5bW1ldHJpYy1rZXk=",
            initialization_vector="aW5pdGlhbGl6YXRpb24tdmVjdG9y",
            status=InteractiveSessionStatus.ACTIVE,
            opened_at=datetime.now(timezone.utc)
        )
        session.id = "test-interactive-session-id"
        return session
    
    @pytest.fixture
    def sample_ksef_session(self):
        """Create sample KSeF session."""
        session = KSeFSession(
            user_id="test-user-id",
            authentication_method=AuthenticationMethod.TOKEN,
            access_token="test-token-123",
            status=SessionStatus.ACTIVE,
            access_token_expires_at=datetime.now(timezone.utc)
        )
        session.id = "test-ksef-session-id"
        return session
    
    @pytest.fixture
    def sample_invoice_xml(self):
        """Create sample invoice XML."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2023/06/29/12648/">
    <Naglowek>
        <KodFormularza kodSystemowy="FA (2)" wersjaSchemy="1-0E">FA</KodFormularza>
        <WariantFormularza>2</WariantFormularza>
        <DataWytworzeniaFa>2025-01-01T10:00:00Z</DataWytworzeniaFa>
        <SystemInfo>Test System</SystemInfo>
    </Naglowek>
    <Podmiot1>
        <DaneIdentyfikacyjne>
            <NIP>1234567890</NIP>
            <Nazwa>Test Company</Nazwa>
        </DaneIdentyfikacyjne>
    </Podmiot1>
    <Fa>
        <P_1>2025-01-01</P_1>
        <P_2A>Test Invoice</P_2A>
        <P_6>2025-01-01</P_6>
        <P_13_1>1000.00</P_13_1>
        <P_14_1>230.00</P_14_1>
        <P_15>1230.00</P_15>
    </Fa>
</Faktura>"""
    
    @pytest.fixture
    def sample_invoice_submission(self):
        """Create sample invoice submission."""
        submission = InvoiceSubmission(
            interactive_session_id="test-interactive-session-id",
            invoice_id="test-invoice-id",
            invoice_xml_content="<xml>test</xml>",
            invoice_hash="test-hash",
            invoice_size=100,
            encrypted_invoice_content="encrypted-content",
            encrypted_invoice_hash="encrypted-hash",
            encrypted_invoice_size=150,
            offline_mode=False,
            status=InvoiceSubmissionStatus.SUBMITTED,
            reference_number="20250801-SI-123456789-ABCDEF-01",
            submitted_at=datetime.now(timezone.utc)
        )
        submission.id = "test-submission-id"
        return submission
    
    @pytest.mark.asyncio
    async def test_submit_invoice_success(
        self,
        invoice_submission_service,
        mock_db,
        sample_interactive_session,
        sample_ksef_session,
        sample_invoice_xml
    ):
        """Test successful invoice submission."""
        # Mock database queries
        session_result = AsyncMock()
        session_result.scalar_one_or_none.return_value = sample_interactive_session
        
        ksef_result = AsyncMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session
        
        mock_db.execute.side_effect = [session_result, ksef_result]
        
        # Mock HTTP response
        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_response.json.return_value = {
            "referenceNumber": "20250801-SI-123456789-ABCDEF-01"
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            # Call the service
            result = await invoice_submission_service.submit_invoice(
                db=mock_db,
                interactive_session_id="test-interactive-session-id",
                invoice_xml_content=sample_invoice_xml,
                invoice_id="test-invoice-id"
            )
            
            # Verify result
            assert isinstance(result, InvoiceSubmission)
            assert result.interactive_session_id == "test-interactive-session-id"
            assert result.invoice_id == "test-invoice-id"
            assert result.reference_number == "20250801-SI-123456789-ABCDEF-01"
            assert result.status == InvoiceSubmissionStatus.SUBMITTED
            assert result.submitted_at is not None
            assert result.invoice_hash is not None
            assert result.encrypted_invoice_content is not None
            
            # Verify database operations
            mock_db.add.assert_called_once()
            assert mock_db.flush.call_count == 2  # Once for ID, once for status update
            mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_submit_invoice_session_not_found(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_xml
    ):
        """Test invoice submission with non-existent session."""
        # Mock database query returning None
        result = AsyncMock()
        result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = result
        
        # Call the service and expect error
        with pytest.raises(InvoiceError, match="Interactive session test-session-id not found"):
            await invoice_submission_service.submit_invoice(
                db=mock_db,
                interactive_session_id="test-session-id",
                invoice_xml_content=sample_invoice_xml
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_submit_invoice_session_not_active(
        self,
        invoice_submission_service,
        mock_db,
        sample_interactive_session,
        sample_invoice_xml
    ):
        """Test invoice submission with inactive session."""
        # Set session to closed status
        sample_interactive_session.status = InteractiveSessionStatus.CLOSED
        
        # Mock database query
        result = AsyncMock()
        result.scalar_one_or_none.return_value = sample_interactive_session
        mock_db.execute.return_value = result
        
        # Call the service and expect error
        with pytest.raises(InvoiceError, match="Interactive session is not active"):
            await invoice_submission_service.submit_invoice(
                db=mock_db,
                interactive_session_id="test-interactive-session-id",
                invoice_xml_content=sample_invoice_xml
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_submit_invoice_api_error(
        self,
        invoice_submission_service,
        mock_db,
        sample_interactive_session,
        sample_ksef_session,
        sample_invoice_xml
    ):
        """Test invoice submission with KSeF API error."""
        # Mock database queries
        session_result = AsyncMock()
        session_result.scalar_one_or_none.return_value = sample_interactive_session
        
        ksef_result = AsyncMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session
        
        mock_db.execute.side_effect = [session_result, ksef_result]
        
        # Mock HTTP error response
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {
            "exceptionCode": "21002",
            "exceptionDescription": "Invalid invoice content"
        }
        mock_response.content = b'{"error": "test"}'
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            # Call the service and expect error
            with pytest.raises(KSeFAPIError, match="Failed to submit invoice: 400"):
                await invoice_submission_service.submit_invoice(
                    db=mock_db,
                    interactive_session_id="test-interactive-session-id",
                    invoice_xml_content=sample_invoice_xml
                )
            
            # Verify database operations
            mock_db.add.assert_called_once()
            assert mock_db.flush.call_count == 2
            mock_db.commit.assert_called_once()  # Commit to save error state
    
    @pytest.mark.asyncio
    async def test_get_submission(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_submission
    ):
        """Test getting submission by ID."""
        # Mock database query
        result = AsyncMock()
        result.scalar_one_or_none.return_value = sample_invoice_submission
        mock_db.execute.return_value = result
        
        # Call the service
        submission = await invoice_submission_service.get_submission(
            db=mock_db,
            submission_id="test-submission-id"
        )
        
        # Verify result
        assert submission == sample_invoice_submission
    
    @pytest.mark.asyncio
    async def test_get_submission_by_reference(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_submission
    ):
        """Test getting submission by reference number."""
        # Mock database query
        result = AsyncMock()
        result.scalar_one_or_none.return_value = sample_invoice_submission
        mock_db.execute.return_value = result
        
        # Call the service
        submission = await invoice_submission_service.get_submission_by_reference(
            db=mock_db,
            reference_number="20250801-SI-123456789-ABCDEF-01"
        )
        
        # Verify result
        assert submission == sample_invoice_submission
    
    @pytest.mark.asyncio
    async def test_get_session_submissions(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_submission
    ):
        """Test getting session submissions."""
        # Mock database query
        result = AsyncMock()
        result.scalars.return_value.all.return_value = [sample_invoice_submission]
        mock_db.execute.return_value = result
        
        # Call the service
        submissions = await invoice_submission_service.get_session_submissions(
            db=mock_db,
            interactive_session_id="test-interactive-session-id"
        )
        
        # Verify result
        assert len(submissions) == 1
        assert submissions[0] == sample_invoice_submission
    
    @pytest.mark.asyncio
    async def test_check_submission_status_accepted(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_submission,
        sample_interactive_session,
        sample_ksef_session
    ):
        """Test checking submission status - accepted."""
        # Mock database queries
        submission_result = AsyncMock()
        submission_result.scalar_one_or_none.return_value = sample_invoice_submission
        
        session_result = AsyncMock()
        session_result.scalar_one_or_none.return_value = sample_interactive_session
        
        ksef_result = AsyncMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session
        
        mock_db.execute.side_effect = [submission_result, session_result, ksef_result]
        
        # Mock HTTP response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "status": {"code": "200", "description": "Accepted"},
            "ksefNumber": "1234567890123456789012345678901234567890"
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )
            
            # Call the service
            result = await invoice_submission_service.check_submission_status(
                db=mock_db,
                submission_id="test-submission-id"
            )
            
            # Verify result
            assert result.status == InvoiceSubmissionStatus.ACCEPTED
            assert result.processed_at is not None
            assert result.ksef_number == "1234567890123456789012345678901234567890"
            
            # Verify database operations
            mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_check_submission_status_rejected(
        self,
        invoice_submission_service,
        mock_db,
        sample_invoice_submission,
        sample_interactive_session,
        sample_ksef_session
    ):
        """Test checking submission status - rejected."""
        # Mock database queries
        submission_result = AsyncMock()
        submission_result.scalar_one_or_none.return_value = sample_invoice_submission
        
        session_result = AsyncMock()
        session_result.scalar_one_or_none.return_value = sample_interactive_session
        
        ksef_result = AsyncMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session
        
        mock_db.execute.side_effect = [submission_result, session_result, ksef_result]
        
        # Mock HTTP response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "status": {"code": "400", "description": "Invalid invoice format"}
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(
                return_value=mock_response
            )
            
            # Call the service
            result = await invoice_submission_service.check_submission_status(
                db=mock_db,
                submission_id="test-submission-id"
            )
            
            # Verify result
            assert result.status == InvoiceSubmissionStatus.REJECTED
            assert result.processed_at is not None
            assert result.error_message == "Invalid invoice format"
            
            # Verify database operations
            mock_db.commit.assert_called_once()
