import csv
import unicodedata
import re
from collections import defaultdict
import statistics

def analyze_fonts_and_build_profiles(csv_path):
    """مرحله 1: شناسایی فونت‌ها و ساخت پروفایل با فرمول صحیح"""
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
    
    # گروه‌بندی بر اساس فونت
    fonts_data = defaultdict(list)
    for row in rows:
        font = row['Font']
        fonts_data[font].append(row)
    
    print(f"\n📊 تعداد فونت‌های شناسایی شده: {len(fonts_data)}")
    
    # ساخت پروفایل برای هر فونت
    font_profiles = {}
    
    for font, chars in fonts_data.items():
        # 🔑 محاسبه میانگین عرض کاراکترها (این کلید موفقیت است)
        widths = [c['Width'] for c in chars if c['Width'] > 0]
        avg_width = statistics.mean(widths) if widths else 5.0
        
        # 🔑 فرمول صحیح: آستانه‌ها بر اساس عرض کاراکتر
        zwnj_threshold = avg_width * 0.20  # 20% عرض متوسط
        space_threshold = avg_width * 0.60  # 60% عرض متوسط
        
        font_profiles[font] = {
            'count': len(chars),
            'avg_width': avg_width,
            'zwnj_threshold': zwnj_threshold,
            'space_threshold': space_threshold
        }
    
    # نمایش پروفایل‌ها
    print("\n" + "=" * 70)
    print("📋 پروفایل فونت‌ها (با فرمول اصلاح‌شده):")
    print("=" * 70)
    
    for font, profile in sorted(font_profiles.items(), key=lambda x: x[1]['count'], reverse=True):
        print(f"\n🔤 فونت: {font}")
        print(f"   تعداد کاراکتر: {profile['count']}")
        print(f"   میانگین عرض: {profile['avg_width']:.2f}")
        print(f"   ZWNJ_THRESHOLD (20%): {profile['zwnj_threshold']:.2f}")
        print(f"   SPACE_THRESHOLD (60%): {profile['space_threshold']:.2f}")
    
    return font_profiles


def rebuild_text_with_dynamic_thresholds(csv_path, font_profiles, output_txt="output_final_corrected.txt", skip_pages=6):
    """مرحله 2: بازسازی متن با آستانه‌های صحیح"""
    print("\n" + "=" * 70)
    print("🔨 مرحله 2: بازسازی متن با آستانه‌های صحیح")
    print("=" * 70)
    
    print(f"⏳ در حال بازسازی متن از: {csv_path}")
    if skip_pages > 0:
        print(f"⚠️ {skip_pages} صفحه ابتدایی نادیده گرفته می‌شود.")
    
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
        page = row['Page']
        if page <= skip_pages:
            continue
        y_line = round(row['Y_Top'], 1)
        pages[page][y_line].append(row)
    
    full_text = []
    
    for page in sorted(pages.keys()):
        page_text = []
        for y_line in sorted(pages[page].keys()):
            line_chars = pages[page][y_line]
            
            # تشخیص جهت خط
            persian_count = sum(1 for r in line_chars if '\u0600' <= str(r['Char']) <= '\u06FF')
            latin_count = sum(1 for r in line_chars if str(r['Char']).isalpha() and not ('\u0600' <= str(r['Char']) <= '\u06FF'))
            is_ltr = latin_count > persian_count
            
            line_chars.sort(key=lambda r: r['X0'], reverse=not is_ltr)
            
            line_result = []
            prev_x1 = None
            prev_x0 = None
            
            for r in line_chars:
                unicode_val = str(r['Unicode'])
                actual_char = unicode_to_char(unicode_val)
                x0 = r['X0']
                x1 = r['X1']
                font = r['Font']
                
                if not actual_char:
                    continue
                
                # مدیریت فاصله
                if actual_char == ' ':
                    line_result.append(' ')
                    if is_ltr: prev_x1 = x1
                    else: prev_x0 = x0
                    continue
                
                # مدیریت اعراب
                if len(actual_char) == 1 and unicodedata.category(actual_char).startswith('M'):
                    if line_result:
                        line_result[-1] += actual_char
                    continue
                
                # مدیریت کشیده
                if actual_char == 'ـ' or unicode_val == 'U+0640':
                    if is_ltr: prev_x1 = x1
                    else: prev_x0 = x0
                    continue
                
                # 🔑 استفاده از آستانه‌های صحیح بر اساس فونت
                if font in font_profiles:
                    profile = font_profiles[font]
                    space_threshold = profile['space_threshold']
                    zwnj_threshold = profile['zwnj_threshold']
                else:
                    # fallback برای فونت‌های ناشناخته
                    space_threshold = 3.5
                    zwnj_threshold = 1.2
                
                # محاسبه فاصله
                gap = 0.0
                if is_ltr:
                    if prev_x1 is not None: gap = x0 - prev_x1
                    prev_x1 = x1
                else:
                    if prev_x0 is not None: gap = prev_x0 - x1
                    prev_x0 = x0
                
                # تصمیم‌گیری بر اساس فاصله
                if gap >= space_threshold:
                    line_result.append(' ')
                elif gap >= zwnj_threshold:
                    line_result.append('\u200c')
                
                line_result.append(actual_char)
            
            # تمیزکاری خط
            line_str = "".join(line_result).strip()
            line_str = safe_persian_cleanup(line_str)
            
            if line_str and not all(unicodedata.category(c).startswith('M') or c in ' \u200c' for c in line_str):
                page_text.append(line_str)
        
        if page_text:
            full_text.append(f"--- صفحه {page -skip_pages } ---\n" + "\n".join(page_text))
    
    with open(output_txt, 'w', encoding='utf-8') as f:
        f.write("\n\n".join(full_text))
    
    print(f"\n✅ بازسازی متن با موفقیت انجام شد!")
    print(f"📁 فایل نهایی در مسیر '{output_txt}' ذخیره گردید.")


def unicode_to_char(unicode_str):
    """تبدیل کد یونیکد به کاراکتر واقعی"""
    if not unicode_str or unicode_str == "N/A":
        return ""
    if "-" in unicode_str:
        return "".join(unicode_to_char(u) for u in unicode_str.split("-"))
    try:
        code_point = int(unicode_str.replace("U+", ""), 16)
        return chr(code_point)
    except:
        return ""


def safe_persian_cleanup(text):
    """تمیزکاری ایمن"""
    if not text:
        return text
    
    ZWNJ = '\u200c'
    
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F]', '', text)
    text = text.replace('\ufffd', '')
    text = text.replace('ي', 'ی').replace('ك', 'ک')
    text = re.sub(r' +', ' ', text)
    text = re.sub(r'\s+([،:؛\(\)])', r'\1', text)
    text = re.sub(r'([،:؛\(\)])\s+', r'\1 ', text)
    text = re.sub(r'(می|نمی)\s+([ا-ی]+)', r'\1' + ZWNJ + r'\2', text)
    
    return text.strip()


if __name__ == "__main__":
    CSV_FILE = "glyph_data_full.csv"
    OUTPUT_FILE = "output_final_corrected.txt"
    
    try:
        # مرحله 1: شناسایی فونت‌ها و ساخت پروفایل با فرمول صحیح
        font_profiles = analyze_fonts_and_build_profiles(CSV_FILE)
        
        # مرحله 2: بازسازی متن با آستانه‌های صحیح
        rebuild_text_with_dynamic_thresholds(CSV_FILE, font_profiles, OUTPUT_FILE, skip_pages=6)
        
    except FileNotFoundError:
        print(f"❌ فایل '{CSV_FILE}' پیدا نشد.")