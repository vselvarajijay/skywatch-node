# T01–03 · Count every reference trial

Use [the scorer](../../scripts/reception_score.py) on a single predeclared condition. It checks **probability only**. A valid score still needs calibrated levels, appropriate waveforms, source and firmware configuration, uncertainty, independent validation of message content and a comparison against the [full criteria](plan.md). An absent observation is a miss. An incomplete reference log invalidates the run.

## Set up the comparison

1. Declare sample count and randomized trial order before collecting results. Record the unit, hardware revision, source, cables, calibration date, input reference plane, temperature, supply, operating profile, stimulus and firmware versions. Use an isolated controlled fixture. Respect [device and instrument limits](aircraft.md) before applying RF. No safe maximum J3 level is established.
2. For Mode S or UAT, one trial represents one known valid transmitted packet verified by the independent reference. Use the module's raw records. Keep message types and modes separate, including a dedicated DF17 run. Match content, sequence and timing. Do not count aircraft tracks as messages. Repeat the passive versus active comparison at equal calibrated J3 power. Record raw module, UART, application and phone outcomes in separate files. Confirm a zero-result log actually covered the whole interval.
3. For Remote ID, one trial represents **a separate observation window** containing an independently verified sequence. Randomize its starting phase and reset any application cache relevant to detection. Measure from the first reference event to the first correct match at the selected stage. Keep late observations and empty trials. Check [C5 capture integrity](c5-bench.md) before matching. A repeating counter, reported channel or host timestamp alone cannot establish a match.
4. Align clocks and verify offsets at both ends of each run. If uncertainty straddles a deadline, score both favorable and adverse alignments and mark disagreement inconclusive. Review unmatched or corrupt frames and false reports separately. Never delete reference events to reconcile a missing capture.

## Input and output

For each run, provide two CSVs in UTF-8 with no blank records. Use one distinct run name per condition. Trial IDs must be unique in the reference file. The observation file includes only independently aligned, valid matches. Allow repeats of a trial and keep the earliest valid observation. Supply the original planned count with `--planned`. The tool rejects mixed runs, duplicate references, unexpected IDs and malformed records.

```csv
run,trial
synthetic,1
synthetic,2
synthetic,3
```

```csv
run,trial,latency_us
synthetic,1,180000
synthetic,1,315000
synthetic,3,5100000
```

```sh
python3 scripts/reception_score.py rid reference.csv observations.csv --planned 3
```

This synthetic example records one timely detection, one missing trial, one late trial and one repeat. For the aircraft modes replace `rid` with `mode-s` or `uat`. Only the Remote ID mode applies the five-second deadline. Missing detections count as infinite waits in its nearest-rank latency percentiles, reported as null when the requested percentile was never observed.

## Decision rule

Use a [two-sided 95% Wilson interval](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) for independent trials. For a given probability target, the lower bound must meet the target. An upper bound below it is a miss. Otherwise collect a new predeclared run or retain an inconclusive result. Even with zero failures, at least 35 independent trials are needed for the 90% screen and 73 for the 95% screen. These minima do not give a useful sample size under realistic packet loss. Plan statistical power around the desired operating margin. Do not pool channels, scan modes or operating profiles or treat bursts of correlated packets as independent. Preserve per-run evidence for review.

Sweep aircraft thresholds in both directions at 90% and 95% valid reception. Keep the bracket between adjacent measured levels. Compare concurrent and isolated thresholds under identical settings with their paired uncertainty. Record the weakest and strongest valid levels separately. An input never tested, an unsafely high level or an unverified blocker cannot be a passing endpoint.
