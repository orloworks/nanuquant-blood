# Offline scenario exploration with Blood

The local hybrid builds run the same Python and TypeScript experiments as
the host repositories. From a prepared Blood checkout, run
`python3 compat/build.py` and `./compat/check.sh`. The latter installs the
packages, compiles the Node experiment and verifies the [saved report](witness.json)
against native, WASM and host-only results. To repeat just that check, run
`.work/release-venv/bin/python experiments/check.py`.

```sh
py=.work/release-venv/bin/python
"$py" experiments/scenarios.py experiments/example.json > request.json
python3 experiments/propose.py < request.json > local.json
"$py" experiments/scenarios.py experiments/example.json local.json > local-report.json
"$py" experiments/scenarios.py experiments/example.json experiments/proposals.json > report.json
node .work/release-check/scenarios.cjs experiments/example.json experiments/proposals.json > node-report.json
```

For the separately named packages, run
`.work/registry-check/venv/bin/python experiments/check.py --registry`
after installation. Use the registry interpreter and
`.work/registry-check/scenarios.cjs` with the `--blood` option for those
packages. The raw Blood operation screens drawdowns inside the P5 baseline.
The hosts validate the proposals and reconstruct the reports.

## Daily long/short example

Run `.work/release-venv/bin/python experiments/strategy_fragility.py` to
reproduce the [SPY/QQQ report](../docs/strategy-fragility-example.md) from
the offline cache. For the separately installed packages, use
`.work/registry-check/venv/bin/python experiments/strategy_fragility.py --registry`.
The [guide](../docs/strategy-fragility.md) covers bar timing and turnover.

For a strategy that resizes when drawdown crosses a threshold, run
`.work/release-venv/bin/python experiments/strategy_replay.py`. The
[replay example](../docs/strategy-replay-example.md) compares the submissions
from the original account with new decisions from each stressed account.
The installed packages also accept `--registry` with the registry interpreter.

## Historical pilot

Run `.work/release-venv/bin/python experiments/history.py > pilot.jsonl`
to save one report per block and print matched totals on stderr. The script
checks the fingerprints of the cached SPY, QQQ and BND histories first.
See the [implementation plan](../docs/risk-diagnostics-plan.md#p6--ai-assisted-exploration)
for the sample boundaries, limits and interpretation.

## How it works

Keep the original [case](example.json) separate from the [response](proposals.json).
The first command below emits a request for a model. It includes the original
returns. Keep private histories local. The optional [local proposer](propose.py)
uses only the Python 3.10+ standard library and makes no network requests. You
can also use a saved JSON response from a different model.

The case contains decimal simple returns in chronological order, distinct
holding periods in observations, confidence, a candidate limit and maximum
displacement. Use at least four complete returns above −1 with both a loss
and a gain, the default daily settings and a finite 24-metric profile.

The response contains only a model name, the request's `returns_sha256` and
a nonempty array of proposals. Each proposal gives an `order` and a
`rationale`. Position `j` takes the original return at index `order[j]`.
Use each index once, starting at zero. The verifier rejects the entire batch
before scoring for a mismatched fingerprint, extra fields, invalid orders,
blank rationales, duplicate or identity orders, or a breached limit. A model
cannot change the inputs or submit its own scores.

## Read the report

The report stores the original input and before summary once. Each candidate
links to that input by SHA-256 of the consecutive little-endian binary64
returns and includes its rationale, order, daily deltas, changed fields,
recovery episode and holding-period risk. Save the JSON to retain the audit
record. Treat rationale text as an unverified suggestion.

- `accepted` counts orders preserving all 24 daily metrics within
  `1e-12 + 1e-9 × abs(original)`. An accepted path can recover faster.
- `verified` counts distinct return paths with an accepted profile and a
  strictly longer underwater run, including an unfinished run. Reordering
  equal observations cannot increase the count.
- `best` is a zero-based position in that group's `candidates` array.
  The earliest submission wins ties. A null value means no improvement.
- `matched_attempts` flags equal numbers of attempted orders. Compare
  `attempts` before interpreting the two counts.

Both groups share the candidate limit and the per-index displacement limit
`abs(order[j] - j) <= max_displacement`. P5 delays the earliest largest
gain one place at a time until either limit or the end of the series.
The model may propose other permutations within the limits. Both sides
replay every order. The verifier checks P5's accepted count and winner
against those replays. The holding-period results describe what changed
and have no effect on selection.

## Two reproducible examples

In the saved eight-return example both P5 moves preserve the daily metrics
but leave the longest underwater run at one. The two saved Codex proposals
extend it to three and five observations. The second ends underwater.
Two-period expected shortfall rises from 2.806% to 2.8933% in both proposals.

The optional local model fits a separate frequency table on all 2,187
seven-observation sequences over `[-1/32, 0, 1/16]`. It groups gains by
their position relative to peaks and underwater runs. For each group it
estimates how often a delay of up to five places increased time underwater
while preserving drawdown depth. It chooses a gain with room for the
budget, preferring the highest learned frequency, then the earliest
index. It proposes consecutive delays without replaying the evaluation
paths. Only the verifier checks the other daily metrics. The training
frequencies describe synthetic data and carry no forecast interpretation.
