import os
import json
import sys
from datetime import datetime
from typing import Dict, Any, List, Optional

try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False

try:
    from core.schema import SMMEProfile, AuditLogEntry, RAGDocument
except ImportError:
    from schema import SMMEProfile, AuditLogEntry, RAGDocument

from core.auth import AuthManager

try:
    import pymongo
    HAS_PYMONGO = True
except ImportError:
    HAS_PYMONGO = False


class LocalJSONStore:
    def __init__(self, filepath: str = "/local_db.json"):
        self.filepath = filepath
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(self.filepath):
            data = {
                "users": {},
                "smme_profiles": {},
                "chat_sessions": {},
                "audit_logs": {},
                "user_knowledge_chunks": {}
            }
            with open(self.filepath, "w") as f:
                json.dump(data, f)

    def _read_data(self) -> Dict[str, Any]:
        self._ensure_file()
        try:
            with open(self.filepath, "r") as f:
                return json.load(f)
        except Exception:
            return {"users": {}, "smme_profiles": {}, "chat_sessions": {}, "audit_logs": {}, "user_knowledge_chunks": {}}

    def _write_data(self, data: Dict[str, Any]):
        with open(self.filepath, "w") as f:
            json.dump(data, f, indent=2)


class MongoDBAdapter:
    def __init__(self, mongo_uri: Optional[str] = None, db_name: str = "smme_compliance_db"):
        self.mongo_uri = self._resolve_mongo_uri(mongo_uri)
        self.db_name = db_name
        self.client = None
        self.db = None
        self.is_connected = False

        if HAS_PYMONGO and self.mongo_uri:
            try:
                self.client = pymongo.MongoClient(self.mongo_uri, serverSelectionTimeoutMS=2000)
                self.client.admin.command('ping')
                self.db = self.client[self.db_name]
                self.is_connected = True
            except Exception:
                self.is_connected = False

        if not self.is_connected:
            self.local_store = LocalJSONStore()

    def _resolve_mongo_uri(self, passed_uri: Optional[str]) -> Optional[str]:
        if passed_uri:
            return passed_uri
        if HAS_STREAMLIT:
            try:
                if "MONGO_URI" in st.secrets:
                    return st.secrets["MONGO_URI"]
                if "mongo" in st.secrets and "uri" in st.secrets["mongo"]:
                    return st.secrets["mongo"]["uri"]
            except Exception:
                pass
        return os.environ.get("MONGO_URI") or os.environ.get("MONGODB_URI")

    def register_user(self, email: str, password: str, business_name: str = "My SMME") -> Dict[str, Any]:
        clean_email = email.strip().lower()
        pass_data = AuthManager.hash_password(password)
        import secrets
        user_salt = secrets.token_hex(16)
        user_id = f"usr_{clean_email.replace('@', '_').replace('.', '_')}"

        user_doc = {
            "user_id": user_id,
            "email": clean_email,
            "password_hash": pass_data["hash"],
            "salt": pass_data["salt"],
            "fernet_salt": user_salt,
            "business_name": business_name,
            "created_at": datetime.now().isoformat()
        }

        if self.is_connected:
            self.db.users.update_one({"email": clean_email}, {"$set": user_doc}, upsert=True)
        else:
            data = self.local_store._read_data()
            data["users"][clean_email] = user_doc
            self.local_store._write_data(data)

        profile = SMMEProfile(business_name=business_name)
        self.save_smme_profile(user_id, profile)
        return user_doc

    def authenticate_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        clean_email = email.strip().lower()
        user_doc = None

        if self.is_connected:
            user_doc = self.db.users.find_one({"email": clean_email})
        else:
            data = self.local_store._read_data()
            user_doc = data["users"].get(clean_email)

        if not user_doc:
            return None

        if AuthManager.verify_password(password, user_doc["password_hash"], user_doc["salt"]):
            return user_doc
        return None

    def save_smme_profile(self, user_id: str, profile: SMMEProfile) -> bool:
        doc = {
            "user_id": user_id,
            "profile_data": profile.model_dump(),
            "updated_at": datetime.now().isoformat()
        }

        if self.is_connected:
            self.db.smme_profiles.update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
        else:
            data = self.local_store._read_data()
            data["smme_profiles"][user_id] = doc
            self.local_store._write_data(data)

        return True

    def get_smme_profile(self, user_id: str) -> SMMEProfile:
        doc = None
        if self.is_connected:
            doc = self.db.smme_profiles.find_one({"user_id": user_id})
        else:
            data = self.local_store._read_data()
            doc = data["smme_profiles"].get(user_id)

        if doc and "profile_data" in doc:
            return SMMEProfile(**doc["profile_data"])
        return SMMEProfile()

    def save_chat_message(self, user_id: str, session_id: str, role: str, agent: str, content: str):
        msg = {
            "role": role,
            "agent": agent,
            "content": content,
            "timestamp": datetime.now().strftime("%H:%M")
        }

        key = f"{user_id}:{session_id}"
        if self.is_connected:
            self.db.chat_sessions.update_one(
                {"session_key": key},
                {"$push": {"messages": msg}, "$set": {"updated_at": datetime.now().isoformat()}},
                upsert=True
            )
        else:
            data = self.local_store._read_data()
            if key not in data["chat_sessions"]:
                data["chat_sessions"][key] = {"session_key": key, "messages": []}
            data["chat_sessions"][key]["messages"].append(msg)
            self.local_store._write_data(data)

    def get_chat_history(self, user_id: str, session_id: str) -> List[Dict[str, Any]]:
        key = f"{user_id}:{session_id}"
        if self.is_connected:
            doc = self.db.chat_sessions.find_one({"session_key": key})
            return doc.get("messages", []) if doc else []
        else:
            data = self.local_store._read_data()
            doc = data["chat_sessions"].get(key)
            return doc.get("messages", []) if doc else []

    def save_audit_logs(self, user_id: str, logs: List[Dict[str, Any]]):
        if not logs:
            return
        if self.is_connected:
            self.db.audit_logs.insert_many([{"user_id": user_id, **log} for log in logs])
        else:
            data = self.local_store._read_data()
            if user_id not in data["audit_logs"]:
                data["audit_logs"][user_id] = []
            data["audit_logs"][user_id].extend(logs)
            self.local_store._write_data(data)

    def get_audit_logs(self, user_id: str) -> List[Dict[str, Any]]:
        if self.is_connected:
            return list(self.db.audit_logs.find({"user_id": user_id}, {"_id": 0}))
        else:
            data = self.local_store._read_data()
            return data["audit_logs"].get(user_id, [])

    def save_knowledge_chunks(self, user_id: str, documents: List[RAGDocument]) -> bool:
        if not documents:
            return True
        docs_to_save = []
        for d in documents:
            d.user_id = user_id
            docs_to_save.append(d.model_dump())

        if self.is_connected:
            for d_dict in docs_to_save:
                self.db.user_knowledge_chunks.update_one(
                    {"user_id": user_id, "doc_id": d_dict["doc_id"]},
                    {"$set": d_dict},
                    upsert=True
                )
        else:
            data = self.local_store._read_data()
            if "user_knowledge_chunks" not in data:
                data["user_knowledge_chunks"] = {}
            if user_id not in data["user_knowledge_chunks"]:
                data["user_knowledge_chunks"][user_id] = {}
            for d_dict in docs_to_save:
                data["user_knowledge_chunks"][user_id][d_dict["doc_id"]] = d_dict
            self.local_store._write_data(data)
        return True

    def get_knowledge_chunks(self, user_id: str) -> List[RAGDocument]:
        if self.is_connected:
            results = list(self.db.user_knowledge_chunks.find({"user_id": user_id}, {"_id": 0}))
            return [RAGDocument(**r) for r in results]
        else:
            data = self.local_store._read_data()
            user_chunks = data.get("user_knowledge_chunks", {}).get(user_id, {}).values()
            return [RAGDocument(**r) for r in user_chunks]

    def delete_knowledge_chunk(self, user_id: str, doc_id: str) -> bool:
        if self.is_connected:
            res = self.db.user_knowledge_chunks.delete_one({"user_id": user_id, "doc_id": doc_id})
            return res.deleted_count > 0
        else:
            data = self.local_store._read_data()
            if "user_knowledge_chunks" in data and user_id in data["user_knowledge_chunks"]:
                if doc_id in data["user_knowledge_chunks"][user_id]:
                    del data["user_knowledge_chunks"][user_id][doc_id]
                    self.local_store._write_data(data)
                    return True
            return False

    def vector_search_user_chunks(self, user_id: str, query_vector: List[float], top_k: int = 3) -> List[RAGDocument]:
        if self.is_connected:
            pipeline = [
                {
                    "$vectorSearch": {
                        "index": "vector_index",
                        "path": "embedding",
                        "queryVector": query_vector,
                        "numCandidates": top_k * 10,
                        "limit": top_k,
                        "filter": {"user_id": user_id}
                    }
                },
                {"$project": {"_id": 0}}
            ]
            try:
                cursor = self.db.user_knowledge_chunks.aggregate(pipeline)
                return [RAGDocument(**doc) for doc in cursor]
            except Exception:
                return self.get_knowledge_chunks(user_id)[:top_k]
        else:
            return self.get_knowledge_chunks(user_id)[:top_k]