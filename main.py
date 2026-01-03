#!/usr/bin/env python3
"""
Arbitrage Scanner - Main Execution Script
Scans Kalshi and Polymarket for arbitrage opportunities
"""

import time
import signal
import sys
import os
from datetime import datetime
from typing import Dict, Any, Set
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our modules
from src.api.kalshi_client import KalshiClient
from src.api.polymarket_client import PolymarketClient
from src.matching.event_matcher import EventMatcher
from src.arbitrage.calculator import ArbitrageCalculator
from src.arbitrage.validator import ArbitrageValidator
from src.alerts.discord_alert import DiscordAlertService
from src.alerts.console_alert import ConsoleAlertService
from src.database.db_manager import DatabaseManager
from src.utils.config import Config
from src.utils.logger import setup_logger

# Global state
running = True
scan_count = 0
alerted_events: Set[str] = set()  # Track alerted events to avoid duplicates


def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    global running
    console_alerts.print_warning("\nShutting down gracefully...")
    running = False


def scan_for_arbitrage():
    """Main scanning function - runs periodically"""
    global scan_count, alerted_events

    scan_count += 1

    logger.info(f"Starting scan #{scan_count}")
    print(f"\n{'=' * 90}")
    console_alerts.print_info(f"Scan #{scan_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 90}")

    try:
        # Step 1: Fetch markets from both platforms
        console_alerts.print_info("Fetching Kalshi markets...")
        kalshi_markets = kalshi_client.get_all_markets(status='open')
        print(f"  Found {len(kalshi_markets)} active Kalshi markets")

        console_alerts.print_info("Fetching Polymarket markets...")
        poly_markets = poly_client.get_all_markets(closed=False)
        print(f"  Found {len(poly_markets)} active Polymarket markets\n")

        # Step 2: Match events across platforms
        console_alerts.print_info("Matching events...")
        matches = matcher.find_matches(kalshi_markets, poly_markets)
        print(f"  Found {len(matches)} potential matches")

        # Filter by confidence
        high_confidence = [
            m for m in matches
            if m['confidence'] >= config.matching['min_match_confidence']
        ]
        print(f"  {len(high_confidence)} high-confidence matches\n")

        # Step 3: Calculate arbitrage for each match
        console_alerts.print_info("Calculating arbitrage opportunities...")
        arb_opportunities = []

        for match in high_confidence:
            # Calculate arb
            arb = calculator.calculate_arbitrage(
                match['kalshi_market'],
                match['polymarket_market'],
                bankroll=config.arbitrage['default_bankroll']
            )

            if arb and arb.get('is_arb'):
                # Add match confidence to arb data
                arb['match_confidence'] = match['confidence']

                # Validate
                validation = validator.validate_arbitrage(arb)
                arb['validation'] = validation

                if validation['is_valid']:
                    arb_opportunities.append(arb)
                    logger.info(
                        f"Valid arb found: {arb['event_name'][:50]} | "
                        f"ROI: {arb['roi_percent']:.2f}%"
                    )

        print(f"  Found {len(arb_opportunities)} valid arbitrage opportunities\n")

        # Step 4: Send alerts and save to database
        for arb in arb_opportunities:
            # Create event key to track duplicates
            event_key = f"{arb['market_id_a']}_{arb['market_id_b']}"

            # Check if we've already alerted on this recently
            if event_key not in alerted_events:
                # Send alerts
                if arb['roi_percent'] >= config.alerts.get('min_roi_to_alert', 1.0):
                    # Console alert
                    if config.alerts['console']['enabled']:
                        console_alerts.print_alert(arb, arb['validation'])

                    # Discord alert
                    if config.alerts['discord']['enabled']:
                        discord_alerts.send_alert(arb, arb['validation'])

                # Save to database
                arb_db_data = {
                    'event_name': arb['event_name'],
                    'category': arb.get('category'),
                    'subcategory': arb.get('subcategory'),
                    'platform_a': arb['platform_a'],
                    'market_id_a': arb['market_id_a'],
                    'outcome_a': arb['outcome_a'],
                    'price_a': arb['price_a'],
                    'stake_a': arb['stake_a'],
                    'volume_a': arb.get('volume_a', 0),
                    'platform_b': arb['platform_b'],
                    'market_id_b': arb['market_id_b'],
                    'outcome_b': arb['outcome_b'],
                    'price_b': arb['price_b'],
                    'stake_b': arb['stake_b'],
                    'volume_b': arb.get('volume_b', 0),
                    'total_investment': arb['total_investment'],
                    'expected_profit': arb['expected_profit'],
                    'roi_percent': arb['roi_percent'],
                    'expected_payout': arb['expected_payout'],
                    'is_valid': arb['validation']['is_valid'],
                    'quality_score': arb['validation'].get('quality_score'),
                    'alert_sent': True
                }
                db.save_arbitrage(arb_db_data)

                # Mark as alerted
                alerted_events.add(event_key)

        # Print summary
        console_alerts.print_summary({
            'kalshi_count': len(kalshi_markets),
            'polymarket_count': len(poly_markets),
            'matches_found': len(high_confidence),
            'valid_arbs': len(arb_opportunities),
            'best_roi': max([a['roi_percent'] for a in arb_opportunities]) if arb_opportunities else 0
        })

        # Clean up alerted_events set if it gets too large
        if len(alerted_events) > 1000:
            alerted_events.clear()

    except Exception as e:
        logger.error(f"Error during scan: {str(e)}", exc_info=True)
        console_alerts.print_error(f"Scan error: {str(e)}")


