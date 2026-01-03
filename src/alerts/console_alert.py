"""
Console Alert Service
Displays arbitrage alerts in the terminal with colored output
"""

from typing import Dict, Any
from colorama import Fore, Style, init
from tabulate import tabulate
from src.utils.logger import get_logger

# Initialize colorama
init(autoreset=True)


class ConsoleAlertService:
    """Display alerts in the console"""

    def __init__(self):
        """Initialize console alert service"""
        self.logger = get_logger('ConsoleAlert')

    def print_alert(self, arb: Dict[str, Any], validation: Dict[str, Any] = None):
        """
        Print arbitrage alert to console

        Args:
            arb: Arbitrage opportunity
            validation: Validation results
        """
        print("\n" + "=" * 90)
        print(Fore.GREEN + Style.BRIGHT + " ARBITRAGE OPPORTUNITY DETECTED ")
        print("=" * 90 + Style.RESET_ALL)

        # Event details
        print(f"\n{Fore.CYAN}{Style.BRIGHT}EVENT:{Style.RESET_ALL}")
        print(f"  {arb['event_name']}")
        print(f"  Category: {arb.get('category', 'unknown').title()} / {arb.get('subcategory', 'N/A').upper()}")

        # Platform comparison table
        headers = [
            f"{Fore.WHITE}Platform{Style.RESET_ALL}",
            f"{Fore.WHITE}Outcome{Style.RESET_ALL}",
            f"{Fore.WHITE}Price{Style.RESET_ALL}",
            f"{Fore.WHITE}Stake{Style.RESET_ALL}",
            f"{Fore.WHITE}Market ID{Style.RESET_ALL}"
        ]

        table_data = [
            [
                f"{Fore.YELLOW}{arb['platform_a'].title()}{Style.RESET_ALL}",
                arb['outcome_a'],
                f"{arb['price_a']*100:.2f}%",
                f"${arb['stake_a']:.2f}",
                arb['market_id_a'][:20] + "..." if len(arb['market_id_a']) > 20 else arb['market_id_a']
            ],
            [
                f"{Fore.MAGENTA}{arb['platform_b'].title()}{Style.RESET_ALL}",
                arb['outcome_b'],
                f"{arb['price_b']*100:.2f}%",
                f"${arb['stake_b']:.2f}",
                arb['market_id_b'][:20] + "..." if len(arb['market_id_b']) > 20 else arb['market_id_b']
            ]
        ]

        print(f"\n{Fore.CYAN}{Style.BRIGHT}POSITIONS:{Style.RESET_ALL}")
        print(tabulate(table_data, headers=headers, tablefmt="fancy_grid"))

        # Profit summary
        roi = arb.get('roi_percent', 0)
        roi_color = Fore.GREEN if roi >= 5.0 else (Fore.YELLOW if roi >= 2.0 else Fore.WHITE)

        print(f"\n{Fore.GREEN}{Style.BRIGHT}PROFIT ANALYSIS:{Style.RESET_ALL}")
        print(f"  Total Investment:  ${arb['total_investment']:.2f}")
        print(f"  Expected Profit:   {Fore.GREEN}${arb['expected_profit']:.2f}{Style.RESET_ALL}")
        print(f"  ROI:               {roi_color}{roi:.2f}%{Style.RESET_ALL}")
        print(f"  Guaranteed Payout: ${arb['expected_payout']:.2f}")
        print(f"  Profit Margin:     {arb.get('profit_margin', 0):.2f}%")

        # Validation results
        if validation:
            print(f"\n{Fore.BLUE}{Style.BRIGHT}VALIDATION CHECKS:{Style.RESET_ALL}")

            checks = validation.get('checks', {})
            for check_name, result in checks.items():
                status = f"{Fore.GREEN}" if result['passed'] else f"{Fore.RED}"
                symbol = "" if result['passed'] else ""
                check_display = check_name.replace('_', ' ').title()
                message = result['message']

                print(f"  {status}{symbol} {check_display}: {message}{Style.RESET_ALL}")

            quality_score = validation.get('quality_score', 0)
            is_valid = validation.get('is_valid', False)

            status_color = Fore.GREEN if is_valid else Fore.YELLOW
            status_text = "VALID" if is_valid else "NEEDS REVIEW"

            print(f"\n  Quality Score: {quality_score*100:.0f}%")
            print(f"  Status: {status_color}{status_text}{Style.RESET_ALL}")

        print("\n" + "=" * 90 + "\n")

    def print_summary(self, summary: Dict[str, Any]):
        """
        Print scan summary

        Args:
            summary: Summary statistics
        """
        print(f"\n{Fore.CYAN}{Style.BRIGHT}SCAN SUMMARY:{Style.RESET_ALL}")
        print(f"  Kalshi Markets:     {summary.get('kalshi_count', 0)}")
        print(f"  Polymarket Markets: {summary.get('polymarket_count', 0)}")
        print(f"  Matches Found:      {summary.get('matches_found', 0)}")
        print(f"  Valid Arbitrages:   {Fore.GREEN}{summary.get('valid_arbs', 0)}{Style.RESET_ALL}")

        if summary.get('best_roi'):
            print(f"  Best ROI:           {Fore.GREEN}{summary['best_roi']:.2f}%{Style.RESET_ALL}")

        print()

    def print_startup_banner(self, config: Dict[str, Any]):
        """
        Print startup banner

        Args:
            config: Configuration dict
        """
        print(f"\n{Fore.GREEN}{Style.BRIGHT}")
        print("=" * 90)
        print(" " * 25 + "ARBITRAGE SCANNER v1.0")
        print(" " * 20 + "Kalshi + Polymarket Sports Betting")
        print("=" * 90)
        print(Style.RESET_ALL)

        print(f"{Fore.CYAN}Configuration:{Style.RESET_ALL}")
        print(f"  Scan Interval:    {config.get('interval_seconds', 30)}s")
        print(f"  Min ROI:          {config.get('min_roi_percent', 1.0)}%")
        print(f"  Default Bankroll: ${config.get('default_bankroll', 1000)}")

        categories = config.get('categories', [])
        print(f"  Categories:       {', '.join(categories)}")

        print()
        print(f"{Fore.YELLOW}Starting continuous monitoring...{Style.RESET_ALL}")
        print(f"Press Ctrl+C to stop\n")

    def print_error(self, message: str):
        """
        Print error message

        Args:
            message: Error message
        """
        print(f"{Fore.RED}ERROR: {message}{Style.RESET_ALL}")

    def print_info(self, message: str):
        """
        Print info message

        Args:
            message: Info message
        """
        print(f"{Fore.CYAN}{message}{Style.RESET_ALL}")

    def print_success(self, message: str):
        """
        Print success message

        Args:
            message: Success message
        """
        print(f"{Fore.GREEN}{message}{Style.RESET_ALL}")

    def print_warning(self, message: str):
        """
        Print warning message

        Args:
            message: Warning message
        """
        print(f"{Fore.YELLOW}{message}{Style.RESET_ALL}")
