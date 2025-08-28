"""
API endpoints for interactive session management.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..models import InteractiveSessionStatus, InvoiceSubmissionStatus
from ..services.interactive_session_service import InteractiveSessionService
from ..services.invoice_submission_service import InvoiceSubmissionService
from ..core.exceptions import SessionError, KSeFAPIError, InvoiceError


router = APIRouter(prefix="/api/sessions/interactive", tags=["Interactive Sessions"])


# Request/Response Models
class OpenSessionRequest(BaseModel):
    """Request model for opening an interactive session."""
    user_id: str = Field(..., description="User ID")
    ksef_session_id: str = Field(..., description="KSeF authentication session ID")
    form_code_system: str = Field(default="FA (2)", description="Form code system")
    form_code_schema_version: str = Field(default="1-0E", description="Schema version")
    form_code_value: str = Field(default="FA", description="Form code value")


class SessionResponse(BaseModel):
    """Response model for interactive session."""
    id: str
    user_id: str
    ksef_session_id: str
    reference_number: Optional[str]
    form_code_system: str
    form_code_schema_version: str
    form_code_value: str
    status: InteractiveSessionStatus
    opened_at: Optional[str]
    closed_at: Optional[str]
    total_invoices_submitted: int
    successful_invoices: int
    failed_invoices: int
    error_message: Optional[str]
    created_at: str
    updated_at: str


class SubmitInvoiceRequest(BaseModel):
    """Request model for submitting an invoice."""
    invoice_xml_content: str = Field(..., description="Invoice XML content")
    invoice_id: Optional[str] = Field(None, description="Optional local invoice ID")
    offline_mode: bool = Field(default=False, description="Offline mode flag")
    hash_of_corrected_invoice: Optional[str] = Field(
        None, description="Hash of corrected invoice for technical corrections"
    )


class InvoiceSubmissionResponse(BaseModel):
    """Response model for invoice submission."""
    id: str
    interactive_session_id: str
    invoice_id: Optional[str]
    reference_number: Optional[str]
    ordinal_number: Optional[int]
    invoice_hash: str
    invoice_size: int
    encrypted_invoice_hash: Optional[str]
    encrypted_invoice_size: Optional[int]
    offline_mode: bool
    hash_of_corrected_invoice: Optional[str]
    status: InvoiceSubmissionStatus
    submitted_at: Optional[str]
    processed_at: Optional[str]
    ksef_number: Optional[str]
    receive_date: Optional[str]
    ksef_status_code: Optional[int]
    ksef_status_description: Optional[str]
    error_message: Optional[str]
    created_at: str
    updated_at: str


# Initialize services
interactive_session_service = InteractiveSessionService()
invoice_submission_service = InvoiceSubmissionService()


@router.post("/open", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def open_interactive_session(
    request: OpenSessionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Open a new interactive session with KSeF.
    
    Args:
        request: Session opening request
        db: Database session
        
    Returns:
        Created interactive session
        
    Raises:
        HTTPException: If session creation fails
    """
    try:
        session = await interactive_session_service.open_session(
            db=db,
            user_id=request.user_id,
            ksef_session_id=request.ksef_session_id,
            form_code_system=request.form_code_system,
            form_code_schema_version=request.form_code_schema_version,
            form_code_value=request.form_code_value
        )
        
        return SessionResponse(
            id=session.id,
            user_id=session.user_id,
            ksef_session_id=session.ksef_session_id,
            reference_number=session.reference_number,
            form_code_system=session.form_code_system,
            form_code_schema_version=session.form_code_schema_version,
            form_code_value=session.form_code_value,
            status=session.status,
            opened_at=session.opened_at.isoformat() if session.opened_at else None,
            closed_at=session.closed_at.isoformat() if session.closed_at else None,
            total_invoices_submitted=session.total_invoices_submitted,
            successful_invoices=session.successful_invoices,
            failed_invoices=session.failed_invoices,
            error_message=session.error_message,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat()
        )
        
    except SessionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except KSeFAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"KSeF API error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/{session_id}", response_model=SessionResponse)
