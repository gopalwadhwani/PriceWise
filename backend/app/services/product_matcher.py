import re
from typing import Dict, Any, Optional, Tuple, Set


COMMON_BRANDS = [
    "apple", "samsung", "google", "oneplus", "xiaomi", "redmi", "realme",
    "motorola", "oppo", "vivo", "asus", "dell", "hp", "lenovo", "acer",
    "sony", "boat", "noise", "boult", "zebronics", "jbl", "sennheiser",
    "nova", "aero", "zenith"
]

COLOR_LIST = [
    "black", "white", "silver", "blue", "midnight", "starlight", "titanium",
    "gold", "gray", "grey", "green", "red", "purple", "yellow", "orange", "pink"
]


def extract_specs(text: str) -> Dict[str, Optional[str]]:
    """
    Extract structured specs (RAM, Storage, Brand, Model, Color) from text.
    """
    cleaned = " " + text.lower().replace("-", " ").replace("_", " ") + " "
    specs: Dict[str, Optional[str]] = {
        "brand": None,
        "model": None,
        "ram": None,
        "storage": None,
        "color": None,
    }

    # 1. Brand Detection
    for b in COMMON_BRANDS:
        pattern = rf"\b{re.escape(b)}\b"
        if re.search(pattern, cleaned):
            specs["brand"] = b
            break

    # 2. Combined RAM/Storage patterns e.g., "8gb/128gb", "8gb + 128gb", "8/128"
    combo_match = re.search(r"\b(\d{1,2})\s*gb\s*[\/\+]\s*(\d{2,4})\s*(gb|tb)\b", cleaned)
    if combo_match:
        specs["ram"] = f"{combo_match.group(1)}gb"
        unit = combo_match.group(3)
        specs["storage"] = f"{combo_match.group(2)}{unit}"
    else:
        # Standalone RAM: "8gb ram", "8 gb ram", "ram 8gb"
        ram_match = re.search(r"\b(\d{1,2})\s*(?:gb|gigabyte)\s*ram\b", cleaned)
        if not ram_match:
            ram_match = re.search(r"\bram\s*[:\-]?\s*(\d{1,2})\s*(?:gb|gigabyte)\b", cleaned)
        if ram_match:
            specs["ram"] = f"{ram_match.group(1)}gb"

        # Standalone Storage: "128gb storage", "128gb rom", "256 gb ssd", "1tb"
        storage_match = re.search(r"\b(\d{2,4})\s*(?:gb|gigabyte)\s*(?:rom|storage|ssd|hdd|internal)?\b", cleaned)
        if storage_match and specs["ram"] != f"{storage_match.group(1)}gb":
            specs["storage"] = f"{storage_match.group(1)}gb"
        else:
            tb_match = re.search(r"\b(\d)\s*(?:tb|terabyte)\s*(?:storage|ssd|hdd)?\b", cleaned)
            if tb_match:
                specs["storage"] = f"{tb_match.group(1)}tb"

    # 3. Color Detection
    for c in COLOR_LIST:
        if re.search(rf"\b{re.escape(c)}\b", cleaned):
            specs["color"] = c
            break

    return specs


def tokenize(text: Any) -> Set[str]:
    """Tokenize alphanumeric words, ignoring common noise words."""
    if not text:
        return set()
    tokens = set(re.findall(r"[a-z0-9]+", str(text).lower()))
    noise = {"the", "a", "an", "and", "or", "for", "with", "in", "of", "to", "at", "by", "from"}
    return tokens - noise


def check_spec_conflict(specs_a: Dict[str, Optional[str]], specs_b: Dict[str, Optional[str]]) -> Tuple[bool, str]:
    """
    Strictly checks whether two items have conflicting specifications.
    Returns (has_conflict, reason).
    """
    # 1. Brand conflict
    if specs_a.get("brand") and specs_b.get("brand"):
        if specs_a["brand"] != specs_b["brand"]:
            return True, f"Brand mismatch: {specs_a['brand']} vs {specs_b['brand']}"

    # 2. RAM conflict (e.g. 8GB vs 16GB)
    if specs_a.get("ram") and specs_b.get("ram"):
        if specs_a["ram"] != specs_b["ram"]:
            return True, f"RAM mismatch: {specs_a['ram']} vs {specs_b['ram']}"

    # 3. Storage conflict (e.g. 128GB vs 256GB)
    if specs_a.get("storage") and specs_b.get("storage"):
        if specs_a["storage"] != specs_b["storage"]:
            return True, f"Storage mismatch: {specs_a['storage']} vs {specs_b['storage']}"

    return False, ""


def match_products(
    query_or_product_a: Dict[str, Any],
    product_b: Dict[str, Any]
) -> Tuple[str, float, str]:
    """
    Compare query or source product with target product.
    Returns (match_classification, confidence_score, explanation).
    
    match_classification: "exact" | "possible" | "not_a_match"
    confidence_score: 0.0 to 1.0
    """
    # Build text representations
    text_a = f"{query_or_product_a.get('brand', '')} {query_or_product_a.get('title', '')} {query_or_product_a.get('model', '')} {query_or_product_a.get('variant', '')}".strip()
    text_b = f"{product_b.get('brand', '')} {product_b.get('title', '')} {product_b.get('model', '')} {product_b.get('variant', '')}".strip()

    specs_a = extract_specs(text_a)
    specs_b = extract_specs(text_b)

    # Check for hard conflicts
    has_conflict, conflict_reason = check_spec_conflict(specs_a, specs_b)
    if has_conflict:
        return "not_a_match", 0.0, conflict_reason

    tokens_a = tokenize(text_a)
    tokens_b = tokenize(text_b)

    if not tokens_a or not tokens_b:
        return "not_a_match", 0.0, "Empty product details"

    intersection = tokens_a & tokens_b
    union = tokens_a | tokens_b

    # Jaccard similarity based on tokens
    jaccard = len(intersection) / len(union) if union else 0.0

    # Containment: how much of the query or source is covered
    coverage_a = len(intersection) / len(tokens_a)
    coverage_b = len(intersection) / len(tokens_b)

    # Weighted composite score
    base_score = (coverage_a * 0.6) + (jaccard * 0.4)

    # Spec bonus if specs explicitly match
    spec_matches = 0
    spec_count = 0
    for key in ["brand", "ram", "storage"]:
        val_a = specs_a.get(key)
        val_b = specs_b.get(key)
        if val_a and val_b:
            spec_count += 1
            if val_a == val_b:
                spec_matches += 1

    if spec_count > 0:
        spec_factor = spec_matches / spec_count
        composite_score = (base_score * 0.7) + (spec_factor * 0.3)
    else:
        composite_score = base_score

    score = round(min(composite_score, 1.0), 2)

    # Classification
    if score >= 0.80 and (spec_count == 0 or spec_matches == spec_count):
        return "exact", score, "Exact match with consistent specifications"
    elif score >= 0.45:
        return "possible", score, "Possible match with shared attributes and no conflicts"
    else:
        return "not_a_match", score, "Low similarity or missing critical matches"
