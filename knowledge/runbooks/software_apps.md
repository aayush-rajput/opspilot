# Office applications runbook

## Outlook crashes opening attachments
Symptoms: Outlook closes or hangs as soon as an email with an attachment is opened.
1. Start Outlook in safe mode to test without add-ins.
2. Disable add-ins one at a time and find the one that crashes it.
3. Run the Office repair tool, then recreate the mail profile if the crash continues.
4. Check that the preview pane is not trying to open the attachment automatically.

## Teams microphone not detected
Symptoms: other people cannot hear the user in a Teams meeting.
1. Check the microphone permission in the operating system privacy settings.
2. Select the correct microphone in Teams device settings and run a test call.
3. Check that the headset is not muted by its own button.
4. Restart Teams and update the audio driver if the device is still missing.

## Software installation error
Symptoms: an installer or update stops with an error code.
1. Note the exact error code and check free disk space.
2. Restart the laptop and retry the installation with administrator rights approved by the service desk.
3. Check whether security software blocked the installer.
4. Clear the temporary installer folder and reinstall.

## Excel freezes on save
Symptoms: Excel stops responding when saving a large workbook.
1. Check whether the file is on a network share or a synced folder and save a local copy to test.
2. Open Excel in safe mode and disable add-ins.
3. Switch calculation to manual, remove unused formatting, and convert the file to the binary format if it is very large.
4. Run the Office repair tool.

## Application licence expired
Symptoms: an application shows a licence expired or unlicensed product message.
1. Check the licence assignment of the user in the licence portal.
2. If the licence is missing, request approval from the application owner.
3. Ask the user to sign out and in again to refresh the licence.
4. Escalate to the procurement team if the pool has no free licences.

## Antivirus blocks a tool
Symptoms: security software quarantines or blocks a legitimate work tool.
1. Check the security console for the detection name and the file path.
2. Confirm with the tool owner that the file is genuine.
3. Request an exclusion from the security team with the file hash; do not disable the antivirus.
4. Restore the file only after security approves.
