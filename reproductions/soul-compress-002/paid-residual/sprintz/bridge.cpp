// Benchmark bridge for the pinned upstream Sprintz experiment.
// The bridge only decodes streams checked by run.py's two-lane frame walker.
#include "sprintz.h"

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

namespace {
constexpr std::size_t kMaxInputBytes = 4 * 4096;
// Generous write room for literal expansion and upstream vector staging.
constexpr std::size_t kNativeCapacity = 4 * kMaxInputBytes + 256;
constexpr std::size_t kVectorPadding = 256;

int fail(const char* message) {
    std::fprintf(stderr, "%s\n", message);
    return 1;
}

bool write_bytes(const void* bytes, std::size_t size) {
    return std::fwrite(bytes, 1, size, stdout) == size;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc != 3) {
        return fail("usage: sprintz-bridge encode|decode delta|xff");
    }
    const std::string operation = argv[1];
    const std::string arm = argv[2];
    if (arm != "delta" && arm != "xff") {
        return fail("unknown Sprintz predictor");
    }
    const std::uint16_t endian_probe = 1;
    if (*reinterpret_cast<const unsigned char*>(&endian_probe) != 1) {
        return fail("Sprintz bridge requires little-endian native words");
    }

    const auto encode = arm == "delta" ? sprintz_compress_delta_16b : sprintz_compress_xff_16b;
    const auto decode = arm == "delta" ? sprintz_decompress_delta_16b : sprintz_decompress_xff_16b;

    std::vector<unsigned char> input(kNativeCapacity + 1);
    const auto input_size = std::fread(input.data(), 1, input.size(), stdin);
    if (std::ferror(stdin) || input_size > kNativeCapacity) {
        return fail("input exceeds Sprintz benchmark bound or failed to read");
    }
    if (operation == "encode") {
        if (input_size > kMaxInputBytes || input_size % 4 != 0) {
            return fail("input must be a bounded sequence of little-endian 32-bit samples");
        }
        // On the checked little-endian target, low-then-high u16 lanes occupy
        // exactly the bytes of their source i32. This copy stages aligned input.
        std::vector<std::uint16_t> lanes((input_size + kVectorPadding) / 2);
        std::memcpy(lanes.data(), input.data(), input_size);
        std::vector<std::int16_t> compressed(kNativeCapacity / 2);
        const auto words = encode(lanes.data(), static_cast<std::uint32_t>(input_size / 2),
                                  compressed.data(), 2, true);
        if (words < 4 || static_cast<std::uint64_t>(words) * 2 + 1 >= kNativeCapacity) {
            return fail("upstream encoder returned an invalid word count");
        }
        // The API rounds down a byte cursor when returning 16-bit words.
        // Include one probe byte across the bridge. run.py walks the actual
        // frame and retains it only if it belongs to the emitted native bytes.
        return write_bytes(compressed.data(), static_cast<std::size_t>(words) * 2 + 1) ? 0 : 1;
    }
    if (operation == "decode") {
        if (input_size < 8) {
            return fail("missing Sprintz native metadata");
        }
        std::vector<std::int16_t> compressed((input_size + 1 + kVectorPadding) / 2);
        std::memcpy(compressed.data(), input.data(), input_size);
        std::vector<std::uint16_t> lanes((kMaxInputBytes + kVectorPadding) / 2);
        const auto words = decode(compressed.data(), lanes.data());
        if (words < 0 || static_cast<std::uint64_t>(words) * 2 > kMaxInputBytes || words % 2 != 0) {
            return fail("upstream decoder returned an invalid reconstructed word count");
        }
        return write_bytes(lanes.data(), static_cast<std::size_t>(words) * 2) ? 0 : 1;
    }
    return fail("unknown Sprintz bridge operation");
}
