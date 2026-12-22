#!/usr/bin/env python3
"""Fetch and validate the latest IMOEX2 evening-session close from MOEX ISS."""
import json
import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen import ssl import certifi

BASE = "https://iss.moex.com/iss/history/engines/stock/markets/index/sessions/2/securities/IMOEX2.json"

def rows_from(block):
    if not isinstance(block, dict):
        return []
    cols = block.get("columns", [])
    data = block.get("data", [])
    return [dict(zip(cols, row)) for row in data]

def main():
    params = urlencode({
        "iss.meta": "off",
        "iss.only": "history,securities",
        "history.columns": "SECID,TRADEDATE,CLOSE,BOARDID",
        " сорт": "0",
    })
    # Request a bounded recent window; holidays/weekends are naturally skipped.
    from datetime import date, timedelta
    params = urlencode({
        "iss.meta": "off",
        "history.columns": "SECID,TRADEDATE,CLOSE,BOARDID",
        "from": (date.today() - timedelta(days=14)).isoformat(),
        "till": date.today().isoformat(),
    })
    url = BASE + "?" + params
    req = Request(url, headers={"User-Agent": "imoex2-evening-monitor/1.0"})
    context = 
    ssl.create_default_context(cafile=certifi.where())
    with urlopen(req, timeout=25, context=context) as response:
        payload = json.loads(response.read().decode("utf-8"))

    rows = rows_from(payload.get("history"))
    valid = []
    for row in rows:
        if row.get("SECID") != "IMOEX2":
            continue
        close = row.get("CLOSE")
        trade_date = row.get("TRADEDATE")
        if close in (None, "") or not trade_date:
            continue
        try:
            close_value = float(close)
            datetime.strptime(trade_date, "%Y-%m-%d")
        except (TypeError, ValueError):
            continue
        valid.append((trade_date, close_value, row.get("BOARDID")))

    if not valid:
        raise RuntimeError("MOEX ISS returned no valid IMOEX2 history close in the requested date range.")

    # Endpoint path explicitly selects sessions/2; select the latest dated row.
    trade_date, close_value, board_id = sorted(valid, key=lambda x: x[0])[-1]
    result = {
        "instrument": "IMOEX2",
        "trade_date": trade_date,
        "close": close_value,
        "session": 2,
        "session_description": "evening",
        "source": url,
        "board_id": board_id,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "validation": {
            "secid": "IMOEX2",
            "endpoint_session": 2,
            "close_is_numeric": True,
            "trade_date_is_valid": True
        }
    }

    out = "latest.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
