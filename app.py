import os
import sys
from datetime import datetime
import json
import streamlit as st

# Setup modular import paths cleanly
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.schema import SMMEProfile, TenderOpportunity, RAGDocument
from core.crypto import POPIADataMasker
from data.db_adapter import MongoDBAdapter
from core.auth import AuthManager
from agents.orchestrator import ModularADKOrchestrator
from rag.doc_loader import MultimodalDocLoader

# 1. Page Configuration
st.set_page_config(
    page_title="SMME Compliance-to-Capital Engine",
    page_icon="🇿🇦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom South African Executive Theme
st.markdown("""
<style>
    .stApp {
        background-color: #0F172A;
        color: #F8FAFC;
    }
    .header-container {
        background: linear-gradient(135deg, #007A4D 0%, #0B192C 60%, #FFB800 100%);
        padding: 20px;
        border-radius: 12px;
        margin-bottom: 16px;
    }
    .header-title {
        color: #FFFFFF;
        font-size: 26px;
        font-weight: 800;
        margin: 0;
    }
    .header-subtitle {
        color: #E2E8F0;
        font-size: 14px;
        margin-top: 4px;
    }
    .metric-card {
        background: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 12px;
        text-align: center;
    }
    .metric-value {
        font-size: 20px;
        font-weight: 700;
        color: #38BDF8;
    }
    .metric-label {
        font-size: 11px;
        color: #94A3B8;
        text-transform: uppercase;
    }
    .badge-success {
        background-color: #065F46;
        color: #34D399;
        padding: 3px 8px;
        border-radius: 16px;
        font-size: 11px;
        font-weight: 600;
    }
    .badge-warning {
        background-color: #78350F;
        color: #FBBF24;
        padding: 3px 8px;
        border-radius: 16px;
        font-size: 11px;
        font-weight: 600;
    }
    .badge-danger {
        background-color: #7F1D1D;
        color: #FCA5A5;
        padding: 3px 8px;
        border-radius: 16px;
        font-size: 11px;
        font-weight: 600;
    }
    .chat-bubble-user {
        background-color: #075E54;
        color: #FFFFFF;
        padding: 10px 14px;
        border-radius: 10px 10px 2px 10px;
        margin-bottom: 8px;
        max-width: 85%;
        margin-left: auto;
    }
    .chat-bubble-agent {
        background-color: #1E293B;
        border-left: 4px solid #FFB800;
        color: #F8FAFC;
        padding: 10px 14px;
        border-radius: 10px 10px 10px 2px;
        margin-bottom: 8px;
        max-width: 90%;
    }
    .panel-card {
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
</style>
""", unsafe_allow_html=True)

# 2. State & Engine Initialization
if "db" not in st.session_state:
    st.session_state.db = MongoDBAdapter(st.secrets["MONGO_URI"])

if "user" not in st.session_state:
    st.session_state.user = {
        "user_id": "usr_nandi_batho",
        "email": "nandi@bathobeauty.co.za",
        "business_name": "Batho Beauty & Logistics"
    }

if "session_id" not in st.session_state:
    st.session_state.session_id = "sess_default_001"

if "smme" not in st.session_state:
    st.session_state.smme = st.session_state.db.get_smme_profile(st.session_state.user["user_id"])

if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = ModularADKOrchestrator(st.secrets["GROQ_API_KEY"])

if "messages" not in st.session_state:
    history = st.session_state.db.get_chat_history(st.session_state.user["user_id"], st.session_state.session_id)
    if history:
        st.session_state.messages = history
    else:
        st.session_state.messages = [
            {
                "role": "assistant",
                "agent": "MasterOrchestrator (ADK)",
                "content": (
                    "**Molo Nandi!** I am your ADK Master Compliance-to-Capital Orchestrator. "
                    "I am monitoring your CSD profile, SARS Tax PIN, and active municipal tenders in Bloemfontein 24/7.\n\n"
                    "Try asking: 'Refresh my tax PIN', 'Apply for catering tender', 'Log sale of R2,500', or 'What are the SCM procurement rules?'"
                ),
                "timestamp": datetime.now().strftime("%H:%M"),
            }
        ]

if "studio_artifacts" not in st.session_state:
    st.session_state.studio_artifacts = {
        "tender_packs": [],
        "financial_ledgers": [],
        "compliance_docs": []
    }

SAMPLE_TENDERS = [
    TenderOpportunity(
        id="MMM-2026-C04",
        title="Supply & Delivery of Catering Services - Mangaung Municipal Event",
        issuer="Mangaung Metropolitan Municipality",
        value="R 185,000.00",
        closing_date="2026-11-15",
        required_docs=["CSD Report", "SARS TCS PIN", "B-BBEE Sworn Affidavit", "MBD 4", "MBD 6.1"],
    ),
    TenderOpportunity(
        id="FSP-2026-T12",
        title="Local Transport & Logistics Services for Free State Health",
        issuer="Free State Dept of Health",
        value="R 420,000.00",
        closing_date="2026-11-20",
        required_docs=["CSD Report", "SARS TCS PIN", "3-Month Bank Summary", "MBD 4"],
    ),
]

# Helper Function: Persist Action to DB & Session
def persist_action(prompt_text: str, res: dict):
    user_id = st.session_state.user["user_id"]
    session_id = st.session_state.session_id
    
    st.session_state.smme = res["updated_profile"]
    st.session_state.db.save_smme_profile(user_id, st.session_state.smme)
    
    st.session_state.db.save_chat_message(user_id, session_id, "user", "User", prompt_text)
    st.session_state.db.save_chat_message(user_id, session_id, "assistant", res["delegated_agent"], res["response_text"])
    
    if "audit_logs" in res and res["audit_logs"]:
        st.session_state.db.save_audit_logs(user_id, res["audit_logs"])

    # Categorize generated artifacts into Studio panel folders
    for action in res.get("actions_taken", []):
        if "Tender Pack" in action:
            st.session_state.studio_artifacts["tender_packs"].insert(0, {
                "title": f"Tender Pack ({res.get('actions_taken', ['Package'])[0]})",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "status": "SUBMISSION_READY",
                "details": res["response_text"]
            })
        elif "Logged transaction" in action:
            st.session_state.studio_artifacts["financial_ledgers"].insert(0, {
                "title": f"Micro-Ledger Entry: {prompt_text}",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "revenue": f"R{st.session_state.smme.financials.rolling_revenue_12m:,.2f}",
                "details": res["response_text"]
            })
        elif "Refreshed SARS TCS" in action:
            st.session_state.studio_artifacts["compliance_docs"].insert(0, {
                "title": f"SARS TCS Certificate ({st.session_state.smme.compliance.tcs_pin})",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "status": "VALID_365_DAYS",
                "details": res["response_text"]
            })

# 3. Sidebar Layout (Auth & Telemetry)
with st.sidebar:
    st.title("Compliance Vault")
    
    if st.session_state.db.is_connected:
        st.success("Connected to MongoDB Atlas", icon="🟢")
    else:
        st.info("Local Persistence Active", icon="🟠")

    st.subheader(st.session_state.smme.business_name)
    st.caption(f"Reg: {st.session_state.smme.registration_number} | {st.session_state.smme.location}")
    st.divider()

    comp = st.session_state.smme.compliance
    fin = st.session_state.smme.financials

    checks = [
        comp.csd_registered,
        comp.tax_compliant,
        comp.tcs_pin_expiry_days > 0,
        comp.bbbee_affidavit_valid,
        comp.coida_valid,
    ]
    score = int((sum(checks) / len(checks)) * 100)

    st.markdown("### Tender Readiness")
    st.progress(score / 100)
    st.markdown(f"**{score}% Ready**")
    st.divider()

    st.markdown("#### Live State Feed")
    csd_class = "badge-success" if comp.csd_registered else "badge-danger"
    st.markdown(f"**CSD Supplier:** <span class='{csd_class}'>{comp.csd_number}</span>", unsafe_allow_html=True)

    tcs_class = "badge-warning" if comp.tcs_pin_expiry_days <= 3 else "badge-success"
    masked_pin = POPIADataMasker.mask_tcs_pin(comp.tcs_pin)
    st.markdown(f"**SARS TCS PIN:** <span class='{tcs_class}'>{masked_pin}</span>", unsafe_allow_html=True)
    st.caption(f"Expires in {comp.tcs_pin_expiry_days} days")

    st.markdown(f"**B-BBEE Status:** <span class='badge-success'>Level {comp.bbbee_level} EME</span>", unsafe_allow_html=True)

    st.divider()
    if st.button("⚡ Live SARS TCS Auto-Refresh", use_container_width=True):
        res = st.session_state.orchestrator.process_user_query("Refresh tax PIN", st.session_state.smme)
        st.session_state.messages.append({
            "role": "assistant",
            "agent": res["delegated_agent"],
            "content": res["response_text"],
            "timestamp": datetime.now().strftime("%H:%M")
        })
        persist_action("Refresh tax PIN", res)
        st.toast("SARS TCS PIN auto-refreshed and CSD updated!", icon="✅")
        st.rerun()

# 4. Header & KPI Metrics
st.markdown(
    """
    <div class="header-container">
        <div class="header-title">🇿🇦 SMME Compliance-to-Capital Engine</div>
        <div class="header-subtitle">NotebookLM-Inspired 3-Panel Architecture | Vector RAG Engine & Document Ingestion</div>
    </div>
    """,
    unsafe_allow_html=True,
)

col1, col2, col3, col4 = st.columns(4)
with col1:
    st.markdown(f'<div class="metric-card"><div class="metric-label">12M Revenue</div><div class="metric-value">R {fin.rolling_revenue_12m:,.0f}</div></div>', unsafe_allow_html=True)
with col2:
    st.markdown(f'<div class="metric-card"><div class="metric-label">Provisional Tax Est.</div><div class="metric-value" style="color: #FBBF24;">R {fin.provisional_tax_estimate:,.0f}</div></div>', unsafe_allow_html=True)
with col3:
    st.markdown('<div class="metric-card"><div class="metric-label">Matched Tenders</div><div class="metric-value" style="color: #34D399;">2 Active</div></div>', unsafe_allow_html=True)
with col4:
    max_loan = min(250000.0, fin.rolling_revenue_12m * 0.5) if comp.tax_compliant else 0.0
    st.markdown(f'<div class="metric-card"><div class="metric-label">SEFA Capital Eligibility</div><div class="metric-value" style="color: #A78BFA;">Up to R {max_loan:,.0f}</div></div>', unsafe_allow_html=True)

st.write("")

# 5. Clean Navigation View Toggler (Desktop 3-Panel & Mobile Tab Modes)
nav_mode = st.radio(
    "Select Interface View Mode:",
    options=["🌐 All Panels (3-Panel Desktop View)", "📚 Panel 1: Sources & Knowledge", "💬 Panel 2: Agent Chat", "📁 Panel 3: Studio Workspace"],
    horizontal=True,
    label_visibility="collapsed"
)

# Render Panels based on Navigation Mode
show_p1 = nav_mode in ["🌐 All Panels (3-Panel Desktop View)", "📚 Panel 1: Sources & Knowledge"]
show_p2 = nav_mode in ["🌐 All Panels (3-Panel Desktop View)", "💬 Panel 2: Agent Chat"]
show_p3 = nav_mode in ["🌐 All Panels (3-Panel Desktop View)", "📁 Panel 3: Studio Workspace"]

# Set column weights dynamically
if nav_mode == "🌐 All Panels (3-Panel Desktop View)":
    p1_col, p2_col, p3_col = st.columns([1, 1.2, 1], gap="medium")
elif nav_mode == "📚 Panel 1: Sources & Knowledge":
    p1_col, p2_col, p3_col = st.columns([1, 0.001, 0.001])
elif nav_mode == "💬 Panel 2: Agent Chat":
    p1_col, p2_col, p3_col = st.columns([0.001, 1, 0.001])
else:
    p1_col, p2_col, p3_col = st.columns([0.001, 0.001, 1])

# --- PANEL 1: SOURCES & COMMON RAG CORPUS ---
if show_p1:
    with p1_col:
        st.subheader("📚 Panel 1: Sources & Knowledge Base")
        st.caption("Common RAG Knowledge Repository & Document Ingestion")

        with st.expander("📥 Upload Document to Knowledge Base (PDF / Image OCR)", expanded=True):
            uploaded_file = st.file_uploader("Upload PDF contract or photo receipt...", type=["pdf", "png", "jpg", "jpeg"])
            if uploaded_file is not None:
                bytes_data = uploaded_file.read()
                filename = uploaded_file.name
                
                if filename.lower().endswith(".pdf"):
                    rag_doc = MultimodalDocLoader.extract_text_from_pdf(bytes_data, filename)
                else:
                    rag_doc = MultimodalDocLoader.extract_text_from_image(bytes_data, filename)

                st.session_state.orchestrator.vector_store.add_user_document(rag_doc)
                st.session_state.orchestrator.vector_store.build_index()
                st.success(f"Indexed **{filename}** into RAG Vector Store! ({len(rag_doc.content)} chars extracted)")
                st.caption(f"Preview: {rag_doc.content[:180]}...")

        st.markdown("#### 🔎 Vector RAG Corpus Search")
        search_query = st.text_input("Query regulatory documents & uploaded files:", placeholder="e.g. 80/20 preference points or SEFA micro-loan")
        if search_query:
            results = st.session_state.orchestrator.vector_store.search(search_query, top_k=2)
            if results:
                for doc, score in results:
                    st.markdown(f"**[{doc.doc_id}] {doc.title}** *(Relevance: {score:.2f})*")
                    st.caption(doc.content)
            else:
                st.caption("No matching regulatory passages found.")

        st.divider()
        st.markdown("#### 📌 Active Tender Opportunities")
        for tender in SAMPLE_TENDERS:
            with st.expander(f"📌 {tender.title}", expanded=False):
                st.markdown(f"**Issuer:** {tender.issuer} | **Value:** {tender.value}")
                st.markdown(f"**Closing:** {tender.closing_date}")
                if st.button(f"Apply for {tender.id}", key=f"btn_{tender.id}"):
                    user_msg = f"Apply for {tender.title} ({tender.id})"
                    st.session_state.messages.append({"role": "user", "agent": "User", "content": user_msg, "timestamp": datetime.now().strftime("%H:%M")})
                    res = st.session_state.orchestrator.process_user_query(user_msg, st.session_state.smme, target_tender_id=tender.id)
                    st.session_state.messages.append({"role": "assistant", "agent": res["delegated_agent"], "content": res["response_text"], "timestamp": datetime.now().strftime("%H:%M")})
                    persist_action(user_msg, res)
                    st.rerun()

# --- PANEL 2: MULTI-AGENT CHAT ENGINE ---
if show_p2:
    with p2_col:
        st.subheader("💬 Panel 2: Agent Chat Engine")
        st.caption("Live Groq/Gemini Multi-Agent Orchestration & WhatsApp Simulator")

        chat_container = st.container(height=380)
        with chat_container:
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.markdown(
                        f"""
                        <div class="chat-bubble-user">
                            <small style="color: #94A3B8;">User • {msg['timestamp']}</small><br/>
                            {msg['content']}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    agent_name = msg.get("agent", "MasterOrchestrator")
                    st.markdown(
                        f"""
                        <div class="chat-bubble-agent">
                            <small style="color: #FFB800;">✨ {agent_name}</small>
                            <small style="color: #94A3B8;"> • {msg['timestamp']}</small><br/>
                            {msg['content']}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        st.markdown("**Quick Action Triggers:**")
        b1, b2, b3 = st.columns(3)
        with b1:
            if st.button("🔍 SCM Rules Query", use_container_width=True):
                user_msg = "What are the Preferential Procurement 80/20 regulations?"
                st.session_state.messages.append({"role": "user", "agent": "User", "content": user_msg, "timestamp": datetime.now().strftime("%H:%M")})
                res = st.session_state.orchestrator.process_user_query(user_msg, st.session_state.smme)
                st.session_state.messages.append({"role": "assistant", "agent": res["delegated_agent"], "content": res["response_text"], "timestamp": datetime.now().strftime("%H:%M")})
                persist_action(user_msg, res)
                st.rerun()

        with b2:
            if st.button("💵 Log Sale R2,500", use_container_width=True):
                user_msg = "Logged sale of R2500 beauty product supplies"
                st.session_state.messages.append({"role": "user", "agent": "User", "content": user_msg, "timestamp": datetime.now().strftime("%H:%M")})
                res = st.session_state.orchestrator.process_user_query(user_msg, st.session_state.smme)
                st.session_state.messages.append({"role": "assistant", "agent": res["delegated_agent"], "content": res["response_text"], "timestamp": datetime.now().strftime("%H:%M")})
                persist_action(user_msg, res)
                st.rerun()

        with b3:
            if st.button("📊 Funding Match", use_container_width=True):
                user_msg = "Check my SEFA loan funding eligibility"
                st.session_state.messages.append({"role": "user", "agent": "User", "content": user_msg, "timestamp": datetime.now().strftime("%H:%M")})
                res = st.session_state.orchestrator.process_user_query(user_msg, st.session_state.smme)
                st.session_state.messages.append({"role": "assistant", "agent": res["delegated_agent"], "content": res["response_text"], "timestamp": datetime.now().strftime("%H:%M")})
                persist_action(user_msg, res)
                st.rerun()

        if user_input := st.chat_input("Ask Master Orchestrator or search RAG corpus..."):
            st.session_state.messages.append({"role": "user", "agent": "User", "content": user_input, "timestamp": datetime.now().strftime("%H:%M")})
            res = st.session_state.orchestrator.process_user_query(user_input, st.session_state.smme)
            st.session_state.messages.append({"role": "assistant", "agent": res["delegated_agent"], "content": res["response_text"], "timestamp": datetime.now().strftime("%H:%M")})
            persist_action(user_input, res)
            st.rerun()

# --- PANEL 3: STUDIO WORKSPACE & CATEGORIZED ARTIFACTS ---
if show_p3:
    with p3_col:
        st.subheader("📁 Panel 3: Studio Deliverables Workspace")
        st.caption("Categorized Folders (Recent Updates Top)")

        st.markdown("#### 📄 Tender Application Packs")
        if st.session_state.studio_artifacts["tender_packs"]:
            for pack in st.session_state.studio_artifacts["tender_packs"]:
                with st.expander(f"📋 {pack['title']} ({pack['timestamp']})", expanded=True):
                    st.caption(f"Status: {pack['status']}")
                    st.markdown(pack["details"])
        else:
            st.info("No municipal tender packs generated yet.")

        st.markdown("#### 📊 Financial Statements & Ledgers")
        if st.session_state.studio_artifacts["financial_ledgers"]:
            for ledger in st.session_state.studio_artifacts["financial_ledgers"]:
                with st.expander(f"💵 {ledger['title']} ({ledger['timestamp']})", expanded=False):
                    st.markdown(f"**Rolling 12M Revenue:** {ledger['revenue']}")
                    st.markdown(ledger["details"])
        else:
            st.info("No transaction ledgers logged yet.")

        st.markdown("#### 🛡️ Compliance Vault Certificates")
        if st.session_state.studio_artifacts["compliance_docs"]:
            for doc in st.session_state.studio_artifacts["compliance_docs"]:
                with st.expander(f"📜 {doc['title']} ({doc['timestamp']})", expanded=False):
                    st.markdown(f"**Status:** {doc['status']}")
                    st.markdown(doc["details"])
        else:
            st.info("No compliance certificates issued in this session.")

        with st.expander("🛡️ POPIA Audit Log Drawer"):
            logs = [log.model_dump() for log in st.session_state.orchestrator.audit_logger.logs]
            if logs:
                st.json(logs[-10:])
            else:
                st.caption("No data access entries logged yet.")

st.divider()
st.caption("🇿🇦 SMME Compliance-to-Capital Engine | Powered by Google ADK, Groq & Streamlit Cloud")