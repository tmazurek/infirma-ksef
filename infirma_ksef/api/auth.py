"""
Authentication API endpoints.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from infirma_ksef.core.database import get_db_session
from infirma_ksef.models.ksef_session import KSeFSession, SessionStatus
from infirma_ksef.services.ksef_auth import KSeFAuthService, KSeFAuthenticationError


router = APIRouter()


# Request/Response Models
class AuthenticationRequest(BaseModel):
    """Request model for KSeF token authentication."""
    ksef_token: str = Field(..., description="KSeF authentication token")
    context_identifier_type: str = Field(..., description="Type of context identifier (e.g., 'nip')")
    context_identifier_value: str = Field(..., description="Value of context identifier (e.g., NIP number)")
    user_id: str = Field(..., description="User ID to associate with the session")


class AuthenticationResponse(BaseModel):
    """Response model for authentication initiation."""
    session_id: str = Field(..., description="Session ID for tracking authentication")
    reference_number: str = Field(..., description="KSeF reference number")
    status: str = Field(..., description="Current authentication status")
    message: str = Field(..., description="Human-readable status message")


class AuthenticationStatusResponse(BaseModel):
    """Response model for authentication status check."""
    session_id: str = Field(..., description="Session ID")
    status: str = Field(..., description="Current authentication status")
    message: str = Field(..., description="Human-readable status message")
    authenticated_at: Optional[datetime] = Field(None, description="Authentication completion timestamp")
    error_message: Optional[str] = Field(None, description="Error message if authentication failed")


class TokenResponse(BaseModel):
    """Response model for access tokens."""
    access_token: str = Field(..., description="JWT access token for API calls")
    refresh_token: str = Field(..., description="Refresh token for obtaining new access tokens")
    access_token_expires_at: datetime = Field(..., description="Access token expiration timestamp")
    refresh_token_expires_at: datetime = Field(..., description="Refresh token expiration timestamp")


@router.post("/authenticate", response_model=AuthenticationResponse)
async def authenticate_with_ksef_token(
    request: AuthenticationRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Initiate authentication with KSeF using a KSeF token.
    
    This endpoint starts the authentication process by:
    1. Generating a challenge from KSeF API
    2. Encrypting the provided KSeF token with RSA-OAEP
    3. Sending the authentication request to KSeF
    4. Creating a session record for tracking
    
    The authentication process is asynchronous - use the status endpoint
    to check when authentication is complete.
    """
    try:
        auth_service = KSeFAuthService(db)
        
        session = await auth_service.authenticate_with_ksef_token(
            ksef_token=request.ksef_token,
            context_identifier_type=request.context_identifier_type,
            context_identifier_value=request.context_identifier_value,
            user_id=request.user_id
        )
        
        return AuthenticationResponse(
            session_id=session.id,
            reference_number=session.reference_number,
            status=session.status.value,
            message="Authentication initiated successfully"
        )
        
    except KSeFAuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Authentication failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/status/{session_id}", response_model=AuthenticationStatusResponse)
async def get_authentication_status(
    session_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Check the status of an ongoing authentication operation.
    
    This endpoint checks the current status of the authentication process
    and updates the session record accordingly.
    """
    try:
        # Get session from database
        session = await db.get(KSeFSession, session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Authentication session not found"
            )
        
        # Check status if still authenticating
        if session.status == SessionStatus.AUTHENTICATING:
            auth_service = KSeFAuthService(db)
            session = await auth_service.check_authentication_status(session)
        
        return AuthenticationStatusResponse(
            session_id=session.id,
            status=session.status.value,
            message=_get_status_message(session.status),
            authenticated_at=session.authenticated_at,
            error_message=session.error_message
        )
        
    except KSeFAuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Status check failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/tokens/{session_id}", response_model=TokenResponse)
async def redeem_authentication_tokens(
    session_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Redeem access and refresh tokens after successful authentication.
    
    This endpoint should be called after authentication status shows 'authenticated'
    to obtain the actual access and refresh tokens for API calls.
    """
    try:
        # Get session from database
        session = await db.get(KSeFSession, session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Authentication session not found"
            )
        
        if session.status != SessionStatus.AUTHENTICATED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Session must be authenticated to redeem tokens. Current status: {session.status.value}"
            )
        
        auth_service = KSeFAuthService(db)
        session = await auth_service.redeem_tokens(session)
        
        return TokenResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            access_token_expires_at=session.access_token_expires_at,
            refresh_token_expires_at=session.refresh_token_expires_at
        )
        
    except KSeFAuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Token redemption failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/refresh/{session_id}", response_model=TokenResponse)
async def refresh_access_token(
    session_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Refresh an expired access token using the refresh token.
    
    This endpoint generates a new access token when the current one expires,
    using the stored refresh token.
    """
    try:
        # Get session from database
        session = await db.get(KSeFSession, session_id)
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Authentication session not found"
            )
        
        auth_service = KSeFAuthService(db)
        session = await auth_service.refresh_access_token(session)
        
        return TokenResponse(
            access_token=session.access_token,
            refresh_token=session.refresh_token,
            access_token_expires_at=session.access_token_expires_at,
            refresh_token_expires_at=session.refresh_token_expires_at
        )
        
    except KSeFAuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Token refresh failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


def _get_status_message(status: SessionStatus) -> str:
    """Get human-readable message for session status."""
    messages = {
        SessionStatus.AUTHENTICATING: "Authentication in progress",
        SessionStatus.AUTHENTICATED: "Authentication completed successfully",
        SessionStatus.ACTIVE: "Session is active with valid tokens",
        SessionStatus.FAILED: "Authentication failed",
        SessionStatus.EXPIRED: "Session has expired",
        SessionStatus.REVOKED: "Session has been revoked"
    }
    return messages.get(status, "Unknown status")
