# Blink tokenizes the full substituted value again at every var() reference

Blink currently tokenizes the full text of a custom property each time a `var()` reference to it is substituted. A substituted value contains the text of all the values it references, so nested references tokenize the same text many times.

[Issue 342214592, comment 12](https://issues.chromium.org/issues/342214592#comment12) reports a page affected by this. [Comment 14](https://issues.chromium.org/issues/342214592#comment14) asks for a separate issue. [Issue 598806967](https://issues.chromium.org/issues/598806967) is a different problem. It covers rule matching for elements that do not depend on the changed property.

## Steps to reproduce

1. [Download aliases.html](https://raw.githubusercontent.com/kurtextrem/chromium-css-vars/main/substitution/aliases.html) and open it locally in Chrome. No server or dependencies are required.
2. Click **Run**.

Each of 441 elements passes one inherited `calc()` value through a chain of aliases (`--p1: var(--p0); --p2: var(--p1)`). No other property reads the result. Each update changes the inherited value and reads one computed value to force a style update.

## Expected behavior

Adding an alias should not require tokenizing the full value again.

## Actual behavior

Computed values are correct. The time per update grows with the number of aliases multiplied by the length of the value.

| Aliases | 20 terms in the value | 200 terms in the value |
| ---: | ---: | ---: |
| 0 | 0.8 ms | 3.2 ms |
| 5 | 2.6 ms | 16.8 ms |
| 10 | 4.3 ms | 29.8 ms |
| 20 | 7.9 ms | 56.7 ms |

Headless Chrome 159.0.8154.113 on macOS arm64, no CPU throttling. Each entry is the median across five fresh pages. The value for each page is the median of 12 updates after four warm-up updates.

The [ring demo](https://chenglou.me/pure-css-shaders-art/ringBenchmarks/ringJsTimerCSSRest.html) from comment 12 is a larger example. These are times for one forced update of its 441 cells, with every cell read:

| Browser | Median | Range of medians across runs |
| --- | ---: | ---: |
| Chrome 159.0.8154.113 | 390 ms | 385–393 ms |
| Firefox 162.0 | 50 ms | 32–298 ms |
| WebKit 27.2 (Playwright build) | 542 ms | 537–547 ms |

Other programs were using the CPU during these runs, which affected Firefox the most. The fastest single Firefox update took 28 ms with the default thread count and with `STYLO_THREADS=1`, so parallel styling does not explain the difference.

## Cause

`StyleCascade::TokenSequence::Append(StringView, ...)` in [style_cascade.cc](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/third_party/blink/renderer/core/css/resolver/style_cascade.cc) tokenizes the whole string. It needs the tokens for two things:

- the feature flags of the value, for example whether it contains font-relative units
- the last token, which decides whether a `/**/` must be inserted before the next one

In the ring demo each cell has about 1.3 KB of declarations. Substitution appends about 113 KB of text per cell, all of which is tokenized. In [the native CPU profile](../profiles/blink.speedscope.json) (select "Ring animation"), 48% of the style recalculation samples are tokenization outside the final property parse. The final parse of `background-color` is another 43%. It is not addressed here.

## Possible fix

Firefox stores the types of the first and last token with each value and does not tokenize it again. See `VariableValue::push` in [custom_properties.rs](https://github.com/mozilla-firefox/firefox/blob/main/servo/components/style/custom_properties.rs).

`CSSVariableData` must stay within 4 bytes and has one unused bit. [tokenize-once.patch](tokenize-once.patch) uses it to mark substituted values whose last token is a `)`. A comment is never needed after that token. If such a value has no other feature flags, `Append()` only tokenizes its first token. Values with other flags, such as those with `em` units, are still scanned, so that cycle detection does not change.

**The patch has not been compiled or tested.** It applied to main on 2026-12-22. The values expected by its new unit tests match what Chrome 159 returns today.

## Data

[timings.json](timings.json) contains the measurements. Run `python3 substitution/check.py` to recompute the medians.
