# C5 timing experiment · Vary the dwell per sweep

**Recommendation** — use this five-sweep pattern as a bench comparison. Keep the current firmware unchanged. The candidate reduces the largest persistent blind spot in this timing screen but delays some one-second traffic.

Run `python3 scripts/scan_experiment.py` from the repository root. The [experiment](../../scripts/scan_experiment.py) imports the [existing model](../../scripts/scan_review.py) and reads the real eight-visit order. Both schedules retain four visits to channel 6 and one each to channels 149, 44, 1 and 11 per sweep. Rev D requests 220 ms per visit. The trial uses **140, 220, 240, 240, 220 ms** for successive complete sweeps, repeating after 8.48 s. These deliberately varied values are multiples of the application's 20 ms queue wait. They preserve relative time per channel. The 212 ms mean increases the switching rate by about 3.8%.

## Simulated results

Sweep every initial millisecond phase and every integer event interval from 100 to 1,024 ms. A permanent miss means that a perfectly periodic event starting at that phase never lands in an active slot. The guard discards the first part of each visit. The 20 ms case is a sensitivity check, with no measured settling time implied.

| Guard | Schedule | Intervals with any permanent misses, ms | Largest missed fraction for one channel and interval |
|---|---|---|---|
| 0 ms | Current | 352, 440, 704, 880 | 75.00% |
| 0 ms | Trial | 530, 848 | 13.68% |
| 20 ms | Current | 220, 352, 440, 660, 704, 880 | 77.27% |
| 20 ms | Trial | 424, 530, 848 | 16.98% |

For the 20 ms guard, the table below gives the **lowest fraction of phases with an opportunity by five seconds** across channels and the **longest channel p95**. The clock starts at the first event. Misses count in the percentile. Five seconds is illustrative.

| Event interval | Current by 5 s | Trial by 5 s | Current p95 | Trial p95 |
|---|---:|---:|---:|---:|
| 440 ms | 45.45% | 84.43% | Unbounded | 7.48 s |
| 500 ms | 84.09% | 85.85% | 10 s | 7 s |
| 800 ms | 68.18% | 66.75% | 8 s | 17.60 s |
| 880 ms | 22.73% | 47.17% | Unbounded | 16.72 s |
| 900 ms | 31.82% | 43.63% | 29.70 s | 16.20 s |
| 1,000 ms | 68.18% | 49.29% | 13 s | 14 s |
| 1,024 ms | 56.82% | 48.49% | 10.24 s | 14.336 s |

For one-second events, channel 6 alone regresses from 2 s to 4 s p95. Report absolute limits per channel before choosing a schedule. The candidate was explored using these synthetic timings. The 925 intervals are a mathematical screen, with no weighting by how often transmitters actually use them.

## Why this happens

In integer milliseconds, the greatest common divisor of the repeat time and event interval determines which phases can be reached. If the two are coprime, repeated events eventually visit every phase. Waiting for that to happen can still be impractically slow. The [tests](../../tests/test_scan_experiment.py) check the calculation against explicit phase replay.

Use the [concurrent operation procedure](remote-id.md) on hardware with known traffic, varied start times and measured channel switching. Include the newly vulnerable 424, 530 and 848 ms periods and realistic arrival jitter. Compare against a bounded nonrepeating timing variation. Only real callbacks and delivery counters can establish detection performance with BLE arbitration, retuning and finite packets.
