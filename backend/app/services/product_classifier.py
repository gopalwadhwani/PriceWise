from functools import lru_cache
import re
from typing import Dict, Any, Optional, Tuple, Set


# Recognised product brands (canonical lowercase)
KNOWN_BRANDS = [
    "apple", "samsung", "google", "oneplus", "xiaomi", "redmi", "realme",
    "motorola", "oppo", "vivo", "nothing", "iqoo", "poco", "infinix", "tecno", "lava", "nokia", "honor",
    "asus", "dell", "hp", "lenovo", "acer", "msi", "lg", "microsoft", "razer", "gigabyte",
    "sony", "bose", "boat", "noise", "boult", "zebronics", "jbl", "sennheiser", "marshall", "beats",
    "anker", "belkin", "spigen", "ringke", "sandisk", "crucial", "wd", "seagate",
    "canon", "nikon", "gopro", "garmin", "fitbit",
    "nova", "aero", "zenith",
]

# Model prefixes / sub-brands that strongly imply a canonical brand
BRAND_ALIASES: Dict[str, str] = {
    "iphone": "apple",
    "ipad": "apple",
    "macbook": "apple",
    "airpods": "apple",
    "imac": "apple",
    "galaxy": "samsung",
    "pixel": "google",
    "moto": "motorola",
    "rog": "asus",
    "tuf": "asus",
    "vivobook": "asus",
    "zenbook": "asus",
    "legion": "lenovo",
    "loq": "lenovo",
    "thinkpad": "lenovo",
    "ideapad": "lenovo",
    "victus": "hp",
    "omen": "hp",
    "pavilion": "hp",
    "envy": "hp",
    "nitro": "acer",
    "predator": "acer",
    "aspire": "acer",
    "inspiron": "dell",
    "xps": "dell",
    "alienware": "dell",
    "katana": "msi",
    "mi": "xiaomi",
    "cmf": "nothing",
}

ACCESSORY_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "case_cover": (
        "back cover", "flip cover", "phone cover", "mobile cover", "silicone case",
        "clear case", "transparent case", "magsafe case", "leather case", "armor case",
        "bumper case", "hard case", "soft case", "protective case", "protective cover",
        "cover", "case", "bumper", "pouch", "sleeve", "skin", "decal",
    ),
    "screen_guard": (
        "tempered glass", "screen protector", "screen guard", "privacy glass",
        "camera lens protector", "lens protector", "lens guard", "hydrogel",
    ),
    "replacement_part": (
        "oled screen", "lcd screen", "touch digitizer", "digitizer", "display combo",
        "replacement screen", "screen replacement", "replacement battery", "back glass",
        "sim tray", "flex cable", "charging port",
    ),
    "charger_cable": (
        "charger", "charging adapter", "power adapter", "wall adapter", "adapter",
        "usb cable", "type c cable", "type-c cable", "lightning cable", "data cable",
        "charging cable", "cable", "power bank", "magsafe charger", "dock", "usb hub",
    ),
    "bag_stand_misc": (
        "cooling pad", "laptop stand", "phone stand", "car mount", "tripod", "gimbal",
        "laptop bag", "backpack", "keyboard cover", "mouse pad", "watch strap",
        "strap", "ear tips", "earpads", "stylus", "holder", "mount",
    ),
}

# Patterns indicating bundled extras in a primary device listing (e.g. "Charger & Phone-Cover in Box")
_IN_BOX_NOISE_RE = re.compile(
    r"(?:\bwith\s+free\s+[^|,]+|\bfree\s+(?:cover|case|charger|screen\s+guard)\b|\b(?:charger|cover|case|adapter|earphones?)\s*(?:&|and)?\s*(?:phone[-\s]?cover|cover|case|charger|adapter)?\s*in\s+(?:the\s+)?box\b|\bprotect\+\s+with\s+applecare|\bwith\s+applecare)",
    re.IGNORECASE,
)

_COMPATIBILITY_PHRASE_RE = re.compile(
    r"\b(?:compatible\s+with|designed\s+for|made\s+for|fits?\s+for|suitable\s+for|for\s+(?:apple|iphone|samsung|galaxy|oneplus|macbook|ipad|redmi|xiaomi|realme|vivo|oppo|pixel|nothing))\b",
    re.IGNORECASE,
)

# Hardware signals strongly associated with primary computing/mobile devices
_PRIMARY_PHONE_SIGNALS_RE = re.compile(
    r"\b(?:smartphone|5g\s+mobile|4g\s+mobile|mah\s+battery|mp\s+(?:rear\s+|fusion\s+)?camera|super\s+retina|amoled|snapdragon|dimensity|bionic|a1[5-9]\s+chip|tensor\s+g\d|\d{1,2}\s*gb\s*ram)\b",
    re.IGNORECASE,
)

