# Deploy and verify managed apps

## Prepare

Use the existing HTTPS public origin, FastAPI service account and persistent signing directory. Install the updated Python requirements. On a build machine with Go, run `python -m server.scripts.build_cloud_clients` and copy the three outputs in `server/engine/_cloud_clients/` alongside the deployed source. The Docker build includes this step. Android needs the existing SDK, JDK and apksigner. Managed uploaded HTML needs a separately hosted SITE_PUBLIC_BASE_URL.

Enable management with `CLOUD_MANAGEMENT=1`. For an initial production smoke test set `CLOUD_PILOT_APP` to one operator-owned app ID. Its owner can use the direct management URL while general discovery remains disabled. Remove that setting after verification. Set `PUBLIC_BASE_URL` to the canonical HTTPS origin. The default Android provider is ntfy.sh. Additional operator-approved HTTPS hosts using ntfy-compatible endpoint paths can be listed in `CLOUD_PUSH_HOSTS`. Android users install and select a UnifiedPush distributor. Desktop users opt in through the per-app start menu or desktop actions.

For regional statistics, download and decompress the [DB-IP Country Lite MMDB](https://db-ip.com/db/download/ip-to-country-lite), check the published checksum, copy it to a service-readable private directory and set `CLOUD_COUNTRY_DB` to the file. The device dashboard attributes the data to DB-IP. A trusted edge that removes external country headers and sets its own may alternatively use `CLOUD_TRUST_COUNTRY_HEADER=1`. Unknown addresses remain unclassified.

## Release

1. Back up the deployed code, environment, signing files and application data. Take coherent SQLite backups using the SQLite backup API or stop the service for a cold backup. Store sensitive backups outside the served directory.
2. Verify backup integrity and rehearse opening a copy of the previous database with the new schema. Deploy the reviewed merge SHA, install dependencies in the service environment and add the compiled desktop helpers. Keep existing production data and certificates.
3. Restart the service. Check `/healthz`, `/readyz`, homepage, an ordinary download, and a managed pilot app. Claim the pilot, rebuild through the update form, test a private build, then publish a platform release. Verify a license redemption, close the app window, send a system notice and confirm a client receipt. Rebuild with a higher version, verify the update page and install, then withdraw the minimum-version policy.
4. The CI workflow supports a manually dispatched production smoke test with an operator-owned app ID and managed version. Its Windows and Linux jobs subscribe temporary installations and confirm background delivery through the deployed API. The Android check additionally needs a device with an active distributor. Check the operator dashboard for platform-specific receipts.
5. Expose the workspace and recheck the production asset revisions. Cloud policy and owner responses must bypass intermediary caches. Avoid caching installation and owner bearer credentials. Monitor `cloud_dispatch_error`, signing failures, disk space, queue health and receipt totals.

## Rollback

Pause new releases, retract affected notices, and withdraw any incompatible minimum versions. Keep the control endpoints available to already installed managed clients when rolling back a UI change. Setting `CLOUD_MANAGEMENT=0` disables owner mutations and the sender. For a binary rollback restore the previous code and service environment, restart and check readiness. Preserve the cloud database and signing files during rollback. Restore application data from the verified backup only when required for recovery and reconcile writes since that backup. Reinstalling the previous ordinary package may require rebuilding it with a higher Android version code and the same signing key.
