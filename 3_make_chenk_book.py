import csv
import unicodedata
import re
from collections import defaultdict
import statistics
import os

def analyze_fonts_and_build_profiles(csv_path):
    """مرحله 1: شناسایی فونت‌ها و ساخت پروفایل"""
    print("=" * 70)
    print("🔍 مرحله 1: شناسایی فونت‌ها و ساخت پروفایل")
    print("=" * 70)
    
    rows = []
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                row['Page'] = int(row['Page'])
                row['X0'] = float(row['X0'])
                row['X1'] = float(row['X1'])
                row['Y_Top'] = float(row['Y_Top'])
                row['Width'] = float(row.get('Width', 5.0))
                rows.append(row)
            except (ValueError, KeyError):
                continue
    
    print(f"✅ تعداد کل کاراکترها: {len(rows)}")
    
    fonts_data = defaultdict(list)
    for row in rows:
        fonts_data[row['Font']].append(row)
    
    font_profiles = {}
    for font, chars in fonts_data.items():
        widths = [c['Width'] for c in chars if c['Width'] > 0]
        avg_width = statistics.mean(widths) if widths else 5.0
        font_profiles[font] = {
            'avg_width': avg_width,
            'zwnj_threshold': avg_width * 0.20,
            'space_threshold': avg_width * 0.60
        }
    
    print(f"📊 {len(font_profiles)} پروفایل فونت با موفقیت ساخته شد.")
    return font_profiles


def rebuild_text_in_chunks(csv_path, font_profiles, output_prefix="output_part", chunk_size=20, skip_pages=6):
    """مرحله 2: بازسازی متن و ذخیره در فایل‌های تکه‌تکه (Chunked)"""
    print("\n" + "=" * 70)
    print(f"🔨 مرحله 2: بازسازی متن در تکه‌های {chunk_size} صفحه‌ای")
    print("=" * 70)
    
    rows = []
    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                row['Page'] = int(row['Page'])
                row['X0'] = float(row['X0'])
                row['X1'] = float(row['X1'])
                row['Y_Top'] = float(row['Y_Top'])
                rows.append(row)
            except (ValueError, KeyError):
                continue
    
    pages = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row['Page'] <= skip_pages:
            continue
        pages[row['Page']][round(row['Y_Top'], 1)].append(row)
    
    current_chunk_text = []
    current_page_count = 0
    file_index = 1
    
    def save_current_chunk():
        nonlocal current_chunk_text, current_page_count, file_index
        if not current_chunk_text:
            return
        
        filename = f"{output_prefix}_{file_index}.txt"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("\n\n".join(current_chunk_text))
        
        print(f"✅ فایل '{filename}' با {current_page_count} صفحه ذخیره شد.")
        
        # ریست کردن برای تکه بعدی
        current_chunk_text = []
        current_page_count = 0
        file_index += 1

    print("⏳ در حال پردازش صفحات...")
    for page in sorted(pages.keys()):
        page_text = []
        for y_line in sorted(pages[page].keys()):
            line_chars = pages[page][y_line]
            
            persian_count = sum(1 for r in line_chars if '\u0600' <= str(r['Char']) <= '\u06FF')
            latin_count = sum(1 for r in line_chars if str(r['Char']).isalpha() and not ('\u0600' <= str(r['Char']) <= '\u06FF'))
            is_ltr = latin_count > persian_count
            
            line_chars.sort(key=lambda r: r['X0'], reverse=not is_ltr)
            
            line_result = []
            prev_x1, prev_x0 = None, None
            
            for r in line_chars:
                unicode_val = str(r['Unicode'])
                actual_char = unicode_to_char(unicode_val)
                x0, x1, font = r['X0'], r['X1'], r['Font']
                
                if not actual_char or actual_char == ' ':
                    if actual_char == ' ':
                        line_result.append(' ')
                        prev_x1 = x1 if is_ltr else prev_x1
                        prev_x0 = x0 if not is_ltr else prev_x0
                    continue
                
                if len(actual_char) == 1 and unicodedata.category(actual_char).startswith('M'):
                    if line_result: line_result[-1] += actual_char
                    continue
                
                if actual_char == 'ـ' or unicode_val == 'U+0640':
                    prev_x1 = x1 if is_ltr else prev_x1
                    prev_x0 = x0 if not is_ltr else prev_x0
                    continue
                
                profile = font_profiles.get(font, {'space_threshold': 3.5, 'zwnj_threshold': 1.2})
                gap = (x0 - prev_x1) if is_ltr and prev_x1 else ((prev_x0 - x1) if not is_ltr and prev_x0 else 0.0)
                
                if gap >= profile['space_threshold']:
                    line_result.append(' ')
                elif gap >= profile['zwnj_threshold']:
                    line_result.append('\u200c')
                
                line_result.append(actual_char)
                prev_x1, prev_x0 = (x1, prev_x0) if is_ltr else (prev_x1, x0)
            
            line_str = safe_persian_cleanup("".join(line_result).strip())
            if line_str and not all(unicodedata.category(c).startswith('M') or c in ' \u200c' for c in line_str):
                page_text.append(line_str)
        
        if page_text:
            current_chunk_text.append(f"--- صفحه {page-skip_pages} ---\n" + "\n".join(page_text))
            current_page_count += 1
            
            # اگر به اندازه chunk_size رسیدیم، فایل را ذخیره و ریست کن
            if current_page_count >= chunk_size:
                save_current_chunk()

    # ذخیره تکه باقی‌مانده (اگر صفحات باقی مانده باشند)
    save_current_chunk()
    print("\n🎉 عملیات با موفقیت به پایان رسید!")


def unicode_to_char(unicode_str):
    if not unicode_str or unicode_str == "N/A": return ""
    if "-" in unicode_str: return "".join(unicode_to_char(u) for u in unicode_str.split("-"))
    try: return chr(int(unicode_str.replace("U+", ""), 16))
    except: return ""

def safe_persian_cleanup(text):
    if not text: return text
    ZWNJ = '\u200c'
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F]', '', text).replace('\ufffd', '')
    text = text.replace('ي', 'ی').replace('ك', 'ک')
    text = re.sub(r' +', ' ', text)
    text = re.sub(r'\s+([،:؛\(\)])', r'\1', text)
    text = re.sub(r'([،:؛\(\)])\s+', r'\1 ', text)
    text = re.sub(r'(می|نمی)\s+([ا-ی]+)', r'\1' + ZWNJ + r'\2', text)
    return text.strip()

if __name__ == "__main__":
    CSV_FILE = "glyph_data_full.csv"
    
    try:
        # 1. ساخت پروفایل فونت‌ها (فقط یک بار اجرا می‌شود و سریع است)
        profiles = analyze_fonts_and_build_profiles(CSV_FILE)
        
        # 2. تولید فایل‌های ۲۰ صفحه‌ای
        # chunk_size=20 یعنی هر فایل حداکثر ۲۰ صفحه خواهد داشت
        rebuild_text_in_chunks(CSV_FILE, profiles, output_prefix="book_chunk", chunk_size=10, skip_pages=6)
        
    except FileNotFoundError:
        print(f"❌ فایل '{CSV_FILE}' پیدا نشد.")