_GAMING_LAPTOP_SIGNALS_RE = re.compile(
    r"\b(?:gaming\s+laptop|rtx\s*\d{4}|gtx\s*\d{3,4}|radeon\s*rx|rog\s+strix|rog\s+zephyrus|tuf\s+gaming|tuf\s+f\d+|tuf\s+a\d+|legion\s+\d|lenovo\s+loq|victus|omen|predator|nitro\s+\d|alienware|msi\s+katana|msi\s+cyborg|144\s*hz|165\s*hz|240\s*hz)\b",
    re.IGNORECASE,
)

_LAPTOP_SIGNALS_RE = re.compile(
    r"\b(?:laptop|macbook|notebook|ultrabook|chromebook|thinkpad|ideapad|inspiron|vivobook|zenbook|pavilion|latitude|xps\s*\d+|yoga\s+slim|core\s+i[3579]|core\s+ultra|ryzen\s+[3579]|m[1-4]\s+chip|m[1-4]\s+pro)\b",
    re.IGNORECASE,
)

_AUDIO_SIGNALS_RE = re.compile(
    r"\b(?:earbuds|airpods|headphones?|earphones?|neckband|tws|soundbar|bluetooth\s+speaker|wh-1000|wf-1000|anc\s+buds|buds\s+pro)\b",
    re.IGNORECASE,
)

_TABLET_SIGNALS_RE = re.compile(
    r"\b(?:ipad|tablet|galaxy\s+tab|redmi\s+pad|oneplus\s+pad|xiaomi\s+pad)\b",
    re.IGNORECASE,
)

_WATCH_SIGNALS_RE = re.compile(
    r"\b(?:smartwatch|smart\s+watch|apple\s+watch|galaxy\s+watch|watch\s+series|watch\s+ultra|fitness\s+band)\b",
    re.IGNORECASE,
)

_PHONE_LINE_RE = re.compile(
    r"\b(?:iphone|smartphone|galaxy\s+[smazf]\d|oneplus\s+\d|oneplus\s+nord|pixel\s+\d|redmi\s+note|poco\s+[xfcm]\d|iqoo\s+\w+|nothing\s+phone|realme\s+\d|vivo\s+[vxty]\d|oppo\s+reno)\b",
    re.IGNORECASE,
)


@lru_cache(maxsize=4096)
def infer_brand(text: str) -> Optional[str]:
    cleaned = " " + re.sub(r"[-_/]+", " ", text.lower()) + " "
    for b in KNOWN_BRANDS:
        if re.search(rf"\b{re.escape(b)}\b", cleaned):
            return b
    for alias, canonical in BRAND_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", cleaned):
            return canonical
    return None


@lru_cache(maxsize=4096)
def _detect_accessory_type_cached(text: str) -> Optional[str]:
    stripped = _IN_BOX_NOISE_RE.sub(" ", text.lower())
    # Ignore phrases like "256GB Starting Storage" or "16-inch"
    for acc_type, phrases in ACCESSORY_KEYWORDS.items():
        for phrase in sorted(phrases, key=len, reverse=True):
            pattern = rf"\b{re.escape(phrase)}s?\b"
            if re.search(pattern, stripped):
                # Distinguish "PC Gaming Case" or "Charging Case included" vs pure accessory:
                if phrase == "case" and re.search(r"\bwith\s+charging\s+case\b", stripped):
                    continue
                return acc_type

    if _COMPATIBILITY_PHRASE_RE.search(stripped) and not _PRIMARY_PHONE_SIGNALS_RE.search(stripped):
        return "general_accessory"

    return None


def detect_accessory_type(text: str) -> Optional[str]:
    if not text:
        return None
    return _detect_accessory_type_cached(str(text))


