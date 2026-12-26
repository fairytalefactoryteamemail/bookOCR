
import argparse
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path


PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
ENGLISH_DIGITS = "0123456789"

DIGIT_MAP = str.maketrans(
    PERSIAN_DIGITS + ARABIC_DIGITS,
    ENGLISH_DIGITS + ENGLISH_DIGITS
)


def normalize_digits(value):
    return str(value).translate(DIGIT_MAP)


def parse_reference(reference):
    text = normalize_digits(reference)

    chapter = re.search(r"فصل\s*(\d+)", text)
    section = re.search(r"گفتار\s*(\d+)", text)
    page = re.search(r"صفحه\s*(\d+)", text)

    if not page:
        raise ValueError(f"Page number not found: {reference}")

    if not chapter or not section:
        raise ValueError(f"Chapter or section not found: {reference}")

    return {
        "chapter_number": int(chapter.group(1)),
        "section_number": int(section.group(1)),
        "printed_page": int(page.group(1))
    }


def create_question_code(book_code, chapter, section, index):
    return (
        f"{book_code}-"
        f"CH{chapter:02d}-"
        f"SEC{section:02d}-"
        f"{index:06d}"
    )


def process_question(question, index, config):
    required_fields = [
        "id",
        "question",
        "options",
        "correct_answer",
        "analysis",
        "reference"
    ]

    for field in required_fields:
        if field not in question:
            raise ValueError(f"Missing field: {field}")

    if not isinstance(question["options"], dict):
        raise ValueError("Options must be a JSON object")

    options = question["options"]
    correct_key = str(question["correct_answer"]).lower()

    if correct_key not in options:
        raise ValueError("Correct answer does not exist in options")

    reference = parse_reference(question["reference"])

    book = config["book"]
    edition = config["edition"]
    source_config = config["source"]
    pipeline = config["pipeline"]

    chapter = reference["chapter_number"]
    section = reference["section_number"]
    printed_page = reference["printed_page"]

    drop_count = int(source_config["page_drop_count"])

    pdf_page = printed_page + drop_count

    question_id = str(uuid.uuid4())
    source_id = str(uuid.uuid4())

    option_list = []

    for order, (key, value) in enumerate(options.items(), start=1):
        option_id = f"{question_id}-{key.upper()}"

        option_list.append({
            "option_id": option_id,
            "key": key,
            "text": value,
            "order": order
        })

        if key == correct_key:
            correct_option_id = option_id

    now = datetime.now(timezone.utc).isoformat()

    return {
        "schema_version": "1.0.0",

        "question_id": question_id,

        "question_code": create_question_code(
            book["book_code"],
            chapter,
            section,
            index
        ),

        "identity": {
            "book_id": book["book_id"],
            "book_code": book["book_code"],
            "book_title": book["title"],
            "subject": book["subject"],
            "grade": book["grade"],
            "academic_track": book["academic_track"],
            "language": book["language"],
            "publisher": book["publisher"],

            "edition_id": edition["edition_id"],
            "publication_year": edition["publication_year"],
            "edition_number": edition["edition_number"],
            "print_number": edition["print_number"],
            "isbn": edition["isbn"]
        },

        "classification": {
            "chapter_id": (
                f"{book['book_code']}-CH{chapter:02d}"
            ),
            "chapter_number": chapter,

            "section_id": (
                f"{book['book_code']}-CH{chapter:02d}"
                f"-SEC{section:02d}"
            ),
            "section_number": section,

            "topic_ids": [],
            "tags": []
        },

        "content": {
            "question": question["question"],
            "question_type": "single_choice",
            "difficulty": None,
            "options": option_list,
            "correct_option_id": correct_option_id,
            "analysis": question["analysis"]
        },

        "source": {
            "source_id": source_id,
            "pdf_id": source_config["pdf_id"],
            "pdf_filename": source_config["pdf_filename"],
            "edition_id": edition["edition_id"],

            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "page_drop_count": drop_count,

            "chapter_number": chapter,
            "section_number": section,

            "reference_text": question["reference"],
            "source_excerpt": None,

            "start_char": None,
            "end_char": None,

            "source_verified": False
        },

        "generation": {
            "generation_id": str(uuid.uuid4()),
            "source_question_id": question["id"],
            "pipeline_version": pipeline["version"],
            "model": pipeline["model"],
            "prompt_version": pipeline["prompt_version"],
            "generated_at": now
        },

        "validation": {
            "status": "pending",
            "answer_verified": False,
            "analysis_verified": False,
            "source_verified": False,
            "reviewed_at": None,
            "reviewer_id": None
        },

        "metadata": {
            "created_at": now,
            "updated_at": now,
            "is_active": True,
            "revision": 1
        }
    }


def main():
    parser = argparse.ArgumentParser(
        description="TestBox Question JSON Merger"
    )

    parser.add_argument("--input", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    input_path = Path(args.input)
    config_path = Path(args.config)
    output_path = Path(args.output)

    with input_path.open("r", encoding="utf-8") as file:
        raw_data = json.load(file)

    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if not isinstance(raw_data.get("questions"), list):
        raise ValueError("Invalid input: questions array missing")

    results = []

    for index, question in enumerate(raw_data["questions"], start=1):
        try:
            result = process_question(question, index, config)
            results.append(result)

        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(
                f"Question {index} failed: {error}"
            ) from error

    final_data = {
        "schema_version": "1.0.0",
        "book_id": config["book"]["book_id"],
        "edition_id": config["edition"]["edition_id"],
        "total_questions": len(results),
        "questions": results
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            final_data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("Question JSON processing completed.")
    print(f"Questions: {len(results)}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
