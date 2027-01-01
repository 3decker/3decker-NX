// PNRT shim for Eden's common/uint128.h: the one function mod_redraw.cpp calls (the wide page's aspect comparison, runtime 26).
#pragma once

#include "common/common_types.h"

namespace Common {
/// a * b in 128 bits: [0] the low half, [1] the high half.
[[nodiscard]] static inline u128 Multiply64Into128(u64 a, u64 b) {
    const unsigned __int128 p = static_cast<unsigned __int128>(a) * b;
    return {static_cast<u64>(p), static_cast<u64>(p >> 64)};
}
} // namespace Common
