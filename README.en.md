# GÖKGÖZ

[Türkçe](README.md)

A sky-watching system that works out where a fixed camera is pointing from the aircraft passing overhead (ADS-B), and
**tells you when it is wrong**. It only detects and tracks; it has no engagement or jamming function.

> **What is real here.** Flight paths are real traffic over Ankara. The camera and its detections are simulated. The detector
> experiment uses real images (AOT). There is **no field recording yet** from our own camera. Nothing has been measured on drones.

![Operator screen: an object that broadcasts no position, the reason for the verdict, the timeline and the events](docs/ekran.jpg)

*Demo session (the interface is in Turkish): real flight paths, simulated camera and detections. The brown band marks a flight
data outage; the red band marks the time during which the system knows the camera has shifted.*

## What it does

| Part | What it does | Where it was tried |
|---|---|---|
| Calibration | Finds the camera direction from aircraft, refuses when uncertain | Real trajectories, simulated camera |
| Health monitor | Notices from passing flights that the camera has shifted | Real trajectories, simulated shift |
| Detection and tracking | Finds and follows objects a few pixels wide | Real airborne images |
| Identity | Matches an object to a broadcasting aircraft, or says why it cannot | Simulation; replayed historical flight data |
| `gokgoz isle` | Turns a fixed-camera video into a calibration and a screen session | One hour of **synthetic** 4K video |
| `gokgoz canli` | Does the same on a live camera | Recorded detections replayed in real time; **no real camera** |

## The question

If you know where an aircraft is, you can calibrate the camera and label the images without manual work. How much survives to
the end of that chain?

```text
traffic  ->  calibration error  ->  label error  ->  detector loss
                  ^
         health monitor: "the camera has shifted, do not trust directions"
```

Calibrating a camera with ADS-B is not new; the Galileo Project did it (arXiv:2411.07956). What is added here is measuring every
link of the chain against criteria written in advance, and testing whether the system notices its own errors.

## Results

Criteria were written under `docs/adr/` (in Turkish) before measuring. The table is generated from the files in `docs/sonuclar/`.

<!-- sonuc:bas -->
| Code | Measurement | Criterion | Result | |
|---|---|---|---|---|
| K-a | Camera pointing error after 3 hours | median ≤ 1.0; p90 ≤ 2.5 mrad | 0.32; 0.64 mrad | passed |
| K-b | 10% of flights broadcast a false position | median ≤ 1.5 mrad | 0.32 mrad | passed |
| K-c | True coverage of the reported 95% region | 90-99% | centre 96.7%, corner 94.2% | passed |
| K-d | Noticing a 0.5° shift; false alarms | ≤ 5 aircraft; ≤ 1 / 7 days | 3 aircraft; 0.36 (upper bound 0.53) | passed |
| G-a | Errors above 5 mrad among trusted solutions | ≤ 1% | 601 solutions, 0 | passed |
| G-b | 3-hour solutions kept by the threshold | north ≥ 95%; south ≥ 80% | 100%; at least 90% | passed |
| D-a | Detector vs. classical method (test set) | ≥ 10 points | 57.1% vs. 0.2% | passed |
| H1 | Cost of a constant 4 px label shift | < 5 points | 0.6 points | passed |
| H2 | Cost of a constant 16 px label shift | > 20 points | 57.1 points | passed |
| H3 | Loss recovered by snapping labels to peaks | ≥ 50% | 67% | passed |
| T-a | Aircraft tracked without an identity switch | ≥ 90% | 93.8% | passed |
| T-b | Filter consistency (NEES / degrees of freedom) | 0.8-1.25 | 0.95 | passed |
| S-a | Tracking vs. single frames, real sequences (test) | ≥ 5 points | 63.7% vs. 55.9% | passed |
| S-b | Targets kept under one identity, real sequences | ≥ 80% | 100% (32/32) | passed |
| C-a | C++ vs. Python difference (full model) | ≤ 0.1 px; ≤ 0.001 | 0.0001 px; 0.00001 | passed |
| C-b | 2448x2048 frame, 4 cores, p95 (full model) | ≤ 250 ms | 525 ms | **failed** |
| C-a | C++ vs. Python difference (fast model) | ≤ 0.1 px; ≤ 0.001 | 0.0002 px; 0.00001 | passed |
| C-b | 2448x2048 frame, 4 cores, p95 (fast model) | ≤ 250 ms | 228 ms | passed |
<!-- sonuc:son -->

### What we learned

Test set: 847 real frames, 0.1 false alarms per image, 3 seeds. Test labels are clean in every condition.

| Training labels | Objects found (≤ 8 px) | ≤ 32 px | After removing the known shift (≤ 8 px) |
|---|---|---|---|
| Clean | 57.1% | 57.2% | |
| 4 px, always the same direction | 56.6% | 56.7% | 56.7% |
| 8 px, always the same direction | 7.4% | 58.1% | 58.1% |
| 16 px, always the same direction | 0.0% | 56.9% | 58.7% |
| 8 px, direction changes per flight | 2.6% | 7.7% | cannot be removed |
| 16 px constant, snapped to the image peak | 38.3% | 42.0% | |
| Half of the flights unlabelled | 21.4% | 21.4% | |

