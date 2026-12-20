# Deployment and verification

[Open Forma](https://forma-data.streamlit.app/) · [View the source](https://github.com/kapilrpisal/forma)

The public demo runs on the free [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud) service. It uses synthetic data and needs no secrets.

## Update the existing app

Start from the published `main` history. Run the [tests](../README.md#run-and-test) and review the changes before pushing to `main`. Keep uploads, local environments, secrets and personal data out of Git. Use the existing app in **My apps** to check build logs.

## Reproduce the deployment

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with a GitHub account that can deploy the repository.
2. Choose **Create app**, then **Deploy a public app from GitHub**. The current app uses `kapilrpisal/forma`, branch `main` and entry point `app.py`. For a separate copy, select your fork.
3. Select Python 3.12 in **Advanced settings**, leave secrets empty and save. The published app uses `forma-data`. Choose an available subdomain for a separate copy and select **Deploy**. See [Streamlit's deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

## Verify signed-out access

1. Open the public URL signed out. Check for an empty workspace and a visible file uploader. Download the sample CSV and upload it. Confirm the mapping with suggested rules.
2. Expect eight products, six violations and 55 checks. Preview the initial cleaning selections. Check 15 operations, one resolved finding and five remaining. Apply the proposal.
3. Prepare the workbook and download it and the current CSV. Reopen both. Check for eight records and nine original headers, ID `00017`, corrected title `Travel mug`, price 18.50 and code CAD. Check that the conflicting euro price was preserved.
4. Use **Upload** to load **Cleaned Data** and the saved JSON. A separate browser session should open empty.

### Optional Chrome automation

Use a development environment with the pinned requirements, Google Chrome and Playwright for Python (tested with 1.66.1). Playwright is not needed on the hosting service. From the project root, run `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8783` in one terminal. In another terminal with the same environment, run the desired scenarios.

```bash
python -m tests.browser_release sample
python -m tests.browser_release multi
python -m tests.browser_release editor
python -m tests.browser_release mobile
python -m tests.browser_release cloud
```

The first four target localhost. Only `cloud` targets the public app. It downloads the synthetic sample, uploads it, validates it, previews and applies cleaning and reopens the downloaded outputs. The multi-sheet scenario covers JSON reuse, manual correction, undo, reset, reimport, session isolation and rejected replacements locally. Outputs go to the ignored `.qa` directory.

## Local fallback

Run the commands in the [README](../README.md#run-and-test). The server listens on loopback. The application processes uploads on the machine running Streamlit, which is a remote host after deployment.
