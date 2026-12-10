import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import json

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
sys.path.insert(0, "../data")

from core.schema import TenderOpportunity, RAGDocument


class TenderFeedScraper:
    """Scraper targeting SA National Treasury eTenders portal API and municipal procurement portals."""

    def __init__(self):
        domain = "etenders.gov.za"
        self.api_url = f"https://www.{domain}/Home/TenderOpportunities/?status=1"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest"
        }
        self.fallback_tenders: List[TenderOpportunity] = [
            TenderOpportunity(
                id="PWR 08/26",
                title="Leasing of Office Space (758m²) for Dept of Social Development in Mahikeng",
                issuer="North West - Department of Public Works and Roads",
                value="Open Tender (36 Months)",
                closing_date="2026-12-07",
                required_docs=["CSD Report", "SARS TCS PIN", "B-BBEE Sworn Affidavit", "MBD 4", "MBD 6.1", "PWR 08 FINAL.pdf"]
            ),
            TenderOpportunity(
                id="MMM-2026-C04",
                title="Supply & Delivery of Catering Services - Mangaung Municipal Event",
                issuer="Mangaung Metropolitan Municipality",
                value="R 185,000.00",
                closing_date=(datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d"),
                required_docs=["CSD Report", "SARS TCS PIN", "B-BBEE Sworn Affidavit", "MBD 4", "MBD 6.1"]
            ),
            TenderOpportunity(
                id="FSP-2026-T12",
                title="Local Transport & Logistics Services for Free State Health",
                issuer="Free State Dept of Health",
                value="R 420,000.00",
                closing_date=(datetime.now() + timedelta(days=15)).strftime("%Y-%m-%d"),
                required_docs=["CSD Report", "SARS TCS PIN", "3-Month Bank Summary", "MBD 4"]
            ),
            TenderOpportunity(
                id="JHB-2026-IT88",
                title="Maintenance & Support for Municipal IT & Security Infrastructure",
                issuer="City of Johannesburg Metro",
                value="R 890,000.00",
                closing_date=(datetime.now() + timedelta(days=21)).strftime("%Y-%m-%d"),
                required_docs=["CSD Report", "SARS TCS PIN", "COIDA Letter of Good Standing", "MBD 4", "MBD 6.1"]
            )
        ]

    def fetch_active_tenders(self, force_refresh: bool = False,category:str="Accomodation") -> List[TenderOpportunity]:
        """Fetch active tenders from live eTenders API endpoint or fallback data feed."""
        tenders = []
        if HAS_REQUESTS:
            try:
                scraped = self._scrape_etenders_api()
                if scraped:
                    for tender in scraped:          
                        if tender.category==category:
                            tenders.extend(tender)
            except Exception:
                pass

        if not tenders:
            tenders = self.fallback_tenders

        return tenders

    def _scrape_etenders_api(self) -> List[TenderOpportunity]:
        """Fetch and parse JSON payload directly from National Treasury eTenders API."""
        scraped_list = []
        try:
            resp = requests.get(self.api_url, headers=self.headers, timeout=5.0)
            if resp.status_code == 200:
                data = None
                try:
                    data = resp.json()
                except Exception:
                    data = json.loads(resp.text)

                if isinstance(data, list):
                    for item in data[:15]:
                        tender_obj = self._parse_etender_item(item)
                        if tender_obj:
                            scraped_list.append(tender_obj)
        except Exception:
            return []
        return scraped_list[:4]

    def _parse_etender_item(self, item: Dict[str, Any]) -> Optional[TenderOpportunity]:
        """Parse structured eTenders API record into domain TenderOpportunity."""
        try:
            tender_id = str(item.get("tender_No") or item.get("id") or "ET-2026").strip()
            dept = item.get("department") or "National Treasury eTenders"
            desc = item.get("description") or item.get("category") or "eTender Notice"
            cat = item.get("category")
            
            title = f"[{cat}] {desc}" if cat and cat not in desc else desc
            if len(title) > 120:
                title = title[:117] + "..."

            closing_raw = str(item.get("closing_Date") or item.get("cd") or "")
            closing_date = closing_raw.split("T")[0] if "T" in closing_raw else closing_raw
            if not closing_date or len(closing_date) < 8:
                closing_date = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")

            req_docs = ["CSD Report", "SARS TCS PIN", "B-BBEE Sworn Affidavit", "MBD 4", "MBD 6.1"]
            if item.get("sd") and isinstance(item["sd"], list):
                for doc in item["sd"]:
                    fn = doc.get("fileName")
                    if fn and fn not in req_docs:
                        req_docs.append(fn)

            return TenderOpportunity(
                id=tender_id,
                title=title,
                issuer=dept,
                value="Open Tender (eTenders)",
                closing_date=closing_date,
                required_docs=req_docs
            )
        except Exception:
            return None

    def convert_tenders_to_rag_docs(self, tenders: List[TenderOpportunity]) -> List[RAGDocument]:
        """Convert scraped tenders into RAGDocument chunks for vector search indexing."""
        rag_docs = []
        for t in tenders:
            doc_id = f"DOC-TENDER-{t.id.replace('/', '_').replace(' ', '_')}"
            content = (
                f"Tender Notice ID {t.id}: '{t.title}'. "
                f"Issuer: {t.issuer}. Estimated Contract Value: {t.value}. "
                f"Closing Date: {t.closing_date}. "
                f"Required Mandatory Documents: {', '.join(t.required_docs)}. "
                f"Evaluation Criteria: 80/20 Preference Point System (Price & B-BBEE status)."
            )
            rag_docs.append(
                RAGDocument(
                    doc_id=doc_id,
                    title=f"Active Tender: {t.title}",
                    doc_type="TENDER_SPEC",
                    content=content,
                    metadata={"tender_id": t.id, "issuer": t.issuer, "value": t.value, "closing_date": t.closing_date}
                )
            )
        return rag_docs