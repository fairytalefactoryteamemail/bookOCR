import pdfplumber
import csv

def get_unicode_string(text):
    """تبدیل ایمن متن به کد یونیکد"""
    if not text:
        return "N/A"
    if len(text) == 1:
        return f"U+{ord(text):04X}"
    return "-".join([f"U+{ord(c):04X}" for c in text])

def extract_all_glyphs_to_csv(pdf_path, output_csv="glyph_data_full.csv"):
    """استخراج ALL کاراکترها از PDF بدون هیچ فیلتری"""
    print(f"⏳ در حال استخراج تمام کاراکترها از: {pdf_path}")
    
    all_glyphs = []
    
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"📄 تعداد کل صفحات: {total_pages}")
        
        for page_num, page in enumerate(pdf.pages, 1):
            if page_num % 20 == 0:
                print(f"  پردازش صفحه {page_num} از {total_pages}...")
            
            chars = page.chars
            if not chars:
                continue
            
            for char in chars:
                text = char.get('text', '')
                unicode_val = get_unicode_string(text)
                font = char.get('fontname', 'Unknown')
                
                # ذخیره دقیق تمام اطلاعات برای هر کاراکتر
                all_glyphs.append({
                    "Page": page_num,
                    "Char": text,
                    "Unicode": unicode_val,
                    "X0": round(char['x0'], 2),
                    "X1": round(char['x1'], 2),
                    "Y_Top": round(char['top'], 2),
                    "Width": round(char.get('width', 0), 2),
                    "Font": font,
                    "Size": round(char.get('size', 0), 1)
                })
    
    # ذخیره در CSV
    if all_glyphs:
        print(f"\n✅ تعداد کل کاراکترهای استخراج شده: {len(all_glyphs)}")
        
        with open(output_csv, 'w', newline='', encoding='utf-8-sig') as f:
            fieldnames = ["Page", "Char", "Unicode", "X0", "X1", "Y_Top", "Width", "Font", "Size"]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_glyphs)
        
        print(f"✅ داده‌های خام با موفقیت در '{output_csv}' ذخیره شدند.")
    else:
        print("❌ هیچ کاراکتری یافت نشد.")

if __name__ == "__main__":
    PDF_FILE = "your_book.pdf"  # مسیر فایل PDF خود را اینجا بگذارید
    extract_all_glyphs_to_csv(PDF_FILE)