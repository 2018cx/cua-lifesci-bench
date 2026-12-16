# ImageJ synthetic positive-area measurement

Two grayscale TIFFs represent different synthetic dark-signal distributions.
They are not clinical images. The native task opens the corresponding TIFF
in ImageJ before the agent gets control. Scope: one whole-field measurement
and one full-size, white-on-black PNG mask. The host scorer recomputes the
mask from its own copy of the input, then checks the single CSV measurement
within 0.005 percentage points. The mask binds the score to the spatial
solution; it does not by itself prove that a particular GUI interaction took
place. Use the CUA action trace to make claims about GUI use.

The reference run uses an ImageJ macro in a graphical desktop to threshold,
measure and export. It is an application-level oracle, not a screenshot
agent or an observed manual-click replay. Older oracle scores that used a
pre-filled CSV do not measure this workflow and are not comparable.

Use an ImageJ-equipped native desktop image. The default is the repository's
local custom image, `localhost:5000/lifesci-gui:1.4`; set
`LIFESCI_DESKTOP_IMAGE` before invoking the CLI to select your built image.

```sh
CUA_TELEMETRY=0 pytest -q tasks/imaging/imagej-sabgal-area
for variant in 0 1; do
  CUA_TELEMETRY=0 cb run task tasks/imaging/imagej-sabgal-area --variant-id "$variant" --runtime runc
done
```