@lru_cache(maxsize=4096)
def _classify_product_cached(title: str, variant: str = "", category_hint: str = "") -> Tuple[str, bool, Optional[str], Optional[str]]:
    """
    Returns (category, is_accessory, accessory_type, inferred_brand).
    category: smartphone | gaming_laptop | laptop | audio | tablet | smartwatch | accessory | electronics
    """
    combined = f"{title} {variant} {category_hint}".strip()
    lower = combined.lower()
    brand = infer_brand(combined)

    acc_type = _detect_accessory_type_cached(combined)
    # Check primary hardware evidence so bundled boxes like "Phone ... | Charger & Phone-Cover in Box"
    # are never misclassified as accessories unless explicitly led by an accessory keyword.
    has_primary_hw = bool(
        _PRIMARY_PHONE_SIGNALS_RE.search(lower)
        or _GAMING_LAPTOP_SIGNALS_RE.search(lower)
        or _LAPTOP_SIGNALS_RE.search(lower)
    )

    if acc_type:
        # Replacement parts or "Compatible with..." are ALWAYS accessories even if "OLED" or "iPhone" is present
        if acc_type == "replacement_part" or _COMPATIBILITY_PHRASE_RE.search(_IN_BOX_NOISE_RE.sub(" ", lower)):
            return "accessory", True, acc_type, brand
        # If it is an accessory keyword and doesn't carry primary device hardware specs
        if not has_primary_hw:
            return "accessory", True, acc_type, brand
        # Even if CPU/laptop keyword appears, e.g., "Laptop Bag for 15.6 inch MacBook/HP", title focuses on bag/cover/stand
        if acc_type in ("case_cover", "screen_guard", "bag_stand_misc", "charger_cable"):
            # Primary laptop/phone won't start with "Leather sleeve" / "Tempered glass" / "Cooling pad"
            lead_words = " ".join(lower.split()[:10])
            for phrase in ACCESSORY_KEYWORDS[acc_type]:
                if re.search(rf"\b{re.escape(phrase)}s?\b", lead_words):
                    return "accessory", True, acc_type, brand

    if _GAMING_LAPTOP_SIGNALS_RE.search(lower):
        return "gaming_laptop", False, None, brand
    if _LAPTOP_SIGNALS_RE.search(lower):
        return "laptop", False, None, brand
    if _TABLET_SIGNALS_RE.search(lower):
        return "tablet", False, None, brand
    if _WATCH_SIGNALS_RE.search(lower):
        return "smartwatch", False, None, brand
    if _AUDIO_SIGNALS_RE.search(lower):
        return "audio", False, None, brand
    if _PHONE_LINE_RE.search(lower) or _PRIMARY_PHONE_SIGNALS_RE.search(lower):
        return "smartphone", False, None, brand

    return "electronics", False, None, brand


