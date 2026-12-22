# IMOEX2 evening-session monitor

A GitHub Actions job that checks the MOEX ISS history endpoint for `IMOEX2`,
session `2` (evening session), validates the returned record, and writes
`latest.json` to the repository root.

## Setup

1. Create a **public** GitHub repository named `imoex2-moex-monitor`.
2. Add all files from this archive, preserving their paths.
   If the mobile uploader hides `.github`, create
   `.github/workflows/update-moex.yml` using GitHub's **Add file → Create new file**
   editor and paste that file's contents.
3. In repository **Settings → Actions → General**, allow the workflow to
   create and approve pull requests / read and write repository contents
   (at minimum, set Workflow permissions to **Read and write permissions**).
4. Open **Actions**, enable workflows if prompted, then run
   **Update IMOEX2 evening close** manually once.
5. Check the workflow run and the generated `latest.json`.

The scheduled run is 22:00 UTC Monday–Friday, which is 03:00 the following
day in Chelyabinsk (UTC+5). It checks the latest available completed trading
date; weekends and holidays are handled by selecting the latest valid
evening-session record returned by MOEX.

## Important

- Only `sessions=2` is queried.
- The script does not substitute the main session or intraday values.
- If the API request fails or the response cannot be validated, the run fails
  and the previous `latest.json` is left untouched.
- A successful publication proves what MOEX ISS returned to GitHub. It does
  not yet prove that ChatGPT can fetch the public raw JSON URL; test that
  separately after setup.
