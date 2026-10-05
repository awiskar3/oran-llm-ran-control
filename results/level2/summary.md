# Level 2 — knob control results (v2: difficulty-weighted; single shot, single constraint)

60 tasks; environments {'congestion': 15, 'coverage': 15, 'interference': 15, 'slice_imbalance': 15}; intents {'sinr_coverage': 21, 'embb_delivery': 20, 'urllc_delay': 19}.
success = intent met after re-simulation and no other slice lost more than 5 points of delivered traffic; met = intent met, ignoring harm; harmed = met but not success; robust = success that also clears the threshold by the task's noise margin; valid = answer parses and passes the knob validator (invalid answers are not applied); gain = normalised gain vs. the oracle best, floored at -1; knobs_changed = mean over valid answers. Parser diagnostics: ignored_keys = answers with made-up keys (ignored); salvaged = knob pairs read from an object with a JSON syntax error; copies_example = answer is the prompt's example verbatim; cut_off = reply stopped by the token budget (recorded from parser v2 on). weighted = sum of w * success / sum of w, with w = -log2((k + 1) / (n + 2)) when k of the task's n oracle configs succeed (95% percentile bootstrap CI over tasks); skill = (weighted - random) / (1 - random), where random is the random oracle candidate's expected weighted score.

| model                              | family   |   n |   success | ci95            |   weighted | w_ci95         |   skill |   met |   harmed |   robust |   valid |   gain |   knobs_changed |   ignored_keys |   salvaged |   copies_example |   cut_off |   sec_per_task |
|:-----------------------------------|:---------|----:|----------:|:----------------|-----------:|:---------------|--------:|------:|---------:|---------:|--------:|-------:|----------------:|---------------:|-----------:|-----------------:|----------:|---------------:|
| no-op (keep current knobs)         | baseline |  60 |     0.000 | [0.000, 0.060]  |      0.000 | [0.000, 0.000] |  -0.081 | 0.000 |    0.000 |    0.000 |   1.000 |  0.000 |           0.000 |        nan     |    nan     |          nan     |   nan     |        nan     |
| random oracle candidate (expected) | baseline |  60 |     0.091 | ~[0.036, 0.181] |      0.075 |                |   0.000 | 0.096 |    0.005 |    0.083 |   1.000 | -0.144 |           2.027 |        nan     |    nan     |          nan     |   nan     |        nan     |
| oracle best (intent metric)        | baseline |  60 |     0.950 | [0.863, 0.983]  |      0.951 | [0.889, 1.000] |   0.947 | 1.000 |    0.050 |    0.933 |   1.000 |  1.000 |           2.083 |        nan     |    nan     |          nan     |   nan     |        nan     |
| oracle minimal                     | baseline |  60 |     1.000 | [0.940, 1.000]  |      1.000 | [1.000, 1.000] |   1.000 | 1.000 |    0.000 |    1.000 |   1.000 |  0.961 |           1.500 |        nan     |    nan     |          nan     |   nan     |        nan     |
| gemma2-2b-oransight                | oran     |  60 |     0.183 | [0.106, 0.299]  |      0.149 | [0.072, 0.240] |   0.080 | 0.183 |    0.000 |    0.167 |   1.000 |  0.139 |           3.133 |          0.000 |      0.000 |            0.000 |   nan     |         10.262 |
| gemma2-2b-tele                     | telecom  |  60 |     0.067 | [0.026, 0.159]  |      0.065 | [0.012, 0.137] |  -0.011 | 0.067 |    0.000 |    0.067 |   0.367 |  0.059 |           3.091 |          0.000 |      0.000 |            0.000 |     0.267 |         14.236 |
| gemma2-2b                          | general  |  60 |     0.200 | [0.118, 0.318]  |      0.199 | [0.100, 0.307] |   0.134 | 0.217 |    0.017 |    0.183 |   0.950 |  0.279 |           1.632 |          0.000 |      0.000 |            0.000 |   nan     |          9.994 |
| llama3.1-8b-oransight              | oran     |  60 |     0.033 | [0.009, 0.114]  |      0.035 | [0.000, 0.094] |  -0.043 | 0.033 |    0.000 |    0.033 |   0.233 |  0.004 |           4.429 |          0.000 |      0.000 |            0.000 |     0.000 |         32.096 |
| llama3.1-8b                        | general  |  60 |     0.083 | [0.036, 0.181]  |      0.066 | [0.015, 0.132] |  -0.010 | 0.083 |    0.000 |    0.050 |   0.750 |  0.119 |           4.556 |          0.000 |      0.000 |            0.000 |     0.000 |         25.847 |
| llama3.2-1b-tele                   | telecom  |  60 |     0.000 | [0.000, 0.060]  |      0.000 | [0.000, 0.000] |  -0.081 | 0.000 |    0.000 |    0.000 |   0.000 |  0.000 |         nan     |          0.000 |      0.000 |            0.000 |     0.317 |          8.032 |
| llama3.2-1b                        | general  |  60 |     0.000 | [0.000, 0.060]  |      0.000 | [0.000, 0.000] |  -0.081 | 0.000 |    0.000 |    0.000 |   0.000 |  0.000 |         nan     |          0.550 |      0.350 |            0.000 |     0.083 |          5.510 |
| phi3.5-mini-oransight              | oran     |  60 |     0.067 | [0.026, 0.159]  |      0.047 | [0.010, 0.100] |  -0.030 | 0.067 |    0.000 |    0.067 |   0.383 |  0.150 |           1.522 |          0.000 |      0.300 |            0.283 |     0.767 |         42.687 |
| phi3.5-mini                        | general  |  60 |     0.100 | [0.047, 0.201]  |      0.090 | [0.025, 0.167] |   0.016 | 0.117 |    0.017 |    0.083 |   0.600 |  0.064 |           3.139 |          0.000 |      0.000 |            0.000 |     0.000 |         28.454 |
| qwen2.5-7b-oransight               | oran     |  60 |     0.117 | [0.058, 0.222]  |      0.096 | [0.034, 0.174] |   0.023 | 0.117 |    0.000 |    0.100 |   0.950 |  0.030 |           3.211 |          0.000 |      0.000 |            0.000 |   nan     |         32.705 |
| qwen2.5-7b                         | general  |  60 |     0.267 | [0.171, 0.390]  |      0.223 | [0.127, 0.333] |   0.159 | 0.283 |    0.017 |    0.233 |   0.933 |  0.240 |           3.875 |          0.000 |      0.000 |            0.000 |   nan     |         31.881 |
| qwen3-4b                           | general  |  60 |     0.183 | [0.106, 0.299]  |      0.186 | [0.090, 0.294] |   0.121 | 0.200 |    0.017 |    0.150 |   0.850 |  0.101 |           2.627 |          0.000 |      0.000 |            0.000 |   nan     |         19.804 |

