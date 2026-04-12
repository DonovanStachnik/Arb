#!/usr/bin/env python3
"""
PCA Trading Analysis Tool
=========================
Load multiple trade datasets (CSV), engineer features, run PCA + correlation
analysis, and surface strategy insights.

Expected CSV columns (any subset works — missing cols are skipped):
  date, symbol, direction, entry_price, exit_price, position_size,
  platform, category, hold_time_hours, stop_loss, take_profit

Run:
    python pca_analysis.py                  # interactive menu
    python pca_analysis.py file1.csv file2.csv ...   # load directly
"""

import os
import sys
import warnings
import textwrap
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # headless — saves PNGs instead of opening windows
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import seaborn as sns
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from scipy import stats

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

OUTPUT_DIR = Path("pca_output")

# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------

BOLD  = "\033[1m"
GREEN = "\033[92m"
CYAN  = "\033[96m"
YELLOW= "\033[93m"
RED   = "\033[91m"
RESET = "\033[0m"

def hdr(text: str) -> str:
    return f"\n{BOLD}{CYAN}{'─'*60}\n  {text}\n{'─'*60}{RESET}"

def ok(text: str)   -> str: return f"{GREEN}  ✓  {text}{RESET}"
def warn(text: str) -> str: return f"{YELLOW}  ⚠  {text}{RESET}"
def err(text: str)  -> str: return f"{RED}  ✗  {text}{RESET}"
def info(text: str) -> str: return f"     {text}"


# ---------------------------------------------------------------------------
# Feature engineering
# ---------------------------------------------------------------------------

REQUIRED_FOR_PNL = {"entry_price", "exit_price", "position_size"}

def _safe_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def engineer_features(raw: pd.DataFrame, dataset_name: str) -> pd.DataFrame:
    """
    Add derived columns to a raw trade DataFrame.
    Returns a DataFrame with at least: pnl, return_pct, win.
    """
    df = raw.copy()
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

    # Numeric coercion
    for col in ["entry_price", "exit_price", "position_size",
                "hold_time_hours", "stop_loss", "take_profit"]:
        if col in df.columns:
            df[col] = _safe_float(df[col])

    # Standardise direction
    if "direction" in df.columns:
        df["direction"] = df["direction"].str.lower().str.strip()
        df["is_long"] = df["direction"].isin(["long", "yes", "buy", "call", "1"]).astype(int)
    else:
        df["is_long"] = 1   # assume long

    # P&L
    if REQUIRED_FOR_PNL.issubset(df.columns):
        long_mask  = df["is_long"] == 1
        short_mask = df["is_long"] == 0
        df["pnl"] = np.nan
        df.loc[long_mask,  "pnl"] = (df.loc[long_mask,  "exit_price"] - df.loc[long_mask,  "entry_price"]) * df.loc[long_mask,  "position_size"]
        df.loc[short_mask, "pnl"] = (df.loc[short_mask, "entry_price"] - df.loc[short_mask, "exit_price"]) * df.loc[short_mask, "position_size"]
        df["return_pct"] = df["pnl"] / (df["entry_price"] * df["position_size"])
    elif "pnl" in df.columns:
        df["pnl"] = _safe_float(df["pnl"])
        if "entry_price" in df.columns and "position_size" in df.columns:
            df["return_pct"] = df["pnl"] / (df["entry_price"] * df["position_size"])
        else:
            df["return_pct"] = np.nan
    else:
        print(warn(f"[{dataset_name}] No P&L columns found — skipping PnL features"))
        df["pnl"] = np.nan
        df["return_pct"] = np.nan

    df["win"] = (df["pnl"] > 0).astype(int)

    # Risk/reward ratio per trade
    if "stop_loss" in df.columns and "take_profit" in df.columns and "entry_price" in df.columns:
        risk   = (df["entry_price"] - df["stop_loss"]).abs()
        reward = (df["take_profit"] - df["entry_price"]).abs()
        df["rr_ratio"] = reward / risk.replace(0, np.nan)
    else:
        df["rr_ratio"] = np.nan

    df["dataset"] = dataset_name
    return df


