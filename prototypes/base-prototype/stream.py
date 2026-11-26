#!/usr/bin/env python3
"""
Streaming attachment v2 - Round 2.
Implements fuzzy matching (Token Jaccard + Jaro-Winkler), strong-key priority scoring,
three-band routing (direct/probation/new_candidate), Top1-Top2 boundary rule,
five error type classification, and poison bridge evaluation.
"""

import json
import random
import re
import math
from typing import List, Dict, Any, Tuple, Set, Optional
from dataclasses import dataclass, asdict
from collections import defaultdict
import argparse


# ===== FUZZY MATCHING (stdlib only) =====

def tokenize(text: str) -> Set[str]:
    """Tokenize by non-alphanumeric characters."""
    if not text:
        return set()
    tokens = re.split(r'[\W_]+', text.upper())
    return {t for t in tokens if t}


def jaccard_similarity(set1: Set[str], set2: Set[str]) -> float:
    """Token Jaccard similarity."""
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


def jaro_winkler(s1: str, s2: str, prefix_weight: float = 0.1, max_prefix: int = 4) -> float:
    """Jaro-Winkler similarity (stdlib implementation)."""
    if s1 == s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    
    len1, len2 = len(s1), len(s2)
    match_distance = max(len1, len2) // 2 - 1
    if match_distance < 0:
        match_distance = 0
    
    s1_matches = [False] * len1
    s2_matches = [False] * len2
    
    matches = 0
    transpositions = 0
    
    for i in range(len1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len2)
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = True
            s2_matches[j] = True
            matches += 1
            break
    
    if matches == 0:
        return 0.0
    
    k = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1
    
    jaro = (matches / len1 + matches / len2 + (matches - transpositions / 2) / matches) / 3
    
    # Winkler prefix bonus
    prefix = 0
    for i in range(min(max_prefix, len1, len2)):
        if s1[i] == s2[i]:
            prefix += 1
        else:
            break
    
    return jaro + prefix * prefix_weight * (1 - jaro)


def fuzzy_name_sim(name1: str, name2: str) -> float:
    """Combined name similarity: 0.6 * Jaccard + 0.4 * Jaro-Winkler."""
    if not name1 or not name2:
        return 0.0
    tokens1 = tokenize(name1)
    tokens2 = tokenize(name2)
    jaccard = jaccard_similarity(tokens1, tokens2)
    jaro = jaro_winkler(name1.upper(), name2.upper())
    return 0.6 * jaccard + 0.4 * jaro


def fuzzy_addr_sim(addr1: str, addr2: str) -> float:
    """Combined address similarity: 0.6 * Jaccard + 0.4 * Jaro-Winkler."""
    if not addr1 or not addr2:
        return 0.0
    tokens1 = tokenize(addr1)
    tokens2 = tokenize(addr2)
    jaccard = jaccard_similarity(tokens1, tokens2)
    jaro = jaro_winkler(addr1.upper(), addr2.upper())
    return 0.6 * jaccard + 0.4 * jaro


# ===== NORMALIZATION (reuse from components) =====

PUNCTUATION_RE = re.compile(r'[^\w\s]')
WHITESPACE_RE = re.compile(r'\s+')

LEGAL_FORMS_BY_COUNTRY = {
    "indonesia": ["PT", "CV", "UD", "KOPERASI", "YAYASAN", "PERUM", "PERJAN"],
    "germany": ["GMBH", "AG", "KG", "OHG", "GBR", "PARTG", "UG", "EV"],
    "brazil": ["LTDA", "SA", "EIRELI", "MEI", "SCP"],
    "japan": ["株式会社", "有限会社", "合同会社", "合名会社", "合資会社"],
    "china": ["有限公司", "股份有限公司", "集团有限公司"],
    "france": ["SARL", "SA", "SAS", "SCI", "EURL"],
    "uk": ["LTD", "PLC", "LLP", "LLLP"],
    "us": ["INC", "LLC", "CORP", "LTD", "LP", "LLP", "PC", "PLLC"],
}
ALL_LEGAL_FORMS = set()
for forms in LEGAL_FORMS_BY_COUNTRY.values():
    ALL_LEGAL_FORMS.update(forms)

ADDR_ABBREV_EXPANSIONS = {
    "ST": "STREET", "ST.": "STREET", "STR": "STREET", "STR.": "STREET", "JL": "JALAN", "JL.": "JALAN", "JALAN": "JALAN",
    "AVE": "AVENUE", "AVE.": "AVENUE", "AV": "AVENUE", "AV.": "AVENUE",
    "RD": "ROAD", "RD.": "ROAD",
    "BLVD": "BOULEVARD", "BLVD.": "BOULEVARD", "BL": "BOULEVARD", "BL.": "BOULEVARD",
    "DR": "DRIVE", "DR.": "DRIVE",
    "LN": "LANE", "LN.": "LANE",
}

SENTINEL_NAME_ADDR = {"", "UNKNOWN", "N/A", "NULL", "NA", "NONE"}


