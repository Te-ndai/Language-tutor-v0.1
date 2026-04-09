"""
Knowledge Hub lexicon commands (PURE/CPU, journaled).
State is rebuilt from journal events on boot.
"""

from typing import Dict, List, Optional, Any
from runtime.journal import append_event, replay
from runtime.kernel import now_tick

_lexicon: Dict[str, Dict[str, Any]] = {}
_concept_graph: Dict[str, List[str]] = {}
_initialized = False

def _rebuild_from_journal():
    global _lexicon, _concept_graph, _initialized
    _lexicon.clear()
    _concept_graph.clear()
    for event in replay():
        etype = event.get("type")
        if etype == "WORD_LEARNED":
            word = event["word"]
            meaning = event["meaning"]
            if word not in _lexicon:
                _lexicon[word] = {"word": word, "meanings": []}
            _lexicon[word]["meanings"].append(meaning)
        elif etype == "MEANING_ADDED":
            word = event["word"]
            meaning = event["meaning"]
            if word not in _lexicon:
                _lexicon[word] = {"word": word, "meanings": []}
            _lexicon[word]["meanings"].append(meaning)
        elif etype == "CONCEPT_LINKED":
            concept_a = event["concept_a"]
            concept_b = event["concept_b"]
            if concept_a not in _concept_graph:
                _concept_graph[concept_a] = []
            if concept_b not in _concept_graph[concept_a]:
                _concept_graph[concept_a].append(concept_b)
            if concept_b not in _concept_graph:
                _concept_graph[concept_b] = []
            if concept_a not in _concept_graph[concept_b]:
                _concept_graph[concept_b].append(concept_a)
    _initialized = True

def _ensure_initialized():
    if not _initialized:
        _rebuild_from_journal()

def lookup(word: str) -> Optional[Dict[str, Any]]:
    _ensure_initialized()
    entry = _lexicon.get(word)
    if entry and entry["meanings"]:
        # Return entry with meanings sorted by confidence (desc) and recency
        sorted_meanings = sorted(entry["meanings"], key=lambda m: (m.get("confidence", 0), m.get("learned_at_tick", 0)), reverse=True)
        return {"word": word, "meanings": sorted_meanings}
    return entry

def add(word: str, meaning: Dict[str, Any], source: str = "user") -> None:
    _ensure_initialized()
    meaning_entry = {
        "definition": meaning.get("definition", ""),
        "confidence": meaning.get("confidence", 1.0),
        "source": source,
        "learned_at_tick": now_tick()
    }
    if word not in _lexicon:
        _lexicon[word] = {"word": word, "meanings": []}
    # If user-taught, remove any hypothesis entries for this word
    if source == "user":
        _lexicon[word]["meanings"] = [m for m in _lexicon[word]["meanings"] if m.get("source") != "hypothesis"]
    _lexicon[word]["meanings"].append(meaning_entry)
    append_event({
        "type": "WORD_LEARNED",
        "word": word,
        "meaning": meaning_entry,
        "tick": now_tick()
    })

def link(concept_a: str, concept_b: str) -> None:
    _ensure_initialized()
    if concept_a not in _concept_graph:
        _concept_graph[concept_a] = []
    if concept_b not in _concept_graph[concept_a]:
        _concept_graph[concept_a].append(concept_b)
    if concept_b not in _concept_graph:
        _concept_graph[concept_b] = []
    if concept_a not in _concept_graph[concept_b]:
        _concept_graph[concept_b].append(concept_a)
    append_event({
        "type": "CONCEPT_LINKED",
        "concept_a": concept_a,
        "concept_b": concept_b,
        "tick": now_tick()
    })

def resolve(phrase: str) -> Dict[str, Any]:
    _ensure_initialized()
    words = phrase.split()
    if not words:
        return {"definition": "", "confidence": 0.0}
    entry = lookup(words[0])
    if entry and entry["meanings"]:
        return entry["meanings"][0]
    return {"definition": "", "confidence": 0.0}

def get_concept_neighbors(concept_id: str) -> List[str]:
    _ensure_initialized()
    return _concept_graph.get(concept_id, [])

def is_initialized() -> bool:
    return _initialized