def aggregate_dataset_stats(df: pd.DataFrame, dataset_name: str) -> dict:
    """
    Collapse a per-trade DataFrame into a single-row feature vector
    that represents the strategy's overall statistics.
    """
    pnl   = df["pnl"].dropna()
    ret   = df["return_pct"].dropna()
    wins  = df["win"].dropna()

    n = len(df)
    stats_dict: dict = {"dataset": dataset_name, "n_trades": n}

    if len(wins) > 0:
        stats_dict["win_rate"]     = wins.mean()
        stats_dict["loss_rate"]    = 1 - wins.mean()

    if len(pnl) > 0:
        gross_wins  = pnl[pnl > 0].sum()
        gross_losses= pnl[pnl < 0].abs().sum()
        stats_dict["total_pnl"]       = pnl.sum()
        stats_dict["avg_win"]         = pnl[pnl > 0].mean() if (pnl > 0).any() else 0
        stats_dict["avg_loss"]        = pnl[pnl < 0].mean() if (pnl < 0).any() else 0
        stats_dict["profit_factor"]   = gross_wins / gross_losses if gross_losses > 0 else np.nan
        stats_dict["avg_pnl"]         = pnl.mean()
        stats_dict["pnl_std"]         = pnl.std()
        stats_dict["max_win"]         = pnl.max()
        stats_dict["max_loss"]        = pnl.min()

        # Max drawdown (equity curve)
        equity = pnl.cumsum()
        peak   = equity.cummax()
        dd     = (equity - peak)
        stats_dict["max_drawdown"]    = dd.min()
        stats_dict["avg_drawdown"]    = dd.mean()

    if len(ret) > 0:
        stats_dict["avg_return_pct"]  = ret.mean()
        stats_dict["return_std"]      = ret.std()
        if ret.std() > 0:
            stats_dict["sharpe_ratio"]= ret.mean() / ret.std() * np.sqrt(252)
        else:
            stats_dict["sharpe_ratio"]= np.nan
        # Sortino
        downside = ret[ret < 0]
        ds_std = downside.std() if len(downside) > 0 else np.nan
        stats_dict["sortino_ratio"]   = (ret.mean() / ds_std * np.sqrt(252)) if (ds_std and ds_std > 0) else np.nan
        # Calmar
        if "max_drawdown" in stats_dict and stats_dict["max_drawdown"] != 0:
            stats_dict["calmar_ratio"]= ret.mean() * 252 / abs(stats_dict["max_drawdown"])
        # Skewness & kurtosis
        if len(ret) >= 3:
            stats_dict["return_skewness"] = float(stats.skew(ret))
            stats_dict["return_kurtosis"] = float(stats.kurtosis(ret))

    if "hold_time_hours" in df.columns:
        ht = df["hold_time_hours"].dropna()
        if len(ht) > 0:
            stats_dict["avg_hold_hours"] = ht.mean()
            stats_dict["max_hold_hours"] = ht.max()

    if "is_long" in df.columns:
        stats_dict["long_pct"] = df["is_long"].mean()

    if "rr_ratio" in df.columns:
        rr = df["rr_ratio"].dropna()
        if len(rr) > 0:
            stats_dict["avg_rr_ratio"] = rr.mean()

    # Consecutive win/loss streaks
    streak_win = streak_loss = cur = 0
    for w in df["win"].dropna():
        if w == 1:
            cur = max(cur + 1, 1)
            streak_win = max(streak_win, cur)
        else:
            cur = min(cur - 1, -1)
            streak_loss = max(streak_loss, abs(cur))
    stats_dict["max_win_streak"]  = streak_win
    stats_dict["max_loss_streak"] = streak_loss

    return stats_dict


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_csv(path: str | Path) -> Optional[pd.DataFrame]:
    path = Path(path)
    if not path.exists():
        print(err(f"File not found: {path}"))
        return None
    try:
        df = pd.read_csv(path)
        print(ok(f"Loaded {len(df):,} rows from {path.name}"))
        return df
    except Exception as exc:
        print(err(f"Could not read {path}: {exc}"))
        return None


