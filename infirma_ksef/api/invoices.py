"""
Invoice Management API endpoints.

This module provides REST API endpoints for invoice querying, retrieval,
and management operations.
"""

from datetime import date
from decimal import Decimal
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from infirma_ksef.core.database import get_db_session
from infirma_ksef.models.invoice import Invoice, InvoiceType, InvoiceStatus
from infirma_ksef.models.ksef_session import KSeFSession
from infirma_ksef.services.invoice_service import InvoiceService, KSeFInvoiceError
from sqlalchemy import select


router = APIRouter()
invoice_service = InvoiceService()


# Pydantic models for request/response validation

class InvoiceQueryRequest(BaseModel):
    """Request model for invoice querying."""
    session_id: str = Field(..., description="KSeF session ID")
    subject_type: str = Field(..., description="Subject type (Subject1, Subject2, Subject3, SubjectAuthorized)")
    date_from: date = Field(..., description="Start date for query")
    date_to: date = Field(..., description="End date for query")
    date_type: str = Field(default="Issue", description="Date type (Issue, Invoicing, Acquisition, Hidden)")
    page_offset: int = Field(default=0, ge=0, description="Page offset for pagination")
    page_size: int = Field(default=10, ge=1, le=100, description="Number of results per page")
    ksef_number: Optional[str] = Field(None, description="Optional KSeF number filter")
    invoice_number: Optional[str] = Field(None, description="Optional invoice number filter")
    seller_identifier: Optional[str] = Field(None, description="Optional seller identifier filter")
    buyer_identifier: Optional[str] = Field(None, description="Optional buyer identifier filter")
    amount_from: Optional[Decimal] = Field(None, description="Optional minimum amount filter")
    amount_to: Optional[Decimal] = Field(None, description="Optional maximum amount filter")
    amount_type: Optional[str] = Field(None, description="Optional amount type (Brutto, Netto, Vat)")


class InvoiceQueryResponse(BaseModel):
    """Response model for invoice querying."""
    invoices: List[Dict[str, Any]] = Field(..., description="List of invoice metadata")
    total_count: int = Field(..., description="Total number of invoices matching criteria")
    page_offset: int = Field(..., description="Current page offset")
    page_size: int = Field(..., description="Current page size")
    has_more: bool = Field(..., description="Whether there are more results available")


class InvoiceRetrievalRequest(BaseModel):
    """Request model for invoice retrieval."""
    session_id: str = Field(..., description="KSeF session ID")
    ksef_number: str = Field(..., description="KSeF number of the invoice")
    store_locally: bool = Field(default=True, description="Whether to store invoice in local database")
    invoice_type: InvoiceType = Field(default=InvoiceType.PURCHASE, description="Type of invoice")


class InvoiceRetrievalResponse(BaseModel):
    """Response model for invoice retrieval."""
    ksef_number: str = Field(..., description="KSeF number of the invoice")
    xml_content: str = Field(..., description="XML content of the invoice")
    stored_locally: bool = Field(..., description="Whether invoice was stored in local database")
    local_invoice_id: Optional[str] = Field(None, description="Local database ID if stored")


class InvoiceDownloadRequest(BaseModel):
    """Request model for invoice download with metadata verification."""
    session_id: str = Field(..., description="KSeF session ID")
    ksef_number: str = Field(..., description="KSeF number of the invoice")
    invoice_metadata: Dict[str, Any] = Field(..., description="Invoice metadata for verification")
    store_locally: bool = Field(default=True, description="Whether to store invoice in local database")
    invoice_type: InvoiceType = Field(default=InvoiceType.PURCHASE, description="Type of invoice")


class LocalInvoiceResponse(BaseModel):
    """Response model for local invoice data."""
    id: str = Field(..., description="Local invoice ID")
    ksef_number: Optional[str] = Field(None, description="KSeF number")
    invoice_number: str = Field(..., description="Invoice number")
    invoice_type: InvoiceType = Field(..., description="Invoice type")
    status: InvoiceStatus = Field(..., description="Invoice status")
    issue_date: date = Field(..., description="Invoice issue date")
    seller_name: str = Field(..., description="Seller name")
    seller_nip: str = Field(..., description="Seller NIP")
    buyer_name: str = Field(..., description="Buyer name")
    buyer_nip: Optional[str] = Field(None, description="Buyer NIP")
    net_amount: Decimal = Field(..., description="Net amount")
    vat_amount: Decimal = Field(..., description="VAT amount")
    gross_amount: Decimal = Field(..., description="Gross amount")
    currency: str = Field(..., description="Currency code")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")


