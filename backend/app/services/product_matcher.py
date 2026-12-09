from functools import lru_cache
import re
from typing import Dict, Any, Optional, Tuple, Set, FrozenSet

from .product_classifier import (
    KNOWN_BRANDS,
    classify_product,
    detect_query_intent,
    infer_brand,
)


COMMON_BRANDS = KNOWN_BRANDS

COLOR_LIST = [
    "black", "white", "silver", "blue", "midnight", "starlight", "titanium",
    "ultramarine", "teal", "natural", "desert", "space",
    "gold", "gray", "grey", "green", "red", "purple", "yellow", "orange", "pink",
]

_MODEL_TIER_TOKENS = {
    "pro", "max", "plus", "mini", "ultra", "lite", "fe", "se", "air", "neo",
    "fold", "flip", "gt", "edge",
}

_UNIT_CONTEXT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:gb|tb|mb|mah|mp|hz|w|wh|mm|cm|inch|inches|fps|nits?|x)\b|\b\d+\.\d+\b|\b[345]g\b",
    re.IGNORECASE,
)


def _normalize_color(color: Optional[str]) -> Optional[str]:
    if not color:
        return None
    if color == "gray":
        return "grey"
    return color


@lru_cache(maxsize=4096)
def _extract_specs_cached(text: str) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]]:
    cleaned = " " + text.lower().replace("-", " ").replace("_", " ") + " "
    brand: Optional[str] = infer_brand(text)
    model: Optional[str] = None
    ram: Optional[str] = None
    storage: Optional[str] = None
    color: Optional[str] = None

    # 2. Combined RAM/Storage patterns e.g., "8gb/128gb", "8gb + 128gb", "8/128"
    combo_match = re.search(r"\b(\d{1,2})\s*gb\s*[\/\+]\s*(\d{2,4})\s*(gb|tb)\b", cleaned)
    if combo_match:
        ram = f"{combo_match.group(1)}gb"
        unit = combo_match.group(3)
        storage = f"{combo_match.group(2)}{unit}"
    else:
        # Standalone RAM: "8gb ram", "8 gb ram", "ram 8gb"
        ram_match = re.search(r"\b(\d{1,2})\s*(?:gb|gigabyte)\s*ram\b", cleaned)
        if not ram_match:
            ram_match = re.search(r"\bram\s*[:\-]?\s*(\d{1,2})\s*(?:gb|gigabyte)\b", cleaned)
        if ram_match:
            ram = f"{ram_match.group(1)}gb"

        # Standalone Storage: "128gb storage", "128gb rom", "256 gb ssd", "1tb"
        storage_match = re.search(r"\b(\d{2,4})\s*(?:gb|gigabyte)\s*(?:rom|storage|ssd|hdd|internal)?\b", cleaned)
        if storage_match and ram != f"{storage_match.group(1)}gb":
            storage = f"{storage_match.group(1)}gb"
        else:
            tb_match = re.search(r"\b(\d)\s*(?:tb|terabyte)\s*(?:storage|ssd|hdd)?\b", cleaned)
            if tb_match:
                storage = f"{tb_match.group(1)}tb"

    # 3. Color Detection
    for c in COLOR_LIST:
        if re.search(rf"\b{re.escape(c)}\b", cleaned):
            color = _normalize_color(c)
            break

    return brand, model, ram, storage, color


def extract_specs(text: str) -> Dict[str, Optional[str]]:
    """
    Extract structured specs (RAM, Storage, Brand, Model, Color) from text.
    """
    brand, model, ram, storage, color = _extract_specs_cached(str(text))
    return {
        "brand": brand,
        "model": model,
        "ram": ram,
        "storage": storage,
        "color": color,
    }


@lru_cache(maxsize=4096)
def _tokenize_cached(text_str: str) -> FrozenSet[str]:
    if not text_str:
        return frozenset()
    tokens = set(re.findall(r"[a-z0-9]+", text_str.lower()))
    noise = {"the", "a", "an", "and", "or", "for", "with", "in", "of", "to", "at", "by", "from"}
    return frozenset(tokens - noise)


