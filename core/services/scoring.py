from __future__ import annotations
import io
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
import time
from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd
import requests


@dataclass
class AnalysisConfig:
    window_days: int = 180


def _download_csv(url: str) -> pd.DataFrame:
    u = urlparse(url)
    q = parse_qs(u.query)
    q['cb'] = [str(int(time.time()))]
    new_q = urlencode(q, doseq=True)
    fresh_url = urlunparse((u.scheme, u.netloc, u.path, u.params, new_q, u.fragment))
    r = requests.get(fresh_url, timeout=30, headers={
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
        'Accept': 'text/csv,application/octet-stream;q=0.9,*/*;q=0.8'
    })
    r.raise_for_status()
    content = r.content.decode('utf-8', errors='ignore')
    df = pd.read_csv(io.StringIO(content))
    # Standardize columns
    cols = {c.lower().strip(): c for c in df.columns}
    required = ['date', 'description', 'amount', 'type', 'category', 'upi app']
    # Map case-insensitive
    mapping = {}
    for req in required:
        for c in df.columns:
            if c.lower().strip() == req:
                mapping[c] = req.replace('upi app', 'upi_app').replace(' ', '_')
                break
    df = df.rename(columns=mapping)
    # Ensure all expected columns exist
    expected = ['date', 'description', 'amount', 'type', 'category', 'upi_app']
    for e in expected:
        if e not in df.columns:
            df[e] = np.nan
    # Parse types
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df = df.dropna(subset=['date'])
    # Amount to float
    df['amount'] = pd.to_numeric(df['amount'], errors='coerce').fillna(0.0).astype(float)
    # Normalize type
    df['type'] = df['type'].astype(str).str.lower().str.strip()
    df['type'] = df['type'].replace({'dr': 'debit', 'cr': 'credit'})
    df['category'] = df['category'].astype(str).str.upper().str.strip()
    df['upi_app'] = df['upi_app'].astype(str).str.title().str.strip()
    return df


def _within_window(df: pd.DataFrame, days: int) -> pd.DataFrame:
    max_date = df['date'].max()
    min_date = max_date - pd.Timedelta(days=days)
    return df[(df['date'] >= min_date) & (df['date'] <= max_date)].copy()


def _month_key(dt: pd.Timestamp) -> str:
    return dt.strftime('%Y-%m')


def _monthly_aggregates(df: pd.DataFrame) -> Tuple[Dict[str, float], Dict[str, float]]:
    df['month'] = df['date'].dt.to_period('M').astype(str)
    # Infer missing types from amount sign
    unknown = ~df['type'].str.contains('debit|credit', regex=True, na=False)
    df.loc[unknown & (df['amount'] < 0), 'type'] = 'debit'
    df.loc[unknown & (df['amount'] >= 0), 'type'] = 'credit'
    debit = df[df['type'].str.contains('debit', na=False)]
    credit = df[df['type'].str.contains('credit', na=False)]
    monthly_debit = debit.groupby('month')['amount'].sum().to_dict()
    monthly_credit = credit.groupby('month')['amount'].sum().to_dict()
    return monthly_debit, monthly_credit


def _breakdown(df: pd.DataFrame, col: str, topn: int = 8) -> Dict[str, float]:
    s = df[col].fillna('Unknown').replace({'nan': 'Unknown'})
    totals = s.value_counts(dropna=False, normalize=True).head(topn)
    return {k: float(round(v, 4)) for k, v in totals.to_dict().items()}


def _estimate_savings(monthly_income: float, monthly_debit: Dict[str, float], months: List[str]) -> Dict[str, float]:
    out = {}
    for m in months:
        spend = monthly_debit.get(m, 0.0)
        out[m] = float(round(monthly_income - spend, 2))
    return out