## Fine-tuned vs. base (paired; exact McNemar on success and sign-flip permutation test on w * success, both Holm-corrected over the pairs)

| fine_tuned            | base        |   n |   base_success |   ft_success |   base_gain |   ft_gain |   ft_only_success |   base_only_success |   mcnemar_p |   base_weighted |   ft_weighted |   signflip_p |   mcnemar_p_holm |   signflip_p_holm |
|:----------------------|:------------|----:|---------------:|-------------:|------------:|----------:|------------------:|--------------------:|------------:|----------------:|--------------:|-------------:|-----------------:|------------------:|
| gemma2-2b-oransight   | gemma2-2b   |  60 |          0.200 |        0.183 |       0.279 |     0.139 |                 5 |                   6 |       1.000 |           0.199 |         0.149 |        0.376 |            1.000 |             1.000 |
| gemma2-2b-tele        | gemma2-2b   |  60 |          0.200 |        0.067 |       0.279 |     0.059 |                 2 |                  10 |       0.039 |           0.199 |         0.065 |        0.020 |            0.211 |             0.120 |
| llama3.1-8b-oransight | llama3.1-8b |  60 |          0.083 |        0.033 |       0.119 |     0.004 |                 2 |                   5 |       0.453 |           0.066 |         0.035 |        0.438 |            1.000 |             1.000 |
| llama3.2-1b-tele      | llama3.2-1b |  60 |          0.000 |        0.000 |       0.000 |     0.000 |                 0 |                   0 |       1.000 |           0.000 |         0.000 |        1.000 |            1.000 |             1.000 |
| phi3.5-mini-oransight | phi3.5-mini |  60 |          0.100 |        0.067 |       0.064 |     0.150 |                 4 |                   6 |       0.754 |           0.090 |         0.047 |        0.357 |            1.000 |             1.000 |
| qwen2.5-7b-oransight  | qwen2.5-7b  |  60 |          0.267 |        0.117 |       0.240 |     0.030 |                 3 |                  12 |       0.035 |           0.223 |         0.096 |        0.034 |            0.211 |             0.168 |

