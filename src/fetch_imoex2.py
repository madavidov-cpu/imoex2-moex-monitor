#!/usr/bin/env python3
"""Fetch the latest IMOEX2 evening-session close from MOEX ISS."""

import json
import os
import ssl
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi

MOEX_ISS_URL = (
    "https://iss.moex.com/iss/history/engines/stock/markets/"
    "index/sessions/2/securities/IMOEX2.json"
)
OUTPUT_FILE = "latest.json"
LOOKBACK_DAYS = 21


def decode_table(payload, table_name):
    """Convert an MOEX ISS table into a list of dictionaries."""
    table = payload.get(table_name)
    if not isinstance(table, dict):
        raise RuntimeError(f"MOEX ISS response has no valid '{table_name}' table.")

    columns = table.get("columns")
    rows = table.get("data")
    if not isinstance(columns, list) or not isinstance(rows, list):
        raise RuntimeError(f"MOEX ISS '{table_name}' table has an unexpected format.")

    return [dict(zip(columns, row)) for row in rows]


def fetch_history():
    """Fetch recent history from the endpoint explicitly selecting session 2."""
    today_utc = datetime.now(timezone.utc).date()
    start_date = today_utc - timedelta(days=LOOKBACK_DAYS)
    params = urlencode(
        {
            "iss.meta": "off",
            "history.columns": "SECID,TRADEDATE,CLOSE,BOARDID",
            "from": start_date.isoformat(),
            "till": today_utc.isoformat(),
        }
    )
    request_url = f"{MOEX_ISS_URL}?{params}"
    request = Request(
        request_url,
        headers={
            "User-Agent": "imoex2-evening-session-monitor/1.0",
            "Accept": "application/json",
        },
    )

        # Certificate verification stays enabled; use the maintained certifi CA bundle.
    ssl_context = ssl.create_default_context(cafile=certifi.where())

    max_attempts = 5
    retry_delays = (10, 20, 40, 60)

    for attempt in range(1, max_attempts + 1):
        try:
            with urlopen(request, timeout=60, context=ssl_context) as response:
                raw_data = response.read()
            break

        except HTTPError as exc:
            if 500 <= exc.code < 600 and attempt < max_attempts:
                delay = retry_delays[attempt - 1]
                print(
                    f"MOEX ISS returned HTTP {exc.code}. "
                    f"Retrying in {delay} seconds "
                    f"(attempt {attempt}/{max_attempts})...",
                    file=sys.stderr,
                )
                time.sleep(delay)
                continue

            raise RuntimeError(
                f"MOEX ISS returned HTTP {exc.code}: {exc.reason}"
            ) from exc

        except ssl.SSLError as exc:
            raise RuntimeError(
                f"TLS certificate validation failed: {exc}"
            ) from exc

        except (URLError, TimeoutError) as exc:
            if attempt == max_attempts:
                reason = exc.reason if isinstance(exc, URLError) else exc
                raise RuntimeError(
                    f"Could not connect to MOEX ISS after "
                    f"{max_attempts} attempts: {reason}"
                ) from exc

            delay = retry_delays[attempt - 1]
            print(
                f"MOEX ISS connection failed: {exc}. "
                f"Retrying in {delay} seconds "
                f"(attempt {attempt}/{max_attempts})...",
                file=sys.stderr,
            )
            time.sleep(delay)

    try:
        payload = json.loads(raw_data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("MOEX ISS did not return valid UTF-8 JSON.") from exc

    return request_url, payload


def select_latest_close(payload):
    """Validate returned IMOEX2 rows and select the latest available date."""
    valid_rows = []
    for row in decode_table(payload, "history"):
        if row.get("SECID") != "IMOEX2":
            continue

        trade_date = row.get("TRADEDATE")
        close_raw = row.get("CLOSE")
        if not trade_date or close_raw in (None, ""):
            continue

        try:
            parsed_date = date.fromisoformat(str(trade_date))
            close_value = float(close_raw)
        except (TypeError, ValueError):
            continue

        if close_value <= 0:
            continue

        valid_rows.append(
            {
                "trade_date": parsed_date,
                "close": close_value,
                "board_id": row.get("BOARDID"),
            }
        )

    if not valid_rows:
        raise RuntimeError(
            "No valid IMOEX2 closing value was returned by the session-2 endpoint "
            f"within the last {LOOKBACK_DAYS} days."
        )

    return max(valid_rows, key=lambda item: item["trade_date"])


def write_result(result):
    """Write latest.json atomically to avoid leaving a partial file."""
    directory = os.path.dirname(os.path.abspath(OUTPUT_FILE))
    fd, temporary_path = tempfile.mkstemp(
        prefix="latest-", suffix=".json", dir=directory
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temporary_path, OUTPUT_FILE)
    except Exception:
        try:
            os.unlink(temporary_path)
        except OSError:
            pass
        raise


def main():
    request_url, payload = fetch_history()
    latest = select_latest_close(payload)
    result = {
        "instrument": "IMOEX2",
        "trade_date": latest["trade_date"].isoformat(),
        "close": latest["close"],
        "session": 2,
        "session_description": "evening",
        "source": request_url,
        "board_id": latest["board_id"],
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "validation": {
            "secid": "IMOEX2",
            "endpoint_path_selects_session": 2,
            "trade_date_valid": True,
            "close_numeric_and_positive": True,
        },
    }
    write_result(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
