# VPN runbook (sample)

## Gateway certificate error
Symptoms: remote users or a whole office cannot connect to the VPN and see a certificate error.
1. Check the expiry date of the VPN gateway certificate.
2. If expired, renew the certificate and install it on the gateway.
3. Restart the VPN service and test with one user.

## VPN not connecting from one office
Symptoms: VPN is down for a single office while other sites work.
1. Check that the office internet link is up.
2. Check the VPN tunnel status on the office router.
3. Restart the tunnel. If it still fails, escalate to the network team.
