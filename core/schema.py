import os
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ComplianceStatus(BaseModel):
    csd_registered: bool = True
    csd_number: str = "MAAA0123456"
    csd_expiry_days: int = 5
    tax_compliant: bool = True
    tcs_pin: str = "9876543210"
    tcs_pin_expiry_days: int = 2
    bbbee_level: int = 1
    bbbee_affidavit_valid: bool = True
    coida_valid: bool = False
    cipc_annual_returns_due: bool = False

class FinancialOverview(BaseModel):
    rolling_revenue_12m: float = 245000.00
    estimated_vat_due: float = 0.0  # Below R1M compulsory VAT threshold
    provisional_tax_estimate: float = 14200.00
    last_receipt_logged: Optional[str] = "2026-10-25"
    bank_account_verified: bool = True


class TenderDocument(BaseModel):
    name: str
    url: str
    upload_date: Optional[str] = None

class TenderOpportunity(BaseModel):
    id: str  # e.g., "GMQ016/26-27"
    title: str
    category: str = "General"
    tender_type: str = "Tender"  # e.g., "Request for Quotation"
    issuer: str  # Organ of State, e.g., "George Municipality"
    province: str = "National"
    delivery_location: Optional[str] = None
    date_published: Optional[str] = None
    closing_date: str
    esubmission: bool = False
    contact_person: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    has_briefing: bool = False
    compulsory_briefing: bool = False
    briefing_details: Optional[str] = None
    value: str = "Not Specified (RFQ/Tender)"  # eTenders rarely lists price upfront
    required_docs: List[str] = Field(default_factory=lambda: ["CSD Report", "SARS TCS PIN", "MBD 4", "MBD 6.1"])
    documents: List[TenderDocument] = Field(default_factory=list)

class EncryptedCredential(BaseModel):
    service_name: str  # e.g., "SARS_eFiling", "CSD_Portal"
    ciphertext: str
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    key_fingerprint: str

class AuditLogEntry(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    action: str
    actor_id: str
    resource_accessed: str
    popia_purpose: str
    status: str = "SUCCESS"

class MockPortalResponse(BaseModel):
    portal_name: str
    status_code: int
    success: bool
    data: Dict[str, Any]
    error_message: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

class SMMEProfile(BaseModel):
    business_name: str = "Batho Beauty & Logistics"
    registration_number: str = "2021/890123/07"
    owner_name: str = "Nandi Mokwena"
    owner_id_number: str = "8901015000087"
    location: str = "Batho, Bloemfontein"
    compliance: ComplianceStatus = Field(default_factory=ComplianceStatus)
    financials: FinancialOverview = Field(default_factory=FinancialOverview)

class RAGDocument(BaseModel):
    doc_id: str
    title: str
    doc_type: str  # "REGULATION", "PDF_UPLOAD", "IMAGE_UPLOAD", "TEXT_NOTE"
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    user_id: Optional[str] = None
    chunk_id: Optional[str] = None
    parent_doc_id: Optional[str] = None
    chunk_index: int = 0
    embedding: Optional[List[float]] = None
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())