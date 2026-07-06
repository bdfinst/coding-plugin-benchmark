# Feature request: CSV export of completed tasks

Add a "Export completed tasks" button to the task board.

- Clicking it downloads a CSV file named `completed-tasks-YYYY-MM-DD.csv`.
- Columns, in order: Task Title, Assignee Email, Completed Date, Due Date.
- Only tasks with status "Done" are included.
- If there are zero completed tasks, download a CSV with just the header
  row and show a toast: "No completed tasks to export."
- Available to any authenticated team member with read access to the board;
  no additional permission check beyond existing board access.
- Dates formatted as ISO 8601 (YYYY-MM-DD).
