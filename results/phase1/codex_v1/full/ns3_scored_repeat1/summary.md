# Level 2 — knob control results (v1: single shot, single constraint)

240 tasks; environments {'congestion': 60, 'coverage': 60, 'interference': 60, 'slice_imbalance': 60}; intents {'embb_delivery': 86, 'urllc_delay': 81, 'sinr_coverage': 73}.
success = intent met after re-simulation and no other slice lost more than 5 points of delivered traffic; met = intent met, ignoring harm; harmed = met but not success; robust = success that also clears the threshold by the task's noise margin; valid = answer parses and passes the knob validator (invalid answers are not applied); gain = normalised gain vs. the oracle best, floored at -1; knobs_changed = mean over valid answers. Parser diagnostics: ignored_keys = answers with made-up keys (ignored); salvaged = knob pairs read from an object with a JSON syntax error; copies_example = answer is the prompt's example verbatim; cut_off = reply stopped by the token budget (recorded from parser v2 on).

| model                              | family   |   n |   success | ci95            |   met |   harmed |   robust |   valid |   gain |   knobs_changed |   ignored_keys |   salvaged |   copies_example |   cut_off |   sec_per_task |
|:-----------------------------------|:---------|----:|----------:|:----------------|------:|---------:|---------:|--------:|-------:|----------------:|---------------:|-----------:|-----------------:|----------:|---------------:|
| no-op (keep current knobs)         | baseline | 240 |     0.000 | [0.000, 0.016]  | 0.000 |    0.000 |    0.000 |   1.000 |  0.000 |           0.000 |        nan     |    nan     |          nan     |   nan     |        nan     |
| random oracle candidate (expected) | baseline | 240 |     0.119 | ~[0.085, 0.168] | 0.137 |    0.018 |    0.108 |   1.000 |  0.042 |           2.026 |        nan     |    nan     |          nan     |   nan     |        nan     |
| oracle best (intent metric)        | baseline | 240 |     0.883 | [0.837, 0.918]  | 1.000 |    0.117 |    0.854 |   1.000 |  1.000 |           2.125 |        nan     |    nan     |          nan     |   nan     |        nan     |
| oracle minimal                     | baseline | 240 |     1.000 | [0.984, 1.000]  | 1.000 |    0.000 |    1.000 |   1.000 |  0.975 |           1.542 |        nan     |    nan     |          nan     |   nan     |        nan     |
| codex-gpt-6-astra-low              | ?        | 240 |     0.812 | [0.758, 0.857]  | 0.821 |    0.008 |    0.775 |   0.988 |  0.856 |           2.662 |          0.013 |      0.000 |            0.000 |     0.000 |          7.860 |
| codex-gpt-6-luna-low               | ?        | 240 |     0.463 | [0.401, 0.526]  | 0.512 |    0.050 |    0.450 |   0.904 |  0.611 |           2.986 |          0.000 |      0.000 |            0.000 |     0.000 |          3.384 |

## Success by environment type

|                       |   congestion |   coverage |   interference |   slice_imbalance |
|:----------------------|-------------:|-----------:|---------------:|------------------:|
| codex-gpt-6-astra-low |         1.00 |       0.93 |           0.32 |              1.00 |
| codex-gpt-6-luna-low  |         0.33 |       0.62 |           0.33 |              0.57 |

## Success by intent family

|                       |   embb_delivery |   sinr_coverage |   urllc_delay |
|:----------------------|----------------:|----------------:|--------------:|
| codex-gpt-6-astra-low |            0.97 |            0.62 |          0.83 |
| codex-gpt-6-luna-low  |            0.38 |            0.53 |          0.48 |
