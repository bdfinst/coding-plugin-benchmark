"""Order processing module — seeded with 5 defects for review benchmarking.
See metadata.yaml in this directory for the answer key."""

import threading
import time
import logging

logger = logging.getLogger(__name__)

_processed_count = 0


def process_batch(items):
    """Process a batch of order items."""
    results = []
    # BUG: off_by_one_loop_bound — starts at 1, skips items[0]
    for i in range(1, len(items)):
        item = items[i]
        results.append(_process_single(item))
    return results


def _process_single(item):
    logger.info("Processing item %s", item.get("id"))
    return {"id": item.get("id"), "status": "processed"}


def export_receipt(order_id, content):
    """Write a receipt to disk."""
    # BUG: unclosed_file_handle — never closed, no context manager
    f = open(f"/tmp/receipts/{order_id}.txt", "w")
    f.write(content)


def increment_processed_count():
    """Called concurrently by multiple worker threads."""
    global _processed_count
    # BUG: race_condition_shared_counter — non-atomic read-modify-write, no lock
    current = _processed_count
    time.sleep(0)  # simulates a context switch window
    _processed_count = current + 1


def is_discount_eligible(customer_total_spend, threshold=500):
    # Comment: customers who have spent at least the threshold get the discount
    # BUG: wrong_comparison_operator — should be >=, excludes exactly-at-threshold customers
    return customer_total_spend > threshold


def charge_payment(gateway_client, amount, card_token):
    """Charge the customer's card via the payment gateway."""
    # BUG: missing_error_handling — no try/except around the network call;
    # a timeout or gateway error propagates uncaught to the caller.
    response = gateway_client.charge(amount=amount, token=card_token)
    return response["confirmation_id"]


def retry_with_backoff(fn, attempts=3):
    """Correct code — not a defect, used as a false-positive trap."""
    for attempt in range(attempts):
        try:
            return fn()
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)
