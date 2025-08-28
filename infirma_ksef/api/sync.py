"""
API endpoints for sync management and offline operations.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..services.sync_service import SyncService
from ..models.sync_queue import SyncOperation, SyncPriority, SyncStatus
from ..core.exceptions import SyncError

router = APIRouter(prefix="/api/sync", tags=["Sync Management"])


# Request/Response Models

class SyncQueueRequest(BaseModel):
    """Request to add item to sync queue."""
    operation: SyncOperation
    entity_type: str = Field(..., description="Type of entity (invoice, tax_calculation, etc.)")
    entity_id: str = Field(..., description="Local entity ID")
    data: Optional[Dict[str, Any]] = Field(None, description="Operation-specific data")
    priority: SyncPriority = Field(SyncPriority.NORMAL, description="Sync priority")
    depends_on: Optional[str] = Field(None, description="ID of sync item this depends on")


class SyncQueueResponse(BaseModel):
    """Response for sync queue operations."""
    id: str
    operation: str
    entity_type: str
    entity_id: str
    status: str
    priority: str
    created_at: str
    retry_count: int
    error_message: Optional[str] = None


class SyncStatusResponse(BaseModel):
    """Response for sync status."""
    is_syncing: bool
    pending_total: int
    pending_by_priority: Dict[str, int]
    failed_count: int
    conflicts_count: int
    last_sync: Optional[str]
    offline_mode: bool


class SyncRequest(BaseModel):
    """Request to start synchronization."""
    ksef_session_id: str = Field(..., description="Active KSeF session ID")
    max_items: int = Field(10, ge=1, le=100, description="Maximum items to sync")
    entity_types: Optional[List[str]] = Field(None, description="Limit to specific entity types")


class SyncResultResponse(BaseModel):
    """Response for sync operation results."""
    started_at: str
    completed_at: Optional[str]
    processed: int
    succeeded: int
    failed: int
    conflicts: int
    errors: List[Dict[str, Any]]


class OfflineEntityResponse(BaseModel):
    """Response for offline entity."""
    id: str
    entity_type: str
    entity_id: str
    is_synced: bool
    ksef_id: Optional[str]
    created_at: str
    synced_at: Optional[str]


# API Endpoints

@router.get("/status", response_model=SyncStatusResponse)
async def get_sync_status(db: AsyncSession = Depends(get_db)):
    """
    Get current sync queue status and statistics.
    
    Returns information about pending sync operations, failed items,
    conflicts, and overall sync state.
    """
    try:
        sync_service = SyncService()
        status = await sync_service.get_sync_queue_status(db)
        
        return SyncStatusResponse(**status)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get sync status: {str(e)}"
        )


@router.post("/queue", response_model=SyncQueueResponse)
async def add_to_sync_queue(
    request: SyncQueueRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Add an operation to the sync queue.
    
    This allows operations to be queued for later synchronization
    with KSeF, enabling offline operation.
    """
    try:
        sync_service = SyncService()
        
        sync_item = await sync_service.add_to_sync_queue(
            db=db,
            operation=request.operation,
            entity_type=request.entity_type,
            entity_id=request.entity_id,
            data=request.data,
            priority=request.priority,
            depends_on=request.depends_on
        )
        
        await db.commit()
        
        return SyncQueueResponse(
            id=sync_item.id,
            operation=sync_item.operation,
            entity_type=sync_item.entity_type,
            entity_id=sync_item.entity_id,
            status=sync_item.status,
            priority=sync_item.priority,
            created_at=sync_item.created_at.isoformat(),
            retry_count=sync_item.retry_count,
            error_message=sync_item.error_message
        )
        
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add to sync queue: {str(e)}"
        )


@router.get("/queue", response_model=List[SyncQueueResponse])
async def get_sync_queue(
    limit: Optional[int] = 50,
    priority: Optional[SyncPriority] = None,
    entity_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get pending sync queue items.
    
    Optionally filter by priority, entity type, or limit results.
    """
    try:
        sync_service = SyncService()
        
        items = await sync_service.get_pending_sync_items(
            db=db,
            limit=limit,
            priority=priority,
            entity_type=entity_type
        )
        
        return [
            SyncQueueResponse(
                id=item.id,
                operation=item.operation,
                entity_type=item.entity_type,
                entity_id=item.entity_id,
                status=item.status,
                priority=item.priority,
                created_at=item.created_at.isoformat(),
                retry_count=item.retry_count,
                error_message=item.error_message
            )
            for item in items
        ]
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get sync queue: {str(e)}"
        )


@router.post("/sync", response_model=SyncResultResponse)
async def start_sync(
    request: SyncRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Start synchronization with KSeF.
    
    This processes pending sync queue items and synchronizes
    them with the KSeF system.
    """
    try:
        sync_service = SyncService()
        
        # Start sync in background
        results = await sync_service.sync_with_ksef(
            db=db,
            ksef_session_id=request.ksef_session_id,
            max_items=request.max_items,
            entity_types=request.entity_types
        )
        
        return SyncResultResponse(**results)
        
    except SyncError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync failed: {str(e)}"
        )


@router.delete("/queue/{item_id}")
async def cancel_sync_item(
    item_id: str,
    reason: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Cancel a pending sync queue item.
    """
    try:
        sync_service = SyncService()
        
        success = await sync_service.cancel_sync_item(
            db=db,
            sync_item_id=item_id,
            reason=reason
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Sync item not found or cannot be cancelled"
            )
        
        await db.commit()
        
        return {"message": "Sync item cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cancel sync item: {str(e)}"
        )


@router.get("/offline-entities", response_model=List[OfflineEntityResponse])
async def get_offline_entities(
    entity_type: Optional[str] = None,
    unsynced_only: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """
    Get entities that exist only locally (offline).
    
    These are entities created while offline that haven't been
    synchronized with KSeF yet.
    """
    try:
        sync_service = SyncService()
        
        entities = await sync_service.get_offline_entities(
            db=db,
            entity_type=entity_type,
            unsynced_only=unsynced_only
        )
        
        return [
            OfflineEntityResponse(
                id=entity.id,
                entity_type=entity.entity_type,
                entity_id=entity.entity_id,
                is_synced=entity.is_synced,
                ksef_id=entity.ksef_id,
                created_at=entity.created_at.isoformat(),
                synced_at=entity.synced_at.isoformat() if entity.synced_at else None
            )
            for entity in entities
        ]
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get offline entities: {str(e)}"
        )