async def get_interactive_session(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get interactive session by ID.
    
    Args:
        session_id: Interactive session ID
        db: Database session
        
    Returns:
        Interactive session details
        
    Raises:
        HTTPException: If session not found
    """
    session = await interactive_session_service.get_session(db, session_id)
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Interactive session {session_id} not found"
        )
    
    return SessionResponse(
        id=session.id,
        user_id=session.user_id,
        ksef_session_id=session.ksef_session_id,
        reference_number=session.reference_number,
        form_code_system=session.form_code_system,
        form_code_schema_version=session.form_code_schema_version,
        form_code_value=session.form_code_value,
        status=session.status,
        opened_at=session.opened_at.isoformat() if session.opened_at else None,
        closed_at=session.closed_at.isoformat() if session.closed_at else None,
        total_invoices_submitted=session.total_invoices_submitted,
        successful_invoices=session.successful_invoices,
        failed_invoices=session.failed_invoices,
        error_message=session.error_message,
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat()
    )


@router.get("/user/{user_id}", response_model=List[SessionResponse])
async def get_user_sessions(
    user_id: str,
    status_filter: Optional[InteractiveSessionStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get interactive sessions for a user.
    
    Args:
        user_id: User ID
        status_filter: Optional status filter
        db: Database session
        
    Returns:
        List of interactive sessions
    """
    sessions = await interactive_session_service.get_user_sessions(
        db, user_id, status_filter
    )
    
    return [
        SessionResponse(
            id=session.id,
            user_id=session.user_id,
            ksef_session_id=session.ksef_session_id,
            reference_number=session.reference_number,
            form_code_system=session.form_code_system,
            form_code_schema_version=session.form_code_schema_version,
            form_code_value=session.form_code_value,
            status=session.status,
            opened_at=session.opened_at.isoformat() if session.opened_at else None,
            closed_at=session.closed_at.isoformat() if session.closed_at else None,
            total_invoices_submitted=session.total_invoices_submitted,
            successful_invoices=session.successful_invoices,
            failed_invoices=session.failed_invoices,
            error_message=session.error_message,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat()
        )
        for session in sessions
    ]


@router.post("/{session_id}/close", response_model=SessionResponse)
async def close_interactive_session(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Close an interactive session.
    
    Args:
        session_id: Interactive session ID
        db: Database session
        
    Returns:
        Updated interactive session
        
    Raises:
        HTTPException: If session cannot be closed
    """
    try:
        session = await interactive_session_service.close_session(db, session_id)
        
        return SessionResponse(
            id=session.id,
            user_id=session.user_id,
            ksef_session_id=session.ksef_session_id,
            reference_number=session.reference_number,
            form_code_system=session.form_code_system,
            form_code_schema_version=session.form_code_schema_version,
            form_code_value=session.form_code_value,
            status=session.status,
            opened_at=session.opened_at.isoformat() if session.opened_at else None,
            closed_at=session.closed_at.isoformat() if session.closed_at else None,
            total_invoices_submitted=session.total_invoices_submitted,
            successful_invoices=session.successful_invoices,
            failed_invoices=session.failed_invoices,
            error_message=session.error_message,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat()
        )
        
    except SessionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except KSeFAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"KSeF API error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/{session_id}/invoices", response_model=InvoiceSubmissionResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_invoice(
    session_id: str,
    request: SubmitInvoiceRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Submit an invoice through an interactive session.

    Args:
        session_id: Interactive session ID
        request: Invoice submission request
        db: Database session

    Returns:
        Created invoice submission

    Raises:
        HTTPException: If invoice submission fails
    """
    try:
        submission = await invoice_submission_service.submit_invoice(
            db=db,
            interactive_session_id=session_id,
            invoice_xml_content=request.invoice_xml_content,
            invoice_id=request.invoice_id,
            offline_mode=request.offline_mode,
            hash_of_corrected_invoice=request.hash_of_corrected_invoice
        )

        return InvoiceSubmissionResponse(
            id=submission.id,
            interactive_session_id=submission.interactive_session_id,
            invoice_id=submission.invoice_id,
            reference_number=submission.reference_number,
            ordinal_number=submission.ordinal_number,
            invoice_hash=submission.invoice_hash,
            invoice_size=submission.invoice_size,
            encrypted_invoice_hash=submission.encrypted_invoice_hash,
            encrypted_invoice_size=submission.encrypted_invoice_size,
            offline_mode=submission.offline_mode,
            hash_of_corrected_invoice=submission.hash_of_corrected_invoice,
            status=submission.status,
            submitted_at=submission.submitted_at.isoformat() if submission.submitted_at else None,
            processed_at=submission.processed_at.isoformat() if submission.processed_at else None,
            ksef_number=submission.ksef_number,
            receive_date=submission.receive_date.isoformat() if submission.receive_date else None,
            ksef_status_code=submission.ksef_status_code,
            ksef_status_description=submission.ksef_status_description,
            error_message=submission.error_message,
            created_at=submission.created_at.isoformat(),
            updated_at=submission.updated_at.isoformat()
        )

    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except KSeFAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"KSeF API error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/{session_id}/invoices", response_model=List[InvoiceSubmissionResponse])
async def get_session_invoices(
    session_id: str,
    status_filter: Optional[InvoiceSubmissionStatus] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get invoice submissions for an interactive session.

    Args:
        session_id: Interactive session ID
        status_filter: Optional status filter
        db: Database session

    Returns:
        List of invoice submissions
    """
    submissions = await invoice_submission_service.get_session_submissions(
        db, session_id, status_filter
    )

    return [
        InvoiceSubmissionResponse(
            id=submission.id,
            interactive_session_id=submission.interactive_session_id,
            invoice_id=submission.invoice_id,
            reference_number=submission.reference_number,
            ordinal_number=submission.ordinal_number,
            invoice_hash=submission.invoice_hash,
            invoice_size=submission.invoice_size,
            encrypted_invoice_hash=submission.encrypted_invoice_hash,
            encrypted_invoice_size=submission.encrypted_invoice_size,
            offline_mode=submission.offline_mode,
            hash_of_corrected_invoice=submission.hash_of_corrected_invoice,
            status=submission.status,
            submitted_at=submission.submitted_at.isoformat() if submission.submitted_at else None,
            processed_at=submission.processed_at.isoformat() if submission.processed_at else None,
            ksef_number=submission.ksef_number,
            receive_date=submission.receive_date.isoformat() if submission.receive_date else None,
            ksef_status_code=submission.ksef_status_code,
            ksef_status_description=submission.ksef_status_description,
            error_message=submission.error_message,
            created_at=submission.created_at.isoformat(),
            updated_at=submission.updated_at.isoformat()
        )
        for submission in submissions
    ]


@router.get("/invoices/{submission_id}", response_model=InvoiceSubmissionResponse)
async def get_invoice_submission(
    submission_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get invoice submission by ID.

    Args:
        submission_id: Invoice submission ID
        db: Database session

    Returns:
        Invoice submission details

    Raises:
        HTTPException: If submission not found
    """
    submission = await invoice_submission_service.get_submission(db, submission_id)

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice submission {submission_id} not found"
        )

    return InvoiceSubmissionResponse(
        id=submission.id,
        interactive_session_id=submission.interactive_session_id,
        invoice_id=submission.invoice_id,
        reference_number=submission.reference_number,
        ordinal_number=submission.ordinal_number,
        invoice_hash=submission.invoice_hash,
        invoice_size=submission.invoice_size,
        encrypted_invoice_hash=submission.encrypted_invoice_hash,
        encrypted_invoice_size=submission.encrypted_invoice_size,
        offline_mode=submission.offline_mode,
        hash_of_corrected_invoice=submission.hash_of_corrected_invoice,
        status=submission.status,
        submitted_at=submission.submitted_at.isoformat() if submission.submitted_at else None,
        processed_at=submission.processed_at.isoformat() if submission.processed_at else None,
        ksef_number=submission.ksef_number,
        receive_date=submission.receive_date.isoformat() if submission.receive_date else None,
        ksef_status_code=submission.ksef_status_code,
        ksef_status_description=submission.ksef_status_description,
        error_message=submission.error_message,
        created_at=submission.created_at.isoformat(),
        updated_at=submission.updated_at.isoformat()
    )


@router.post("/invoices/{submission_id}/check-status", response_model=InvoiceSubmissionResponse)
async def check_invoice_status(
    submission_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Check and update the status of an invoice submission.

    Args:
        submission_id: Invoice submission ID
        db: Database session

    Returns:
        Updated invoice submission

    Raises:
        HTTPException: If status check fails
    """
    try:
        submission = await invoice_submission_service.check_submission_status(
            db, submission_id
        )

        return InvoiceSubmissionResponse(
            id=submission.id,
            interactive_session_id=submission.interactive_session_id,
            invoice_id=submission.invoice_id,
            reference_number=submission.reference_number,
            ordinal_number=submission.ordinal_number,
            invoice_hash=submission.invoice_hash,
            invoice_size=submission.invoice_size,
            encrypted_invoice_hash=submission.encrypted_invoice_hash,
            encrypted_invoice_size=submission.encrypted_invoice_size,
            offline_mode=submission.offline_mode,
            hash_of_corrected_invoice=submission.hash_of_corrected_invoice,
            status=submission.status,
            submitted_at=submission.submitted_at.isoformat() if submission.submitted_at else None,
            processed_at=submission.processed_at.isoformat() if submission.processed_at else None,
            ksef_number=submission.ksef_number,
            receive_date=submission.receive_date.isoformat() if submission.receive_date else None,
            ksef_status_code=submission.ksef_status_code,
            ksef_status_description=submission.ksef_status_description,
            error_message=submission.error_message,
            created_at=submission.created_at.isoformat(),
            updated_at=submission.updated_at.isoformat()
        )

    except InvoiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except KSeFAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"KSeF API error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )
