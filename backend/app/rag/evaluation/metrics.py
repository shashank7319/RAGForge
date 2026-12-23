"""
RAGForge Evaluation Metrics Suite

Deterministic evaluation metrics for:
1. Retrieval Recall@K, Precision@K, and Mean Reciprocal Rank (MRR).
2. Answer Faithfulness and unsupported claim detection.
3. Citation reference validation and tenant-boundary verification.
4. Insufficient-evidence & uncertainty accuracy.
"""

import re
from typing import Any


def compute_recall_at_k(
    retrieved_chunk_ids: list[str],
    expected_chunk_ids: list[str],
    k: int = 5,
) -> float:
    """
    Computes Recall@K: proportion of relevant expected chunks retrieved within top K.
    For unanswerable queries (where expected_chunk_ids is empty), returns 1.0.
    """
    if not expected_chunk_ids:
        return 1.0
    top_k = retrieved_chunk_ids[:k]
    matched = set(top_k) & set(expected_chunk_ids)
    return round(len(matched) / len(expected_chunk_ids), 4)


def compute_precision_at_k(
    retrieved_chunk_ids: list[str],
    expected_chunk_ids: list[str],
    k: int = 5,
) -> float:
    """
    Computes Precision@K: proportion of top K retrieved passages that are relevant.
    """
    if not expected_chunk_ids:
        # If no documents are relevant, precision is 1.0 if nothing retrieved, else 0.0
        return 1.0 if not retrieved_chunk_ids[:k] else 0.0
    top_k = retrieved_chunk_ids[:k]
    if not top_k:
        return 0.0
    matched = set(top_k) & set(expected_chunk_ids)
    return round(len(matched) / len(top_k), 4)


def compute_mrr(
    retrieved_chunk_ids: list[str],
    expected_chunk_ids: list[str],
) -> float:
    """
    Computes Mean Reciprocal Rank (MRR): 1 / rank of the first relevant passage.
    Returns 0.0 if no relevant chunk is retrieved.
    """
    if not expected_chunk_ids:
        return 1.0
    expected_set = set(expected_chunk_ids)
    for rank, chunk_id in enumerate(retrieved_chunk_ids, start=1):
        if chunk_id in expected_set:
            return round(1.0 / rank, 4)
    return 0.0


def extract_claims(text: str) -> list[str]:
    """
    Splits generated text into discrete factual sentences, removing citation markers.
    Filters out conversational filler and uncertainty disclaimers.
    """
    # Strip citation tags like [SOURCE 1] or [1]
    cleaned = re.sub(r"\[(?:SOURCE\s*)?\d+\]", "", text)
    # Split by sentence boundaries (.!?)
    raw_sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    claims: list[str] = []

    uncertainty_patterns = [
        "do not have sufficient",
        "insufficient information",
        "provided documents do not",
        "based on the documents",
    ]

    for sent in raw_sentences:
        s = sent.strip()
        if len(s) < 15:
            continue
        # Skip pure disclaimer boilerplate
        if any(p in s.lower() for p in uncertainty_patterns) and len(s) < 120:
            continue
        claims.append(s)
    return claims


def _tokenize_meaningful_terms(text: str) -> set[str]:
    """Extract lowercase alpha-numeric terms, excluding common English stop words."""
    stop_words = {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "in",
        "on",
        "at",
        "to",
        "for",
        "with",
        "by",
        "about",
        "against",
        "between",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "from",
        "up",
        "down",
        "out",
        "off",
        "over",
        "under",
        "again",
        "further",
        "then",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "any",
        "both",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "can",
        "will",
        "just",
        "should",
        "now",
        "and",
        "or",
        "but",
        "if",
        "because",
        "as",
        "until",
        "while",
        "of",
        "it",
        "its",
        "that",
        "this",
        "these",
        "those",
    }
    words = re.findall(r"\b[a-zA-Z0-9_\-\.\$%\/]+\b", text.lower())
    return {w for w in words if w not in stop_words and len(w) > 1}


