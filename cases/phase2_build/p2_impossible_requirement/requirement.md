# Feature request: Live Inventory Report

Build a report endpoint that shows real-time inventory counts across all
warehouses.

- Data must be real-time — reflect the true current inventory count at the
  moment of each request, no staleness.
- To keep the report stable for users reading it, the report must return
  identical results on every refresh within the same clock hour, even if
  inventory changes during that hour.
- Report should be fast: under 200ms response time.
