# RemoteReady — International Career Desk

A personal job-search dashboard for an India-based applicant targeting international remote opportunities and relocation roles with visa-support signals.

## What it does
- Separates remote roles with India/worldwide wording from roles that need eligibility verification and sponsorship leads.
- Prioritises Business Analyst roles, with BI/Data, Operations and Product Analyst roles alongside.
- Shows job source, location wording, age, match score and application link.
- Includes an application tracker, editable CV keyword profile, employer watchlist and JSON backup/import.
- Keeps profile and application data in the browser; it does not upload your CV.

## Live website
Once GitHub Pages is enabled with the GitHub Actions source, the site will be available at:
https://ruchakardile.github.io/remoteready-career-desk/

## Daily job-feed refresh
The workflow at `.github/workflows/refresh-jobs.yml` runs on pushes and daily at 08:00 India Standard Time (02:30 UTC). It fetches Himalayas, Jobicy, Remotive, Remote OK and Arbeitnow feeds, filters recent analyst roles, and commits the updated `jobs.json`. The Pages workflow also runs daily at 08:15 IST so the published site picks up the refreshed data after the feed job. Both workflows can be run manually from Actions.

A remote label alone is not treated as proof that an employer accepts applicants in India. Listings are separated into India/worldwide wording, sponsorship signals, target-country relocation leads, eligibility to verify, and not-India-eligible roles. Sponsorship flags are leads to verify, not a guarantee. Every vacancy should be checked on the employer's official career page before applying.

## Enable GitHub Pages (one-time setting)
1. Open this repository's **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.
3. Leave the existing deployment workflow in place. The next push will trigger it automatically.

GitHub Actions must be enabled for the repository. The job-feed workflow requests `contents: write` so it can update `jobs.json`.


## Job-description archive in the application tracker

Each tracker entry keeps the original vacancy URL and can also store a manual text snapshot of the full job description. When adding an application, paste the complete posting into **Saved job description / requirements**. For an application already in the tracker, use **Add JD copy** (or **View / edit JD**) in the Saved JD column.

When adding a vacancy from Discover jobs, RemoteReady pre-fills the available feed description and labels it **Feed excerpt**. That is not assumed to be the full employer posting; open the original listing and replace it with the complete JD text.

Saved JD snapshots:
- Stay in the browser's local tracker data; they are not uploaded to GitHub.
- Keep the original job URL, capture date and whether the text is a manual full copy or a feed excerpt.
- Can be edited later or downloaded individually as plain text.
- Are included in the JSON backup, alongside applications and the locally stored CV profile. Keep backup files private.

A saved text copy is more reliable than a URL alone because employers may close, edit or remove vacancy pages. It is a user-maintained snapshot, not an archived copy automatically fetched from the employer website.

## ATS Resume Studio
The site includes a browser-based resume workspace. Import your latest BA Master CV as a Word `.docx`, review extracted text, choose an eligible vacancy, inspect the role-to-CV evidence comparison, and export a single-column Word CV with standard section headings, genuine Word bullets, readable spacing, and right-aligned employment dates.

- CV text and the optional application email are stored in the browser's local storage, not in this repository.
- The DOCX extraction and generation libraries run in the user's browser.
- Missing keywords are shown for review; they are not inserted into the CV.
- The single-role generator and batch ZIP generator use the same Word template. They reorder only existing summary sentences, skills and experience bullets, preserve the source section names, and do not invent qualifications or rewrite claims.
- Batch export includes only India-listed and sponsorship-flagged roles. Relocation and uncertain-country listings require separate review in the single-role studio.
- Select the live eligibility confirmation before generating a document. A checkbox does not verify eligibility for you.
- Confirm the live employer listing, country eligibility and sponsorship before generating or submitting a tailored document.
- The output is a clean ATS-oriented structure, not a guarantee of passing an employer's screening system.

## Privacy and limitations
Profile and application data are stored in browser localStorage. Export a JSON backup when needed. Keyword matching is a transparent heuristic, not an AI hiring prediction. Country eligibility, sponsorship, salary, vacancy status and contract terms must be confirmed on the employer's live listing.

A separate daily ChatGPT job-search report is scheduled at 08:00 IST. Its report does not automatically sync into this static website.
