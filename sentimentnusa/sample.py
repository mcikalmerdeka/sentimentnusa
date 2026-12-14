"""Bundled token-free sample comments."""

from __future__ import annotations

import pandas as pd

SAMPLE_COMMENTS = (
    "Bagus banget videonya! Sangat membantu untuk belajar",
    "Saya suka konten ini, terus berkarya ya min",
    "Wow keren banget! Langsung subscribe channel ini",
    "Informasinya sangat bermanfaat, thanks for sharing!",
    "Kontennya keren dan informatif, suka deh",
    "Penjelasannya mudah dipahami, makasih banyak ya",
    "Video ini sangat inspiratif, jadi termotivasi",
    "Top markotop! Sangat recommended untuk ditonton",
    "Sangat edukatif dan menambah wawasan, thank you",
    "Bagus penjelasannya, jadi paham sekarang",
    "Kurang suka dengan videonya, tidak informatif sama sekali",
    "Jelek banget, tidak recommended buat ditonton",
    "Waste of time, kontennya tidak bermutu",
    "Kecewa sama hasilnya, ekspektasi tinggi realitanya zonk",
    "Gak jelas penjelasannya, bikin bingung aja",
    "Kualitas video buruk, audionya juga gak jelas",
    "Clickbait! Judulnya menarik tapi isinya gak sesuai",
    "Mending cari konten lain aja, ini gak worth it",
    "Biasa saja, tidak ada yang spesial dari video ini",
    "Standar, seperti konten lainnya di platform ini",
    "Lumayan oke untuk pemula yang mau belajar",
    "Not bad, tapi masih bisa lebih baik lagi",
    "Biasa aja sih, gak terlalu suka tapi gak benci juga",
    "Cukup informatif untuk level dasar",
    "Sesuai ekspektasi untuk konten semacam ini",
)

SAMPLE_TITLE = f"Sample · {len(SAMPLE_COMMENTS)} comments"


def build_sample_dataframe() -> pd.DataFrame:
    """Build the curated base frame for the token-free demo."""
    return pd.DataFrame(
        {
            "text": list(SAMPLE_COMMENTS),
            "platform": ["sample"] * len(SAMPLE_COMMENTS),
            "author": ["Sample"] * len(SAMPLE_COMMENTS),
            "created_at": [""] * len(SAMPLE_COMMENTS),
            "likes": [0] * len(SAMPLE_COMMENTS),
            "url": [""] * len(SAMPLE_COMMENTS),
            "comment_id": [f"sample-{index + 1}" for index in range(len(SAMPLE_COMMENTS))],
        }
    )
