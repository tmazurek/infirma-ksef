"""
API endpoints for offline invoice operations.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..services.offline_invoice_service import OfflineInvoiceService
from ..services.sync_service import SyncService
from ..models.sync_queue import SyncPriority
from ..core.exceptions import InvoiceError

router = APIRouter(prefix="/api/invoices", tags=["Offline Invoices"])


# Request/Response Models

class OfflineInvoiceRequest(BaseModel):
    """Request to create an offline invoice."""
    user_id: str = Field(..., description="User ID creating the invoice")
    invoice_data: Dict[str, Any] = Field(..., description="Invoice data")
    auto_sync: bool = Field(False, description="Whether to queue for automatic sync")


class InvoiceResponse(BaseModel):
    """Response for invoice operations."""
    id: str
    invoice_number: str
    issue_date: str
    seller_name: str
    seller_nip: str
    buyer_name: str
    buyer_nip: Optional[str]
    total_amount: float
    currency: str
    invoice_type: str
    status: str
    created_at: str
    updated_at: str


class InvoiceSyncStatusResponse(BaseModel):
    """Response for invoice sync status."""
    invoice_id: str
    is_offline: bool
    is_synced: bool
    ksef_id: Optional[str]
    pending_operations: int
    sync_operations: List[Dict[str, Any]]


class QueueSyncRequest(BaseModel):
    """Request to queue invoice for sync."""
    priority: str = Field("normal", description="Sync priority (low, normal, high, urgent)")


# API Endpoints

@router.post("/offline", response_model=InvoiceResponse)
async def create_offline_invoice(
    request: OfflineInvoiceRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Create an invoice offline.
    
    This creates an invoice that works without internet connection
    and can be synced with KSeF later.
    """
    try:
        offline_service = OfflineInvoiceService()
        
        invoice = await offline_service.create_invoice_offline(
            db=db,
            user_id=request.user_id,
            invoice_data=request.invoice_data,
            auto_sync=request.auto_sync
        )
        
        return InvoiceResponse(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            issue_date=invoice.issue_date.isoformat(),
            seller_name=invoice.seller_name,
            seller_nip=invoice.seller_nip,
            buyer_name=invoice.buyer_name,
            buyer_nip=invoice.buyer_nip,
            total_amount=invoice.total_amount,
            currency=invoice.currency,
            invoice_type=invoice.invoice_type,
            status=invoice.status,
            created_at=invoice.created_at.isoformat(),
            updated_at=invoice.updated_at.isoformat()
        )
        
    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create offline invoice: {str(e)}"
        )


@router.get("/offline", response_model=List[InvoiceResponse])
async def get_offline_invoices(
    user_id: str = "current-user",  # In real app, get from auth context
    unsynced_only: bool = True,
    limit: Optional[int] = 50,
    db: AsyncSession = Depends(get_db)
):
    """
    Get invoices that exist only locally (offline).
    
    These are invoices created while offline that haven't been
    synchronized with KSeF yet.
    """
    try:
        offline_service = OfflineInvoiceService()
        
        invoices = await offline_service.get_offline_invoices(
            db=db,
            user_id=user_id,
            unsynced_only=unsynced_only,
            limit=limit
        )
        
        return [
            InvoiceResponse(
                id=invoice.id,
                invoice_number=invoice.invoice_number,
                issue_date=invoice.issue_date.isoformat(),
                seller_name=invoice.seller_name,
                seller_nip=invoice.seller_nip,
                buyer_name=invoice.buyer_name,
                buyer_nip=invoice.buyer_nip,
                total_amount=invoice.total_amount,
                currency=invoice.currency,
                invoice_type=invoice.invoice_type,
                status=invoice.status,
                created_at=invoice.created_at.isoformat(),
                updated_at=invoice.updated_at.isoformat()
            )
            for invoice in invoices
        ]
        
    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get offline invoices: {str(e)}"
        )


@router.post("/{invoice_id}/queue-sync")
async def queue_invoice_for_sync(
    invoice_id: str,
    request: QueueSyncRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Queue an invoice for synchronization with KSeF.
    
    This adds the invoice to the sync queue so it will be
    processed during the next sync operation.
    """
    try:
        offline_service = OfflineInvoiceService()
        
        # Map string priority to enum
        priority_map = {
            "low": SyncPriority.LOW,
            "normal": SyncPriority.NORMAL,
            "high": SyncPriority.HIGH,
            "urgent": SyncPriority.URGENT
        }
        
        priority = priority_map.get(request.priority.lower(), SyncPriority.NORMAL)
        
        sync_item_id = await offline_service.queue_invoice_for_ksef_submission(
            db=db,
            invoice_id=invoice_id,
            priority=priority
        )
        
        return {
            "message": "Invoice queued for sync successfully",
            "sync_item_id": sync_item_id,
            "priority": priority.value
        }
        
    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue invoice for sync: {str(e)}"
        )


@router.get("/{invoice_id}/sync-status", response_model=InvoiceSyncStatusResponse)
async def get_invoice_sync_status(
    invoice_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get sync status for a specific invoice.
    
    This shows whether the invoice is offline-only, synced,
    or has pending sync operations.
    """
    try:
        offline_service = OfflineInvoiceService()
        
        sync_status = await offline_service.get_invoice_sync_status(
            db=db,
            invoice_id=invoice_id
        )
        
        return InvoiceSyncStatusResponse(**sync_status)
        
    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get invoice sync status: {str(e)}"
        )


@router.put("/{invoice_id}/offline", response_model=InvoiceResponse)
async def update_offline_invoice(
    invoice_id: str,
    update_data: Dict[str, Any],
    auto_sync: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """
    Update an invoice offline.
    
    This updates an invoice locally without requiring internet
    connection. Changes can be synced with KSeF later.
    """
    try:
        offline_service = OfflineInvoiceService()
        
        invoice = await offline_service.update_invoice_offline(
            db=db,
            invoice_id=invoice_id,
            update_data=update_data,
            auto_sync=auto_sync
        )
        
        return InvoiceResponse(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            issue_date=invoice.issue_date.isoformat(),
            seller_name=invoice.seller_name,
            seller_nip=invoice.seller_nip,
            buyer_name=invoice.buyer_name,
            buyer_nip=invoice.buyer_nip,
            total_amount=invoice.total_amount,
            currency=invoice.currency,
            invoice_type=invoice.invoice_type,
            status=invoice.status,
            created_at=invoice.created_at.isoformat(),
            updated_at=invoice.updated_at.isoformat()
        )
        
    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update offline invoice: {str(e)}"
        )
