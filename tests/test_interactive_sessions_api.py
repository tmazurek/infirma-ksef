"""
Tests for the interactive sessions API endpoints.
"""

import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from infirma_ksef.main import app
from infirma_ksef.models import (
    InteractiveSession,
    InteractiveSessionStatus,
    InvoiceSubmission,
    InvoiceSubmissionStatus
)
from infirma_ksef.core.exceptions import SessionError, KSeFAPIError, InvoiceError


class TestInteractiveSessionsAPI:
    """Test cases for interactive sessions API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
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
            opened_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        session.id = "test-interactive-session-id"
        return session
    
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
            submitted_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        submission.id = "test-submission-id"
        return submission
    
    def test_open_interactive_session_success(self, client, sample_interactive_session):
        """Test successful session opening."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.open_session') as mock_open:
            mock_open.return_value = sample_interactive_session
            
            response = client.post(
                "/api/sessions/interactive/open",
                json={
                    "user_id": "test-user-id",
                    "ksef_session_id": "test-ksef-session-id"
                }
            )
            
            assert response.status_code == 201
            data = response.json()
            assert data["id"] == "test-interactive-session-id"
            assert data["user_id"] == "test-user-id"
            assert data["ksef_session_id"] == "test-ksef-session-id"
            assert data["reference_number"] == "20250801-SO-123456789-ABCDEF-01"
            assert data["status"] == "active"
    
    def test_open_interactive_session_validation_error(self, client):
        """Test session opening with validation error."""
        response = client.post(
            "/api/sessions/interactive/open",
            json={
                "user_id": "",  # Empty user_id should fail validation
                "ksef_session_id": "test-ksef-session-id"
            }
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_open_interactive_session_service_error(self, client):
        """Test session opening with service error."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.open_session') as mock_open:
            mock_open.side_effect = SessionError("User not found")
            
            response = client.post(
                "/api/sessions/interactive/open",
                json={
                    "user_id": "test-user-id",
                    "ksef_session_id": "test-ksef-session-id"
                }
            )
            
            assert response.status_code == 400
            assert "User not found" in response.json()["detail"]
    
    def test_open_interactive_session_ksef_api_error(self, client):
        """Test session opening with KSeF API error."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.open_session') as mock_open:
            mock_open.side_effect = KSeFAPIError("KSeF API error", status_code=500)
            
            response = client.post(
                "/api/sessions/interactive/open",
                json={
                    "user_id": "test-user-id",
                    "ksef_session_id": "test-ksef-session-id"
                }
            )
            
            assert response.status_code == 502
            assert "KSeF API error" in response.json()["detail"]
    
    def test_get_interactive_session_success(self, client, sample_interactive_session):
        """Test successful session retrieval."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.get_session') as mock_get:
            mock_get.return_value = sample_interactive_session
            
            response = client.get("/api/sessions/interactive/test-interactive-session-id")
            
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "test-interactive-session-id"
            assert data["status"] == "active"
    
    def test_get_interactive_session_not_found(self, client):
        """Test session retrieval when not found."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.get_session') as mock_get:
            mock_get.return_value = None
            
            response = client.get("/api/sessions/interactive/non-existent-id")
            
            assert response.status_code == 404
            assert "not found" in response.json()["detail"]
    
    def test_get_user_sessions_success(self, client, sample_interactive_session):
        """Test successful user sessions retrieval."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.get_user_sessions') as mock_get:
            mock_get.return_value = [sample_interactive_session]
            
            response = client.get("/api/sessions/interactive/user/test-user-id")
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["id"] == "test-interactive-session-id"
    
    def test_close_interactive_session_success(self, client, sample_interactive_session):
        """Test successful session closing."""
        # Set session to closed status
        sample_interactive_session.status = InteractiveSessionStatus.CLOSED
        sample_interactive_session.closed_at = datetime.now(timezone.utc)
        
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.close_session') as mock_close:
            mock_close.return_value = sample_interactive_session
            
            response = client.post("/api/sessions/interactive/test-interactive-session-id/close")
            
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "test-interactive-session-id"
            assert data["status"] == "closed"
            assert data["closed_at"] is not None
    
    def test_close_interactive_session_error(self, client):
        """Test session closing with error."""
        with patch('infirma_ksef.api.interactive_sessions.interactive_session_service.close_session') as mock_close:
            mock_close.side_effect = SessionError("Session not found")
            
            response = client.post("/api/sessions/interactive/non-existent-id/close")
            
            assert response.status_code == 400
            assert "Session not found" in response.json()["detail"]
    
    def test_submit_invoice_success(self, client, sample_invoice_submission):
        """Test successful invoice submission."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.submit_invoice') as mock_submit:
            mock_submit.return_value = sample_invoice_submission
            
            response = client.post(
                "/api/sessions/interactive/test-interactive-session-id/invoices",
                json={
                    "invoice_xml_content": "<xml>test invoice</xml>",
                    "invoice_id": "test-invoice-id",
                    "offline_mode": False
                }
            )
            
            assert response.status_code == 202
            data = response.json()
            assert data["id"] == "test-submission-id"
            assert data["interactive_session_id"] == "test-interactive-session-id"
            assert data["invoice_id"] == "test-invoice-id"
            assert data["status"] == "submitted"
    
    def test_submit_invoice_validation_error(self, client):
        """Test invoice submission with validation error."""
        response = client.post(
            "/api/sessions/interactive/test-interactive-session-id/invoices",
            json={
                "invoice_xml_content": "",  # Empty content should fail validation
                "offline_mode": False
            }
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_submit_invoice_service_error(self, client):
        """Test invoice submission with service error."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.submit_invoice') as mock_submit:
            mock_submit.side_effect = InvoiceError("Session not active")
            
            response = client.post(
                "/api/sessions/interactive/test-interactive-session-id/invoices",
                json={
                    "invoice_xml_content": "<xml>test invoice</xml>",
                    "offline_mode": False
                }
            )
            
            assert response.status_code == 400
            assert "Session not active" in response.json()["detail"]
    
    def test_get_session_invoices_success(self, client, sample_invoice_submission):
        """Test successful session invoices retrieval."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.get_session_submissions') as mock_get:
            mock_get.return_value = [sample_invoice_submission]
            
            response = client.get("/api/sessions/interactive/test-interactive-session-id/invoices")
            
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["id"] == "test-submission-id"
    
    def test_get_invoice_submission_success(self, client, sample_invoice_submission):
        """Test successful invoice submission retrieval."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.get_submission') as mock_get:
            mock_get.return_value = sample_invoice_submission
            
            response = client.get("/api/sessions/interactive/invoices/test-submission-id")
            
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "test-submission-id"
            assert data["status"] == "submitted"
    
    def test_get_invoice_submission_not_found(self, client):
        """Test invoice submission retrieval when not found."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.get_submission') as mock_get:
            mock_get.return_value = None
            
            response = client.get("/api/sessions/interactive/invoices/non-existent-id")
            
            assert response.status_code == 404
            assert "not found" in response.json()["detail"]
    
    def test_check_invoice_status_success(self, client, sample_invoice_submission):
        """Test successful invoice status check."""
        # Set submission to accepted status
        sample_invoice_submission.status = InvoiceSubmissionStatus.ACCEPTED
        sample_invoice_submission.processed_at = datetime.now(timezone.utc)
        sample_invoice_submission.ksef_number = "1234567890123456789012345678901234567890"
        
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.check_submission_status') as mock_check:
            mock_check.return_value = sample_invoice_submission
            
            response = client.post("/api/sessions/interactive/invoices/test-submission-id/check-status")
            
            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "test-submission-id"
            assert data["status"] == "accepted"
            assert data["ksef_number"] == "1234567890123456789012345678901234567890"
            assert data["processed_at"] is not None
    
    def test_check_invoice_status_error(self, client):
        """Test invoice status check with error."""
        with patch('infirma_ksef.api.interactive_sessions.invoice_submission_service.check_submission_status') as mock_check:
            mock_check.side_effect = InvoiceError("Submission not found")
            
            response = client.post("/api/sessions/interactive/invoices/non-existent-id/check-status")
            
            assert response.status_code == 400
            assert "Submission not found" in response.json()["detail"]
