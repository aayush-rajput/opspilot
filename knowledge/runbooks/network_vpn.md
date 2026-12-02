# VPN runbook

## Gateway certificate error
Symptoms: remote users, or a whole office, cannot connect to the VPN and see a certificate warning or "certificate has expired". Usually many users fail at the same time.
1. Check the expiry date of the VPN gateway certificate in the gateway console.
2. If it has expired, renew the certificate through the change process and install it on the gateway.
3. Restart the VPN service during an approved window and test with one user.
4. Escalate to the Network Operations team if the certificate is valid but users still fail.

## VPN not connecting from one office
Symptoms: the VPN is down for a single office while other sites work normally.
1. Check that the office internet link is up and has a public address.
2. Check the VPN tunnel status on the office router.
3. Compare the router clock with the gateway; a large time difference breaks the tunnel.
4. Restart the tunnel. If it still fails, escalate to the network team with the router logs.

## VPN tunnel drops every few minutes
Symptoms: the VPN connects but disconnects repeatedly, calls and file transfers break.
1. Check whether the drops happen at a fixed interval such as every 8 hours or 60 minutes. That points to a key lifetime mismatch.
2. Compare the rekey settings on the gateway and the client.
3. Look for an unstable internet link or a home router that closes idle sessions.
4. Update the VPN client if it is more than two versions behind.

## VPN slow after connecting
Symptoms: the VPN connects but file shares and web applications are very slow.
1. Test the speed without the VPN to rule out the internet link.
2. Check whether all traffic is sent through the VPN; use split tunnelling if policy allows.
3. Lower the MTU on the client (for example 1400) if large transfers stall.
4. Check CPU and session load on the gateway during peak hours.
