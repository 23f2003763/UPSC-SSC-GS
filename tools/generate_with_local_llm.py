import argparse
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OCR_PATH = ROOT / "data" / "ocr_pages.json"
OUT_DIR = ROOT / "data" / "llm_pages"
MODEL = "qwen2.5:3b"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"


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


def clean_text(text):
    text = (text or "").replace("\u00ad", "")
    text = re.sub(r"([a-z])-\s+([a-z])", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chapter_for_page(page):
    for chapter_id, title, start, end in CHAPTERS:
        if start <= page <= end:
            return chapter_id, title
    return "front", "Modern India"


def load_pages():
    data = json.loads(OCR_PATH.read_text(encoding="utf-8-sig"))
    return {int(p["page"]): clean_text(p.get("text", "")) for p in data["pages"]}


def call_ollama(prompt, model, timeout):
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.15,
            "top_p": 0.85,
            "num_ctx": 4096,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body.get("response", "")


def parse_json(text):
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def prompt_for_page(page, chapter_title, text):
    source = text[:4200]
    return f"""
You are building a serious exam-prep web course from a scanned OCR page of Bipan Chandra's Modern India.
Use ONLY this one page. Do not invent facts. Fix obvious OCR spelling only when the meaning is clear.
Write concise original study material, not long copied prose.

Chapter: {chapter_title}
Source PDF page: {page}
OCR page text:
\"\"\"
{source}
\"\"\"

Return valid JSON exactly with this shape:
{{
  "pageTitle": "short specific title",
  "summary": "90-130 word high-yield summary",
  "learningSlides": [
    {{"title": "specific slide title", "body": "2-3 short sentences teaching one fact or idea", "tags": ["term","theme"]}}
  ],
  "flashcards": [
    {{"front": "question", "back": "answer"}}
  ],
  "mcqs": [
    {{"question": "exam-style MCQ", "options": ["A", "B", "C", "D"], "answer": "exact option text", "explanation": "why the answer is correct"}}
  ],
  "trueFalse": [
    {{"statement": "statement", "answer": true, "explanation": "brief correction or support"}}
  ],
  "revisionTable": [
    {{"topic": "topic", "detail": "specific detail", "remember": "memory cue"}}
  ]
}}

Required counts: 14 learningSlides, 10 flashcards, 8 mcqs, 4 trueFalse, 8 revisionTable rows.
Every MCQ must have exactly 4 plausible options and one answer copied exactly from options.
Questions should cover names, dates, causes, consequences, policies, institutions, movements, and comparisons whenever present on the page.
"""


def normalize_page(raw, page, chapter_id, chapter_title):
    raw.setdefault("pageTitle", f"{chapter_title}: Page {page}")
    raw.setdefault("summary", "")
    raw.setdefault("learningSlides", [])
    raw.setdefault("flashcards", [])
    raw.setdefault("mcqs", [])
    raw.setdefault("trueFalse", [])
    raw.setdefault("revisionTable", [])

    for index, slide in enumerate(raw["learningSlides"], 1):
        slide["id"] = f"{chapter_id}-p{page:03d}-ai-sl-{index:02d}"
        slide["sourcePage"] = page
        slide.setdefault("type", "ai")
        slide.setdefault("tags", [])

    for index, card in enumerate(raw["flashcards"], 1):
        card["id"] = f"{chapter_id}-p{page:03d}-ai-fc-{index:02d}"

    valid_mcqs = []
    for index, q in enumerate(raw["mcqs"], 1):
        options = q.get("options", [])
        answer = q.get("answer", "")
        if isinstance(answer, str) and answer.strip().upper() in {"A", "B", "C", "D"} and len(options) == 4:
            answer = options[ord(answer.strip().upper()) - ord("A")]
            q["answer"] = answer
        if len(options) != 4 or answer not in options:
            continue
        q["id"] = f"{chapter_id}-p{page:03d}-ai-mcq-{index:02d}"
        q["sourcePage"] = page
        valid_mcqs.append(q)
    raw["mcqs"] = valid_mcqs

    for index, item in enumerate(raw["trueFalse"], 1):
        item["id"] = f"{chapter_id}-p{page:03d}-ai-tf-{index:02d}"
        item["answer"] = bool(item.get("answer"))

    raw["chapterId"] = chapter_id
    raw["chapterTitle"] = chapter_title
    raw["sourcePage"] = page
    raw["generatedBy"] = MODEL
    return raw


def page_range(spec):
    if not spec:
        return list(range(9, 316))
    pages = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            start, end = [int(x) for x in part.split("-", 1)]
            pages.extend(range(start, end + 1))
        elif part:
            pages.append(int(part))
    return sorted(set(pages))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--pages", default="")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()

    pages = load_pages()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    selected = page_range(args.pages)

    for page in selected:
        text = pages.get(page, "")
        if len(text) < 80:
            continue
        out_path = OUT_DIR / f"page-{page:03d}.json"
        if out_path.exists() and not args.force:
            print(f"skip page {page}: already generated")
            continue

        chapter_id, chapter_title = chapter_for_page(page)
        prompt = prompt_for_page(page, chapter_title, text)
        last_error = None
        for attempt in range(1, 4):
            try:
                response = call_ollama(prompt, args.model, args.timeout)
                parsed = normalize_page(parse_json(response), page, chapter_id, chapter_title)
                out_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"generated page {page}: {len(parsed['mcqs'])} mcqs, {len(parsed['learningSlides'])} slides")
                break
            except (json.JSONDecodeError, urllib.error.URLError, TimeoutError, ValueError) as exc:
                last_error = exc
                print(f"retry page {page} attempt {attempt}: {exc}")
                time.sleep(2 * attempt)
        else:
            raise RuntimeError(f"failed page {page}: {last_error}")


if __name__ == "__main__":
    main()
