# External destination identity review

Repo only. Never publish this file. Keep it outside the deploy workflow allowlist.

Purpose: Automated checks can confirm that a URL returns a response, but they cannot confirm that the destination content belongs to Rhett Dawson. LinkedIn returns 999 bot protection in `scripts/check-links.py`, and X may show a login wall or limited view. Use this checklist for manual confirmation.

## Destinations

Open each destination in a normal browser, signed in or signed out as the platform allows. Check the name, exact handle or URL slug, Boston location where shown, and Consultant at Deloitte where a role or employer is shown.

- **LinkedIn: https://www.linkedin.com/in/rhett-d-318785129/**
  - Labeled LinkedIn in Elsewhere and included in JSON-LD Person `sameAs`.
  - Confirm that the profile name is Rhett Dawson and the URL slug is exactly `rhett-d-318785129`. Check for Boston and Consultant at Deloitte where shown.
- **X: https://x.com/RhettDawson**
  - Labeled X / @RhettDawson in Elsewhere and included in JSON-LD Person `sameAs`.
  - Confirm that the profile name is Rhett Dawson and the handle is exactly `@RhettDawson`. Check for Boston and Consultant at Deloitte where shown.
- **Boston Capital Strategy: https://bostoncapitalstrategy.com**
  - Linked in Elsewhere prose and represented in JSON-LD as an authored WebSite node, not as Person `sameAs`.
  - Confirm that the URL matches exactly and the site presents itself as Rhett Dawson's capital planning writing. Check that it does not name a different author. Check for Boston and Consultant at Deloitte where location, role, or employer is shown.

A 200 status code alone, a search snippet alone, or a similar name alone does not confirm identity.

## Review procedure

1. During the weekly scrum, or whenever `scripts/check-links.py` reports a new warning, a destination changes its response, or a linked handle is reported changed, open each linked URL directly from the live homepage in a normal browser. Sign in or stay signed out as the platform allows.
2. Compare the URL, name, handle, location, and role where shown against `BRIEF.md` and the destination checks above. Confirm the Boston Capital Strategy writing and author as described above.
3. Check for signs of a renamed, moved, impersonated, or repurposed account or site.
4. Record the date and result for each destination in the run log. Record any mismatch or inability to confirm identity.
5. If any destination fails or cannot be confirmed, leave the published link as is. Do not change it on your own. Raise the mismatch or uncertainty to Rhett in the next scrum report.
6. Run `python3 scripts/verify-all.py`. A passing automated run does not replace this manual review.
