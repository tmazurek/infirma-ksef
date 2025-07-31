"""
Application configuration management.
"""

from functools import lru_cache
from typing import Optional

from pydantic import Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application
    app_name: str = "Infirma KSeF"
    app_version: str = "0.1.0"
    debug: bool = False
    
    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://user:password@localhost/infirma_ksef",
        description="Database connection URL"
    )
    
    # KSeF API Configuration
    ksef_api_base_url: str = Field(
        default="https://ksef-api.mf.gov.pl",
        description="KSeF API base URL (production)"
    )
    ksef_test_api_base_url: str = Field(
        default="https://ksef-test.mf.gov.pl",
        description="KSeF API base URL (test environment)"
    )
    ksef_use_test_environment: bool = Field(
        default=True,
        description="Use test environment for KSeF API"
    )
    
    # Security
    secret_key: str = Field(
        default="your-secret-key-change-in-production",
        description="Secret key for JWT token generation"
    )
    access_token_expire_minutes: int = Field(
        default=30,
        description="Access token expiration time in minutes"
    )
    
    # Encryption
    ksef_public_key_path: Optional[str] = Field(
        default=None,
        description="Path to KSeF public key for encryption"
    )
    
    # Logging
    log_level: str = Field(
        default="INFO",
        description="Logging level"
    )
    log_format: str = Field(
        default="json",
        description="Log format: json or text"
    )
    
    # API Rate Limiting
    ksef_api_rate_limit: int = Field(
        default=100,
        description="KSeF API rate limit per minute"
    )
    
    # Polish Tax Configuration
    vat_rates: dict = Field(
        default={
            "standard": 0.23,
            "reduced": 0.08,
            "super_reduced": 0.05,
            "zero": 0.00
        },
        description="VAT rates for Poland"
    )
    
    # ZUS Thresholds (2025 values - update annually)
    zus_health_insurance_thresholds: dict = Field(
        default={
            "threshold_1": 60000,  # PLN
            "threshold_2": 300000,  # PLN
            "base_amount_1": 4161.00,  # PLN monthly
            "base_amount_2": 12483.00,  # PLN monthly
            "base_amount_3": 20805.00,  # PLN monthly
            "rate": 0.09  # 9%
        },
        description="ZUS health insurance thresholds and rates"
    )
    
    @validator("log_level")
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v.upper()
    
    @validator("log_format")
    def validate_log_format(cls, v):
        """Validate log format."""
        valid_formats = ["json", "text"]
        if v.lower() not in valid_formats:
            raise ValueError(f"Log format must be one of: {valid_formats}")
        return v.lower()
    
    @property
    def ksef_api_url(self) -> str:
        """Get the appropriate KSeF API URL based on environment setting."""
        return (
            self.ksef_test_api_base_url 
            if self.ksef_use_test_environment 
            else self.ksef_api_base_url
        )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()
