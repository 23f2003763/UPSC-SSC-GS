import json
import random
import re
from collections import Counter
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OCR_PATH = ROOT / "data" / "ocr_pages.json"
OUT_PATH = ROOT / "data" / "course.json"


CHAPTERS = [
    ("ch-01", "The Decline of the Mughal Empire", 9, 24),
    ("ch-02", "Indian States and Society in the 18th Century", 25, 54),
    ("ch-03", "The Beginnings of European Settlements", 55, 72),
    ("ch-04", "The British Conquest of India", 73, 95),
    ("ch-05", "The Structure of the Government and the Economic Policies of the British Empire in India, 1757-1857", 96, 114),
    ("ch-06", "Administrative Organisation and Social and Cultural Policy", 115, 131),
    ("ch-07", "Social and Cultural Awakening in the First Half of the 19th Century", 132, 140),
    ("ch-08", "The Revolt of 1857", 141, 158),
    ("ch-09", "Administrative Changes After 1858", 159, 172),
    ("ch-10", "India and Her Neighbours", 173, 189),
    ("ch-11", "Economic Impact of the British Rule", 190, 203),
    ("ch-12", "Growth of New India: The Nationalist Movement 1858-1905", 204, 222),
    ("ch-13", "Growth of New India: Religious and Social Reform After 1858", 223, 242),
    ("ch-14", "Nationalist Movement 1905-1918", 243, 268),
    ("ch-15", "Struggle for Swaraj", 269, 315),
]


STOPWORDS = {
    "about", "after", "again", "against", "also", "among", "and", "another", "any", "are", "because",
    "been", "before", "being", "between", "both", "but", "came", "can", "chapter", "could", "did",
    "during", "each", "empire", "even", "every", "from", "government", "great", "had", "has", "have",
    "her", "him", "his", "india", "indian", "into", "its", "made", "many", "may", "modern", "more",
    "most", "movement", "new", "not", "now", "one", "only", "other", "people", "political", "rule",
    "said", "same", "some", "state", "states", "such", "than", "that", "the", "their", "them", "there",
    "these", "they", "this", "those", "through", "under", "upon", "was", "were", "when", "which",
    "while", "who", "with", "would", "year", "years",
}


def clean_text(text):
    text = (text or "").replace("\u00ad", "")
    text = re.sub(r"([a-z])-\s+([a-z])", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"^[A-Z0-9 '\-—:.,]{8,80}\s+\d{1,3}\s+", "", text)
    text = re.sub(r"^\d{1,3}\s+(MODERN\s+)?INDIA\s+", "", text, flags=re.I)
    return text.strip()


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
    sentences = []
    for sentence in parts:
        sentence = sentence.strip(" .")
        if 45 <= len(sentence) <= 360 and len(sentence.split()) >= 8:
            sentences.append(sentence)
    if not sentences and text:
        chunks = [text[i:i + 260].strip() for i in range(0, len(text), 260)]
        sentences.extend([c for c in chunks if len(c) > 45])
    return sentences


def keywords(text, limit=14):
    words = re.findall(r"[A-Za-z][A-Za-z-]{3,}", text)
    counts = Counter(w.strip("-").lower() for w in words if w.lower() not in STOPWORDS)
    return [word.title() for word, _ in counts.most_common(limit)]


def entities(text, limit=60):
    items = []
    for match in re.finditer(r"\b(?:[A-Z][a-zA-Z'-]+|[A-Z]{2,})(?:\s+(?:of|and|the|[A-Z][a-zA-Z'-]+|[A-Z]{2,})){0,5}", text):
        value = re.sub(r"\s+", " ", match.group(0)).strip(" ,.;:-")
        if len(value) < 4 or value.lower() in STOPWORDS:
            continue
        if value not in items:
            items.append(value)
    for year in re.findall(r"\b(?:1[5-9]\d{2}|20\d{2})\b", text):
        if year not in items:
            items.append(year)
    return items[:limit]


def compact(sentence, size=220):
    sentence = re.sub(r"\s+", " ", sentence).strip()
    if len(sentence) <= size:
        return sentence
    cut = sentence[:size].rsplit(" ", 1)[0]
    return cut + "..."


def title_from(sentence, fallback, index):
    keys = keywords(sentence, 4)
    if keys:
        return f"{keys[0]} Focus"
    return f"{fallback} Point {index}"


