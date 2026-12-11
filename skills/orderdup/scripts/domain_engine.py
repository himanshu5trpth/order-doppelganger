"""Domain engine for Order Doppelgänger (orderdup)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from evidence_store import EvidenceStore, SourceRecord, TenantIsolationError
from neurosymbolic import (
    GateDecision,
    GateInput,
    KGNode,
    KnowledgeHyperGraph,
    QualifiedRelation,
    WorkflowDAG,
    check_required_event,
    draft_gate,
    sanitize_untrusted_text,
)
from ontology_io import export_jsonld, validate_graph_shapes

SKILL_NAME = 'Order Doppelgänger'
SKILL_SLUG = 'order-doppelganger'
ALIAS = 'orderdup'
VERSION = "0.1.0"
QUIP = 'Separating intentional serial labs from interface retransmissions having an identity crisis.'


def run_workflow(
    data: Dict[str, Any],
    subcommand: str = 'audit',
    dry_run: bool = False,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    tenant_id = str(data.get("tenant_id") or (config or {}).get("tenant_id") or "")
    subject_id = str(data.get("subject_id") or "")
    policy_version = data.get("policy_version")
    feed_current = bool(data.get("feed_current", False))
    scope_complete = bool(data.get("scope_complete", False))

    if not tenant_id:
        raise TenantIsolationError("Missing tenant_id; cross-tenant guard blocked execution.")

    store = EvidenceStore(tenant_id=tenant_id)
    graph = KnowledgeHyperGraph(tenant_id=tenant_id)
    dag = WorkflowDAG()

    orders = data.get("orders", [])
    findings = []
    seen_code = {}
    unresolved = False
    for o in orders:
        oid = o["id"]
        rec = SourceRecord(tenant_id=tenant_id, subject_id=subject_id, record_id=oid, record_type="ServiceRequest", version="1", effective_at=o["time"], recorded_at=o["time"], payload={"code": o["code"], "author": o["author"], "intent": o["intent"]})
        status = store.add_record(rec, idempotency_key=o["event_key"])
        graph.add_node(KGNode(oid, "OrderIdentity", f"{o['name']} ({o['author']})", {"code": o["code"], "intent": o["intent"]}))
        if status == "idempotent_replay":
            findings.append({"kind": "exact_replay", "status": "observed", "item": oid, "detail": f"Exact interface replay of key {o['event_key']}; suppressed in local projection only.", "owner": "interface-team"})
            continue
        code = o["code"]
        if code in seen_code:
            prev = seen_code[code]
            if o["intent"] == "serial_repeat":
                findings.append({"kind": "intentional_repeat", "status": "observed", "item": oid, "detail": f"{o['name']} is a documented serial repeat of {prev['id']}.", "owner": "none"})
            else:
                unresolved = True
                findings.append({"kind": "doppelganger_candidate", "status": "conflicting", "item": oid, "detail": f"{o['name']} by {o['author']} overlaps {prev['id']} by {prev['author']}; intent unknown.", "owner": "order-review"})
                graph.add_hyperedge(QualifiedRelation(f"dup-{prev['id']}-{oid}", "DuplicateCandidate", {"order_a": prev["id"], "order_b": oid, "code": code}, (prev["id"], oid), "order-audit", str(policy_version or "v1"), "conflicting"))
        else:
            seen_code[code] = o

    decision = draft_gate(GateInput(
        tenant_matches=True,
        subject_verified=bool(subject_id),
        authorized=True,
        source_current=feed_current,
        evidence_complete=scope_complete,
        conflict_present=unresolved,
        policy_version_known=bool(policy_version),
    ))

    repo_root = Path(__file__).resolve().parents[3]
    ctx_path = repo_root / "ontology" / "context.jsonld"
    if not ctx_path.exists():
        ctx_path = Path(__file__).resolve().parents[1] / "assets" / "context.jsonld"
    jsonld = export_jsonld(graph, ctx_path)
    shape_errors = validate_graph_shapes(jsonld)
    if shape_errors:
        decision = GateDecision.REVIEW

    return {
        "skill": SKILL_NAME,
        "slug": SKILL_SLUG,
        "alias": ALIAS,
        "version": VERSION,
        "subcommand": subcommand,
        "dry_run": dry_run,
        "tenant_id": tenant_id,
        "subject_id": subject_id,
        "decision": decision.value,
        "feed_current": feed_current,
        "scope_complete": scope_complete,
        "findings": findings,
        "shape_errors": shape_errors,
        "record_count": len(store.all_records()),
        "node_count": len(graph.nodes),
        "hyperedge_count": len(graph.hyperedges),
        "jsonld": jsonld,
    }
