# Release evaluation gate

Before marking release metrics complete, checkout the immutable release tag, install the locked dependencies, set `GIGACHAT_CREDENTIALS` and `GIGACHAT_CA_BUNDLE_FILE`, and run the paired eval command in `docs/ml-final-metrics.md`.
Archive `release_eval.json`, its SHA/tag, package versions, test output and safety review. The current Lab 5 artifact package does not claim a release-tag live run because no release tag or provider credentials were available in this workspace.
