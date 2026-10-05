# Level 2 — knob control results (v1: single shot, single constraint)

60 tasks; environments {'congestion': 15, 'coverage': 15, 'interference': 15, 'slice_imbalance': 15}; intents {'sinr_coverage': 21, 'embb_delivery': 20, 'urllc_delay': 19}.
success = intent met after re-simulation and no other slice lost more than 5 points of delivered traffic; met = intent met, ignoring harm; harmed = met but not success; robust = success that also clears the threshold by the task's noise margin; valid = answer parses and passes the knob validator (invalid answers are not applied); gain = normalised gain vs. the oracle best, floored at -1; knobs_changed = mean over valid answers.

| model                              | family   |   n |   success | ci95            |   met |   harmed |   robust |   valid |   gain |   knobs_changed |   sec_per_task |
|:-----------------------------------|:---------|----:|----------:|:----------------|------:|---------:|---------:|--------:|-------:|----------------:|---------------:|
| no-op (keep current knobs)         | baseline |  60 |     0.000 | [0.000, 0.060]  | 0.000 |    0.000 |    0.000 |   1.000 |  0.000 |           0.000 |        nan     |
| random oracle candidate (expected) | baseline |  60 |     0.091 | ~[0.036, 0.181] | 0.096 |    0.005 |    0.083 |   1.000 | -0.144 |           2.027 |        nan     |
| oracle best (intent metric)        | baseline |  60 |     0.950 | [0.863, 0.983]  | 1.000 |    0.050 |    0.933 |   1.000 |  1.000 |           2.083 |        nan     |
| oracle minimal                     | baseline |  60 |     1.000 | [0.940, 1.000]  | 1.000 |    0.000 |    1.000 |   1.000 |  0.961 |           1.500 |        nan     |
| gemma2-2b-oransight                | oran     |  60 |     0.183 | [0.106, 0.299]  | 0.183 |    0.000 |    0.167 |   1.000 |  0.139 |           3.133 |         10.262 |
| gemma2-2b-tele                     | telecom  |  60 |     0.067 | [0.026, 0.159]  | 0.067 |    0.000 |    0.067 |   0.367 |  0.059 |           3.091 |         12.552 |
| gemma2-2b                          | general  |  60 |     0.200 | [0.118, 0.318]  | 0.217 |    0.017 |    0.183 |   0.950 |  0.279 |           1.632 |          9.994 |
| llama3.1-8b-oransight              | oran     |  60 |     0.000 | [0.000, 0.060]  | 0.000 |    0.000 |    0.000 |   0.133 |  0.009 |           4.000 |         49.323 |
| llama3.1-8b                        | general  |  60 |     0.067 | [0.026, 0.159]  | 0.067 |    0.000 |    0.050 |   0.817 |  0.040 |           4.714 |         46.695 |
| llama3.2-1b-tele                   | telecom  |  60 |     0.000 | [0.000, 0.060]  | 0.000 |    0.000 |    0.000 |   0.000 |  0.000 |         nan     |          5.380 |
| llama3.2-1b                        | general  |  60 |     0.000 | [0.000, 0.060]  | 0.000 |    0.000 |    0.000 |   0.000 |  0.000 |         nan     |          5.323 |
| phi3.5-mini-oransight              | oran     |  60 |     0.000 | [0.000, 0.060]  | 0.000 |    0.000 |    0.000 |   0.083 |  0.013 |           1.200 |         36.354 |
| phi3.5-mini                        | general  |  60 |     0.167 | [0.093, 0.280]  | 0.183 |    0.017 |    0.167 |   0.633 |  0.116 |           3.289 |         38.975 |
| qwen2.5-7b-oransight               | oran     |  60 |     0.117 | [0.058, 0.222]  | 0.117 |    0.000 |    0.100 |   0.950 |  0.030 |           3.211 |         32.705 |
| qwen2.5-7b                         | general  |  60 |     0.267 | [0.171, 0.390]  | 0.283 |    0.017 |    0.233 |   0.933 |  0.240 |           3.875 |         31.881 |
| qwen3-4b                           | general  |  60 |     0.183 | [0.106, 0.299]  | 0.200 |    0.017 |    0.150 |   0.850 |  0.101 |           2.627 |         19.804 |