def classify_product(
    title: str,
    variant: str = "",
    category_hint: str = "",
    price: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Classify a product into a category and determine whether it is an accessory.
    """
    category, is_accessory, acc_type, brand = _classify_product_cached(
        str(title or ""),
        str(variant or ""),
        str(category_hint or ""),
    )

    # Low-price anomaly guard: e.g. a listing literally titled "iPhone 15" priced at ₹699
    # is almost certainly a mislabelled cover/skin/sticker, never a primary smartphone.
    price_suspect_accessory = False
    if not is_accessory and price is not None and price > 0:
        if category in ("smartphone", "laptop", "gaming_laptop", "tablet") and price < 2500:
            price_suspect_accessory = True

    return {
        "category": "accessory" if price_suspect_accessory else category,
        "is_accessory": is_accessory or price_suspect_accessory,
        "accessory_type": acc_type or ("suspected_accessory" if price_suspect_accessory else None),
        "brand": brand,
    }


def detect_query_intent(query: str) -> Dict[str, Any]:
    """
    Analyze user search query intent:
    - intent_type: "accessory" | "primary"
    - target_category: smartphone | gaming_laptop | laptop | audio | tablet | smartwatch | accessory | electronics
    - accessory_type: optional specific accessory category requested
    - brand: canonical brand if implied
    - model_tokens: key non-noise tokens identifying model/numbers
    """
    clean_q = " ".join(str(query or "").strip().split())
    lower = clean_q.lower()
    brand = infer_brand(clean_q)
    acc_type = detect_accessory_type(clean_q)

    if acc_type:
        intent_type = "accessory"
        target_category = "accessory"
    else:
        intent_type = "primary"
        if _GAMING_LAPTOP_SIGNALS_RE.search(lower):
            target_category = "gaming_laptop"
        elif _LAPTOP_SIGNALS_RE.search(lower):
            target_category = "laptop"
        elif _TABLET_SIGNALS_RE.search(lower):
            target_category = "tablet"
        elif _WATCH_SIGNALS_RE.search(lower):
            target_category = "smartwatch"
        elif _AUDIO_SIGNALS_RE.search(lower):
            target_category = "audio"
        elif _PHONE_LINE_RE.search(lower) or re.search(r"\b(phone|smartphone|mobile)\b", lower):
            target_category = "smartphone"
        else:
            target_category = "electronics"

    raw_tokens = re.findall(r"[a-z0-9]+", lower)
    stop_words = {
        "the", "a", "an", "and", "or", "for", "with", "in", "of", "to", "buy", "best", "price", "online",
    }
    meaningful_tokens: Set[str] = {t for t in raw_tokens if t not in stop_words}

    return {
        "query": clean_q,
        "intent_type": intent_type,
        "target_category": target_category,
        "accessory_type": acc_type,
        "brand": brand,
        "tokens": meaningful_tokens,
    }


_CATEGORY_DISPLAY_NAMES: Dict[str, str] = {
    "smartphone": "Smartphone",
    "gaming_laptop": "Gaming laptop",
    "laptop": "Laptop",
    "audio": "Audio device",
    "tablet": "Tablet",
    "smartwatch": "Smartwatch",
    "accessory": "Accessory",
    "electronics": "Electronic product",
}

_ACCESSORY_DISPLAY_NAMES: Dict[str, str] = {
    "case_cover": "Protective case / back cover",
    "screen_guard": "Screen protector / tempered glass",
    "replacement_part": "Replacement display or hardware part",
    "charger_cable": "Charging adapter / cable accessory",
    "bag_stand_misc": "Device accessory",
    "general_accessory": "Compatible accessory",
    "suspected_accessory": "Product listing (verify exact item type on store)",
}

_PRIMARY_PHONE_DESC_MARKERS_RE = re.compile(
    r"\b(?:super\s+retina|a1[5-9]\s+(?:bionic|pro)|snapdragon\s+\d|dimensity\s+\d|\d{4}\s*mah\s+battery|48\s*mp\s+(?:main|fusion)\s+camera|ios\s+1\d|android\s+1\d)\b",
    re.IGNORECASE,
)


def _clean_raw_description(raw_text: Any) -> Optional[str]:
    if not raw_text:
        return None
    if isinstance(raw_text, list):
        raw_text = " ".join(str(x).strip() for x in raw_text if x)
    text = re.sub(r"<[^>]+>", " ", str(raw_text))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < 12:
        return None
    if len(text) > 260:
        text = text[:257].rsplit(" ", 1)[0].rstrip(" ,.;:") + "..."
    return text


def is_description_consistent(
    description: str,
    classification: Dict[str, Any],
) -> bool:
    """
    Verify that a candidate marketplace description matches the classified
    product type (e.g., reject smartphone descriptions attached to an iPhone cover).
    """
    if not description:
        return False

    lower = description.lower()
    if classification.get("is_accessory"):
        acc_present = detect_accessory_type(lower) is not None
        if _PRIMARY_PHONE_DESC_MARKERS_RE.search(lower) and not acc_present:
            return False
    return True


def build_verified_description(
    title: str,
    raw_description: Any = None,
    variant: str = "",
    brand: str = "",
    specs: Optional[Dict[str, Optional[str]]] = None,
    price: Optional[float] = None,
    category_hint: str = "",
) -> str:
    """
    Return a verified description consistent with the product's title, category,
    and verified specs. Never invents specifications and never applies primary
    device descriptions to accessories.
    """
    classification = classify_product(
        title=title,
        variant=variant,
        category_hint=category_hint,
        price=price,
    )

    cleaned_raw = _clean_raw_description(raw_description)
    if cleaned_raw and is_description_consistent(cleaned_raw, classification):
        return cleaned_raw

    category = classification["category"]
    is_acc = classification["is_accessory"]
    acc_type = classification.get("accessory_type")

    clean_brand = (brand or classification.get("brand") or "").strip()
    if clean_brand.lower() in ("amazon", "flipkart", "product", "marketplace", "general", ""):
        clean_brand = ""
    else:
        clean_brand = clean_brand.capitalize()

    if is_acc:
        acc_label = _ACCESSORY_DISPLAY_NAMES.get(acc_type or "", "Accessory")
        prefix = f"{clean_brand} {acc_label.lower()}" if clean_brand else acc_label
        if acc_type == "suspected_accessory":
            return f"{prefix}. Check the store listing carefully to confirm whether this is an accessory or standalone item."
        return f"{prefix}. Check exact device compatibility details on the store page before purchasing."

    # Primary product: build strictly from verified category + brand + verified variant/specs
    cat_label = _CATEGORY_DISPLAY_NAMES.get(category, "Product")
    verified_parts = []
    if specs:
        if specs.get("ram"):
            verified_parts.append(f"{specs['ram'].upper()} RAM")
        if specs.get("storage"):
            verified_parts.append(f"{specs['storage'].upper()} storage")
        if specs.get("color"):
            verified_parts.append(specs["color"].capitalize())

    if not verified_parts and variant and variant.lower() != "standard":
        verified_parts.append(variant)

    spec_clause = f" ({', '.join(verified_parts)})" if verified_parts else ""

    if category == "electronics" and not clean_brand and not spec_clause:
        return "Product listing aggregated from verified marketplace offers. Review full specifications on the store page."

    subject = f"{clean_brand} {cat_label.lower()}" if clean_brand else cat_label
    return f"{subject}{spec_clause} compared across verified marketplace offers."

