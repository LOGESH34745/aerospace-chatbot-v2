import re
from backend.excel_loader import get_knowledge_base

# Domain keyword aliases for better matching
DOMAIN_ALIASES = {
    "uav": ["uav", "drone", "unmanned", "quadcopter", "multirotor"],
    "aerodynamics": ["aerodynamics", "aerodynamic", "fluid", "lift", "drag", "airflow", "bernoulli", "subsonic", "supersonic", "transonic"],
    "propulsion": ["propulsion", "thrust", "engine", "jet", "turbine", "rocket", "combustion", "thermodynamic"],
    "aero-structure": ["structure", "structural", "material", "composite", "fuselage", "wing", "stress", "strain", "fatigue"],
    "flight mechanics": ["flight mechanics", "stability", "control", "maneuver", "equations of motion", "climb", "glide"],
    "aircraft design": ["aircraft design", "design", "configuration", "weight", "sizing", "performance"],
    "orbital mechanics": ["orbital", "orbit", "satellite", "kepler", "spacecraft", "trajectory", "celestial"],
}

def tokenize(text: str) -> list[str]:
    return re.findall(r'\b\w+\b', text.lower())

def score_entry(entry: dict, query_tokens: list[str], query_lower: str) -> float:
    text_lower = entry["text"].lower()
    topic_lower = entry["topic"].lower()
    module_lower = entry["module"].lower()
    domain_lower = entry["domain"].lower()

    score = 0.0

    # Exact phrase matches (high value)
    for i in range(len(query_tokens)):
        for j in range(i+1, min(i+5, len(query_tokens)+1)):
            phrase = " ".join(query_tokens[i:j])
            if phrase in text_lower:
                score += len(phrase.split()) * 2

    # Individual token matches
    for token in query_tokens:
        if len(token) < 3:
            continue
        if token in topic_lower:
            score += 3
        elif token in module_lower:
            score += 2
        elif token in domain_lower:
            score += 2
        elif token in text_lower:
            score += 1

    # Domain alias matching
    for domain_key, aliases in DOMAIN_ALIASES.items():
        for alias in aliases:
            if alias in query_lower:
                if domain_key.lower() in domain_lower:
                    score += 4
                break

    return score

def retrieve(query: str, top_k: int = 5) -> list[dict]:
    kb = get_knowledge_base()
    query_lower = query.lower()
    query_tokens = tokenize(query_lower)

    scored = [(entry, score_entry(entry, query_tokens, query_lower)) for entry in kb]
    scored = [(e, s) for e, s in scored if s > 0]
    scored.sort(key=lambda x: x[1], reverse=True)

    return [e for e, _ in scored[:top_k]]

def format_context(entries: list[dict]) -> str:
    if not entries:
        return "No relevant content found in the knowledge base."
    lines = []
    for i, e in enumerate(entries, 1):
        lines.append(f"{i}. {e['text']}")
    return "\n".join(lines)

def get_source_links(entries: list[dict]) -> list[dict]:
    links = []
    seen = set()
    for e in entries:
        url = e.get("url", "")
        if url and url not in seen:
            seen.add(url)
            links.append({"domain": e["domain"], "topic": e["topic"], "url": url})
    return links
