from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 42
TODAY = date(2026, 9, 22)      # fixed "today" used for all expiry logic
N_PEOPLE = 30
N_LLM = 40                      # ask for extra names as spares

# Planned scenarios (must add up to N_PEOPLE)
SCENARIOS = {
    "clean": 10,
    "spelling_variant": 5,      # license name spelled differently -> should PASS
    "name_mismatch": 5,         # license owner is a different person -> REVIEW
    "expired_id": 3,
    "expired_license": 3,
    "missing_field": 2,         # license expiry line left blank
    "activity_mismatch": 2,     # tax card activity differs from license
}
assert sum(SCENARIOS.values()) == N_PEOPLE

ACTIVITIES = [
    "بيع المواد الغذائية بالمفرد", "صيدلية", "مطعم", "بيع الملابس الجاهزة",
    "تصليح السيارات", "مكتب سفر وسياحة", "بيع الهواتف والإكسسوارات", "مخبز",
    "بيع مواد البناء", "صالون حلاقة", "مكتبة وقرطاسية", "بيع الخضروات والفواكه",
]
# Fields expected per document type (must match the keys used in render.py / build_truth.py)
DOC_FIELDS = {
    "id": ["full_name", "mother_name", "birth_date", "id_number", "issue_date", "expiry_date"],
    "license": ["business_name", "owner_name", "license_number", "activity", "address",
                "issue_date", "expiry_date"],
    "tax": ["taxpayer_name", "tax_number", "activity", "issue_date"],
}