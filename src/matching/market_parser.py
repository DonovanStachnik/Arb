"""
Market Parser
Extracts structured information from market descriptions
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from src.utils.logger import get_logger


class MarketParser:
    """Parse market descriptions to extract sports, teams, and bet types"""

    def __init__(self):
        """Initialize market parser with regex patterns"""
        self.logger = get_logger('MarketParser')

        # Sport detection patterns
        self.SPORT_PATTERNS = {
            'basketball': r'(NBA|basketball|Lakers|Warriors|Celtics|Bucks|Heat|Nets|76ers|Mavericks|Nuggets|Suns)',
            'football': r'(NFL|football|Chiefs|49ers|Bills|Eagles|Cowboys|Packers|Patriots|Rams)',
            'baseball': r'(MLB|baseball|Yankees|Dodgers|Red\s+Sox|Astros|Braves|Mets)',
            'soccer': r'(soccer|football|Premier\s+League|Champions\s+League|La\s+Liga|Serie\s+A)',
            'mma': r'(UFC|MMA|fight|fighter)',
        }

        # Bet type patterns
        self.BET_TYPE_PATTERNS = {
            'moneyline': r'(win|defeat|beat|victory|to\s+win|will\s+win)',
            'spread': r'(cover|spread|by\s+\d+\.?\d*\s+points?)',
            'total': r'(over|under|total\s+points?|o/u|more\s+than|less\s+than)',
            'prop': r'(score\s+\d+|rush\s+\d+|throw\s+\d+|yards?|touchdowns?)',
        }

        # Team extraction patterns
        self.TEAM_PATTERNS = {
            'vs': r'([A-Za-z\s]+)\s+vs\.?\s+([A-Za-z\s]+)',
            'at': r'([A-Za-z\s]+)\s+@\s+([A-Za-z\s]+)',
            'beat': r'([A-Za-z\s]+)\s+(beat|defeat)\s+([A-Za-z\s]+)',
        }

        # Team name normalization
        self.TEAM_NORMALIZATION = {
            # NBA
            'LA Lakers': 'Lakers',
            'Los Angeles Lakers': 'Lakers',
            'L.A. Lakers': 'Lakers',
            'Golden State': 'Warriors',
            'Golden State Warriors': 'Warriors',
            'GSW': 'Warriors',
            # NFL
            'Kansas City': 'Chiefs',
            'KC Chiefs': 'Chiefs',
            'San Francisco': '49ers',
            'SF 49ers': '49ers',
            # MLB
            'NY Yankees': 'Yankees',
            'New York Yankees': 'Yankees',
            'LA Dodgers': 'Dodgers',
            'Los Angeles Dodgers': 'Dodgers',
        }

    def extract_sport_info(self, market_text: str) -> Dict[str, Any]:
        """
        Identify sport type from market description

        Args:
            market_text: Market title/description

        Returns:
            Dict with sport info
        """
        market_text_lower = market_text.lower()

        for sport, pattern in self.SPORT_PATTERNS.items():
            if re.search(pattern, market_text, re.IGNORECASE):
                return {
                    'sport': sport,
                    'confidence': 'high'
                }

        return {
            'sport': 'unknown',
            'confidence': 'low'
        }

    def extract_teams(self, market_text: str) -> List[str]:
        """
        Extract team names from market description

        Args:
            market_text: Market title/description

        Returns:
            List of team names
        """
        teams = []

        # Try different patterns
        for pattern_name, pattern in self.TEAM_PATTERNS.items():
            match = re.search(pattern, market_text, re.IGNORECASE)
            if match:
                if pattern_name == 'beat':
                    # Pattern has 3 groups: team1, verb, team2
                    teams = [match.group(1).strip(), match.group(3).strip()]
                else:
                    # Pattern has 2 groups: team1, team2
                    teams = [match.group(1).strip(), match.group(2).strip()]
                break

        # Normalize team names
        normalized_teams = []
        for team in teams:
            normalized = self.normalize_team_name(team)
            normalized_teams.append(normalized)

        return normalized_teams

    def normalize_team_name(self, team: str) -> str:
        """
        Normalize team name to standard form

        Args:
            team: Raw team name

        Returns:
            Normalized team name
        """
        team = team.strip()

        # Check if it's in our normalization dict
        if team in self.TEAM_NORMALIZATION:
            return self.TEAM_NORMALIZATION[team]

        # Remove common prefixes
        team = re.sub(r'^(the\s+)', '', team, flags=re.IGNORECASE)

        return team

    def extract_bet_type(self, market_text: str) -> str:
        """
        Identify bet type from market description

        Args:
            market_text: Market title/description

        Returns:
            Bet type string
        """
        market_text_lower = market_text.lower()

        for bet_type, pattern in self.BET_TYPE_PATTERNS.items():
            if re.search(pattern, market_text_lower):
                return bet_type

        return 'unknown'

    def extract_numerical_values(self, market_text: str) -> Dict[str, Optional[float]]:
        """
        Extract numerical values (spreads, totals, etc.)

        Args:
            market_text: Market title/description

        Returns:
            Dict with numerical values
        """
        result = {
            'spread': None,
            'total': None,
            'value': None
        }

        # Extract spread (e.g., "Lakers -5.5")
        spread_match = re.search(r'[-+]?\d+\.?\d*\s*points?', market_text, re.IGNORECASE)
        if spread_match:
            value_match = re.search(r'[-+]?\d+\.?\d*', spread_match.group())
            if value_match:
                result['spread'] = float(value_match.group())

        # Extract total (e.g., "Over 215.5 points")
        total_match = re.search(r'(over|under)\s+(\d+\.?\d*)', market_text, re.IGNORECASE)
        if total_match:
            result['total'] = float(total_match.group(2))

        # Extract any numerical value
        num_match = re.search(r'\d+\.?\d*', market_text)
        if num_match:
            result['value'] = float(num_match.group())

        return result

    def parse_market(self, market: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse full market and extract all structured info

        Args:
            market: Market dictionary

        Returns:
            Dict with parsed information
        """
        event_name = market.get('event_name', '')

        parsed = {
            'original_text': event_name,
            'sport': self.extract_sport_info(event_name),
            'teams': self.extract_teams(event_name),
            'bet_type': self.extract_bet_type(event_name),
            'numerical_values': self.extract_numerical_values(event_name),
            'category': market.get('category', 'unknown'),
            'subcategory': market.get('subcategory', '')
        }

        return parsed
