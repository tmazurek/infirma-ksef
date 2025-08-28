// Authentication types
export interface AuthenticationRequest {
  ksef_token: string;
  context_identifier_type: 'nip' | 'pesel' | 'regon';
  context_identifier_value: string;
  user_id: string;
}

export interface AuthenticationResponse {
  session_id: string;
  reference_number: string;
  status: string;
  message: string;
}

export interface SessionStatusResponse {
  session_id: string;
  status: string;
  reference_number: string;
  created_at: string;
  updated_at: string;
  error_message?: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  access_token_expires_at: string;
  refresh_token_expires_at: string;
}

// Invoice types
export interface InvoiceQueryRequest {
  session_id: string;
  date_from: string;
  date_to: string;
  invoice_type?: 'sales' | 'purchase';
  page_size?: number;
  page_offset?: number;
}

export interface InvoiceQueryResponse {
  invoices: Invoice[];
  total_count: number;
  has_more: boolean;
}

export interface Invoice {
  id: string;
  ksef_number: string;
  invoice_number: string;
  issue_date: string;
  seller_name: string;
  buyer_name: string;
  total_amount: number;
  currency: string;
  invoice_type: 'sales' | 'purchase';
  status: string;
  created_at: string;
  updated_at: string;
}

export interface InvoiceRetrievalRequest {
  session_id: string;
  ksef_number: string;
  store_locally?: boolean;
}

export interface InvoiceRetrievalResponse {
  invoice: Invoice;
  xml_content: string;
  stored_locally: boolean;
}

// Tax calculation types
export interface TaxCalculationRequest {
  user_id: string;
  year: number;
  month: number;
}

export interface VATCalculationResponse {
  calculation_id: string;
  user_id: string;
  period: string;
  sales_vat: number;
  purchase_vat: number;
  vat_to_pay: number;
  vat_refund: number;
  invoice_count: number;
  created_at: string;
}

export interface PITCalculationResponse {
  calculation_id: string;
  user_id: string;
  period: string;
  gross_income: number;
  deductible_expenses: number;
  taxable_income: number;
  tax_rate: number;
  tax_amount: number;
  created_at: string;
}

export interface ZUSCalculationResponse {
  calculation_id: string;
  user_id: string;
  period: string;
  gross_income: number;
  social_base: number;
  health_base: number;
  social_contribution: number;
  health_contribution: number;
  total_contribution: number;
  created_at: string;
}

// Interactive session types
export interface SessionOpenRequest {
  user_id: string;
  ksef_session_id: string;
}

export interface SessionResponse {
  session_id: string;
  user_id: string;
  ksef_session_id: string;
  reference_number: string;
  status: string;
  opened_at: string;
  closed_at?: string;
}

export interface InvoiceSubmissionRequest {
  session_id: string;
  invoice_xml: string;
  invoice_hash: string;
}

export interface InvoiceSubmissionResponse {
  submission_id: string;
  session_id: string;
  reference_number: string;
  status: string;
  submitted_at: string;
}

// Common types
export interface User {
  id: string;
  email: string;
  name: string;
  nip?: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface ErrorResponse {
  detail: string;
  type?: string;
  status_code: number;
}
