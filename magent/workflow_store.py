"""Persistent, versioned hypothesis and conclusion workflow operations."""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .evidence import (
    EvidenceItem,
    Finding,
    SourceIndex,
    VALID_EVIDENCE_TYPES,
    VALID_FINDING_TYPES,
    VALID_STANCES,
)
from .models import Hypothesis, HypothesisStatus
from .tasks import TaskStore, TaskStoreError, USER_ROLES, utc_now


class WorkflowStoreError(ValueError):
    """Raised when a persistent workflow operation violates its requirements."""


SOURCE_CLASSIFICATIONS = {
    "primary",
    "secondary",
    "technical",
    "repository_code",
    "repository_test",
    "policy",
    "other",
    "unclassified",
}
TECHNICAL_ACCURACY_STATUSES = {
    "not_reviewed",
    "reviewed",
    "limitations_found",
}


class WorkflowStore:
    """SQLite repository sharing TaskStore's migrations, users, and audit chain."""

    def __init__(self, database_path: Optional[str | Path] = None) -> None:
        self.tasks = TaskStore(database_path)
        self.database_path = self.tasks.database_path

    def _connect(self) -> sqlite3.Connection:
        return self.tasks._connect()

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def _hash(cls, value: Any) -> str:
        return hashlib.sha256(cls._json(value).encode("utf-8")).hexdigest()

    @classmethod
    def _conclusion_hash(
        cls,
        conclusion_id: str,
        hypothesis_id: str,
        version: int,
        content: str,
        supported_by: List[Dict[str, str]],
        uncertainty: str,
    ) -> str:
        return cls._hash(
            {
                "conclusion_id": conclusion_id,
                "hypothesis_id": hypothesis_id,
                "version": version,
                "content": content,
                "supported_by": supported_by,
                "uncertainty": uncertainty,
            }
        )

    def _actor(
        self,
        connection: sqlite3.Connection,
        actor_user_id: str,
        roles: Iterable[str] = USER_ROLES,
    ) -> sqlite3.Row:
        try:
            return self.tasks._require_active_actor(
                connection, actor_user_id, set(roles)
            )
        except TaskStoreError as exc:
            raise WorkflowStoreError(str(exc)) from exc

    @staticmethod
    def _require_owner(
        hypothesis: sqlite3.Row, actor: sqlite3.Row
    ) -> None:
        if actor["role"] == "requester" and hypothesis["owner_user_id"] != actor["id"]:
            raise WorkflowStoreError("This hypothesis is not available to the account.")

    @staticmethod
    def _require_step(
        connection: sqlite3.Connection, hypothesis_id: str, step: int
    ) -> None:
        row = connection.execute(
            "SELECT status FROM workflow_steps WHERE hypothesis_id = ? AND step = ?",
            (hypothesis_id, step),
        ).fetchone()
        if row is None or row["status"] != "completed":
            raise WorkflowStoreError(
                f"Workflow step {step} must be complete before this operation."
            )

    @staticmethod
    def _ensure_step_open(
        connection: sqlite3.Connection, hypothesis_id: str, step: int
    ) -> None:
        row = connection.execute(
            "SELECT 1 FROM workflow_steps WHERE hypothesis_id = ? AND step = ?",
            (hypothesis_id, step),
        ).fetchone()
        if row is not None:
            raise WorkflowStoreError(f"Workflow step {step} is already recorded.")

    @staticmethod
    def _complete_step(
        connection: sqlite3.Connection,
        hypothesis_id: str,
        step: int,
        details: Dict[str, Any],
        actor_user_id: str,
        now: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO workflow_steps (
                hypothesis_id, step, status, details_json, completed_by,
                created_at, completed_at
            ) VALUES (?, ?, 'completed', ?, ?, ?, ?)
            """,
            (
                hypothesis_id,
                step,
                WorkflowStore._json(details),
                actor_user_id,
                now,
                now,
            ),
        )

    def _audit(
        self,
        connection: sqlite3.Connection,
        actor: sqlite3.Row,
        action: str,
        target_type: str,
        target_id: str,
        detail: Dict[str, Any],
        now: str,
    ) -> None:
        self.tasks._append_audit(
            connection,
            actor_user_id=actor["id"],
            actor_label=actor["username"],
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
            created_at=now,
        )

    def define_hypothesis(
        self, hypothesis: Hypothesis, actor_user_id: str
    ) -> Dict[str, Any]:
        for field_name in (
            "id",
            "name",
            "description",
            "boundaries",
            "objective",
            "scope",
        ):
            value = getattr(hypothesis, field_name)
            if not isinstance(value, str) or not value.strip():
                raise WorkflowStoreError(f"{field_name} must be a non-empty string.")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                connection.execute(
                    """
                    INSERT INTO hypotheses (
                        id, owner_user_id, name, description, boundaries, objective,
                        scope, status, tags_json, metadata_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        hypothesis.id,
                        actor_user_id,
                        hypothesis.name.strip(),
                        hypothesis.description.strip(),
                        hypothesis.boundaries.strip(),
                        hypothesis.objective.strip(),
                        hypothesis.scope.strip(),
                        HypothesisStatus.DEFINED,
                        self._json(hypothesis.tags),
                        self._json(hypothesis.metadata),
                        hypothesis.created_at,
                        now,
                    ),
                )
                self._complete_step(
                    connection,
                    hypothesis.id,
                    1,
                    {"name": hypothesis.name, "objective": hypothesis.objective},
                    actor_user_id,
                    now,
                )
                self._audit(
                    connection,
                    actor,
                    "hypothesis_defined",
                    "hypothesis",
                    hypothesis.id,
                    {"status": HypothesisStatus.DEFINED},
                    now,
                )
        result = self.get_hypothesis(hypothesis.id, actor_user_id)
        if result is None:
            raise RuntimeError("Hypothesis was unavailable after commit.")
        return result

    def get_hypothesis(
        self, hypothesis_id: str, actor_user_id: str
    ) -> Optional[Dict[str, Any]]:
        with closing(self._connect()) as connection:
            actor = self._actor(connection, actor_user_id)
            row = connection.execute(
                "SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)
            ).fetchone()
            if row is None:
                return None
            self._require_owner(row, actor)
            steps = connection.execute(
                """
                SELECT step, status, details_json, completed_by, created_at, completed_at
                FROM workflow_steps WHERE hypothesis_id = ? ORDER BY step
                """,
                (hypothesis_id,),
            ).fetchall()
            research = connection.execute(
                "SELECT * FROM research_items WHERE hypothesis_id = ? ORDER BY created_at, id",
                (hypothesis_id,),
            ).fetchall()
            evidence = connection.execute(
                "SELECT * FROM evidence_items WHERE hypothesis_id = ? ORDER BY created_at, id",
                (hypothesis_id,),
            ).fetchall()
            findings = connection.execute(
                "SELECT * FROM findings WHERE hypothesis_id = ? ORDER BY created_at, id",
                (hypothesis_id,),
            ).fetchall()
            conclusions = connection.execute(
                "SELECT * FROM conclusions WHERE hypothesis_id = ? ORDER BY created_at, id",
                (hypothesis_id,),
            ).fetchall()
            conclusion_data = [
                self._conclusion_dict(connection, item["id"])
                for item in conclusions
            ]
        return {
            "id": row["id"],
            "owner_user_id": row["owner_user_id"],
            "name": row["name"],
            "description": row["description"],
            "boundaries": row["boundaries"],
            "objective": row["objective"],
            "scope": row["scope"],
            "status": row["status"],
            "tags": json.loads(row["tags_json"]),
            "metadata": json.loads(row["metadata_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "steps": [
                {
                    "step": item["step"],
                    "status": item["status"],
                    "details": json.loads(item["details_json"]),
                    "completed_by": item["completed_by"],
                    "created_at": item["created_at"],
                    "completed_at": item["completed_at"],
                }
                for item in steps
            ],
            "research": [
                {
                    "id": item["id"],
                    "type": item["item_type"],
                    "details": json.loads(item["details_json"]),
                    "created_by": item["created_by"],
                    "created_at": item["created_at"],
                }
                for item in research
            ],
            "evidence": [
                {
                    "id": item["id"],
                    "source": json.loads(item["source_json"]),
                    "content": item["content"],
                    "evidence_type": item["evidence_type"],
                    "stance": item["stance"],
                    "verified": bool(item["verified"]),
                    "content_hash": item["content_hash"],
                    "created_by": item["created_by"],
                    "created_at": item["created_at"],
                }
                for item in evidence
            ],
            "findings": [
                {
                    "id": item["id"],
                    "finding_type": item["finding_type"],
                    "content": item["content"],
                    "evidence_refs": json.loads(item["evidence_refs_json"]),
                    "verified": bool(item["verified"]),
                    "uncertainty": item["uncertainty"],
                    "created_by": item["created_by"],
                    "created_at": item["created_at"],
                }
                for item in findings
            ],
            "conclusions": conclusion_data,
        }

    def list_hypotheses(self, actor_user_id: str) -> List[Dict[str, Any]]:
        with closing(self._connect()) as connection:
            actor = self._actor(connection, actor_user_id)
            if actor["role"] in {"admin", "reviewer"}:
                rows = connection.execute(
                    "SELECT id FROM hypotheses ORDER BY created_at DESC, id"
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id FROM hypotheses
                    WHERE owner_user_id = ? ORDER BY created_at DESC, id
                    """,
                    (actor_user_id,),
                ).fetchall()
        results = []
        for row in rows:
            result = self.get_hypothesis(row["id"], actor_user_id)
            if result is not None:
                results.append(result)
        return results

    def expand_research(
        self,
        hypothesis_id: str,
        queries: Sequence[str],
        sources: Sequence[Dict[str, str]],
        actor_user_id: str,
    ) -> List[Dict[str, Any]]:
        return self._record_research_plan(
            hypothesis_id,
            self.expand_research_queries(queries),
            queries,
            sources,
            actor_user_id,
            [],
        )

    def expand_research_across_repositories(
        self,
        hypothesis_id: str,
        queries: Sequence[str],
        repositories: Sequence[str],
        sources: Sequence[Dict[str, str]],
        actor_user_id: str,
    ) -> List[Dict[str, Any]]:
        return self._record_research_plan(
            hypothesis_id,
            self.expand_research_queries(queries, repositories),
            queries,
            sources,
            actor_user_id,
            list(dict.fromkeys(repositories)),
        )

    @staticmethod
    def expand_research_queries(
        queries: Sequence[str], repositories: Sequence[str] = ()
    ) -> List[Dict[str, Any]]:
        if not queries or any(not isinstance(query, str) or not query.strip() for query in queries):
            raise WorkflowStoreError("At least one non-empty research query is required.")
        if any(not isinstance(repo, str) or not repo.strip() for repo in repositories):
            raise WorkflowStoreError("Repository identifiers must be non-empty strings.")

        query_angles = (
            ("baseline", ""),
            ("supporting_evidence", "supporting evidence"),
            ("non_confirming_evidence", "counterevidence contradictory evidence"),
            ("technical_accuracy", "technical accuracy methodology source"),
            (
                "limitations_and_alternatives",
                "limitations counterexamples alternative explanations",
            ),
        )
        targets: Sequence[Optional[str]] = list(dict.fromkeys(repositories)) or [None]
        plan = []
        seen = set()
        for seed in dict.fromkeys(query.strip() for query in queries):
            for category, terms in query_angles:
                expanded_query = f"{seed} {terms}".strip()
                for repository in targets:
                    key = (expanded_query, category, repository)
                    if key in seen:
                        continue
                    seen.add(key)
                    plan.append(
                        {
                            "seed_query": seed,
                            "query": expanded_query,
                            "category": category,
                            "repository": repository,
                        }
                    )
        return plan

    def _record_research_plan(
        self,
        hypothesis_id: str,
        query_plan: Sequence[Dict[str, Any]],
        seed_queries: Sequence[str],
        sources: Sequence[Dict[str, str]],
        actor_user_id: str,
        repositories: Sequence[str],
    ) -> List[Dict[str, Any]]:
        now = utc_now()
        inserted: List[Dict[str, Any]] = []
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)
                ).fetchone()
                if hypothesis is None:
                    raise WorkflowStoreError("Unknown hypothesis id.")
                self._require_owner(hypothesis, actor)
                self._require_step(connection, hypothesis_id, 1)
                self._ensure_step_open(connection, hypothesis_id, 2)
                for query_details in query_plan:
                    item_id = str(uuid.uuid4())
                    details = dict(query_details)
                    connection.execute(
                        """
                        INSERT INTO research_items (
                            id, hypothesis_id, item_type, details_json, created_by, created_at
                        ) VALUES (?, ?, 'query', ?, ?, ?)
                        """,
                        (item_id, hypothesis_id, self._json(details), actor_user_id, now),
                    )
                    inserted.append({"id": item_id, "type": "query", "details": details})
                for source in sources:
                    if not isinstance(source, dict):
                        raise WorkflowStoreError("Each source must be a metadata object.")
                    details: Dict[str, Any] = {
                        key: source.get(key, "")
                        for key in ("provenance", "methodology", "relevance", "limitations")
                    }
                    details["timestamp"] = source.get("timestamp", now)
                    details["classification"] = source.get(
                        "classification", "unclassified"
                    )
                    details["technical_accuracy_status"] = source.get(
                        "technical_accuracy_status", "not_reviewed"
                    )
                    details["technical_accuracy_notes"] = source.get(
                        "technical_accuracy_notes", ""
                    )
                    details["repository"] = source.get("repository", "")
                    details["location"] = source.get("location", "")
                    if any(
                        not isinstance(details[field], str) or not details[field].strip()
                        for field in (
                            "provenance",
                            "methodology",
                            "relevance",
                            "limitations",
                            "timestamp",
                            "classification",
                        )
                    ):
                        raise WorkflowStoreError(
                            "Research source fields, including classification, limitations, "
                            "and timestamp, must be non-empty strings."
                        )
                    if details["classification"] not in SOURCE_CLASSIFICATIONS:
                        raise WorkflowStoreError("Invalid research source classification.")
                    if (
                        not isinstance(details["technical_accuracy_status"], str)
                        or details["technical_accuracy_status"]
                        not in TECHNICAL_ACCURACY_STATUSES
                    ):
                        raise WorkflowStoreError(
                            "Invalid technical-accuracy review status."
                        )
                    if any(
                        not isinstance(details[field], str)
                        for field in (
                            "technical_accuracy_notes",
                            "repository",
                            "location",
                        )
                    ):
                        raise WorkflowStoreError(
                            "Technical-accuracy notes and repository index fields must be strings."
                        )
                    if (
                        details["technical_accuracy_status"] != "not_reviewed"
                        and not details["technical_accuracy_notes"].strip()
                    ):
                        raise WorkflowStoreError(
                            "A reviewed source requires technical-accuracy review notes."
                        )
                    item_id = str(uuid.uuid4())
                    connection.execute(
                        """
                        INSERT INTO research_items (
                            id, hypothesis_id, item_type, details_json, created_by, created_at
                        ) VALUES (?, ?, 'source', ?, ?, ?)
                        """,
                        (item_id, hypothesis_id, self._json(details), actor_user_id, now),
                    )
                    inserted.append({"id": item_id, "type": "source", "details": details})
                self._complete_step(
                    connection,
                    hypothesis_id,
                    2,
                    {
                        "seed_query_count": len(seed_queries),
                        "query_count": len(query_plan),
                        "repositories": list(repositories),
                        "source_count": len(sources),
                    },
                    actor_user_id,
                    now,
                )
                connection.execute(
                    "UPDATE hypotheses SET status = ?, updated_at = ? WHERE id = ?",
                    (HypothesisStatus.RESEARCHING, now, hypothesis_id),
                )
                self._audit(
                    connection,
                    actor,
                    "research_expanded",
                    "hypothesis",
                    hypothesis_id,
                    {
                        "seed_query_count": len(seed_queries),
                        "query_count": len(query_plan),
                        "repositories": list(repositories),
                        "source_count": len(sources),
                    },
                    now,
                )
        return inserted

    @classmethod
    def _evidence_payload(cls, item: EvidenceItem) -> Dict[str, Any]:
        return {
            "id": item.id,
            "hypothesis_id": item.hypothesis_id,
            "source": item.source.to_dict(),
            "content": item.content,
            "evidence_type": item.evidence_type,
            "stance": item.stance,
        }

    def index_evidence(
        self,
        hypothesis_id: str,
        items: Sequence[EvidenceItem],
        actor_user_id: str,
    ) -> List[Dict[str, str]]:
        if not items:
            raise WorkflowStoreError("At least one evidence item is required.")
        ids = [item.id for item in items]
        if len(ids) != len(set(ids)):
            raise WorkflowStoreError("Evidence ids in a batch must be unique.")
        now = utc_now()
        result: List[Dict[str, str]] = []
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)
                ).fetchone()
                if hypothesis is None:
                    raise WorkflowStoreError("Unknown hypothesis id.")
                self._require_owner(hypothesis, actor)
                self._require_step(connection, hypothesis_id, 2)
                step_three = connection.execute(
                    """
                    SELECT 1 FROM workflow_steps
                    WHERE hypothesis_id = ? AND step = 3
                    """,
                    (hypothesis_id,),
                ).fetchone()
                if step_three is None:
                    self._require_step(connection, hypothesis_id, 2)
                    self._require_step(connection, hypothesis_id, 1)
                    self._ensure_step_open(connection, hypothesis_id, 3)
                else:
                    step_four = connection.execute(
                        """
                        SELECT 1 FROM workflow_steps
                        WHERE hypothesis_id = ? AND step = 4
                        """,
                        (hypothesis_id,),
                    ).fetchone()
                    if step_four is not None:
                        raise WorkflowStoreError(
                            "Evidence cannot be changed after evaluation has started."
                        )
                for item in items:
                    if item.hypothesis_id != hypothesis_id:
                        raise WorkflowStoreError(
                            "Evidence must belong to the requested hypothesis."
                        )
                    if (
                        not isinstance(item.id, str)
                        or not item.id.strip()
                        or not isinstance(item.content, str)
                        or not item.content.strip()
                        or not isinstance(item.source, SourceIndex)
                    ):
                        raise WorkflowStoreError("Evidence id and content are required.")
                    if item.evidence_type not in VALID_EVIDENCE_TYPES:
                        raise WorkflowStoreError("Invalid evidence type.")
                    if item.stance not in VALID_STANCES:
                        raise WorkflowStoreError("Invalid evidence stance.")
                    source_fields = item.source.to_dict()
                    if any(
                        not isinstance(source_fields[field], str)
                        or not source_fields[field].strip()
                        for field in (
                            "provenance",
                            "methodology",
                            "relevance",
                            "timestamp",
                            "limitations",
                        )
                    ):
                        raise WorkflowStoreError(
                            "Evidence source metadata must include provenance, "
                            "methodology, relevance, timestamp, and limitations."
                        )
                    if item.verified:
                        raise WorkflowStoreError(
                            "Evidence verification is set only by reviewer attestations."
                        )
                    payload = self._evidence_payload(item)
                    content_hash = self._hash(payload)
                    connection.execute(
                        """
                        INSERT INTO evidence_items (
                            id, hypothesis_id, source_json, content, evidence_type,
                            stance, verified, content_hash, created_by, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                        """,
                        (
                            item.id,
                            hypothesis_id,
                            self._json(item.source.to_dict()),
                            item.content,
                            item.evidence_type,
                            item.stance,
                            content_hash,
                            actor_user_id,
                            now,
                        ),
                    )
                    result.append({"id": item.id, "content_hash": content_hash})
                if step_three is None:
                    self._complete_step(
                        connection,
                        hypothesis_id,
                        3,
                        {"evidence_ids": ids},
                        actor_user_id,
                        now,
                    )
                else:
                    existing = connection.execute(
                        """
                        SELECT details_json FROM workflow_steps
                        WHERE hypothesis_id = ? AND step = 3
                        """,
                        (hypothesis_id,),
                    ).fetchone()
                    details = json.loads(existing["details_json"])
                    details["evidence_ids"] = list(
                        dict.fromkeys(details.get("evidence_ids", []) + ids)
                    )
                    connection.execute(
                        """
                        UPDATE workflow_steps SET details_json = ?
                        WHERE hypothesis_id = ? AND step = 3
                        """,
                        (self._json(details), hypothesis_id),
                    )
                connection.execute(
                    "UPDATE hypotheses SET status = ?, updated_at = ? WHERE id = ?",
                    (HypothesisStatus.INDEXED, now, hypothesis_id),
                )
                self._audit(
                    connection,
                    actor,
                    "evidence_indexed",
                    "hypothesis",
                    hypothesis_id,
                    {"evidence_ids": ids},
                    now,
                )
        return result

    @staticmethod
    def _evidence_hash_from_row(row: sqlite3.Row) -> str:
        payload = {
            "id": row["id"],
            "hypothesis_id": row["hypothesis_id"],
            "source": json.loads(row["source_json"]),
            "content": row["content"],
            "evidence_type": row["evidence_type"],
            "stance": row["stance"],
        }
        return hashlib.sha256(
            json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()

    def attest_evidence(
        self, evidence_id: str, note: str, actor_user_id: str
    ) -> Dict[str, Any]:
        if not isinstance(note, str) or not note.strip():
            raise WorkflowStoreError("An attestation note is required.")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id, {"admin", "reviewer"})
                evidence = connection.execute(
                    "SELECT * FROM evidence_items WHERE id = ?", (evidence_id,)
                ).fetchone()
                if evidence is None:
                    raise WorkflowStoreError("Unknown evidence id.")
                actual_hash = self._evidence_hash_from_row(evidence)
                if not hmac.compare_digest(actual_hash, evidence["content_hash"]):
                    raise WorkflowStoreError("Evidence content hash validation failed.")
                attestation_id = str(uuid.uuid4())
                connection.execute(
                    """
                    INSERT INTO evidence_attestations (
                        id, evidence_id, evidence_hash, attested_by, note, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        attestation_id,
                        evidence_id,
                        actual_hash,
                        actor_user_id,
                        note.strip(),
                        now,
                    ),
                )
                connection.execute(
                    "UPDATE evidence_items SET verified = 1 WHERE id = ?",
                    (evidence_id,),
                )
                self._audit(
                    connection,
                    actor,
                    "evidence_attested",
                    "evidence",
                    evidence_id,
                    {"content_hash": actual_hash, "attestation_id": attestation_id},
                    now,
                )
        return {
            "id": attestation_id,
            "evidence_id": evidence_id,
            "evidence_hash": actual_hash,
            "attested_by": actor_user_id,
            "created_at": now,
        }

    def add_finding(self, finding: Finding, actor_user_id: str) -> Dict[str, Any]:
        if (
            not isinstance(finding.id, str)
            or not finding.id.strip()
            or not isinstance(finding.content, str)
            or not finding.content.strip()
        ):
            raise WorkflowStoreError("Finding id and content are required.")
        if finding.finding_type not in VALID_FINDING_TYPES:
            raise WorkflowStoreError("Invalid finding type.")
        if (
            not isinstance(finding.verified, bool)
            or not isinstance(finding.evidence_refs, list)
            or any(not isinstance(ref, str) or not ref for ref in finding.evidence_refs)
            or not isinstance(finding.uncertainty, str)
        ):
            raise WorkflowStoreError("Finding verification, references, or uncertainty are invalid.")
        if len(finding.evidence_refs) != len(set(finding.evidence_refs)):
            raise WorkflowStoreError("Finding evidence references must be unique.")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(
                    connection,
                    actor_user_id,
                    {"admin", "reviewer"} if finding.verified else USER_ROLES,
                )
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?",
                    (finding.hypothesis_id,),
                ).fetchone()
                if hypothesis is None:
                    raise WorkflowStoreError("Unknown hypothesis id.")
                self._require_owner(hypothesis, actor)
                self._require_step(connection, finding.hypothesis_id, 3)
                evidence_rows = []
                for evidence_id in finding.evidence_refs:
                    row = connection.execute(
                        """
                        SELECT * FROM evidence_items
                        WHERE id = ? AND hypothesis_id = ?
                        """,
                        (evidence_id, finding.hypothesis_id),
                    ).fetchone()
                    if row is None:
                        raise WorkflowStoreError(
                            f"Evidence reference is missing or belongs elsewhere: {evidence_id}"
                        )
                    evidence_rows.append(row)
                if finding.verified:
                    if not evidence_rows:
                        raise WorkflowStoreError(
                            "A verified finding must reference attested evidence."
                        )
                    for row in evidence_rows:
                        if not row["verified"]:
                            raise WorkflowStoreError(
                                f"Evidence {row['id']} has not been attested."
                            )
                        actual_hash = self._evidence_hash_from_row(row)
                        if not hmac.compare_digest(actual_hash, row["content_hash"]):
                            raise WorkflowStoreError(
                                f"Evidence hash validation failed: {row['id']}"
                            )
                        valid_attestation = connection.execute(
                            """
                            SELECT 1 FROM evidence_attestations
                            WHERE evidence_id = ? AND evidence_hash = ?
                            LIMIT 1
                            """,
                            (row["id"], row["content_hash"]),
                        ).fetchone()
                        if valid_attestation is None:
                            raise WorkflowStoreError(
                                f"Evidence {row['id']} has no matching attestation."
                            )
                connection.execute(
                    """
                    INSERT INTO findings (
                        id, hypothesis_id, finding_type, content, evidence_refs_json,
                        verified, uncertainty, created_by, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        finding.id,
                        finding.hypothesis_id,
                        finding.finding_type,
                        finding.content.strip(),
                        self._json(finding.evidence_refs),
                        int(finding.verified),
                        finding.uncertainty,
                        actor_user_id,
                        now,
                    ),
                )
                self._audit(
                    connection,
                    actor,
                    "finding_added",
                    "finding",
                    finding.id,
                    {
                        "hypothesis_id": finding.hypothesis_id,
                        "evidence_refs": finding.evidence_refs,
                        "verified": finding.verified,
                    },
                    now,
                )
        return {
            "id": finding.id,
            "hypothesis_id": finding.hypothesis_id,
            "finding_type": finding.finding_type,
            "verified": finding.verified,
            "created_at": now,
        }

    def complete_step(
        self,
        hypothesis_id: str,
        step: int,
        details: Dict[str, Any],
        actor_user_id: str,
    ) -> Dict[str, Any]:
        if step not in {4, 5, 6}:
            raise WorkflowStoreError("Only workflow steps 4, 5, and 6 are manually completed.")
        if not isinstance(details, dict):
            raise WorkflowStoreError("Step details must be an object.")
        if step == 4:
            criteria = details.get("criteria")
            if (
                not isinstance(criteria, list)
                or not criteria
                or any(not isinstance(item, str) or not item.strip() for item in criteria)
            ):
                raise WorkflowStoreError(
                    "Evaluation details must include non-empty, consistent criteria."
                )
        elif step == 5:
            criteria = details.get("criteria")
            hypothesis_ids = details.get("hypothesis_ids")
            if (
                not isinstance(criteria, list)
                or not criteria
                or any(not isinstance(item, str) or not item.strip() for item in criteria)
                or not isinstance(hypothesis_ids, list)
                or not hypothesis_ids
                or any(not isinstance(item, str) or not item for item in hypothesis_ids)
                or len(hypothesis_ids) != len(set(hypothesis_ids))
                or hypothesis_id not in hypothesis_ids
            ):
                raise WorkflowStoreError(
                    "Comparison requires unique hypothesis ids and shared criteria."
                )
        elif not isinstance(details.get("reasoning"), str) or not details["reasoning"].strip():
            raise WorkflowStoreError("Documentation must include its reasoning.")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)
                ).fetchone()
                if hypothesis is None:
                    raise WorkflowStoreError("Unknown hypothesis id.")
                self._require_owner(hypothesis, actor)
                self._require_step(connection, hypothesis_id, step - 1)
                self._ensure_step_open(connection, hypothesis_id, step)
                if step == 5:
                    for compared_id in hypothesis_ids:
                        compared = connection.execute(
                            "SELECT * FROM hypotheses WHERE id = ?", (compared_id,)
                        ).fetchone()
                        if compared is None:
                            raise WorkflowStoreError(
                                f"Unknown comparison hypothesis: {compared_id}"
                            )
                        self._require_owner(compared, actor)
                        evaluation = connection.execute(
                            """
                            SELECT details_json FROM workflow_steps
                            WHERE hypothesis_id = ? AND step = 4 AND status = 'completed'
                            """,
                            (compared_id,),
                        ).fetchone()
                        if evaluation is None:
                            raise WorkflowStoreError(
                                f"Hypothesis {compared_id} has not been evaluated."
                            )
                        evaluation_criteria = json.loads(
                            evaluation["details_json"]
                        ).get("criteria")
                        if evaluation_criteria != criteria:
                            raise WorkflowStoreError(
                                "Compared hypotheses must use identical evaluation criteria."
                            )
                self._complete_step(
                    connection, hypothesis_id, step, details, actor_user_id, now
                )
                status = {
                    4: HypothesisStatus.EVALUATED,
                    5: HypothesisStatus.COMPARED,
                    6: HypothesisStatus.DOCUMENTED,
                }[step]
                connection.execute(
                    "UPDATE hypotheses SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now, hypothesis_id),
                )
                self._audit(
                    connection,
                    actor,
                    f"workflow_step_{step}_completed",
                    "hypothesis",
                    hypothesis_id,
                    {"step": step, "details": details},
                    now,
                )
        return {"hypothesis_id": hypothesis_id, "step": step, "status": "completed"}

    def _attested_references(
        self,
        connection: sqlite3.Connection,
        hypothesis_id: str,
        evidence_ids: Sequence[str],
    ) -> List[Dict[str, str]]:
        if not evidence_ids or len(evidence_ids) != len(set(evidence_ids)):
            raise WorkflowStoreError("One or more unique evidence references are required.")
        references: List[Dict[str, str]] = []
        for evidence_id in evidence_ids:
            row = connection.execute(
                """
                SELECT * FROM evidence_items
                WHERE id = ? AND hypothesis_id = ?
                """,
                (evidence_id, hypothesis_id),
            ).fetchone()
            if row is None:
                raise WorkflowStoreError(
                    f"Evidence reference is missing or belongs elsewhere: {evidence_id}"
                )
            if not row["verified"]:
                raise WorkflowStoreError(f"Evidence is not attested: {evidence_id}")
            actual_hash = self._evidence_hash_from_row(row)
            if not hmac.compare_digest(actual_hash, row["content_hash"]):
                raise WorkflowStoreError(f"Evidence hash validation failed: {evidence_id}")
            attestation = connection.execute(
                """
                SELECT 1 FROM evidence_attestations
                WHERE evidence_id = ? AND evidence_hash = ? LIMIT 1
                """,
                (evidence_id, actual_hash),
            ).fetchone()
            if attestation is None:
                raise WorkflowStoreError(f"Evidence is not attested: {evidence_id}")
            references.append({"id": evidence_id, "content_hash": actual_hash})
        return references

    def _validate_conclusion_version(
        self,
        connection: sqlite3.Connection,
        conclusion: sqlite3.Row,
        version_row: sqlite3.Row,
    ) -> None:
        references = json.loads(version_row["supported_by_json"])
        expected_hash = self._conclusion_hash(
            conclusion["id"],
            conclusion["hypothesis_id"],
            version_row["version"],
            version_row["content"],
            references,
            version_row["uncertainty"],
        )
        if not hmac.compare_digest(expected_hash, version_row["content_hash"]):
            raise WorkflowStoreError("Conclusion version content hash validation failed.")
        current_references = self._attested_references(
            connection,
            conclusion["hypothesis_id"],
            [reference["id"] for reference in references],
        )
        if current_references != references:
            raise WorkflowStoreError(
                "Conclusion evidence changed since this version was recorded."
            )

    def create_conclusion(
        self,
        conclusion_id: str,
        hypothesis_id: str,
        content: str,
        supported_by: Sequence[str],
        uncertainty: str,
        actor_user_id: str,
    ) -> Dict[str, Any]:
        if (
            not isinstance(conclusion_id, str)
            or not conclusion_id.strip()
            or not isinstance(content, str)
            or not content.strip()
            or not isinstance(uncertainty, str)
            or not uncertainty.strip()
        ):
            raise WorkflowStoreError(
                "Conclusion id, content, and an uncertainty statement are required."
            )
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?", (hypothesis_id,)
                ).fetchone()
                if hypothesis is None:
                    raise WorkflowStoreError("Unknown hypothesis id.")
                self._require_owner(hypothesis, actor)
                self._require_step(connection, hypothesis_id, 6)
                self._ensure_step_open(connection, hypothesis_id, 7)
                references = self._attested_references(
                    connection, hypothesis_id, supported_by
                )
                content_hash = self._conclusion_hash(
                    conclusion_id,
                    hypothesis_id,
                    1,
                    content.strip(),
                    references,
                    uncertainty,
                )
                connection.execute(
                    """
                    INSERT INTO conclusions (
                        id, hypothesis_id, status, current_version, created_by,
                        created_at, updated_at
                    ) VALUES (?, ?, 'pending', 1, ?, ?, ?)
                    """,
                    (conclusion_id, hypothesis_id, actor_user_id, now, now),
                )
                connection.execute(
                    """
                    INSERT INTO conclusion_versions (
                        conclusion_id, version, content, supported_by_json,
                        uncertainty, content_hash, created_by, created_at
                    ) VALUES (?, 1, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conclusion_id,
                        content.strip(),
                        self._json(references),
                        uncertainty,
                        content_hash,
                        actor_user_id,
                        now,
                    ),
                )
                self._complete_step(
                    connection,
                    hypothesis_id,
                    7,
                    {"conclusion_id": conclusion_id, "version": 1, "content_hash": content_hash},
                    actor_user_id,
                    now,
                )
                connection.execute(
                    "UPDATE hypotheses SET status = ?, updated_at = ? WHERE id = ?",
                    (HypothesisStatus.REVIEWING, now, hypothesis_id),
                )
                self._audit(
                    connection,
                    actor,
                    "conclusion_proposed",
                    "conclusion",
                    conclusion_id,
                    {"version": 1, "content_hash": content_hash},
                    now,
                )
        result = self.get_conclusion(conclusion_id, actor_user_id)
        if result is None:
            raise RuntimeError("Conclusion was unavailable after commit.")
        return result

    def add_conclusion_version(
        self,
        conclusion_id: str,
        content: str,
        supported_by: Sequence[str],
        uncertainty: str,
        actor_user_id: str,
    ) -> Dict[str, Any]:
        if (
            not isinstance(content, str)
            or not content.strip()
            or not isinstance(uncertainty, str)
            or not uncertainty.strip()
        ):
            raise WorkflowStoreError(
                "Conclusion content and an uncertainty statement are required."
            )
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id)
                conclusion = connection.execute(
                    "SELECT * FROM conclusions WHERE id = ?", (conclusion_id,)
                ).fetchone()
                if conclusion is None:
                    raise WorkflowStoreError("Unknown conclusion id.")
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE id = ?",
                    (conclusion["hypothesis_id"],),
                ).fetchone()
                self._require_owner(hypothesis, actor)
                if conclusion["status"] != "pending":
                    raise WorkflowStoreError(
                        "Only pending conclusions can receive a new version."
                    )
                references = self._attested_references(
                    connection, conclusion["hypothesis_id"], supported_by
                )
                version = conclusion["current_version"] + 1
                content_hash = self._conclusion_hash(
                    conclusion_id,
                    conclusion["hypothesis_id"],
                    version,
                    content.strip(),
                    references,
                    uncertainty,
                )
                connection.execute(
                    """
                    INSERT INTO conclusion_versions (
                        conclusion_id, version, content, supported_by_json,
                        uncertainty, content_hash, created_by, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conclusion_id,
                        version,
                        content.strip(),
                        self._json(references),
                        uncertainty,
                        content_hash,
                        actor_user_id,
                        now,
                    ),
                )
                connection.execute(
                    "UPDATE conclusions SET current_version = ?, updated_at = ? WHERE id = ?",
                    (version, now, conclusion_id),
                )
                self._audit(
                    connection,
                    actor,
                    "conclusion_version_added",
                    "conclusion",
                    conclusion_id,
                    {"version": version, "content_hash": content_hash},
                    now,
                )
        result = self.get_conclusion(conclusion_id, actor_user_id)
        if result is None:
            raise RuntimeError("Conclusion was unavailable after commit.")
        return result

    def decide_conclusion(
        self,
        conclusion_id: str,
        version: int,
        content_hash: str,
        decision: str,
        reason: str,
        actor_user_id: str,
    ) -> Dict[str, Any]:
        decision_status = {
            "approve": ("pending", "approved"),
            "reject": ("pending", "rejected"),
            "withdraw": ("approved", "withdrawn"),
        }
        if decision not in decision_status:
            raise WorkflowStoreError("Decision must be approve, reject, or withdraw.")
        if (
            not isinstance(version, int)
            or not isinstance(content_hash, str)
            or not content_hash
            or not isinstance(reason, str)
        ):
            raise WorkflowStoreError(
                "Decision requires a current version, content hash, and string reason."
            )
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                actor = self._actor(connection, actor_user_id, {"admin", "reviewer"})
                conclusion = connection.execute(
                    "SELECT * FROM conclusions WHERE id = ?", (conclusion_id,)
                ).fetchone()
                if conclusion is None:
                    raise WorkflowStoreError("Unknown conclusion id.")
                version_row = connection.execute(
                    """
                    SELECT * FROM conclusion_versions
                    WHERE conclusion_id = ? AND version = ?
                    """,
                    (conclusion_id, version),
                ).fetchone()
                if (
                    version_row is None
                    or conclusion["current_version"] != version
                    or not hmac.compare_digest(version_row["content_hash"], content_hash)
                ):
                    raise WorkflowStoreError(
                        "Decision does not match the current conclusion version and hash."
                    )
                self._validate_conclusion_version(connection, conclusion, version_row)
                required_status, new_status = decision_status[decision]
                if conclusion["status"] != required_status:
                    raise WorkflowStoreError(
                        f"Cannot {decision} a conclusion in status {conclusion['status']}."
                    )
                connection.execute(
                    """
                    INSERT INTO human_decisions (
                        id, object_type, object_id, content_version, decision,
                        actor_user_id, reason, created_at, content_hash
                    ) VALUES (?, 'conclusion', ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        conclusion_id,
                        version,
                        decision,
                        actor_user_id,
                        reason.strip(),
                        now,
                        content_hash,
                    ),
                )
                connection.execute(
                    "UPDATE conclusions SET status = ?, updated_at = ? WHERE id = ?",
                    (new_status, now, conclusion_id),
                )
                self._audit(
                    connection,
                    actor,
                    {
                        "approve": "conclusion_approved",
                        "reject": "conclusion_rejected",
                        "withdraw": "conclusion_withdrawn",
                    }[decision],
                    "conclusion",
                    conclusion_id,
                    {
                        "decision": decision,
                        "version": version,
                        "content_hash": content_hash,
                        "reason": reason.strip(),
                    },
                    now,
                )
        result = self.get_conclusion(conclusion_id, actor_user_id)
        if result is None:
            raise RuntimeError("Conclusion was unavailable after decision.")
        return result

    def _conclusion_dict(
        self, connection: sqlite3.Connection, conclusion_id: str
    ) -> Optional[Dict[str, Any]]:
        conclusion = connection.execute(
            "SELECT * FROM conclusions WHERE id = ?", (conclusion_id,)
        ).fetchone()
        if conclusion is None:
            return None
        versions = connection.execute(
            """
            SELECT * FROM conclusion_versions
            WHERE conclusion_id = ? ORDER BY version
            """,
            (conclusion_id,),
        ).fetchall()
        decisions = connection.execute(
            """
            SELECT id, content_version, decision, actor_user_id, reason, created_at,
                   content_hash
            FROM human_decisions
            WHERE object_type = 'conclusion' AND object_id = ?
            ORDER BY created_at, id
            """,
            (conclusion_id,),
        ).fetchall()
        return {
            "id": conclusion["id"],
            "hypothesis_id": conclusion["hypothesis_id"],
            "status": conclusion["status"],
            "current_version": conclusion["current_version"],
            "versions": [
                {
                    "version": row["version"],
                    "content": row["content"],
                    "supported_by": json.loads(row["supported_by_json"]),
                    "uncertainty": row["uncertainty"],
                    "content_hash": row["content_hash"],
                    "created_by": row["created_by"],
                    "created_at": row["created_at"],
                }
                for row in versions
            ],
            "decisions": [
                {
                    "version": row["content_version"],
                    "decision": row["decision"],
                    "actor_user_id": row["actor_user_id"],
                    "reason": row["reason"],
                    "content_hash": row["content_hash"],
                    "created_at": row["created_at"],
                }
                for row in decisions
            ],
            "created_at": conclusion["created_at"],
            "updated_at": conclusion["updated_at"],
        }

    def get_conclusion(
        self, conclusion_id: str, actor_user_id: str
    ) -> Optional[Dict[str, Any]]:
        with closing(self._connect()) as connection:
            actor = self._actor(connection, actor_user_id)
            conclusion = connection.execute(
                "SELECT hypothesis_id FROM conclusions WHERE id = ?",
                (conclusion_id,),
            ).fetchone()
            if conclusion is None:
                return None
            hypothesis = connection.execute(
                "SELECT * FROM hypotheses WHERE id = ?",
                (conclusion["hypothesis_id"],),
            ).fetchone()
            self._require_owner(hypothesis, actor)
            return self._conclusion_dict(connection, conclusion_id)
