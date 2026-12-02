# Database operations runbook

## Query timeouts
Symptoms: application queries time out, reports run for hours, or users see timeout errors.
1. Find long running queries and blocking sessions.
2. Check the query plans for missing indexes or full table scans.
3. Look at recent schema or data changes that could have changed the plan.
4. Escalate to the database administrator before ending any session.

## Connection pool exhausted
Symptoms: applications report that no connections are available, and the database shows connections at the limit.
1. Compare the number of open connections with the pool and server limits.
2. Look for application code or jobs that do not close connections.
3. Check for a sudden traffic increase or a retry storm after an outage.
4. Raise the pool size only after the database administrator confirms the server can take it.

## Disk space almost full
Symptoms: the database volume is above 90 percent, writes may start to fail.
1. Identify the largest tables, indexes and log files.
2. Archive old logs according to the retention policy.
3. Request more storage through the change process.
4. Never delete database files by hand.

## Backup job failed
Symptoms: the nightly backup shows failed or did not finish.
1. Read the backup job log for the failure reason.
2. Check backup storage space, network path and credentials.
3. Run the backup again in a quiet period and confirm it completes.
4. Test that the backup can be restored and tell the database administrator.

## Replication lag
Symptoms: the replica or reporting database is minutes behind the primary and the lag keeps growing.
1. Check the replication status and the lag trend on the replica.
2. Look for a long running transaction or a huge batch job on the primary.
3. Check network latency and disk speed on the replica.
4. If lag keeps growing, escalate before reports start using stale data.

## Deadlock errors
Symptoms: applications fail with deadlock detected, usually while updating the same rows.
1. Capture the deadlock graph or log entry to see which statements conflict.
2. Check that the application updates tables and rows in a consistent order.
3. Shorten transactions and avoid user waits inside them.
4. Share the findings with the application team.
