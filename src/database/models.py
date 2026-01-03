"""
Database Models
SQLAlchemy models for storing arbitrage opportunities and market data
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

Base = declarative_base()


class ArbitrageOpportunity(Base):
    """Model for arbitrage opportunities"""

    __tablename__ = 'arbitrage_opportunities'

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Event info
    event_name = Column(String, nullable=False)
    category = Column(String)
    subcategory = Column(String)
    match_confidence = Column(Float)

    # Platform A (usually Kalshi)
    platform_a = Column(String, default='kalshi')
    market_id_a = Column(String)
    outcome_a = Column(String)
    price_a = Column(Float)
    stake_a = Column(Float)
    volume_a = Column(Float)

    # Platform B (usually Polymarket)
    platform_b = Column(String, default='polymarket')
    market_id_b = Column(String)
    outcome_b = Column(String)
    price_b = Column(Float)
    stake_b = Column(Float)
    volume_b = Column(Float)

    # Arbitrage calculation
    total_investment = Column(Float)
    expected_profit = Column(Float)
    roi_percent = Column(Float)
    expected_payout = Column(Float)

    # Validation
    is_valid = Column(Boolean)
    quality_score = Column(Float)
    validation_notes = Column(Text)

    # Status tracking
    alert_sent = Column(Boolean, default=False)
    user_action = Column(String)  # 'taken', 'passed', 'expired'
    notes = Column(Text)

    # Market close times
    close_time_a = Column(DateTime)
    close_time_b = Column(DateTime)

    def __repr__(self):
        return f"<Arb #{self.id}: {self.event_name[:30]} | ROI: {self.roi_percent:.2f}%>"


class MarketSnapshot(Base):
    """Model for market price snapshots"""

    __tablename__ = 'market_snapshots'

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    platform = Column(String)
    market_id = Column(String)
    event_name = Column(String)
    category = Column(String)

    # Price data
    yes_bid = Column(Float)
    yes_ask = Column(Float)
    no_bid = Column(Float)
    no_ask = Column(Float)

    volume = Column(Float)
    liquidity = Column(Float)

    close_time = Column(DateTime)

    def __repr__(self):
        return f"<Snapshot: {self.platform} | {self.market_id} | {self.timestamp}>"


class SystemLog(Base):
    """Model for system logs"""

    __tablename__ = 'system_logs'

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    level = Column(String)  # INFO, WARNING, ERROR, CRITICAL
    component = Column(String)  # kalshi_client, matcher, calculator, etc.
    message = Column(Text)
    details = Column(Text)  # JSON string with extra data

    def __repr__(self):
        return f"<Log: {self.level} | {self.component} | {self.timestamp}>"
