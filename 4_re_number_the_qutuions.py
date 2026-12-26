import json
import os

input_file = "questions.json"          # نام فایل اصلی شما
output_file = "questions_renumbered.json"  # نام فایل خروجی

# خواندن فایل
with open(input_file, "r", encoding="utf-8") as f:
    data = json.load(f)

# اگر فایل یک لیست است
if isinstance(data, list):
    questions = data
else:
    # اگر فایل یک دیکشنری با کلید questions باشد
    if isinstance(data, dict) and "questions" in data:
        questions = data["questions"]
    else:
        raise ValueError("فرمت فایل پشتیبانی نمی‌شود.")

# مرتب‌سازی بر اساس ترتیب فعلی
# چون می‌خواهیم idها پشت هم باشند، ترتیب فعلی مهم است
# اگر بخواهید بر اساس id فعلی مرتب شود، این خط را فعال کنید:
# questions.sort(key=lambda x: x["id"])

# بازنویسی idها
for i, q in enumerate(questions, start=1):
    q["id"] = i

# ذخیره فایل جدید
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(questions, f, ensure_ascii=False, indent=2)

print("تعداد سؤال‌ها:", len(questions))
print("فایل جدید ذخیره شد:", output_file)