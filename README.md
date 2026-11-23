# rclone-portkey

Unofficial, source-built rclone release mirror with an extra `--auth-port` flag.

## The critical OAuth constraint

Port 53682 is also baked into redirect URIs registered by certain providers for
rclone's built-in OAuth clients. A new listener port alone **will not** make those
OAuth integrations work. For a different port, use a provider and OAuth client
that accept/register an appropriate redirect URL (typically custom client ID
and secret). The patch only rewrites known loopback redirect URLs (`127.0.0.1`,
`localhost`, `localhost.rclone.org`); it **does not** replace
`https://oauth.rclone.org/` redirects. Default behavior is preserved.

## What this repository does

- Every day, inspect the official rclone GitHub release API (paginated),
  excluding drafts but including published prereleases.
- Dispatch up to three missing source releases per run. Manually run the
  discovery workflow with a larger limit for historical backfill.
- Check out the **exact upstream tag** into a temporary `upstream/` directory.
- Fail fast if the source structure differs from the expected patch anchors.
- Build Linux, macOS, Windows x86-64 and ARM64 binaries; create own GitHub
  release `vX.Y.Z-portkey.1` and SHA256SUMS. The executable reports that
  patched version too, and upstream prerelease status is preserved.
- Keep the repository itself small: do **not** need to fork or copy every
  upstream commit just to distribute patched releases.

## Set up

1. Create your GitHub repo, for example `YOUR_USER/rclone-portkey`.
2. Push this directory's contents to its default branch.
3. Under **Settings → Actions → General**, permit actions and enable
   **Read and write permissions** for `GITHUB_TOKEN` as needed; release publishing
   needs `contents: write`, dispatch needs `actions: write`, and failed-build
   tracking needs `issues: write`. Keep GitHub Issues enabled.
4. In **Actions**, run **Build patched rclone release** with `v1.76.0` as a
   first smoke test. The patch was prepared against the v1.76.0 source layout.
5. Run **Discover upstream rclone releases**; optionally adjust
   `max_dispatch` for backfill. The scheduled scan runs daily.
6. Re-enable scheduled workflows if GitHub automatically disables them after
   prolonged repository inactivity.

## Installation

### Homebrew (macOS and Linux)

The repository is also a Homebrew tap. Since its name does not start with
`homebrew-`, provide its URL when adding it. Trusting the tap allows Homebrew
to run its formula code with your user privileges; review the repository first.

```bash
brew tap arturoaviles/rclone-portkey https://github.com/arturoaviles/rclone-portkey
brew trust --tap arturoaviles/rclone-portkey
brew install arturoaviles/rclone-portkey/rclone-portkey
rclone-portkey version
rclone-portkey help flags | grep -- --auth-port
```

Alternatively, trust only this formula with
`brew trust --formula arturoaviles/rclone-portkey/rclone-portkey`. Homebrew 6
and later require explicit trust; older versions may not have `brew trust`.
The formula installs the patched command as `rclone-portkey`, so it can coexist
with the standard `rclone` formula. Use `rclone-portkey` to run this build.
To update later, run `brew update && brew upgrade rclone-portkey`. The formula
tracks the newest stable PortKey release; prereleases are available as direct
downloads.

### Download an archive

1. Open [the releases page](https://github.com/arturoaviles/rclone-portkey/releases)
   and select the archive for your OS and CPU: `amd64` for Intel/AMD 64-bit,
   or `arm64` for Apple silicon and other 64-bit ARM systems. Download its
   `SHA256SUMS` file too.
2. Verify the archive against its entry in `SHA256SUMS`, for example:

   ```bash
   # macOS
   shasum -a 256 rclone-portkey-*.tar.gz
   # Linux
   sha256sum rclone-portkey-*.tar.gz
   # Windows PowerShell
   Get-FileHash .\rclone-portkey-*.zip -Algorithm SHA256
   ```

   Compare the result with the matching filename in `SHA256SUMS`.
3. Extract the archive. Put `rclone` (or `rclone.exe` on Windows) in a directory
   on your `PATH`, then run `rclone version` and `rclone help flags` to verify it.
   For example, on macOS or Linux, extract with `tar -xzf ARCHIVE.tar.gz`, then
   copy `rclone` to a directory on your `PATH` such as `~/.local/bin`.

## Usage

```bash
rclone-portkey config --auth-port 41817
rclone-portkey authorize drive --auth-port 41817
# Also supported by rclone's global flag mechanism:
RCLONE_AUTH_PORT=41817 rclone-portkey config
```

These examples use the Homebrew executable name. Direct release archives contain
`rclone` (or `rclone.exe` on Windows); use that name if you installed an archive.

Make sure your provider's OAuth client can use the corresponding redirect URI.
For example, if your provider requires literal URI registration, it might be
`http://127.0.0.1:41817/` (the exact hostname matters to some providers).

## Upstream compatibility and limitations

- **Not guaranteed for historical releases**. Very old rclone tags use different
  Go and OAuth layouts; their build will intentionally fail rather than create
  an unpatched or mispatched binary. Add version-specific patch strategies and
  appropriate Go toolchains when backfilling old tags.
- GitHub-hosted runners have limits; a full historical backfill may require
  throttling. A new upstream version changing the patch anchors requires a
  reviewed patch update and a rebuild.
- Existing official `rclone selfupdate` can overwrite the patched executable.
- The source is MIT-licensed: honor rclone's license and attribution, and make
  the patch source and upstream provenance clear.
- Release assets are **unofficial** and not signed by rclone's maintainers.
- The smoke test verifies flag registration, but integration tests with your
  actual OAuth provider are essential.
- Builds or release publications that fail automatically open a GitHub Issue and are skipped on later
  discovery runs until that issue is closed, preventing an unsupported tag
  from repeatedly consuming the build queue. Incomplete releases are retried after the issue is closed; uploads are repaired before a draft is published.
- These simple cross-compiled binaries do not include all optional features
  and installer formats in official rclone releases (notably OS-specific
  `cmount` builds). Review the official build tags if you need mount parity.

Source: https://github.com/rclone/rclone

## Suggested follow-ups

- Add real OAuth integration tests per supported provider.
- Sign/checksum artifacts and produce SLSA attestations.
- Add retry/backoff for transient CI failures.
- Add version-specific patch adapters for pre-v1.76 releases and test on at
  least one release in each version range.
