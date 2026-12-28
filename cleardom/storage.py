"""SQLite persistence for scans, agency monitored sites, and subscription records."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, List, Optional
import uuid

from .scanner import Finding, ScanResult


def default_db_path() -> str:
    env_path = os.environ.get("CLEARDOM_DB_PATH")
    if env_path:
        return env_path
    return str(Path.cwd() / "cleardom.db")


class Store:
    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or default_db_path()
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id TEXT PRIMARY KEY,
                    target TEXT NOT NULL,
                    scanned_at TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    grade TEXT NOT NULL,
                    legal_risk TEXT NOT NULL,
                    overlays_json TEXT NOT NULL,
                    total_issues INTEGER NOT NULL,
                    severity_json TEXT NOT NULL,
                    est_hours REAL NOT NULL,
                    suggested_quote INTEGER NOT NULL,
                    page_title TEXT NOT NULL,
                    html_bytes INTEGER NOT NULL,
                    findings_json TEXT NOT NULL,
                    source_html TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS monitored_sites (
                    id TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    client_name TEXT NOT NULL,
                    agency_name TEXT NOT NULL,
                    brand_color TEXT NOT NULL,
                    last_scan_id TEXT,
                    last_score INTEGER,
                    prev_score INTEGER,
                    last_scanned_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS subscriptions (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL,
                    plan TEXT NOT NULL,
                    status TEXT NOT NULL,
                    provider_id TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS leads (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL,
                    target_url TEXT,
                    scan_id TEXT,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def save_scan(self, result: ScanResult) -> str:
        scan_id = uuid.uuid4().hex[:12]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scans (
                    id, target, scanned_at, score, grade, legal_risk, overlays_json,
                    total_issues, severity_json, est_hours, suggested_quote,
                    page_title, html_bytes, findings_json, source_html
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    result.target,
                    result.scanned_at,
                    result.score,
                    result.grade,
                    result.legal_risk,
                    json.dumps(result.overlays_detected),
                    result.total_issues,
                    json.dumps(result.severity_counts),
                    result.estimated_remediation_hours,
                    result.suggested_agency_quote_usd,
                    result.page_title,
                    result.html_bytes,
                    json.dumps([f.to_dict() for f in result.findings]),
                    result.source_html[:250_000],
                ),
            )
        return scan_id

    def get_scan(self, scan_id: str) -> Optional[ScanResult]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
        if not row:
            return None
        findings = [Finding(**item) for item in json.loads(row["findings_json"])]
        return ScanResult(
            target=row["target"],
            scanned_at=row["scanned_at"],
            score=row["score"],
            grade=row["grade"],
            legal_risk=row["legal_risk"],
            overlays_detected=json.loads(row["overlays_json"]),
            total_issues=row["total_issues"],
            severity_counts=json.loads(row["severity_json"]),
            estimated_remediation_hours=row["est_hours"],
            suggested_agency_quote_usd=row["suggested_quote"],
            page_title=row["page_title"],
            html_bytes=row["html_bytes"],
            findings=findings,
            source_html=row["source_html"],
        )

    def list_scans(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, target, scanned_at, score, grade, legal_risk, overlays_json,
                       total_issues, est_hours, suggested_quote
                FROM scans
                ORDER BY scanned_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "target": r["target"],
                    "scanned_at": r["scanned_at"],
                    "score": r["score"],
                    "grade": r["grade"],
                    "legal_risk": r["legal_risk"],
                    "overlays_detected": json.loads(r["overlays_json"]),
                    "total_issues": r["total_issues"],
                    "estimated_remediation_hours": r["est_hours"],
                    "suggested_agency_quote_usd": r["suggested_quote"],
                }
            )
        return out

    def add_monitored_site(
        self,
        url: str,
        client_name: str,
        agency_name: str = "ClearDOM Agency",
        brand_color: str = "#2563eb",
        initial_scan_id: Optional[str] = None,
        initial_score: Optional[int] = None,
    ) -> Dict[str, Any]:
        site_id = uuid.uuid4().hex[:10]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO monitored_sites (
                    id, url, client_name, agency_name, brand_color,
                    last_scan_id, last_score, prev_score, last_scanned_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    site_id,
                    url,
                    client_name or url,
                    agency_name or "ClearDOM Agency",
                    brand_color or "#2563eb",
                    initial_scan_id,
                    initial_score,
                    None,
                    now if initial_scan_id else None,
                    now,
                ),
            )
        return self.get_site(site_id) or {}

    def get_site(self, site_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM monitored_sites WHERE id = ?", (site_id,)).fetchone()
        return dict(row) if row else None

    def update_site_scan(self, site_id: str, scan_id: str, new_score: int) -> Optional[Dict[str, Any]]:
        existing = self.get_site(site_id)
        if not existing:
            return None
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE monitored_sites
                SET prev_score = last_score, last_score = ?, last_scan_id = ?, last_scanned_at = ?
                WHERE id = ?
                """,
                (new_score, scan_id, now, site_id),
            )
        return self.get_site(site_id)

    def list_sites(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM monitored_sites ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def record_subscription(
        self, email: str, plan: str, status: str = "active", provider_id: str = ""
    ) -> str:
        sub_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO subscriptions (id, email, plan, status, provider_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sub_id, email, plan, status, provider_id, now),
            )
        return sub_id

    def list_subscriptions(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM subscriptions ORDER BY created_at DESC LIMIT 50"
            ).fetchall()
        return [dict(r) for r in rows]

    def save_lead(
        self, email: str, target_url: str = "", scan_id: str = "", source: str = "scanner"
    ) -> str:
        lead_id = uuid.uuid4().hex[:12]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO leads (id, email, target_url, scan_id, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (lead_id, email.strip().lower(), target_url, scan_id, source, now),
            )
        return lead_id

    def list_leads(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM leads ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
