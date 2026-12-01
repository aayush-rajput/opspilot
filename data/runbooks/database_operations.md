# Database operations runbook (sample)

## Query timeouts
1. Find long running queries and blocking sessions.
2. Check query plans for missing indexes.
3. Escalate to the database administrator before ending any session.

## Connection pool exhausted
1. Check the number of open connections against the pool limit.
2. Look for application code that does not close connections.

## Disk space almost full
1. Identify the largest tables and log files.
2. Archive old logs according to the retention policy.
3. Request more storage. Never delete database files by hand.

## Backup job failed
1. Read the backup job log for the failure reason.
2. Check backup storage space and credentials.
3. Run the backup again and verify it can be restored.
