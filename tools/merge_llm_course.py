import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COURSE_PATH = ROOT / "data" / "course.json"
LLM_DIR = ROOT / "data" / "llm_pages"


def main():
    course = json.loads(COURSE_PATH.read_text(encoding="utf-8"))
    modules_by_page = {}
    for chapter in course["chapters"]:
        for module in chapter["modules"]:
            modules_by_page[int(module["pageStart"])] = module

    merged = 0
    ai_slides = 0
    ai_mcqs = 0
    for path in sorted(LLM_DIR.glob("page-*.json")):
        page_data = json.loads(path.read_text(encoding="utf-8"))
        module = modules_by_page.get(int(page_data["sourcePage"]))
        if not module:
            continue
        module["title"] = page_data.get("pageTitle") or module["title"]
        module["summary"] = page_data.get("summary") or module["summary"]
        module["aiGenerated"] = True
        module["slides"] = page_data.get("learningSlides", []) + module["slides"]
        module["flashcards"] = page_data.get("flashcards", []) + module["flashcards"]
        module["mcqs"] = page_data.get("mcqs", []) + module["mcqs"]
        module["trueFalse"] = page_data.get("trueFalse", []) + module["trueFalse"]
        module["revisionTable"] = page_data.get("revisionTable", []) or module["revisionTable"]
        merged += 1
        ai_slides += len(page_data.get("learningSlides", []))
        ai_mcqs += len(page_data.get("mcqs", []))

    totals = {"chapters": len(course["chapters"]), "modules": 0, "slides": 0, "flashcards": 0, "mcqs": 0, "trueFalse": 0}
    for chapter in course["chapters"]:
        totals["modules"] += len(chapter["modules"])
        for module in chapter["modules"]:
            totals["slides"] += len(module["slides"])
            totals["flashcards"] += len(module["flashcards"])
            totals["mcqs"] += len(module["mcqs"])
            totals["trueFalse"] += len(module["trueFalse"])
    course["metadata"]["totals"] = totals
    course["metadata"]["llmMergedPages"] = merged
    course["metadata"]["llmAddedSlides"] = ai_slides
    course["metadata"]["llmAddedMcqs"] = ai_mcqs
    COURSE_PATH.write_text(json.dumps(course, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(course["metadata"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
