**Start with the source exports.** Record their export times and confirm that both cover the same device population. A difference can reflect timing or scope, not an incident.

| Finding | What to check |
| --- | --- |
| Inventory only | Confirm the serial and scope. Ask the authorized endpoint team to confirm enrollment. |
| MDM only | Check for replacements, retired assets, or inventory records that haven't been entered. |
| Missing or duplicate serial | Correct the source record first. FleetAudit skips comparisons on ambiguous serials. |
| Owner, location, or OS mismatch | Check the expected value with the relevant owner. Record the confirmed value before correcting the source. |
| Patch status needs review | Confirm the device's latest check-in and the meaning of the reported status with the endpoint team. FleetAudit doesn't check installed patches. |
| Missing field | Ask the source owner to fill in the missing value if it's required for tracking. |

Close the loop in the support ticket: write down which source was checked, who confirmed the outcome, and whether there is a follow-up owner. Re-export and rerun the audit after the correction. Do not enroll, wipe, or modify a device based on this report alone.
