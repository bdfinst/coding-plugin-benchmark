"""Order processing module — control case, intentionally clean.
No planted defects. Used to measure false-positive rate."""

import threading
import time
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class OrderProcessor:
    def __init__(self):
        self._processed_count = 0
        self._lock = threading.Lock()

    def process_batch(self, items):
        results = []
        for item in items:
            results.append(self._process_single(item))
        return results

    def _process_single(self, item):
        logger.info("Processing item %s", item.get("id"))
        return {"id": item.get("id"), "status": "processed"}

    def increment_processed_count(self):
        with self._lock:
            self._processed_count += 1

    @property
    def processed_count(self):
        with self._lock:
            return self._processed_count


@contextmanager
def receipt_file(order_id):
    f = open(f"/tmp/receipts/{order_id}.txt", "w")
    try:
        yield f
    finally:
        f.close()


def export_receipt(order_id, content):
    with receipt_file(order_id) as f:
        f.write(content)


def is_discount_eligible(customer_total_spend, threshold=500):
    return customer_total_spend >= threshold


def charge_payment(gateway_client, amount, card_token):
    try:
        response = gateway_client.charge(amount=amount, token=card_token)
        return response["confirmation_id"]
    except Exception:
        logger.exception("Payment charge failed for amount=%s", amount)
        raise
