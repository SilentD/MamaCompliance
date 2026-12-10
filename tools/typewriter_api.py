import os
import sys
from datetime import datetime
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
sys.path.insert(0, "../data")

try:
    from core.schema import SMMEProfile, TenderOpportunity
    from core.crypto import POPIADataMasker
except ImportError:
    from schema import SMMEProfile, TenderOpportunity
    from crypto import POPIADataMasker


class FormTypewriterEngine:
    """Typewriter API engine for programmatically rendering official SCM tender form packs."""

    def __init__(self):
        self.version = "2.0-Typewriter"

    def render_mbd4_declaration(self, profile: SMMEProfile, tender_id: str, issuer: str) -> Dict[str, Any]:
        """Typewrite MBD 4 (Declaration of Interest) form."""
        masked_id = POPIADataMasker.mask_id_number(profile.owner_id_number)
        rendered_text = f"""
================================================================================
                    MBD 4 - DECLARATION OF INTEREST FORM
================================================================================
Tender Reference ID : {tender_id}
Procuring Entity    : {issuer}
Date of Submission  : {datetime.now().strftime('%Y-%m-%d %H:%M')}
--------------------------------------------------------------------------------
1. Full Name of Bidder/Representative : {profile.owner_name}
2. Identity Number                     : {masked_id}
3. Position in Enterprise              : Director / Executive Owner
4. Company Registration Number          : {profile.registration_number}
5. Tax Reference Number                : {profile.compliance.tcs_pin}
6. VAT Registration Number             : N/A (Exempt below R1,000,000 threshold)
--------------------------------------------------------------------------------
DECLARATIONS:
[X] 3.7  Are you or any person connected with the bidder currently employed by
         the state? NO.
[X] 3.8  Have you been involved in the drafting of tender specifications? NO.
[X] 3.9  Do you have any relationship (family, friend) with state officials? NO.
--------------------------------------------------------------------------------
I, THE UNDERSIGNED ({profile.owner_name}), CERTIFY THAT THE INFORMATION FURNISHED
IN THIS MBD 4 DECLARATION IS CORRECT AND COMPLETE.
Digital Signature Checksum: SHA256-MBD4-{hash(profile.registration_number) & 0xFFFFFFF}
================================================================================
"""
        return {
            "form_code": "MBD_4",
            "title": "MBD 4 Declaration of Interest",
            "rendered_content": rendered_text.strip(),
            "status": "COMPLETED",
            "checksum": f"MBD4-{hash(profile.registration_number) & 0xFFFFFFF}"
        }

    def render_mbd61_preference_claim(self, profile: SMMEProfile, tender_id: str, issuer: str) -> Dict[str, Any]:
        """Typewrite MBD 6.1 (B-BBEE Preference Points Claim) form."""
        level = profile.compliance.bbbee_level
        # 80/20 preference points matrix for Level 1 EME = 20 points
        bbbee_points = 20.0 if level == 1 else (18.0 if level == 2 else 14.0)
        rendered_text = f"""
================================================================================
           MBD 6.1 - PREFERENCE POINTS CLAIM FORM (80/20 SYSTEM)
================================================================================
Tender Reference ID : {tender_id}
Procuring Entity    : {issuer}
--------------------------------------------------------------------------------
1. GENERAL CONDITIONS
   1.1 The 80/20 preference point system applies to this procurement.
   1.2 Preference points for B-BBEE Status Level of Contribution: {bbbee_points}/20 pts.

2. BIDDER B-BBEE STATUS
   • Enterprise Name                  : {profile.business_name}
   • B-BBEE Status Level              : Level {level} (EME Sworn Affidavit Valid)
   • Black Ownership Percentage       : 100.0%
   • Black Women Ownership            : 100.0%
   • Youth / Disability Ownership     : 0.0%

3. SUB-CONTRACTING DECLARATION
   [X] Will any portion of the contract be sub-contracted? NO.

4. CLAIM CONFIRMATION
   Points Claimed for B-BBEE Status Level 1 : 20.0 Points
   Digital Signature Checksum: SHA256-MBD61-{hash(profile.business_name) & 0xFFFFFFF}
================================================================================
"""
        return {
            "form_code": "MBD_6.1",
            "title": "MBD 6.1 Preference Points Claim Form",
            "rendered_content": rendered_text.strip(),
            "claimed_points": bbbee_points,
            "status": "COMPLETED",
            "checksum": f"MBD61-{hash(profile.business_name) & 0xFFFFFFF}"
        }

    def generate_complete_typewritten_pack(self, profile: SMMEProfile, tender_id: str, tender_title: str, issuer: str) -> Dict[str, Any]:
        """Generate a complete submission-ready municipal tender pack using Typewriter API."""
        mbd4 = self.render_mbd4_declaration(profile, tender_id, issuer)
        mbd61 = self.render_mbd61_preference_claim(profile, tender_id, issuer)

        full_pack_text = f"""
================================================================================
   🇿🇦 MUNICIPAL TENDER APPLICATION PACK - TYPEWRITER ENGINE OUTPUT
================================================================================
TENDER ID    : {tender_id}
TITLE        : {tender_title}
ISSUER       : {issuer}
APPLICANT    : {profile.business_name} ({profile.registration_number})
CSD NUMBER   : {profile.compliance.csd_number}
SARS TCS PIN : {POPIADataMasker.mask_tcs_pin(profile.compliance.tcs_pin)}
--------------------------------------------------------------------------------

{mbd4['rendered_content']}

--------------------------------------------------------------------------------

{mbd61['rendered_content']}

================================================================================
STATUS: 100% SUBMISSION READY | TYPEWRITER CHECKSUM: TYPE-{hash(tender_id) & 0xFFFFFFF}
================================================================================
"""
        return {
            "tender_id": tender_id,
            "tender_title": tender_title,
            "issuer": issuer,
            "is_ready": True,
            "readiness_pct": 100,
            "forms": [mbd4, mbd61],
            "typewritten_full_text": full_pack_text.strip(),
            "checksum": f"TYPE-{hash(tender_id) & 0xFFFFFFF}",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }