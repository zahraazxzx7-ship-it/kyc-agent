import json, random, sys
import cv2
import numpy as np
from playwright.sync_api import sync_playwright
from config import ROOT, SEED
from render import LAYOUT, build_html

sys.stdout.reconfigure(encoding="utf-8")
rng = random.Random(SEED + 1)          # different stream than build_truth.py

# ---------- camera-style corruption (applied to existing clean PNGs) ----------
def blur(img, k):
    k = k | 1                                   # kernel must be odd
    return cv2.GaussianBlur(img, (k, k), 0)

def rotate(img, angle):
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)

def darken(img, factor):
    return np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)

def glare(img, strength):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = rng.randint(0, w), rng.randint(0, h)
    r = (w + h) / 3
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    mask = np.clip(1 - dist / r, 0, 1) * strength
    overlay = np.stack([mask] * 3, axis=-1) * 255
    return np.clip(img.astype(np.float32) + overlay, 0, 255).astype(np.uint8)

def jpeg_noise(img, quality):
    ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return cv2.imdecode(enc, cv2.IMREAD_COLOR)

SEVERITY = {
    "light":  lambda im: jpeg_noise(blur(im, 3), 70),
    "medium": lambda im: jpeg_noise(darken(rotate(blur(im, 5), rng.uniform(-4, 4)), 0.75), 55),
    "heavy":  lambda im: jpeg_noise(glare(darken(rotate(blur(im, 7), rng.uniform(-7, 7)), 0.55), 0.5), 40),
}

def apply_camera_corruption():
    src_dir = ROOT / "data/images/clean"
    out_dir = ROOT / "data/images/camera"
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for f in sorted(src_dir.glob("*.png")):
        img = cv2.imread(str(f))
        severity = rng.choice(["light", "medium", "heavy"])
        out = SEVERITY[severity](img)
        out_path = out_dir / f.name
        cv2.imwrite(str(out_path), out)
        person_id, doc_type = f.stem.split("_", 1)
        entries.append({"person_id": person_id, "doc_type": doc_type, "variant": "camera",
                         "severity": severity, "occluded_field": None,
                         "path": str(out_path.relative_to(ROOT))})
    print(f"camera-corrupted {len(entries)} images -> {out_dir}")
    return entries

# ---------- occlusion (re-rendered from HTML, exact field coverage) ----------
RISKY_FIELDS = {   # fields we most want to stress-test (numbers/dates: day-1 lesson)
    "id": ["id_number", "birth_date"],
    "license": ["license_number", "expiry_date"],
    "tax": ["tax_number"],
}

def apply_occlusion(n_per_split=6):
    identities = json.loads((ROOT / "data/truth/identities.json").read_text(encoding="utf-8"))
    out_dir = ROOT / "data" / "images" / "occluded"
    out_dir.mkdir(parents=True, exist_ok=True)
    by_split = {}
    for x in identities:
        by_split.setdefault(x["split"], []).append(x)
    chosen = []
    for s, group in by_split.items():
        rng.shuffle(group)
        chosen += group[:n_per_split]

    entries = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(device_scale_factor=2, viewport={"width": 1100, "height": 900})
        for x in chosen:
            doc_type = rng.choice(list(RISKY_FIELDS.keys()))
            field = rng.choice(RISKY_FIELDS[doc_type])
            doc = x["documents"][doc_type]
            page.set_content(build_html(doc_type, doc, occlude_key=field))
            out_path = out_dir / f"{x['person_id']}_{doc_type}_occ.png"
            page.locator("#doc").screenshot(path=str(out_path))
            entries.append({"person_id": x["person_id"], "doc_type": doc_type, "variant": "occlusion",
                             "severity": None, "occluded_field": field,
                             "path": str(out_path.relative_to(ROOT))})
        browser.close()
    print(f"occluded {len(entries)} images -> {out_dir}")
    return entries

# ---------- manifest ----------
if __name__ == "__main__":
    manifest = apply_camera_corruption() + apply_occlusion()
    out = ROOT / "data" / "images" / "manifest.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved manifest ({len(manifest)} entries) -> {out}")