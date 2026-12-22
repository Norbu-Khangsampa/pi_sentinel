# Camera mount

A stand that holds the servo still and turns only the camera. Binayak
Silwal and I designed it in Autodesk Inventor 2025. The CAD is finished, but
nothing has been printed or tested yet, so every number here comes from the CAD
model.

## What's done

- All 9 parts modelled and put together in one assembly
- Fit checked in CAD: the screw holes line up, and the only overlap is the
  planned 0.3 mm press fit that holds the servo
- 8 part drawings with dimensions, and an assembly drawing with a parts list

## Parts

![Exploded drawing of the mount with nine numbered parts, from the pads at the bottom to the camera at the top](media/camera-mount-parts.png)

| # | Part | Qty | Made | Size (mm) |
|---|---|---|---|---|
| 1 | Anti-slip pad | 4 | bought | Ø12 × 3 |
| 2 | Stability base | 1 | printed | Ø160 × 15 |
| 3 | Camera mast | 1 | printed | 100 × 100 × 120 |
| 4 | Base plate | 1 | printed | 100 × 100 × 28.2 |
| 5 | Servo cradle | 1 | printed | 83.4 × 45.4 × 5.8 |
| 6 | SG90 servo | 1 | bought | 32.2 × 12 × 28 |
| 7 | Single-arm servo horn | 1 | comes with the servo | 19.5 × 7 × 4 |
| 8 | Camera cradle | 1 | printed | 44 × 44 × 42 |
| 9 | IMX219 camera board | 1 | bought | 25 × 23.9 × 9 |

In the CAD model it's about 216 mm tall and weighs 797 g with solid printed
parts. It should take about 33° of tilt to tip it over.

## Screws

These aren't in the CAD model:

- Base to mast: 4 × M3 × 16 into heat-set inserts
- Mast to base plate: 4 × M5 × 25 with nuts
- Servo cradle to base plate: 4 × M3 × 6 into heat-set inserts (M3 × 8 is too long)
- Camera cradle to horn: one M2 × 8 screw in the centre and a 1.5 mm pin through
  the arm (drill the horn's arm hole to 1.5 mm), to stop the cradle slipping

## Before printing

- Measure the real servo, horn and camera board. The CAD uses typical SG90 sizes.
- Print the base at 100 % infill, because its weight keeps the stand from tipping.
- Print the mast upside down, with the wide top flange on the bed.

## Tests after building it

1. `tools/servo_test.py`: the servo turns the camera without rubbing or pulling
   on the ribbon cable.
2. `tools/servo_camera_check.py`: the image shifts when the servo moves (test T2).
3. The step response tests in [`test-plan.md`](test-plan.md) (T4).
