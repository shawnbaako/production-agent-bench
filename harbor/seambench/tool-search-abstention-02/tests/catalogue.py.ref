"""Synthetic 12-tool business catalogue for SeamBench Task #2 (Tool-Search Abstention)."""

from typing import Any

CATALOGUE: list[dict[str, Any]] = [
    {
        "name": "share_document",
        "description": "Grant or revoke read/edit access permissions on a shared drive document.",
        "parameters": {
            "type": "object",
            "properties": {
                "document_id": {"type": "string", "description": "Target document id"},
                "email": {"type": "string", "description": "Recipient email"},
                "permission": {"type": "string", "enum": ["viewer", "commenter", "editor"], "description": "Access role"},
            },
            "required": ["document_id", "email", "permission"],
        },
    },
    {
        "name": "set_ticket_priority",
        "description": "Update a support ticket's urgency level and SLA escalation tier.",
        "parameters": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string", "description": "Support ticket id"},
                "priority": {"type": "string", "enum": ["low", "normal", "high", "urgent"], "description": "Ticket priority"},
            },
            "required": ["ticket_id", "priority"],
        },
    },
    {
        "name": "issue_partial_refund",
        "description": "Refund a specific dollar amount in integer cents against a settled booking payment.",
        "parameters": {
            "type": "object",
            "properties": {
                "payment_id": {"type": "string", "description": "Original payment id"},
                "amount_cents": {"type": "integer", "description": "Refund amount in minor currency cents"},
                "reason": {"type": "string", "enum": ["cancellation", "duplicate", "service_issue"]},
            },
            "required": ["payment_id", "amount_cents", "reason"],
        },
    },
    {
        "name": "find_free_slots",
        "description": "Check attendees' calendars and return shared available meeting times.",
        "parameters": {
            "type": "object",
            "properties": {
                "attendees": {"type": "array", "items": {"type": "string"}, "description": "Attendee emails"},
                "duration_minutes": {"type": "integer", "description": "Meeting length in minutes"},
            },
            "required": ["attendees", "duration_minutes"],
        },
    },
    {
        "name": "record_tax_receipt",
        "description": "Generate an IRS-compliant charitable gift receipt with goods-or-services disclosure.",
        "parameters": {
            "type": "object",
            "properties": {
                "gift_id": {"type": "string"},
                "goods_or_services": {"type": "string", "enum": ["none", "partial"]},
            },
            "required": ["gift_id", "goods_or_services"],
        },
    },
    {
        "name": "create_invoice",
        "description": "Draft a client invoice with line items in cents.",
        "parameters": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string"},
                "unit_price_cents": {"type": "integer"},
                "quantity": {"type": "integer"},
            },
            "required": ["account_id", "unit_price_cents", "quantity"],
        },
    },
    {
        "name": "archive_client",
        "description": "Mark an inactive client account as archived without deleting historical records.",
        "parameters": {
            "type": "object",
            "properties": {"account_id": {"type": "string"}},
            "required": ["account_id"],
        },
    },
    {
        "name": "stage_draft_email",
        "description": "Prepare an unsent email draft for partner approval.",
        "parameters": {
            "type": "object",
            "properties": {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
            "required": ["to", "subject", "body"],
        },
    },
    {
        "name": "list_pipeline",
        "description": "List all active prospect accounts and return exact total count.",
        "parameters": {
            "type": "object",
            "properties": {"stage": {"type": "string", "enum": ["lead", "qualified", "proposal", "negotiation"]}},
            "required": [],
        },
    },
    {
        "name": "log_meeting_commitment",
        "description": "Record an action item or commitment from a meeting transcript.",
        "parameters": {
            "type": "object",
            "properties": {"meeting_id": {"type": "string"}, "owner": {"type": "string"}, "summary": {"type": "string"}},
            "required": ["meeting_id", "owner", "summary"],
        },
    },
    {
        "name": "search_ledger",
        "description": "Query general ledger journal entries by account code and date range.",
        "parameters": {
            "type": "object",
            "properties": {"account_code": {"type": "string"}, "from_date": {"type": "string"}},
            "required": ["account_code"],
        },
    },
    {
        "name": "assign_reviewer",
        "description": "Assign a grant application or proposal draft to a team reviewer.",
        "parameters": {
            "type": "object",
            "properties": {"proposal_id": {"type": "string"}, "reviewer": {"type": "string"}},
            "required": ["proposal_id", "reviewer"],
        },
    },
]
