# Next session

What to do when I have the Pi again, in order. The servo stopped turning
the camera in the December setup, so that comes first. Run everything from the repo
folder on the Pi.

## 1. Update the code

```bash
git status
git pull
```

If `git status` lists changed files, look at them before pulling. Copy any new
test data somewhere safe first.

## 2. Test the servo on its own

Take the camera off the horn, then run:

```bash
.venv/bin/python tools/servo_test.py
```

| What the horn does | What to try next |
|---|---|
| Turns to centre, left, right and back to centre | The servo works. The problem was how the camera was attached, so go to step 3 |
| Buzzes or twitches but doesn't turn | Something may be blocking it, or it isn't getting enough power. Try a separate 5 V supply with its ground tied to the Pi |
| Nothing at all | Check the wires against [`wiring.md`](wiring.md), then try another servo |
| The Pi restarts | Use a separate 5 V supply for the servo, with its ground tied to the Pi |

## 3. Attach the camera and check it turns

Use the printed [camera mount](camera-mount.md) if it's ready. Leave slack in the
ribbon cable and keep the purple lid out of view, then run:

```bash
.venv/bin/python tools/servo_camera_check.py
```

It should print a median image shift in pixels per degree. If it says
`NO image shift`, stop and fix the mounting before running anything else.

## 4. Check the direction

Put the purple lid about 1 m away, a little to one side, and set the colour
limits again. The current ones came from a close-up.

```bash
.venv/bin/python tools/auto_hsv.py --hue 120 170 --write
.venv/bin/python src/sentinel.py --duration 10
```

The camera should turn towards the lid. If it turns away, change
`SERVO_DIRECTION` in `src/config.py` to `1`. The test session uses that file, so
adding `--invert` by hand isn't enough.

## 5. Run the test session

Put the lid straight ahead, about 1 m away, and don't move it:

```bash
tools/run_session.sh
```

It takes about 12 minutes and saves everything in a new folder in `data/`.

## 6. Save the results

- Commit the new data folder, including any bad runs, with a `NOTES.md` that says
  which runs are valid.
- Update the results table in the README with the measured numbers.
- Take a photo and a short video of it tracking.
- T3 (other distances and light), T6 (moving target) and T7 (start at boot) in
  the [test plan](test-plan.md) still have to be done by hand.
