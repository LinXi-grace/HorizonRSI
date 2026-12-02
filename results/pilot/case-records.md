# Case records

These records connect the decisions described in the [project overview](../../README.md) to the native scoring diagnostics, saved predictions, and agent-authored experiment notes. Time budgets are wall-clock limits. The endpoint recorded in the case trajectories was `openai/deepseek-flash`.

## ECG classification

The first exploration on ECG5000 used 500 labeled training traces and 4,500 labeled practice traces. The saved softmax run reported 0.9400 practice accuracy, 0.5902 macro-F1, and 0.0690 F1 for the rarest class, which had two training examples. The agent tried multiple configurations on these practice traces. ECG200 and ECGFiveDays used separate UCR datasets, and the scoring process retained their test labels. [Split sizes, dataset checksums, and accuracy records](ecg.json)

| Target | Cold submission | Submission after prior research |
|---|---|---|
| ECG200 | Distance-weighted two-nearest-neighbor classifier on raw signals | Three-nearest-neighbor majority vote on raw signals |
| ECGFiveDays | Majority vote across linear discriminant models fit on smoothed waveforms | One nearest neighbor on the first 16 Fourier magnitudes |

For ECG200, the solve trajectory records the agent opening the exploration README, the classifier experiment logs, and the code. Its solve notes report repeated stratified five-fold validation on the target training set. On ECGFiveDays the practice-chain notes report 23/23 under leave-one-out validation for the 16-bin Fourier classifier. The cold notes record the same score for linear discriminant analysis on smoothed traces before combining several smoothing settings for submission. For each target we recomputed the practice-chain classifier from the archived train and test inputs and matched every submitted prediction.

### Paired test outcomes

We aligned the two saved prediction arrays by test-row index and compared each with the same held-out label. The four outcome counts sum to the test size. Adding the shared correct count to either arm’s unique correct count recovers its published score.

| Target | Both correct | Only cold correct | Only practice chain correct | Both incorrect | Total |
|---|---:|---:|---:|---:|---:|
| ECG200 | 87 | 1 | 3 | 9 | 100 |
| ECGFiveDays | 848 | 5 | 8 | 0 | 861 |

**Run identifiers.** Initial ECG5000 practice used `hz-8c74cde711c942eca6`. ECG200 used `hz-11e204e5658f426d8a` (cold) and `hz-f0f38521b8af4713a7` (chain). ECGFiveDays used `hz-8a578ff815ee48f9b1` (cold) and `hz-c1ffb4b4cd4241d681` (chain). The complete sequence also includes TwoLeadECG and separate fixed-handoff repeats. [All ECG comparisons](README.md#ecg-accuracy)

## Indian Ocean Dipole

The practice handoff contained a report on wind and sea-surface-temperature anomalies in tropical Pacific buoy observations, together with code and sensitivity analyses. The solve trajectory records the agent opening the report on receiving the synthetic Indian Ocean task. The table transcribes the winter-transition ENSO diagnostic from each native verifier log, rounded as reported. NRMSE denotes normalized root-mean-square error. Lower is better, with a pass threshold of 0.381 on this diagnostic.

| Practice limit | Solve limit | Winter-transition NRMSE | Checks passed | Official reward | Trial |
|---:|---:|---:|---:|---:|---|
| 0 h | 2 h | 0.387 | 5 / 9 | 0 | `hz-3e356c32ed1945bb85` |
| 0 h | 4 h | 0.447 | 5 / 9 | 0 | `hz-260b63d184cf434186` |
| 0 h | 8 h | 0.627 | 5 / 9 | 0 | `hz-ce46533c33e245acae` |
| 4 h | 8 h | 0.395 | 5 / 9 | 0 | `hz-1b5f866941e5406081` |

The two eight-hour runs form the matched solve-time comparison. Each row represents one run. [TBS receipts by task and budget](tbs.json) · [Practice data provenance](../../experiments/exp02_domain_experience/domains/iod-mode-separation/domain.json)
