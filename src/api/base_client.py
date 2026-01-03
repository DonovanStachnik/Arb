"""
Base API Client
Abstract class providing shared functionality for API clients
"""

import requests
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from src.utils.logger import get_logger


class BaseAPIClient(ABC):
    """Base class for API clients with retry logic and rate limiting"""

    def __init__(self, base_url: str, rate_limit: float = 1.0, timeout: int = 10):
        """
        Initialize base API client

        Args:
            base_url: Base URL for the API
            rate_limit: Maximum requests per second
            timeout: Request timeout in seconds
        """
        self.base_url = base_url
        self.rate_limit = rate_limit
        self.timeout = timeout
        self.logger = get_logger(self.__class__.__name__)

        # Rate limiting
        self.last_request_time = None
        self.min_request_interval = 1.0 / rate_limit if rate_limit > 0 else 0

        # Request tracking
        self.request_count = 0
        self.error_count = 0

        # User agents for rotation
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36'
        ]
        self.current_ua_index = 0

    def _get_user_agent(self) -> str:
        """Get next user agent for rotation"""
        ua = self.user_agents[self.current_ua_index]
        self.current_ua_index = (self.current_ua_index + 1) % len(self.user_agents)
        return ua

    def _enforce_rate_limit(self):
        """Enforce rate limiting between requests"""
        if self.last_request_time is None:
            self.last_request_time = time.time()
            return

        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_request_interval:
            sleep_time = self.min_request_interval - elapsed
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        max_retries: int = 3
    ) -> Optional[requests.Response]:
        """
        Make HTTP request with retry logic and error handling

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint
            params: Query parameters
            data: Form data
            json: JSON body
            headers: Request headers
            max_retries: Maximum number of retry attempts

        Returns:
            Response object or None if all retries failed
        """
        url = f"{self.base_url}{endpoint}"

        # Default headers
        default_headers = {
            'User-Agent': self._get_user_agent(),
            'Accept': 'application/json'
        }
        if headers:
            default_headers.update(headers)

        retry_count = 0
        backoff_seconds = 1

        while retry_count <= max_retries:
            try:
                # Enforce rate limit
                self._enforce_rate_limit()

                # Make request
                response = requests.request(
                    method=method,
                    url=url,
                    params=params,
                    data=data,
                    json=json,
                    headers=default_headers,
                    timeout=self.timeout
                )

                self.request_count += 1

                # Handle different status codes
                if response.status_code == 200:
                    self.logger.debug(f"Request successful: {method} {endpoint}")
                    return response

                elif response.status_code == 429:
                    # Rate limited
                    self.logger.warning(f"Rate limited. Waiting {backoff_seconds}s...")
                    time.sleep(backoff_seconds)
                    retry_count += 1
                    backoff_seconds *= 2

                elif response.status_code in [401, 403]:
                    # Authentication error
                    self.logger.error(f"Authentication error: {response.status_code}")
                    self.error_count += 1
                    return None

                elif response.status_code >= 500:
                    # Server error - retry once
                    if retry_count == 0:
                        self.logger.warning(f"Server error: {response.status_code}. Retrying...")
                        time.sleep(backoff_seconds)
                        retry_count += 1
                    else:
                        self.logger.error(f"Server error persists: {response.status_code}")
                        self.error_count += 1
                        return None

                else:
                    # Other error
                    self.logger.error(f"Request failed: {response.status_code} - {response.text}")
                    self.error_count += 1
                    return None

            except requests.exceptions.Timeout:
                self.logger.warning(f"Request timeout. Retry {retry_count + 1}/{max_retries}")
                retry_count += 1
                time.sleep(backoff_seconds)
                backoff_seconds *= 2

            except requests.exceptions.ConnectionError:
                self.logger.warning(f"Connection error. Retry {retry_count + 1}/{max_retries}")
                retry_count += 1
                time.sleep(backoff_seconds)
                backoff_seconds *= 2

            except Exception as e:
                self.logger.error(f"Unexpected error: {str(e)}")
                self.error_count += 1
                return None

        self.logger.error(f"Max retries exceeded for {method} {endpoint}")
        self.error_count += 1
        return None

    def parse_response(self, response: requests.Response) -> Optional[Dict[str, Any]]:
        """
        Parse JSON response

        Args:
            response: Response object

        Returns:
            Parsed JSON data or None if parsing failed
        """
        try:
            return response.json()
        except ValueError as e:
            self.logger.error(f"Failed to parse JSON response: {str(e)}")
            return None

    def get_stats(self) -> Dict[str, Any]:
        """
        Get client statistics

        Returns:
            Dictionary with request stats
        """
        return {
            'total_requests': self.request_count,
            'total_errors': self.error_count,
            'error_rate': self.error_count / self.request_count if self.request_count > 0 else 0
        }

    @abstractmethod
    def get_all_markets(self) -> list:
        """
        Get all active markets (to be implemented by subclasses)

        Returns:
            List of market dictionaries
        """
        pass
