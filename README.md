# QueueCTL - CLI Background Job Queue System

A minimal, production-grade CLI-based job queue system built with Python. Supports enqueuing jobs, multiple workers, retries with exponential backoff, Dead Letter Queue (DLQ), and persistent storage using SQLite.

## Tech Stack
- Python 3.8+
- SQLite for persistence
- Click for CLI
- Multiprocessing for workers
- Subprocess for job execution

## Setup Instructions
1. Clone the repo: `git clone <your-repo-url>`
2. Install dependencies: `pip install click`
3. Run commands: `python -m queuectl.main <command>` (or add to PATH)

The system uses `queuectl.db` for jobs and `config.json` for settings.

## Usage Examples

### Enqueue a Job
python -m queuectl.main enqueue '{"id":"job1","command":"echo Hello World"}'
Output: `Job 'job1' enqueued.`

### Start Workers
python -m queuectl.main worker start --count 2
Blocks until Ctrl+C or stop command.

### Stop Workers
python -m queuectl.main worker stop

### Status
python -m queuectl.main status
Output:
Job Status Summary:
pending: 1
processing: 0
completed: 2
failed: 0
dead: 1

### List Jobs
python -m queuectl.main list --state pending
Outputs JSON of matching jobs.

### DLQ List
python -m queuectl.main dlq list

### Retry DLQ Job
python -m queuectl.main dlq retry job1

### Config
python -m queuectl.main config set max-retries 5

## Architecture Overview
- Storage: SQLite (queuectl.db) with jobs table and dlq table.
- Job Lifecycle:
  1. Enqueue → pending
  2. Worker picks pending or due failed → processing
  3. Execute via subprocess
  4. Success → completed
  5. Fail → retry or DLQ
- Workers: multiprocessing, polls every 1 sec.
- Config: JSON defaults.

## Testing Instructions
1. Run python test.py
2. Manual tests:
   - sleep job
   - fail job
   - DLQ retry
   - restart system
   - multi-worker scenario

Verify DB:
sqlite3 queuectl.db "SELECT * FROM jobs;"

## Demo
Google Drive demo (replace link).

## Evaluation Notes
Complete CLI job queue with retry, workers, DLQ, config.