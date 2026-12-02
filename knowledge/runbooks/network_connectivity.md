# Network connectivity runbook

## Slow internet at a branch
Symptoms: web pages and cloud applications are slow for everyone at one branch.
1. Run a speed test from a wired laptop at the branch and note download, upload and latency.
2. Check link usage on the branch router for heavy traffic from backups, updates or video streaming.
3. Check the router for interface errors or a link that fell back to a lower speed.
4. Raise a case with the internet provider if speed is below the contracted level.

## Wifi keeps disconnecting
Symptoms: laptops and phones lose wifi every few minutes, often on one floor.
1. Check whether the drops happen near one access point or on one floor only.
2. Review the access point logs and channel interference from neighbouring networks.
3. Check that too many clients are not connected to a single access point.
4. Restart the access point outside busy hours and update its firmware if needed.

## DNS lookup failure
Symptoms: intranet sites cannot be reached by name, but reaching them by IP address works.
1. Test name resolution with nslookup against the company DNS servers.
2. Confirm the laptop uses the company DNS servers and not a home or public one.
3. Flush the DNS cache on the laptop and retry.
4. If many users are affected, check the health of the DNS servers and escalate to the network team.

## Proxy blocks pages
Symptoms: a website will not load and the user sees a block page or a proxy authentication prompt.
1. Read the block page for the category and rule that matched.
2. Confirm the site is needed for work and is safe.
3. Request a policy exception from the security team; do not bypass the proxy.
4. If every site fails, check that the proxy settings on the laptop are correct.

## Packet loss between sites
Symptoms: calls break up, file transfers stall, and ping between two sites shows lost packets.
1. Run a continuous ping and traceroute between the two sites and find the hop where loss starts.
2. Check interface error counters and duplex settings on the routers.
3. Check whether the loss follows a pattern such as business hours, which points to congestion.
4. Open a case with the carrier and attach the traceroute output.
