# Sports Arbitrage Scanner

A comprehensive Python-based arbitrage detection system that scans Kalshi and Polymarket for profitable betting opportunities.

## Features

- **Multi-Platform Integration**: Connects to both Kalshi and Polymarket APIs
- **Intelligent Matching**: Uses fuzzy matching algorithms to identify identical events across platforms
- **Real-Time Calculations**: Computes optimal stake amounts for guaranteed profit
- **Smart Validation**: Filters false positives with liquidity, freshness, and spread checks
- **Instant Alerts**: Discord webhooks and colored console output
- **Historical Tracking**: SQLite database for performance analysis
- **Rate Limiting**: Respectful API usage with exponential backoff

## System Architecture

```
arbitrage_system/
├── src/
│   ├── api/              # API clients (Kalshi, Polymarket)
│   ├── matching/         # Event matching with fuzzy logic
│   ├── arbitrage/        # Calculator and validator
│   ├── alerts/           # Discord and console alerts
│   ├── database/         # SQLite models and manager
│   └── utils/            # Configuration and logging
├── config/               # Configuration files
├── data/                 # SQLite database
├── logs/                 # Application logs
└── main.py              # Main execution script
```

## Installation

### Prerequisites

- Python 3.8 or higher
- Kalshi account (for API access)
- Discord webhook (optional, for alerts)

### Setup Steps

1. **Clone the repository**
```bash
cd /path/to/your/project
```

2. **Create virtual environment**
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment variables**
```bash
cp .env.example .env
# Edit .env with your credentials
```

Edit `.env`:
```bash
KALSHI_EMAIL=your_email@example.com
KALSHI_PASSWORD=your_password
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/YOUR_WEBHOOK
```

5. **Configure settings**
Edit `config/config.yaml` to customize:
- Scan interval
- Minimum ROI threshold
- Bankroll size
- Categories to monitor
- Alert preferences

6. **Initialize database**
```bash
python -c "from src.database.db_manager import DatabaseManager; DatabaseManager()"
```

## Configuration

### Key Settings (config/config.yaml)

#### API Settings
```yaml
api:
  kalshi:
    email: "your_email@example.com"
    password: "your_password"
    rate_limit: 1  # Requests per second
```

#### Arbitrage Settings
```yaml
arbitrage:
  min_profit_dollars: 10      # Minimum profit to alert
  min_roi_percent: 1.0        # Minimum ROI to alert
  default_bankroll: 1000      # Total amount to invest
  max_position_size: 500      # Max $ on single arb
```

#### Scanning Settings
```yaml
scanning:
  interval_seconds: 30        # Scan every 30 seconds
  categories:
    - basketball
    - football
    - baseball
    - soccer
    - mma
    - politics
```

## Usage

### Running the Scanner

**Basic Usage:**
```bash
python main.py
```

**Run in Background:**
```bash
# Linux/Mac
nohup python main.py > logs/output.log 2>&1 &

# Check it's running
ps aux | grep main.py

# Stop it
pkill -f main.py
```

**Using Screen/Tmux:**
```bash
# Create persistent session
screen -S arbitrage
python main.py

# Detach: Ctrl+A, then D
# Reattach: screen -r arbitrage
```

### Sample Output

```
==================================================================================
                     ARBITRAGE SCANNER v1.0
                  Kalshi + Polymarket Sports Betting
==================================================================================

Configuration:
  Scan Interval:    30s
  Min ROI:          1.0%
  Default Bankroll: $1000
  Categories:       basketball, football, baseball, soccer, mma, politics

Starting continuous monitoring...
Press Ctrl+C to stop

==================================================================================
Scan #1 - 2026-01-03 10:30:00
==================================================================================

Fetching Kalshi markets...
  Found 156 active Kalshi markets
Fetching Polymarket markets...
  Found 342 active Polymarket markets

Matching events...
  Found 45 potential matches
  12 high-confidence matches

Calculating arbitrage opportunities...
  Found 3 valid arbitrage opportunities

==================================================================================
 ARBITRAGE OPPORTUNITY DETECTED
==================================================================================

EVENT:
  Lakers vs Warriors - NBA Championship Winner
  Category: Basketball / NBA

POSITIONS:
╒════════════╤═════════╤═════════╤═══════════╤══════════════════════╕
│ Platform   │ Outcome │ Price   │ Stake     │ Market ID            │
╞════════════╪═════════╪═════════╪═══════════╪══════════════════════╡
│ Kalshi     │ Yes     │ 65.00%  │ $684.21   │ KXNBA-LAL-WIN        │
├────────────┼─────────┼─────────┼───────────┼──────────────────────┤
│ Polymarket │ No      │ 30.00%  │ $315.79   │ 0x1234...            │
╘════════════╧═════════╧═════════╧═══════════╧══════════════════════╛

PROFIT ANALYSIS:
  Total Investment:  $1000.00
  Expected Profit:   $52.63
  ROI:               5.26%
  Guaranteed Payout: $1052.63
  Profit Margin:     5.00%

VALIDATION CHECKS:
  ✓ Liquidity: OK
  ✓ Price Freshness: OK
  ✓ Spread: OK
  ✓ Profit Threshold: OK
  ✓ Time Remaining: OK
  ✓ ROI Sanity: OK

  Quality Score: 100%
  Status: VALID

==================================================================================
```

