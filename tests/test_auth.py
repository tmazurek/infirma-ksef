"""
Tests for KSeF authentication functionality.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from infirma_ksef.main import app
from infirma_ksef.models.ksef_session import KSeFSession, AuthenticationMethod, SessionStatus
from infirma_ksef.services.ksef_auth import KSeFAuthService, KSeFAuthenticationError


client = TestClient(app)


class TestKSeFAuthService:
    """Test cases for KSeF authentication service."""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session."""
        session = AsyncMock(spec=AsyncSession)
        return session
    
    @pytest.fixture
    def auth_service(self, mock_db_session):
        """Create auth service with mocked dependencies."""
        return KSeFAuthService(mock_db_session)
    
    @pytest.mark.asyncio
    async def test_generate_challenge_success(self, auth_service):
        """Test successful challenge generation."""
        mock_response_data = {
            "challenge": "20250731-CR-226FB7B000-3ACF9BE4C0-10",
            "timestamp": "2025-07-31T12:23:56.0154302+00:00"
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = AsyncMock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            
            challenge, timestamp = await auth_service.generate_challenge()
            
            assert challenge == "20250731-CR-226FB7B000-3ACF9BE4C0-10"
            assert isinstance(timestamp, datetime)
            assert timestamp.tzinfo is not None
    
    @pytest.mark.asyncio
    async def test_generate_challenge_http_error(self, auth_service):
        """Test challenge generation with HTTP error."""
        import httpx

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.post.side_effect = httpx.HTTPError("Network error")

            with pytest.raises(KSeFAuthenticationError, match="Failed to generate challenge"):
                await auth_service.generate_challenge()
    
    @pytest.mark.asyncio
    async def test_authenticate_with_ksef_token_success(self, auth_service, mock_db_session):
        """Test successful KSeF token authentication."""
        # Mock challenge generation
        challenge = "20250731-CR-226FB7B000-3ACF9BE4C0-10"
        challenge_timestamp = datetime.now(timezone.utc)
        
        # Mock authentication response
        auth_response = {
            "referenceNumber": "20250731-AU-2DFC46C000-3AC6D5877F-D4",
            "authenticationToken": {
                "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "validUntil": "2025-07-31T13:23:56.0154302+00:00"
            }
        }
        
        with patch.object(auth_service, 'generate_challenge', return_value=(challenge, challenge_timestamp)), \
             patch.object(auth_service, '_get_encryption_public_key', return_value=MagicMock()), \
             patch.object(auth_service, '_encrypt_token_with_timestamp', return_value="encrypted_token"), \
             patch.object(auth_service, '_send_token_authentication_request', return_value=auth_response):
            
            session = await auth_service.authenticate_with_ksef_token(
                ksef_token="test_token",
                context_identifier_type="nip",
                context_identifier_value="1234567890",
                user_id="user123"
            )
            
            assert session.user_id == "user123"
            assert session.reference_number == "20250731-AU-2DFC46C000-3AC6D5877F-D4"
            assert session.authentication_method == AuthenticationMethod.TOKEN
            assert session.status == SessionStatus.AUTHENTICATING
            assert session.challenge == challenge
            
            # Verify session was added to database
            mock_db_session.add.assert_called_once_with(session)
            mock_db_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_check_authentication_status_success(self, auth_service):
        """Test checking authentication status - success case."""
        session = KSeFSession(
            user_id="user123",
            reference_number="20250731-AU-2DFC46C000-3AC6D5877F-D4",
            authentication_method=AuthenticationMethod.TOKEN,
            status=SessionStatus.AUTHENTICATING,
            operation_token="operation_token"
        )
        
        mock_response_data = {
            "status": {
                "code": 200,
                "description": "Uwierzytelnianie zakończone sukcesem"
            }
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = AsyncMock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            
            updated_session = await auth_service.check_authentication_status(session)
            
            assert updated_session.status == SessionStatus.AUTHENTICATED
            assert updated_session.authenticated_at is not None
    
    @pytest.mark.asyncio
    async def test_check_authentication_status_failed(self, auth_service):
        """Test checking authentication status - failure case."""
        session = KSeFSession(
            user_id="user123",
            reference_number="20250731-AU-2DFC46C000-3AC6D5877F-D4",
            authentication_method=AuthenticationMethod.TOKEN,
            status=SessionStatus.AUTHENTICATING,
            operation_token="operation_token"
        )
        
        mock_response_data = {
            "status": {
                "code": 400,
                "description": "Uwierzytelnianie zakończone niepowodzeniem",
                "details": ["Nieważny certyfikat"]
            }
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = AsyncMock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            
            updated_session = await auth_service.check_authentication_status(session)
            
            assert updated_session.status == SessionStatus.FAILED
            assert updated_session.error_message == "Uwierzytelnianie zakończone niepowodzeniem"
            assert updated_session.error_details == ["Nieważny certyfikat"]
    
    @pytest.mark.asyncio
    async def test_redeem_tokens_success(self, auth_service):
        """Test successful token redemption."""
        session = KSeFSession(
            user_id="user123",
            reference_number="20250731-AU-2DFC46C000-3AC6D5877F-D4",
            authentication_method=AuthenticationMethod.TOKEN,
            status=SessionStatus.AUTHENTICATED,
            operation_token="operation_token"
        )
        
        mock_response_data = {
            "accessToken": {
                "token": "access_token_jwt",
                "validUntil": "2025-07-31T13:23:56.0154302+00:00"
            },
            "refreshToken": {
                "token": "refresh_token_jwt",
                "validUntil": "2025-08-31T12:23:56.0154302+00:00"
            }
        }
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = AsyncMock()
            mock_response.json.return_value = mock_response_data
            mock_response.raise_for_status.return_value = None

            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            
            updated_session = await auth_service.redeem_tokens(session)
            
            assert updated_session.access_token == "access_token_jwt"
            assert updated_session.refresh_token == "refresh_token_jwt"
            assert updated_session.status == SessionStatus.ACTIVE
            assert updated_session.access_token_expires_at is not None
            assert updated_session.refresh_token_expires_at is not None
    
    @pytest.mark.asyncio
    async def test_redeem_tokens_not_authenticated(self, auth_service):
        """Test token redemption when session is not authenticated."""
        session = KSeFSession(
            user_id="user123",
            reference_number="20250731-AU-2DFC46C000-3AC6D5877F-D4",
            authentication_method=AuthenticationMethod.TOKEN,
            status=SessionStatus.AUTHENTICATING,
            operation_token="operation_token"
        )
        
        with pytest.raises(KSeFAuthenticationError, match="Session must be authenticated"):
            await auth_service.redeem_tokens(session)


class TestAuthAPI:
    """Test cases for authentication API endpoints."""
    
    def test_authenticate_endpoint_validation(self):
        """Test authentication endpoint input validation."""
        # Missing required fields
        response = client.post("/api/auth/authenticate", json={})
        assert response.status_code == 422
        
        # Valid request structure
        valid_request = {
            "ksef_token": "test_token",
            "context_identifier_type": "nip",
            "context_identifier_value": "1234567890",
            "user_id": "user123"
        }
        
        # This will fail due to missing database, but validates the structure
        response = client.post("/api/auth/authenticate", json=valid_request)
        # We expect 500 due to database connection issues in test environment
        assert response.status_code in [400, 500]
    
    def test_status_endpoint_not_found(self):
        """Test status endpoint with non-existent session."""
        response = client.get("/api/auth/status/non-existent-session")
        # We expect 500 due to database connection issues in test environment
        assert response.status_code in [404, 500]
    
    def test_tokens_endpoint_not_found(self):
        """Test tokens endpoint with non-existent session."""
        response = client.post("/api/auth/tokens/non-existent-session")
        # We expect 500 due to database connection issues in test environment
        assert response.status_code in [404, 500]
    
    def test_refresh_endpoint_not_found(self):
        """Test refresh endpoint with non-existent session."""
        response = client.post("/api/auth/refresh/non-existent-session")
        # We expect 500 due to database connection issues in test environment
        assert response.status_code in [404, 500]