def main():
    """Main entry point"""
    global kalshi_client, poly_client, matcher, calculator, validator
    global discord_alerts, console_alerts, db, config, logger

    # Setup signal handler
    signal.signal(signal.SIGINT, signal_handler)

    # Load configuration
    try:
        config = Config('config/config.yaml')
    except Exception as e:
        print(f"Error loading config: {str(e)}")
        sys.exit(1)

    # Setup logging
    logger = setup_logger(
        config.logging['file'],
        level=config.logging['level']
    )

    logger.info("=" * 80)
    logger.info("Starting Arbitrage Scanner")
    logger.info("=" * 80)

    # Initialize components
    try:
        logger.info("Initializing system components...")

        # API clients
        kalshi_client = KalshiClient(
            email=config.api['kalshi']['email'],
            password=config.api['kalshi']['password'],
            base_url=config.api['kalshi']['base_url'],
            rate_limit=config.api['kalshi']['rate_limit']
        )

        poly_client = PolymarketClient(
            graphql_url=config.api['polymarket']['graphql_url'],
            rate_limit=config.api['polymarket']['rate_limit']
        )

        # Matching and calculation
        matcher = EventMatcher(config.matching)
        calculator = ArbitrageCalculator(config.arbitrage)
        validator = ArbitrageValidator(config.arbitrage)

        # Alert services
        discord_alerts = DiscordAlertService(config.alerts['discord'])
        console_alerts = ConsoleAlertService()

        # Database
        db = DatabaseManager(config.database['path'])

        logger.info("All components initialized successfully")

    except Exception as e:
        logger.error(f"Error initializing components: {str(e)}", exc_info=True)
        print(f"Initialization error: {str(e)}")
        sys.exit(1)

    # Print startup info
    console_alerts.print_startup_banner({
        'interval_seconds': config.scanning['interval_seconds'],
        'min_roi_percent': config.arbitrage['min_roi_percent'],
        'default_bankroll': config.arbitrage['default_bankroll'],
        'categories': config.scanning['categories']
    })

    # Run first scan immediately
    scan_for_arbitrage()

    # Main loop
    interval = config.scanning['interval_seconds']
    next_scan = time.time() + interval

    while running:
        try:
            current_time = time.time()

            if current_time >= next_scan:
                scan_for_arbitrage()
                next_scan = time.time() + interval

            time.sleep(1)

        except KeyboardInterrupt:
            break
        except Exception as e:
            logger.error(f"Error in main loop: {str(e)}", exc_info=True)
            time.sleep(10)  # Wait before retrying

    # Cleanup
    logger.info("Shutting down...")
    db.close()
    logger.info("System shutdown complete")
    console_alerts.print_success("\nGoodbye!\n")


if __name__ == "__main__":
    main()
