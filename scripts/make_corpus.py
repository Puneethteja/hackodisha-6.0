"""Generate the synthetic EN/HI/HG baseline corpus with held-out leakage protection."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def normalize_phrase(text: str) -> str:
    """Normalize whitespace and trailing sentence punctuation for leakage checks."""
    collapsed = re.sub(r"\s+", " ", text.lower().strip())
    return collapsed.rstrip(".।!?")


def load_held_out(path: Path = DATA_DIR / "parser_test_30.json") -> set[str]:
    """Load normalized held-out phrases from parser_test_30.json (never train/tune on these)."""
    if not path.exists():
        return {normalize_phrase("take one tablet at bedtime.")}
    with open(path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    return {normalize_phrase(r["phrase"]) for r in rows}


def build_corpus(seed: int = 7, held_out: set[str] | None = None) -> list[dict[str, Any]]:
    """Build deterministic synthetic phrase corpus labelled synthetic=True."""
    rng = random.Random(seed)
    blocked = held_out if held_out is not None else load_held_out()

    drugs = [
        ("paracetamol", 500),
        ("paracetamol", 650),
        ("ibuprofen", 400),
        ("amoxicillin", 500),
        ("amoxicillin", 250),
        ("cetirizine", 10),
        ("pantoprazole", 40),
        ("metformin", 500),
    ]
    freq = {
        1: {"en": "once a day", "hi": "एक", "hg": "ek"},
        2: {"en": "twice a day", "hi": "दो", "hg": "do"},
        3: {"en": "three times a day", "hi": "तीन", "hg": "teen"},
    }
    timing = {
        "after_food": {"en": "after food", "hi": "खाने के बाद", "hg": "khane ke baad"},
        "before_food": {"en": "before meals", "hi": "खाने से पहले", "hg": "khane se pehle"},
    }
    days = {
        3: {"hi": "तीन", "hg": "teen"},
        5: {"hi": "पाँच", "hg": "paanch"},
        7: {"hi": "सात", "hg": "saat"},
        10: {"hi": "दस", "hg": "das"},
    }
    hours = {8: {"hi": "आठ", "hg": "aath"}, 12: {"hi": "बारह", "hg": "barah"}}
    tests = {"blood test": "ब्लड टेस्ट", "urine test": "यूरिन टेस्ट", "ECG": "ईसीजी", "scan": "स्कैन"}

    corpus: list[dict[str, Any]] = []
    seen_texts: set[str] = set()

    def add(lang: str, typ: str, text: str, params: dict[str, Any], tid: str) -> None:
        norm = normalize_phrase(text)
        if norm in blocked or norm in seen_texts:
            return
        seen_texts.add(norm)
        corpus.append(
            {
                "id": f"SYN{len(corpus) + 1:04d}",
                "lang": lang,
                "type": typ,
                "text": text,
                "expected": {"type": typ, "params": params},
                "synthetic": True,
                "source": "template-v1 (pre-Adaption baseline)",
                "template_id": tid,
            }
        )

    for lang in ("en", "hi", "hg"):
        for _ in range(30):
            d, mg = rng.choice(drugs)
            f = rng.choice([1, 2, 3])
            t = rng.choice(list(timing))
            n = rng.choice(list(days))
            if lang == "en":
                txt = f"Take {d} {mg} mg {freq[f]['en']} {timing[t]['en']} for {n} days."
            elif lang == "hi":
                txt = f"{d} {mg} mg दिन में {freq[f]['hi']} बार {timing[t]['hi']} {days[n]['hi']} दिन तक लें।"
            else:
                txt = f"{d} {mg} mg din mein {freq[f]['hg']} baar {timing[t]['hg']} {days[n]['hg']} din tak lena."
            add(lang, "MEDICATION", txt, {"drug": d, "dose_mg": mg, "per_day": f, "timing": t, "days": n}, "MED")

        for n in days:
            for v in (1, 2):
                if lang == "en":
                    fu = f"Please return to the clinic in {n} days for a review." if v == 1 else f"Come for a follow-up visit after {n} days."
                    rs = f"Rest completely for {n} days." if v == 1 else f"Take full rest for {n} days."
                elif lang == "hi":
                    fu = f"{days[n]['hi']} दिन बाद दोबारा दिखाइए।" if v == 1 else f"{days[n]['hi']} दिन बाद फॉलो-अप के लिए आइए।"
                    rs = f"{days[n]['hi']} दिन तक पूरा आराम कीजिए।"
                else:
                    fu = f"{days[n]['hg']} din baad review ke liye wapas aana." if v == 1 else f"{days[n]['hg']} din baad follow-up par aana."
                    rs = f"{days[n]['hg']} din tak poora aaram karo."
                add(lang, "FOLLOW_UP", fu, {"days": n}, "FU")
                add(lang, "REST", rs, {"days": n}, "REST")

        for h in hours:
            for te, thi in tests.items():
                if lang == "en":
                    txt = f"Do not eat for {h} hours before your {te}."
                elif lang == "hi":
                    txt = f"{thi} से पहले {hours[h]['hi']} घंटे कुछ न खाएँ।"
                else:
                    txt = f"{te} se pehle {hours[h]['hg']} ghante kuch mat khana."
                add(lang, "FASTING", txt, {"hours": h, "test": te}, "FAST")

        for te, thi in tests.items():
            if lang == "en":
                txt = f"Get a {te} done today."
            elif lang == "hi":
                txt = f"आज {thi} करवा लीजिए।"
            else:
                txt = f"Aaj {te} karwa lijiye."
            add(lang, "TEST", txt, {"test": te}, "TEST")

    fixed = {
        "FLUIDS": {
            "en": [
                "Keep drinking water and warm fluids through the day.",
                "Drink more water and warm liquids today.",
            ],
            "hi": ["दिन भर पानी और गर्म तरल पदार्थ पीते रहें।"],
            "hg": ["Din bhar paani aur warm fluids peete rehna."],
        },
        "EMERGENCY_RETURN": {
            "en": ["If breathing becomes difficult or the pain increases, go to the emergency room immediately."],
            "hi": ["साँस लेने में तकलीफ हो या दर्द बढ़े तो तुरंत इमरजेंसी आइए।"],
            "hg": ["Saans lene mein takleef ho ya dard badhe toh turant emergency aana."],
        },
        "OTHER": {
            "en": ["Avoid spicy food for now.", "Take one tablet at bedtime.", "Your reports look normal."],
            "hi": ["अभी मसालेदार खाना न खाएँ।", "सोने से पहले एक गोली लें।"],
            "hg": ["Abhi spicy food mat khana.", "Sone se pehle ek goli lena."],
        },
    }

    for typ, langs in fixed.items():
        for lang, txts in langs.items():
            for txt in txts:
                add(lang, typ, txt, ({"verbatim": txt} if typ == "OTHER" else {}), typ)

    return corpus


def write_corpus(output_path: Path = DATA_DIR / "corpus_synthetic.jsonl") -> int:
    """Write the synthetic corpus as UTF-8 JSONL and return row count."""
    corpus = build_corpus()
    with open(output_path, "w", encoding="utf-8") as f:
        for row in corpus:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(corpus)


if __name__ == "__main__":
    count = write_corpus()
    print(f"corpus: {count}")
