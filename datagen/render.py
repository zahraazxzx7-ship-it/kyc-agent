import html, json, sys
from playwright.sync_api import sync_playwright
from config import ROOT

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
NUMERIC = {"id_number", "license_number", "tax_number"}

LAYOUT = {
    "id": {"title": "بطاقة هوية شخصية", "w": 880, "color": "#1f4e79", "rows": [
        ("full_name", "الاسم الرباعي"), ("mother_name", "اسم الأم"), ("birth_date", "تاريخ الميلاد"),
        ("id_number", "رقم الهوية"), ("issue_date", "تاريخ الإصدار"), ("expiry_date", "تاريخ الانتهاء")]},
    "license": {"title": "إجازة ممارسة نشاط تجاري", "w": 960, "color": "#7a4a12", "rows": [
        ("business_name", "اسم المحل"), ("owner_name", "اسم المالك"), ("license_number", "رقم الإجازة"),
        ("activity", "نوع النشاط"), ("address", "العنوان"),
        ("issue_date", "تاريخ الإصدار"), ("expiry_date", "تاريخ الانتهاء")]},
    "tax": {"title": "بطاقة التسجيل الضريبي", "w": 800, "color": "#2e6b3a", "rows": [
        ("taxpayer_name", "اسم المكلف"), ("tax_number", "الرقم الضريبي"),
        ("activity", "النشاط"), ("issue_date", "تاريخ التسجيل")]},
}

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#fff;font-family:'Segoe UI',Tahoma,Arial,sans-serif}
#doc{position:relative;overflow:hidden;direction:rtl;background:#fbfaf5;border:6px double var(--c);padding:24px 30px}
.title{font-size:28px;font-weight:700;color:var(--c);text-align:center;border-bottom:2px solid var(--c);padding-bottom:10px}
.sub{font-size:13px;text-align:center;color:#777;margin:6px 0 14px}
.body{display:flex;gap:24px;align-items:flex-start}
.rows{flex:1}
.row{display:flex;gap:12px;align-items:baseline;padding:8px 0;border-bottom:1px dotted #bbb;font-size:21px}
.lab{color:#555;min-width:150px;font-size:18px}
.val{color:#111;font-weight:600}
.hw{font-family:'Sakkal Majalla','Traditional Arabic',serif;color:#1a3a8a;font-size:32px;font-weight:400;display:inline-block;transform:rotate(-1.5deg)}
.blank{display:inline-block;min-width:170px;border-bottom:1px solid #999}
.photo{width:170px;height:210px;border:2px solid #999;background:#e6e6e6;color:#888;display:flex;align-items:center;justify-content:center;font-size:18px}
.wm{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%) rotate(-22deg);font-size:72px;font-weight:700;color:rgba(0,0,0,.07);white-space:nowrap}
.cover{display:inline-block;width:150px;height:28px;background:linear-gradient(135deg,#d9b38c,#c99a6b);border-radius:8px;box-shadow:inset 0 0 6px rgba(0,0,0,.25)}
"""

def value_html(doc, key, value, occlude_key=None):
    if key == occlude_key:
        return '<span class="cover"></span>'
    if value is None:
        return '<span class="blank">&nbsp;</span>'
    text = str(value)
    if key.endswith("_date"):
        text = text.replace("-", "/")
    if doc["digits"] == "arabic":
        text = text.translate(AR)
    text = html.escape(text)
    if key in NUMERIC or key.endswith("_date"):
        text = f'<bdi dir="ltr">{text}</bdi>'
    cls = "val hw" if key in doc["handwritten_fields"] else "val"
    return f'<span class="{cls}">{text}</span>'

def build_html(doc_type, doc, occlude_key=None):
    lay = LAYOUT[doc_type]
    rows = "".join(
        f'<div class="row"><span class="lab">{label}:</span>'
        f'{value_html(doc, key, doc["fields"].get(key), occlude_key)}</div>'
        for key, label in lay["rows"])
    photo = '<div class="photo">صورة</div>' if doc_type == "id" else ""
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div id="doc" style="--c:{lay['color']};width:{lay['w']}px">
<div class="title">{lay['title']}</div><div class="sub">نموذج تدريبي - بيانات خيالية</div>
<div class="body"><div class="rows">{rows}</div>{photo}</div>
<div class="wm">عينة · SPECIMEN</div></div></body></html>"""

def render_all(limit=None):
    sys.stdout.reconfigure(encoding="utf-8")
    identities = json.loads((ROOT / "data/truth/identities.json").read_text(encoding="utf-8"))
    if limit:
        identities = identities[:limit]
    out_dir = ROOT / "data" / "images" / "clean"
    out_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=2, viewport={"width": 1100, "height": 900})
        n = 0
        for x in identities:
            for doc_type, doc in x["documents"].items():
                page.set_content(build_html(doc_type, doc))
                page.locator("#doc").screenshot(path=str(out_dir / f"{x['person_id']}_{doc_type}.png"))
                n += 1
        browser.close()
    print(f"rendered {n} images -> {out_dir}")

if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    render_all(limit)