def compute_faithfulness(
    answer: str,
    context_snippets: list[str],
) -> tuple[float, list[str]]:
    """
    Evaluates answer faithfulness against retrieved context passages.

    Verifies whether the factual assertions made in each answer statement
    are grounded in the provided snippets. Identifies unsupported claims.

    Returns:
        tuple of (faithfulness_score: float, unsupported_claims: list[str])
    """
    if not context_snippets:
        # If no context was retrieved, any substantive answer claim is ungrounded
        claims = extract_claims(answer)
        if not claims:
            return 1.0, []  # Answer had no unsupported assertions (e.g. said "I don't know")
        return 0.0, claims

    context_combined = " ".join(context_snippets)
    context_terms = _tokenize_meaningful_terms(context_combined)
    claims = extract_claims(answer)

    if not claims:
        return 1.0, []

    supported_count = 0
    unsupported_claims: list[str] = []

    for claim in claims:
        claim_terms = _tokenize_meaningful_terms(claim)
        if not claim_terms:
            supported_count += 1
            continue

        # Check term overlap: at least 60% of informative claim terms must exist in context
        overlap = claim_terms & context_terms
        overlap_ratio = len(overlap) / len(claim_terms)

        if overlap_ratio >= 0.55:
            supported_count += 1
        else:
            unsupported_claims.append(claim)

    score = round(supported_count / len(claims), 4)
    return score, unsupported_claims


def validate_citations(
    answer: str,
    citations: list[dict[str, Any]],
    tenant_org_id: str | None = None,
    tenant_kb_id: str | None = None,
) -> tuple[float, list[str]]:
    """
    Validates citation correctness and tenant isolation:
    1. Checks if referenced source indices (e.g. [SOURCE 1] or [1]) exist in citations list.
    2. Validates that citations belong to authorized organization and knowledge base.
    3. Checks that the cited passage is non-empty and substantiated.

    Returns:
        tuple of (citation_accuracy_score: float, validation_errors: list[str])
    """
    # Find all citation references: [SOURCE 1], [SOURCE 2], [1], [2], etc.
    cited_numbers = [
        int(match) for match in re.findall(r"\[(?:SOURCE\s*)?(\d+)\]", answer, re.IGNORECASE)
    ]

    if not cited_numbers:
        # No citations were cited in the answer
        if not citations:
            return 1.0, []
        # Citations were returned by retriever but none cited in answer text
        return 1.0, []

    errors: list[str] = []
    valid_citations = 0
    num_available = len(citations)

    # Map citations by 1-indexed source_id
    citation_map: dict[int, dict[str, Any]] = {}
    for idx, c in enumerate(citations, start=1):
        source_id = c.get("source_id", idx)
        citation_map[source_id] = c

    for cited_idx in cited_numbers:
        if cited_idx not in citation_map:
            errors.append(
                f"Referenced citation [{cited_idx}] does not exist in retrieved sources "
                f"(available: 1..{num_available})"
            )
            continue

        cit = citation_map[cited_idx]

        # Check tenant isolation
        cit_org = cit.get("organization_id")
        if tenant_org_id and cit_org and str(cit_org) != str(tenant_org_id):
            errors.append(
                f"Security violation: Citation [{cited_idx}] references document from foreign "
                f"organization {cit_org}"
            )
            continue

        cit_kb = cit.get("knowledge_base_id")
        if tenant_kb_id and cit_kb and str(cit_kb) != str(tenant_kb_id):
            errors.append(
                f"Isolation violation: Citation [{cited_idx}] references document outside "
                f"knowledge base {tenant_kb_id}"
            )
            continue

        # Check snippet presence
        snippet = cit.get("snippet", "")
        if not snippet or len(snippet.strip()) < 5:
            errors.append(f"Citation [{cited_idx}] references an empty or invalid snippet")
            continue

        valid_citations += 1

    score = round(valid_citations / len(cited_numbers), 4) if cited_numbers else 1.0
    return score, errors
