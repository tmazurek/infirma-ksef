"""
Tests for the encryption service.
"""

import base64
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from infirma_ksef.services.encryption_service import EncryptionService
from infirma_ksef.core.exceptions import EncryptionError


class TestEncryptionService:
    """Test cases for EncryptionService."""
    
    @pytest.fixture
    def encryption_service(self):
        """Create encryption service instance."""
        return EncryptionService()
    
    @pytest.fixture
    def sample_rsa_key_pair(self):
        """Generate a sample RSA key pair for testing."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048
        )
        
        public_key_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
        
        return private_key, public_key_pem
    
    @pytest.fixture
    def sample_invoice_xml(self):
        """Sample invoice XML content."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2023/06/29/12648/">
    <Naglowek>
        <KodFormularza kodSystemowy="FA (2)" wersjaSchemy="1-0E">FA</KodFormularza>
        <WariantFormularza>2</WariantFormularza>
        <DataWytworzeniaFa>2024-01-15T10:30:00Z</DataWytworzeniaFa>
        <SystemInfo>Test System</SystemInfo>
    </Naglowek>
    <Podmiot1>
        <DaneIdentyfikacyjne>
            <NIP>1234567890</NIP>
            <Nazwa>Test Company</Nazwa>
        </DaneIdentyfikacyjne>
    </Podmiot1>
    <Fa>
        <P_1>2024-01-15</P_1>
        <P_2A>FV/001/2024</P_2A>
        <P_13_1>1000.00</P_13_1>
        <P_14_1>230.00</P_14_1>
        <P_15>1230.00</P_15>
    </Fa>
