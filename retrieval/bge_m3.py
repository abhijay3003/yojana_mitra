"""Concept-vector + character n-gram cross-lingual encoder (CPU 8GB-safe).

NOTE ON HONEST NAMING:
This module does NOT load the neural BGE-M3 weights by default (8 GB CPU-only
constraint). By default it uses a deterministic cross-lingual concept-vector +
character 3-gram cosine encoder (`ConceptVectorCharNgramEncoder`).

Optional neural upgrade: pass `use_dense_e5=True` to load
`intfloat/multilingual-e5-small` on CPU via `sentence-transformers` when that
optional package is installed. The legacy alias `BGEM3HybridEncoder` is kept
solely for backward compatibility with existing imports and tests.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from retrieval.bm25 import scheme_to_text, tokenize

DENSE_E5_MODEL_NAME = "intfloat/multilingual-e5-small"

# Cross-lingual anchor dictionary mapping Indic welfare terms to canonical concepts
CROSS_LINGUAL_CONCEPTS: Dict[str, Tuple[str, ...]] = {
    "farmer_agri": (
        "farmer", "rythu", "kisan", "raitha", "రైతు", "కిసాన్", "పొలం",
        "किसान", "खेती", "रैतु", "ರೈತ", "ಕಿಸಾನ್", "ಹೊಲ", "விவசாய", "கிசான்",
        "agriculture", "crop", "fasal", "పంట", "फसल", "ಬೆಳೆ", "பயிர்",
    ),
    "agri_labor": (
        "landless", "laborer", "labourer", "atmiya", "mgnrega", "wage",
        "భూమి లేదు", "కూలీ", "వ్యవసాయ కూలీ", "మజూరీ",
        "मजदूरी", "भूमिहीन", "मनरेगा", "ಸೌ ದಿವಸ", "கூலி",
    ),
    "women_welfare": (
        "women", "woman", "mahalakshmi", "gruha lakshmi", "magalir",
        "మహిళ", "మహాలక్ష్మి", "महिला", "महालक्ष्मी", "ಮಹಿಳೆ", "ಗೃಹ ಲಕ್ಷ್ಮಿ",
        "பெண்", "மகளிர்", "girl", "mother", "bride", "marriage", "పెళ్లి", "కూతురి",
    ),
    "maternity": (
        "pregnant", "pregnancy", "maternity", "nutrition", "matru", "kcr kit", "muthulakshmi",
        "गर्भवती", "पोषण", "मातृ", "గర్భిణి", "கர்ப்பிணி", "மகப்பேறு", "ಗರ್ಭಿಣಿ",
    ),
    "electricity_power": (
        "electricity", "power", "gruha jyothi", "griha jyothi", "200",
        "కరెంటు", "విద్యుత్", "గృహ జ్యోతి", "बिजली", "गृह ज्योति",
        "ವಿದ್ಯುತ್", "ಗೃಹ ಜ್ಯೋತಿ", "மின்சாரம்",
    ),
    "housing": (
        "house", "housing", "home", "awas", "pmay", "indiramma", "kutcha", "pucca",
        "ఇల్లు", "ఇండ్లు", "ఇందిరమ్మ", "आवास", "मकान", "कच्चा घर", "पक्का",
        "ಮನೆ", "ಆವಾಸ್", "வீடு", "இல்லம்",
    ),
    "health": (
        "health", "hospital", "surgery", "cashless", "treatment", "medical",
        "ayushman", "pmjay", "aarogyasri", "cmchis",
        "వైద్యం", "ఆరోగ్యశ్రీ", "ఆయుష్మాన్", "ఆసుపత్రి", "ఆపరేషన్", "చికిత్స",
        "स्वास्थ्य", "आयुष्मान", "अस्पताल", "इलाज",
        "ಆರೋಗ್ಯ", "ಆಯುಷ್ಮಾನ್", "ಆಸ್ಪತ್ರೆ",
        "மருத்துவ", "மருத்துவமனை", "சிகிச்சை", "காப்பீடு",
    ),
    "pension": (
        "pension", "aasara", "old age", "elderly", "widow", "senior",
        "పింఛను", "ఆసరా", "వృద్ధ", "వితంతు",
        "पेंशन", "वृद्धावस्था", "बुजुर्ग", "विधवा",
        "ಪಿಂಚಣಿ", "ಸಂಧ್ಯಾ", "ವೃದ್ಧ",
        "ஓய்வூதியம்", "முதியவர்", "விதவை",
    ),
    "scholarship": (
        "scholarship", "student", "college", "tuition", "stipend", "post-matric",
        "nsp", "pudhumai", "pudhalvan", "vidyasiri",
        "స్కాలర్", "విద్యార్థి", "బడికి", "छात्रवृत्ति", "ವಿದ್ಯಾರ್ಥಿವೇತನ",
        "உதவித்தொகை", "மாணவ", "கல்லூரி",
    ),
    "lpg_gas": (
        "lpg", "gas", "cylinder", "stove", "firewood", "cooking", "ujjwala", "pmuy", "deepam",
        "గ్యాస్", "సిలిండర్", "ఉజ్వల", "దీపం",
        "गैस", "सिलेंडर", "रसोई", "चूल्हे", "उज्ज्वला",
        "ಎಲ್‌ಪಿಜಿ", "ಉಜ್ವಲ", "எரிவாயு", "உஜ்வாலா",
    ),
    "street_vendor_credit": (
        "vendor", "street", "pushcart", "hawker", "svanidhi", "mudra",
        "working capital", "micro credit", "small loan", "loan",
        "ठेला", "रेहड़ी", "कर्ज", "लोन", "सब्जी बेचता",
        "వ్యాపారం", "రుణం", "ಸಾಲ", "கடன்",
    ),
    "employment": (
        "mgnrega", "nrega", "employment", "100 days", "yuva", "vishwakarma",
        "artisan", "carpenter", "toolkit", "tool kit", "unemployed", "graduate",
        "ఉపాధి", "విశ్వకర్మ", "मनरेगा", "रोजगार", "विश्वकर्मा", "सौ दिन",
        "ನರೇಗಾ", "ಯುವ", "ಕೆಲಸವಿಲ್ಲದೆ", "வேலை", "வேலைவாய்ப்பு",
    ),
    "bus_transport": (
        "bus", "rtc", "travel", "free bus", "shakti", "vidiyal",
        "బస్సు", "ಬಸ್", "ಪ್ರಯಾಣ", "பேருந்து", "बस",
    ),
    "food_ration": (
        "rice", "ration", "anna bhagya", "food", "ಅಕ್ಕಿ", "రేషన్", "राशन", "அரிசி",
    ),
    "sc_st": (
        "dalit", "sc", "st", "scheduled", "ambedkar", "tahdco", "borewell", "ganga kalyana",
        "దళిత", "ఎస్సీ", "दलित", "अनुसूचित", "ದಲಿತ", "ಎಸ್‌ಸಿ", "ಕೊಳವೆ ಬಾವಿ", "பட்டியலின",
    ),
    "disability": (
        "disability", "divyang", "udid", "wheelchair", "prosthetic", "artificial limb",
        "దివ్యాంగ", "दिव्यांग", "व्हीलचेयर", "कृत्रिम अंग", "ಅಂಗವಿಕಲ", "மாற்றுத்திறனாளி",
    ),
    "solar": (
        "solar", "kusum", "pump", "సోలార్", "కుసుమ్", "सोलर", "धूप", "पंप", "कुसुम", "ಸೌರ", "சூரிய",
    ),
    "insurance": (
        "insurance", "bima", "life cover", "accidental", "death", "బీమా", "చనిపోతే", "बीमा", "मुआवजा", "ವಿಮೆ",
    ),
    "telangana": ("telangana", "dharani", "meeseva", "తెలంగాణ", "तेलंगाना", "ತೆಲಂಗಾಣ", "தெலங்கானா"),
    "karnataka": ("karnataka", "seva sindhu", "కర్ణాటక", "कर्नाटक", "ಕರ್ನಾಟಕ", "கர்நாடகா"),
    "tamil_nadu": ("tamil nadu", "kalaignar", "తమిళనాడు", "तमिलनाडु", "ತಮಿಳುನಾಡು", "தமிழ்நாடு", "கலைஞர்"),
    "andhra": ("andhra", "annadata", "talliki", "ఆంధ్రప్రదేశ్", "అన్నదాత", "తల్లికి", "आंध्र", "अन्नदाता"),
}

STATE_CONCEPT_KEYS: Dict[str, str] = {
    "Telangana": "telangana",
    "Karnataka": "karnataka",
    "Tamil Nadu": "tamil_nadu",
    "Andhra Pradesh": "andhra",
}


def _char_ngrams(text: str, n: int = 3) -> Counter[str]:
    clean = " ".join(tokenize(text))
    if len(clean) < n:
        return Counter({clean: 1.0}) if clean else Counter()
    return Counter(clean[i : i + n] for i in range(len(clean) - n + 1))


def concept_vector(text: str) -> Dict[str, float]:
    """Build a cross-lingual concept weight vector across Indic welfare terminology."""
    lower = (text or "").lower()
    vec: Dict[str, float] = {}
    for concept, triggers in CROSS_LINGUAL_CONCEPTS.items():
        hits = sum(1 for t in triggers if t in lower)
        if hits > 0:
            vec[concept] = 1.0 + math.log(hits)
    return vec


def cosine_sparse(a: Dict[str, float], b: Dict[str, float]) -> float:
    """Cosine similarity between two sparse dictionaries."""
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    if dot == 0.0:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / max(na * nb, 1e-9)


def _dot_dense(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


# Private aliases for internal callers
_concept_vector = concept_vector
_cosine = cosine_sparse


class ConceptVectorCharNgramEncoder:
    """Concept-vector + char-ngram cross-lingual encoder with optional CPU E5 dense upgrade."""

    def __init__(self, schemes: List[Dict[str, Any]], use_dense_e5: bool = False) -> None:
        self.schemes = schemes
        self.use_dense_e5 = use_dense_e5
        self.dense_e5_active = False
        self.dense_e5_model_name: Optional[str] = None
        self._e5_model: Any = None
        self._e5_doc_vecs: Optional[List[List[float]]] = None

        self.ngrams = [_char_ngrams(scheme_to_text(s)) for s in schemes]
        self.concepts = [concept_vector(scheme_to_text(s)) for s in schemes]

        if use_dense_e5:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                self._e5_model = SentenceTransformer(DENSE_E5_MODEL_NAME, device="cpu")
                passages = [f"passage: {scheme_to_text(s)}" for s in schemes]
                embs = self._e5_model.encode(passages, normalize_embeddings=True, show_progress_bar=False)
                self._e5_doc_vecs = [vec.tolist() for vec in embs]
                self.dense_e5_active = True
                self.dense_e5_model_name = DENSE_E5_MODEL_NAME
            except Exception:
                self.dense_e5_active = False
                self._e5_model = None
                self._e5_doc_vecs = None

    def search(
        self,
        query: str,
        top_k: int = 5,
        state: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[Tuple[Dict[str, Any], float]]:
        q_ng = _char_ngrams(query)
        q_con = concept_vector(query)
        q_e5: Optional[List[float]] = None
        if self.dense_e5_active and self._e5_model is not None:
            q_e5 = self._e5_model.encode(
                [f"query: {query}"], normalize_embeddings=True, show_progress_bar=False
            )[0].tolist()

        scored: List[Tuple[int, float]] = []
        for idx, s in enumerate(self.schemes):
            if state and s["state"] not in (state, "All India"):
                continue
            if category and s["category"].lower() != category.lower():
                continue
            ng_sim = cosine_sparse(q_ng, self.ngrams[idx])
            con_sim = cosine_sparse(q_con, self.concepts[idx])
            if q_e5 is not None and self._e5_doc_vecs is not None:
                e5_sim = max(0.0, _dot_dense(q_e5, self._e5_doc_vecs[idx]))
                score = 0.50 * e5_sim + 0.25 * ng_sim + 0.25 * con_sim
            else:
                score = 0.55 * ng_sim + 0.45 * con_sim
            scored.append((idx, score))
        scored.sort(key=lambda item: (-item[1], self.schemes[item[0]]["scheme_id"]))
        return [(self.schemes[idx], round(sc, 4)) for idx, sc in scored[:top_k]]


# Backward-compatible alias (NOT neural BGE-M3 unless weights are explicitly loaded)
BGEM3HybridEncoder = ConceptVectorCharNgramEncoder
