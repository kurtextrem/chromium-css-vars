// Compares the decimal conversion in calc-fast-paths.patch with strtod().
// This is a copy of the logic. It does not build or test Chromium code.
//   clang++ -std=c++20 -O2 decimal-check.cc -o decimal-check && ./decimal-check
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

static double Convert(const char* text, unsigned length) {
  static constexpr double kPowersOfTen[] = {1.0, 1e1, 1e2,  1e3,  1e4,  1e5,
                                            1e6, 1e7, 1e8,  1e9,  1e10, 1e11,
                                            1e12, 1e13, 1e14, 1e15};
  uint64_t digits = 0;
  unsigned fraction_digits = 0;
  bool in_fraction = false;
  for (unsigned i = 0; i < length; ++i) {
    if (text[i] == '.') {
      in_fraction = true;
      continue;
    }
    digits = digits * 10 + (text[i] - '0');
    fraction_digits += in_fraction;
  }
  return digits / kPowersOfTen[fraction_digits];
}

static bool Matches(const char* text, unsigned length) {
  const double actual = Convert(text, length);
  const double expected = strtod(text, nullptr);
  return memcmp(&actual, &expected, sizeof(actual)) == 0;
}

int main() {
  char text[32];
  uint64_t mismatches = 0;

  // Random decimals with 1 to 15 digits.
  std::mt19937_64 random(42);
  constexpr uint64_t kRandomValues = 60'000'000;
  for (uint64_t i = 0; i < kRandomValues; ++i) {
    const unsigned digits = 1 + random() % 15;
    const unsigned whole_digits = random() % digits;
    uint64_t bits = random();
    char* end = text;
    for (unsigned k = 0; k < digits; ++k) {
      if (k == whole_digits) *end++ = '.';
      if (k == 8) bits = random();
      *end++ = '0' + bits % 10;
      bits /= 10;
    }
    *end = 0;
    mismatches += !Matches(text, end - text);
  }

  // Every decimal below 10 with 1 to 6 fraction digits.
  uint64_t all = 0;
  for (unsigned places = 1, scale = 10; places <= 6; ++places, scale *= 10) {
    for (unsigned value = 0; value < 10 * scale; ++value, ++all) {
      const int length = snprintf(text, sizeof(text), "%u.%0*u", value / scale,
                                  places, value % scale);
      mismatches += !Matches(text, length);
    }
  }
  printf("%llu random, %llu exhaustive, %llu mismatches\n",
         (unsigned long long)kRandomValues, (unsigned long long)all,
         (unsigned long long)mismatches);
  return mismatches != 0;
}