# ---------------------------------------------------------------------------
# Per-trade correlation & distribution
# ---------------------------------------------------------------------------

def plot_per_trade(df_all: pd.DataFrame, out_dir: Path):
    """Correlation heatmap & return distributions across all raw trades."""
    out_dir.mkdir(parents=True, exist_ok=True)
    numeric_cols = [c for c in ["return_pct", "pnl", "hold_time_hours",
                                 "position_size", "rr_ratio", "is_long"]
                    if c in df_all.columns and df_all[c].notna().sum() > 5]
    if len(numeric_cols) < 2:
        print(warn("Not enough numeric columns for per-trade correlation plot."))
        return

    corr = df_all[numeric_cols].corr()

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("Per-Trade Feature Correlations & Return Distribution", fontsize=14, fontweight="bold")

    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdYlGn", center=0,
                ax=axes[0], square=True, linewidths=0.5)
    axes[0].set_title("Correlation Matrix (all trades)")

    # Return % by dataset
    datasets = df_all["dataset"].unique()
    palette = sns.color_palette("Set2", len(datasets))
    for ds, color in zip(datasets, palette):
        sub = df_all[df_all["dataset"] == ds]["return_pct"].dropna()
        if len(sub) > 1:
            axes[1].hist(sub, bins=30, alpha=0.55, label=ds, color=color, edgecolor="white")
    axes[1].axvline(0, color="black", linewidth=1, linestyle="--")
    axes[1].set_xlabel("Return %")
    axes[1].set_ylabel("Frequency")
    axes[1].set_title("Return % Distribution by Dataset")
    axes[1].legend(fontsize=8)

    plt.tight_layout()
    path = out_dir / "per_trade_analysis.png"
    plt.savefig(path, dpi=150)
    plt.close()
    print(ok(f"Saved → {path}"))


# ---------------------------------------------------------------------------
# PCA on strategy-level stats
# ---------------------------------------------------------------------------

