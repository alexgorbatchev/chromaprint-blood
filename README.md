# chromaprint-blood

Generate AcoustID-compatible fingerprints from interleaved signed 16-bit PCM, read and write the Chromaprint fingerprint format, and locate matching excerpts. The Blood library uses the first-party `audio` FFT. The fixed-point resampler, chroma classifier, codec, and matcher run in Blood.

## Install

Use Blood 0.0.30 with the published lockfile. Pin the dependency to a full commit SHA and run `blood pkg lock`.

```blood
deps: [
    Dep {
        name: "chromaprint"
        source: .Git { url: "https://github.com/alexgorbatchev/chromaprint-blood.git", rev: "<commit SHA>" }
    }
]
grants: [Grant { via: ["chromaprint", "audio"], source: .Blood, caps: [.Fs] }]
```

The first-party audio package declares filesystem access. Fingerprinting and matching require no filesystem, subprocess, or network operations. Consumers decode media containers before feeding PCM.

## Fingerprint and match

```blood
let context = chromaprint.Context.new(chromaprint.DEFAULT_ALGORITHM)
context.start(44100, 2)?
context.feed(stereo_samples[..])?
context.finish()?

let encoded = context.fingerprint()?
let decoded = chromaprint.decode_base64(encoded)?
let matcher = chromaprint.Matcher.new(context.algorithm())
let segments = matcher.match_fingerprints(decoded.raw[..], reference_items[..])?
```

Feed any number of chunks. A partial interleaved frame carries into the next chunk. The supported source sample rates are 1,001–768,000 Hz. The stream mixes channels to mono and normalizes to 11,025 Hz. Use `finish` to flush a resampling block and `start` to begin a fresh stream. Use `clear` to release fingerprint items while retaining the analysis state.

Raw items are unsigned 32-bit values. `encode` and `decode` handle the binary format, and their Base64 counterparts use the URL-safe unpadded representation. Header-only readers expose the item count and algorithm tag, including unknown tags. Blood exposes the unsigned byte. Some upstream C builds sign-extend IDs above 127. Use the same fingerprint algorithm on both sides of a comparison. Segment starts and durations count fingerprint items. The matcher provides timing conversion and reports mean bit errors per item.

## Compatibility

Eight synthetic PCM cases agree byte for byte with libchromaprint 1.6.2 and [gochromaprint](https://github.com/alexgorbatchev/gochromaprint/tree/1963778ba6c8dd34c20068b81a0dfdf52ed00824), including all five presets, stereo downsampling, mono upsampling, and leading silence. This library has a Blood API. The optional upstream check calls the upstream C ABI to verify timing metadata and fingerprint interchange.

The [Rust implementation](https://github.com/alexgorbatchev/chromaprint-rust/tree/1b9b92610ca93bdf43d38a8fa39699188c073194) agrees on six of the eight cases. On the Test3 fixture, Go, upstream, and Blood use a 4,096-sample hop and produce five items. Rust uses a 1,365-sample hop, interpolates pitch, and produces 51 items. On the 8 kHz fixture, a single upstream or Go flush produces 27 items, matching Blood. Rust drains more resampler output and produces 35. The matcher chooses the greater offset on equal votes, following Go. It merges only adjacent segments, following Rust, so a noisy gap remains visible in the results.

The scope of exact PCM parity is the tested fixtures. Floating-point FFT implementations can differ near classifier thresholds.

## Validation

Run `just setup` and `just check` for the native Blood tests. Run `just test-upstream /absolute/path/to/libchromaprint` to regenerate the synthetic test signals in memory, compare exact fingerprints, and verify codec interchange through the upstream C API. The tests require no audio downloads or recordings.

## License

MIT. See [LICENSE](LICENSE) for the original implementation notices.