def make_summary(sentences, keys):
    selected = sentences[:3]
    if not selected:
        return "Review the page OCR and use the generated questions to reinforce this module."
    lead = " ".join(compact(s, 170) for s in selected)
    if keys:
        lead += " Key terms: " + ", ".join(keys[:6]) + "."
    return lead


def make_slides(module_id, chapter_title, module_title, page, sentences, keys, ents):
    if not sentences:
        sentences = [f"This module belongs to {chapter_title} and should be reviewed with the source page."]
    if not keys:
        keys = ["Context", "Policy", "Change", "Resistance"]
    if not ents:
        ents = keys[:]

    slides = []
    templates = [
        ("concept", "{title}", "Understand this idea: {sentence}"),
        ("cause", "Cause and Effect", "Ask why this mattered: {sentence}"),
        ("people", "{entity}", "Connect the person, place, or institution to the chapter argument: {sentence}"),
        ("timeline", "Timeline Anchor", "Place this detail in sequence: {sentence}"),
        ("revision", "Recall Prompt", "Before moving on, explain in your own words: {sentence}"),
        ("link", "Chapter Link", "Link this point back to {chapter}: {sentence}"),
        ("exam", "Exam Lens", "This can become an MCQ, short note, or cause-effect answer: {sentence}"),
        ("memory", "{key}", "Memory hook: associate {key} with this page detail: {sentence}"),
    ]

    for i in range(36):
        sentence = sentences[i % len(sentences)]
        key = keys[i % len(keys)]
        entity = ents[i % len(ents)]
        kind, title_tpl, body_tpl = templates[i % len(templates)]
        slides.append({
            "id": f"{module_id}-sl-{i + 1:02d}",
            "type": kind,
            "title": title_tpl.format(title=title_from(sentence, "Learning", i + 1), entity=entity, key=key),
            "body": compact(body_tpl.format(sentence=compact(sentence, 210), chapter=chapter_title, key=key), 300),
            "sourcePage": page,
            "tags": list(dict.fromkeys([key, entity, kind]))[:5],
        })
    return slides


def make_flashcards(module_id, sentences, keys, ents):
    cards = []
    pool = ents + keys
    for i in range(12):
        sentence = sentences[i % len(sentences)] if sentences else ""
        answer = pool[i % len(pool)] if pool else "the module theme"
        cards.append({
            "id": f"{module_id}-fc-{i + 1:02d}",
            "front": f"What should you remember about {answer} here?",
            "back": compact(sentence, 240) if sentence else f"Review {answer} in this module and connect it to the chapter argument.",
        })
    return cards


def option_set(answer, pool, rng):
    clean_pool = [p for p in dict.fromkeys(pool) if p and p.lower() != answer.lower() and len(p) <= 80]
    rng.shuffle(clean_pool)
    options = [answer] + clean_pool[:3]
    while len(options) < 4:
        options.append(["economic policy", "political authority", "social reform", "national awakening"][len(options) - 1])
    rng.shuffle(options)
    return options


def cloze(sentence, answer):
    pattern = re.compile(re.escape(answer), re.I)
    if pattern.search(sentence):
        return compact(pattern.sub("____", sentence, count=1), 260)
    return compact(sentence, 240)


def make_mcqs(module_id, sentences, keys, ents, chapter_pool, rng):
    mcqs = []
    local_pool = list(dict.fromkeys(ents + keys + chapter_pool))
    for i in range(7):
        sentence = sentences[i % len(sentences)] if sentences else ""
        candidates = entities(sentence, 12) + re.findall(r"\b(?:1[5-9]\d{2}|20\d{2})\b", sentence) + keys
        answer = next((c for c in candidates if 3 <= len(c) <= 80), (local_pool or ["Modern India"])[0])
        prompt = cloze(sentence, answer) if sentence else f"Which item is a key focus of this module?"
        mcqs.append({
            "id": f"{module_id}-mcq-{i + 1:02d}",
            "question": f"Complete the source-based point: {prompt}",
            "options": option_set(answer, local_pool, rng),
            "answer": answer,
            "explanation": compact(sentence, 260) if sentence else f"{answer} is one of the extracted key terms for this module.",
            "sourcePage": None,
        })
    return mcqs