</Faktura>"""
    
    def test_generate_symmetric_key(self, encryption_service):
        """Test symmetric key generation."""
        key = encryption_service.generate_symmetric_key()
        
        assert isinstance(key, bytes)
        assert len(key) == 32  # 256 bits
        
        # Generate another key to ensure randomness
        key2 = encryption_service.generate_symmetric_key()
        assert key != key2
    
    def test_generate_initialization_vector(self, encryption_service):
        """Test initialization vector generation."""
        iv = encryption_service.generate_initialization_vector()
        
        assert isinstance(iv, bytes)
        assert len(iv) == 16  # 128 bits
        
        # Generate another IV to ensure randomness
        iv2 = encryption_service.generate_initialization_vector()
        assert iv != iv2
    
    def test_aes_cbc_encryption_decryption(self, encryption_service):
        """Test AES-256-CBC encryption and decryption."""
        # Test data
        original_data = b"This is a test message for AES encryption."
        key = encryption_service.generate_symmetric_key()
        iv = encryption_service.generate_initialization_vector()
        
        # Encrypt
        encrypted_data = encryption_service.encrypt_with_aes_cbc(
            original_data, key, iv
        )
        
        assert isinstance(encrypted_data, bytes)
        assert encrypted_data != original_data
        assert len(encrypted_data) >= len(original_data)  # Due to padding
        
        # Decrypt
        decrypted_data = encryption_service.decrypt_with_aes_cbc(
            encrypted_data, key, iv
        )
        
        assert decrypted_data == original_data
    
    def test_aes_cbc_with_different_keys(self, encryption_service):
        """Test that different keys produce different results."""
        original_data = b"Test message"
        key1 = encryption_service.generate_symmetric_key()
        key2 = encryption_service.generate_symmetric_key()
        iv = encryption_service.generate_initialization_vector()
        
        encrypted1 = encryption_service.encrypt_with_aes_cbc(original_data, key1, iv)
        encrypted2 = encryption_service.encrypt_with_aes_cbc(original_data, key2, iv)
        
        assert encrypted1 != encrypted2
    
    def test_rsa_oaep_encryption(self, encryption_service, sample_rsa_key_pair):
        """Test RSA-OAEP encryption."""
        private_key, public_key_pem = sample_rsa_key_pair
        
        # Test data (symmetric key)
        symmetric_key = encryption_service.generate_symmetric_key()
        
        # Encrypt
        encrypted_data = encryption_service.encrypt_with_rsa_oaep(
            symmetric_key, public_key_pem
        )
        
        assert isinstance(encrypted_data, bytes)
        assert encrypted_data != symmetric_key
        assert len(encrypted_data) == 256  # 2048-bit key produces 256-byte output
    
    def test_sha256_hash_calculation(self, encryption_service):
        """Test SHA-256 hash calculation."""
        test_data = b"Test data for hashing"
        
        hash_result = encryption_service.calculate_sha256_hash(test_data)
        
        assert isinstance(hash_result, str)
        # SHA-256 produces 32 bytes, Base64 encoded should be 44 characters
        assert len(hash_result) == 44
        assert hash_result.endswith('=') or hash_result.endswith('==') or not hash_result.endswith('=')
        
        # Same data should produce same hash
        hash_result2 = encryption_service.calculate_sha256_hash(test_data)
        assert hash_result == hash_result2
        
        # Different data should produce different hash
        hash_result3 = encryption_service.calculate_sha256_hash(b"Different data")
        assert hash_result != hash_result3
    
    def test_base64_encoding_decoding(self, encryption_service):
        """Test Base64 encoding and decoding."""
        test_data = b"Test data for Base64 encoding"
        
        # Encode
        encoded = encryption_service.encode_base64(test_data)
        assert isinstance(encoded, str)
        
        # Decode
        decoded = encryption_service.decode_base64(encoded)
        assert decoded == test_data
    
    def test_base64_decoding_invalid_data(self, encryption_service):
        """Test Base64 decoding with invalid data."""
        with pytest.raises(EncryptionError):
            encryption_service.decode_base64("Invalid Base64 data!!!")
    
    def test_encrypt_invoice_content(self, encryption_service, sample_invoice_xml):
        """Test invoice content encryption."""
        symmetric_key = encryption_service.generate_symmetric_key()
        iv = encryption_service.generate_initialization_vector()
        
        result = encryption_service.encrypt_invoice_content(
            sample_invoice_xml, symmetric_key, iv
        )
        
        invoice_hash, encrypted_content, invoice_size, encrypted_hash, encrypted_size = result
        
        # Verify return types and values
        assert isinstance(invoice_hash, str)
        assert isinstance(encrypted_content, str)
        assert isinstance(invoice_size, int)
        assert isinstance(encrypted_hash, str)
        assert isinstance(encrypted_size, int)
        
        # Verify sizes
        assert invoice_size == len(sample_invoice_xml.encode('utf-8'))
        assert encrypted_size > invoice_size  # Due to padding
        
        # Verify hashes are different
        assert invoice_hash != encrypted_hash
        
        # Verify encrypted content is Base64
        try:
            base64.b64decode(encrypted_content)
        except Exception:
            pytest.fail("Encrypted content is not valid Base64")
    
    def test_prepare_session_encryption(self, encryption_service, sample_rsa_key_pair):
        """Test session encryption preparation."""
        private_key, public_key_pem = sample_rsa_key_pair
        
        result = encryption_service.prepare_session_encryption(public_key_pem)
        
        symmetric_key, iv, encrypted_symmetric_key, iv_base64 = result
        
        # Verify return types
        assert isinstance(symmetric_key, bytes)
        assert isinstance(iv, bytes)
        assert isinstance(encrypted_symmetric_key, str)
        assert isinstance(iv_base64, str)
        
        # Verify sizes
        assert len(symmetric_key) == 32
        assert len(iv) == 16
        
        # Verify Base64 encoding
        try:
            base64.b64decode(encrypted_symmetric_key)
            base64.b64decode(iv_base64)
        except Exception:
            pytest.fail("Encrypted key or IV is not valid Base64")
        
        # Verify IV decoding
        decoded_iv = base64.b64decode(iv_base64)
        assert decoded_iv == iv
    
    def test_encryption_error_handling(self, encryption_service):
        """Test encryption error handling."""
        # Test with invalid key size
        with pytest.raises(EncryptionError):
            encryption_service.encrypt_with_aes_cbc(
                b"test data",
                b"short_key",  # Invalid key size
                b"1234567890123456"
            )
        
        # Test with invalid IV size
        with pytest.raises(EncryptionError):
            encryption_service.encrypt_with_aes_cbc(
                b"test data",
                b"12345678901234567890123456789012",  # 32 bytes
                b"short_iv"  # Invalid IV size
            )
        
        # Test with invalid RSA public key
        with pytest.raises(EncryptionError):
            encryption_service.encrypt_with_rsa_oaep(
                b"test data",
                "invalid_public_key"
            )