1. **A constant shift damages the position, not the detection.** A model trained on labels 16 pixels off still finds the objects
   and places all of them 16 pixels to the side. If the shift is known, the loss comes back.
2. **Inconsistent shifts do the real harm.** When the direction changes from flight to flight, even 8 pixels ruins the model.
3. **Unlabelled aircraft are expensive.** Leaving half of the flights unlabelled costs about 36 points, because the model learns
   them as background.
4. **The chain closes on an optimistic assumption.** In the simulated camera 1 mrad is about 3 pixels, so the median 3-hour
   calibration error (0.32 mrad) is 1 pixel and harmless, while a 0.5° camera shift is about 26 pixels and makes labels unusable.
   The assumption is that 80% of passes larger than 4 pixels leave a track. The detector is much weaker on small objects (table
   below), so the true error may exceed 0.32 mrad. [ADR 10](docs/adr/0010-zinciri-baglama.md) defines that measurement; it has not been done.
5. **The weak spot is 0.1°.** That shift is about 5 pixels, inside the 4-8 pixel range where labels start to fail, yet the
   monitor noticed it within a day in only 32 of 60 trials.

Objects found in a single frame, by size (same test set, 0.1 false alarms per image):

| Object size | Full model | Fast model (in use) |
|---|---|---|
| Under 8 pixels | 13.5% | 15.3% |
| 8-16 pixels | 53.6% | 51.8% |
| 16 pixels and above | 63.6% | 62.2% |

Notes on honesty:

- K-c failed the first time (87.8-89.5%). The uncertainty was inflated by 1.5 and tested again on a day never seen before
  ([ADR 3](docs/adr/0003-kapsama-duzeltmesi.md)).
- The H1 difference is 0.55 points, but its 95% interval runs from -3.1 to 6.0, so the 5-point limit is not firmly excluded.
- The fast model's 228 ms was measured on an idle machine. With other work running, p95 rose to 773 ms.
  By rule, the fast model is the one in use ([ADR 4](docs/adr/0004-hizli-model.md)).
- At the 8-pixel threshold a 16-pixel shift scores zero by definition; the columns to its right carry the information.

## Running it

Operator screen with the demo session (Docker only):

```powershell
docker compose up --build
```

Then open <http://127.0.0.1:8080>. Shortcuts: `B` next unknown object, `O` play or pause.

Steps, safety and privacy rules for processing your own video or watching a live camera are in
[docs/SAHA_KAYDI.md](docs/SAHA_KAYDI.md) (Turkish). The camera must see only the sky; the live screen opens only on the same computer.

Development:

```powershell
uv sync --group train
uv run pytest -q
```

C++ tests: first `docker build -t gokgoz-cpp -f docker/cpp.Dockerfile docker`, then `bash tools/cpp_test.sh`.

## Layout

| Path | Contents |
|---|---|
| `src/gokgoz` | Geometry, calibration, health monitoring, detection, tracking, identity, recording |
| `cpp` | C++20 version of the detection and tracking pipeline (ONNX Runtime) |
| `ui` | Operator screen (Next.js, static) |
| `tools` | Scripts that produce the measurements |
| `docs/adr` | Criteria written in advance and reasons for changes |
| `docs/ogrenme` | Plain explanations of the mathematics |

## Limits

- The simulated camera lacks the errors of a real lens, haze, vibration and cloud. Traffic numbers are upper bounds.
- The detector was trained on grey images taken from the air. It has to be measured again on a colour camera on the ground.
- Error grows when traffic is sparse. For a camera facing south-west the 3-hour error was 4 times that of north, and without a
  threshold 2 of 56 solutions were wrong. Solutions with uncertainty above 2 mrad are now refused
  ([ADR 5](docs/adr/0005-guven-esigi.md)); those directions need longer recordings.
- Detection and tracking were measured together on real images only in 5-second airborne sequences; 14 of 46 targets could not be
  tracked ([ADR 6](docs/adr/0006-gercek-dizide-takip.md)). T-a and T-b use simulated detections.
- Live watching has not been tried with a real camera. Flight data arrives at most every 15 seconds; an aircraft first seen during
  an outage may briefly appear as "unknown" ([ADR 14](docs/adr/0014-canli.md)).
- One camera cannot measure distance. Distance comes only from the aircraft's own broadcast.
- "Unknown object" means only "no broadcasting aircraft was found in this direction". The system does not recognise birds, it only
  reports sharp turns ([ADR 13](docs/adr/0013-hareket-ipucu.md)); on the ground-camera validation set the detector also
  responded to 96% of birds.

## Credits and licence

Aircraft data: [adsb.lol](https://www.adsb.lol/) (ODbL 1.0). Images: Airborne Object Tracking (CDLA-Permissive-1.0). No licence
has been chosen for this repository yet. Details and earlier work: [docs/LISANSLAR.md](docs/LISANSLAR.md),
[docs/arastirma/A_akademik.md](docs/arastirma/A_akademik.md) (Turkish).
