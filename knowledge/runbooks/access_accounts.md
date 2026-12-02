# Account access runbook

## Locked account
Symptoms: the account is locked after repeated wrong password attempts and the user cannot sign in.
1. Verify the identity of the person using the approved verification steps.
2. Unlock the account in the directory service.
3. Check for old saved passwords on phones, mail apps or mapped drives that keep retrying.
4. If the account locks again within an hour, review the lockout source in the directory logs.

## Forgotten password
Symptoms: the user does not remember the password and cannot sign in.
1. Verify the identity of the person.
2. Send them to the self-service password reset page.
3. If self-service is not available, reset the password through the help desk process and force a change at next sign-in.

## MFA code not arriving
Symptoms: the one-time code or approval prompt never reaches the phone, so sign-in cannot finish.
1. Check the registered phone number and mobile network signal.
2. If an authenticator app is used, check that the phone clock is set automatically.
3. Try another method such as a hardware token or a backup code.
4. After verifying identity, re-register the MFA method.

## Missing permission or group access
Symptoms: access denied on a folder, portal or application; a new joiner or new project needs access.
1. Confirm what access is needed and who owns the resource.
2. Get written approval from the resource owner or the manager.
3. Add the user to the correct security group; never grant admin rights unless approved.
4. Ask the user to sign out and in again so the new group takes effect.

## Single sign on redirect loop
Symptoms: the browser keeps bouncing between the application and the login page.
1. Clear cookies for the application and the identity provider, or test in a private window.
2. Check that the computer clock is correct.
3. Check the identity provider status for a wider problem.
4. If one application fails for many users, escalate to the identity team.

## Removing access for leavers
Symptoms: a manager asks for an employee who has left to lose all access.
1. Confirm the request comes from HR or the manager through the ticketing system.
2. Disable the account and revoke active sessions and tokens.
3. Remove the user from groups and shared mailboxes, and transfer data ownership.
4. Record the completion time for audit.
