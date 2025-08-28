"""
Encryption service for KSeF interactive sessions.

Handles AES-256-CBC encryption for invoice content and RSA encryption for symmetric keys.
"""

import base64
import hashlib
import secrets
from typing import Tuple, Optional

from cryptography.hazmat.primitives import hashes, padding, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding as asym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

from ..core.exceptions import EncryptionError


class EncryptionService:
    """Service for handling encryption operations for KSeF interactive sessions."""
    
    def __init__(self):
        """Initialize the encryption service."""
        self.backend = default_backend()
    
    def generate_symmetric_key(self) -> bytes:
        """
        Generate a random 256-bit (32-byte) symmetric key for AES encryption.
        
        Returns:
            bytes: 32-byte symmetric key
        """
        return secrets.token_bytes(32)
    
    def generate_initialization_vector(self) -> bytes:
        """
        Generate a random 128-bit (16-byte) initialization vector for AES-CBC.
        
        Returns:
            bytes: 16-byte initialization vector
        """
        return secrets.token_bytes(16)
    
    def encrypt_with_aes_cbc(
        self,
        data: bytes,
        key: bytes,
        iv: bytes
    ) -> bytes:
        """
        Encrypt data using AES-256-CBC with PKCS#7 padding.
        
        Args:
            data: Data to encrypt
            key: 32-byte AES key
            iv: 16-byte initialization vector
            
        Returns:
            bytes: Encrypted data
            
        Raises:
            EncryptionError: If encryption fails
        """
        try:
            # Create cipher
            cipher = Cipher(
                algorithms.AES(key),
                modes.CBC(iv),
                backend=self.backend
            )
            encryptor = cipher.encryptor()
            
            # Apply PKCS#7 padding
            padder = padding.PKCS7(128).padder()
            padded_data = padder.update(data) + padder.finalize()
            
            # Encrypt
            encrypted_data = encryptor.update(padded_data) + encryptor.finalize()
            
            return encrypted_data
            
        except Exception as e:
            raise EncryptionError(f"AES encryption failed: {str(e)}") from e
    
    def decrypt_with_aes_cbc(
        self,
        encrypted_data: bytes,
        key: bytes,
        iv: bytes
    ) -> bytes:
        """
        Decrypt data using AES-256-CBC with PKCS#7 padding.
        
        Args:
            encrypted_data: Data to decrypt
            key: 32-byte AES key
            iv: 16-byte initialization vector
            
        Returns:
            bytes: Decrypted data
            
        Raises:
            EncryptionError: If decryption fails
        """
        try:
            # Create cipher
            cipher = Cipher(
                algorithms.AES(key),
                modes.CBC(iv),
                backend=self.backend
            )
            decryptor = cipher.decryptor()
            
            # Decrypt
            padded_data = decryptor.update(encrypted_data) + decryptor.finalize()
            
            # Remove PKCS#7 padding
            unpadder = padding.PKCS7(128).unpadder()
            data = unpadder.update(padded_data) + unpadder.finalize()
            
            return data
            
        except Exception as e:
            raise EncryptionError(f"AES decryption failed: {str(e)}") from e
    
    def encrypt_with_rsa_oaep(
        self,
        data: bytes,
        public_key_pem: str
    ) -> bytes:
        """
        Encrypt data using RSA-OAEP with SHA-256.
        
        Args:
            data: Data to encrypt (typically a symmetric key)
            public_key_pem: RSA public key in PEM format
            
        Returns:
            bytes: Encrypted data
            
        Raises:
            EncryptionError: If encryption fails
        """
        try:
            # Load public key
            public_key = serialization.load_pem_public_key(
                public_key_pem.encode('utf-8'),
                backend=self.backend
            )
            
            # Encrypt using RSA-OAEP with SHA-256
            encrypted_data = public_key.encrypt(
                data,
                asym_padding.OAEP(
                    mgf=asym_padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            
            return encrypted_data
            
        except Exception as e:
            raise EncryptionError(f"RSA encryption failed: {str(e)}") from e
    
    def calculate_sha256_hash(self, data: bytes) -> str:
        """
        Calculate SHA-256 hash of data and return as Base64 string.
        
        Args:
            data: Data to hash
            
        Returns:
            str: Base64-encoded SHA-256 hash
        """
        hash_obj = hashlib.sha256(data)
        return base64.b64encode(hash_obj.digest()).decode('utf-8')
    
    def encode_base64(self, data: bytes) -> str:
        """
        Encode data as Base64 string.
        
        Args:
            data: Data to encode
            
        Returns:
            str: Base64-encoded string
        """
        return base64.b64encode(data).decode('utf-8')
    
    def decode_base64(self, data: str) -> bytes:
        """
        Decode Base64 string to bytes.
        
        Args:
            data: Base64-encoded string
            
        Returns:
            bytes: Decoded data
            
        Raises:
            EncryptionError: If decoding fails
        """
        try:
            return base64.b64decode(data)
        except Exception as e:
            raise EncryptionError(f"Base64 decoding failed: {str(e)}") from e
    
    def encrypt_invoice_content(
        self,
        invoice_xml: str,
        symmetric_key: bytes,
        iv: bytes
    ) -> Tuple[str, str, int, str, int]:
        """
        Encrypt invoice XML content for KSeF submission.
        
        Args:
            invoice_xml: Invoice XML content as string
            symmetric_key: 32-byte AES key
            iv: 16-byte initialization vector
            
        Returns:
            Tuple containing:
            - invoice_hash: SHA-256 hash of original invoice (Base64)
            - encrypted_content: Encrypted invoice content (Base64)
            - invoice_size: Size of original invoice in bytes
            - encrypted_hash: SHA-256 hash of encrypted invoice (Base64)
            - encrypted_size: Size of encrypted invoice in bytes
            
        Raises:
            EncryptionError: If encryption fails
        """
        try:
            # Convert XML to bytes
            invoice_bytes = invoice_xml.encode('utf-8')
            
            # Calculate original hash and size
            invoice_hash = self.calculate_sha256_hash(invoice_bytes)
            invoice_size = len(invoice_bytes)
            
            # Encrypt the content
            encrypted_bytes = self.encrypt_with_aes_cbc(
                invoice_bytes,
                symmetric_key,
                iv
            )
            
            # Calculate encrypted hash and size
            encrypted_hash = self.calculate_sha256_hash(encrypted_bytes)
            encrypted_size = len(encrypted_bytes)
            
            # Encode encrypted content as Base64
            encrypted_content = self.encode_base64(encrypted_bytes)
            
            return (
                invoice_hash,
                encrypted_content,
                invoice_size,
                encrypted_hash,
                encrypted_size
            )
            
        except Exception as e:
            raise EncryptionError(f"Invoice encryption failed: {str(e)}") from e
    
    def prepare_session_encryption(
        self,
        ksef_public_key_pem: str
    ) -> Tuple[bytes, bytes, str, str]:
        """
        Prepare encryption materials for opening an interactive session.
        
        Args:
            ksef_public_key_pem: KSeF public key in PEM format
            
        Returns:
            Tuple containing:
            - symmetric_key: Generated symmetric key (raw bytes)
            - iv: Generated initialization vector (raw bytes)
            - encrypted_symmetric_key: RSA-encrypted symmetric key (Base64)
            - iv_base64: Initialization vector (Base64)
            
        Raises:
            EncryptionError: If encryption preparation fails
        """
        try:
            # Generate symmetric key and IV
            symmetric_key = self.generate_symmetric_key()
            iv = self.generate_initialization_vector()
            
            # Encrypt symmetric key with KSeF public key
            encrypted_key_bytes = self.encrypt_with_rsa_oaep(
                symmetric_key,
                ksef_public_key_pem
            )
            
            # Encode as Base64
            encrypted_symmetric_key = self.encode_base64(encrypted_key_bytes)
            iv_base64 = self.encode_base64(iv)
            
            return (
                symmetric_key,
                iv,
                encrypted_symmetric_key,
                iv_base64
            )
            
        except Exception as e:
            raise EncryptionError(f"Session encryption preparation failed: {str(e)}") from e
