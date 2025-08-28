"""
Sync queue models for offline operation support.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any
from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean, JSON
from sqlalchemy.dialects.postgresql import UUID
import uuid

from .base import Base


class SyncOperation(str, Enum):
    """Types of sync operations."""
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    QUERY = "query"
    SUBMIT = "submit"


class SyncStatus(str, Enum):
    """Sync operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CONFLICT = "conflict"
    CANCELLED = "cancelled"


class SyncPriority(str, Enum):
    """Sync operation priority."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class SyncQueueItem(Base):
    """
    Queue item for tracking operations that need to be synced with KSeF.
    
    This enables offline-first operation where users can work locally
    and sync with KSeF on-demand or when connectivity is available.
    """
    __tablename__ = "sync_queue"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Operation details
    operation = Column(String, nullable=False)  # SyncOperation enum
    entity_type = Column(String, nullable=False)  # invoice, tax_calculation, etc.
    entity_id = Column(String, nullable=False)  # Local entity ID
    
    # Sync metadata
    status = Column(String, nullable=False, default=SyncStatus.PENDING)
    priority = Column(String, nullable=False, default=SyncPriority.NORMAL)
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=3)
    
    # Data payload
    data = Column(JSON, nullable=True)  # Operation-specific data
    sync_metadata = Column(JSON, nullable=True)  # Additional metadata
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    scheduled_at = Column(DateTime(timezone=True), nullable=True)  # When to attempt sync
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Error handling
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # Dependencies
    depends_on = Column(String, nullable=True)  # ID of another sync item this depends on
    
    def __repr__(self):
        return f"<SyncQueueItem(id={self.id}, operation={self.operation}, entity_type={self.entity_type}, status={self.status})>"


class OfflineEntity(Base):
    """
    Track entities that exist only locally and haven't been synced yet.
    
    This helps distinguish between local-only data and data that exists in KSeF.
    """
    __tablename__ = "offline_entities"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Entity identification
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    
    # Sync status
    is_synced = Column(Boolean, nullable=False, default=False)
    ksef_id = Column(String, nullable=True)  # ID in KSeF system after sync
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    synced_at = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    sync_metadata = Column(JSON, nullable=True)
    
    def __repr__(self):
        return f"<OfflineEntity(entity_type={self.entity_type}, entity_id={self.entity_id}, is_synced={self.is_synced})>"


class SyncConflict(Base):
    """
    Track conflicts that occur during synchronization.
    
    When local data conflicts with KSeF data, store both versions
    and let the user decide how to resolve.
    """
    __tablename__ = "sync_conflicts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # Conflict details
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    sync_queue_item_id = Column(String, nullable=False)
    
    # Conflict data
    local_data = Column(JSON, nullable=False)
    remote_data = Column(JSON, nullable=False)
    conflict_fields = Column(JSON, nullable=False)  # List of conflicting field names
    
    # Resolution
    is_resolved = Column(Boolean, nullable=False, default=False)
    resolution_strategy = Column(String, nullable=True)  # "local", "remote", "merge", "manual"
    resolved_data = Column(JSON, nullable=True)
    resolved_by = Column(String, nullable=True)  # User ID who resolved
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    
    def __repr__(self):
        return f"<SyncConflict(entity_type={self.entity_type}, entity_id={self.entity_id}, is_resolved={self.is_resolved})>"
