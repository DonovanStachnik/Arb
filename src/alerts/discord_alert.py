"""
Discord Alert Service
Sends arbitrage alerts to Discord via webhook
"""

from typing import Dict, Any
from discord_webhook import DiscordWebhook, DiscordEmbed
from src.utils.logger import get_logger


class DiscordAlertService:
    """Send alerts to Discord"""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Discord alert service

        Args:
            config: Discord configuration
        """
        self.config = config
        self.logger = get_logger('DiscordAlert')

        self.webhook_url = config.get('webhook_url', '')
        self.min_roi_to_alert = config.get('min_roi_to_alert', 1.0)
        self.enabled = config.get('enabled', False)

        if self.enabled and not self.webhook_url:
            self.logger.warning("Discord alerts enabled but no webhook URL configured")
            self.enabled = False

    def send_alert(self, arb: Dict[str, Any], validation: Dict[str, Any] = None) -> bool:
        """
        Send arbitrage alert to Discord

        Args:
            arb: Arbitrage opportunity
            validation: Validation results

        Returns:
            True if alert sent successfully
        """
        if not self.enabled:
            return False

        # Check ROI threshold
        roi = arb.get('roi_percent', 0)
        if roi < self.min_roi_to_alert:
            return False

        try:
            webhook = DiscordWebhook(url=self.webhook_url)

            # Create embed
            embed = DiscordEmbed(
                title="ARBITRAGE OPPORTUNITY DETECTED",
                description=arb['event_name'][:250],
                color=self._get_color_for_roi(roi)
            )

            # Add event details
            embed.add_embed_field(
                name="Category",
                value=f"{arb.get('category', 'unknown').title()} - {arb.get('subcategory', '').upper()}",
                inline=False
            )

            # Platform A details
            embed.add_embed_field(
                name=f"{arb['platform_a'].title()}",
                value=f"**Outcome:** {arb['outcome_a']}\n"
                      f"**Price:** {arb['price_a']*100:.1f}%\n"
                      f"**Stake:** ${arb['stake_a']:.2f}\n"
                      f"**Market ID:** `{arb['market_id_a']}`",
                inline=True
            )

            # Platform B details
            embed.add_embed_field(
                name=f"{arb['platform_b'].title()}",
                value=f"**Outcome:** {arb['outcome_b']}\n"
                      f"**Price:** {arb['price_b']*100:.1f}%\n"
                      f"**Stake:** ${arb['stake_b']:.2f}\n"
                      f"**Market ID:** `{arb['market_id_b']}`",
                inline=True
            )

            # Profit analysis
            embed.add_embed_field(
                name="Profit Analysis",
                value=f"**Expected Profit:** ${arb['expected_profit']:.2f}\n"
                      f"**ROI:** {roi:.2f}%\n"
                      f"**Total Investment:** ${arb['total_investment']:.2f}\n"
                      f"**Guaranteed Payout:** ${arb['expected_payout']:.2f}",
                inline=False
            )

            # Validation status
            if validation:
                validation_emoji = "" if validation['is_valid'] else ""
                quality_score = validation.get('quality_score', 0)

                validation_text = f"**Status:** {validation_emoji} {'VALID' if validation['is_valid'] else 'NEEDS REVIEW'}\n"
                validation_text += f"**Quality Score:** {quality_score*100:.0f}%\n\n"

                # Add failed checks
                failed_checks = [k for k, v in validation.get('checks', {}).items() if not v['passed']]
                if failed_checks:
                    validation_text += "**Issues:**\n"
                    for check in failed_checks:
                        validation_text += f"• {check.replace('_', ' ').title()}\n"

                embed.add_embed_field(
                    name="Validation",
                    value=validation_text,
                    inline=False
                )

            # Add timestamp
            embed.set_timestamp()

            # Add footer
            embed.set_footer(text=f"Arbitrage Scanner | {arb.get('description', '')}")

            webhook.add_embed(embed)
            response = webhook.execute()

            if response.status_code == 200:
                self.logger.info(f"Discord alert sent for {arb['event_name'][:50]}")
                return True
            else:
                self.logger.error(f"Failed to send Discord alert: {response.status_code}")
                return False

        except Exception as e:
            self.logger.error(f"Error sending Discord alert: {str(e)}")
            return False

    def _get_color_for_roi(self, roi: float) -> str:
        """
        Get embed color based on ROI

        Args:
            roi: ROI percentage

        Returns:
            Hex color string
        """
        if roi >= 5.0:
            return '00ff00'  # Green for great arbs (5%+)
        elif roi >= 2.0:
            return 'ffff00'  # Yellow for good arbs (2-5%)
        else:
            return 'ff9900'  # Orange for marginal arbs (1-2%)
