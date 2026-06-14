# Public macOS Release Workflow

This project keeps source code in the private `CompositeOptimizer` repository and
publishes only built desktop downloads to a separate public repository.

## One-time setup

1. Create a public repository named `CompositeOptimizer-downloads` under the same
   GitHub owner as the private source repository.
2. Add a fine-grained token to the private repository secret
   `DOWNLOADS_REPO_TOKEN`.
3. Give the token access to `CompositeOptimizer-downloads` with repository
   contents read/write permission.
4. Enable GitHub Pages for the public repository from the `gh-pages` branch.

Pull requests targeting `prod` run the macOS arm64 build and upload a private
workflow artifact for validation. Tag pushes from `prod` publish to the public
downloads repository.

## Release flow

1. Merge the desired source commit into `prod`.
2. Update `sst.version.APP_VERSION` and `pyproject.toml` to the same version.
3. Tag the `prod` commit, for example `v1.0.1`.
4. Push the tag.
5. The `macOS release` workflow builds the macOS arm64 app, creates the zip,
   publishes it as a public release asset, and updates the public Pages table.

Manual workflow runs build and upload a private workflow artifact only. They do
not publish to the public downloads repository. GitHub requires
`workflow_dispatch` workflows to exist on the repository default branch before
they can be triggered manually from the Actions UI or API.
