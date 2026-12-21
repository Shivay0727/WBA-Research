# Research sources

## Phase 1.1 evidence

- [AEB Car-to-Car Test Protocol v4.3.1, §8.2.2.3](https://www.euroncap.com/media/80155/euro-ncap-aeb-c2c-test-protocol-v431.pdf#page=22), Euro NCAP, February 2024, accessed 2026-12-05. Supplies the published rear-braking speed, gap, and deceleration settings used for reproducible simulation cases. These are protocol inputs. Reuse rights for the document itself have not been assessed.
- [Waymo Open Motion Dataset documentation](https://waymo.com/intl/en-ca/open/data/motion/), Waymo, accessed 2026-12-05. Describes timestamped object trajectories and maps that may support car-following and cut-in analysis. Range rate derived from trajectories is a proxy rather than a raw radar measurement. The [Waymo dataset terms](https://waymo.com/open/terms/) govern access and reuse. Exact fields and portfolio-use permissions remain open.

## FCW trajectory feasibility — 2026-12-05

| Source | FCW signal mapping | Limits and access |
|---|---|---|
| [highD provider](https://levelxdata.com/highd-dataset/) and [author CSV reader](https://github.com/RobertKrajewski/highD-dataset/blob/master/Python/src/data_management/read_csv.py) | Frame and recording frame rate give relative time. Preceding ID and lane ID support target association. Distance headway is a gap candidate to check against vehicle geometry. Ego and preceding longitudinal velocities support signed range rate after normalizing driving direction. | Drone-derived highway trajectories. Provider describes non-commercial use and manual access review. Verify the granted terms for interview sharing, hosting, and redistribution before using the records for those purposes. |
| [Waymo Motion scenario schema](https://github.com/waymo-research/waymo-open-dataset/blob/master/src/waymo_open_dataset/protos/scenario.proto) and [provider terms, March 2025](https://waymo.com/open/terms/) | Scenario timestamps, track IDs, ego track index, position, heading, dimensions, velocity and state validity are documented. Derive lead association from map and track geometry and derive gap and range rate in an ego-aligned frame. | Additional lane and geometry work. Non-commercial license with attribution, sharing and deployment restrictions. Track validity describes the dataset state. It cannot establish radar health or timing. |

Both options can inform scenario coverage. Archived trajectory fields may reflect offline processing and must be treated as derived replay proxies. Neither published schema establishes raw radar validity, actual warning timestamps, or no-intervention collision outcomes. Keep simulated reference outcomes for pilot scoring. No records were acquired or inspected.

- [US DOT NGSIM](https://doi.org/10.21949/1504477) — portal 8ect-6jqj, CC BY-SA 3.0. See [replay and attribution](ngsim_replay.md).

- [Public SHRP2 derived safety-critical trajectories](https://doi.org/10.15787/VTT1/T7UUC1) and [authors’ access guide](https://github.com/Yiru-Jiao/BirdsEyeTrajectoryReconstructionSHRP2NDS) distinguish the public dataset from the restricted complete version. Access attempt rate-limited, no results inferred.

- [100-Car NDS](https://doi.org/10.15787/VTT1/CEU6RB) via [pinned public research mirror](https://github.com/Yiru-Jiao/Reconstruct100CarNDSData/tree/a9db69192bbc2c9c743b7a8a2d7687671159c0e4/RawData). See [data dictionary mapping and limitations](external_validation.md).
