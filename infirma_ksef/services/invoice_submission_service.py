"""
Invoice submission service for KSeF interactive sessions.

Handles encrypting and submitting invoices through interactive sessions.
"""

import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from ..models import (
    InteractiveSession,
    InteractiveSessionStatus,
    InvoiceSubmission,
    InvoiceSubmissionStatus,
    KSeFSession,
    Invoice
)
from ..core.exceptions import SessionError, KSeFAPIError, EncryptionError, InvoiceError
from .encryption_service import EncryptionService


class InvoiceSubmissionService:
    """Service for submitting invoices through KSeF interactive sessions."""
    
    def __init__(self):
        """Initialize the invoice submission service."""
        self.encryption_service = EncryptionService()
        self.ksef_base_url = "https://ksef-test.mf.gov.pl"  # Test environment
    
    async def submit_invoice(
        self,
        db: AsyncSession,
        interactive_session_id: str,
        invoice_xml_content: str,
        invoice_id: Optional[str] = None,
        offline_mode: bool = False,
        hash_of_corrected_invoice: Optional[str] = None
    ) -> InvoiceSubmission:
        """
        Submit an invoice through an interactive session.
        
        Args:
            db: Database session
            interactive_session_id: Interactive session ID
            invoice_xml_content: Invoice XML content
            invoice_id: Optional local invoice ID
            offline_mode: Whether this is an offline mode submission
            hash_of_corrected_invoice: Hash of corrected invoice for technical corrections
            
        Returns:
            InvoiceSubmission: Created invoice submission
            
        Raises:
            InvoiceError: If invoice submission fails
        """
        try:
            # Get the interactive session
            session_result = await db.execute(
                select(InteractiveSession).where(
                    InteractiveSession.id == interactive_session_id
                )
            )
            interactive_session = session_result.scalar_one_or_none()
            if not interactive_session:
                raise InvoiceError(f"Interactive session {interactive_session_id} not found")
            
            if interactive_session.status != InteractiveSessionStatus.ACTIVE:
                raise InvoiceError(
                    f"Interactive session is not active (status: {interactive_session.status})"
                )
            
            # Get KSeF session for authentication
            ksef_result = await db.execute(
                select(KSeFSession).where(
                    KSeFSession.id == interactive_session.ksef_session_id
                )
            )
            ksef_session = ksef_result.scalar_one_or_none()
            if not ksef_session or not ksef_session.access_token:
                raise InvoiceError("KSeF session is not authenticated")
            
            # Decrypt session encryption materials
            symmetric_key = self.encryption_service.decode_base64(
                interactive_session.symmetric_key
            )
            iv = self.encryption_service.decode_base64(
                interactive_session.initialization_vector
            )
            
            # Encrypt invoice content
            (
                invoice_hash,
                encrypted_content,
                invoice_size,
                encrypted_hash,
                encrypted_size
            ) = self.encryption_service.encrypt_invoice_content(
                invoice_xml_content,
                symmetric_key,
                iv
            )
            
            # Create invoice submission record
            invoice_submission = InvoiceSubmission(
                interactive_session_id=interactive_session_id,
                invoice_id=invoice_id,
                invoice_xml_content=invoice_xml_content,
                invoice_hash=invoice_hash,
                invoice_size=invoice_size,
                encrypted_invoice_content=encrypted_content,
                encrypted_invoice_hash=encrypted_hash,
                encrypted_invoice_size=encrypted_size,
                offline_mode=offline_mode,
                hash_of_corrected_invoice=hash_of_corrected_invoice,
                status=InvoiceSubmissionStatus.ENCRYPTING
            )
            
            db.add(invoice_submission)
            await db.flush()  # Get the ID
            
            # Update status to submitting
            invoice_submission.status = InvoiceSubmissionStatus.SUBMITTING
            await db.flush()
            
            # Prepare request payload
            request_payload = {
                "invoiceHash": invoice_hash,
                "invoiceSize": invoice_size,
                "encryptedInvoiceHash": encrypted_hash,
                "encryptedInvoiceSize": encrypted_size,
                "encryptedInvoiceContent": encrypted_content,
                "offlineMode": offline_mode
            }
            
            if hash_of_corrected_invoice:
                request_payload["hashOfCorrectedInvoice"] = hash_of_corrected_invoice
            
            # Make API call to submit invoice
            headers = {
                "Authorization": f"Bearer {ksef_session.access_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.ksef_base_url}/api/v2/sessions/online/{interactive_session.reference_number}/invoices",
                    json=request_payload,
                    headers=headers,
                    timeout=60.0  # Longer timeout for invoice submission
                )
                
                if response.status_code == 202:
                    response_data = response.json()
                    reference_number = response_data.get("referenceNumber")
                    
                    # Update submission with reference number and status
                    invoice_submission.reference_number = reference_number
                    invoice_submission.status = InvoiceSubmissionStatus.SUBMITTED
                    invoice_submission.submitted_at = datetime.now(timezone.utc)
                    
                    # Update session statistics
                    interactive_session.total_invoices_submitted += 1
                    
                    await db.commit()
                    return invoice_submission
                    
                else:
                    # Handle API error
                    error_data = response.json() if response.content else {}
                    invoice_submission.status = InvoiceSubmissionStatus.FAILED
                    invoice_submission.error_message = f"Failed to submit invoice: {response.status_code}"
                    invoice_submission.error_details = error_data
                    
                    # Update session statistics
                    interactive_session.failed_invoices += 1
                    
                    await db.commit()
                    
                    raise KSeFAPIError(
                        f"Failed to submit invoice: {response.status_code}",
                        status_code=response.status_code,
                        response_data=error_data
                    )
                    
        except Exception as e:
            await db.rollback()
            if isinstance(e, (InvoiceError, KSeFAPIError)):
                raise
            raise InvoiceError(f"Failed to submit invoice: {str(e)}") from e
    
    async def get_submission(
        self,
        db: AsyncSession,
        submission_id: str
    ) -> Optional[InvoiceSubmission]:
        """
        Get invoice submission by ID.
        
        Args:
            db: Database session
            submission_id: Invoice submission ID
            
        Returns:
            InvoiceSubmission or None if not found
        """
        result = await db.execute(
            select(InvoiceSubmission).where(InvoiceSubmission.id == submission_id)
        )
        return result.scalar_one_or_none()
    
    async def get_submission_by_reference(
        self,
        db: AsyncSession,
        reference_number: str
    ) -> Optional[InvoiceSubmission]:
        """
        Get invoice submission by KSeF reference number.
        
        Args:
            db: Database session
            reference_number: KSeF reference number
            
        Returns:
            InvoiceSubmission or None if not found
        """
        result = await db.execute(
            select(InvoiceSubmission).where(
                InvoiceSubmission.reference_number == reference_number
            )
        )
        return result.scalar_one_or_none()
    
    async def get_session_submissions(
        self,
        db: AsyncSession,
        interactive_session_id: str,
        status: Optional[InvoiceSubmissionStatus] = None
    ) -> List[InvoiceSubmission]:
        """
        Get invoice submissions for an interactive session.
        
        Args:
            db: Database session
            interactive_session_id: Interactive session ID
            status: Optional status filter
            
        Returns:
            List of invoice submissions
        """
        query = select(InvoiceSubmission).where(
            InvoiceSubmission.interactive_session_id == interactive_session_id
        )
        
        if status:
            query = query.where(InvoiceSubmission.status == status)
        
        query = query.order_by(InvoiceSubmission.created_at.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    async def check_submission_status(
        self,
        db: AsyncSession,
        submission_id: str
    ) -> InvoiceSubmission:
        """
        Check and update the status of an invoice submission.
        
        Args:
            db: Database session
            submission_id: Invoice submission ID
            
        Returns:
            Updated invoice submission
            
        Raises:
            InvoiceError: If status check fails
        """
        try:
            # Get the submission
            submission = await self.get_submission(db, submission_id)
            if not submission:
                raise InvoiceError(f"Invoice submission {submission_id} not found")
            
            if submission.status not in [
                InvoiceSubmissionStatus.SUBMITTED,
                InvoiceSubmissionStatus.PROCESSING
            ]:
                # No need to check status for non-submitted invoices
                return submission
            
            # Get the interactive session
            session_result = await db.execute(
                select(InteractiveSession).where(
                    InteractiveSession.id == submission.interactive_session_id
                )
            )
            interactive_session = session_result.scalar_one_or_none()
            if not interactive_session:
                raise InvoiceError("Interactive session not found")
            
            # Get KSeF session for authentication
            ksef_result = await db.execute(
                select(KSeFSession).where(
                    KSeFSession.id == interactive_session.ksef_session_id
                )
            )
            ksef_session = ksef_result.scalar_one_or_none()
            if not ksef_session or not ksef_session.access_token:
                raise InvoiceError("KSeF session is not authenticated")
            
            # Make API call to check status
            headers = {
                "Authorization": f"Bearer {ksef_session.access_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.ksef_base_url}/api/v2/sessions/{submission.reference_number}",
                    headers=headers,
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    response_data = response.json()
                    
                    # Update submission based on response
                    submission.ksef_status_code = response.status_code
                    submission.ksef_status_details = response_data
                    
                    # Extract status information
                    status_info = response_data.get("status", {})
                    if status_info.get("code") == "200":
                        submission.status = InvoiceSubmissionStatus.ACCEPTED
                        submission.processed_at = datetime.now(timezone.utc)
                        
                        # Extract KSeF number if available
                        if "ksefNumber" in response_data:
                            submission.ksef_number = response_data["ksefNumber"]
                        
                        # Update session statistics
                        if submission.status != InvoiceSubmissionStatus.ACCEPTED:
                            interactive_session.successful_invoices += 1
                    
                    elif status_info.get("code") in ["400", "500"]:
                        submission.status = InvoiceSubmissionStatus.REJECTED
                        submission.processed_at = datetime.now(timezone.utc)
                        submission.error_message = status_info.get("description", "Invoice rejected")
                        
                        # Update session statistics
                        if submission.status != InvoiceSubmissionStatus.REJECTED:
                            interactive_session.failed_invoices += 1
                    
                    else:
                        submission.status = InvoiceSubmissionStatus.PROCESSING
                    
                    await db.commit()
                    return submission
                    
                else:
                    # Handle API error
                    error_data = response.json() if response.content else {}
                    submission.ksef_status_code = response.status_code
                    submission.error_message = f"Failed to check status: {response.status_code}"
                    submission.error_details = error_data
                    
                    await db.commit()
                    
                    raise KSeFAPIError(
                        f"Failed to check submission status: {response.status_code}",
                        status_code=response.status_code,
                        response_data=error_data
                    )
                    
        except Exception as e:
            await db.rollback()
            if isinstance(e, (InvoiceError, KSeFAPIError)):
                raise
            raise InvoiceError(f"Failed to check submission status: {str(e)}") from e
