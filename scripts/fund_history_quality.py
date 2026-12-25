"""Conservative, share-class-specific screening of stable-fund return history.

Never adjust the provider's returns. An unusual daily return is a review flag,
not evidence of a redemption. Only a dated source-backed event can confirm it.
"""
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Asia/Hong_Kong")

def load_policy():
    policy = json.loads((ROOT / "config/fund_history_events.json").read_text(encoding="utf-8"))
    threshold = float(policy["stable_daily_review_threshold_pct"])
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("Invalid stable-fund anomaly threshold")
    for event in policy["events"]:
        if not event.get("source") or event["type"] not in {"large_redemption", "verified_non_distorting"}:
            raise ValueError("History events require an evidence URL and recognized type")
        date.fromisoformat(event["event_date"])
        date.fromisoformat(event["nav_date"])
    return policy

def start_of_lookback(as_of):
    try:
        return as_of.replace(year=as_of.year - 3)
    except ValueError:  # Leap-day anniversary
        return as_of.replace(year=as_of.year - 3, day=28)

def active_events(code, as_of, policy):
    start = start_of_lookback(as_of)
    return [e for e in policy["events"] if e["code"] == code and
            start <= date.fromisoformat(e["nav_date"]) <= as_of]

def confirmed_quality(code, as_of, policy):
    events = [e for e in active_events(code, as_of, policy) if e["type"] == "large_redemption"]
    if events:
        return {"status": "confirmed_event", "label": "历史净值含大额赎回异动",
                "lookback_start": start_of_lookback(as_of).isoformat(), "lookback_end": as_of.isoformat(),
                "events": events, "reason": "原始收益保留，事件处于三年比较窗口内，暂不参与同类排名。"}
    return None

def audit_history(code, records, as_of, policy):
    confirmed = confirmed_quality(code, as_of, policy)
    if confirmed:
        return confirmed
    start = start_of_lookback(as_of)
    base = {"lookback_start": start.isoformat(), "lookback_end": as_of.isoformat()}
    review = []
    returns = {}
    invalid = False
    for raw in records:
        try:
            day = datetime.fromtimestamp(int(raw["x"]) / 1000, TZ).date()
        except (KeyError, ValueError, TypeError, OverflowError, OSError):
            invalid = True
            continue
        if not start <= day <= as_of:
            continue
        try:
            change = float(raw["equityReturn"])
            if not math.isfinite(change) or change <= -100:
                raise ValueError("Invalid return")
        except (KeyError, ValueError, TypeError):
            invalid = True
            continue
        if day in returns and returns[day] != change:
            invalid = True
        returns[day] = change
        if abs(change) >= policy["stable_daily_review_threshold_pct"]:
            documented = any(e["type"] == "verified_non_distorting" and e["nav_date"] == day.isoformat()
                             for e in active_events(code, as_of, policy))
            if not documented:
                review.append({"nav_date": day.isoformat(), "daily_return_pct": change,
                               "corporate_action_hint": str(raw.get("unitMoney") or ""),
                               "source": f"https://fundf10.eastmoney.com/jjjz_{code}.html"})
    days = sorted(returns)
    complete = (not invalid and len(days) >= 600 and days[0] <= start + timedelta(days=14)
                and days[-1] == as_of
                and all((right - left).days <= 30 for left, right in zip(days, days[1:])))
    base["observations"] = len(days)
    if review:
        return {**base, "status": "review_required", "label": "历史净值异常待核查",
                "events": sorted(review, key=lambda e: e["nav_date"]),
                "reason": "达到异常复核线，原因未确认；不推定为大额赎回。"}
    if not complete:
        return {**base, "status": "incomplete", "label": "三年净值历史待核验",
                "events": [], "reason": "历史覆盖、完整性或最新日期不足，暂不参与同类排名。"}
    return {**base, "status": "screened", "label": "三年历史异常筛查通过",
            "events": [], "reason": "未触发当前复核规则，不代表历史已获独立核验。"}

def quarantine(fund, quality):
    """Copy raw data without carrying a misleading comparable score/signal."""
    result = dict(fund)
    for key in ("score", "score_components", "pre_score", "risk_label", "observation", "signal"):
        result.pop(key, None)
    result["history_quality"] = quality
    result["signal"] = "暂不参与同类排名"
    return result
