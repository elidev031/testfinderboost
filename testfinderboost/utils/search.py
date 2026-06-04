import json
import os
import logging
from typing import List, Dict, Any, Optional, Tuple
from rapidfuzz import fuzz

from config import TESTS_FILE_PATH

logger = logging.getLogger(__name__)

def load_tests() -> List[Dict[str, Any]]:
    """
    Loads test records from the JSON file.
    If the file does not exist or is malformed, returns an empty list.
    """
    if not os.path.exists(TESTS_FILE_PATH):
        logger.warning(f"Tests file not found at: {TESTS_FILE_PATH}. Returning empty list.")
        return []
    
    try:
        with open(TESTS_FILE_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, list):
                return data
            logger.error("Tests file does not contain a valid JSON list.")
            return []
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse tests JSON: {e}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error loading tests: {e}")
        return []

def save_tests(tests: List[Dict[str, Any]]) -> bool:
    """
    Saves test records list back to the JSON file.
    """
    try:
        # Ensure parent directory exists
        os.makedirs(os.path.dirname(TESTS_FILE_PATH), exist_ok=True)
        with open(TESTS_FILE_PATH, "w", encoding="utf-8") as file:
            json.dump(tests, file, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Failed to save tests JSON: {e}")
        return False

def search_best_match(query: str, threshold: float = 60.0, collection: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], float]:
    """
    Searches for the most relevant test using three levels of matching:
    1. Exact Keyword Match: Yields score of 100.
    2. Substring/Question Match: Yields score of 95 if the query is in the question or vice-versa.
    3. Fuzzy Matching (via rapidfuzz): Calculates similarity based on token_set_ratio.
    
    Returns a tuple of (Best Match dict or None, Best Score).
    """
    tests = load_tests()
    if not tests:
        return None, 0.0

    # Filter by collection if specified
    if collection:
        tests = [t for t in tests if t.get("collection") == collection]

    if not tests:
        return None, 0.0

    query_clean = query.strip().lower()
    if not query_clean:
        return None, 0.0

    best_match: Optional[Dict[str, Any]] = None
    best_score: float = 0.0

    for test in tests:
        current_score = 0.0
        
        # Priority 1: Exact keyword match
        keywords = [kw.strip().lower() for kw in test.get("keywords", [])]
        if query_clean in keywords:
            current_score = 100.0
            
        # Priority 2: Direct substring match with question text
        elif test.get("question") and (query_clean in test.get("question", "").lower() or test.get("question", "").lower() in query_clean):
            current_score = 95.0
            
        else:
            # Priority 3: Fuzzy mathcing using token_set_ratio which yields excellent results
            # for different word orderings and multi-word inputs
            q_text = test.get("question", "").lower()
            q_fuzzy = float(fuzz.token_set_ratio(query_clean, q_text))
            
            # Check keywords fuzzy match
            kw_fuzzies = [float(fuzz.token_set_ratio(query_clean, kw)) for kw in keywords]
            kw_fuzzy = max(kw_fuzzies) if kw_fuzzies else 0.0
            
            # Combine or take max fuzzy score
            current_score = max(q_fuzzy, kw_fuzzy)

        # Update best match if current record has higher score
        if current_score > best_score:
            best_score = current_score
            best_match = test

    # Apply threshold to prevent returning irrelevant matches for random messages
    if best_score >= threshold:
        return best_match, best_score
        
    return None, best_score


def load_settings() -> Dict[str, Any]:
    """
    Loads custom application settings (e.g., show_answer_automatically).
    """
    settings_path = os.path.join(os.path.dirname(TESTS_FILE_PATH), "settings.json")
    if os.path.exists(settings_path):
        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logging.getLogger(__name__).error(f"Error reading settings: {e}")
    return {"show_answer_automatically": True}


def save_settings(settings: Dict[str, Any]) -> bool:
    """
    Saves custom application settings.
    """
    settings_path = os.path.join(os.path.dirname(TESTS_FILE_PATH), "settings.json")
    try:
        os.makedirs(os.path.dirname(settings_path), exist_ok=True)
        with open(settings_path, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logging.getLogger(__name__).error(f"Error saving settings: {e}")
        return False

