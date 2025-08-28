"""
Sync service for managing offline operations and KSeF synchronization.
"""

import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.sync_queue import (
    SyncQueueItem, 
    OfflineEntity, 
    SyncConflict,
    SyncOperation, 
    SyncStatus, 
    SyncPriority
)
from ..models.invoice import Invoice
from ..models.tax_calculation import TaxCalculation
from ..core.exceptions import SyncError

logger = logging.getLogger(__name__)


class SyncService:
    """
    Service for managing offline operations and synchronization with KSeF.
    
    This service enables offline-first operation where users can:
    - Work with invoices and calculations offline
    - Queue operations for later sync
    - Sync selectively with KSeF on-demand
    - Handle conflicts intelligently
    """

    def __init__(self):
        self.is_syncing = False
        self.sync_stats = {
            "last_sync": None,
            "pending_items": 0,
            "failed_items": 0,
            "conflicts": 0
        }

    async def add_to_sync_queue(
        self,
        db: AsyncSession,
        operation: SyncOperation,
        entity_type: str,
        entity_id: str,
        data: Optional[Dict[str, Any]] = None,
        priority: SyncPriority = SyncPriority.NORMAL,
        depends_on: Optional[str] = None
    ) -> SyncQueueItem:
        """
        Add an operation to the sync queue.
        
        Args:
            db: Database session
            operation: Type of operation (create, update, delete, etc.)
            entity_type: Type of entity (invoice, tax_calculation, etc.)
            entity_id: Local entity ID
            data: Operation-specific data
            priority: Sync priority
            depends_on: ID of sync item this depends on
            
        Returns:
            Created sync queue item
        """
        sync_item = SyncQueueItem(
            operation=operation.value,
            entity_type=entity_type,
            entity_id=entity_id,
            data=data or {},
            priority=priority.value,
            depends_on=depends_on
        )
        
        db.add(sync_item)
        await db.flush()
        
        logger.info(f"Added {operation.value} operation for {entity_type}:{entity_id} to sync queue")
        
        return sync_item

    async def mark_entity_offline(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> OfflineEntity:
        """
        Mark an entity as existing only locally (not synced with KSeF).
        
        Args:
            db: Database session
            entity_type: Type of entity
            entity_id: Local entity ID
            metadata: Additional metadata
            
        Returns:
            Created offline entity record
        """
        offline_entity = OfflineEntity(
            entity_type=entity_type,
            entity_id=entity_id,
            sync_metadata=metadata or {}
        )
        
        db.add(offline_entity)
        await db.flush()
        
        return offline_entity

    async def get_sync_queue_status(self, db: AsyncSession) -> Dict[str, Any]:
        """
        Get current sync queue status and statistics.
        
        Args:
            db: Database session
            
        Returns:
            Dictionary with sync statistics
        """
        # Count pending items by priority
        pending_query = select(SyncQueueItem).where(
            SyncQueueItem.status == SyncStatus.PENDING.value
        )
        pending_items = (await db.execute(pending_query)).scalars().all()
        
        # Count failed items
        failed_query = select(SyncQueueItem).where(
            SyncQueueItem.status == SyncStatus.FAILED.value
        )
        failed_count = len((await db.execute(failed_query)).scalars().all())
        
        # Count conflicts
        conflicts_query = select(SyncConflict).where(
            SyncConflict.is_resolved == False
        )
        conflicts_count = len((await db.execute(conflicts_query)).scalars().all())
        
        # Group pending by priority
        priority_counts = {}
        for item in pending_items:
            priority = item.priority
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
        
        return {
            "is_syncing": self.is_syncing,
            "pending_total": len(pending_items),
            "pending_by_priority": priority_counts,
            "failed_count": failed_count,
            "conflicts_count": conflicts_count,
            "last_sync": self.sync_stats["last_sync"],
            "offline_mode": True  # Always in offline mode until explicitly synced
        }

    async def get_pending_sync_items(
        self,
        db: AsyncSession,
        limit: Optional[int] = None,
        priority: Optional[SyncPriority] = None,
        entity_type: Optional[str] = None
    ) -> List[SyncQueueItem]:
        """
        Get pending sync items, optionally filtered.
        
        Args:
            db: Database session
            limit: Maximum number of items to return
            priority: Filter by priority
            entity_type: Filter by entity type
            
        Returns:
            List of pending sync items
        """
        query = select(SyncQueueItem).where(
            SyncQueueItem.status == SyncStatus.PENDING.value
        )
        
        if priority:
            query = query.where(SyncQueueItem.priority == priority.value)
            
        if entity_type:
            query = query.where(SyncQueueItem.entity_type == entity_type)
        
        # Order by priority (urgent first) then by creation time
        priority_order = {
            SyncPriority.URGENT.value: 0,
            SyncPriority.HIGH.value: 1,
            SyncPriority.NORMAL.value: 2,
            SyncPriority.LOW.value: 3
        }
        
        query = query.order_by(SyncQueueItem.created_at)
        
        if limit:
            query = query.limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()

    async def cancel_sync_item(
        self,
        db: AsyncSession,
        sync_item_id: str,
        reason: Optional[str] = None
    ) -> bool:
        """
        Cancel a pending sync item.
        
        Args:
            db: Database session
            sync_item_id: ID of sync item to cancel
            reason: Optional cancellation reason
            
        Returns:
            True if cancelled successfully
        """
        query = select(SyncQueueItem).where(SyncQueueItem.id == sync_item_id)
        result = await db.execute(query)
        sync_item = result.scalar_one_or_none()
        
        if not sync_item:
            return False
        
        if sync_item.status not in [SyncStatus.PENDING.value, SyncStatus.FAILED.value]:
            return False
        
        sync_item.status = SyncStatus.CANCELLED.value
        sync_item.error_message = reason or "Cancelled by user"
        sync_item.completed_at = datetime.now(timezone.utc)
        
        await db.flush()
        
        logger.info(f"Cancelled sync item {sync_item_id}: {reason}")
        
        return True

    async def clear_completed_items(
        self,
        db: AsyncSession,
        older_than_days: int = 7
    ) -> int:
        """
        Clear completed sync items older than specified days.
        
        Args:
            db: Database session
            older_than_days: Remove items completed more than this many days ago
            
        Returns:
            Number of items removed
        """
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=older_than_days)
        
        query = select(SyncQueueItem).where(
            and_(
                SyncQueueItem.status == SyncStatus.COMPLETED.value,
                SyncQueueItem.completed_at < cutoff_date
            )
        )
        
        result = await db.execute(query)
        items_to_delete = result.scalars().all()
        
        for item in items_to_delete:
            await db.delete(item)
        
        await db.flush()
        
        logger.info(f"Cleared {len(items_to_delete)} completed sync items")
        
        return len(items_to_delete)

    async def get_offline_entities(
        self,
        db: AsyncSession,
        entity_type: Optional[str] = None,
        unsynced_only: bool = True
    ) -> List[OfflineEntity]:
        """
        Get offline entities, optionally filtered.
        
        Args:
            db: Database session
            entity_type: Filter by entity type
            unsynced_only: Only return entities not yet synced
            
        Returns:
            List of offline entities
        """
        query = select(OfflineEntity)
        
        if entity_type:
            query = query.where(OfflineEntity.entity_type == entity_type)
            
        if unsynced_only:
            query = query.where(OfflineEntity.is_synced == False)
        
        query = query.order_by(OfflineEntity.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()

    async def sync_with_ksef(
        self,
        db: AsyncSession,
        ksef_session_id: str,
        max_items: int = 10,
        entity_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Perform synchronization with KSeF for pending items.

        Args:
            db: Database session
            ksef_session_id: Active KSeF session ID
            max_items: Maximum number of items to sync in this batch
            entity_types: Limit sync to specific entity types

        Returns:
            Sync results summary
        """
        if self.is_syncing:
            raise SyncError("Sync already in progress")

        self.is_syncing = True
        sync_results = {
            "started_at": datetime.now(timezone.utc),
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "conflicts": 0,
            "errors": []
        }

        try:
            # Get pending items to sync
            pending_items = await self.get_pending_sync_items(
                db,
                limit=max_items,
                entity_type=entity_types[0] if entity_types and len(entity_types) == 1 else None
            )

            if entity_types and len(entity_types) > 1:
                pending_items = [item for item in pending_items if item.entity_type in entity_types]

            logger.info(f"Starting sync of {len(pending_items)} items")

            for item in pending_items:
                try:
                    await self._sync_single_item(db, item, ksef_session_id)
                    sync_results["succeeded"] += 1
                except Exception as e:
                    logger.error(f"Failed to sync item {item.id}: {str(e)}")
                    sync_results["failed"] += 1
                    sync_results["errors"].append({
                        "item_id": item.id,
                        "error": str(e)
                    })

                    # Update item status
                    item.status = SyncStatus.FAILED.value
                    item.error_message = str(e)
                    item.retry_count += 1

                sync_results["processed"] += 1

            await db.commit()

            sync_results["completed_at"] = datetime.now(timezone.utc)
            self.sync_stats["last_sync"] = sync_results["completed_at"]

            logger.info(f"Sync completed: {sync_results['succeeded']} succeeded, {sync_results['failed']} failed")

        except Exception as e:
            await db.rollback()
            logger.error(f"Sync failed: {str(e)}")
            sync_results["errors"].append({"general": str(e)})
            raise SyncError(f"Sync failed: {str(e)}") from e
        finally:
            self.is_syncing = False

        return sync_results

    async def _sync_single_item(
        self,
        db: AsyncSession,
        item: SyncQueueItem,
        ksef_session_id: str
    ) -> None:
        """
        Sync a single queue item with KSeF.

        Args:
            db: Database session
            item: Sync queue item to process
            ksef_session_id: Active KSeF session ID
        """
        item.status = SyncStatus.IN_PROGRESS.value
        item.started_at = datetime.now(timezone.utc)

        try:
            if item.operation == SyncOperation.QUERY.value:
                await self._sync_query_operation(db, item, ksef_session_id)
            elif item.operation == SyncOperation.SUBMIT.value:
                await self._sync_submit_operation(db, item, ksef_session_id)
            elif item.operation == SyncOperation.CREATE.value:
                await self._sync_create_operation(db, item, ksef_session_id)
            elif item.operation == SyncOperation.UPDATE.value:
                await self._sync_update_operation(db, item, ksef_session_id)
            else:
                raise SyncError(f"Unsupported sync operation: {item.operation}")

            item.status = SyncStatus.COMPLETED.value
            item.completed_at = datetime.now(timezone.utc)

        except Exception as e:
            item.status = SyncStatus.FAILED.value
            item.error_message = str(e)
            item.retry_count += 1
            raise

    async def _sync_query_operation(
        self,
        db: AsyncSession,
        item: SyncQueueItem,
        ksef_session_id: str
    ) -> None:
        """Sync a query operation (fetch data from KSeF)."""
        # This would integrate with the existing invoice service
        # to query invoices from KSeF and update local database
        logger.info(f"Syncing query operation for {item.entity_type}")

        # Placeholder - would call actual KSeF query service
        # await invoice_service.query_invoices(...)

    async def _sync_submit_operation(
        self,
        db: AsyncSession,
        item: SyncQueueItem,
        ksef_session_id: str
    ) -> None:
        """Sync a submit operation (send data to KSeF)."""
        logger.info(f"Syncing submit operation for {item.entity_type}:{item.entity_id}")

        # Placeholder - would call actual KSeF submission service
        # await submission_service.submit_invoice(...)

    async def _sync_create_operation(
        self,
        db: AsyncSession,
        item: SyncQueueItem,
        ksef_session_id: str
    ) -> None:
        """Sync a create operation."""
        logger.info(f"Syncing create operation for {item.entity_type}:{item.entity_id}")

    async def _sync_update_operation(
        self,
        db: AsyncSession,
        item: SyncQueueItem,
        ksef_session_id: str
    ) -> None:
        """Sync an update operation."""
        logger.info(f"Syncing update operation for {item.entity_type}:{item.entity_id}")