def run_pca_strategy(stats_df: pd.DataFrame, out_dir: Path):
    """Run PCA on the aggregated per-dataset feature matrix."""
    out_dir.mkdir(parents=True, exist_ok=True)

    dataset_labels = stats_df["dataset"].tolist()
    feature_cols   = [c for c in stats_df.columns
                      if c not in ("dataset",) and pd.api.types.is_numeric_dtype(stats_df[c])]

    # Drop columns with too many NaNs or zero variance
    clean = stats_df[feature_cols].dropna(axis=1, thresh=max(2, len(stats_df) // 2))
    clean = clean.loc[:, clean.std() > 1e-9]

    if clean.shape[1] < 2:
        print(warn("Not enough clean numeric features for strategy-level PCA (need ≥ 2 columns)."))
        return None

    if clean.shape[0] < 2:
        print(warn("Need ≥ 2 datasets for PCA. Load more CSV files."))
        return None

    # Impute remaining NaNs with column median
    clean = clean.fillna(clean.median())

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(clean)

    n_components = min(clean.shape[0], clean.shape[1], 5)
    pca = PCA(n_components=n_components)
    scores = pca.fit_transform(X_scaled)

    feature_names = clean.columns.tolist()
    ev  = pca.explained_variance_ratio_
    loadings = pca.components_          # shape (n_components, n_features)

    # ── Plot 1: Scree + Cumulative Variance ─────────────────────────────────
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("PCA – Strategy-Level Analysis", fontsize=14, fontweight="bold")

    pc_labels = [f"PC{i+1}" for i in range(n_components)]
    axes[0].bar(pc_labels, ev * 100, color=sns.color_palette("Blues_r", n_components))
    axes[0].set_ylabel("Explained Variance (%)")
    axes[0].set_title("Scree Plot")
    for i, v in enumerate(ev):
        axes[0].text(i, v * 100 + 0.5, f"{v*100:.1f}%", ha="center", fontsize=9)

    cumvar = np.cumsum(ev) * 100
    axes[1].plot(pc_labels, cumvar, marker="o", color="steelblue", linewidth=2)
    axes[1].axhline(80, color="orange", linestyle="--", linewidth=1, label="80% threshold")
    axes[1].axhline(95, color="red",    linestyle="--", linewidth=1, label="95% threshold")
    axes[1].fill_between(range(n_components), cumvar, alpha=0.15, color="steelblue")
    axes[1].set_ylabel("Cumulative Variance (%)")
    axes[1].set_title("Cumulative Explained Variance")
    axes[1].legend()

    plt.tight_layout()
    p = out_dir / "pca_scree.png"
    plt.savefig(p, dpi=150); plt.close()
    print(ok(f"Saved → {p}"))

    # ── Plot 2: PC Loadings Heatmap ─────────────────────────────────────────
    loadings_df = pd.DataFrame(loadings[:, :], columns=feature_names,
                               index=[f"PC{i+1} ({ev[i]*100:.1f}%)" for i in range(n_components)])

    fig_h = max(4, n_components * 1.1)
    fig_w = max(8, len(feature_names) * 0.55)
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    sns.heatmap(loadings_df, annot=True, fmt=".2f", cmap="RdYlGn", center=0,
                ax=ax, linewidths=0.5, cbar_kws={"shrink": 0.6})
    ax.set_title("PCA Component Loadings\n(how much each feature drives each PC)",
                 fontsize=12, fontweight="bold")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=40, ha="right", fontsize=8)
    plt.tight_layout()
    p = out_dir / "pca_loadings.png"
    plt.savefig(p, dpi=150); plt.close()
    print(ok(f"Saved → {p}"))

    # ── Plot 3: Biplot (PC1 vs PC2) ─────────────────────────────────────────
    if n_components >= 2 and len(dataset_labels) >= 2:
        fig, ax = plt.subplots(figsize=(9, 7))
        palette = sns.color_palette("Set2", len(dataset_labels))

        for i, (label, color) in enumerate(zip(dataset_labels, palette)):
            ax.scatter(scores[i, 0], scores[i, 1], color=color, s=140, zorder=3)
            ax.annotate(label, (scores[i, 0], scores[i, 1]),
                        textcoords="offset points", xytext=(8, 4), fontsize=9)

        # Overlay loading arrows (top 6 by magnitude in PC1/PC2 space)
        magnitudes = np.sqrt(loadings[0]**2 + loadings[1]**2)
        top_idx    = np.argsort(magnitudes)[-6:]
        scale      = 2.5
        for idx in top_idx:
            ax.annotate("", xy=(loadings[0, idx] * scale, loadings[1, idx] * scale),
                        xytext=(0, 0),
                        arrowprops=dict(arrowstyle="->", color="crimson", lw=1.5))
            ax.text(float(loadings[0, idx] * scale * 1.05),
                    float(loadings[1, idx] * scale * 1.05),
                    feature_names[idx], color="crimson", fontsize=8)

        ax.axhline(0, color="gray", linewidth=0.6, linestyle="--")
        ax.axvline(0, color="gray", linewidth=0.6, linestyle="--")
        ax.set_xlabel(f"PC1 ({ev[0]*100:.1f}% var)", fontsize=11)
        ax.set_ylabel(f"PC2 ({ev[1]*100:.1f}% var)", fontsize=11)
        ax.set_title("PCA Biplot: Strategy Clustering\n(dots = datasets, arrows = feature loadings)",
                     fontsize=12, fontweight="bold")
        plt.tight_layout()
        p = out_dir / "pca_biplot.png"
        plt.savefig(p, dpi=150); plt.close()
        print(ok(f"Saved → {p}"))

    return pca, loadings_df, scores, ev, feature_names, dataset_labels


# ---------------------------------------------------------------------------
# Strategy correlation heatmap (dataset vs dataset)
# ---------------------------------------------------------------------------

def plot_strategy_correlation(stats_df: pd.DataFrame, out_dir: Path):
    """Pairwise correlation across strategy-level features."""
    feature_cols = [c for c in stats_df.columns
                    if c not in ("dataset",) and pd.api.types.is_numeric_dtype(stats_df[c])]
    clean = stats_df[feature_cols].dropna(axis=1, thresh=2).fillna(stats_df[feature_cols].median())

    if clean.shape[1] < 2:
        return

    corr = clean.T.corr()  # correlation between datasets on their feature vectors
    corr.index   = stats_df["dataset"].tolist()
    corr.columns = stats_df["dataset"].tolist()

    fig, ax = plt.subplots(figsize=(max(6, len(corr) + 2), max(5, len(corr) + 1)))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0,
                ax=ax, square=True, linewidths=0.6,
                vmin=-1, vmax=1, cbar_kws={"shrink": 0.7})
    ax.set_title("Strategy-Level Correlation\n(how similar are the datasets overall?)",
                 fontsize=12, fontweight="bold")
    plt.tight_layout()
    p = out_dir / "strategy_correlation.png"
    plt.savefig(p, dpi=150); plt.close()
    print(ok(f"Saved → {p}"))


