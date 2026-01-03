"""
Kalshi API Client
Handles interaction with Kalshi prediction market API
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from src.api.base_client import BaseAPIClient


class KalshiClient(BaseAPIClient):
    """Client for Kalshi API"""

    def __init__(self, email: str = None, password: str = None, base_url: str = "https://trading-api.kalshi.com", rate_limit: float = 1.0):
        """
        Initialize Kalshi API client

        Args:
            email: Kalshi account email
            password: Kalshi account password
            base_url: API base URL
            rate_limit: Requests per second
        """
        super().__init__(base_url, rate_limit)
        self.email = email
        self.password = password
        self.auth_token = None
        self.token_expiry = None

        # Authenticate if credentials provided
        if email and password:
            self.authenticate()

    def authenticate(self) -> bool:
        """
        Authenticate with Kalshi and get auth token

        Returns:
            True if authentication successful
        """
        self.logger.info("Authenticating with Kalshi...")

        response = self.make_request(
            method='POST',
            endpoint='/trade-api/v2/login',
            json={
                'email': self.email,
                'password': self.password
            }
        )

        if response and response.status_code == 200:
            data = self.parse_response(response)
            if data and 'token' in data:
                self.auth_token = data['token']
                # Token expires after 24 hours
                self.token_expiry = datetime.now(timezone.utc).timestamp() + 86400
                self.logger.info("Kalshi authentication successful")
                return True

        self.logger.error("Kalshi authentication failed")
        return False

    def _get_auth_headers(self) -> Dict[str, str]:
        """
        Get headers with authentication token

        Returns:
            Headers dict with auth token
        """
        if not self.auth_token:
            return {}

        # Check if token expired
        if self.token_expiry and datetime.now(timezone.utc).timestamp() > self.token_expiry:
            self.logger.info("Auth token expired, re-authenticating...")
            self.authenticate()

        return {'Authorization': f'Bearer {self.auth_token}'}

    def get_all_markets(self, status: str = 'open', limit: int = 1000) -> List[Dict[str, Any]]:
        """
        Get all active markets from Kalshi

        Args:
            status: Market status filter ('open', 'closed', etc.)
            limit: Maximum number of markets to fetch

        Returns:
            List of normalized market dictionaries
        """
        self.logger.info(f"Fetching Kalshi markets (status={status}, limit={limit})...")

        all_markets = []
        cursor = None

        while True:
            params = {
                'status': status,
                'limit': min(limit - len(all_markets), 1000)
            }
            if cursor:
                params['cursor'] = cursor

            response = self.make_request(
                method='GET',
                endpoint='/trade-api/v2/markets',
                params=params,
                headers=self._get_auth_headers()
            )

            if not response or response.status_code != 200:
                break

            data = self.parse_response(response)
            if not data or 'markets' not in data:
                break

            # Normalize and add markets
            for market in data['markets']:
                normalized = self._normalize_market(market)
                if normalized:
                    all_markets.append(normalized)

            # Check pagination
            if 'cursor' in data and data['cursor'] and len(all_markets) < limit:
                cursor = data['cursor']
            else:
                break

        self.logger.info(f"Fetched {len(all_markets)} Kalshi markets")
        return all_markets

    def get_market_details(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information for a specific market

        Args:
            ticker: Market ticker symbol

        Returns:
            Normalized market dictionary or None
        """
        response = self.make_request(
            method='GET',
            endpoint=f'/trade-api/v2/markets/{ticker}',
            headers=self._get_auth_headers()
        )

        if response and response.status_code == 200:
            data = self.parse_response(response)
            if data and 'market' in data:
                return self._normalize_market(data['market'])

        return None

    def get_orderbook(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Get order book for a specific market

        Args:
            ticker: Market ticker symbol

        Returns:
            Order book data
        """
        response = self.make_request(
            method='GET',
            endpoint=f'/trade-api/v2/markets/{ticker}/orderbook',
            headers=self._get_auth_headers()
        )

        if response and response.status_code == 200:
            return self.parse_response(response)

        return None

    def _normalize_market(self, market: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Convert Kalshi market format to standardized format

        Args:
            market: Raw market data from Kalshi

        Returns:
            Normalized market dictionary
        """
        try:
            # Extract basic info
            ticker = market.get('ticker', '')
            title = market.get('title', '')
            subtitle = market.get('subtitle', '')

            # Combine title and subtitle for full event name
            event_name = f"{title}: {subtitle}" if subtitle else title

            # Extract category info
            category = market.get('category', 'unknown')
            subcategory = market.get('sub_category', '')

            # Kalshi prices are in cents (0-100), convert to decimal (0-1)
            yes_bid = market.get('yes_bid', 0) / 100.0 if market.get('yes_bid') else None
            yes_ask = market.get('yes_ask', 0) / 100.0 if market.get('yes_ask') else None
            no_bid = market.get('no_bid', 0) / 100.0 if market.get('no_bid') else None
            no_ask = market.get('no_ask', 0) / 100.0 if market.get('no_ask') else None

            # Calculate probabilities from mid-price
            yes_prob = ((yes_bid + yes_ask) / 2.0) if (yes_bid and yes_ask) else None
            no_prob = ((no_bid + no_ask) / 2.0) if (no_bid and no_ask) else None

            # Volume
            volume = market.get('volume', 0)

            # Close time
            close_time = market.get('close_time', '')

            # Check if live market
            is_live = market.get('status', '') == 'active'

            return {
                'platform': 'kalshi',
                'market_id': ticker,
                'event_name': event_name,
                'category': category.lower() if category else 'unknown',
                'subcategory': subcategory.lower() if subcategory else '',
                'outcomes': [
                    {
                        'name': 'Yes',
                        'probability': yes_prob,
                        'best_bid': yes_bid,
                        'best_ask': yes_ask,
                        'volume': volume
                    },
                    {
                        'name': 'No',
                        'probability': no_prob,
                        'best_bid': no_bid,
                        'best_ask': no_ask,
                        'volume': volume
                    }
                ],
                'close_time': close_time,
                'last_updated': datetime.now(timezone.utc).isoformat(),
                'is_live': is_live,
                'raw_data': market  # Store raw data for debugging
            }

        except Exception as e:
            self.logger.error(f"Error normalizing Kalshi market: {str(e)}")
            return None
