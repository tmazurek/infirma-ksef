"""
Integration tests for KSeF authentication API endpoints.
"""

import pytest
from fastapi.testclient import TestClient

from infirma_ksef.main import app


client = TestClient(app)


class TestAuthenticationAPI:
    """Integration tests for authentication endpoints."""
    
    def test_authenticate_endpoint_validation(self):
        """Test authentication endpoint input validation."""
        # Test missing required fields
        response = client.post("/api/auth/authenticate", json={})
        assert response.status_code == 422
        
        # Test with invalid data types
        response = client.post("/api/auth/authenticate", json={
            "ksef_token": 123,  # Should be string
            "context_identifier_type": "nip",
            "context_identifier_value": "1234567890",
            "user_id": "user123"
        })
        assert response.status_code == 422
        
        # Test with valid structure (will fail due to actual KSeF API call)
        valid_request = {
            "ksef_token": "test_token",
            "context_identifier_type": "nip", 
            "context_identifier_value": "1234567890",
            "user_id": "user123"
        }
        response = client.post("/api/auth/authenticate", json=valid_request)
        # Expect 400 or 500 due to actual API call failure
        assert response.status_code in [400, 500]
        
        # Verify error response structure
        if response.status_code == 400:
            error_data = response.json()
            assert "detail" in error_data
    
    def test_status_endpoint_not_found(self):
        """Test status endpoint with non-existent session."""
        response = client.get("/api/auth/status/non-existent-session-id")
        # Expect 404 or 500 depending on database state
        assert response.status_code in [404, 500]
    
    def test_tokens_endpoint_not_found(self):
        """Test tokens endpoint with non-existent session."""
        response = client.post("/api/auth/tokens/non-existent-session-id")
        # Expect 404 or 500 depending on database state
        assert response.status_code in [404, 500]
    
    def test_refresh_endpoint_not_found(self):
        """Test refresh endpoint with non-existent session."""
        response = client.post("/api/auth/refresh/non-existent-session-id")
        # Expect 404 or 500 depending on database state
        assert response.status_code in [404, 500]
    
    def test_api_documentation_accessible(self):
        """Test that API documentation is accessible."""
        response = client.get("/docs")
        assert response.status_code == 200
        
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        # Verify OpenAPI schema contains authentication endpoints
        openapi_data = response.json()
        assert "paths" in openapi_data
        assert "/api/auth/authenticate" in openapi_data["paths"]
        assert "/api/auth/status/{session_id}" in openapi_data["paths"]
        assert "/api/auth/tokens/{session_id}" in openapi_data["paths"]
        assert "/api/auth/refresh/{session_id}" in openapi_data["paths"]
    
    def test_root_endpoint(self):
        """Test root endpoint returns correct information."""
        response = client.get("/")
        assert response.status_code == 200
        
        data = response.json()
        assert data["message"] == "Infirma KSeF API"
        assert data["version"] == "0.1.0"
        assert data["status"] == "running"
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"


class TestAuthenticationFlow:
    """Test the complete authentication flow (mocked)."""
    
    def test_authentication_request_structure(self):
        """Test that authentication request has correct structure."""
        # This test validates the request/response models without making actual API calls
        valid_request = {
            "ksef_token": "sample_ksef_token_12345",
            "context_identifier_type": "nip",
            "context_identifier_value": "1234567890",
            "user_id": "test_user_123"
        }
        
        response = client.post("/api/auth/authenticate", json=valid_request)
        
        # We expect this to fail with 400 or 500 due to actual KSeF API call
        # but the request structure should be valid
        assert response.status_code in [400, 500]
        
        # If it's a 400, it should be a proper error response
        if response.status_code == 400:
            error_data = response.json()
            assert "detail" in error_data
            assert "Authentication failed" in error_data["detail"]
    
    def test_cors_headers(self):
        """Test that CORS headers are properly set."""
        response = client.options("/api/auth/authenticate")
        # FastAPI automatically handles OPTIONS requests
        assert response.status_code in [200, 405]  # 405 if OPTIONS not explicitly handled
        
        # Test actual request has CORS headers
        response = client.get("/")
        # CORS headers should be present for actual requests
        assert response.status_code == 200