def _risk_components(df: pd.DataFrame, monthly_income: float, monthly_debit: Dict[str, float], monthly_credit: Dict[str, float]) -> Dict[str, Any]:
    months = sorted(set(list(monthly_debit.keys()) + list(monthly_credit.keys())))
    spends = np.array([monthly_debit.get(m, 0.0) for m in months], dtype=float)
    credits = np.array([monthly_credit.get(m, 0.0) for m in months], dtype=float)

    mean_spend = float(spends.mean()) if spends.size else 0.0
    std_spend = float(spends.std()) if spends.size else 0.0
    volatility = float(std_spend / mean_spend) if mean_spend > 0 else 0.0

    # Savings rate using provided income
    est_savings = np.array([monthly_income - s for s in spends], dtype=float)
    avg_saving_rate = float(np.clip((est_savings.mean() / monthly_income) if monthly_income > 0 else 0.0, -1.0, 1.0))

    # Net flow from transactions
    net_flow = float((credits - spends).mean()) if spends.size else 0.0

    # High risk categories proportion
    risk_cats = ['BET', 'BETTING', 'GAMBLE', 'GAMBLING', 'CASINO', 'LOAN', 'EMI', 'LATE FEE', 'PENALTY', 'CREDIT CARD']
    cat_series = df['category'].fillna('UNKNOWN').astype(str).str.upper()
    risk_hits = cat_series.apply(lambda x: any(tag in x for tag in risk_cats)).mean() if not df.empty else 0.0

    # Income concentration: top source fraction
    desc_series = df['description'].fillna('Unknown').astype(str)
    credit_df = df[df['type'].str.contains('credit')]
    income_concentration = 0.0
    if not credit_df.empty:
        src = credit_df['description'].fillna('Unknown').astype(str)
        top_frac = src.value_counts(normalize=True).max()
        income_concentration = float(top_frac)

    return {
        'volatility': round(volatility, 4),
        'avg_saving_rate': round(avg_saving_rate, 4),
        'net_flow': round(net_flow, 2),
        'risk_category_share': round(float(risk_hits), 4),
        'income_concentration': round(income_concentration, 4),
    }


def _compute_risk_score(components: Dict[str, float]) -> Tuple[int, List[str]]:
    vol = components['volatility']  # 0..inf, typical 0-1.5
    save = components['avg_saving_rate']  # -1..1, higher better
    net = components['net_flow']  # absolute currency, higher better
    risk_cat = components['risk_category_share']  # 0..1 higher worse
    conc = components['income_concentration']  # 0..1 higher worse

    # Normalize to 0-100 risk, higher = riskier
    # Start from 50 baseline
    score = 50.0
    reasons: List[str] = []

    # Volatility penalty
    score += min(vol * 20, 20)  # up to +20
    if vol > 1.0:
        reasons.append('High spending volatility')

    # Savings reward/penalty
    score -= max(min(save, 0.5), -0.5) * 40  # -20..+20
    if save < 0:
        reasons.append('Negative average savings vs income')

    # Net flow reward/penalty (scale by income proxy if available later)
    if net > 0:
        score -= 10
    elif net < 0:
        score += 10
        reasons.append('Negative net cash flow')

    # Risky categories share penalty
    score += risk_cat * 20  # 0..+20
    if risk_cat > 0.2:
        reasons.append('High share of risky categories')

    # Income concentration penalty
    score += conc * 10  # 0..+10
    if conc > 0.7:
        reasons.append('Highly concentrated income sources')

    score = int(round(np.clip(score, 1, 99)))
    return score, reasons


def analyze_transactions(csv_url: str, monthly_income: float, cfg: AnalysisConfig | None = None) -> Dict[str, Any]:
    cfg = cfg or AnalysisConfig()
    df = _download_csv(csv_url)
    if df.empty:
        return {
            'metrics': {},
            'score': {'risk_score': 75, 'eligible': False, 'reasons': ['No transactions found']},
        }

    window_df = _within_window(df, cfg.window_days)
    monthly_debit, monthly_credit = _monthly_aggregates(window_df)
    months = sorted(set(list(monthly_debit.keys()) + list(monthly_credit.keys())))

    monthly_savings = _estimate_savings(monthly_income, monthly_debit, months)
    total_savings = float(round(sum(monthly_savings.values()), 2))
    upi_breakdown = _breakdown(window_df, 'upi_app')
    cat_breakdown = _breakdown(window_df, 'category')

    comps = _risk_components(window_df, monthly_income, monthly_debit, monthly_credit)
    risk_score, reasons = _compute_risk_score(comps)

    eligible = (risk_score < 60) and (total_savings > 0)

    result = {
        'time_window_days': cfg.window_days,
        'metrics': {
            'monthly_spend': {m: float(round(monthly_debit.get(m, 0.0), 2)) for m in months},
            'monthly_credit': {m: float(round(monthly_credit.get(m, 0.0), 2)) for m in months},
            'monthly_savings': monthly_savings,
            'total_savings': total_savings,
            'upi_app_breakdown': upi_breakdown,
            'category_breakdown': cat_breakdown,
            'spend_volatility': comps['volatility'],
            'avg_saving_rate': comps['avg_saving_rate'],
            'net_flow_avg': comps['net_flow'],
        },
        'score': {
            'risk_score': risk_score,
            'eligible': bool(eligible),
            'reasons': reasons,
        },
    }
    return result
