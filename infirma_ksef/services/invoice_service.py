"""
KSeF Invoice Management Service.

This service handles invoice querying, retrieval, and management operations
with the KSeF API system.
"""

import httpx
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional, Dict, Any, Tuple
from xml.etree import ElementTree as ET

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from infirma_ksef.config import get_settings
from infirma_ksef.models.invoice import Invoice, InvoiceItem, InvoiceStatus, InvoiceType
from infirma_ksef.models.ksef_session import KSeFSession, SessionStatus


class KSeFInvoiceError(Exception):
    """Exception raised for KSeF invoice operations."""
    pass


class InvoiceService:
    """Service for managing invoices through KSeF API."""
    
    def __init__(self):
        self.settings = get_settings()
        self.base_url = (
            self.settings.ksef_test_api_base_url 
            if self.settings.ksef_use_test_environment 
            else self.settings.ksef_api_base_url
        )
    
    async def query_invoices(
        self,
        session: KSeFSession,
        subject_type: str,
        date_from: date,
        date_to: date,
        date_type: str = "Issue",
        page_offset: int = 0,
        page_size: int = 10,
        ksef_number: Optional[str] = None,
        invoice_number: Optional[str] = None,
        seller_identifier: Optional[str] = None,
        buyer_identifier: Optional[str] = None,
        amount_from: Optional[Decimal] = None,
        amount_to: Optional[Decimal] = None,
        amount_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Query invoices from KSeF API.
        
        Args:
            session: Authenticated KSeF session
            subject_type: Type of subject (Subject1, Subject2, Subject3, SubjectAuthorized)
            date_from: Start date for query
            date_to: End date for query
            date_type: Type of date filter (Issue, Invoicing, Acquisition, Hidden)
            page_offset: Page offset for pagination
            page_size: Number of results per page
            ksef_number: Optional KSeF number filter
            invoice_number: Optional invoice number filter
            seller_identifier: Optional seller identifier filter
            buyer_identifier: Optional buyer identifier filter
            amount_from: Optional minimum amount filter
            amount_to: Optional maximum amount filter
            amount_type: Optional amount type (Brutto, Netto, Vat)
            
        Returns:
            Dictionary containing query results and metadata
        """
        if session.status != SessionStatus.ACTIVE:
            raise KSeFInvoiceError("Session must be active to query invoices")
        
        if not session.access_token:
            raise KSeFInvoiceError("Session must have valid access token")
        
        # Build query request
        query_request = {
            "subjectType": subject_type,
            "dateRange": {
                "dateType": date_type,
                "from": date_from.isoformat(),
                "to": date_to.isoformat()
            }
        }
        
        # Add optional filters
        if ksef_number:
            query_request["ksefNumber"] = ksef_number
        
        if invoice_number:
            query_request["invoiceNumber"] = invoice_number
        
        if seller_identifier:
            query_request["seller"] = {"identifier": seller_identifier}
        
        if buyer_identifier:
            query_request["buyer"] = {"identifier": buyer_identifier}
        
        if amount_from is not None or amount_to is not None:
            amount_filter = {}
            if amount_type:
                amount_filter["type"] = amount_type
            if amount_from is not None:
                amount_filter["from"] = float(amount_from)
            if amount_to is not None:
                amount_filter["to"] = float(amount_to)
            query_request["amount"] = amount_filter
        
        # Make API request
        headers = {
            "Authorization": f"Bearer {session.access_token}",
            "Content-Type": "application/json"
        }
        
        params = {
            "pageOffset": page_offset,
            "pageSize": page_size
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/v2/invoices/query",
                    json=query_request,
                    headers=headers,
                    params=params
                )
                response.raise_for_status()
                
                return response.json()
                
            except httpx.HTTPError as e:
                raise KSeFInvoiceError(f"Failed to query invoices: {e}")
    
    async def get_invoice_by_ksef_number(
        self,
        session: KSeFSession,
        ksef_number: str
    ) -> str:
        """
        Retrieve invoice XML content by KSeF number.
        
        Args:
            session: Authenticated KSeF session
            ksef_number: KSeF number of the invoice
            
        Returns:
            XML content of the invoice
        """
        if session.status != SessionStatus.ACTIVE:
            raise KSeFInvoiceError("Session must be active to retrieve invoices")
        
        if not session.access_token:
            raise KSeFInvoiceError("Session must have valid access token")
        
        headers = {
            "Authorization": f"Bearer {session.access_token}",
            "Accept": "application/xml"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/api/v2/invoices/ksef/{ksef_number}",
                    headers=headers
                )
                response.raise_for_status()
                
                return response.text
                
            except httpx.HTTPError as e:
                raise KSeFInvoiceError(f"Failed to retrieve invoice {ksef_number}: {e}")
    
    async def download_invoice_with_metadata(
        self,
        session: KSeFSession,
        ksef_number: str,
        invoice_metadata: Dict[str, Any]
    ) -> str:
        """
        Download invoice using KSeF number and metadata verification.
        
        Args:
            session: Authenticated KSeF session
            ksef_number: KSeF number of the invoice
            invoice_metadata: Metadata for verification
            
        Returns:
            XML content of the invoice
        """
        if session.status != SessionStatus.ACTIVE:
            raise KSeFInvoiceError("Session must be active to download invoices")
        
        if not session.access_token:
            raise KSeFInvoiceError("Session must have valid access token")
        
        download_request = {
            "ksefNumber": ksef_number,
            "invoiceMetadata": invoice_metadata
        }
        
        headers = {
            "Authorization": f"Bearer {session.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/xml"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/v2/invoices/download",
                    json=download_request,
                    headers=headers
                )
                response.raise_for_status()
                
                return response.text
                
            except httpx.HTTPError as e:
                raise KSeFInvoiceError(f"Failed to download invoice {ksef_number}: {e}")
    
    def parse_invoice_xml(self, xml_content: str) -> Dict[str, Any]:
        """
        Parse invoice XML content and extract structured data.
        
        Args:
            xml_content: XML content of the invoice
            
        Returns:
            Dictionary containing parsed invoice data
        """
        try:
            root = ET.fromstring(xml_content)
            
            # This is a simplified parser - in production, you'd need
            # a more comprehensive parser for the full KSeF XML schema
            invoice_data = {
                "xml_content": xml_content,
                "parsed_at": datetime.utcnow(),
                "parser_version": "1.0"
            }
            
            # Extract basic invoice information
            # Note: This would need to be expanded based on the actual KSeF XML schema
            
            return invoice_data
            
        except ET.ParseError as e:
            raise KSeFInvoiceError(f"Failed to parse invoice XML: {e}")
    
    async def store_invoice(
        self,
        db: AsyncSession,
        invoice_data: Dict[str, Any],
        ksef_number: str,
        xml_content: str,
        invoice_type: InvoiceType = InvoiceType.PURCHASE
    ) -> Invoice:
        """
        Store invoice data in the local database.
        
        Args:
            db: Database session
            invoice_data: Parsed invoice data
            ksef_number: KSeF number
            xml_content: Original XML content
            invoice_type: Type of invoice (sales/purchase)
            
        Returns:
            Created Invoice instance
        """
        # Create invoice record
        invoice = Invoice(
            ksef_number=ksef_number,
            invoice_type=invoice_type,
            status=InvoiceStatus.ACCEPTED,
            xml_content=xml_content,
            invoice_metadata=invoice_data,
            processed_at=datetime.utcnow(),
            
            # These would be extracted from the parsed XML in a real implementation
            invoice_number=invoice_data.get("invoice_number", "UNKNOWN"),
            issue_date=date.today(),  # Would be parsed from XML
            seller_name=invoice_data.get("seller_name", "UNKNOWN"),
            seller_nip=invoice_data.get("seller_nip", "0000000000"),
            buyer_name=invoice_data.get("buyer_name", "UNKNOWN"),
            net_amount=Decimal("0.00"),  # Would be parsed from XML
            vat_amount=Decimal("0.00"),  # Would be parsed from XML
            gross_amount=Decimal("0.00"),  # Would be parsed from XML
        )
        
        db.add(invoice)
        await db.commit()
        await db.refresh(invoice)
        
        return invoice
    
    async def get_local_invoices(
        self,
        db: AsyncSession,
        invoice_type: Optional[InvoiceType] = None,
        status: Optional[InvoiceStatus] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Invoice]:
        """
        Retrieve invoices from local database.
        
        Args:
            db: Database session
            invoice_type: Optional filter by invoice type
            status: Optional filter by status
            date_from: Optional start date filter
            date_to: Optional end date filter
            limit: Maximum number of results
            offset: Offset for pagination
            
        Returns:
            List of Invoice instances
        """
        query = select(Invoice)
        
        # Apply filters
        conditions = []
        
        if invoice_type:
            conditions.append(Invoice.invoice_type == invoice_type)
        
        if status:
            conditions.append(Invoice.status == status)
        
        if date_from:
            conditions.append(Invoice.issue_date >= date_from)
        
        if date_to:
            conditions.append(Invoice.issue_date <= date_to)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.offset(offset).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
