"""歷史資料存取：每個交易日一個 CSV，方便 git 追蹤與清理。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
HIST = DATA / "history"
PRICES = HIST / "prices"
INST = HIST / "inst"
MARKET = HIST / "market.csv"
PICKS = HIST / "picks.csv"
SAMEDAY = HIST / "sameday"   # 當日稍早抓到的個股資料（本益比、融資），同日重跑抓不到時沿用
CONFIG = ROOT / "config"

for p in (PRICES, INST, SAMEDAY):
    p.mkdir(parents=True, exist_ok=True)

MARKET_COLS = ["date", "taiex", "taiex_change", "taiex_change_pct", "value",
               "inst_foreign", "inst_trust", "inst_dealer", "inst_total", "margin_chg", "margin_bal",
               "tpex_index", "tpex_change", "tpex_change_pct", "tpex_value",
               "tpex_inst_foreign", "tpex_inst_trust", "tpex_inst_dealer", "tpex_inst_total", "tpex_margin_chg",
               "tpex_margin_bal",
               "fut_month", "fut_close", "fut_change", "fut_change_pct", "fut_oi_total", "fut_basis",
               "mtx_month", "mtx_close", "mtx_change", "mtx_change_pct", "mtx_oi_total",
               "mtx_retail_ratio", "mtx_retail_net", "mtx_retail_ratio_chg",
               "tmf_month", "tmf_close", "tmf_change", "tmf_change_pct", "tmf_oi_total",
               "tmf_retail_ratio", "tmf_retail_net", "tmf_retail_ratio_chg",
               "fut_foreign_oi", "fut_foreign_oi_chg", "fut_trust_oi", "fut_trust_oi_chg",
               "fut_dealer_oi", "fut_dealer_oi_chg", "pc_ratio", "pc_ratio_chg"]


def dates_in(folder: Path) -> list[str]:
    return sorted(p.stem for p in folder.glob("*.csv"))


def save_day(folder: Path, d: str, df: pd.DataFrame) -> None:
    df.to_csv(folder / f"{d}.csv", index=False)


def load_days(folder: Path, last_n: int | None = None) -> pd.DataFrame:
    ds = dates_in(folder)
    if last_n:
        ds = ds[-last_n:]
    frames = []
    for d in ds:
        df = pd.read_csv(folder / f"{d}.csv", dtype={"code": str})
        df.insert(0, "date", d)
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def trim(folder: Path, keep: int) -> None:
    ds = dates_in(folder)
    for d in ds[:-keep] if len(ds) > keep else []:
        (folder / f"{d}.csv").unlink()


def load_market() -> pd.DataFrame:
    if MARKET.exists():
        return pd.read_csv(MARKET, dtype={"date": str})
    return pd.DataFrame(columns=MARKET_COLS)


def market_row(d: str) -> dict:
    """某天已存的大盤數據（沒有就回傳空 dict）。"""
    m = load_market()
    old = m[m["date"] == d].to_dict("records")
    return old[0] if old else {}


def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and v != v)


def update_market(d: str, values: dict) -> None:
    """更新某天的大盤數據：只覆蓋有給、而且有值的欄位。
    同日重跑時，這次抓不到（None）的欄位會保留稍早那次的數值，不會被清空。"""
    row = market_row(d)
    row.update({"date": d, **{k: v for k, v in values.items() if not _blank(v)}})
    upsert_market(row)


def has_value(row: dict, key: str) -> bool:
    return key in row and not _blank(row[key])


def save_sameday(name: str, d: str, df: pd.DataFrame) -> None:
    """存當日抓到的個股資料（每種只留最新一天，檔案不會一直變多）。"""
    df.assign(date=d).to_csv(SAMEDAY / f"{name}.csv", index=False)


def load_sameday(name: str, d: str) -> pd.DataFrame | None:
    """讀回同一天稍早存的個股資料；日期不同或沒有檔案就回傳 None。"""
    f = SAMEDAY / f"{name}.csv"
    if not f.exists():
        return None
    df = pd.read_csv(f, dtype={"code": str, "date": str})
    df = df[df["date"] == d].drop(columns="date")
    return df if not df.empty else None


def upsert_market(row: dict) -> None:
    m = load_market()
    m = m[m["date"] != row["date"]]
    new = pd.DataFrame([{c: row.get(c) for c in MARKET_COLS}])
    m = new if m.empty else pd.concat([m, new], ignore_index=True)
    m.sort_values("date").to_csv(MARKET, index=False)


HOLIDAYS = HIST / "holidays.txt"


def load_holidays() -> set[str]:
    if HOLIDAYS.exists():
        return {x.strip() for x in HOLIDAYS.read_text().splitlines() if x.strip()}
    return set()


def save_holidays(h: set[str]) -> None:
    HOLIDAYS.write_text("\n".join(sorted(h)) + "\n")


# 台北時間這個鐘點以前開始的執行，視為「前一個交易日」的排程。
# GitHub 排程常延遲 10 小時以上，拖過午夜後若還用「今天」，當天還沒收盤會抓不到行情，前一天就整天漏掉。
SAME_DAY_FROM_HOUR = 14


def default_target(now: datetime) -> date:
    """沒指定日期時要處理的交易日（now 為台北時間）。

    14:00 以後：今天（週末照舊回傳今天，由呼叫端判斷不執行）。
    14:00 以前：往前找最近一個平日，略過 holidays.txt 已記錄的休市日。
    """
    d = now.date()
    if now.hour >= SAME_DAY_FROM_HOUR:
        return d
    holidays = load_holidays()
    d -= timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in holidays:
        d -= timedelta(days=1)
    return d


def load_picks() -> pd.DataFrame:
    if PICKS.exists():
        return pd.read_csv(PICKS, dtype={"date": str, "code": str})
    return pd.DataFrame(columns=["date", "strategy", "code", "name", "close"])


def replace_picks(d: str, picks: pd.DataFrame) -> None:
    p = load_picks()
    p = p[p["date"] != d]
    if not picks.empty:
        p = picks if p.empty else pd.concat([p, picks], ignore_index=True)
    p.sort_values(["date", "strategy", "code"]).to_csv(PICKS, index=False)


def load_groups() -> list[str]:
    """分組清單（依 config/groups.json 的順序），再補上自選股裡出現但清單沒有的分組。"""
    import json
    groups: list[str] = []
    f = CONFIG / "groups.json"
    if f.exists():
        try:
            groups = [str(g).strip() for g in json.loads(f.read_text(encoding="utf-8")).get("groups", []) if str(g).strip()]
        except (ValueError, AttributeError):
            groups = []
    for g in load_watchlist()["group"]:
        if g and g not in groups:
            groups.append(g)
    return groups


def load_watchlist() -> pd.DataFrame:
    f = CONFIG / "watchlist.csv"
    if not f.exists():
        return pd.DataFrame(columns=["code", "name", "group", "note"])
    w = pd.read_csv(f, dtype=str).fillna("")
    w = w.rename(columns={"代號": "code", "名稱": "name", "分組": "group", "備註": "note"})
    for c in ("code", "name", "group", "note"):
        if c not in w:
            w[c] = ""
    w["code"] = w["code"].str.strip()
    w["group"] = w["group"].str.strip()
    return w[w["code"] != ""][["code", "name", "group", "note"]].drop_duplicates("code")