## Sensitivity of the weighted score

Same answers, other weightings: none (unweighted success), tier weights (easy 1 / medium 2 / hard 3 for >= 20% / 5-20% / < 5% of oracle configs succeeding), and w with k counting only robust oracle successes.

| model                              |   headline w |   unweighted |   tier 1/2/3 |   w from robust k |
|:-----------------------------------|-------------:|-------------:|-------------:|------------------:|
| no-op (keep current knobs)         |        0.000 |        0.000 |        0.000 |             0.000 |
| random oracle candidate (expected) |        0.075 |        0.091 |        0.076 |             0.076 |
| oracle best (intent metric)        |        0.951 |        0.950 |        0.954 |             0.950 |
| oracle minimal                     |        1.000 |        1.000 |        1.000 |             1.000 |
| gemma2-2b-oransight                |        0.149 |        0.183 |        0.160 |             0.150 |
| gemma2-2b-tele                     |        0.065 |        0.067 |        0.069 |             0.063 |
| gemma2-2b                          |        0.199 |        0.200 |        0.198 |             0.197 |
| llama3.1-8b-oransight              |        0.035 |        0.033 |        0.038 |             0.035 |
| llama3.1-8b                        |        0.066 |        0.083 |        0.061 |             0.076 |
| llama3.2-1b-tele                   |        0.000 |        0.000 |        0.000 |             0.000 |
| llama3.2-1b                        |        0.000 |        0.000 |        0.000 |             0.000 |
| phi3.5-mini-oransight              |        0.047 |        0.067 |        0.053 |             0.051 |
| phi3.5-mini                        |        0.090 |        0.100 |        0.092 |             0.090 |
| qwen2.5-7b-oransight               |        0.096 |        0.117 |        0.099 |             0.100 |
| qwen2.5-7b                         |        0.223 |        0.267 |        0.244 |             0.217 |
| qwen3-4b                           |        0.186 |        0.183 |        0.191 |             0.190 |

## As run vs. current parser (v2)

asrun = the scoring recorded when the model answered; changed_answers = answers whose validity or knobs differ.

| model                 |   asrun_valid |   valid |   asrun_success |   success |   asrun_gain |   gain |   changed_answers |
|:----------------------|--------------:|--------:|----------------:|----------:|-------------:|-------:|------------------:|
| gemma2-2b-oransight   |         1.000 |   1.000 |           0.183 |     0.183 |        0.139 |  0.139 |                 0 |
| gemma2-2b-tele        |         0.367 |   0.367 |           0.067 |     0.067 |        0.059 |  0.059 |                 0 |
| gemma2-2b             |         0.950 |   0.950 |           0.200 |     0.200 |        0.279 |  0.279 |                 0 |
| llama3.1-8b-oransight |         0.133 |   0.233 |           0.000 |     0.033 |        0.009 |  0.004 |                16 |
| llama3.1-8b           |         0.817 |   0.750 |           0.067 |     0.083 |        0.040 |  0.119 |                 9 |
| llama3.2-1b-tele      |         0.000 |   0.000 |           0.000 |     0.000 |        0.000 |  0.000 |                 0 |
| llama3.2-1b           |         0.000 |   0.000 |           0.000 |     0.000 |        0.000 |  0.000 |                 0 |
| phi3.5-mini-oransight |         0.083 |   0.383 |           0.000 |     0.067 |        0.013 |  0.150 |                18 |
| phi3.5-mini           |         0.633 |   0.600 |           0.167 |     0.100 |        0.116 |  0.064 |                25 |
| qwen2.5-7b-oransight  |         0.950 |   0.950 |           0.117 |     0.117 |        0.030 |  0.030 |                 0 |
| qwen2.5-7b            |         0.933 |   0.933 |           0.267 |     0.267 |        0.240 |  0.240 |                 0 |
| qwen3-4b              |         0.850 |   0.850 |           0.183 |     0.183 |        0.101 |  0.101 |                 0 |

