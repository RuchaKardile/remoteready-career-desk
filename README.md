# RemoteReady — International Career Desk

A personal job-search dashboard for an India-based applicant targeting international remote opportunities and visa-supported relocation roles.

## What it does
- Separates remote roles explicitly available in India from relocation opportunities.
- Filters Business Analyst roles first, with BI/Data, Operations and Product Analyst roles as complementary tracks.
- Shows listing source, age, location eligibility, sponsorship signal and application link.
- Includes a transparent keyword-based CV match indicator and an application tracker.
- Keeps profile and application data in the browser; export backups regularly.

## Daily job-feed refresh
The GitHub Actions workflow at `.github/workflows/refresh-jobs.yml` runs daily at 08:00 India Standard Time (02:30 UTC). It fetches public feeds, filters for relevant recent roles, then commits changes to `jobs.json`. It can also be run manually under Actions → Refresh daily job feed.

Sources used by the updater: Remotive, Remote OK and Arbeitnow. The updater treats remote status alone as insufficient proof that an employer accepts applicants in India. Verify every vacancy on the employer's official career page before applying. Sponsorship flags are leads to verify, not a guarantee.

## Publish with GitHub Pages
In repository Settings → Pages, choose **Deploy from a branch**, select `main` and `/(root)`, then save. The site is served from `index.html` and reads `jobs.json` from the same origin.

Under Settings → Actions → General → Workflow permissions, enable **Read and write permissions** so the scheduled workflow can update `jobs.json`.

## Privacy and limitations
No CV upload or login is required. Local profile and application data are stored in browser localStorage. Keyword matching is an indicative heuristic, not an AI assessment or an employment prediction. Country eligibility, sponsorship, salary, vacancy status and contract terms must be confirmed on the employer's live listing.

A separate daily ChatGPT job-search report is scheduled at 08:00 IST. It does not automatically sync into this static website.
