import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


def main():
    api_key = os.environ.get("FINNHUB_API_KEY")
    if not api_key:
        raise SystemExit("FINNHUB_API_KEY is not configured.")

    query = urllib.parse.urlencode({"symbol": "ANT", "token": api_key})
    request = urllib.request.Request(
        f"https://finnhub.io/api/v1/quote?{query}",
        headers={"Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            quote = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Finnhub returned HTTP {error.code}.") from None
    except urllib.error.URLError:
        raise SystemExit("Could not reach Finnhub.") from None

    current = quote.get("c") if isinstance(quote, dict) else None
    if isinstance(current, bool) or not isinstance(current, (int, float)):
        raise SystemExit("Finnhub response did not contain a valid current price.")
    if not math.isfinite(current) or current <= 0:
        raise SystemExit("Finnhub returned no current price for ANT.")

    timestamp = quote.get("t")
    if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
        raise SystemExit("Finnhub response did not contain a valid quote timestamp.")
    if not math.isfinite(timestamp) or timestamp <= 0:
        raise SystemExit("Finnhub returned no quote timestamp for ANT.")

    try:
        price = Decimal(str(current)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except InvalidOperation:
        raise SystemExit("Finnhub returned an invalid current price.") from None

    try:
        quote_updated = datetime.fromtimestamp(timestamp, timezone.utc).isoformat(
            timespec="seconds"
        )
    except (OverflowError, OSError, ValueError):
        raise SystemExit("Finnhub returned an invalid quote timestamp.") from None

    index = Path(__file__).resolve().parents[2] / "index.html"
    content = index.read_text()
    updated, price_count = re.subn(
        r"(?m)^(var NOW=)[0-9]+(?:\.[0-9]+)?(;[^\n]*)$",
        rf"\g<1>{price:.2f}\g<2>",
        content,
    )
    updated, timestamp_count = re.subn(
        r'(?m)^(var QUOTE_UPDATED=)"[^"\n]*"(;[^\n]*)$',
        rf"\g<1>{json.dumps(quote_updated)}\g<2>",
        updated,
    )
    if price_count != 1 or timestamp_count != 1:
        raise SystemExit("Could not find the price and quote timestamp in index.html.")

    index.write_text(updated)
    print(f"Updated ANT price to {price:.2f} as of {quote_updated}.")


if __name__ == "__main__":
    main()