## How It Works

### 1. Market Fetching
- Queries Kalshi API for all open markets
- Queries Polymarket GraphQL API for active markets
- Normalizes data into standardized format

### 2. Event Matching
- Filters by category (basketball, football, etc.)
- Applies fuzzy text matching using RapidFuzz
- Compares structural features (teams, bet types)
- Assigns confidence scores

### 3. Arbitrage Detection
- Checks if combined probabilities < 100%
- Calculates optimal stake distribution
- Computes expected profit and ROI

### 4. Validation
- **Liquidity**: Ensures sufficient volume
- **Freshness**: Rejects stale prices
- **Spread**: Filters wide bid-ask spreads
- **Profit**: Meets minimum thresholds
- **Time**: Adequate time until market close

### 5. Alerts & Storage
- Sends Discord webhooks for high-ROI arbs
- Displays colored console output
- Saves all opportunities to SQLite database

## Database

View stored arbitrage opportunities:

```python
from src.database.db_manager import DatabaseManager

db = DatabaseManager()

# Get last 24 hours
arbs = db.get_arbs_last_24h()
for arb in arbs:
    print(f"{arb.event_name}: {arb.roi_percent:.2f}%")

# Get performance stats
stats = db.get_performance_stats()
print(f"Total opportunities: {stats['total_opportunities']}")
print(f"Average ROI: {stats['average_roi']:.2f}%")
```

## Discord Alerts

### Setting Up Discord Webhook

1. Go to your Discord server
2. Navigate to Server Settings → Integrations → Webhooks
3. Click "New Webhook"
4. Name it "Arbitrage Alerts"
5. Select channel (e.g., #arbitrage-alerts)
6. Copy webhook URL
7. Add to `.env` or `config.yaml`

Alerts include:
- Event name and category
- Both platform details (outcome, price, stake)
- Profit analysis (profit, ROI, payout)
- Validation status with quality score

## Important Notes

### Legal & Risk Considerations

- **Age Requirement**: You must be 18+ to use these platforms
- **Test First**: Start with paper trading before real money
- **Tax Implications**: Track all bets; profits are taxable
- **Account Limits**: Platforms may limit accounts detected doing arbitrage
- **Market Movement**: Prices can change before you place bets
- **Liquidity**: Can't always get the exact prices shown
- **No Guarantees**: This is educational software; use at your own risk

### Best Practices

1. **Start Small**: Test with minimum amounts first
2. **Respect Rate Limits**: Don't hammer APIs
3. **Validate Everything**: Always manually verify before betting
4. **Monitor Closely**: Watch for failed bets or unexpected outcomes
5. **Keep Records**: Save all transactions for tax purposes
6. **Stay Updated**: APIs can change; monitor for errors

## Troubleshooting

### Common Issues

**"Authentication failed"**
- Check Kalshi credentials in `.env`
- Ensure account is active

**"No markets found"**
- Check API connectivity
- Verify rate limits aren't exceeded
- Check if markets are actually open

**"No arbitrage opportunities"**
- Markets are efficient; arbs are rare
- Try lowering minimum ROI threshold
- Expand categories being scanned

**"Database errors"**
- Ensure `data/` directory exists
- Check file permissions
- Delete and reinitialize database if corrupted

## Performance Optimization

### Reduce API Calls
- Increase scan interval
- Limit categories
- Filter by market close date

### Improve Match Quality
- Adjust similarity thresholds
- Add more team name normalizations
- Expand sport detection patterns

## Advanced Features (Future)

- [ ] Web dashboard for visualization
- [ ] Machine learning for arb prediction
- [ ] Automatic bet placement (HIGH RISK)
- [ ] Multi-platform support (PredictIt, etc.)
- [ ] Telegram alerts
- [ ] Email notifications
- [ ] Historical performance charts

## Contributing

This is an educational project. Feel free to:
- Report bugs
- Suggest improvements
- Add new platform integrations
- Improve matching algorithms

## Disclaimer

This software is for educational purposes only. The authors are not responsible for any financial losses incurred through the use of this software. Sports betting and prediction markets involve risk. Never bet more than you can afford to lose. Always verify arbitrage opportunities manually before placing real money bets.

## License

MIT License - See LICENSE file for details

## Support

For issues or questions:
- Check the logs in `logs/arbitrage.log`
- Review configuration in `config/config.yaml`
- Examine database for historical data
- Enable DEBUG logging for detailed output

---

**Happy Arbitraging! 🎯📈**

*Remember: If it seems too good to be true, it probably is. Always validate manually.*