# ---------------------------------------------------------------------------
# Insights
# ---------------------------------------------------------------------------

def print_strategy_insights(stats_df: pd.DataFrame,
                             pca_result,
                             dataset_labels):
    print(hdr("Strategy Insights"))

    # 1. Raw stats table
    display_cols = ["dataset", "n_trades", "win_rate", "profit_factor",
                    "sharpe_ratio", "sortino_ratio", "max_drawdown",
                    "avg_return_pct", "total_pnl"]
    avail = [c for c in display_cols if c in stats_df.columns]
    fmt = stats_df[avail].copy()
    for col in fmt.select_dtypes("float").columns:
        fmt[col] = fmt[col].map(lambda x: f"{x:.4f}" if pd.notna(x) else "N/A")
    print(fmt.to_string(index=False))

    if pca_result is None:
        return

    pca, loadings_df, scores, ev, feature_names, labels = pca_result

    # 2. Principal components summary
    print(hdr("Principal Component Summary"))
    for i, var in enumerate(ev):
        top_pos = loadings_df.iloc[i].nlargest(3).index.tolist()
        top_neg = loadings_df.iloc[i].nsmallest(3).index.tolist()
        print(info(f"PC{i+1} explains {var*100:.1f}% of variance"))
        print(info(f"  Driven UP by   : {', '.join(top_pos)}"))
        print(info(f"  Driven DOWN by : {', '.join(top_neg)}"))

    # 3. Dataset rankings on each PC
    print(hdr("Dataset Rankings by Principal Component"))
    for i in range(min(2, len(ev))):
        ranked = sorted(zip(labels, scores[:, i]), key=lambda x: -x[1])
        print(info(f"PC{i+1} ranking (higher = more of the 'up' drivers):"))
        for rank, (name, score) in enumerate(ranked, 1):
            print(info(f"  {rank}. {name:30s}  score={score:.3f}"))

    # 4. Actionable advice
    print(hdr("Recommendations"))
    if "win_rate" in stats_df.columns:
        best_wr = stats_df.loc[stats_df["win_rate"].idxmax()]
        print(ok(f"Highest win rate: {best_wr['dataset']}  ({best_wr['win_rate']*100:.1f}%)"))

    if "sharpe_ratio" in stats_df.columns:
        valid = stats_df.dropna(subset=["sharpe_ratio"])
        if len(valid):
            best_sh = valid.loc[valid["sharpe_ratio"].idxmax()]
            print(ok(f"Best Sharpe ratio: {best_sh['dataset']}  ({best_sh['sharpe_ratio']:.3f})"))

    if "max_drawdown" in stats_df.columns:
        valid = stats_df.dropna(subset=["max_drawdown"])
        if len(valid):
            best_dd = valid.loc[valid["max_drawdown"].idxmax()]  # least negative
            print(ok(f"Lowest drawdown:  {best_dd['dataset']}  ({best_dd['max_drawdown']:.4f})"))

    if "profit_factor" in stats_df.columns:
        valid = stats_df.dropna(subset=["profit_factor"])
        if len(valid):
            best_pf = valid.loc[valid["profit_factor"].idxmax()]
            print(ok(f"Best profit factor: {best_pf['dataset']}  ({best_pf['profit_factor']:.3f})"))

    # PCA-based hybrid suggestion
    print(info(""))
    print(info("PCA-based synthesis:"))
    n = len(labels)
    if n >= 2:
        pc1_scores = dict(zip(labels, scores[:, 0]))
        pc2_scores = dict(zip(labels, scores[:, 1])) if scores.shape[1] > 1 else {}
        top_pc1 = max(pc1_scores, key=pc1_scores.get)
        print(info(f"  • '{top_pc1}' is the strongest performer on the primary axis."))
        if pc2_scores:
            top_pc2 = max(pc2_scores, key=pc2_scores.get)
            if top_pc2 != top_pc1:
                print(info(f"  • '{top_pc2}' excels on the secondary axis — consider combining"))
                print(info(f"    elements from '{top_pc1}' and '{top_pc2}' for a hybrid strategy."))

    print(info(""))
    print(info("General tips based on feature loadings:"))
    if "win_rate" in feature_names:
        idx = feature_names.index("win_rate")
        dominant_pc = int(np.argmax(np.abs(loadings_df[["win_rate"]].values)))
        if ev[dominant_pc] > 0.25:
            print(info("  • Win rate is a major PCA driver — focus on entry precision."))
    if "profit_factor" in feature_names:
        idx = feature_names.index("profit_factor")
        pc1_load = loadings_df.iloc[0]["profit_factor"]
        if pc1_load > 0.3:
            print(info("  • Profit factor loads heavily on PC1 — manage your winners aggressively."))
    if "max_drawdown" in feature_names:
        print(info("  • Drawdown is in the dataset — consider tighter stop-losses to improve Sharpe/Sortino."))
    if "avg_hold_hours" in feature_names:
        print(info("  • Hold time data available — PCA can reveal if duration impacts returns."))

    print()


