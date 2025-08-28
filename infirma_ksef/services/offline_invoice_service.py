"""
Offline-first invoice service that supports local operations and sync queuing.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.invoice import Invoice, InvoiceStatus
from ..models.sync_queue import SyncOperation, SyncPriority
from ..services.sync_service import SyncService
from ..core.exceptions import InvoiceError

logger = logging.getLogger(__name__)


class OfflineInvoiceService:
    """
    Invoice service that supports offline-first operations.
    
    This service allows users to:
    - Create and edit invoices offline
    - Queue operations for later sync with KSeF
    - Work seamlessly without internet connection
    - Sync selectively when needed
    """

    def __init__(self):
        self.sync_service = SyncService()

    async def create_invoice_offline(
        self,
        db: AsyncSession,
        user_id: str,
        invoice_data: Dict[str, Any],
        auto_sync: bool = False
    ) -> Invoice:
        """
        Create an invoice locally (offline).
        
        Args:
            db: Database session
            user_id: User creating the invoice
            invoice_data: Invoice data
            auto_sync: Whether to queue for automatic sync
            
        Returns:
            Created invoice
        """
        try:
            # Create invoice locally
            invoice = Invoice(
                user_id=user_id,
                invoice_number=invoice_data.get('invoice_number'),
                issue_date=datetime.fromisoformat(invoice_data.get('issue_date')),
                seller_name=invoice_data.get('seller_name'),
                seller_nip=invoice_data.get('seller_nip'),
                buyer_name=invoice_data.get('buyer_name'),
                buyer_nip=invoice_data.get('buyer_nip'),
                total_amount=invoice_data.get('total_amount', 0.0),
                currency=invoice_data.get('currency', 'PLN'),
                invoice_type=invoice_data.get('invoice_type', 'sales'),
                status=InvoiceStatus.DRAFT,  # Start as draft for offline invoices
                xml_content=invoice_data.get('xml_content'),
                hash_value=invoice_data.get('hash_value')
            )
            
            db.add(invoice)
            await db.flush()
            
            # Mark as offline entity
            await self.sync_service.mark_entity_offline(
                db=db,
                entity_type="invoice",
                entity_id=invoice.id,
                metadata={
                    "created_offline": True,
                    "auto_sync": auto_sync,
                    "invoice_type": invoice.invoice_type
                }
            )
            
            # Queue for sync if requested
            if auto_sync:
                await self.sync_service.add_to_sync_queue(
                    db=db,
                    operation=SyncOperation.CREATE,
                    entity_type="invoice",
                    entity_id=invoice.id,
                    data=invoice_data,
                    priority=SyncPriority.NORMAL
                )
            
            await db.commit()
            
            logger.info(f"Created offline invoice {invoice.id} for user {user_id}")
            
            return invoice
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to create offline invoice: {str(e)}")
            raise InvoiceError(f"Failed to create invoice: {str(e)}") from e

    async def update_invoice_offline(
        self,
        db: AsyncSession,
        invoice_id: str,
        update_data: Dict[str, Any],
        auto_sync: bool = False
    ) -> Invoice:
        """
        Update an invoice locally (offline).
        
        Args:
            db: Database session
            invoice_id: Invoice ID to update
            update_data: Updated invoice data
            auto_sync: Whether to queue for automatic sync
            
        Returns:
            Updated invoice
        """
        try:
            # Get existing invoice
            query = select(Invoice).where(Invoice.id == invoice_id)
            result = await db.execute(query)
            invoice = result.scalar_one_or_none()
            
            if not invoice:
                raise InvoiceError(f"Invoice {invoice_id} not found")
            
            # Update invoice fields
            for field, value in update_data.items():
                if hasattr(invoice, field):
                    if field == 'issue_date' and isinstance(value, str):
                        value = datetime.fromisoformat(value)
                    setattr(invoice, field, value)
            
            invoice.updated_at = datetime.now(timezone.utc)
            
            # Queue for sync if requested
            if auto_sync:
                await self.sync_service.add_to_sync_queue(
                    db=db,
                    operation=SyncOperation.UPDATE,
                    entity_type="invoice",
                    entity_id=invoice.id,
                    data=update_data,
                    priority=SyncPriority.NORMAL
                )
            
            await db.commit()
            
            logger.info(f"Updated offline invoice {invoice_id}")
            
            return invoice
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to update offline invoice: {str(e)}")
            raise InvoiceError(f"Failed to update invoice: {str(e)}") from e

    async def queue_invoice_for_ksef_submission(
        self,
        db: AsyncSession,
        invoice_id: str,
        priority: SyncPriority = SyncPriority.HIGH
    ) -> str:
        """
        Queue an invoice for submission to KSeF.
        
        Args:
            db: Database session
            invoice_id: Invoice ID to submit
            priority: Sync priority
            
        Returns:
            Sync queue item ID
        """
        try:
            # Verify invoice exists
            query = select(Invoice).where(Invoice.id == invoice_id)
            result = await db.execute(query)
            invoice = result.scalar_one_or_none()
            
            if not invoice:
                raise InvoiceError(f"Invoice {invoice_id} not found")
            
            if not invoice.xml_content:
                raise InvoiceError("Invoice must have XML content for KSeF submission")
            
            # Queue for submission
            sync_item = await self.sync_service.add_to_sync_queue(
                db=db,
                operation=SyncOperation.SUBMIT,
                entity_type="invoice",
                entity_id=invoice.id,
                data={
                    "invoice_xml": invoice.xml_content,
                    "invoice_hash": invoice.hash_value,
                    "submission_type": "ksef"
                },
                priority=priority
            )
            
            await db.commit()
            
            logger.info(f"Queued invoice {invoice_id} for KSeF submission")
            
            return sync_item.id
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to queue invoice for submission: {str(e)}")
            raise InvoiceError(f"Failed to queue invoice: {str(e)}") from e

    async def get_offline_invoices(
        self,
        db: AsyncSession,
        user_id: str,
        unsynced_only: bool = True,
        limit: Optional[int] = None
    ) -> List[Invoice]:
        """
        Get invoices that exist only locally (offline).
        
        Args:
            db: Database session
            user_id: User ID to filter by
            unsynced_only: Only return unsynced invoices
            limit: Maximum number of invoices to return
            
        Returns:
            List of offline invoices
        """
        try:
            # Get offline entities
            offline_entities = await self.sync_service.get_offline_entities(
                db=db,
                entity_type="invoice",
                unsynced_only=unsynced_only
            )
            
            if not offline_entities:
                return []
            
            # Get invoice IDs
            invoice_ids = [entity.entity_id for entity in offline_entities]
            
            # Query invoices
            query = select(Invoice).where(
                and_(
                    Invoice.id.in_(invoice_ids),
                    Invoice.user_id == user_id
                )
            ).order_by(Invoice.created_at.desc())
            
            if limit:
                query = query.limit(limit)
            
            result = await db.execute(query)
            invoices = result.scalars().all()
            
            return list(invoices)
            
        except Exception as e:
            logger.error(f"Failed to get offline invoices: {str(e)}")
            raise InvoiceError(f"Failed to get offline invoices: {str(e)}") from e

    async def get_invoice_sync_status(
        self,
        db: AsyncSession,
        invoice_id: str
    ) -> Dict[str, Any]:
        """
        Get sync status for a specific invoice.
        
        Args:
            db: Database session
            invoice_id: Invoice ID
            
        Returns:
            Sync status information
        """
        try:
            # Check if invoice is offline
            offline_entities = await self.sync_service.get_offline_entities(
                db=db,
                entity_type="invoice",
                unsynced_only=False
            )
            
            offline_entity = next(
                (e for e in offline_entities if e.entity_id == invoice_id),
                None
            )
            
            # Get pending sync items
            pending_items = await self.sync_service.get_pending_sync_items(
                db=db,
                entity_type="invoice"
            )
            
            pending_for_invoice = [
                item for item in pending_items 
                if item.entity_id == invoice_id
            ]
            
            return {
                "invoice_id": invoice_id,
                "is_offline": offline_entity is not None,
                "is_synced": offline_entity.is_synced if offline_entity else True,
                "ksef_id": offline_entity.ksef_id if offline_entity else None,
                "pending_operations": len(pending_for_invoice),
                "sync_operations": [
                    {
                        "id": item.id,
                        "operation": item.operation,
                        "status": item.status,
                        "priority": item.priority,
                        "created_at": item.created_at.isoformat(),
                        "retry_count": item.retry_count,
                        "error_message": item.error_message
                    }
                    for item in pending_for_invoice
                ]
            }
            
        except Exception as e:
            logger.error(f"Failed to get invoice sync status: {str(e)}")
            raise InvoiceError(f"Failed to get sync status: {str(e)}") from e
