"""
Arbitrage Validator
Validates arbitrage opportunities to filter false positives
"""

from typing import Dict, Any, Tuple
from datetime import datetime, timezone
from src.utils.logger import get_logger


class ArbitrageValidator:
    """Validate arbitrage opportunities with quality checks"""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize arbitrage validator

        Args:
            config: Arbitrage configuration
        """
        self.config = config
        self.logger = get_logger('ArbitrageValidator')

        self.min_profit_dollars = config.get('min_profit_dollars', 10)
        self.min_roi_percent = config.get('min_roi_percent', 1.0)
        self.max_price_staleness = config.get('max_price_staleness_seconds', 60)
        self.min_liquidity_multiple = config.get('min_liquidity_multiple', 2)
        self.max_spread = config.get('max_spread_percent', 5) / 100.0

    def validate_arbitrage(self, arb: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run all validation checks on an arbitrage opportunity

        Args:
            arb: Arbitrage opportunity dict

        Returns:
            Validation result with detailed checks
        """
        checks = {}
        is_valid = True

        # 1. Liquidity check
        passed, message = self._check_liquidity(arb)
        checks['liquidity'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # 2. Price freshness check
        passed, message = self._check_price_freshness(arb)
        checks['price_freshness'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # 3. Spread check
        passed, message = self._check_spread(arb)
        checks['spread'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # 4. Profit threshold check
        passed, message = self._check_profit_threshold(arb)
        checks['profit_threshold'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # 5. Time until close check
        passed, message = self._check_time_remaining(arb)
        checks['time_remaining'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # 6. Sanity check on ROI
        passed, message = self._check_roi_sanity(arb)
        checks['roi_sanity'] = {'passed': passed, 'message': message}
        if not passed:
            is_valid = False

        # Calculate quality score
        quality_score = sum(1 for c in checks.values() if c['passed']) / len(checks)

        return {
            'is_valid': is_valid,
            'checks': checks,
            'quality_score': quality_score
        }

    def _check_liquidity(self, arb: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if markets have sufficient liquidity

        Args:
            arb: Arbitrage opportunity

        Returns:
            (passed, message) tuple
        """
        required_stake_a = arb.get('stake_a', 0)
        required_stake_b = arb.get('stake_b', 0)

        volume_a = arb.get('volume_a', 0)
        volume_b = arb.get('volume_b', 0)

        min_volume_a = required_stake_a * self.min_liquidity_multiple
        min_volume_b = required_stake_b * self.min_liquidity_multiple

        if volume_a < min_volume_a:
            return False, f"Insufficient liquidity on {arb['platform_a']} (need ${min_volume_a:.0f}, have ${volume_a:.0f})"

        if volume_b < min_volume_b:
            return False, f"Insufficient liquidity on {arb['platform_b']} (need ${min_volume_b:.0f}, have ${volume_b:.0f})"

        return True, "OK"

    def _check_price_freshness(self, arb: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if prices are fresh

        Args:
            arb: Arbitrage opportunity

        Returns:
            (passed, message) tuple
        """
        market_a = arb.get('market_a', {})
        market_b = arb.get('market_b', {})

        last_update_a = market_a.get('last_updated')
        last_update_b = market_b.get('last_updated')

        now = datetime.now(timezone.utc)

        if last_update_a:
            try:
                update_time_a = datetime.fromisoformat(last_update_a.replace('Z', '+00:00'))
                age_a = (now - update_time_a).total_seconds()

                if age_a > self.max_price_staleness:
                    return False, f"{arb['platform_a']} price stale ({age_a:.0f}s old)"
            except Exception:
                pass

        if last_update_b:
            try:
                update_time_b = datetime.fromisoformat(last_update_b.replace('Z', '+00:00'))
                age_b = (now - update_time_b).total_seconds()

                if age_b > self.max_price_staleness:
                    return False, f"{arb['platform_b']} price stale ({age_b:.0f}s old)"
            except Exception:
                pass

        return True, "OK"

    def _check_spread(self, arb: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if bid-ask spreads are reasonable

        Args:
            arb: Arbitrage opportunity

        Returns:
            (passed, message) tuple
        """
        market_a = arb.get('market_a', {})
        market_b = arb.get('market_b', {})

        # Check spread for market A
        for outcome in market_a.get('outcomes', []):
            bid = outcome.get('best_bid')
            ask = outcome.get('best_ask')
            if bid and ask:
                spread = ask - bid
                if spread > self.max_spread:
                    return False, f"{arb['platform_a']} spread too wide ({spread*100:.1f}%)"

        # Check spread for market B
        for outcome in market_b.get('outcomes', []):
            bid = outcome.get('best_bid')
            ask = outcome.get('best_ask')
            if bid and ask:
                spread = ask - bid
                if spread > self.max_spread:
                    return False, f"{arb['platform_b']} spread too wide ({spread*100:.1f}%)"

        return True, "OK"

    def _check_profit_threshold(self, arb: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if profit meets minimum thresholds

        Args:
            arb: Arbitrage opportunity

        Returns:
            (passed, message) tuple
        """
        profit = arb.get('expected_profit', 0)
        roi = arb.get('roi_percent', 0)

        if profit < self.min_profit_dollars:
            return False, f"Profit too small (${profit:.2f} < ${self.min_profit_dollars})"

        if roi < self.min_roi_percent:
            return False, f"ROI too low ({roi:.2f}% < {self.min_roi_percent}%)"

        return True, "OK"

    def _check_time_remaining(self, arb: Dict[str, Any], min_hours: float = 1.0) -> Tuple[bool, str]:
        """
        Check if there's enough time before market closes

        Args:
            arb: Arbitrage opportunity
            min_hours: Minimum hours required

        Returns:
            (passed, message) tuple
        """
        market_a = arb.get('market_a', {})
        market_b = arb.get('market_b', {})

        close_time_a = market_a.get('close_time')
        close_time_b = market_b.get('close_time')

        now = datetime.now(timezone.utc)

        min_close_time = None

        if close_time_a:
            try:
                close_a = datetime.fromisoformat(close_time_a.replace('Z', '+00:00'))
                min_close_time = close_a
            except Exception:
                pass

        if close_time_b:
            try:
                close_b = datetime.fromisoformat(close_time_b.replace('Z', '+00:00'))
                if min_close_time is None or close_b < min_close_time:
                    min_close_time = close_b
            except Exception:
                pass

        if min_close_time:
            hours_remaining = (min_close_time - now).total_seconds() / 3600

            if hours_remaining < min_hours:
                return False, f"Only {hours_remaining:.1f}h until close"

        return True, "OK"

    def _check_roi_sanity(self, arb: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Sanity check on ROI (flag suspiciously high returns)

        Args:
            arb: Arbitrage opportunity

        Returns:
            (passed, message) tuple
        """
        roi = arb.get('roi_percent', 0)
        max_roi = self.config.get('max_roi_percent', 50)

        if roi > max_roi:
            return False, f"ROI suspiciously high ({roi:.2f}% > {max_roi}%)"

        return True, "OK"
