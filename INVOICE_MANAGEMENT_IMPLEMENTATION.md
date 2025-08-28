# Invoice Management System Implementation

## Overview

The Invoice Management System has been successfully implemented as part of the Infirma KSeF accounting application. This system provides comprehensive functionality for querying, retrieving, parsing, and managing invoices through the KSeF (Krajowy System e-Faktur) API.

## Architecture

### Core Components

1. **Invoice Service** (`infirma_ksef/services/invoice_service.py`)
   - Handles all KSeF API interactions for invoice operations
   - Provides invoice querying, retrieval, and parsing functionality
   - Manages local database storage and retrieval

2. **Invoice API** (`infirma_ksef/api/invoices.py`)
   - REST API endpoints for invoice management
   - Request/response validation using Pydantic models
   - Error handling and HTTP status code management

3. **Database Models** (`infirma_ksef/models/invoice.py`)
   - Invoice and InvoiceItem models with comprehensive fields
   - Support for both sales and purchase invoices
   - KSeF-specific metadata and XML content storage

## Key Features

### 1. Invoice Querying
- **Endpoint**: `POST /api/invoices/query`
- **Functionality**: Query invoices from KSeF API with flexible filtering
- **Filters Supported**:
  - Date ranges (issue, invoicing, acquisition, hidden dates)
  - KSeF number and invoice number
  - Seller and buyer identifiers
  - Amount ranges (gross, net, VAT)
  - Subject types (Subject1, Subject2, Subject3, SubjectAuthorized)
- **Pagination**: Configurable page size and offset

### 2. Invoice Retrieval
- **Endpoint**: `POST /api/invoices/retrieve`
- **Functionality**: Retrieve full XML content by KSeF number
- **Features**:
  - Direct KSeF API integration
  - Optional local database storage
  - XML content parsing and validation

### 3. Secure Invoice Download
- **Endpoint**: `POST /api/invoices/download`
- **Functionality**: Download invoices with metadata verification
- **Security**: Requires both KSeF number and invoice metadata for verification

### 4. Local Invoice Management
- **Endpoints**:
  - `GET /api/invoices/local` - List local invoices with filtering
  - `GET /api/invoices/local/{id}` - Get specific invoice details
  - `GET /api/invoices/local/{id}/xml` - Get invoice XML content
- **Features**:
  - Advanced filtering by type, status, date ranges
  - Pagination support
  - Full invoice metadata access

## Technical Implementation

### Service Layer (`InvoiceService`)

```python
class InvoiceService:
    async def query_invoices(self, session, subject_type, date_from, date_to, **filters)
    async def get_invoice_by_ksef_number(self, session, ksef_number)
    async def download_invoice_with_metadata(self, session, ksef_number, metadata)
    def parse_invoice_xml(self, xml_content)
    async def store_invoice(self, db, invoice_data, ksef_number, xml_content)
    async def get_local_invoices(self, db, **filters)
```

### API Layer Features

1. **Request Validation**: Comprehensive Pydantic models for all endpoints
2. **Error Handling**: Proper HTTP status codes and error messages
3. **Authentication Integration**: Uses KSeF session tokens for API access
4. **Database Integration**: Automatic session and database dependency injection

### Database Schema

The Invoice model includes:
- **Basic Information**: Invoice number, KSeF number, type, status
- **Dates**: Issue date, sale date, due date
- **Parties**: Seller and buyer information (name, NIP, address)
- **Financial Data**: Net, VAT, and gross amounts with currency
- **KSeF Integration**: Reference numbers, UPO numbers, XML content
- **Metadata**: Additional invoice metadata and processing information

## Integration Points

### 1. Authentication System
- Requires active KSeF session with valid access token
- Automatic token validation and error handling
- Session status verification before API calls

### 2. Database Layer
- Async SQLAlchemy integration
- Automatic transaction management
- Relationship mapping with invoice items

### 3. KSeF API Integration
- Full compliance with KSeF API v2 specification
- Proper header management and authentication
- Error handling for API failures

## Testing

### Unit Tests (`tests/test_invoice_service.py`)
- **Coverage**: 79% of invoice service code
- **Test Cases**: 10 comprehensive test scenarios
- **Mocking**: Proper async mocking for HTTP clients and database operations

### Integration Tests (`tests/test_integration_invoices.py`)
- **API Testing**: Full endpoint testing with FastAPI TestClient
- **Error Scenarios**: Comprehensive error handling validation
- **Mock Integration**: Database and service layer mocking

## API Documentation

### Request/Response Models

1. **InvoiceQueryRequest**: Flexible query parameters with validation
2. **InvoiceRetrievalRequest**: KSeF number and storage options
3. **InvoiceDownloadRequest**: Secure download with metadata verification
4. **LocalInvoiceResponse**: Comprehensive invoice data representation

### Error Handling

- **400 Bad Request**: Invalid request data or KSeF API errors
- **404 Not Found**: Session or invoice not found
- **422 Unprocessable Entity**: Validation errors
- **500 Internal Server Error**: Unexpected server errors

## Configuration

The system uses environment-based configuration:
- **KSeF API URLs**: Separate test and production endpoints
- **Database Settings**: Async SQLAlchemy configuration
- **Authentication**: Token management and encryption settings

## Security Features

1. **Token-Based Authentication**: Secure KSeF session token validation
2. **Metadata Verification**: Additional security layer for invoice downloads
3. **Input Validation**: Comprehensive request validation using Pydantic
4. **Error Sanitization**: Safe error messages without sensitive data exposure

## Performance Considerations

1. **Async Operations**: Full async/await pattern for non-blocking operations
2. **Database Optimization**: Efficient queries with proper indexing
3. **Pagination**: Configurable page sizes to manage large datasets
4. **Connection Pooling**: Async HTTP client with connection reuse

## Future Enhancements

1. **Enhanced XML Parsing**: More comprehensive KSeF XML schema parsing
2. **Bulk Operations**: Batch invoice processing capabilities
3. **Caching**: Redis integration for frequently accessed invoices
4. **Audit Trail**: Comprehensive logging and audit functionality
5. **Export Features**: PDF and Excel export capabilities

## Usage Examples

### Query Invoices
```python
# Query purchase invoices for January 2024
response = await client.post("/api/invoices/query", json={
    "session_id": "session-123",
    "subject_type": "Subject1",
    "date_from": "2024-01-01",
    "date_to": "2024-01-31",
    "invoice_type": "purchase"
})
```

### Retrieve Invoice
```python
# Retrieve and store invoice locally
response = await client.post("/api/invoices/retrieve", json={
    "session_id": "session-123",
    "ksef_number": "1234567890123456789012345678901234567890",
    "store_locally": True,
    "invoice_type": "purchase"
})
```

### Get Local Invoices
```python
# Get local invoices with filtering
response = await client.get("/api/invoices/local", params={
    "invoice_type": "sales",
    "status": "accepted",
    "limit": 50
})
```

## Conclusion

The Invoice Management System provides a robust, secure, and scalable foundation for managing invoices within the KSeF ecosystem. The implementation follows best practices for async Python development, provides comprehensive API coverage, and includes proper testing and error handling.

The system is ready for production use and can be extended with additional features as business requirements evolve.