def normalize_case_punct(text: str) -> str:
    text = text.upper()
    text = PUNCTUATION_RE.sub(' ', text)
    text = WHITESPACE_RE.sub(' ', text).strip()
    return text


def strip_legal_forms(name: str) -> Tuple[str, Optional[str]]:
    words = name.split()
    if not words:
        return name, None
    if words[0] in ALL_LEGAL_FORMS:
        return ' '.join(words[1:]), words[0]
    if words[-1] in ALL_LEGAL_FORMS:
        return ' '.join(words[:-1]), words[-1]
    if words[-1].rstrip('.') in ALL_LEGAL_FORMS:
        return ' '.join(words[:-1]), words[-1].rstrip('.')
    return name, None


def expand_address_abbreviations(addr: str) -> str:
    words = addr.split()
    expanded = [ADDR_ABBREV_EXPANSIONS.get(w, w) for w in words]
    return ' '.join(expanded)


def normalize_name(raw_name: str) -> Tuple[str, Optional[str]]:
    normalized = normalize_case_punct(raw_name)
    core, legal_form = strip_legal_forms(normalized)
    if core in SENTINEL_NAME_ADDR:
        core = ""
    return core, legal_form


def normalize_address(raw_addr: str) -> str:
    normalized = normalize_case_punct(raw_addr)
    expanded = expand_address_abbreviations(normalized)
    if expanded in SENTINEL_NAME_ADDR:
        expanded = ""
    return expanded


def normalize_phone(raw_phone: str) -> str:
    cleaned = re.sub(r'[^\d+]', '', raw_phone)
    if cleaned.startswith('+'):
        digits = cleaned[1:]
        if len(digits) >= 10:
            cc = digits[:2] if digits[:2] in ['62', '49', '55', '81', '86', '33', '44'] else digits[:1]
            if cc == '1':
                cc = '1'
                area = digits[1:4]
                num = digits[4:11]
            else:
                area = digits[len(cc):len(cc)+3]
                num = digits[len(cc)+3:len(cc)+10]
            return f"+{cc}-{area}-{num}"
    phone_digits = re.sub(r'[^\d]', '', cleaned)
    if phone_digits and set(phone_digits) == {'0'}:
        return ""
    return cleaned


def normalize_account(raw_account: str) -> str:
    cleaned = re.sub(r'[^\w]', '', raw_account).upper()
    if cleaned in {"", "UNKNOWN"} or (cleaned.isdigit() and set(cleaned) == {'0'}):
        return ""
    return cleaned


# ===== ENTITY INDEX & SCORING =====

@dataclass
class StreamRecord:
    record_id: str
    raw_name: str
    raw_address: str
    raw_phone: str
    raw_account: str
    amount: float
    document_id: str
    true_entity_id: str
    is_new_entity: bool
    is_poison_bridge: bool = False
    poison_bridge_info: Optional[Dict] = None


@dataclass
class AttachmentResult:
    record_id: str
    predicted_entity_id: str
    band: str  # "direct", "probation", "new_candidate"
    score: float
    top1_score: float
    top2_score: float
    boundary_triggered: bool
    conflict_detected: bool
    true_entity_id: str
    is_new_entity: bool
    is_poison_bridge: bool
    error_type: str  # one of 5 types


def normalize_stream_record(rec: StreamRecord) -> Dict[str, Any]:
    """Normalize a stream record."""
    name_key, legal_form = normalize_name(rec.raw_name)
    addr_key = normalize_address(rec.raw_address)
    phone_key = normalize_phone(rec.raw_phone)
    account_key = normalize_account(rec.raw_account)
    
    return {
        'record_id': rec.record_id,
        'name_key': name_key,
        'legal_form': legal_form,
        'addr_key': addr_key,
        'phone_key': phone_key,
        'account_key': account_key,
        'amount': rec.amount,
        'document_id': rec.document_id
    }


def build_entity_index(base_store: Dict[str, Any]) -> Tuple[
    Dict[str, List[str]],  # name_key -> entity_ids
    Dict[str, List[str]],  # addr_key -> entity_ids
    Dict[str, List[str]],  # phone_key -> entity_ids
    Dict[str, List[str]]   # account_key -> entity_ids
]:
    """Build inverted indices from base store for fast candidate retrieval."""
    name_index = defaultdict(list)
    addr_index = defaultdict(list)
    phone_index = defaultdict(list)
    account_index = defaultdict(list)
    
    for ent_id, feat in base_store.items():
        for k in feat['name_keys']:
            name_index[k].append(ent_id)
        for k in feat['addr_keys']:
            addr_index[k].append(ent_id)
        for k in feat['phone_keys']:
            phone_index[k].append(ent_id)
        for k in feat['account_keys']:
            account_index[k].append(ent_id)
    
    return dict(name_index), dict(addr_index), dict(phone_index), dict(account_index)


def score_candidate(
    norm_rec: Dict[str, Any],
    entity_feat: Dict[str, Any]
) -> Tuple[float, Dict[str, Any]]:
    """Score a candidate entity for a new record.
    
    Score = 100 * account_match + 50 * phone_match + 30 * name_sim + 20 * addr_sim + 10 * min(name_sim, addr_sim) if both
    Returns (score, details_dict) with match info for conflict detection.
    """
    score = 0.0
    details = {
        'account_match': False,
        'phone_match': False,
        'name_sim': 0.0,
        'addr_sim': 0.0,
    }
    
    # Exact strong key matches
    if norm_rec['account_key'] and norm_rec['account_key'] in entity_feat['account_keys']:
        score += 100.0
        details['account_match'] = True
    
    if norm_rec['phone_key'] and norm_rec['phone_key'] in entity_feat['phone_keys']:
        score += 50.0
        details['phone_match'] = True
    
    # Fuzzy name/addr matches
    name_sim = 0.0
    addr_sim = 0.0
    
    if norm_rec['name_key']:
        for ent_name in entity_feat['name_keys']:
            sim = fuzzy_name_sim(norm_rec['name_key'], ent_name)
            name_sim = max(name_sim, sim)
    
    if norm_rec['addr_key']:
        for ent_addr in entity_feat['addr_keys']:
            sim = fuzzy_addr_sim(norm_rec['addr_key'], ent_addr)
            addr_sim = max(addr_sim, sim)
    
    details['name_sim'] = name_sim
    details['addr_sim'] = addr_sim
    
    if name_sim >= 0.85:
        score += 30.0 * name_sim
    
    if addr_sim >= 0.80:
        score += 20.0 * addr_sim
    
    if name_sim >= 0.85 and addr_sim >= 0.80:
        score += 10.0 * min(name_sim, addr_sim)
    
    return score, details


def find_candidates_and_score(
    norm_rec: Dict[str, Any],
    base_store: Dict[str, Any],
    name_index: Dict[str, List[str]],
    addr_index: Dict[str, List[str]],
    phone_index: Dict[str, List[str]],
    account_index: Dict[str, List[str]]
) -> List[Tuple[str, float, Dict[str, Any]]]:
    """Find candidate entities and score them."""
    candidates = set()
    
    if norm_rec['account_key'] in account_index:
        candidates.update(account_index[norm_rec['account_key']])
    if norm_rec['phone_key'] in phone_index:
        candidates.update(phone_index[norm_rec['phone_key']])
    if norm_rec['name_key'] in name_index:
        candidates.update(name_index[norm_rec['name_key']])
    if norm_rec['addr_key'] in addr_index:
        candidates.update(addr_index[norm_rec['addr_key']])
    
    # Also check fuzzy name/addr matches against all entities (expensive but needed for fuzzy)
    # For efficiency, only do fuzzy if we have some candidate from exact matches
    # OR if no exact matches, scan all entities for fuzzy matches
    if not candidates:
        candidates = set(base_store.keys())
    
    scored = []
    for ent_id in candidates:
        entity_feat = base_store[ent_id]
        score, details = score_candidate(norm_rec, entity_feat)
        if score > 0:
            scored.append((ent_id, score, details))
    
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def detect_strong_key_conflict(
    norm_rec: Dict[str, Any],
    base_store: Dict[str, Any],
    account_index: Dict[str, List[str]],
    phone_index: Dict[str, List[str]]
) -> bool:
    """Detect if record's account_key and phone_key match DIFFERENT entities.
    This is the poison bridge signal."""
    if not norm_rec['account_key'] or not norm_rec['phone_key']:
        return False
    
    account_entities = set(account_index.get(norm_rec['account_key'], []))
    phone_entities = set(phone_index.get(norm_rec['phone_key'], []))
    
    if not account_entities or not phone_entities:
        return False
    
    # Check if they match different entities
    return not account_entities.intersection(phone_entities)


def route_to_band(
    scored_candidates: List[Tuple[str, float, Dict[str, Any]]],
    top1_score: float,
    top2_score: float,
    boundary_triggered: bool
) -> Tuple[str, str, bool]:
    """Determine routing band based on score and boundary rule."""
    if not scored_candidates:
        return "NEW_ENTITY", "new_candidate", False
    
    top1_entity, top1_score, _ = scored_candidates[0]
    
    # Boundary rule: if top2 >= top1 * 0.9, force downgrade
    if boundary_triggered:
        if top1_score >= 80:
            return top1_entity, "probation", True
        elif top1_score >= 50:
            return top1_entity, "probation", True
    
    # Normal routing
    if top1_score >= 80:
        return top1_entity, "direct", False
    elif top1_score >= 50:
        return top1_entity, "probation", False
    else:
        return "NEW_ENTITY", "new_candidate", False


def attach_record(
    norm_rec: Dict[str, Any],
    base_store: Dict[str, Any],
    name_index: Dict[str, List[str]],
    addr_index: Dict[str, List[str]],
    phone_index: Dict[str, List[str]],
    account_index: Dict[str, List[str]]
) -> Tuple[str, str, float, float, float, bool, bool]:
    """Attach a record to best matching entity or mark as new.
    Returns: (predicted_entity_id, band, top1_score, top2_score, boundary_triggered, conflict_detected)
    """
    # Check for poison bridge conflict: account matches entity A, phone matches entity B (A != B)
    conflict_detected = detect_strong_key_conflict(norm_rec, base_store, account_index, phone_index)
    
    scored = find_candidates_and_score(norm_rec, base_store, name_index, addr_index, phone_index, account_index)
    
    if not scored:
        return "NEW_ENTITY", "new_candidate", 0.0, 0.0, False, conflict_detected
    
    top1_entity, top1_score, top1_details = scored[0]
    top2_score = scored[1][1] if len(scored) > 1 else 0.0
    
    # Check boundary condition
    boundary_triggered = (top2_score >= top1_score * 0.9) if top2_score > 0 else False
    
    predicted_entity_id, band, _ = route_to_band(scored, top1_score, top2_score, boundary_triggered)
    
    # If conflict detected (poison bridge: account matches A, phone matches B where A != B),
    # force to new_candidate regardless of score
    if conflict_detected:
        band = "new_candidate"
        predicted_entity_id = "NEW_ENTITY"
    
    return predicted_entity_id, band, top1_score, top2_score, boundary_triggered, conflict_detected


def build_base_store_to_gt_mapping(
    base_store: Dict[str, Any],
    ground_truth_path: str
) -> Dict[str, str]:
    """Map base_store entity_id -> ground_truth entity_id by record overlap."""
    with open(ground_truth_path, 'r') as f:
        gt_data = json.load(f)
    
    ground_truth = gt_data['ground_truth']  # record_id -> gt_entity_id
    
    # For each base_store entity, find the gt_entity with max record overlap
    mapping = {}
    for ent_id, feat in base_store.items():
        member_records = feat['member_records']
        gt_counts = defaultdict(int)
        for rid in member_records:
            if rid in ground_truth:
                gt_counts[ground_truth[rid]] += 1
        if gt_counts:
            best_gt = max(gt_counts.items(), key=lambda x: x[1])[0]
            mapping[ent_id] = best_gt
    
    return mapping


def classify_error_type(
    true_type: str,  # "existing" or "new"
    predicted_entity_id: str,
    true_entity_id: str,
    is_new_entity: bool,
    base_to_gt: Dict[str, str]
) -> str:
    """Classify into one of 5 error types.
    For existing: map predicted base_store entity to its ground truth equivalent.
    """
    if true_type == "existing":
        if predicted_entity_id == "NEW_ENTITY":
            return "existing_new_line"
        # Map predicted base_store entity to ground truth
        predicted_gt = base_to_gt.get(predicted_entity_id)
        if predicted_gt == true_entity_id:
            return "existing_correct"
        else:
            return "existing_wrong_entity"
    else:  # true_type == "new"
        if predicted_entity_id == "NEW_ENTITY":
            return "new_correctly_new"
        else:
            return "new_old_entity"


# ===== STREAM RECORD GENERATION =====

FIRST_NAMES = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Christopher", "Karen", "Charles", "Nancy", "Daniel", "Lisa",
    "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", "Donald", "Ashley",
    "Steven", "Dorothy", "Paul", "Kimberly", "Andrew", "Emily", "Joshua", "Donna",
    "Kenneth", "Michelle", "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa"]

LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker",
    "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill"]

MIDDLE_NAMES = ["A.", "B.", "C.", "D.", "E.", "F.", "G.", "H.", "J.", "K.", "L.", "M.", "N.", "P.", "R.", "S.", "T.", "V.", "W.", "Z."]

COMPANY_PREFIXES = ["Global", "United", "International", "National", "Regional", "Premier", "Advanced", "Superior", "Prime", "Elite"]
COMPANY_ROOTS = ["Tech", "Systems", "Solutions", "Industries", "Enterprises", "Holdings", "Group", "Partners", "Associates", "Services"]
COMPANY_SUFFIXES = ["Inc", "LLC", "Ltd", "Corp", "Co", "PLC", "AG", "GmbH", "SA", "NV", "BV", "AB", "OY", "PT", "CV", "UD", "SL", "SRL", "SpA", "SAS", "SE"]

LEGAL_FORMS = {
    "indonesia": ["PT", "CV", "UD", "Koperasi", "Yayasan", "Perum", "Perjan"],
    "germany": ["GmbH", "AG", "KG", "OHG", "GbR", "PartG", "UG", "e.V."],
    "brazil": ["Ltda.", "S.A.", "EIRELI", "MEI", "SCP"],
    "japan": ["株式会社", "有限会社", "合同会社", "合名会社", "合資会社"],
    "china": ["有限公司", "股份有限公司", "集团有限公司"],
    "france": ["SARL", "SA", "SAS", "SCI", "EURL"],
    "uk": ["Ltd", "PLC", "LLP", "LLLP"],
    "us": ["Inc", "LLC", "Corp", "Ltd", "LP", "LLP", "PC", "PLLC"],
}

ADDRESS_STREETS = [
    "Main St", "Oak Ave", "Pine Rd", "Elm Blvd", "Maple Dr", "Cedar Ln", "Washington St",
    "Park Ave", "Lake Rd", "Hill St", "Forest Ave", "River Dr", "Meadow Ln", "Valley Rd",
    "Spring St", "Summer Ave", "Autumn Rd", "Winter Blvd", "Sunset Dr", "Sunrise Ln"
]

ADDRESS_CITIES = [
    "Jakarta", "Surabaya", "Bandung", "Medan", "Semarang", "Makassar", "Palembang",
    "Berlin", "Munich", "Hamburg", "Cologne", "Frankfurt", "Stuttgart", "Dusseldorf",
    "Sao Paulo", "Rio de Janeiro", "Brasilia", "Salvador", "Fortaleza", "Belo Horizonte",
    "Tokyo", "Yokohama", "Osaka", "Nagoya", "Sapporo", "Fukuoka", "Kobe",
    "Shanghai", "Beijing", "Guangzhou", "Shenzhen", "Chengdu", "Chongqing", "Tianjin",
    "Paris", "Marseille", "Lyon", "Toulouse", "Nice", "Nantes", "Strasbourg",
    "London", "Birmingham", "Manchester", "Glasgow", "Liverpool", "Leeds", "Sheffield",
    "New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Philadelphia", "San Antonio"
]

STREET_ABBREVIATIONS = {
    "Street": ["St", "St.", "Str", "Str.", "Jl", "Jl.", "Jalan"],
    "Avenue": ["Ave", "Ave.", "Av", "Av."],
    "Road": ["Rd", "Rd.", "Jl", "Jl."],
    "Boulevard": ["Blvd", "Blvd.", "Bl", "Bl."],
    "Drive": ["Dr", "Dr."],
    "Lane": ["Ln", "Ln."],
}

PHONE_PREFIXES = ["+62", "+49", "+55", "+81", "+86", "+33", "+44", "+1"]
PHONE_HUB = "+62-21-12345678"
ADDR_HUB = "Jl. Sudirman No. 1, Jakarta 10220"


def apply_name_variations(name: str) -> str:
    variations = name
    if random.random() < 0.15:
        parts = name.split()
        if len(parts) >= 2:
            variations = f"{parts[-1]}, {' '.join(parts[:-1])}"
    if random.random() < 0.1:
        parts = variations.split()
        if len(parts) == 3:
            variations = f"{parts[0]} {parts[2]}"
        elif len(parts) == 2 and random.random() < 0.5:
            variations = f"{parts[0]} {random.choice(MIDDLE_NAMES)} {parts[1]}"
    if random.random() < 0.1:
        trans_map = {'a': '@', 'e': '3', 'i': '1', 'o': '0', 's': '5', 't': '7',
                     'A': '@', 'E': '3', 'I': '1', 'O': '0', 'S': '5', 'T': '7'}
        variations = ''.join(trans_map.get(c, c) for c in variations)
    if random.random() < 0.1:
        parts = variations.split()
        if len(parts) >= 2:
            variations = f"{parts[0][0]}. {' '.join(parts[1:])}"
    if random.random() < 0.2:
        variations = variations.upper() if random.random() < 0.5 else variations.lower()
    if random.random() < 0.05 and len(variations) > 3:
        idx = random.randint(0, len(variations) - 1)
        variations = variations[:idx] + random.choice('abcdefghijklmnopqrstuvwxyz') + variations[idx+1:]
    return variations


def apply_company_variations(name: str) -> str:
    variations = name
    country = random.choice(list(LEGAL_FORMS.keys()))
    legal_forms = LEGAL_FORMS[country]
    if random.random() < 0.3:
        for lf in sum(LEGAL_FORMS.values(), []):
            if variations.endswith(f" {lf}") or variations.endswith(f" {lf}."):
                variations = variations[:-(len(lf)+1)].rstrip()
                break
        lf = random.choice(legal_forms)
        if country in ["indonesia", "japan", "china"]:
            variations = f"{lf} {variations}"
        else:
            variations = f"{variations} {lf}"
    elif random.random() < 0.2:
        for lf in sum(LEGAL_FORMS.values(), []):
            if variations.endswith(f" {lf}") or variations.endswith(f" {lf}."):
                variations = variations[:-(len(lf)+1)].rstrip()
                break
    if random.random() < 0.2:
        variations = variations.replace(".", "").replace(",", "")
    if random.random() < 0.15:
        variations = " ".join(variations.split())
        words = variations.split()
        variations = "  ".join(words)
    if random.random() < 0.1:
        variations = variations[:35]
    if random.random() < 0.2:
        variations = variations.upper() if random.random() < 0.5 else variations.lower()
    if random.random() < 0.05 and len(variations) > 3:
        idx = random.randint(0, len(variations) - 1)
        variations = variations[:idx] + random.choice('abcdefghijklmnopqrstuvwxyz') + variations[idx+1:]
    return variations


def apply_address_variations(addr: str) -> str:
    variations = addr
    if random.random() < 0.1:
        parts = addr.split(", ")
        if len(parts) == 2:
            variations = f"{parts[1]}, {parts[0]}"
    if random.random() < 0.3:
        for full, abbrevs in STREET_ABBREVIATIONS.items():
            if full in variations:
                variations = variations.replace(full, random.choice(abbrevs))
                break
    if random.random() < 0.1:
        variations = ','.join(variations.split(',')[1:]).strip() if ',' in variations else variations
    if random.random() < 0.1:
        parts = variations.rsplit(' ', 1)
        if parts[-1].isdigit() and len(parts[-1]) == 5:
            variations = parts[0]
    if random.random() < 0.2:
        variations = variations.upper() if random.random() < 0.5 else variations.lower()
    if random.random() < 0.05 and len(variations) > 3:
        idx = random.randint(0, len(variations) - 1)
        variations = variations[:idx] + random.choice('abcdefghijklmnopqrstuvwxyz') + variations[idx+1:]
    return variations


def generate_person_name() -> str:
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    if random.random() < 0.3:
        middle = random.choice(MIDDLE_NAMES)
        return f"{first} {middle} {last}"
    return f"{first} {last}"


def generate_company_name() -> str:
    prefix = random.choice(COMPANY_PREFIXES) if random.random() < 0.5 else ""
    root = random.choice(COMPANY_ROOTS)
    suffix = random.choice(COMPANY_SUFFIXES)
    parts = [p for p in [prefix, root, suffix] if p]
    return " ".join(parts)


def generate_address() -> str:
    num = random.randint(1, 999)
    street = random.choice(ADDRESS_STREETS)
    city = random.choice(ADDRESS_CITIES)
    zip_code = random.randint(10000, 99999)
    return f"{num} {street}, {city} {zip_code}"


def generate_phone() -> str:
    prefix = random.choice(PHONE_PREFIXES)
    area = random.randint(100, 999)
    number = random.randint(1000000, 9999999)
    return f"{prefix}-{area}-{number}"


def generate_account() -> str:
    return f"ACC{random.randint(100000000, 999999999)}"


def generate_stream_records(
    base_store: Dict[str, Any],
    ground_truth_path: str = "ground_truth.json",
    num_existing: int = 400,
    num_new: int = 100,
    new_entity_count: int = 30,
    poison_bridge_count: int = 50
) -> List[StreamRecord]:
    """Generate stream records: existing entity variants, new entities, and poison bridges."""
    
    with open(ground_truth_path, 'r') as f:
        data = json.load(f)
    
    entities = data['entities']
    records = data['records']
    
    # Map entity_id to its records
    entity_to_records = defaultdict(list)
    for rec in records:
        entity_to_records[rec['entity_id']].append(rec)
    
    existing_entities = [eid for eid in entity_to_records.keys() if not eid.startswith("POISON_BRIDGE")]
    
    stream_records = []
    record_id = 10000000
    doc_id = 100000
    
    # 1. Generate records from existing entities (new variations)
    for _ in range(num_existing):
        ent_id = random.choice(existing_entities)
        base_rec = random.choice(entity_to_records[ent_id])
        
        ent_type = next((e['entity_type'] for e in entities if e['entity_id'] == ent_id), "PersonName")
        
        if ent_type == "PersonName":
            raw_name = apply_name_variations(base_rec['raw_name'])
        else:
            raw_name = apply_company_variations(base_rec['raw_name'])
        
        raw_address = apply_address_variations(base_rec['raw_address'])
        
        raw_phone = base_rec['raw_phone']
        if random.random() < 0.1:
            raw_phone = raw_phone.replace("-", " ").replace(" ", "-")
        if random.random() < 0.05:
            idx = random.randint(0, len(raw_phone) - 1)
            if raw_phone[idx].isdigit():
                raw_phone = raw_phone[:idx] + str(random.randint(0, 9)) + raw_phone[idx+1:]
        
        raw_account = base_rec['raw_account']
        if random.random() < 0.05:
            idx = random.randint(0, len(raw_account) - 1)
            raw_account = raw_account[:idx] + str(random.randint(0, 9)) + raw_account[idx+1:]
        
        amount = round(random.uniform(10.0, 100000.0), 2)
        
        stream_rec = StreamRecord(
            record_id=f"STR_{record_id:07d}",
            raw_name=raw_name,
            raw_address=raw_address,
            raw_phone=raw_phone,
            raw_account=raw_account,
            amount=amount,
            document_id=f"DOC_{doc_id:06d}",
            true_entity_id=ent_id,
            is_new_entity=False
        )
        stream_records.append(stream_rec)
        record_id += 1
        doc_id += 1
    
    # 2. Generate records from new entities
    new_entities = []
    for i in range(new_entity_count):
        if random.random() < 0.6:
            name = generate_person_name()
            etype = "PersonName"
        else:
            name = generate_company_name()
            etype = "CompanyName"
        
        addrs = [generate_address() for _ in range(random.randint(1, 2))]
        phone = generate_phone()
        account = generate_account()
        
        new_entities.append({
            'entity_id': f"NEW_ENT_{i:04d}",
            'entity_type': etype,
            'canonical_name': name,
            'addresses': addrs,
            'phone': phone,
            'account': account
        })
    
    for _ in range(num_new):
        ent = random.choice(new_entities)
        
        if ent['entity_type'] == "PersonName":
            raw_name = apply_name_variations(ent['canonical_name'])
        else:
            raw_name = apply_company_variations(ent['canonical_name'])
        
        raw_address = apply_address_variations(random.choice(ent['addresses']))
        raw_phone = ent['phone']
        raw_account = ent['account']
        amount = round(random.uniform(10.0, 100000.0), 2)
        
        stream_rec = StreamRecord(
            record_id=f"STR_{record_id:07d}",
            raw_name=raw_name,
            raw_address=raw_address,
            raw_phone=raw_phone,
            raw_account=raw_account,
            amount=amount,
            document_id=f"DOC_{doc_id:06d}",
            true_entity_id=ent['entity_id'],
            is_new_entity=True
        )
        stream_records.append(stream_rec)
        record_id += 1
        doc_id += 1
    
    # 3. Generate poison bridge records (account from A, phone from B)
    ent_to_keys = {}
    for ent_id, feat in base_store.items():
        if feat['account_keys'] and feat['phone_keys']:
            ent_to_keys[ent_id] = {
                'account': feat['account_keys'][0],
                'phone': feat['phone_keys'][0]
            }
    
    valid_ent_ids = list(ent_to_keys.keys())
    
    for i in range(poison_bridge_count):
        if len(valid_ent_ids) < 2:
            break
        ent_a, ent_b = random.sample(valid_ent_ids, 2)
        
        rec_a = random.choice(entity_to_records[ent_a]) if ent_a in entity_to_records else None
        rec_b = random.choice(entity_to_records[ent_b]) if ent_b in entity_to_records else None
        
        if not rec_a or not rec_b:
            continue
        
        raw_name = apply_name_variations(rec_a['raw_name'])
        raw_address = apply_address_variations(rec_b['raw_address'])
        raw_phone = ent_to_keys[ent_b]['phone']
        raw_account = ent_to_keys[ent_a]['account']
        
        amount = round(random.uniform(10.0, 100000.0), 2)
        
        stream_rec = StreamRecord(
            record_id=f"STR_{record_id:07d}",
            raw_name=raw_name,
            raw_address=raw_address,
            raw_phone=raw_phone,
            raw_account=raw_account,
            amount=amount,
            document_id=f"DOC_{doc_id:06d}",
            true_entity_id=f"POISON_BRIDGE_{i}",
            is_new_entity=True,
            is_poison_bridge=True,
            poison_bridge_info={
                'account_from': ent_a,
                'phone_from': ent_b,
                'index': i
            }
        )
        stream_records.append(stream_rec)
        record_id += 1
        doc_id += 1
    
    # Shuffle
    random.shuffle(stream_records)
    
    print(f"Generated {len(stream_records)} stream records:")
    print(f"  From existing entities: {num_existing}")
    print(f"  From new entities: {num_new} ({new_entity_count} distinct)")
    print(f"  Poison bridge: {poison_bridge_count}")
    
    return stream_records


# ===== EVALUATION =====

def run_stream(
    base_store_path: str = "base_store.json",
    ground_truth_path: str = "ground_truth.json",
    output_path: str = "stream_results.json",
    num_existing: int = 400,
    num_new: int = 100,
    new_entity_count: int = 30,
    poison_bridge_count: int = 50
) -> Dict[str, Any]:
    """Run streaming attachment pipeline v2."""
    
    # Load base store
    with open(base_store_path, 'r') as f:
        base_store_data = json.load(f)
    
    base_store = base_store_data['base_store']
    print(f"Loaded base store with {len(base_store)} entities")
    
    # Build base_store -> ground_truth entity mapping
    base_to_gt = build_base_store_to_gt_mapping(base_store, ground_truth_path)
    print(f"Mapped {len(base_to_gt)} base_store entities to ground truth")
    
    # Build indices
    name_index, addr_index, phone_index, account_index = build_entity_index(base_store)
    
    # Generate stream records
    stream_records = generate_stream_records(
        base_store, ground_truth_path, num_existing, num_new, new_entity_count, poison_bridge_count
    )
    
    # Attach each record
    results = []
    error_counts = defaultdict(int)
    band_counts = defaultdict(int)
    boundary_triggered_count = 0
    conflict_detected_count = 0
    
    for srec in stream_records:
        norm_rec = normalize_stream_record(srec)
        pred_ent_id, band, top1_score, top2_score, boundary_triggered, conflict_detected = attach_record(
            norm_rec, base_store, name_index, addr_index, phone_index, account_index
        )
        
        if boundary_triggered:
            boundary_triggered_count += 1
        if conflict_detected:
            conflict_detected_count += 1
        
        true_type = "new" if srec.is_new_entity else "existing"
        error_type = classify_error_type(true_type, pred_ent_id, srec.true_entity_id, srec.is_new_entity, base_to_gt)
        
        error_counts[error_type] += 1
        band_counts[band] += 1
        
        result = AttachmentResult(
            record_id=srec.record_id,
            predicted_entity_id=pred_ent_id,
            band=band,
            score=top1_score,
            top1_score=top1_score,
            top2_score=top2_score,
            boundary_triggered=boundary_triggered,
            conflict_detected=conflict_detected,
            true_entity_id=srec.true_entity_id,
            is_new_entity=srec.is_new_entity,
            is_poison_bridge=srec.is_poison_bridge,
            error_type=error_type
        )
        results.append(result)
    
    # Compute metrics
    total = len(results)
    existing_records = [r for r in results if not r.is_new_entity]
    new_records = [r for r in results if r.is_new_entity]
    poison_records = [r for r in results if r.is_poison_bridge]
    
    # Attach accuracy (for existing entity records)
    attach_correct = error_counts.get("existing_correct", 0)
    total_existing = len(existing_records)
    attach_accuracy = attach_correct / total_existing if total_existing > 0 else 0.0
    
    # New entity detection rate
    new_detected = error_counts.get("new_correctly_new", 0)
    total_new = len(new_records)
    new_detection_rate = new_detected / total_new if total_new > 0 else 0.0
    
    # Wrong attach rate (new records incorrectly attached to existing entity)
    wrong_attach = error_counts.get("new_old_entity", 0)
    wrong_attach_rate = wrong_attach / total_new if total_new > 0 else 0.0
    
    # Existing marked as new
    existing_marked_new = error_counts.get("existing_new_line", 0)
    existing_marked_new_rate = existing_marked_new / total_existing if total_existing > 0 else 0.0
    
    # Poison bridge merge rate: how many poison bridge records got attached to an existing entity
    poison_merged = sum(1 for r in poison_records if r.predicted_entity_id != "NEW_ENTITY")
    poison_bridge_merge_rate = poison_merged / len(poison_records) if poison_records else 0.0
    
    print(f"\n=== STREAM v2 RESULTS ===")
    print(f"Total records: {total}")
    print(f"Existing: {total_existing}, New: {total_new}, Poison: {len(poison_records)}")
    print(f"\n--- Error Types ---")
    for et, count in error_counts.items():
        print(f"  {et}: {count}")
    print(f"\n--- Band Distribution ---")
    for band, count in band_counts.items():
        print(f"  {band}: {count}")
    print(f"\n--- Key Metrics ---")
    print(f"  Attach Accuracy (existing_correct/total_existing): {attach_accuracy:.4f} ({attach_correct}/{total_existing})")
    print(f"  New Detection Rate (new_correctly_new/total_new): {new_detection_rate:.4f} ({new_detected}/{total_new})")
    print(f"  Wrong Attach Rate (new_old_entity/total_new): {wrong_attach_rate:.4f} ({wrong_attach}/{total_new})")
    print(f"  Existing Marked New Rate: {existing_marked_new_rate:.4f} ({existing_marked_new}/{total_existing})")
    print(f"  Poison Bridge Merge Rate: {poison_bridge_merge_rate:.4f} ({poison_merged}/{len(poison_records)})")
    print(f"  Boundary Rule Triggered: {boundary_triggered_count}")
    print(f"  Conflict Detected (poison bridge): {conflict_detected_count}")
    
    output = {
        "num_stream_records": total,
        "num_existing": total_existing,
        "num_new": total_new,
        "num_poison_bridge": len(poison_records),
        "error_counts": dict(error_counts),
        "per_band_counts": dict(band_counts),
        "attach_accuracy": attach_accuracy,
        "new_detection_rate": new_detection_rate,
        "wrong_attach_rate": wrong_attach_rate,
        "existing_marked_new_rate": existing_marked_new_rate,
        "poison_bridge_merge_rate": poison_bridge_merge_rate,
        "boundary_triggered_count": boundary_triggered_count,
        "conflict_detected_count": conflict_detected_count,
        "results": [asdict(r) for r in results]
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"Wrote stream results to {output_path}")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-store", type=str, default="base_store.json")
    parser.add_argument("--ground-truth", type=str, default="ground_truth.json")
    parser.add_argument("--output", type=str, default="stream_results.json")
    parser.add_argument("--num-existing", type=int, default=400)
    parser.add_argument("--num-new", type=int, default=100)
    parser.add_argument("--new-entity-count", type=int, default=30)
    parser.add_argument("--poison-bridge-count", type=int, default=50)
    args = parser.parse_args()
    
    run_stream(
        base_store_path=args.base_store,
        ground_truth_path=args.ground_truth,
        output_path=args.output,
        num_existing=args.num_existing,
        num_new=args.num_new,
        new_entity_count=args.new_entity_count,
        poison_bridge_count=args.poison_bridge_count
    )


if __name__ == "__main__":
    main()