# ---------------------------------------------------------------------------
# Sample CSV generator
# ---------------------------------------------------------------------------

def create_sample_csvs(out_dir: Path):
    """Write two small example CSV files so the user can see the format."""
    out_dir.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    def make_trades(n, win_prob, avg_ret, vol, label):
        rows = []
        for i in range(n):
            ep    = round(np.random.uniform(0.30, 0.75), 3)
            won   = np.random.rand() < win_prob
            if won:
                xp = round(ep + abs(np.random.normal(avg_ret, vol)) * ep, 3)
            else:
                xp = round(ep - abs(np.random.normal(avg_ret * 0.6, vol)) * ep, 3)
            xp  = max(0.01, min(0.99, xp))
            sz  = round(np.random.uniform(50, 500), 2)
            ht  = round(np.random.uniform(0.5, 72), 1)
            dir_ = "yes" if np.random.rand() > 0.3 else "no"
            sl   = round(ep * 0.85, 3)
            tp   = round(ep * 1.20, 3)
            rows.append({
                "date": f"2025-{np.random.randint(1,12):02d}-{np.random.randint(1,28):02d}",
                "symbol": np.random.choice(["PRES-WIN", "NBA-CHAMP", "FED-RATE", "OIL-PRICE", "BTC-HIGH"]),
                "direction": dir_,
                "entry_price": ep,
                "exit_price":  xp,
                "position_size": sz,
                "hold_time_hours": ht,
                "stop_loss": sl,
                "take_profit": tp,
                "platform": label,
                "category": np.random.choice(["politics", "sports", "finance", "crypto"]),
            })
        return pd.DataFrame(rows)

    s1 = make_trades(60, win_prob=0.55, avg_ret=0.12, vol=0.04, label="Kalshi")
    s2 = make_trades(60, win_prob=0.48, avg_ret=0.18, vol=0.07, label="Polymarket")

    p1 = out_dir / "sample_strategy_A.csv"
    p2 = out_dir / "sample_strategy_B.csv"
    s1.to_csv(p1, index=False)
    s2.to_csv(p2, index=False)
    print(ok(f"Wrote sample CSV: {p1}"))
    print(ok(f"Wrote sample CSV: {p2}"))
    return [str(p1), str(p2)]


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_analysis(file_paths: list[str], out_dir: Path = OUTPUT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    print(hdr("Loading Datasets"))

    all_trades_list  = []
    all_stats_list   = []

    for path in file_paths:
        name = Path(path).stem
        raw  = load_csv(path)
        if raw is None:
            continue
        df = engineer_features(raw, name)
        all_trades_list.append(df)
        stats = aggregate_dataset_stats(df, name)
        all_stats_list.append(stats)
        print(info(f"  [{name}] {len(df)} trades | win_rate={stats.get('win_rate', float('nan')):.2%} | "
                   f"sharpe={stats.get('sharpe_ratio', float('nan')):.3f}"))

    if not all_trades_list:
        print(err("No valid datasets loaded. Exiting."))
        return

    df_all   = pd.concat(all_trades_list, ignore_index=True)
    stats_df = pd.DataFrame(all_stats_list)

    print(hdr("Per-Trade Analysis"))
    plot_per_trade(df_all, out_dir)

    print(hdr("Strategy-Level PCA"))
    pca_result = run_pca_strategy(stats_df, out_dir)

    print(hdr("Strategy Correlation"))
    plot_strategy_correlation(stats_df, out_dir)

    print_strategy_insights(stats_df, pca_result,
                             stats_df["dataset"].tolist() if pca_result else [])

    print(hdr("Output Files"))
    for f in sorted(out_dir.iterdir()):
        print(info(f"  {f}"))


# ---------------------------------------------------------------------------
# Interactive menu
# ---------------------------------------------------------------------------

def interactive_menu():
    print(f"\n{BOLD}{'='*60}")
    print("  PCA Trading Strategy Analyser")
    print(f"{'='*60}{RESET}")
    print("  Analyse multiple trade datasets with PCA + correlation\n")

    while True:
        print(f"{BOLD}Options:{RESET}")
        print("  1. Load CSV file(s) and run analysis")
        print("  2. Generate sample CSVs and run analysis")
        print("  3. Show expected CSV format")
        print("  4. Exit\n")

        choice = input("  Choice [1-4]: ").strip()

        if choice == "1":
            paths = []
            print("  Enter CSV file paths (blank line when done):")
            while True:
                p = input("    Path: ").strip()
                if not p:
                    break
                paths.append(p)
            if not paths:
                print(warn("No files entered."))
            else:
                run_analysis(paths)
            break

        elif choice == "2":
            sample_paths = create_sample_csvs(OUTPUT_DIR)
            run_analysis(sample_paths)
            break

        elif choice == "3":
            print(textwrap.dedent("""
            Expected CSV format (all columns except entry/exit/size are optional):
            ─────────────────────────────────────────────────────────────────────
            date,symbol,direction,entry_price,exit_price,position_size,
            hold_time_hours,stop_loss,take_profit,platform,category

            • date            : Trade date (YYYY-MM-DD)
            • symbol          : Market / ticker identifier
            • direction       : long/short  OR  yes/no  OR  buy/sell
            • entry_price     : Price paid per unit (0–1 for prediction markets)
            • exit_price      : Price received per unit
            • position_size   : Number of contracts / USD notional
            • hold_time_hours : How long the position was held
            • stop_loss       : Stop-loss price (optional, enables R:R calc)
            • take_profit     : Take-profit price (optional)
            • platform        : Exchange name (informational)
            • category        : Market category (politics / sports / finance …)

            Alternatively, include a 'pnl' column directly if you already have P&L.
            ─────────────────────────────────────────────────────────────────────
            """))

        elif choice == "4":
            print("  Bye!\n")
            sys.exit(0)

        else:
            print(warn("Invalid choice."))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) > 1:
        file_paths = sys.argv[1:]
        run_analysis(file_paths)
    else:
        interactive_menu()
