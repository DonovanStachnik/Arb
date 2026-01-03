"""
Database Manager
Handles database operations for the arbitrage system
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from src.database.models import Base, ArbitrageOpportunity, MarketSnapshot, SystemLog
from src.utils.logger import get_logger


class DatabaseManager:
    """Manage database operations"""

    def __init__(self, db_path: str = 'data/arbitrage.db'):
        """
        Initialize database manager

        Args:
            db_path: Path to SQLite database file
        """
        self.logger = get_logger('DatabaseManager')
        self.db_path = db_path

        # Create data directory if it doesn't exist
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        # Create engine and session
        self.engine = create_engine(f'sqlite:///{db_path}')
        Base.metadata.create_all(self.engine)

        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        self.logger.info(f"Database initialized at {db_path}")

    def save_arbitrage(self, arb_data: Dict[str, Any]) -> int:
        """
        Save detected arbitrage opportunity

        Args:
            arb_data: Arbitrage opportunity data

        Returns:
            ID of saved record
        """
        try:
            # Create ArbitrageOpportunity object
            arb = ArbitrageOpportunity(
                event_name=arb_data.get('event_name', ''),
                category=arb_data.get('category', ''),
                subcategory=arb_data.get('subcategory', ''),
                platform_a=arb_data.get('platform_a', ''),
                market_id_a=arb_data.get('market_id_a', ''),
                outcome_a=arb_data.get('outcome_a', ''),
                price_a=arb_data.get('price_a'),
                stake_a=arb_data.get('stake_a'),
                volume_a=arb_data.get('volume_a'),
                platform_b=arb_data.get('platform_b', ''),
                market_id_b=arb_data.get('market_id_b', ''),
                outcome_b=arb_data.get('outcome_b', ''),
                price_b=arb_data.get('price_b'),
                stake_b=arb_data.get('stake_b'),
                volume_b=arb_data.get('volume_b'),
                total_investment=arb_data.get('total_investment'),
                expected_profit=arb_data.get('expected_profit'),
                roi_percent=arb_data.get('roi_percent'),
                expected_payout=arb_data.get('expected_payout'),
                is_valid=arb_data.get('is_valid', False),
                quality_score=arb_data.get('quality_score'),
                validation_notes=str(arb_data.get('validation_notes', '')),
                alert_sent=arb_data.get('alert_sent', False)
            )

            self.session.add(arb)
            self.session.commit()

            self.logger.debug(f"Saved arbitrage opportunity #{arb.id}")
            return arb.id

        except Exception as e:
            self.logger.error(f"Error saving arbitrage: {str(e)}")
            self.session.rollback()
            return -1

    def save_market_snapshot(self, market_data: Dict[str, Any]) -> bool:
        """
        Store market price snapshot

        Args:
            market_data: Market data

        Returns:
            True if saved successfully
        """
        try:
            outcomes = market_data.get('outcomes', [])

            # Extract yes/no prices
            yes_bid = None
            yes_ask = None
            no_bid = None
            no_ask = None

            if len(outcomes) >= 2:
                yes_bid = outcomes[0].get('best_bid')
                yes_ask = outcomes[0].get('best_ask')
                no_bid = outcomes[1].get('best_bid')
                no_ask = outcomes[1].get('best_ask')

            snapshot = MarketSnapshot(
                platform=market_data.get('platform', ''),
                market_id=market_data.get('market_id', ''),
                event_name=market_data.get('event_name', ''),
                category=market_data.get('category', ''),
                yes_bid=yes_bid,
                yes_ask=yes_ask,
                no_bid=no_bid,
                no_ask=no_ask,
                volume=market_data.get('volume', 0),
                liquidity=market_data.get('liquidity', 0)
            )

            self.session.add(snapshot)
            self.session.commit()

            return True

        except Exception as e:
            self.logger.error(f"Error saving market snapshot: {str(e)}")
            self.session.rollback()
            return False

    def get_arbs_last_24h(self) -> List[ArbitrageOpportunity]:
        """
        Retrieve arbitrage opportunities from last 24 hours

        Returns:
            List of arbitrage opportunities
        """
        cutoff = datetime.utcnow() - timedelta(hours=24)
        return self.session.query(ArbitrageOpportunity).filter(
            ArbitrageOpportunity.timestamp >= cutoff
        ).order_by(ArbitrageOpportunity.timestamp.desc()).all()

    def get_arbs_by_category(self, category: str, hours: int = 24) -> List[ArbitrageOpportunity]:
        """
        Get arbitrage opportunities by category

        Args:
            category: Category to filter by
            hours: Hours to look back

        Returns:
            List of arbitrage opportunities
        """
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        return self.session.query(ArbitrageOpportunity).filter(
            ArbitrageOpportunity.category == category,
            ArbitrageOpportunity.timestamp >= cutoff
        ).order_by(ArbitrageOpportunity.roi_percent.desc()).all()

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Calculate system performance metrics

        Returns:
            Dictionary with performance statistics
        """
        try:
            total_arbs = self.session.query(ArbitrageOpportunity).count()
            valid_arbs = self.session.query(ArbitrageOpportunity).filter(
                ArbitrageOpportunity.is_valid == True
            ).count()

            avg_roi = self.session.query(
                func.avg(ArbitrageOpportunity.roi_percent)
            ).scalar()

            avg_profit = self.session.query(
                func.avg(ArbitrageOpportunity.expected_profit)
            ).scalar()

            max_roi = self.session.query(
                func.max(ArbitrageOpportunity.roi_percent)
            ).scalar()

            # Get last 24 hours stats
            cutoff = datetime.utcnow() - timedelta(hours=24)
            arbs_24h = self.session.query(ArbitrageOpportunity).filter(
                ArbitrageOpportunity.timestamp >= cutoff
            ).count()

            return {
                'total_opportunities': total_arbs or 0,
                'valid_opportunities': valid_arbs or 0,
                'average_roi': round(avg_roi, 2) if avg_roi else 0,
                'average_profit': round(avg_profit, 2) if avg_profit else 0,
                'max_roi': round(max_roi, 2) if max_roi else 0,
                'validation_rate': round(valid_arbs / total_arbs, 2) if total_arbs > 0 else 0,
                'opportunities_24h': arbs_24h or 0
            }

        except Exception as e:
            self.logger.error(f"Error calculating performance stats: {str(e)}")
            return {}

    def log_system_event(self, level: str, component: str, message: str, details: str = None):
        """
        Log system event to database

        Args:
            level: Log level (INFO, WARNING, ERROR, CRITICAL)
            component: Component name
            message: Log message
            details: Additional details (JSON string)
        """
        try:
            log = SystemLog(
                level=level,
                component=component,
                message=message,
                details=details
            )

            self.session.add(log)
            self.session.commit()

        except Exception as e:
            self.logger.error(f"Error logging system event: {str(e)}")
            self.session.rollback()

    def get_recent_logs(self, limit: int = 100) -> List[SystemLog]:
        """
        Get recent system logs

        Args:
            limit: Maximum number of logs to retrieve

        Returns:
            List of system logs
        """
        return self.session.query(SystemLog).order_by(
            SystemLog.timestamp.desc()
        ).limit(limit).all()

    def cleanup_old_data(self, retention_days: int = 90):
        """
        Clean up old data from database

        Args:
            retention_days: Number of days to retain data
        """
        try:
            cutoff = datetime.utcnow() - timedelta(days=retention_days)

            # Delete old arbitrage opportunities
            deleted_arbs = self.session.query(ArbitrageOpportunity).filter(
                ArbitrageOpportunity.timestamp < cutoff
            ).delete()

            # Delete old market snapshots
            deleted_snapshots = self.session.query(MarketSnapshot).filter(
                MarketSnapshot.timestamp < cutoff
            ).delete()

            # Delete old logs
            deleted_logs = self.session.query(SystemLog).filter(
                SystemLog.timestamp < cutoff
            ).delete()

            self.session.commit()

            self.logger.info(
                f"Cleaned up old data: {deleted_arbs} arbs, "
                f"{deleted_snapshots} snapshots, {deleted_logs} logs"
            )

        except Exception as e:
            self.logger.error(f"Error cleaning up old data: {str(e)}")
            self.session.rollback()

    def close(self):
        """Close database connection"""
        self.session.close()
        self.logger.info("Database connection closed")
