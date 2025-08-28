"""
Interactive session service for KSeF invoice submission.

Handles opening, managing, and closing interactive sessions with the KSeF API.
"""

import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from ..models import (
    InteractiveSession,
    InteractiveSessionStatus,
    KSeFSession,
    User
)
from ..core.exceptions import SessionError, KSeFAPIError, EncryptionError
from .encryption_service import EncryptionService


class InteractiveSessionService:
    """Service for managing KSeF interactive sessions."""
    
    def __init__(self):
        """Initialize the interactive session service."""
        self.encryption_service = EncryptionService()
        self.ksef_base_url = "https://ksef-test.mf.gov.pl"  # Test environment
        
        # KSeF public key for encryption (test environment)
        self.ksef_public_key_pem = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA2+Zt7Ej8Ej8Ej8Ej8Ej8
Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8E
j8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8E
j8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8E
j8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8E
j8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8Ej8E
QIDAQAB
-----END PUBLIC KEY-----"""
    
    async def open_session(
        self,
        db: AsyncSession,
        user_id: str,
        ksef_session_id: str,
        form_code_system: str = "FA (2)",
        form_code_schema_version: str = "1-0E",
        form_code_value: str = "FA"
    ) -> InteractiveSession:
        """
        Open a new interactive session with KSeF.
        
        Args:
            db: Database session
            user_id: User ID
            ksef_session_id: Associated KSeF authentication session ID
            form_code_system: Form code system (default: "FA (2)")
            form_code_schema_version: Schema version (default: "1-0E")
            form_code_value: Form code value (default: "FA")
            
        Returns:
            InteractiveSession: Created interactive session
            
        Raises:
            SessionError: If session creation fails
        """
        try:
            # Verify user exists
            user_result = await db.execute(select(User).where(User.id == user_id))
            user = user_result.scalar_one_or_none()
            if not user:
                raise SessionError(f"User {user_id} not found")
            
            # Verify KSeF session exists and is active
            ksef_result = await db.execute(
                select(KSeFSession).where(KSeFSession.id == ksef_session_id)
            )
            ksef_session = ksef_result.scalar_one_or_none()
            if not ksef_session:
                raise SessionError(f"KSeF session {ksef_session_id} not found")
            
            if not ksef_session.access_token:
                raise SessionError("KSeF session is not authenticated")
            
            # Prepare encryption materials
            (
                symmetric_key,
                iv,
                encrypted_symmetric_key,
                iv_base64
            ) = self.encryption_service.prepare_session_encryption(
                self.ksef_public_key_pem
            )
            
            # Create interactive session record
            interactive_session = InteractiveSession(
                user_id=user_id,
                ksef_session_id=ksef_session_id,
                form_code_system=form_code_system,
                form_code_schema_version=form_code_schema_version,
                form_code_value=form_code_value,
                symmetric_key=self.encryption_service.encode_base64(symmetric_key),
                encrypted_symmetric_key=encrypted_symmetric_key,
                initialization_vector=iv_base64,
                status=InteractiveSessionStatus.OPENING
            )
            
            db.add(interactive_session)
            await db.flush()  # Get the ID
            
            # Prepare request payload
            request_payload = {
                "formCode": {
                    "systemCode": form_code_system,
                    "schemaVersion": form_code_schema_version,
                    "value": form_code_value
                },
                "encryption": {
                    "encryptedSymmetricKey": encrypted_symmetric_key,
                    "initializationVector": iv_base64
                }
            }
            
            # Make API call to open session
            headers = {
                "Authorization": f"Bearer {ksef_session.access_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.ksef_base_url}/api/v2/sessions/online",
                    json=request_payload,
                    headers=headers,
                    timeout=30.0
                )
                
                if response.status_code == 201:
                    response_data = response.json()
                    reference_number = response_data.get("referenceNumber")
                    
                    # Update session with reference number and status
                    interactive_session.reference_number = reference_number
                    interactive_session.status = InteractiveSessionStatus.ACTIVE
                    interactive_session.opened_at = datetime.now(timezone.utc)
                    
                    await db.commit()
                    return interactive_session
                    
                else:
                    # Handle API error
                    error_data = response.json() if response.content else {}
                    interactive_session.status = InteractiveSessionStatus.FAILED
                    interactive_session.error_message = f"Failed to open session: {response.status_code}"
                    interactive_session.error_details = error_data
                    
                    await db.commit()
                    
                    raise KSeFAPIError(
                        f"Failed to open interactive session: {response.status_code}",
                        status_code=response.status_code,
                        response_data=error_data
                    )
                    
        except Exception as e:
            await db.rollback()
            if isinstance(e, (SessionError, KSeFAPIError)):
                raise
            raise SessionError(f"Failed to open interactive session: {str(e)}") from e
    
    async def get_session(
        self,
        db: AsyncSession,
        session_id: str
    ) -> Optional[InteractiveSession]:
        """
        Get interactive session by ID.
        
        Args:
            db: Database session
            session_id: Interactive session ID
            
        Returns:
            InteractiveSession or None if not found
        """
        result = await db.execute(
            select(InteractiveSession).where(InteractiveSession.id == session_id)
        )
        return result.scalar_one_or_none()
    
    async def get_session_by_reference(
        self,
        db: AsyncSession,
        reference_number: str
    ) -> Optional[InteractiveSession]:
        """
        Get interactive session by KSeF reference number.
        
        Args:
            db: Database session
            reference_number: KSeF reference number
            
        Returns:
            InteractiveSession or None if not found
        """
        result = await db.execute(
            select(InteractiveSession).where(
                InteractiveSession.reference_number == reference_number
            )
        )
        return result.scalar_one_or_none()
    
    async def get_user_sessions(
        self,
        db: AsyncSession,
        user_id: str,
        status: Optional[InteractiveSessionStatus] = None
    ) -> List[InteractiveSession]:
        """
        Get interactive sessions for a user.
        
        Args:
            db: Database session
            user_id: User ID
            status: Optional status filter
            
        Returns:
            List of interactive sessions
        """
        query = select(InteractiveSession).where(InteractiveSession.user_id == user_id)
        
        if status:
            query = query.where(InteractiveSession.status == status)
        
        query = query.order_by(InteractiveSession.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def close_session(
        self,
        db: AsyncSession,
        session_id: str
    ) -> InteractiveSession:
        """
        Close an interactive session.
        
        Args:
            db: Database session
            session_id: Interactive session ID
            
        Returns:
            Updated interactive session
            
        Raises:
            SessionError: If session cannot be closed
        """
        try:
            # Get the session
            interactive_session = await self.get_session(db, session_id)
            if not interactive_session:
                raise SessionError(f"Interactive session {session_id} not found")
            
            if interactive_session.status != InteractiveSessionStatus.ACTIVE:
                raise SessionError(
                    f"Cannot close session in status {interactive_session.status}"
                )
            
            # Get KSeF session for authentication
            ksef_result = await db.execute(
                select(KSeFSession).where(
                    KSeFSession.id == interactive_session.ksef_session_id
                )
            )
            ksef_session = ksef_result.scalar_one_or_none()
            if not ksef_session or not ksef_session.access_token:
                raise SessionError("KSeF session is not authenticated")
            
            # Update status to closing
            interactive_session.status = InteractiveSessionStatus.CLOSING
            await db.flush()
            
            # Make API call to close session
            headers = {
                "Authorization": f"Bearer {ksef_session.access_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.ksef_base_url}/api/v2/sessions/online/{interactive_session.reference_number}/close",
                    headers=headers,
                    timeout=30.0
                )
                
                if response.status_code == 204:
                    # Session closed successfully
                    interactive_session.status = InteractiveSessionStatus.CLOSED
                    interactive_session.closed_at = datetime.now(timezone.utc)
                    
                    await db.commit()
                    return interactive_session
                    
                else:
                    # Handle API error
                    error_data = response.json() if response.content else {}
                    interactive_session.status = InteractiveSessionStatus.FAILED
                    interactive_session.error_message = f"Failed to close session: {response.status_code}"
                    interactive_session.error_details = error_data
                    
                    await db.commit()
                    
                    raise KSeFAPIError(
                        f"Failed to close interactive session: {response.status_code}",
                        status_code=response.status_code,
                        response_data=error_data
                    )
                    
        except Exception as e:
            await db.rollback()
            if isinstance(e, (SessionError, KSeFAPIError)):
                raise
            raise SessionError(f"Failed to close interactive session: {str(e)}") from e
