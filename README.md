# Blink repeats rule matching when descendants use unrelated CSS custom properties

Chrome currently takes about 5× as long to recalculate styles after an inherited custom property changes when grandchildren use `outline-offset: var(--stable)` instead of `outline-offset: 0px`. The updated property is `--edited`. No declaration reads it, and `--stable` stays at `0px`.

Declaring an unused custom property on each cell also reproduces the slowdown, even with no `var()` references.

## Steps to reproduce

1. [Download repro.html](https://raw.githubusercontent.com/kurtextrem/chromium-css-vars/main/repro.html) and open it locally in Chrome. No server or dependencies are required.
2. In DevTools Performance, set CPU throttling to **6×**. Leave selector statistics and invalidation tracking off.
3. Keep the defaults of **0%**, **1,600 cells**, **40 extra matching rules** and **One wrapper** checked. Leave **Declare --unused-local** unchecked.
4. Start recording, click **Run** and stop when the result appears. Select the **16 inherited changes** interval and sum the **Recalculate Style** durations. The page displays elapsed time, which includes waiting for animation frames.
5. Set **Cells using var(--stable)** to **100%** and repeat step 4.
6. Return to **0%**, check **Declare --unused-local** and repeat step 4. This adds `--unused-local: 0px` to the existing cell rule.

The DOM is `#scope > .grid > i`. The test alternates `--edited` between `1px` and `2px` on `#scope` once per animation frame. The matching selectors and classes stay the same across the three cases.

## Expected behavior

Each cell should expose the new value of `--edited` through `getComputedStyle()`. Its computed `outline-offset` should remain `0px`. Since no cell declaration depends on `--edited`, the cost of recalculating styles should be similar in all three cases.

## Actual behavior

Computed values are correct. With one wrapper, total style recalculation time increases from 33.7 ms to 172.2 ms across 16 updates. With direct children both versions are similarly expensive.

| Cells | One wrapper | Literal offset | Unchanged variable reference |
| ---: | :---: | ---: | ---: |
| 1,600 | Yes | 33.7 ms | 172.2 ms |
| 4,000 | Yes | 88.0 ms | 435.7 ms |
| 1,600 | No | 181.5 ms | 175.2 ms |

Headless Chrome 159.0.8154.113 on macOS arm64, 1280 × 900 viewport, 6× CPU throttling, 40 extra matching rules per cell. Each entry is the median total style time across five fresh pages after four warm-up updates per page. With 1,600 wrapped cells the ranges are 31.0–37.1 ms and 168.1–181.5 ms. At 4,000 wrapped cells, elapsed time increases from 266.9 ms to 444.5 ms. Layout time is zero throughout these runs.

## Native CPU profiles

Instruments Time Profiler shows a difference in rule matching. The following runs use **native speed**, 4,000 cells, one wrapper and 40 extra matching rules. Each row represents one recording.

| Cell declaration | Mean style time per update | Samples in `CollectMatchingRules` / samples in `RecalcStyle` |
| --- | ---: | ---: |
| `outline-offset: 0px` | 0.81 ms | 1 / 389 |
| `outline-offset: var(--stable)` | 4.27 ms | 887 / 2,048 |
| `outline-offset: 0px` plus `--unused-local: 0px` | 4.30 ms | 954 / 2,101 |

In Chrome 159, [Element::PropagateInheritedProperties](https://chromium.googlesource.com/chromium/src/+/refs/tags/159.0.8154.113/third_party/blink/renderer/core/dom/element.cc#5826) declines the inheritance optimization if the element has any variable reference or declaration. [The caller](https://chromium.googlesource.com/chromium/src/+/refs/tags/159.0.8154.113/third_party/blink/renderer/core/dom/element.cc#5960) then falls back to normal style resolution. [ComputedStyle](https://chromium.googlesource.com/chromium/src/+/refs/tags/159.0.8154.113/third_party/blink/renderer/core/style/computed_style.cc#492) also uses those flags when classifying inherited changes. These checks are consistent with the profiles. No modified browser build was tested.

Can Blink reuse matched rules when the only change is to an inherited custom property that the element's declarations do not depend on?

## Related Chromium issue

[Issue 342214592, comment 10](https://issues.chromium.org/issues/342214592#comment10) explains why descendants must expose the updated inherited value. This reproduction preserves that requirement.

In the [ring animation from comment 12](https://issues.chromium.org/issues/342214592#comment12), the colors depend on the changing time variable. In a separate recording on the same Chrome build, 6,324 of 6,494 style samples include [the substitution path](https://chromium.googlesource.com/chromium/src/+/refs/tags/159.0.8154.113/third_party/blink/renderer/core/css/resolver/style_cascade.cc#1245). Only 11 include rule matching. In the wrapped grid with the unchanged variable reference, zero of 2,048 style samples include that substitution path.

The cost of that substitution path is a separate problem. See [substitution/](substitution/README.md).

## Inspect the data

- Download [the symbolized profiles](https://raw.githubusercontent.com/kurtextrem/chromium-css-vars/main/profiles/blink.speedscope.json) and open the file in [Speedscope](https://www.speedscope.app/). Use the profile menu to switch cases. The first four are the variable reference, literal, unused declaration and ring animation.
- [Sample counts](profiles/summary.csv) are inclusive. Each function counts once per renderer main-thread stack within `StyleEngine::RecalcStyle`. Counts can overlap. The tokenizer column includes `TokenizeSingleWithComments`.
- [Profile metrics](profiles/metrics.json) cover the surrounding update loop, including recorder startup and shutdown. Divide `styleMs` by `styleCount` for the mean per recalculation. The separate 6× recordings include synthetic throttling overhead.
- [Timing data](results/timings.json) includes the 16-update runs and additional controls for variable registration, mixed percentages and computed-value checks. Run `python3 results/check.py` to recompute the medians and verify the profile counts.

Instruments sampled the renderer main thread at 1 ms intervals. Speedscope shows CPU samples with idle time omitted. The Chrome framework UUID matched the official arm64 debug symbols. Apple’s symbolizer reported an unsupported DWARF attribute, so inline frames may be missing. Unresolved addresses have been replaced with numbered labels.
