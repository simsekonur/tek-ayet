"""Optional script to refresh data/verses.json from the Diyanet alquran.cloud API."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.config import VERSES_PATH
from app.surah_names import SURAH_NAMES_TR

API_URL = "https://api.alquran.cloud/v1/quran/tr.diyanet"


def fetch_and_save_verses(output_path: Path = VERSES_PATH) -> int:
    with httpx.Client(timeout=30.0) as client:
        response = client.get(API_URL)
        response.raise_for_status()
        payload = response.json()

    if payload.get("code") != 200 or "data" not in payload:
        raise ValueError("Unexpected response from Quran API")

    verses: list[dict[str, object]] = []
    for surah in payload["data"]["surahs"]:
        surah_no = int(surah["number"])
        surah_name = (
            SURAH_NAMES_TR[surah_no]
            if 1 <= surah_no < len(SURAH_NAMES_TR)
            else surah["name"]
        )
        for ayah in surah["ayahs"]:
            ayah_no = int(ayah["numberInSurah"])
            verses.append(
                {
                    "id": f"{surah_no}|{ayah_no}",
                    "surah_name": surah_name,
                    "surah_no": surah_no,
                    "ayah_no": ayah_no,
                    "text_tr": ayah["text"].strip(),
                    "juz_no": ayah.get("juz"),
                }
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(verses, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(verses)


if __name__ == "__main__":
    count = fetch_and_save_verses()
    print(f"Saved {count} verses to {VERSES_PATH}")
