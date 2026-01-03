"""
Arbitrage Calculator
Calculates arbitrage opportunities and optimal stake amounts
"""

from typing import Dict, Any, Optional, List
from src.utils.logger import get_logger


class ArbitrageCalculator:
    """Calculate arbitrage opportunities and optimal stakes"""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize arbitrage calculator

        Args:
            config: Arbitrage configuration
        """
        self.config = config
        self.logger = get_logger('ArbitrageCalculator')

        self.min_profit_dollars = config.get('min_profit_dollars', 10)
        self.min_roi_percent = config.get('min_roi_percent', 1.0)
        self.default_bankroll = config.get('default_bankroll', 1000)

    def calculate_arbitrage(
        self,
        kalshi_market: Dict[str, Any],
        poly_market: Dict[str, Any],
        bankroll: float = None
    ) -> Optional[Dict[str, Any]]:
        """
        Calculate arbitrage opportunity between two markets

        Args:
            kalshi_market: Kalshi market data
            poly_market: Polymarket market data
            bankroll: Total amount to invest

        Returns:
            Arbitrage calculation or None if no opportunity
        """
        if bankroll is None:
            bankroll = self.default_bankroll

        # Get outcomes
        k_outcomes = kalshi_market.get('outcomes', [])
        p_outcomes = poly_market.get('outcomes', [])

        if len(k_outcomes) != 2 or len(p_outcomes) != 2:
            return None

        # Try different outcome combinations to find arbitrage
        # Try: Kalshi Yes vs Polymarket No
        arb1 = self._calculate_two_outcome_arb(
            kalshi_market,
            poly_market,
            k_outcomes[0],  # Yes
            p_outcomes[1],  # No
            bankroll,
            'Kalshi Yes vs Polymarket No'
        )

        # Try: Kalshi No vs Polymarket Yes
        arb2 = self._calculate_two_outcome_arb(
            kalshi_market,
            poly_market,
            k_outcomes[1],  # No
            p_outcomes[0],  # Yes
            bankroll,
            'Kalshi No vs Polymarket Yes'
        )

        # Return the better arbitrage
        valid_arbs = [a for a in [arb1, arb2] if a and a['is_arb']]

        if not valid_arbs:
            return None

        # Return arb with highest ROI
        best_arb = max(valid_arbs, key=lambda x: x['roi_percent'])
        return best_arb

    def _calculate_two_outcome_arb(
        self,
        market_a: Dict[str, Any],
        market_b: Dict[str, Any],
        outcome_a: Dict[str, Any],
        outcome_b: Dict[str, Any],
        bankroll: float,
        description: str
    ) -> Optional[Dict[str, Any]]:
        """
        Calculate arbitrage for two specific outcomes

        Args:
            market_a: First market
            market_b: Second market
            outcome_a: Outcome from first market
            outcome_b: Outcome from second market
            bankroll: Total investment
            description: Description of the arb combination

        Returns:
            Arbitrage calculation or None
        """
        # Use ask prices (what we pay to buy)
        price_a = outcome_a.get('best_ask')
        price_b = outcome_b.get('best_ask')

        if not price_a or not price_b:
            return None

        # Check if arbitrage exists
        total_implied_prob = price_a + price_b

        if total_implied_prob >= 1.0:
            return {
                'is_arb': False,
                'reason': 'No arbitrage opportunity'
            }

        # Calculate profit margin
        profit_margin = (1.0 / total_implied_prob) - 1.0

        # Calculate optimal stakes
        stake_a = bankroll * (1 / price_a) / ((1 / price_a) + (1 / price_b))
        stake_b = bankroll * (1 / price_b) / ((1 / price_a) + (1 / price_b))

        # Calculate payouts
        payout_a_wins = stake_a / price_a
        payout_b_wins = stake_b / price_b

        # Expected payout (should be equal for both)
        expected_payout = min(payout_a_wins, payout_b_wins)
        expected_profit = expected_payout - bankroll
        roi_percent = (expected_profit / bankroll) * 100

        # Check minimum thresholds
        if expected_profit < self.min_profit_dollars:
            return {
                'is_arb': False,
                'reason': f'Profit too small: ${expected_profit:.2f}'
            }

        if roi_percent < self.min_roi_percent:
            return {
                'is_arb': False,
                'reason': f'ROI too low: {roi_percent:.2f}%'
            }

        return {
            'is_arb': True,
            'description': description,
            'event_name': market_a['event_name'],
            'category': market_a.get('category', 'unknown'),
            'subcategory': market_a.get('subcategory', ''),

            # Platform A details
            'platform_a': market_a['platform'],
            'market_id_a': market_a['market_id'],
            'outcome_a': outcome_a['name'],
            'price_a': price_a,
            'stake_a': round(stake_a, 2),
            'volume_a': market_a.get('volume', 0),

            # Platform B details
            'platform_b': market_b['platform'],
            'market_id_b': market_b['market_id'],
            'outcome_b': outcome_b['name'],
            'price_b': price_b,
            'stake_b': round(stake_b, 2),
            'volume_b': market_b.get('volume', 0),

            # Calculations
            'total_investment': round(bankroll, 2),
            'expected_profit': round(expected_profit, 2),
            'roi_percent': round(roi_percent, 2),
            'expected_payout': round(expected_payout, 2),
            'profit_margin': round(profit_margin * 100, 2),

            # Market references
            'market_a': market_a,
            'market_b': market_b
        }

    def calculate_multi_outcome_arb(
        self,
        outcomes: List[Dict[str, Any]],
        bankroll: float = None
    ) -> Optional[Dict[str, Any]]:
        """
        Calculate arbitrage for markets with more than 2 outcomes

        Args:
            outcomes: List of {platform, outcome_name, probability} dicts
            bankroll: Total investment

        Returns:
            Arbitrage calculation or None
        """
        if bankroll is None:
            bankroll = self.default_bankroll

        # Sum all probabilities
        total_prob = sum(o['probability'] for o in outcomes)

        if total_prob >= 1.0:
            return None  # No arbitrage

        # Calculate stakes proportionally
        stakes = []
        for outcome in outcomes:
            stake = bankroll * (1 / outcome['probability']) / \
                    sum(1 / o['probability'] for o in outcomes)
            stakes.append({
                'platform': outcome['platform'],
                'outcome': outcome['outcome_name'],
                'stake': round(stake, 2),
                'probability': outcome['probability']
            })

        # Calculate expected payout
        expected_payout = min(s['stake'] / s['probability'] for s in stakes)
        profit = expected_payout - bankroll
        roi = (profit / bankroll) * 100

        if profit < self.min_profit_dollars or roi < self.min_roi_percent:
            return None

        return {
            'is_arb': True,
            'type': 'multi_outcome',
            'stakes': stakes,
            'total_investment': round(bankroll, 2),
            'expected_profit': round(profit, 2),
            'roi_percent': round(roi, 2),
            'expected_payout': round(expected_payout, 2)
        }

    def calculate_kelly_stake(
        self,
        probability: float,
        odds: float,
        bankroll: float,
        kelly_fraction: float = 0.25
    ) -> float:
        """
        Calculate optimal stake using Kelly Criterion

        Args:
            probability: True probability of outcome
            odds: Decimal odds being offered
            bankroll: Total bankroll
            kelly_fraction: Fraction of Kelly to use (0.25 = quarter Kelly)

        Returns:
            Optimal stake amount
        """
        # Kelly formula: f* = (bp - q) / b
        # where b = odds - 1, p = probability, q = 1 - p

        b = odds - 1
        p = probability
        q = 1 - p

        kelly_percentage = (b * p - q) / b

        # Apply kelly fraction (fractional Kelly for safety)
        kelly_percentage *= kelly_fraction

        # Ensure non-negative
        kelly_percentage = max(0, kelly_percentage)

        # Calculate stake
        stake = bankroll * kelly_percentage

        return stake