def tokenize(text: Any) -> Set[str]:
    """Tokenize alphanumeric words, ignoring common noise words."""
    if not text:
        return set()
    return set(_tokenize_cached(str(text)))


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

    # 4. Color conflict (e.g. Black vs Blue)
    if specs_a.get("color") and specs_b.get("color"):
        if _normalize_color(specs_a["color"]) != _normalize_color(specs_b["color"]):
            return True, f"Color mismatch: {specs_a['color']} vs {specs_b['color']}"

    return False, ""


@lru_cache(maxsize=4096)
def extract_model_signature(text: str) -> Tuple[FrozenSet[str], FrozenSet[str]]:
    """
    Extract (tier_qualifiers, generation_tokens) from a product title/model.
    - tier_qualifiers: e.g. {'pro', 'max'}, {'plus'}, {'ultra'}, {'air'}
    - generation_tokens: numeric / alphanumeric model versions like {'16'}, {'s24'}, {'m2'}, {'1000xm4'}
    """
    if not text:
        return frozenset(), frozenset()
    cleaned = _UNIT_CONTEXT_RE.sub(" ", text.lower().replace("-", " ").replace("_", " "))
    # Focus on the lead model segment before marketing pipe specs (e.g. "Lava Bold N4 Lite (...) | 6.56 Display ...")
    lead = cleaned.split("|", 1)[0]
    tokens = re.findall(r"[a-z0-9]+", lead)

    tiers = frozenset(t for t in tokens if t in _MODEL_TIER_TOKENS)
    gens: Set[str] = set()
    for t in tokens:
        if any(ch.isdigit() for ch in t):
            # Keep compact model version codes like "15", "16", "17e", "s24", "m2", "x5", "1000xm4", "g16"
            if len(t) <= 8:
                gens.add(t)
    return tiers, frozenset(gens)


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
    title_a = str(query_or_product_a.get("title", ""))
    title_b = str(product_b.get("title", ""))
    variant_a = str(query_or_product_a.get("variant", ""))
    variant_b = str(product_b.get("variant", ""))

    text_a = f"{query_or_product_a.get('brand', '')} {title_a} {query_or_product_a.get('model', '')} {variant_a}".strip()
    text_b = f"{product_b.get('brand', '')} {title_b} {product_b.get('model', '')} {variant_b}".strip()

    specs_a = extract_specs(text_a)
    specs_b = extract_specs(text_b)

    # Check for hard conflicts (brand, RAM, storage, color)
    has_conflict, conflict_reason = check_spec_conflict(specs_a, specs_b)
    if has_conflict:
        return "not_a_match", 0.0, conflict_reason

    # Product type (primary vs accessory), accessory subtype, and category check
    class_a = classify_product(title_a, variant=variant_a, category_hint=str(query_or_product_a.get("category", "")), price=_get_min_price(query_or_product_a))
    class_b = classify_product(title_b, variant=variant_b, category_hint=str(product_b.get("category", "")), price=_get_min_price(product_b))

    if class_a["is_accessory"] != class_b["is_accessory"]:
        return "not_a_match", 0.0, "Product type mismatch: primary product vs accessory"

    if class_a["is_accessory"] and class_b["is_accessory"]:
        acc_a = class_a.get("accessory_type")
        acc_b = class_b.get("accessory_type")
        if acc_a and acc_b and acc_a != "suspected_accessory" and acc_b != "suspected_accessory" and acc_a != acc_b:
            return "not_a_match", 0.0, f"Accessory type mismatch: {acc_a} vs {acc_b}"

    cat_a = class_a["category"]
    cat_b = class_b["category"]
    if cat_a != "electronics" and cat_b != "electronics" and cat_a != cat_b:
        if not ({cat_a, cat_b} <= {"laptop", "gaming_laptop"}):
            return "not_a_match", 0.0, f"Category mismatch: {cat_a} vs {cat_b}"

    # Storage / RAM specificity guard: do not merge an explicit 256GB item with a generic unspecified listing
    if bool(specs_a.get("storage")) != bool(specs_b.get("storage")):
        return "not_a_match", 0.0, "Storage variant specificity mismatch"

    # Model tier & generation conflict (e.g., iPhone 16 vs iPhone 16 Pro, iPhone 15 vs iPhone 16)
    tiers_a, gens_a = extract_model_signature(f"{title_a} {query_or_product_a.get('model', '')}")
    tiers_b, gens_b = extract_model_signature(f"{title_b} {product_b.get('model', '')}")

    if tiers_a != tiers_b:
        return "not_a_match", 0.0, f"Model tier mismatch: {sorted(tiers_a) or ['base']} vs {sorted(tiers_b) or ['base']}"

    if gens_a and gens_b and not (gens_a & gens_b):
        return "not_a_match", 0.0, f"Model generation mismatch: {sorted(gens_a)} vs {sorted(gens_b)}"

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


