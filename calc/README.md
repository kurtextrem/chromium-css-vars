# Faster paths for plain numbers in calc()

This is a follow-up to [issue 599513507](https://issues.chromium.org/issues/599513507). That issue covers repeated tokenization during `var()` substitution. This patch covers part of the cost of parsing the resulting `calc()` text.

**[calc-fast-paths.patch](calc-fast-paths.patch) has not been compiled or tested in Chromium, and no speedup has been measured.** It applied to main on 2026-12-22. It is independent of [tokenize-once.patch](../substitution/tokenize-once.patch).

## Changes

- **Arithmetic on two plain numbers.** `CSSMathExpressionOperation::CreateArithmeticOperationSimplified()` currently determines the type of both operands and passes them to `EvaluateOperator()` in a heap-allocated vector. The patch computes the result directly if both operands are number literals.
- **Short decimals.** `CSSTokenizer::ConsumeNumber()` has a fast path for integers, but decimals such as `0.25` go through the general conversion. The patch reads the digits as an integer and divides by a power of ten. With at most 15 digits both are exact in a double, so the result is correctly rounded. Longer decimals, numbers with an exponent and 16-bit strings use the general conversion as before.

## Profile

Share of style recalculation samples in [the native CPU profile](../profiles/blink.speedscope.json) of the ring animation (Chrome 159):

| Function | Samples |
| --- | ---: |
| `CreateArithmeticOperationSimplified` | 14.4% |
| Decimal conversion during `var()` substitution | 10.0% |
| Decimal conversion in the final property parse | 3.6% |

These are upper limits for the possible gain. Most of the 10.0% also goes away with `tokenize-once.patch`.

## Check

[decimal-check.cc](decimal-check.cc) contains a copy of the decimal conversion and compares it with `strtod()`. There are no mismatches in 60 million random decimals with up to 15 digits, or in all decimals below 10 with up to six fraction digits.
