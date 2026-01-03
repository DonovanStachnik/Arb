"""
Event Matcher
Uses fuzzy matching to identify identical events across platforms
"""

from typing import List, Dict, Any, Tuple
from rapidfuzz import fuzz
from src.matching.market_parser import MarketParser
from src.utils.logger import get_logger


class EventMatcher:
    """Match events across Kalshi and Polymarket using fuzzy matching"""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize event matcher

        Args:
            config: Matching configuration
        """
        self.config = config
        self.logger = get_logger('EventMatcher')
        self.parser = MarketParser()

        # Thresholds
        self.text_threshold = config.get('text_similarity_threshold', 0.85)
        self.structural_threshold = config.get('structural_similarity_threshold', 0.80)
        self.min_confidence = config.get('min_match_confidence', 0.90)
        self.auto_accept = config.get('auto_accept_threshold', 0.95)

    def find_matches(
        self,
        kalshi_markets: List[Dict[str, Any]],
        polymarket_markets: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Find matching events across both platforms

        Args:
            kalshi_markets: List of Kalshi markets
            polymarket_markets: List of Polymarket markets

        Returns:
            List of matches with confidence scores
        """
        self.logger.info(f"Matching {len(kalshi_markets)} Kalshi markets with {len(polymarket_markets)} Polymarket markets...")

        matches = []

        for k_market in kalshi_markets:
            # Parse Kalshi market
            k_parsed = self.parser.parse_market(k_market)

            best_match = None
            best_score = 0

            for p_market in polymarket_markets:
                # Filter by category first
                if not self._category_match(k_market, p_market):
                    continue

                # Parse Polymarket market
                p_parsed = self.parser.parse_market(p_market)

                # Calculate similarity
                similarity = self._calculate_similarity(k_market, p_market, k_parsed, p_parsed)

                if similarity > best_score:
                    best_score = similarity
                    best_match = {
                        'kalshi_market': k_market,
                        'polymarket_market': p_market,
                        'kalshi_parsed': k_parsed,
                        'polymarket_parsed': p_parsed,
                        'confidence': similarity,
                        'confidence_level': self._get_confidence_level(similarity)
                    }

            # Add match if it meets minimum threshold
            if best_match and best_score >= self.min_confidence:
                matches.append(best_match)
                self.logger.debug(
                    f"Match found: {k_market['event_name'][:50]} <-> "
                    f"{best_match['polymarket_market']['event_name'][:50]} "
                    f"(confidence: {best_score:.2f})"
                )

        self.logger.info(f"Found {len(matches)} matches")
        return matches

    def _category_match(self, market1: Dict[str, Any], market2: Dict[str, Any]) -> bool:
        """
        Check if two markets are in the same category

        Args:
            market1: First market
            market2: Second market

        Returns:
            True if categories match
        """
        cat1 = market1.get('category', '').lower()
        cat2 = market2.get('category', '').lower()

        # Direct category match
        if cat1 == cat2 and cat1 != 'unknown':
            return True

        # Check subcategories
        subcat1 = market1.get('subcategory', '').lower()
        subcat2 = market2.get('subcategory', '').lower()

        if subcat1 and subcat2 and subcat1 == subcat2:
            return True

        # If one is unknown, be more lenient
        if cat1 == 'unknown' or cat2 == 'unknown':
            return True

        return False

    def _calculate_similarity(
        self,
        market1: Dict[str, Any],
        market2: Dict[str, Any],
        parsed1: Dict[str, Any],
        parsed2: Dict[str, Any]
    ) -> float:
        """
        Calculate overall similarity between two markets

        Args:
            market1: First market
            market2: Second market
            parsed1: Parsed data for market1
            parsed2: Parsed data for market2

        Returns:
            Similarity score (0-1)
        """
        # Text similarity
        text_score = self._calculate_text_similarity(
            market1['event_name'],
            market2['event_name']
        )

        # Structural similarity
        structural_score = self._calculate_structural_similarity(parsed1, parsed2)

        # Outcome alignment
        outcome_score = self._calculate_outcome_alignment(market1, market2)

        # Weighted average
        total_score = (
            text_score * 0.5 +
            structural_score * 0.4 +
            outcome_score * 0.1
        )

        return total_score

    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate text similarity using multiple fuzzy matching algorithms

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score (0-1)
        """
        # Basic ratio
        ratio = fuzz.ratio(text1, text2) / 100.0

        # Partial ratio (substring matching)
        partial = fuzz.partial_ratio(text1, text2) / 100.0

        # Token sort ratio (word order independent)
        token_sort = fuzz.token_sort_ratio(text1, text2) / 100.0

        # Weighted average
        score = (ratio * 0.4) + (partial * 0.3) + (token_sort * 0.3)

        return score

    def _calculate_structural_similarity(
        self,
        parsed1: Dict[str, Any],
        parsed2: Dict[str, Any]
    ) -> float:
        """
        Calculate structural similarity based on extracted components

        Args:
            parsed1: Parsed data for first market
            parsed2: Parsed data for second market

        Returns:
            Similarity score (0-1)
        """
        score = 0.0
        weights = {
            'sport': 0.3,
            'teams': 0.4,
            'bet_type': 0.2,
            'value': 0.1
        }

        # Sport match
        sport1 = parsed1['sport'].get('sport', 'unknown')
        sport2 = parsed2['sport'].get('sport', 'unknown')
        if sport1 == sport2 and sport1 != 'unknown':
            score += weights['sport']

        # Team match
        teams1 = set(parsed1['teams'])
        teams2 = set(parsed2['teams'])
        if teams1 and teams2:
            if teams1 == teams2:
                score += weights['teams']
            elif len(teams1 & teams2) > 0:  # Partial overlap
                score += weights['teams'] * 0.5

        # Bet type match
        if parsed1['bet_type'] == parsed2['bet_type'] and parsed1['bet_type'] != 'unknown':
            score += weights['bet_type']

        # Numerical value match
        val1 = parsed1['numerical_values'].get('value')
        val2 = parsed2['numerical_values'].get('value')
        if val1 and val2 and abs(val1 - val2) < 0.5:
            score += weights['value']

        return score

    def _calculate_outcome_alignment(
        self,
        market1: Dict[str, Any],
        market2: Dict[str, Any]
    ) -> float:
        """
        Check if outcomes are properly aligned

        Args:
            market1: First market
            market2: Second market

        Returns:
            Alignment score (0-1)
        """
        outcomes1 = market1.get('outcomes', [])
        outcomes2 = market2.get('outcomes', [])

        # Both should be binary markets
        if len(outcomes1) == 2 and len(outcomes2) == 2:
            # Check if probabilities roughly sum to 1
            prob1_sum = sum(o.get('probability', 0) or 0 for o in outcomes1)
            prob2_sum = sum(o.get('probability', 0) or 0 for o in outcomes2)

            if 0.9 <= prob1_sum <= 1.1 and 0.9 <= prob2_sum <= 1.1:
                return 1.0
            return 0.5

        return 0.0

    def _get_confidence_level(self, score: float) -> str:
        """
        Get confidence level from numerical score

        Args:
            score: Similarity score

        Returns:
            Confidence level string
        """
        if score >= 0.95:
            return 'CERTAIN'
        elif score >= 0.85:
            return 'HIGH'
        elif score >= 0.75:
            return 'MEDIUM'
        else:
            return 'LOW'

    def align_outcomes(
        self,
        kalshi_market: Dict[str, Any],
        poly_market: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Align outcomes between Kalshi and Polymarket

        Args:
            kalshi_market: Kalshi market
            poly_market: Polymarket market

        Returns:
            Dict with aligned outcome information
        """
        # Check if phrasing is inverted
        inverted = self._is_inverted_phrasing(
            kalshi_market['event_name'],
            poly_market['event_name']
        )

        k_outcomes = kalshi_market.get('outcomes', [])
        p_outcomes = poly_market.get('outcomes', [])

        if len(k_outcomes) == 2 and len(p_outcomes) == 2:
            if inverted:
                # Swap Polymarket outcomes
                return {
                    'kalshi_yes': k_outcomes[0],
                    'kalshi_no': k_outcomes[1],
                    'poly_yes': p_outcomes[1],  # Inverted
                    'poly_no': p_outcomes[0],   # Inverted
                    'inverted': True
                }
            else:
                return {
                    'kalshi_yes': k_outcomes[0],
                    'kalshi_no': k_outcomes[1],
                    'poly_yes': p_outcomes[0],
                    'poly_no': p_outcomes[1],
                    'inverted': False
                }

        return None

    def _is_inverted_phrasing(self, text1: str, text2: str) -> bool:
        """
        Check if two questions have inverted phrasing

        Args:
            text1: First question
            text2: Second question

        Returns:
            True if phrasing is inverted
        """
        # Look for negation patterns
        negation_words = ['not', "won't", 'lose', 'fail', 'defeat']

        text1_lower = text1.lower()
        text2_lower = text2.lower()

        text1_has_negation = any(word in text1_lower for word in negation_words)
        text2_has_negation = any(word in text2_lower for word in negation_words)

        # If one has negation and the other doesn't, they might be inverted
        return text1_has_negation != text2_has_negation
