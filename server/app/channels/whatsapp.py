"""Credential-free Meta WhatsApp Cloud API template & message payload builder.

Validates TekAyet single-verse outputs against WhatsApp Business template
constraints (body length, footer length, E.164 recipient format, template naming)
and outputs a ready-to-submit JSON payload in dry-run mode.
"""

from __future__ import annotations

import re

from app.retrieval.engine import RetrievalResult

WHATSAPP_BODY_MAX_LEN = 1024
WHATSAPP_FOOTER_MAX_LEN = 60
WHATSAPP_TEMPLATE_NAME_RE = re.compile(r"^[a-z0-9_]{3,64}$")
E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def build_whatsapp_template_preview(
    result: RetrievalResult,
    *,
    recipient_phone: str,
    template_name: str = "tek_ayet_daily_verse",
    language_code: str = "tr",
) -> dict[str, object]:
    """Build and validate a Meta WhatsApp Cloud API template payload (dry-run only)."""
    errors: list[str] = []

    if not E164_RE.match(recipient_phone):
        errors.append("recipient_phone must be in E.164 format (e.g. +905550000000)")
    if not WHATSAPP_TEMPLATE_NAME_RE.match(template_name):
        errors.append("template_name must match ^[a-z0-9_]{3,64}$")

    body_text = result.answer.strip()
    footer_text = result.reference or "TekAyet"

    if len(body_text) > WHATSAPP_BODY_MAX_LEN:
        errors.append(
            f"body exceeds WhatsApp limit ({len(body_text)} > {WHATSAPP_BODY_MAX_LEN} chars)"
        )
    if len(footer_text) > WHATSAPP_FOOTER_MAX_LEN:
        errors.append(
            f"footer exceeds WhatsApp limit ({len(footer_text)} > {WHATSAPP_FOOTER_MAX_LEN} chars)"
        )

    template_definition: dict[str, object] = {
        "name": template_name,
        "language": language_code,
        "category": "UTILITY",
        "components": [
            {
                "type": "BODY",
                "text": "{{1}}",
                "example": {"body_text": [[body_text[:180]]]},
            },
            {
                "type": "FOOTER",
                "text": footer_text,
            },
        ],
    }

    message_payload: dict[str, object] = {
        "messaging_product": "whatsapp",
        "to": recipient_phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": body_text}],
                }
            ],
        },
    }

    return {
        "ready_to_send": False,
        "dry_run": True,
        "note": (
            "Dry-run payload only. Configure Meta WhatsApp Cloud API credentials "
            "and approve the template before sending live messages."
        ),
        "abstained": result.abstained,
        "validation_errors": errors,
        "template_definition": template_definition,
        "message_payload": message_payload,
    }