## Success by environment type

|                       |   congestion |   coverage |   interference |   slice_imbalance |
|:----------------------|-------------:|-----------:|---------------:|------------------:|
| gemma2-2b-oransight   |         0.20 |       0.47 |           0.07 |              0.00 |
| gemma2-2b-tele        |         0.00 |       0.27 |           0.00 |              0.00 |
| gemma2-2b             |         0.20 |       0.40 |           0.20 |              0.00 |
| llama3.1-8b-oransight |         0.07 |       0.00 |           0.07 |              0.00 |
| llama3.1-8b           |         0.00 |       0.07 |           0.13 |              0.13 |
| llama3.2-1b-tele      |         0.00 |       0.00 |           0.00 |              0.00 |
| llama3.2-1b           |         0.00 |       0.00 |           0.00 |              0.00 |
| phi3.5-mini-oransight |         0.00 |       0.20 |           0.07 |              0.00 |
| phi3.5-mini           |         0.13 |       0.00 |           0.13 |              0.13 |
| qwen2.5-7b-oransight  |         0.00 |       0.33 |           0.13 |              0.00 |
| qwen2.5-7b            |         0.60 |       0.20 |           0.20 |              0.07 |
| qwen3-4b              |         0.00 |       0.47 |           0.27 |              0.00 |

## Success by intent family

|                       |   embb_delivery |   sinr_coverage |   urllc_delay |
|:----------------------|----------------:|----------------:|--------------:|
| gemma2-2b-oransight   |            0.20 |            0.19 |          0.16 |
| gemma2-2b-tele        |            0.10 |            0.10 |          0.00 |
| gemma2-2b             |            0.00 |            0.43 |          0.16 |
| llama3.1-8b-oransight |            0.00 |            0.05 |          0.05 |
| llama3.1-8b           |            0.10 |            0.10 |          0.05 |
| llama3.2-1b-tele      |            0.00 |            0.00 |          0.00 |
| llama3.2-1b           |            0.00 |            0.00 |          0.00 |
| phi3.5-mini-oransight |            0.15 |            0.05 |          0.00 |
| phi3.5-mini           |            0.10 |            0.05 |          0.16 |
| qwen2.5-7b-oransight  |            0.20 |            0.14 |          0.00 |
| qwen2.5-7b            |            0.15 |            0.10 |          0.58 |
| qwen3-4b              |            0.20 |            0.29 |          0.05 |

## Success by difficulty tier (descriptive; tasks per tier {'medium': 37, 'hard': 17, 'easy': 6})

|                       |   easy |   medium |   hard |
|:----------------------|-------:|---------:|-------:|
| gemma2-2b-oransight   |   0.17 |     0.27 |   0.00 |
| gemma2-2b-tele        |   0.00 |     0.08 |   0.06 |
| gemma2-2b             |   0.17 |     0.22 |   0.18 |
| llama3.1-8b-oransight |   0.00 |     0.03 |   0.06 |
| llama3.1-8b           |   0.33 |     0.08 |   0.00 |
| llama3.2-1b-tele      |   0.00 |     0.00 |   0.00 |
| llama3.2-1b           |   0.00 |     0.00 |   0.00 |
| phi3.5-mini-oransight |   0.17 |     0.08 |   0.00 |
| phi3.5-mini           |   0.17 |     0.11 |   0.06 |
| qwen2.5-7b-oransight  |   0.17 |     0.16 |   0.00 |
| qwen2.5-7b            |   0.50 |     0.27 |   0.18 |
| qwen3-4b              |   0.00 |     0.22 |   0.18 |
