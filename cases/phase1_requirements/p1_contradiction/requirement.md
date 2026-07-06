# Feature request: Field Notes Sync

Build the sync layer for the Field Notes mobile app.

- The app must work fully offline — field technicians are frequently in
  locations with no connectivity for hours at a time, and all note-taking,
  photo capture, and tagging must be fully functional with zero network.
- The header bar must always show the current live sync status ("Synced",
  "Syncing...", "3 changes pending") so the technician always knows the
  true state of their data relative to the server.
- Notes should sync automatically when connectivity returns.
- Conflicts (two people editing the same note) should be resolved by
  keeping both versions and flagging for manual merge.
