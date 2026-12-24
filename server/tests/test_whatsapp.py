from app.channels.whatsapp import build_whatsapp_template_preview
from app.retrieval.engine import RetrievalCandidate, RetrievalResult


def test_whatsapp_builder_flags_invalid_phone_and_long_footer():
    result = RetrievalResult(
        answer="Örnek ayet metni",
        reference="X" * 70,
        method="reference",
        abstained=False,
        confidence=1.0,
        best=RetrievalCandidate(
            verse={"id": "1|1", "surah_no": 1, "ayah_no": 1, "text_tr": "Örnek ayet metni"},
            reference="X" * 70,
            score=1.0,
        ),
        candidates=[],
    )
    preview = build_whatsapp_template_preview(
        result, recipient_phone="05551234567", template_name="Invalid-Name"
    )
    assert preview["dry_run"] is True
    assert len(preview["validation_errors"]) == 3
