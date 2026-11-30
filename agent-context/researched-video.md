# Researched-video staging

## 2026-11-30 — Fit two-line profile labels without reducing type size

- `compact-shadow-control` exhausted local repair twice on “exact graphic
  label does not fit: narrow penumbra”. The saved geometry did fit. The
  comparison has vertical label room above its profiles, so allow the
  authored wording to wrap into two lines without reducing the font.
- The unedited authored layout now composes at 1080x1920 and its phone
  raster remains legible. The same rule refuses an unbreakable overlong
  word. The focused test also checks that the second line stays above
  the profile. A drawable label does not establish that it names the
  experimental condition correctly or that the whole storyboard teaches
  the lesson.


## 2026-11-29 — Separate evidence of a path from evidence of a wider band

- The author used invented meter readings and repeatedly failed to depict
  a real blocked/open path or a width comparison. [CCNY's demonstration](https://ccnyplanetarium.org/posts/2021/07/02/extended-light-sources-and-umbras.html)
  explains partial visibility; [PBRT's area lights](https://pbr-book.org/4ed/Light_Sources/Area_Lights)
  describes why an extended source yields softer shadows. Apply the concept
  as a limited geometric proportion, not a photometric simulation.
- `nearest-partial` keeps the authored scene and wall x coordinate, records
  the original hint, and searches for a nearby wall point with robust
  partial visibility. Matched image controls passed in two vertical layouts;
  exact central targets and near-point negative were rejected.
- `shadow-bands` calculates the visible source fraction by intersecting
  the emitter with the two tangent directions from each screen point to
  the opaque disk. Hold all geometry fixed except source width. Narrow/large
  controls show about `0.069` versus `0.248` of the frame height partially
  lit. Reversing order moves the result with its label; equal widths are
  rejected. These are authored schematic controls, not lesson MP4s.

## 2026-11-29 — Exact straight-ray evidence

- The authored shadow-control layout lacked a demonstrable blocked/open path
  to a common wall point. Added `ray-paths` for model-authored emitter
  endpoints, opaque disk and screen target. Geometry determines where each
  path ends and supplies a proof receipt. A requested partial-blockage state
  refuses if both authored paths reach the point or both are blocked.

## 2026-11-29 — Frame boundary

- Reuse the accepted-parent paper canvas and controlled overlays from
  `1b1ad157969d`. The storyboard must supply actual segments, endpoints,
  labels and persistent marks. A panel instruction that only says to draw a
  relationship does not substitute for those marks.
- Verified the existing 35-test renderer suite. No new frame operation or
  production deployment change. Qualify geometry on the final decoded film;
  passing the native schema alone does not establish that the geometry teaches
  the intended relationship.