## Fine-tuned vs. base (paired, exact McNemar on success)

| fine_tuned            | base        |   n |   base_success |   ft_success |   base_gain |   ft_gain |   ft_only_success |   base_only_success |   mcnemar_p |
|:----------------------|:------------|----:|---------------:|-------------:|------------:|----------:|------------------:|--------------------:|------------:|
| gemma2-2b-oransight   | gemma2-2b   |  60 |          0.200 |        0.183 |       0.279 |     0.139 |                 5 |                   6 |       1.000 |
| gemma2-2b-tele        | gemma2-2b   |  60 |          0.200 |        0.067 |       0.279 |     0.059 |                 2 |                  10 |       0.039 |
| llama3.1-8b-oransight | llama3.1-8b |  60 |          0.067 |        0.000 |       0.040 |     0.009 |                 0 |                   4 |       0.125 |
| llama3.2-1b-tele      | llama3.2-1b |  60 |          0.000 |        0.000 |       0.000 |     0.000 |                 0 |                   0 |       1.000 |
| phi3.5-mini-oransight | phi3.5-mini |  60 |          0.167 |        0.000 |       0.116 |     0.013 |                 0 |                  10 |       0.002 |
| qwen2.5-7b-oransight  | qwen2.5-7b  |  60 |          0.267 |        0.117 |       0.240 |     0.030 |                 3 |                  12 |       0.035 |

## Success by environment type

|                       |   congestion |   coverage |   interference |   slice_imbalance |
|:----------------------|-------------:|-----------:|---------------:|------------------:|
| gemma2-2b-oransight   |         0.20 |       0.47 |           0.07 |              0.00 |
| gemma2-2b-tele        |         0.00 |       0.27 |           0.00 |              0.00 |
| gemma2-2b             |         0.20 |       0.40 |           0.20 |              0.00 |
| llama3.1-8b-oransight |         0.00 |       0.00 |           0.00 |              0.00 |
| llama3.1-8b           |         0.00 |       0.00 |           0.13 |              0.13 |
| llama3.2-1b-tele      |         0.00 |       0.00 |           0.00 |              0.00 |
| llama3.2-1b           |         0.00 |       0.00 |           0.00 |              0.00 |
| phi3.5-mini-oransight |         0.00 |       0.00 |           0.00 |              0.00 |
| phi3.5-mini           |         0.27 |       0.00 |           0.13 |              0.27 |
| qwen2.5-7b-oransight  |         0.00 |       0.33 |           0.13 |              0.00 |
| qwen2.5-7b            |         0.60 |       0.20 |           0.20 |              0.07 |
| qwen3-4b              |         0.00 |       0.47 |           0.27 |              0.00 |

## Success by intent family

|                       |   embb_delivery |   sinr_coverage |   urllc_delay |
|:----------------------|----------------:|----------------:|--------------:|
| gemma2-2b-oransight   |            0.20 |            0.19 |          0.16 |
| gemma2-2b-tele        |            0.10 |            0.10 |          0.00 |
| gemma2-2b             |            0.00 |            0.43 |          0.16 |
| llama3.1-8b-oransight |            0.00 |            0.00 |          0.00 |
| llama3.1-8b           |            0.05 |            0.10 |          0.05 |
| llama3.2-1b-tele      |            0.00 |            0.00 |          0.00 |
| llama3.2-1b           |            0.00 |            0.00 |          0.00 |
| phi3.5-mini-oransight |            0.00 |            0.00 |          0.00 |
| phi3.5-mini           |            0.20 |            0.05 |          0.26 |
| qwen2.5-7b-oransight  |            0.20 |            0.14 |          0.00 |
| qwen2.5-7b            |            0.15 |            0.10 |          0.58 |
| qwen3-4b              |            0.20 |            0.29 |          0.05 |
