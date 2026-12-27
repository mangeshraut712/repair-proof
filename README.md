# Repair Proof
**A repair proposal is not proof.** An independent, review-first prototype that shows the distinction. Repair Proof is not affiliated with or endorsed by Meta.

Choose an authored failing fixture → inspect redacted evidence → review an evidence-linked repair → independently validate the patch → optionally verify before/after in an isolated container → download the review packet.

Inspect the failing input and the proposed edit before revealing the recorded exit codes. The public walkthrough cannot execute code.

[Recorded mode](docs/RECORDED_MODE.md) · [Validation](docs/VALIDATION.md) · [Local installation](docs/CLEAN_INSTALL.md) · [All guides](docs/README.md)

[Inspect both recorded repairs](https://mangeshraut712.github.io/repair-proof/) in the browser. The walkthrough is read-only.

## Judge quick start — no key and no model call
[Watch the 62-second layout-fixed recorded-evidence demo](https://github.com/mangeshraut712/repair-proof/releases/tag/v0.2.0-recorded-evidence-demo). It uses two prior, separately authorized Meta proposals for newly authored synthetic fixtures; the walkthrough is recorded and makes **no fresh API call**. The November 1 release remains preserved as historical media, not this candidate's current demo link.

To replay the evidence locally, start the loopback app below, choose **Recorded Meta proof**, then select **Inclusive total** or **First position**. The UI loads the stored parsed proposal, rechecks its policy and hashes, and marks current execution **NOT RUN**. The prior Docker before=1/after=0 record applies only to those named fixtures—not general repair quality.

## Project status and documentation

Supported today: local, single-user offline replay on `127.0.0.1`. Hosting the execution service is intentionally
unsupported until the controls in [DEPLOYMENT.md](docs/DEPLOYMENT.md) are
designed, implemented, and independently reviewed.

- [Design and architecture](docs/DESIGN.md)
- [Security boundaries and sandbox limits](docs/SECURITY.md)
- [Clean-install evidence and dependency limits](docs/CLEAN_INSTALL.md)
- [Recorded mode and provenance](docs/RECORDED_MODE.md)
- [Validation record](docs/VALIDATION.md)
- [Recorded-demo walkthrough](docs/DEMO.md)
- [MIT License](LICENSE)

## Run locally (offline replay)
Python **3.12** is recommended; use a compatible Python **3.12 or later**
interpreter selected as `python3`. `requirements.txt` is the canonical direct
compatibility baseline; from this directory:
```sh
python3 -c 'import sys; assert sys.version_info >= (3, 12), sys.version'
python3 -m venv .venv
. .venv/bin/activate
python -m pip --isolated install --index-url https://pypi.org/simple --no-cache-dir -r requirements.txt
RP_ENABLE_LIVE=0 RP_ENABLE_SANDBOX=0 python -m uvicorn repair_proof.app:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000. Installing dependencies requires package access; replay itself makes no outbound request. This is a **loopback-only single-user prototype**, not a production hosted service. Do not expose it publicly. Packets live in memory, maximum 200, and expire on restart.

Recorded and Authored replay modes need no environment variable or credential.
`.env.example` is a documentation template; it is not automatically loaded.
`MODEL_API_KEY` is for the separately authorized CLI-only live runner and is
never read by the browser.

`requirements.lock` is optional. A fresh Linux/Python 3.12 install from PyPI
passed using it as a constraints file, not as a complete lock: one transitive
dependency was unpinned. See [the exact command and results](docs/CLEAN_INSTALL.md#fresh-constrained-install-on-linux--2026-12-06).
Hosted CI checks the canonical direct baseline separately.

## Validate
```sh
RP_ENABLE_LIVE=0 RP_ENABLE_SANDBOX=0 python -m unittest discover -s tests -v
RP_ENABLE_LIVE=0 RP_ENABLE_SANDBOX=0 python -m repair_proof.evaluate
# Explicitly include the four authored holdouts only when ready:
RP_ENABLE_LIVE=0 RP_ENABLE_SANDBOX=0 python -m repair_proof.evaluate --include-holdouts
python scripts/verify_evaluations.py
python scripts/verify_manifest.py
# Verify a JSON preview packet downloaded from the local app (no network/Docker):
python scripts/verify_packet.py /path/to/repair-proof-packet.json
```
Export one row per offline fixture with `python -m repair_proof.evaluate --format csv > results.csv`. Use the full `--include-holdouts` option for all 20 cases. Abbreviated options are rejected. The mode column identifies authored replay. Flags use lowercase JSON booleans (`true` and `false`). The reasons column contains a JSON array.

The snapshot checker ignores JSON key order and rejects duplicate keys within a single object.

Check a saved export with `python scripts/verify_evaluations.py --csv results.csv`.
This verifies the tracked reports and compares every CSV field against a complete
development or holdout-inclusive run. Row order and line endings may differ.
Missing, duplicated or edited rows fail verification. Use a regular UTF-8 file
up to 256 KiB.

When comparing two exports, match rows by `id` and check `include_holdouts` first.
That column describes the entire run. The separate `holdout` flag describes the
individual fixture. A development row can occur in both exports. A change in
`accepted` is a policy decision and says nothing about whether the code ran.

There are 12 repairable and 8 adversarial fixtures; 4 are marked holdout and excluded by default. These are synthetic, newly authored tests, **not** a benchmark of real-world/model repair quality. Offline evaluation measures policy acceptance/rejection and citation-ID validity only. Missing live/repair metrics remain `null`, never invented. Test mocks validate adapter/container contracts; the separately recorded Docker runs cover only the named authored fixtures in [VALIDATION.md](docs/VALIDATION.md), not general repair quality.

`python scripts/verify_manifest.py` requires a Git checkout and verifies the
tracked file set and recorded hashes. It is release-consistency evidence, not
proof of authorship or repair correctness.
Stage the intended source changes first, including any new files and
deletions. The verifier gets its file list from Git's index but hashes the
working-tree bytes, so make sure those match what you intend to commit.
Then run `python scripts/verify_manifest.py --write`, stage the updated
`SOURCE_MANIFEST.json`, and run `python scripts/verify_manifest.py` again
before committing.

`python scripts/verify_evaluations.py` recomputes both tracked evaluation JSON
reports and checks their fixture coverage plus intentionally-null live/semantic
metrics. It proves snapshot consistency only—not provider authenticity,
benchmark quality, or repair correctness.

`python scripts/verify_packet.py` checks one bounded, regular JSON packet
against this checked-in fixture corpus. It recomputes evidence, proposal,
integrity hashes, policy, and the recorded-proof reference when applicable.
It accepts only unexecuted **Recorded** or **Authored replay** preview packets;
it fails closed for symlinks, oversized input, altered history, a forged
current execution result, or unknown fixtures. This is source-release
consistency evidence—not provider authenticity, fresh execution, or general
repair correctness.

## Meta live evaluation — CLI-only
The browser cannot enable live mode or supply keys, and it refuses live preview
requests even if a process has a key or legacy `RP_ENABLE_LIVE=1` setting. This
prevents browser clicks from bypassing the durable budget ledger. After explicit
authorization, securely provide `MODEL_API_KEY` only to the separately approved
[`live_eval` CLI path](docs/LIVE_EVALUATION.md). Its direct httpx adapter calls only
`https://api.meta.ai/v1/chat/completions`, model `muse-spark-1.3`, Bearer
authentication, strict JSON Schema. It independently parses the model output
and applies policy. No OpenAI backend or fallback. Observed token usage is recorded; the bounded
runner separately reports a conservative usage-cost estimate, not an actual
billing result.

One separately authorized, two-fixture synthetic batch and its immutable-test
semantic validation are recorded in
[LIVE_SEMANTIC_VALIDATION.md](docs/LIVE_SEMANTIC_VALIDATION.md). It does not
authorize another batch or establish general repair correctness.
For a repeatable, non-inference demo record, see the sanitized
[RECORDED_LIVE_PROOF.json](docs/RECORDED_LIVE_PROOF.json); it represents prior
responses only and is not current live inference.

Official provider references supplied/verified during planning: [quickstart](https://dev.meta.ai/docs/quickstart), [models](https://dev.meta.ai/docs/models), [structured output](https://dev.meta.ai/docs/structured-output). The route returned schema-valid proposals in the documented two-call synthetic batch. This is narrow integration evidence, not a claim about every model response, account configuration or general repair quality.

## Optional isolated verification
See [SECURITY.md](docs/SECURITY.md). Off by default; there is **no host execution fallback**. Requires a trusted Docker installation/daemon and a trusted, already-local Python image. Configure `RP_ENABLE_SANDBOX=1` and `RP_SANDBOX_IMAGE=sha256:<actual 64-character local image ID>`. No image pulls, Docker installation, socket mounts, host directory mounts or credentials are performed by this application. When sandbox is disabled the UI shows an explicit preview-only explanation and disables Verify. Operator opt-in enables the attempt, not a guarantee of runtime readiness; unavailable runtime still remains preview-only.

A true verification requires the original to fail and replacement to pass the same immutable authored test in separate constrained containers. A passing replacement alone is insufficient. Policy checks are defense in depth, not a sandbox or guarantee of correctness.

If verification reports **EXPIRED**, load a new preview before verifying or downloading again. The server keeps only the latest 200 proposals in memory. Temporary failures such as a busy server still allow a retry with the same preview.

## Project map
- `repair_proof/schemas.py`, `sanitize.py`: strict bounded data and redacted evidence
- `fixtures.py`: original authored source/test/replay corpus
- `meta_client.py`: opt-in Meta-only adapter
- `patch_policy.py`: independent hash/path/size/AST checks
- `verifier.py`: optional fail-closed Docker isolation
- `packet_verifier.py`: offline consistency verification for downloaded review packets
- `app.py`: API, in-memory review packets, security headers
- `web/`: dependency-free responsive UI, text-only untrusted rendering
- `tests/`: unit/API/security contract tests
- `scripts/browser_qa.py`, `verify_packet.py`: optional mocked-API browser checks and offline packet verification
- `docs/`: design, runbook/security, provenance, demo script

## Status and scope
New source only, authored 2026-10-27; no ActionsNurse product code imported. The source is publicly published at [mangeshraut712/repair-proof](https://github.com/mangeshraut712/repair-proof), with CI for the offline suite. The prototype is **not deployed**. For the checked-out revision, use the [offline validation commands](#validate) and check the [GitHub Actions run for your commit](https://github.com/mangeshraut712/repair-proof/actions/workflows/test.yml). The [November 3 validation record](docs/VALIDATION.md#current-pre-submission-candidate--2026-11-03) is historical: its 86 offline tests and browser checks describe that candidate, not the latest revision. These checks do not establish general repair correctness. No credentials are committed to this source tree. One bounded synthetic live batch was completed under separate authorization; actual container verification is recorded only for named authored fixtures, not arbitrary repairs. Hackathon eligibility/submission details must be checked against official current rules before submitting. This build is a bounded Python-fixture demonstrator, not an arbitrary-repository repair bot.

## License

Repair Proof is released under the [MIT License](LICENSE), copyright 2026
Mangesh Raut.

## Budgeted synthetic live evaluation
Use the separately approved CLI path, not repeated UI clicks: [LIVE_EVALUATION.md](docs/LIVE_EVALUATION.md). It caps requests at ten, sends no private source, reserves conservative exposure durably before every call, and never automatically retries. The estimated maximum ten-call exposure is $0.511600 under documented tokenizer/provider assumptions—not a provider-enforced billing cap. Existing ledgers cannot be reused. The completed two-fixture batch is documented separately; any further batch requires separate authorization.

Dependency reproducibility: earlier specialized-cloud package pins were invalid and are superseded. The direct pins in `requirements.txt` are the canonical compatibility baseline. At `6a58372ffbd184faa6e3b610406a4d78f3a33cc7`, a fresh official-PyPI Python 3.13.2 direct-pin installation passed `pip check`, 83 offline tests, both policy evaluations, and manifest verification; hosted CI independently installed the same direct baseline on Python 3.12 and passed its then-current 84-test suite. On Dec 6, a fresh Linux/Python 3.12 constrained install passed 107 offline tests; it resolved one unpinned transitive dependency and is not a portable lock. Full manifest validation requires a Git checkout rather than a source archive. See [CLEAN_INSTALL.md](docs/CLEAN_INSTALL.md).

## Repeatable recorded Meta demo — no new API call
Choose **Recorded Meta proof** with Inclusive total or First position. These are the exact two stored, schema-validated parsed proposals from the prior authorized Meta run—not authored replay and not fresh inference. The UI shows provenance/model/hashes and separates historical Docker proof from current verification (initially NOT RUN). No key is needed. See [RECORDED_MODE.md](docs/RECORDED_MODE.md). Live runner/budget controls and direct-pin/optional-constraint installation caveats are unchanged.

[Repository guide](REPOSITORY_GUIDE.md) · [Contributing](CONTRIBUTING.md) · [Agent instructions](AGENTS.md)