class ErrorResponse(BaseModel):
    """Error response model."""
    detail: str = Field(..., description="Error message")
    error_code: Optional[str] = Field(None, description="Error code")


# Helper function to get session
async def get_ksef_session(session_id: str, db: AsyncSession) -> KSeFSession:
    """Get KSeF session by ID."""
    result = await db.execute(select(KSeFSession).where(KSeFSession.id == session_id))
    session = result.scalar_one_or_none()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session {session_id} not found"
        )
    
    return session


# API Endpoints

@router.post("/query", response_model=InvoiceQueryResponse)
async def query_invoices(
    request: InvoiceQueryRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Query invoices from KSeF API.
    
    This endpoint allows querying invoices from the KSeF system based on various criteria
    such as date ranges, amounts, seller/buyer information, etc.
    """
    try:
        # Get the KSeF session
        session = await get_ksef_session(request.session_id, db)
        
        # Query invoices from KSeF API
        result = await invoice_service.query_invoices(
            session=session,
            subject_type=request.subject_type,
            date_from=request.date_from,
            date_to=request.date_to,
            date_type=request.date_type,
            page_offset=request.page_offset,
            page_size=request.page_size,
            ksef_number=request.ksef_number,
            invoice_number=request.invoice_number,
            seller_identifier=request.seller_identifier,
            buyer_identifier=request.buyer_identifier,
            amount_from=request.amount_from,
            amount_to=request.amount_to,
            amount_type=request.amount_type
        )
        
        # Extract response data
        invoices = result.get("invoices", [])
        total_count = result.get("totalCount", 0)
        
        return InvoiceQueryResponse(
            invoices=invoices,
            total_count=total_count,
            page_offset=request.page_offset,
            page_size=request.page_size,
            has_more=(request.page_offset + request.page_size) < total_count
        )
        
    except KSeFInvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invoice query failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/retrieve", response_model=InvoiceRetrievalResponse)
async def retrieve_invoice(
    request: InvoiceRetrievalRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Retrieve invoice by KSeF number.
    
    This endpoint retrieves the full XML content of an invoice from the KSeF system
    and optionally stores it in the local database.
    """
    try:
        # Get the KSeF session
        session = await get_ksef_session(request.session_id, db)
        
        # Retrieve invoice XML from KSeF API
        xml_content = await invoice_service.get_invoice_by_ksef_number(
            session=session,
            ksef_number=request.ksef_number
        )
        
        local_invoice_id = None
        stored_locally = False
        
        # Store locally if requested
        if request.store_locally:
            try:
                # Parse invoice data
                invoice_data = invoice_service.parse_invoice_xml(xml_content)
                
                # Store in database
                invoice = await invoice_service.store_invoice(
                    db=db,
                    invoice_data=invoice_data,
                    ksef_number=request.ksef_number,
                    xml_content=xml_content,
                    invoice_type=request.invoice_type
                )
                
                local_invoice_id = invoice.id
                stored_locally = True
                
            except Exception as e:
                # Log the error but don't fail the request
                print(f"Failed to store invoice locally: {e}")
        
        return InvoiceRetrievalResponse(
            ksef_number=request.ksef_number,
            xml_content=xml_content,
            stored_locally=stored_locally,
            local_invoice_id=local_invoice_id
        )
        
    except KSeFInvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invoice retrieval failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/download", response_model=InvoiceRetrievalResponse)
async def download_invoice(
    request: InvoiceDownloadRequest,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Download invoice with metadata verification.
    
    This endpoint downloads an invoice using both the KSeF number and metadata
    verification for additional security.
    """
    try:
        # Get the KSeF session
        session = await get_ksef_session(request.session_id, db)
        
        # Download invoice with metadata verification
        xml_content = await invoice_service.download_invoice_with_metadata(
            session=session,
            ksef_number=request.ksef_number,
            invoice_metadata=request.invoice_metadata
        )
        
        local_invoice_id = None
        stored_locally = False
        
        # Store locally if requested
        if request.store_locally:
            try:
                # Parse invoice data
                invoice_data = invoice_service.parse_invoice_xml(xml_content)
                
                # Store in database
                invoice = await invoice_service.store_invoice(
                    db=db,
                    invoice_data=invoice_data,
                    ksef_number=request.ksef_number,
                    xml_content=xml_content,
                    invoice_type=request.invoice_type
                )
                
                local_invoice_id = invoice.id
                stored_locally = True
                
            except Exception as e:
                # Log the error but don't fail the request
                print(f"Failed to store invoice locally: {e}")
        
        return InvoiceRetrievalResponse(
            ksef_number=request.ksef_number,
            xml_content=xml_content,
            stored_locally=stored_locally,
            local_invoice_id=local_invoice_id
        )
        
    except KSeFInvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invoice download failed: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/local", response_model=List[LocalInvoiceResponse])
async def get_local_invoices(
    db: AsyncSession = Depends(get_db_session),
    invoice_type: Optional[InvoiceType] = Query(None, description="Filter by invoice type"),
    status: Optional[InvoiceStatus] = Query(None, description="Filter by status"),
    date_from: Optional[date] = Query(None, description="Start date filter"),
    date_to: Optional[date] = Query(None, description="End date filter"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination")
):
    """
    Get invoices from local database.

    This endpoint retrieves invoices that have been stored in the local database,
    with optional filtering by type, status, and date range.
    """
    try:
        invoices = await invoice_service.get_local_invoices(
            db=db,
            invoice_type=invoice_type,
            status=status,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset
        )

        return [
            LocalInvoiceResponse(
                id=invoice.id,
                ksef_number=invoice.ksef_number,
                invoice_number=invoice.invoice_number,
                invoice_type=invoice.invoice_type,
                status=invoice.status,
                issue_date=invoice.issue_date,
                seller_name=invoice.seller_name,
                seller_nip=invoice.seller_nip,
                buyer_name=invoice.buyer_name,
                buyer_nip=invoice.buyer_nip,
                net_amount=invoice.net_amount,
                vat_amount=invoice.vat_amount,
                gross_amount=invoice.gross_amount,
                currency=invoice.currency,
                created_at=invoice.created_at.isoformat(),
                updated_at=invoice.updated_at.isoformat()
            )
            for invoice in invoices
        ]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/local/{invoice_id}", response_model=LocalInvoiceResponse)
async def get_local_invoice(
    invoice_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Get a specific invoice from local database by ID.
    """
    try:
        result = await db.execute(select(Invoice).where(Invoice.id == invoice_id))
        invoice = result.scalar_one_or_none()

        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Invoice {invoice_id} not found"
            )

        return LocalInvoiceResponse(
            id=invoice.id,
            ksef_number=invoice.ksef_number,
            invoice_number=invoice.invoice_number,
            invoice_type=invoice.invoice_type,
            status=invoice.status,
            issue_date=invoice.issue_date,
            seller_name=invoice.seller_name,
            seller_nip=invoice.seller_nip,
            buyer_name=invoice.buyer_name,
            buyer_nip=invoice.buyer_nip,
            net_amount=invoice.net_amount,
            vat_amount=invoice.vat_amount,
            gross_amount=invoice.gross_amount,
            currency=invoice.currency,
            created_at=invoice.created_at.isoformat(),
            updated_at=invoice.updated_at.isoformat()
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/local/{invoice_id}/xml")
async def get_local_invoice_xml(
    invoice_id: str,
    db: AsyncSession = Depends(get_db_session)
):
    """
    Get the XML content of a specific invoice from local database.
    """
    try:
        result = await db.execute(select(Invoice).where(Invoice.id == invoice_id))
        invoice = result.scalar_one_or_none()

        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Invoice {invoice_id} not found"
            )

        if not invoice.xml_content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"XML content not available for invoice {invoice_id}"
            )

        return {
            "invoice_id": invoice.id,
            "ksef_number": invoice.ksef_number,
            "xml_content": invoice.xml_content
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )
