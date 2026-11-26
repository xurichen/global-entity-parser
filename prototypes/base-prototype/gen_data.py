#!/usr/bin/env python3
"""
Data generation for entity resolution prototype - Round 2.
Generates ground truth entities and derives noisy records from them.
Supports 3000 entities target, poison bridge trap records.
"""

import json
import random
import hashlib
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from collections import defaultdict
import argparse

# Configuration
DEFAULT_NUM_ENTITIES = 3000
DEFAULT_RECORDS_PER_ENTITY = 10  # ~30,000 records total
SEED = 42

# Trap structure parameters (scaled to original proportions)
# Same-addr-diff-person: 50 groups × 2–3 entities
SAME_ADDR_DIFF_PERSON_GROUPS = 50
SAME_ADDR_DIFF_PERSON_PER_GROUP_MIN = 2
SAME_ADDR_DIFF_PERSON_PER_GROUP_MAX = 3

# Hub phone: 1 number × 200 entities
HUB_PHONE_SHARED_BY = 200

# Hub address: 1 address × 500 entities
HUB_ADDR_SHARED_BY = 500

# Common name: 20 groups × 20 entities
COMMON_NAME_GROUPS = 20
COMMON_NAME_PER_GROUP = 20

# Poison bridge: 50 records, each with account from entity A and phone from entity B
POISON_BRIDGE_COUNT = 50

# Name variations
FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Christopher", "Karen", "Charles", "Nancy", "Daniel", "Lisa",
    "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", "Donald", "Ashley",
    "Steven", "Dorothy", "Paul", "Kimberly", "Andrew", "Emily", "Joshua", "Donna",
    "Kenneth", "Michelle", "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker",
    "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill"
]

MIDDLE_NAMES = ["A.", "B.", "C.", "D.", "E.", "F.", "G.", "H.", "J.", "K.", "L.", "M.", "N.", "P.", "R.", "S.", "T.", "V.", "W.", "Z."]

# Company name components
COMPANY_PREFIXES = ["Global", "United", "International", "National", "Regional", "Premier", "Advanced", "Superior", "Prime", "Elite"]
COMPANY_ROOTS = ["Tech", "Systems", "Solutions", "Industries", "Enterprises", "Holdings", "Group", "Partners", "Associates", "Services"]
COMPANY_SUFFIXES = ["Inc", "LLC", "Ltd", "Corp", "Co", "PLC", "AG", "GmbH", "SA", "NV", "BV", "AB", "OY", "PT", "CV", "UD", "SL", "SRL", "SpA", "SAS", "SE"]

# International legal forms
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
PHONE_HUB = "+62-21-12345678"  # Hub phone shared by 200 entities
ADDR_HUB = "Jl. Sudirman No. 1, Jakarta 10220"  # Hub address shared by 500 entities


@dataclass
class Entity:
    entity_id: str
    entity_type: str  # "PersonName", "CompanyName", "Address"
    canonical_name: str
    addresses: List[str]
    phone: str
    account: str
    metadata: Dict[str, Any]


@dataclass
class Record:
    record_id: str
    entity_id: str
    raw_name: str
    raw_address: str
    raw_phone: str
    raw_account: str
    amount: float
    document_id: str


def generate_person_name() -> str:
    """Generate a base person name."""
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    if random.random() < 0.3:
        middle = random.choice(MIDDLE_NAMES)
        return f"{first} {middle} {last}"
    return f"{first} {last}"


def generate_company_name() -> str:
    """Generate a base company name."""
    prefix = random.choice(COMPANY_PREFIXES) if random.random() < 0.5 else ""
    root = random.choice(COMPANY_ROOTS)
    suffix = random.choice(COMPANY_SUFFIXES)
    parts = [p for p in [prefix, root, suffix] if p]
    return " ".join(parts)


def generate_address() -> str:
    """Generate a base address."""
    num = random.randint(1, 999)
    street = random.choice(ADDRESS_STREETS)
    city = random.choice(ADDRESS_CITIES)
    zip_code = random.randint(10000, 99999)
    return f"{num} {street}, {city} {zip_code}"


def generate_phone(country_prefix: str = None) -> str:
    """Generate a phone number."""
    if country_prefix is None:
        country_prefix = random.choice(PHONE_PREFIXES)
    area = random.randint(100, 999)
    number = random.randint(1000000, 9999999)
    return f"{country_prefix}-{area}-{number}"


def generate_account() -> str:
    """Generate a bank account number."""
    return f"ACC{random.randint(100000000, 999999999)}"


def apply_name_variations(name: str) -> str:
    """Apply realistic variations to a person name."""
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
    """Apply realistic variations to a company name."""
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
    """Apply realistic variations to an address."""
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


def generate_entities(num_entities: int = DEFAULT_NUM_ENTITIES) -> List[Entity]:
    """Generate ground truth entities with trap structures."""
    if num_entities < 1000:
        raise ValueError("Minimum 1000 entities required")
    
    random.seed(SEED)
    entities = []
    entity_id = 0
    
    # Track trap structures for reference
    same_addr_groups = []
    hub_phone_entities = []
    hub_addr_entities = []
    common_name_groups = []
    normal_entities = []
    
    # 1. Generate same-address-different-person groups (50 groups × 2-3 entities)
    for g in range(SAME_ADDR_DIFF_PERSON_GROUPS):
        shared_addr = generate_address()
        group_size = random.randint(SAME_ADDR_DIFF_PERSON_PER_GROUP_MIN, SAME_ADDR_DIFF_PERSON_PER_GROUP_MAX)
        group_entities = []
        for _ in range(group_size):
            eid = f"ENT_{entity_id:06d}"
            entity_id += 1
            name = generate_person_name()
            phone = generate_phone()
            account = generate_account()
            ent = Entity(
                entity_id=eid,
                entity_type="PersonName",
                canonical_name=name,
                addresses=[shared_addr],
                phone=phone,
                account=account,
                metadata={"trap": "same_addr_diff_person", "group": g}
            )
            entities.append(ent)
            group_entities.append(eid)
        same_addr_groups.append({"address": shared_addr, "entities": group_entities})
    
    # 2. Generate hub phone entities (200 entities sharing one phone)
    for _ in range(HUB_PHONE_SHARED_BY):
        eid = f"ENT_{entity_id:06d}"
        entity_id += 1
        if random.random() < 0.6:
            name = generate_person_name()
            etype = "PersonName"
        else:
            name = generate_company_name()
            etype = "CompanyName"
        addr = generate_address()
        account = generate_account()
        ent = Entity(
            entity_id=eid,
            entity_type=etype,
            canonical_name=name,
            addresses=[addr],
            phone=PHONE_HUB,
            account=account,
            metadata={"trap": "hub_phone"}
        )
        entities.append(ent)
        hub_phone_entities.append(eid)
    
    # 3. Generate hub address entities (500 entities sharing one address)
    for _ in range(HUB_ADDR_SHARED_BY):
        eid = f"ENT_{entity_id:06d}"
        entity_id += 1
        if random.random() < 0.6:
            name = generate_person_name()
            etype = "PersonName"
        else:
            name = generate_company_name()
            etype = "CompanyName"
        phone = generate_phone()
        account = generate_account()
        ent = Entity(
            entity_id=eid,
            entity_type=etype,
            canonical_name=name,
            addresses=[ADDR_HUB],
            phone=phone,
            account=account,
            metadata={"trap": "hub_addr"}
        )
        entities.append(ent)
        hub_addr_entities.append(eid)
    
    # 4. Generate common name groups (20 groups × 20 entities)
    for g in range(COMMON_NAME_GROUPS):
        shared_name = generate_person_name() if random.random() < 0.7 else generate_company_name()
        etype = "PersonName" if " " in shared_name and not any(c.isupper() for c in shared_name.split()[-1]) else "CompanyName"
        group_entities = []
        for _ in range(COMMON_NAME_PER_GROUP):
            eid = f"ENT_{entity_id:06d}"
            entity_id += 1
            addr = generate_address()
            phone = generate_phone()
            account = generate_account()
            ent = Entity(
                entity_id=eid,
                entity_type=etype,
                canonical_name=shared_name,
                addresses=[addr],
                phone=phone,
                account=account,
                metadata={"trap": "common_name", "group": g}
            )
            entities.append(ent)
            group_entities.append(eid)
        common_name_groups.append({"name": shared_name, "entities": group_entities, "type": etype})
    
    # 5. Generate remaining normal entities
    remaining = num_entities - entity_id
    for _ in range(remaining):
        eid = f"ENT_{entity_id:06d}"
        entity_id += 1
        if random.random() < 0.6:
            name = generate_person_name()
            etype = "PersonName"
        else:
            name = generate_company_name()
            etype = "CompanyName"
        
        num_addrs = random.randint(1, 2)
        addrs = [generate_address() for _ in range(num_addrs)]
        phone = generate_phone()
        account = generate_account()
        ent = Entity(
            entity_id=eid,
            entity_type=etype,
            canonical_name=name,
            addresses=addrs,
            phone=phone,
            account=account,
            metadata={"trap": "normal"}
        )
        entities.append(ent)
        normal_entities.append(eid)
    
    # 6. Generate poison bridge entities (need source entities A and B)
    # We'll create the poison bridge records during record derivation
    # But we need to ensure we have entities to draw from
    poison_bridge_sources = []
    all_entity_ids = [e.entity_id for e in entities]
    if len(all_entity_ids) >= 100:
        # Use any entities as sources for poison bridges
        selected = random.sample(all_entity_ids, min(100, len(all_entity_ids)))
        poison_bridge_sources = selected
    
    print(f"Generated {len(entities)} entities")
    print(f"  Same-addr-diff-person: {len(same_addr_groups)} groups ({sum(len(g['entities']) for g in same_addr_groups)} entities)")
    print(f"  Hub phone: {len(hub_phone_entities)} entities")
    print(f"  Hub address: {len(hub_addr_entities)} entities")
    print(f"  Common name: {len(common_name_groups)} groups ({sum(len(g['entities']) for g in common_name_groups)} entities)")
    print(f"  Normal: {len(normal_entities)} entities")
    print(f"  Poison bridge sources available: {len(poison_bridge_sources)}")
    
    return entities


def derive_records(entities: List[Entity], records_per_entity: int = DEFAULT_RECORDS_PER_ENTITY) -> List[Record]:
    """Derive noisy records from ground truth entities, plus poison bridge records."""
    records = []
    record_id = 0
    doc_id = 0
    
    # Build entity lookup
    entity_map = {e.entity_id: e for e in entities}
    normal_entities = [e.entity_id for e in entities if e.metadata.get('trap') == 'normal']
    
    for ent in entities:
        n_records = max(1, int(random.gauss(records_per_entity, 2)))
        
        for _ in range(n_records):
            rid = f"REC_{record_id:07d}"
            record_id += 1
            
            if random.random() < 0.3 or len(records) == 0:
                doc_id += 1
            did = f"DOC_{doc_id:06d}"
            
            if ent.entity_type == "PersonName":
                raw_name = apply_name_variations(ent.canonical_name)
            else:
                raw_name = apply_company_variations(ent.canonical_name)
            
            raw_address = apply_address_variations(random.choice(ent.addresses))
            
            raw_phone = ent.phone
            if random.random() < 0.1:
                raw_phone = raw_phone.replace("-", " ").replace(" ", "-")
            if random.random() < 0.05:
                idx = random.randint(0, len(raw_phone) - 1)
                if raw_phone[idx].isdigit():
                    raw_phone = raw_phone[:idx] + str(random.randint(0, 9)) + raw_phone[idx+1:]
            
            raw_account = ent.account
            if random.random() < 0.05:
                idx = random.randint(0, len(raw_account) - 1)
                raw_account = raw_account[:idx] + str(random.randint(0, 9)) + raw_account[idx+1:]
            
            amount = round(random.uniform(10.0, 100000.0), 2)
            
            rec = Record(
                record_id=rid,
                entity_id=ent.entity_id,
                raw_name=raw_name,
                raw_address=raw_address,
                raw_phone=raw_phone,
                raw_account=raw_account,
                amount=amount,
                document_id=did
            )
            records.append(rec)
    
    # Add poison bridge records: 50 records, each with account from A, phone from B (A != B)
    all_entity_ids = [e.entity_id for e in entities]
    for i in range(POISON_BRIDGE_COUNT):
        if len(all_entity_ids) < 2:
            break
        ent_a, ent_b = random.sample(all_entity_ids, 2)
        ent_a_obj = entity_map[ent_a]
        ent_b_obj = entity_map[ent_b]
        
        rid = f"REC_{record_id:07d}"
        record_id += 1
        
        if random.random() < 0.3 or len(records) == 0:
            doc_id += 1
        did = f"DOC_{doc_id:06d}"
        
        # Create a synthetic name/address for the poison bridge record
        # Use variations from entity A for name, entity B for address
        raw_name = apply_name_variations(ent_a_obj.canonical_name)
        raw_address = apply_address_variations(random.choice(ent_b_obj.addresses))
        raw_phone = ent_b_obj.phone  # Phone from entity B
        raw_account = ent_a_obj.account  # Account from entity A
        
        amount = round(random.uniform(10.0, 100000.0), 2)
        
        rec = Record(
            record_id=rid,
            entity_id=f"POISON_BRIDGE_{i}",  # Special entity ID for tracking
            raw_name=raw_name,
            raw_address=raw_address,
            raw_phone=raw_phone,
            raw_account=raw_account,
            amount=amount,
            document_id=did
        )
        # Add metadata to track the trap
        # We'll store this in a separate metadata structure
        rec.__dict__['metadata'] = {
            'trap': 'poison_bridge',
            'account_from': ent_a,
            'phone_from': ent_b,
            'index': i
        }
        records.append(rec)
    
    print(f"Derived {len(records)} records from {len(entities)} entities (+ {POISON_BRIDGE_COUNT} poison bridge)")
    return records


def write_outputs(entities: List[Entity], records: List[Record], 
                  ground_truth_path: str = "ground_truth.json"):
    """Write ground truth and records to JSON files."""
    
    # Ground truth: record_id -> entity_id
    ground_truth = {rec.record_id: rec.entity_id for rec in records}
    
    # Also write entities for reference
    entities_data = [asdict(e) for e in entities]
    records_data = []
    for r in records:
        d = asdict(r)
        if 'metadata' in r.__dict__:
            d['metadata'] = r.__dict__['metadata']
        records_data.append(d)
    
    with open(ground_truth_path, 'w') as f:
        json.dump({
            "ground_truth": ground_truth,
            "entities": entities_data,
            "records": records_data
        }, f, indent=2)
    
    print(f"Wrote ground truth to {ground_truth_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--num-entities", type=int, default=DEFAULT_NUM_ENTITIES)
    parser.add_argument("--records-per-entity", type=int, default=DEFAULT_RECORDS_PER_ENTITY)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=str, default="ground_truth.json")
    args = parser.parse_args()
    
    random.seed(args.seed)
    
    entities = generate_entities(args.num_entities)
    records = derive_records(entities, args.records_per_entity)
    write_outputs(entities, records, args.output)


if __name__ == "__main__":
    main()