def make_true_false(module_id, sentences, ents, rng):
    tf = []
    for i in range(4):
        sentence = sentences[i % len(sentences)] if sentences else ""
        is_true = i % 2 == 0
        statement = compact(sentence, 240) if sentence else "This module should be reviewed with the source page."
        if not is_true and ents:
            replacement = ents[(i + 3) % len(ents)]
            first = ents[i % len(ents)]
            statement = compact(re.sub(re.escape(first), replacement, statement, count=1), 240)
        tf.append({
            "id": f"{module_id}-tf-{i + 1:02d}",
            "statement": statement,
            "answer": is_true,
            "explanation": compact(sentence, 240) if sentence else "Generated from the module OCR text.",
        })
    return tf


def make_revision_rows(sentences, keys, ents):
    rows = []
    for i in range(8):
        sentence = sentences[i % len(sentences)] if sentences else ""
        rows.append({
            "topic": (keys[i % len(keys)] if keys else f"Point {i + 1}"),
            "detail": compact(sentence, 180) if sentence else "Review source page.",
            "remember": (ents[i % len(ents)] if ents else "Connect to chapter theme"),
        })
    return rows


def section_title(page_text, chapter_title, page):
    match = re.search(r"\b([A-Z][A-Z '\-—,&]{8,70})\b", page_text)
    if match and not match.group(1).startswith("MODERN INDIA"):
        return match.group(1).title()
    keys = keywords(page_text, 3)
    if keys:
        return " / ".join(keys[:3])
    return f"{chapter_title}: Page {page}"


def main():
    data = json.loads(OCR_PATH.read_text(encoding="utf-8-sig"))
    pages = {int(p["page"]): clean_text(p.get("text", "")) for p in data["pages"]}
    rng = random.Random(1857)
    chapters = []
    totals = {"chapters": len(CHAPTERS), "modules": 0, "slides": 0, "flashcards": 0, "mcqs": 0, "trueFalse": 0}

    for ch_index, (chapter_id, title, start, end) in enumerate(CHAPTERS, 1):
        chapter_text = " ".join(pages.get(page, "") for page in range(start, end + 1))
        chapter_entities = entities(chapter_text, 160)
        chapter_keys = keywords(chapter_text, 24)
        modules = []

        for page in range(start, end + 1):
            text = pages.get(page, "")
            sentences = split_sentences(text)
            keys = keywords(text, 12) or chapter_keys[:12]
            ents = entities(text, 32) or chapter_entities[:32]
            module_id = f"{chapter_id}-p{page:03d}"
            module_title = section_title(text, title, page)
            slides = make_slides(module_id, title, module_title, page, sentences, keys, ents)
            flashcards = make_flashcards(module_id, sentences, keys, ents)
            mcqs = make_mcqs(module_id, sentences, keys, ents, chapter_entities + chapter_keys, rng)
            for q in mcqs:
                q["sourcePage"] = page
            true_false = make_true_false(module_id, sentences, ents, rng)
            module = {
                "id": module_id,
                "chapterId": chapter_id,
                "number": len(modules) + 1,
                "title": module_title,
                "pageStart": page,
                "pageEnd": page,
                "summary": make_summary(sentences, keys),
                "keyTerms": keys,
                "sourceExcerpt": compact(text, 520),
                "image": f"assets/chapter-{ch_index:02d}.png",
                "slides": slides,
                "flashcards": flashcards,
                "mcqs": mcqs,
                "trueFalse": true_false,
                "revisionTable": make_revision_rows(sentences, keys, ents),
            }
            modules.append(module)
            totals["slides"] += len(slides)
            totals["flashcards"] += len(flashcards)
            totals["mcqs"] += len(mcqs)
            totals["trueFalse"] += len(true_false)

        totals["modules"] += len(modules)
        chapter = {
            "id": chapter_id,
            "number": ch_index,
            "title": title,
            "pageStart": start,
            "pageEnd": end,
            "image": f"assets/chapter-{ch_index:02d}.png",
            "summary": make_summary(split_sentences(chapter_text), chapter_keys),
            "keyTerms": chapter_keys,
            "modules": modules,
        }
        chapters.append(chapter)

    course = {
        "metadata": {
            "title": "Modern India",
            "author": "Bipan Chandra",
            "source": str(data.get("source", "Modern-India-Bipan-Chandra.pdf")),
            "generatedAt": datetime.now().isoformat(timespec="seconds"),
            "ocrPages": data.get("pageCount", len(data["pages"])),
            "note": "Generated from OCR of the supplied scanned PDF. Review source-page references for any OCR uncertainty.",
            "totals": totals,
        },
        "chapters": chapters,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(course, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(course["metadata"]["totals"], indent=2))


if __name__ == "__main__":
    main()
