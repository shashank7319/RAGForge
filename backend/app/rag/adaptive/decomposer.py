"""
Query Decomposer for Multi-Part and Comparative Inquiries

Breaks complex, multi-entity, or comparative queries into atomic sub-queries
to ensure comprehensive retrieval coverage across all compared entities or facets.
"""

import re

from app.rag.adaptive.analyzer import AnalyzedQuery, QueryIntent


class QueryDecomposer:
    """
    Decomposes multi-part and comparative queries into atomic retrieval queries.
    """

    # Patterns for comparative queries: "Compare X with Y", "Difference between X and Y", "X vs Y"
    VS_PATTERN = re.compile(
        r"^(?:compare\s+)?(.+?)\s+(?:vs\.?|versus|compared\s+(?:to|with))\s+(.+)$",
        re.IGNORECASE,
    )

    DIFF_BETWEEN_PATTERN = re.compile(
        r"^(?:what\s+is\s+the\s+)?(?:difference|distinction)\s+between\s+(.+?)\s+and\s+(.+)$",
        re.IGNORECASE,
    )

    # Conjunction pattern for compound questions: "What is X, and what is Y?"
    MULTI_QUESTION_PATTERN = re.compile(
        r"(?:,\s*and\s+|\s+and\s+also\s+|\s+as\s+well\s+as\s+|;\s*)",
        re.IGNORECASE,
    )

    def decompose(self, analyzed: AnalyzedQuery) -> list[str]:
        """
        Decompose an analyzed query into atomic sub-queries.
        Returns a list of 1 or more sub-queries.
        """
        query = analyzed.clean_query.strip()

        # If not a comparison or multi-part query, return original single query
        if not analyzed.is_comparison and analyzed.primary_intent != QueryIntent.COMPARISON:
            return [query]

        # 1. Match "X vs Y" or "Compare X and/with Y"
        vs_match = self.VS_PATTERN.match(query)
        if vs_match:
            part1 = vs_match.group(1).strip()
            part2 = vs_match.group(2).strip()
            return self._build_balanced_subqueries(part1, part2)

        # 2. Match "difference between X and Y"
        diff_match = self.DIFF_BETWEEN_PATTERN.match(query)
        if diff_match:
            part1 = diff_match.group(1).strip()
            part2 = diff_match.group(2).strip()
            return self._build_balanced_subqueries(part1, part2)

        # 3. Match multi-part questions joined by conjunctions
        parts = self.MULTI_QUESTION_PATTERN.split(query)
        if len(parts) > 1:
            subqueries = [p.strip() for p in parts if len(p.strip()) > 5]
            if len(subqueries) > 1:
                return subqueries

        return [query]

    def _build_balanced_subqueries(self, part1: str, part2: str) -> list[str]:
        """
        Extract shared topic prefix or suffix if present so each sub-query has full context.
        Example: "warranty period in Doc A" vs "Doc B" ->
                 ["warranty period in Doc A", "warranty period in Doc B"]
        """
        clean1 = part1.rstrip("?.,")
        clean2 = part2.rstrip("?.,")

        # Check if part1 has a topic prefix like "the delivery terms of X" vs "Y"
        topic_match = re.match(
            r"^(?:the\s+)?([a-zA-Z\s]+?)\s+(?:in|for|of|under)\s+(.+)$",
            clean1,
            re.IGNORECASE,
        )
        if topic_match:
            topic = topic_match.group(1).strip()
            entity1 = topic_match.group(2).strip()
            # If entity2 is just a name like "Doc B", prepend the topic
            if not re.search(r"\b(?:in|for|of|under)\b", clean2, re.IGNORECASE):
                sub1 = f"{topic} in {entity1}"
                sub2 = f"{topic} in {clean2}"
                return [sub1, sub2]

        return [clean1, clean2]
