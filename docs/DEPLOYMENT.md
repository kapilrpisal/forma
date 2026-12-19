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

1. Open the public URL in a fresh browser session. Check for 2,562 records and 2,256 findings.
2. Preview all eight rules in **Cleaning Studio**. Expect 1,588 operations, 1,359 findings resolved and zero new findings. Apply the changes.
3. In **Export**, prepare and download the workbook. Use **Import catalogue** to load its **Cleaned Data** sheet. Confirm 2,562 records, 897 findings and 650 records needing review.
4. Open an independent browser session and confirm that the original demo still has 2,256 findings.

## Local fallback

Run the commands in the [README](../README.md#run-and-test). The server listens on loopback. The application processes uploads on the machine running Streamlit, which is a remote host after deployment.
