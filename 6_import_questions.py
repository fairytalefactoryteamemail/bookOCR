
import json
import mysql.connector
from mysql.connector import IntegrityError

# -------------------------------
# Database Configuration
# -------------------------------

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "testbox_auth",
    "charset": "utf8mb4"
}

# -------------------------------
# Import Questions
# -------------------------------
DEFAULT_BOOK_ID = "110216"
def import_questions(json_path ):

    with open(json_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    # پشتیبانی از آرایه مستقیم یا ساختار questions
    questions = data if isinstance(data, list) else data["questions"]

    db = mysql.connector.connect(**DB_CONFIG)
    cursor = db.cursor()

    inserted = 0
    skipped = 0

    query = """
        INSERT INTO Questions (
            question_id,
            book_id,
            question,
            options,
            correct_answer,
            analysis,
            reference
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """

    try:
        for item in questions:

            values = (
                item["id"],
                item.get("book_id", DEFAULT_BOOK_ID),
                item["question"],
                json.dumps(item["options"], ensure_ascii=False),
                item["correct_answer"],
                item.get("analysis"),
                item.get("reference")
            )

            try:
                cursor.execute(query, values)
                inserted += 1

            except IntegrityError as error:
                if error.errno == 1062:
                  skipped += 1

                  print("\n[SKIPPED - DUPLICATE]")
                  print(f"JSON Row: {questions.index(item) + 1}")
                  print(f"Question ID: {item.get('id')}")
                  print(f"Book ID: {item.get('book_id', DEFAULT_BOOK_ID)}")
                  print(f"Reason: {error.msg}")
                  print("-" * 40)

                  continue

            raise

        db.commit()

        print("Import completed!")
        print(f"Inserted: {inserted}")
        print(f"Skipped: {skipped}")
        print(f"Total processed: {len(questions)}")

    except Exception:
        db.rollback()
        raise

    finally:
        cursor.close()
        db.close()


# -------------------------------
# Run
# -------------------------------

if __name__ == "__main__":

    file_path = "input\زیست دهم .json"

    try:
        import_questions(file_path)

    except Exception as error:
        print("Import failed:", error)
