# Feature request: Bulk Tag Assignment

Add an endpoint that accepts a list of item IDs and a tag name, and applies
that tag to all listed items.

- Input: `{ "item_ids": [...], "tag": "..." }`
- Output: confirmation of how many items were tagged.
- Tag names are case-insensitive and should be normalized to lowercase
  before storage.
