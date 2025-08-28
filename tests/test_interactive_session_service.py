"""
Tests for the interactive session service.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone
import httpx

from infirma_ksef.services.interactive_session_service import InteractiveSessionService
from infirma_ksef.models import (
    InteractiveSession,
    InteractiveSessionStatus,
    KSeFSession,
    SessionStatus,
    AuthenticationMethod,
    User
)
from infirma_ksef.core.exceptions import SessionError, KSeFAPIError


class TestInteractiveSessionService:
    """Test cases for InteractiveSessionService."""
    
    @pytest.fixture
    def interactive_session_service(self):
        """Create interactive session service instance."""
        return InteractiveSessionService()
    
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
    def sample_user(self):
        """Create sample user."""
        user = User(
            email="test@example.com",
            full_name="Test User",
            nip="1234567890",
            company_name="Test Company"
        )
        user.id = "test-user-id"
        return user
    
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
    
    @pytest.mark.asyncio
    async def test_open_session_success(
        self,
        interactive_session_service,
        mock_db,
        sample_user,
        sample_ksef_session
    ):
        """Test successful session opening."""
        # Mock database queries
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = sample_user

        ksef_result = MagicMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session

        mock_db.execute = AsyncMock(side_effect=[user_result, ksef_result])
        
        # Mock HTTP response
        mock_response = MagicMock()
        mock_response.status_code = 201
        mock_response.json.return_value = {
            "referenceNumber": "20250801-SO-123456789-ABCDEF-01"
        }
        
        with patch('httpx.AsyncClient') as mock_client, \
             patch.object(interactive_session_service.encryption_service, 'prepare_session_encryption') as mock_encryption:

            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            # Mock encryption service
            mock_encryption.return_value = (
                b"test-symmetric-key-32bytes!!",  # symmetric_key (32 bytes for AES-256)
                b"initialization_vector_16b!",    # iv (16 bytes for AES)
                "ZW5jcnlwdGVkLXN5bW1ldHJpYy1rZXk=",  # encrypted_symmetric_key
                "aW5pdGlhbGl6YXRpb24tdmVjdG9y"  # iv_base64
            )

            # Call the service
            result = await interactive_session_service.open_session(
                db=mock_db,
                user_id="test-user-id",
                ksef_session_id="test-ksef-session-id"
            )
            
            # Verify result
            assert isinstance(result, InteractiveSession)
            assert result.user_id == "test-user-id"
            assert result.ksef_session_id == "test-ksef-session-id"
            assert result.reference_number == "20250801-SO-123456789-ABCDEF-01"
            assert result.status == InteractiveSessionStatus.ACTIVE
            assert result.opened_at is not None
            
            # Verify database operations
            mock_db.add.assert_called_once()
            mock_db.flush.assert_called_once()
            mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_open_session_user_not_found(
        self,
        interactive_session_service,
        mock_db
    ):
        """Test session opening with non-existent user."""
        # Mock database query returning None
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = None
        mock_db.execute = AsyncMock(return_value=user_result)

        # Call the service and expect error
        with pytest.raises(SessionError, match="User .* not found"):
            await interactive_session_service.open_session(
                db=mock_db,
                user_id="test-user-id",
                ksef_session_id="test-ksef-session-id"
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_open_session_ksef_session_not_authenticated(
        self,
        interactive_session_service,
        mock_db,
        sample_user
    ):
        """Test session opening with unauthenticated KSeF session."""
        # Mock user found but KSeF session without token
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = sample_user

        ksef_session = KSeFSession(
            user_id="test-user-id",
            authentication_method=AuthenticationMethod.TOKEN,
            access_token=None,  # No token
            status=SessionStatus.EXPIRED
        )
        ksef_result = MagicMock()
        ksef_result.scalar_one_or_none.return_value = ksef_session

        mock_db.execute = AsyncMock(side_effect=[user_result, ksef_result])
        
        # Call the service and expect error
        with pytest.raises(SessionError, match="KSeF session is not authenticated"):
            await interactive_session_service.open_session(
                db=mock_db,
                user_id="test-user-id",
                ksef_session_id="test-ksef-session-id"
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_open_session_api_error(
        self,
        interactive_session_service,
        mock_db,
        sample_user,
        sample_ksef_session
    ):
        """Test session opening with KSeF API error."""
        # Mock database queries
        user_result = MagicMock()
        user_result.scalar_one_or_none.return_value = sample_user

        ksef_result = MagicMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session

        mock_db.execute = AsyncMock(side_effect=[user_result, ksef_result])
        
        # Mock HTTP error response
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.json.return_value = {
            "exceptionCode": "21001",
            "exceptionDescription": "Invalid form code"
        }
        mock_response.content = b'{"error": "test"}'
        
        with patch('httpx.AsyncClient') as mock_client, \
             patch.object(interactive_session_service.encryption_service, 'prepare_session_encryption') as mock_encryption:

            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            # Mock encryption service
            mock_encryption.return_value = (
                b"test-symmetric-key-32bytes!!",  # symmetric_key (32 bytes for AES-256)
                b"initialization_vector_16b!",    # iv (16 bytes for AES)
                "ZW5jcnlwdGVkLXN5bW1ldHJpYy1rZXk=",  # encrypted_symmetric_key
                "aW5pdGlhbGl6YXRpb24tdmVjdG9y"  # iv_base64
            )

            # Call the service and expect error
            with pytest.raises(KSeFAPIError, match="Failed to open interactive session: 400"):
                await interactive_session_service.open_session(
                    db=mock_db,
                    user_id="test-user-id",
                    ksef_session_id="test-ksef-session-id"
                )
            
            # Verify database operations
            mock_db.add.assert_called_once()
            mock_db.flush.assert_called_once()
            mock_db.commit.assert_called_once()  # Commit to save error state
    
    @pytest.mark.asyncio
    async def test_get_session(self, interactive_session_service, mock_db, sample_interactive_session):
        """Test getting session by ID."""
        # Mock database query
        result = MagicMock()
        result.scalar_one_or_none.return_value = sample_interactive_session
        mock_db.execute = AsyncMock(return_value=result)

        # Call the service
        session = await interactive_session_service.get_session(
            db=mock_db,
            session_id="test-interactive-session-id"
        )

        # Verify result
        assert session == sample_interactive_session
    
    @pytest.mark.asyncio
    async def test_get_session_not_found(self, interactive_session_service, mock_db):
        """Test getting non-existent session."""
        # Mock database query returning None
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        mock_db.execute = AsyncMock(return_value=result)

        # Call the service
        session = await interactive_session_service.get_session(
            db=mock_db,
            session_id="non-existent-id"
        )

        # Verify result
        assert session is None
    
    @pytest.mark.asyncio
    async def test_get_session_by_reference(
        self,
        interactive_session_service,
        mock_db,
        sample_interactive_session
    ):
        """Test getting session by reference number."""
        # Mock database query
        result = MagicMock()
        result.scalar_one_or_none.return_value = sample_interactive_session
        mock_db.execute = AsyncMock(return_value=result)

        # Call the service
        session = await interactive_session_service.get_session_by_reference(
            db=mock_db,
            reference_number="20250801-SO-123456789-ABCDEF-01"
        )

        # Verify result
        assert session == sample_interactive_session
    
    @pytest.mark.asyncio
    async def test_get_user_sessions(
        self,
        interactive_session_service,
        mock_db,
        sample_interactive_session
    ):
        """Test getting user sessions."""
        # Mock database query
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [sample_interactive_session]
        result = MagicMock()
        result.scalars.return_value = scalars_mock
        mock_db.execute = AsyncMock(return_value=result)

        # Call the service
        sessions = await interactive_session_service.get_user_sessions(
            db=mock_db,
            user_id="test-user-id"
        )

        # Verify result
        assert len(sessions) == 1
        assert sessions[0] == sample_interactive_session
    
    @pytest.mark.asyncio
    async def test_close_session_success(
        self,
        interactive_session_service,
        mock_db,
        sample_interactive_session,
        sample_ksef_session
    ):
        """Test successful session closing."""
        # Mock database queries
        session_result = MagicMock()
        session_result.scalar_one_or_none.return_value = sample_interactive_session

        ksef_result = MagicMock()
        ksef_result.scalar_one_or_none.return_value = sample_ksef_session

        mock_db.execute = AsyncMock(side_effect=[session_result, ksef_result])
        
        # Mock HTTP response
        mock_response = MagicMock()
        mock_response.status_code = 204
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )
            
            # Call the service
            result = await interactive_session_service.close_session(
                db=mock_db,
                session_id="test-interactive-session-id"
            )
            
            # Verify result
            assert result.status == InteractiveSessionStatus.CLOSED
            assert result.closed_at is not None
            
            # Verify database operations
            mock_db.flush.assert_called_once()
            mock_db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_close_session_not_found(self, interactive_session_service, mock_db):
        """Test closing non-existent session."""
        # Mock database query returning None
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        mock_db.execute = AsyncMock(return_value=result)
        
        # Call the service and expect error
        with pytest.raises(SessionError, match="Interactive session .* not found"):
            await interactive_session_service.close_session(
                db=mock_db,
                session_id="test-session-id"
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_close_session_invalid_status(
        self,
        interactive_session_service,
        mock_db,
        sample_interactive_session
    ):
        """Test closing session with invalid status."""
        # Set session to closed status
        sample_interactive_session.status = InteractiveSessionStatus.CLOSED
        
        # Mock database query
        result = MagicMock()
        result.scalar_one_or_none.return_value = sample_interactive_session
        mock_db.execute = AsyncMock(return_value=result)
        
        # Call the service and expect error
        with pytest.raises(SessionError, match="Cannot close session in status .*"):
            await interactive_session_service.close_session(
                db=mock_db,
                session_id="test-interactive-session-id"
            )
        
        # Verify rollback was called
        mock_db.rollback.assert_called_once()
