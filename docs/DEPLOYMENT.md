# Publication checklist

Use a public demonstration repository with synthetic data only. The app needs no secrets. Streamlit describes [Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud) as a free service. Use the free plan and skip any paid options.

## Publish the prepared local copy

1. Review `git status --short --branch` and `git ls-tree -r --name-only codex/publish`. The prepared `codex/publish` branch contains the tested tree with separate public commit metadata. The original development history stays local.
2. After the owner approves publication, sign in at [GitHub](https://github.com/new) as `kapilrpisal`. Create an empty public repository named `forma`. Leave the generated README, licence and ignore file options off. If the name is occupied, inspect the existing repository before proceeding.
3. Run the following in the original project directory. Push only the prepared branch. No force push is necessary.

```powershell
git remote add origin https://github.com/kapilrpisal/forma.git
git push -u origin codex/publish:main
```

If `origin` is already configured, verify its destination and skip the add command when it matches. For future development, start a branch from the published `main` history.

## Deploy

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) and connect the GitHub account with access to the repository.
2. Choose **Create app**, then **Yup, I have an app**. Select `kapilrpisal/forma`, `main` and `app.py`. Under **Advanced settings**, choose Python 3.12 and leave secrets empty. See [Streamlit's deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
3. Try `forma-data`, `forma-quality`, `forma-analytics` and `forma-kapil` in that order. Availability must be checked at deployment. Confirm public visibility and select **Deploy**.
4. Open the resulting URL signed out. Check for 2,562 records and 2,256 findings. Apply all eight options, check 897 remaining findings, export and reimport the workbook. Verify that a separate browser session opens with the untouched demo.
5. Once the live check passes, place the actual app link near the top of the README on the published branch. A requested subdomain alone does not establish a working URL.

## Local fallback

Run the commands in the [README](../README.md#run-and-test). The server listens on loopback. The application processes uploads on the machine running Streamlit, which is a remote host after deployment.
