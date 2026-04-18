import pandas as pd
import os

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "knowledge.xlsx")

def load_knowledge_base():
    """Load all sheets from Excel and convert rows to structured text entries."""
    xl = pd.read_excel(DATA_PATH, sheet_name=None)
    entries = []

    for domain, df in xl.items():
        df = df.fillna("")
        # Identify key columns
        cols = df.columns.tolist()
        module_col = next((c for c in cols if "module" in c.lower() and ".1" not in c.lower()), None)
        topic_col = next((c for c in cols if "sub" in c.lower() or "topic" in c.lower()), None)
        slide_col = next((c for c in cols if "slide" in c.lower() or "video" in c.lower()), None)
        url_col = next((c for c in cols if "url" in c.lower() and ".1" not in c.lower()), None)
        sim_col = next((c for c in cols if "simulator" in c.lower() and "url" not in c.lower()), None)
        sim_url_col = next((c for c in cols if "simulator url" in c.lower()), None)

        current_module = ""
        for _, row in df.iterrows():
            module = str(row[module_col]).strip() if module_col else ""
            if module and module != "nan":
                current_module = module

            topic = str(row[topic_col]).strip() if topic_col else ""
            if not topic or topic == "nan":
                continue

            slide = str(row[slide_col]).strip() if slide_col else ""
            url = str(row[url_col]).strip() if url_col else ""
            sim = str(row[sim_col]).strip() if sim_col else ""
            sim_url = str(row[sim_url_col]).strip() if sim_url_col else ""

            parts = [
                f"Domain: {domain}",
                f"Module: {current_module}" if current_module else "",
                f"Topic: {topic}",
                f"Slide/Video: {slide}" if slide and slide != "nan" else "",
                f"URL: {url}" if url and url != "nan" else "",
                f"Simulator: {sim}" if sim and sim != "nan" else "",
                f"Simulator URL: {sim_url}" if sim_url and sim_url != "nan" else "",
            ]
            text = " | ".join(p for p in parts if p)
            entries.append({
                "domain": domain,
                "module": current_module,
                "topic": topic,
                "url": url if url and url != "nan" else (sim_url if sim_url and sim_url != "nan" else ""),
                "text": text
            })

    return entries


_knowledge_base = None

def get_knowledge_base():
    global _knowledge_base
    if _knowledge_base is None:
        _knowledge_base = load_knowledge_base()
    return _knowledge_base
