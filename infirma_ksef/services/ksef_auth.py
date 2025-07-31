"""
KSeF Authentication Service.

Handles authentication flow with KSeF API including:
- Challenge generation
- XAdES signature authentication
- KSeF token authentication
- Token management (access/refresh)
- RSA-OAEP encryption for token transmission
"""

import base64
import json
import time
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from sqlalchemy.ext.asyncio import AsyncSession

from infirma_ksef.config import get_settings
from infirma_ksef.models.ksef_session import KSeFSession, AuthenticationMethod, SessionStatus


class KSeFAuthenticationError(Exception):
    """KSeF authentication specific error."""
    pass


class KSeFAuthService:
    """Service for handling KSeF authentication operations."""
    
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session
        self.settings = get_settings()
        self.base_url = self._get_api_base_url()
        
    def _get_api_base_url(self) -> str:
        """Get the appropriate KSeF API base URL based on environment."""
        if self.settings.ksef_use_test_environment:
            return self.settings.ksef_test_api_base_url
        return self.settings.ksef_api_base_url
    
    async def generate_challenge(self) -> Tuple[str, datetime]:
        """
        Generate authentication challenge from KSeF API.
        
        Returns:
            Tuple of (challenge_string, timestamp)
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(f"{self.base_url}/api/v2/auth/challenge")
                response.raise_for_status()
                
                data = response.json()
                challenge = data["challenge"]
                timestamp = datetime.fromisoformat(data["timestamp"].replace('Z', '+00:00'))
                
                return challenge, timestamp
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to generate challenge: {e}")
    
    async def authenticate_with_ksef_token(
        self,
        ksef_token: str,
        context_identifier_type: str,
        context_identifier_value: str,
        user_id: str
    ) -> KSeFSession:
        """
        Authenticate using KSeF token with RSA-OAEP encryption.
        
        Args:
            ksef_token: The KSeF token to use for authentication
            context_identifier_type: Type of context identifier (e.g., "nip")
            context_identifier_value: Value of context identifier (e.g., NIP number)
            user_id: User ID to associate with the session
            
        Returns:
            KSeFSession object with authentication details
        """
        # Step 1: Generate challenge
        challenge, challenge_timestamp = await self.generate_challenge()
        
        # Step 2: Get public key for encryption
        public_key = await self._get_encryption_public_key()
        
        # Step 3: Encrypt token with timestamp
        encrypted_token = await self._encrypt_token_with_timestamp(
            ksef_token, challenge_timestamp, public_key
        )
        
        # Step 4: Send authentication request
        auth_response = await self._send_token_authentication_request(
            challenge, context_identifier_type, context_identifier_value, encrypted_token
        )
        
        # Step 5: Create session record
        session = KSeFSession(
            user_id=user_id,
            reference_number=auth_response["referenceNumber"],
            authentication_method=AuthenticationMethod.TOKEN,
            status=SessionStatus.AUTHENTICATING,
            challenge=challenge,
            challenge_timestamp=challenge_timestamp,
            operation_token=auth_response["authenticationToken"]["token"],
            operation_token_expires_at=datetime.fromisoformat(
                auth_response["authenticationToken"]["validUntil"].replace('Z', '+00:00')
            )
        )
        
        self.db_session.add(session)
        await self.db_session.commit()
        
        return session
    
    async def check_authentication_status(self, session: KSeFSession) -> KSeFSession:
        """
        Check the status of an ongoing authentication operation.
        
        Args:
            session: KSeFSession to check status for
            
        Returns:
            Updated KSeFSession object
        """
        if not session.operation_token:
            raise KSeFAuthenticationError("No operation token available")
        
        async with httpx.AsyncClient() as client:
            try:
                headers = {"Authorization": f"Bearer {session.operation_token}"}
                response = await client.get(
                    f"{self.base_url}/api/v2/auth/status/{session.reference_number}",
                    headers=headers
                )
                response.raise_for_status()
                
                data = response.json()
                status_code = data["status"]["code"]
                
                if status_code == 200:
                    # Authentication successful
                    session.status = SessionStatus.AUTHENTICATED
                    session.authenticated_at = datetime.now(timezone.utc)
                elif status_code == 400:
                    # Authentication failed
                    session.status = SessionStatus.FAILED
                    session.error_message = data["status"].get("description", "Authentication failed")
                    if "details" in data["status"]:
                        session.error_details = data["status"]["details"]
                # Status 100 means still in progress, no update needed
                
                await self.db_session.commit()
                return session
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to check authentication status: {e}")
    
    async def redeem_tokens(self, session: KSeFSession) -> KSeFSession:
        """
        Redeem access and refresh tokens after successful authentication.
        
        Args:
            session: Authenticated KSeFSession
            
        Returns:
            Updated KSeFSession with access and refresh tokens
        """
        if session.status != SessionStatus.AUTHENTICATED:
            raise KSeFAuthenticationError("Session must be authenticated to redeem tokens")
        
        if not session.operation_token:
            raise KSeFAuthenticationError("No operation token available")
        
        async with httpx.AsyncClient() as client:
            try:
                headers = {"Authorization": f"Bearer {session.operation_token}"}
                response = await client.post(
                    f"{self.base_url}/api/v2/auth/token/redeem",
                    headers=headers
                )
                response.raise_for_status()
                
                data = response.json()
                
                # Update session with tokens
                session.access_token = data["accessToken"]["token"]
                session.access_token_expires_at = datetime.fromisoformat(
                    data["accessToken"]["validUntil"].replace('Z', '+00:00')
                )
                session.refresh_token = data["refreshToken"]["token"]
                session.refresh_token_expires_at = datetime.fromisoformat(
                    data["refreshToken"]["validUntil"].replace('Z', '+00:00')
                )
                session.status = SessionStatus.ACTIVE
                
                await self.db_session.commit()
                return session
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to redeem tokens: {e}")
    
    async def refresh_access_token(self, session: KSeFSession) -> KSeFSession:
        """
        Refresh access token using refresh token.
        
        Args:
            session: KSeFSession with valid refresh token
            
        Returns:
            Updated KSeFSession with new access token
        """
        if not session.refresh_token:
            raise KSeFAuthenticationError("No refresh token available")
        
        if session.refresh_token_expires_at and session.refresh_token_expires_at <= datetime.now(timezone.utc):
            raise KSeFAuthenticationError("Refresh token has expired")
        
        async with httpx.AsyncClient() as client:
            try:
                headers = {"Authorization": f"Bearer {session.refresh_token}"}
                response = await client.post(
                    f"{self.base_url}/api/v2/auth/token/refresh",
                    headers=headers
                )
                response.raise_for_status()
                
                data = response.json()
                
                # Update session with new access token
                session.access_token = data["accessToken"]["token"]
                session.access_token_expires_at = datetime.fromisoformat(
                    data["accessToken"]["validUntil"].replace('Z', '+00:00')
                )
                session.last_token_refresh = datetime.now(timezone.utc)
                
                await self.db_session.commit()
                return session
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to refresh access token: {e}")
    
    async def _get_encryption_public_key(self) -> rsa.RSAPublicKey:
        """Get the public key for KSeF token encryption."""
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(f"{self.base_url}/api/v2/security/public-key-certificates")
                response.raise_for_status()
                
                data = response.json()
                
                # Find the key for KSeF token encryption
                for cert in data.get("certificates", []):
                    if cert.get("usage") == "KsefTokenEncryption":
                        cert_pem = cert["certificate"]
                        # Extract public key from certificate
                        public_key = load_pem_public_key(cert_pem.encode())
                        if isinstance(public_key, rsa.RSAPublicKey):
                            return public_key
                
                raise KSeFAuthenticationError("No suitable encryption public key found")
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to get public key: {e}")
    
    async def _encrypt_token_with_timestamp(
        self, 
        token: str, 
        timestamp: datetime, 
        public_key: rsa.RSAPublicKey
    ) -> str:
        """
        Encrypt KSeF token with timestamp using RSA-OAEP.
        
        Args:
            token: KSeF token to encrypt
            timestamp: Challenge timestamp
            public_key: RSA public key for encryption
            
        Returns:
            Base64 encoded encrypted data
        """
        # Convert timestamp to Unix timestamp in milliseconds
        timestamp_ms = int(timestamp.timestamp() * 1000)
        
        # Create token|timestamp format
        token_with_timestamp = f"{token}|{timestamp_ms}"
        
        # Encrypt using RSA-OAEP with SHA-256
        encrypted_data = public_key.encrypt(
            token_with_timestamp.encode('utf-8'),
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        # Return base64 encoded result
        return base64.b64encode(encrypted_data).decode('utf-8')
    
    async def _send_token_authentication_request(
        self,
        challenge: str,
        context_identifier_type: str,
        context_identifier_value: str,
        encrypted_token: str
    ) -> Dict:
        """Send token authentication request to KSeF API."""
        async with httpx.AsyncClient() as client:
            try:
                payload = {
                    "challenge": challenge,
                    "contextIdentifier": {
                        "type": context_identifier_type,
                        "value": context_identifier_value
                    },
                    "encryptedToken": encrypted_token
                }
                
                response = await client.post(
                    f"{self.base_url}/api/v2/auth/ksef-token",
                    json=payload
                )
                response.raise_for_status()
                
                return response.json()
                
            except httpx.HTTPError as e:
                raise KSeFAuthenticationError(f"Failed to send authentication request: {e}")
