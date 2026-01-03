"""
Polymarket API Client
Handles interaction with Polymarket GraphQL API
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from src.api.base_client import BaseAPIClient


class PolymarketClient(BaseAPIClient):
    """Client for Polymarket API"""

    def __init__(self, graphql_url: str = "https://gamma-api.polymarket.com/query", rate_limit: float = 2.0):
        """
        Initialize Polymarket API client

        Args:
            graphql_url: GraphQL API endpoint
            rate_limit: Requests per second
        """
        super().__init__(graphql_url, rate_limit)
        self.clob_url = "https://clob.polymarket.com"

    def get_all_markets(self, limit: int = 1000, closed: bool = False) -> List[Dict[str, Any]]:
        """
        Get all active markets from Polymarket

        Args:
            limit: Maximum number of markets to fetch
            closed: Include closed markets

        Returns:
            List of normalized market dictionaries
        """
        self.logger.info(f"Fetching Polymarket markets (limit={limit}, closed={closed})...")

        # GraphQL query for markets
        query = """
        query Markets($limit: Int!, $closed: Boolean!) {
            markets(first: $limit, where: {closed: $closed}) {
                id
                question
                description
                category
                outcomes
                outcomePrices
                volume
                liquidity
                endDate
                closed
                tags
            }
        }
        """

        variables = {
            "limit": limit,
            "closed": closed
        }

        response = self.make_request(
            method='POST',
            endpoint='',
            json={
                'query': query,
                'variables': variables
            }
        )

        all_markets = []

        if response and response.status_code == 200:
            data = self.parse_response(response)
            if data and 'data' in data and 'markets' in data['data']:
                for market in data['data']['markets']:
                    normalized = self._normalize_market(market)
                    if normalized:
                        all_markets.append(normalized)

        self.logger.info(f"Fetched {len(all_markets)} Polymarket markets")
        return all_markets

    def get_market_orderbook(self, market_id: str) -> Optional[Dict[str, Any]]:
        """
        Get order book for a specific market from CLOB API

        Args:
            market_id: Market ID

        Returns:
            Order book data
        """
        # Note: This would require additional implementation
        # for the CLOB (Central Limit Order Book) API
        self.logger.warning("Orderbook fetch not fully implemented for Polymarket")
        return None

    def _normalize_market(self, market: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Convert Polymarket format to standardized format

        Args:
            market: Raw market data from Polymarket

        Returns:
            Normalized market dictionary
        """
        try:
            # Extract basic info
            market_id = market.get('id', '')
            question = market.get('question', '')
            description = market.get('description', '')

            # Use question as event name
            event_name = question

            # Extract category
            category = market.get('category', 'unknown')
            tags = market.get('tags', [])

            # Determine subcategory from tags
            subcategory = ''
            sport_tags = ['basketball', 'nba', 'football', 'nfl', 'mlb', 'soccer', 'mma', 'ufc']
            for tag in tags:
                tag_lower = tag.lower()
                if tag_lower in sport_tags:
                    subcategory = tag_lower
                    break

            # Outcomes
            outcomes = market.get('outcomes', [])
            outcome_prices = market.get('outcomePrices', [])

            # Convert outcome prices from strings to floats
            outcome_prices_float = []
            for price in outcome_prices:
                try:
                    outcome_prices_float.append(float(price))
                except (ValueError, TypeError):
                    outcome_prices_float.append(0.0)

            # Build outcomes list
            normalized_outcomes = []
            for i, outcome_name in enumerate(outcomes):
                price = outcome_prices_float[i] if i < len(outcome_prices_float) else 0.0

                # For binary markets, assume bid/ask spread of ~2%
                spread = 0.02
                best_bid = max(0.0, price - spread / 2)
                best_ask = min(1.0, price + spread / 2)

                normalized_outcomes.append({
                    'name': outcome_name,
                    'probability': price,
                    'best_bid': best_bid,
                    'best_ask': best_ask,
                    'volume': market.get('volume', 0)
                })

            # Volume and liquidity
            volume = float(market.get('volume', 0)) if market.get('volume') else 0
            liquidity = float(market.get('liquidity', 0)) if market.get('liquidity') else 0

            # End date
            end_date = market.get('endDate', '')

            # Check if market is closed
            is_closed = market.get('closed', False)

            return {
                'platform': 'polymarket',
                'market_id': market_id,
                'event_name': event_name,
                'category': self._categorize_market(category, tags),
                'subcategory': subcategory,
                'outcomes': normalized_outcomes,
                'close_time': end_date,
                'last_updated': datetime.now(timezone.utc).isoformat(),
                'is_live': False,  # Polymarket doesn't clearly mark live markets
                'volume': volume,
                'liquidity': liquidity,
                'raw_data': market  # Store raw data for debugging
            }

        except Exception as e:
            self.logger.error(f"Error normalizing Polymarket market: {str(e)}")
            return None

    def _categorize_market(self, category: str, tags: List[str]) -> str:
        """
        Determine market category from category field and tags

        Args:
            category: Market category
            tags: List of tags

        Returns:
            Normalized category string
        """
        # Check tags for sports keywords
        sport_keywords = {
            'basketball': ['basketball', 'nba'],
            'football': ['football', 'nfl'],
            'baseball': ['baseball', 'mlb'],
            'soccer': ['soccer', 'football', 'premier league', 'champions league'],
            'mma': ['mma', 'ufc', 'fight']
        }

        tags_lower = [tag.lower() for tag in tags]

        for sport, keywords in sport_keywords.items():
            for keyword in keywords:
                if keyword in tags_lower or keyword in category.lower():
                    return sport

        # Check if politics
        if 'politics' in category.lower() or 'politics' in tags_lower:
            return 'politics'

        return category.lower() if category else 'unknown'