_GENERIC_INTENT_WORDS = {
    "phone", "phones", "smartphone", "smartphones", "mobile", "mobiles",
    "laptop", "laptops", "notebook", "notebooks", "gaming", "earbuds",
    "headphones", "earphones", "tablet", "tablets", "smartwatch", "watch",
    "cover", "case", "charger", "cable", "adapter", "screen", "protector", "glass",
}


def _extract_iphone_generation(text: str) -> Optional[str]:
    m = re.search(r"\biphone\s*(\d{1,2}[a-z]?)\b", text.lower())
    return m.group(1) if m else None


def _get_min_price(product: Dict[str, Any]) -> Optional[float]:
    prices = [
        float(o["price"])
        for o in product.get("offers", [])
        if isinstance(o.get("price"), (int, float)) and o["price"] > 0
    ]
    return min(prices) if prices else None


def score_search_relevance(
    query_text: str,
    product: Dict[str, Any],
    query_intent: Optional[Dict[str, Any]] = None,
) -> Tuple[str, float, str]:
    """
    Relevance-aware search scoring that checks:
    - Spec conflicts (brand, RAM, storage)
    - Primary product vs. accessory intent separation
    - Category intent alignment (e.g. 'Gaming Laptop' matches RTX/ROG/Victus laptops)
    - Exact brand, model generation, and query phrase prioritization
    """
    intent = query_intent or detect_query_intent(query_text)
    clean_q = intent["query"]
    query_lower = clean_q.lower()

    prod_title = str(product.get("title", ""))
    prod_variant = str(product.get("variant", ""))
    prod_brand = str(product.get("brand", ""))
    prod_model = str(product.get("model", ""))
    prod_text = f"{prod_brand} {prod_title} {prod_model} {prod_variant}".strip()

    query_specs = extract_specs(clean_q)
    prod_specs = extract_specs(prod_text)
    if not query_specs.get("brand") and intent.get("brand"):
        query_specs["brand"] = intent["brand"]
    if not prod_specs.get("brand"):
        inferred = infer_brand(prod_text)
        if inferred:
            prod_specs["brand"] = inferred

    has_conflict, conflict_reason = check_spec_conflict(query_specs, prod_specs)
    if has_conflict:
        # For accessory queries like "iPhone 16 cover", the inferred target brand ("apple")
        # should not conflict with third-party accessory makers ("spigen", "ringke", etc.).
        if not (intent["intent_type"] == "accessory" and conflict_reason.startswith("Brand mismatch:")):
            return "not_a_match", 0.0, conflict_reason

    min_price = _get_min_price(product)
    prod_class = classify_product(
        prod_title,
        variant=prod_variant,
        category_hint=str(product.get("category", "")),
        price=min_price,
    )

    # Strict primary vs. accessory separation based on search intent
    if intent["intent_type"] == "primary" and prod_class["is_accessory"]:
        return "not_a_match", 0.0, "Accessory excluded for primary device search"

    if intent["intent_type"] == "accessory":
        if not prod_class["is_accessory"]:
            return "not_a_match", 0.0, "Primary device excluded for accessory search"
        # If query asks for a specific accessory type (e.g. cover vs charger), prefer same type
        q_acc = intent.get("accessory_type")
        p_acc = prod_class.get("accessory_type")
        if q_acc and p_acc and p_acc != "suspected_accessory" and q_acc != p_acc:
            return "not_a_match", 0.0, f"Accessory type mismatch: {q_acc} vs {p_acc}"

    # Prevent cross-generation iPhone mismatches (e.g. searching "iPhone 15" -> "iPhone 17e")
    q_iphone_gen = _extract_iphone_generation(clean_q)
    p_iphone_gen = _extract_iphone_generation(prod_text)
    if q_iphone_gen and p_iphone_gen and q_iphone_gen != p_iphone_gen:
        return "not_a_match", 0.0, f"Model generation mismatch: iPhone {q_iphone_gen} vs iPhone {p_iphone_gen}"

    # Base token matching
    query_tokens = tokenize(clean_q)
    prod_tokens = tokenize(prod_text)
    if not query_tokens or not prod_tokens:
        return "not_a_match", 0.0, "Empty search or product text"

    non_generic_q_tokens = {t for t in query_tokens if t not in _GENERIC_INTENT_WORDS}
    matched_non_generic = non_generic_q_tokens & prod_tokens
    intersection = query_tokens & prod_tokens

    # Category match handling (allows broad searches like "phone" or "Gaming Laptop" across brands)
    target_cat = intent.get("target_category", "electronics")
    prod_cat = prod_class.get("category", "electronics")
    category_matched = (
        (target_cat == prod_cat and target_cat != "electronics")
        or (target_cat == "laptop" and prod_cat == "gaming_laptop")
    )

    token_coverage = len(intersection) / len(query_tokens)
    if non_generic_q_tokens:
        specific_coverage = len(matched_non_generic) / len(non_generic_q_tokens)
    elif category_matched or len(intersection) == len(query_tokens):
        specific_coverage = 1.0
    else:
        return "not_a_match", 0.0, "Category mismatch for generic product search"

    # If user typed specific model/brand keywords (not just "gaming laptop" or "phone"), require meaningful match
    if non_generic_q_tokens and specific_coverage == 0.0 and not category_matched:
        return "not_a_match", 0.0, "No specific keyword or category match"

    if target_cat == "gaming_laptop" and prod_cat != "gaming_laptop":
        # Non-gaming laptops should rank poorly or be excluded when user searches "Gaming Laptop"
        if prod_cat != "laptop" or "gaming" not in prod_text.lower():
            return "not_a_match", 0.0, "Not a gaming laptop"

    score = (specific_coverage * 0.55) + (token_coverage * 0.20)

    # Brand boost
    if query_specs.get("brand") and prod_specs.get("brand") == query_specs["brand"]:
        score += 0.15

    # Exact phrase boost
    norm_q_phrase = " ".join(query_lower.split())
    norm_title = " ".join(prod_title.lower().split())
    if norm_q_phrase in norm_title:
        score += 0.20

    # Category intent alignment boost
    if category_matched:
        score += 0.22 if not non_generic_q_tokens else 0.10

    # If user searched a broad category like "phone" or "gaming laptop", keep threshold attainable
    min_threshold = 0.20 if not non_generic_q_tokens and category_matched else 0.42
    final_score = round(min(score, 1.0), 2)

    if final_score < min_threshold:
        return "not_a_match", final_score, "Low relevance score"

    if final_score >= 0.80 and specific_coverage >= 0.85:
        return "exact", final_score, "Exact brand/model relevance match"
    return "possible", final_score, "Relevant match aligned with query intent"
