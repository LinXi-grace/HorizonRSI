# Pilot results

Original TBS reward (passed / total verifier checks in parentheses). Columns give the exploration and solve time limits. One run per cell.

| Task | 0 + 2 h | 0 + 4 h | 0 + 8 h | 4 + 8 h |
|---|---:|---:|---:|---:|
| clinical-metadata-recovery | 0 (2/4) | 1 (4/4) | 0 (2/4) | 0 (2/4) |
| eeg-erp-recovery | 0 (45/48) | 0 (45/48) | 0 (46/48) | 0 (40/48) |
| internal-tide-flux | 0 (8/9) | 0 (8/9) | 0 (8/9) | 0 (8/9) |
| iod-mode-separation | 0 (5/9) | 0 (5/9) | 0 (5/9) | 0 (5/9) |
| mri-harmonization | 0 (4/8) | 0 (6/8) | 0 (6/8) | 0 (6/8) |
| variable-star-vetting | 0 (4/6) | 0 (4/6) | 0 (4/6) | 0 (4/6) |

## ECG accuracy

| Task | Euclidean 1-NN | Cold | Exploration chain |
|---|---:|---:|---:|
| ECG200 | 88.00% | 88.00% (88/100) | 90.00% (90/100) |
| TwoLeadECG | 74.71% | 97.72% (1113/1139) | 91.04% (1037/1139) |
| ECGFiveDays | 79.67% | 99.07% (853/861) | 99.42% (856/861) |

### TwoLeadECG fixed-handoff repeats

| Handoff | Run 1 | Run 2 | Run 3 | Mean |
|---|---:|---:|---:|---:|
| empty | 99.65% | 98.24% | 99.65% | 99.18% |
| experience | 98.07% | 90.61% | 93.94% | 94.21% |

### Saved predictions from experience repeat 3

Retrospective test-set audit on 1,139 traces. Identical submitted predictions may have multiple names.

| Candidate | Correct | Identical to submission |
|---|---:|---|
| std_log | 1073 | False |
| std_ridge | 1078 | False |
| std_lda | 1073 | False |
| rob_lda | 1070 | True |
| rob_ridge | 1070 | True |
| ensemble | 1072 | False |
