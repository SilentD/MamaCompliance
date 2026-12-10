from typing import List
try:
    from core.schema import RAGDocument
except ImportError:
    from schema import RAGDocument

STATIC_REGULATORY_DOCS: List[RAGDocument] = [
    RAGDocument(
        doc_id="DOC-SCM-001",
        title="National Treasury SCM Instruction & Preferential Procurement Regulations 2022",
        doc_type="REGULATION",
        content=(
            "Under the Preferential Procurement Regulations of 2022, organ of state tenders below R50,000,000 "
            "evaluate bids using the 80/20 preference point system (80 points price, 20 points B-BBEE status). "
            "Tenders above R50,000,000 apply the 90/10 system. Bidders must submit completed MBD 4 (Declaration of Interest) "
            "and MBD 6.1 preference claim forms along with an active CSD registration summary and valid SARS TCS PIN."
        ),
        metadata={"category": "SCM Procurement", "authority": "National Treasury"}
    ),
    RAGDocument(
        doc_id="DOC-SARS-002",
        title="SARS Tax Compliance Status (TCS) System & Provisional Tax Guidelines",
        doc_type="REGULATION",
        content=(
            "A SARS Tax Compliance Status (TCS) PIN is issued electronically via eFiling and remains active for 365 days. "
            "Organs of state verify compliance on the Central Supplier Database (CSD) using this PIN. "
            "Small Business Corporations (SBCs) earning up to R1,000,000 qualify for preferential provisional tax rates (0% on first R95,750)."
        ),
        metadata={"category": "Taxation", "authority": "SARS"}
    ),
    RAGDocument(
        doc_id="DOC-SEFA-003",
        title="SEFA Micro-loan & Purchase Order (PO) Funding Pre-qualification Matrix",
        doc_type="REGULATION",
        content=(
            "The Small Enterprise Finance Agency (SEFA) offers Micro-loans ranging from R20,000 to R250,000 for qualifying SMMEs. "
            "Pre-qualification requires: 100% tax compliance, an active CSD profile, 12-month rolling revenue of at least R50,000, "
            "and valid B-BBEE EME sworn affidavit. Purchase Order (PO) funding covers up to 100% of municipal tender delivery costs."
        ),
        metadata={"category": "Capital Access", "authority": "SEFA"}
    ),
    RAGDocument(
        doc_id="DOC-COIDA-004",
        title="Compensation for Occupational Injuries and Diseases Act (COIDA) Guidelines",
        doc_type="REGULATION",
        content=(
            "A valid COIDA Letter of Good Standing proves employer assessment fees are up to date with the Compensation Fund. "
            "Municipal tenders in logistics, catering, construction, and events strictly mandate an active COIDA Letter of Good Standing."
        ),
        metadata={"category": "Labour & Safety", "authority": "Department of Employment & Labour"}
    )
]