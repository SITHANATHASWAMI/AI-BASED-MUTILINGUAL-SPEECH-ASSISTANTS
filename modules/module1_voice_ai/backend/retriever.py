"""Module 4: RAG Knowledge Indexer & Hybrid Retriever for telecom service info."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir, write_module_output
from modules.module2_database_auth.backend.repository import repo

INDEX_FILENAME = "rag_index.joblib"


class RAGRetrieverService:
    """Indexes telecom KB docs + service packages and retrieves grounded context + live MySQL account facts."""

    def __init__(self) -> None:
        self.out_dir = get_module_output_dir("module1_voice_ai")
        self.index_path: Path = self.out_dir / INDEX_FILENAME
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._matrix = None
        self._chunks: List[Dict[str, Any]] = []

    def build_index(self) -> Dict[str, Any]:
        """Build TF-IDF retrieval index from MySQL kb_documents & service_packages."""
        kb_docs = repo.list_kb_documents()
        packages = repo.list_packages()

        chunks: List[Dict[str, Any]] = []
        corpus: List[str] = []

        for doc in kb_docs:
            tags = " ".join(doc.get("tags_json") or [])
            text_blob = f"{doc['title']}. {doc['content']} Tags: {tags}"
            chunks.append(
                {
                    "chunk_id": doc["doc_key"],
                    "source_type": "kb_document",
                    "category": doc["category"],
                    "title": doc["title"],
                    "content": doc["content"],
                    "tags": doc.get("tags_json") or [],
                }
            )
            corpus.append(text_blob)

        for pkg in packages:
            features = ", ".join(pkg.get("features_json") or [])
            content = (
                f"{pkg['name']} ({pkg['category']}) costs {pkg['currency']} {pkg['monthly_price']:.2f} "
                f"for {pkg['validity_days']} days. Data: {pkg['data_gb']} GB. "
                f"Voice: {pkg['voice_minutes']}. SMS: {pkg['sms_count']}. "
                f"Roaming included: {'Yes' if pkg['roaming_included'] else 'No'}. "
                f"{pkg['description']} Features: {features}."
            )
            chunks.append(
                {
                    "chunk_id": f"pkg_{pkg['package_code']}",
                    "source_type": "service_package",
                    "category": "packages",
                    "title": f"{pkg['name']} ({pkg['package_code']})",
                    "content": content,
                    "tags": [pkg["category"].lower(), pkg["package_code"].lower(), "plan", "package"],
                }
            )
            corpus.append(f"{pkg['name']} {pkg['category']} {content}")

        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        matrix = vectorizer.fit_transform(corpus)

        joblib.dump(
            {"vectorizer": vectorizer, "matrix": matrix, "chunks": chunks},
            self.index_path,
        )
        self._vectorizer = vectorizer
        self._matrix = matrix
        self._chunks = chunks

        write_module_output(
            "module1_voice_ai",
            "kb_chunks.json",
            {
                "indexed_at": datetime.now(timezone.utc).isoformat(),
                "chunk_count": len(chunks),
                "vocabulary_size": len(vectorizer.vocabulary_),
                "chunks": chunks,
            },
        )
        return {
            "indexed_at": datetime.now(timezone.utc).isoformat(),
            "index_path": str(self.index_path),
            "chunk_count": len(chunks),
            "vocabulary_size": len(vectorizer.vocabulary_),
        }

    def _ensure_loaded(self) -> None:
        if self._vectorizer is not None and self._matrix is not None:
            return
        if self.index_path.exists():
            try:
                data = joblib.load(self.index_path)
                self._vectorizer = data["vectorizer"]
                self._matrix = data["matrix"]
                self._chunks = data["chunks"]
                return
            except Exception:
                pass
        self.build_index()

    def retrieve(
        self,
        augmented_query: str,
        intent: str,
        customer_id: int,
        trace_id: str,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """Retrieve top KB/package chunks plus live customer data from MySQL."""
        self._ensure_loaded()
        intent_bias_map = {
            "bill_inquiry": "bill invoice due date payment status",
            "bill_dispute": "dispute refund overcharge wrong bill",
            "package_inquiry": "plan package 5g prepaid postpaid broadband validity renewal rollover",
            "package_change": "upgrade downgrade change plan switch package",
            "complaint_status": "complaint ticket status sla",
            "complaint_register": "complaint network internet not working troubleshoot wifi router apn slow sla",
            "roaming_info": "international roaming travel global roam",
            "human_handover": "human agent escalation multilingual support",
            "general_faq": "sim esim kyc port mnp replacement",
        }
        expanded_query = f"{augmented_query} {intent_bias_map.get(intent, '')}".strip()

        q_vec = self._vectorizer.transform([expanded_query])
        sims = cosine_similarity(q_vec, self._matrix)[0]
        top_indices = np.argsort(sims)[::-1][:top_k]

        results: List[Dict[str, Any]] = []
        for idx in top_indices:
            chunk = self._chunks[int(idx)]
            results.append(
                {
                    "chunk_id": chunk["chunk_id"],
                    "source_type": chunk["source_type"],
                    "category": chunk["category"],
                    "title": chunk["title"],
                    "content": chunk["content"],
                    "score": round(float(sims[int(idx)]), 4),
                }
            )

        best_score = results[0]["score"] if results else 0.0

        # Live MySQL account facts grounding
        account_ctx = repo.get_customer_context(customer_id)
        account_facts_summary: List[str] = []
        if account_ctx:
            cust = account_ctx.get("customer", {})
            sub = account_ctx.get("subscription")
            bills = account_ctx.get("bills", [])
            complaints = account_ctx.get("complaints", [])
            account_facts_summary.append(
                f"Customer: {cust.get('full_name')} ({cust.get('account_number')}, {cust.get('segment')}, {cust.get('city')})."
            )
            if sub and sub.get("package"):
                pkg = sub["package"]
                remaining = max(0.0, float(pkg["data_gb"]) - float(sub["data_used_gb"]))
                account_facts_summary.append(
                    f"Active plan: {pkg['name']} ({pkg['category']}, {pkg['currency']} {pkg['monthly_price']:.2f}/cycle), "
                    f"validity: {pkg['validity_days']} days (started {sub.get('start_date', 'N/A')}, renews/expires {sub['renewal_date']}), "
                    f"used {sub['data_used_gb']} GB of {pkg['data_gb']} GB ({remaining:.1f} GB remaining)."
                )
            unpaid = [b for b in bills if b["status"] in {"unpaid", "overdue"}]
            if unpaid:
                b = unpaid[0]
                bal = float(b["amount_due"]) - float(b["amount_paid"])
                account_facts_summary.append(
                    f"Latest outstanding bill: {b['bill_number']} ({b['billing_period']}) — {b['currency']} {bal:.2f}, "
                    f"status: {b['status']}, due date: {b['due_date']}."
                )
            elif bills:
                b = bills[0]
                account_facts_summary.append(
                    f"All bills paid. Latest invoice: {b['bill_number']} ({b['billing_period']}) — {b['currency']} {float(b['amount_paid']):.2f} paid."
                )
            if complaints:
                c = complaints[0]
                account_facts_summary.append(
                    f"Latest complaint: {c['ticket_number']} ({c['category']}) — '{c['subject']}', "
                    f"status: {c['status']}, priority: {c['priority']}. Note: {c.get('resolution_note') or 'Pending review.'}"
                )

        payload = {
            "trace_id": trace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": augmented_query,
            "expanded_query": expanded_query,
            "intent": intent,
            "top_score": best_score,
            "documents": results,
            "account_facts": account_facts_summary,
            "storage_mode": account_ctx.get("storage_mode", "unknown"),
        }
        artifact_path = write_module_output(
            "module1_voice_ai",
            f"retrievals/rag_{trace_id}.json",
            payload,
        )
        payload["artifact_path"] = str(artifact_path)
        payload["account_context_raw"] = account_ctx
        return payload


rag_service = RAGRetrieverService()
