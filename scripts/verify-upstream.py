import ctypes as c
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
fixtures = [
    ("TEST1", 0, 11025, 1, 9, False, 1365, 28666, 51),
    ("TEST2", 1, 11025, 1, 9, False, 1365, 28666, 51),
    ("TEST3", 2, 11025, 1, 9, False, 4096, 77824, 5),
    ("TEST4", 3, 11025, 1, 9, False, 1365, 28666, 51),
    ("TEST5", 4, 11025, 1, 9, False, 1024, 20480, 76),
    ("DOWNSAMPLE", 1, 44100, 2, 7, False, 1365, 28666, 35),
    ("UPSAMPLE", 1, 8000, 1, 7, False, 1365, 28666, 27),
    ("SILENCE", 3, 11025, 1, 5, True, 1365, 28666, 15),
]
if len(sys.argv) != 2:
    sys.exit("Usage: python3 scripts/verify-upstream.py /absolute/path/to/libchromaprint")
expected = dict(re.findall(r'priv const GOLDEN_(\w+): str = "([^"]+)"',
                           (root / "pipeline_tests.blood").read_text()))
codec_golden = re.search(r'priv const CODEC_GOLDEN: str = "([^"]+)"',
                         (root / "codec_tests.blood").read_text())[1].encode()

library = c.CDLL(str(pathlib.Path(sys.argv[1]).resolve()))
PTR = c.c_void_p

def abi(name, result, *args):
    fn = getattr(library, 'chromaprint_' + name)
    fn.restype, fn.argtypes = result, list(args)
    return fn

new = abi('new', PTR, c.c_int)
free = abi('free', None, PTR)
version = abi('get_version', c.c_char_p)
start = abi('start', c.c_int, PTR, c.c_int, c.c_int)
feed = abi('feed', c.c_int, PTR, c.POINTER(c.c_int16), c.c_int)
finish = abi('finish', c.c_int, PTR)
get = abi('get_fingerprint', c.c_int, PTR, c.POINTER(c.c_char_p))
raw_fingerprint = abi('get_raw_fingerprint', c.c_int, PTR, c.POINTER(c.POINTER(c.c_uint32)), c.POINTER(c.c_int))
decode = abi('decode_fingerprint', c.c_int, c.c_char_p, c.c_int, c.POINTER(c.POINTER(c.c_uint32)), c.POINTER(c.c_int), c.POINTER(c.c_int), c.c_int)
encode = abi('encode_fingerprint', c.c_int, c.POINTER(c.c_uint32), c.c_int, c.c_int,
             c.POINTER(c.c_void_p), c.POINTER(c.c_int), c.c_int)
deallocate = abi('dealloc', None, PTR)
hop = abi('get_item_duration', c.c_int, PTR)
delay = abi('get_delay', c.c_int, PTR)

def fixture(rate, channels, seconds, silence=False):
    def triangle(p):
        return abs(p % 4096 - 2048) - 1024
    for i in range(rate * seconds):
        block = i * 7 // rate
        one = triangle(i * (43 + block * 17 % 131) * 11025 // rate)
        two = triangle(i * (89 + block * 23 % 149) * 11025 // rate)
        for ch in range(channels):
            yield 0 if silence and i < rate // 2 else one * (8 + ch) + two * (5 - ch)

print(f"libchromaprint {version().decode()}")
for name, algorithm, rate, channels, seconds, silence, stride, latency, length in fixtures:
    data = list(fixture(rate, channels, seconds, silence))
    ctx = new(algorithm)
    assert ctx and start(ctx, rate, channels)
    encoded = c.c_char_p()
    values, count = c.POINTER(c.c_uint32)(), c.c_int()
    decoded, size, tag = c.POINTER(c.c_uint32)(), c.c_int(), c.c_int()
    try:
        # Odd chunk lengths force the stereo case across partial frames.
        for i in range(0, len(data), 7919):
            chunk = data[i:i + 7919]
            assert feed(ctx, (c.c_int16 * len(chunk))(*chunk), len(chunk))
        assert finish(ctx)
        assert get(ctx, c.byref(encoded))
        assert raw_fingerprint(ctx, c.byref(values), c.byref(count))
        golden = expected[name].encode()
        assert encoded.value == golden, name
        assert (hop(ctx), delay(ctx), count.value) == (stride, latency, length), name
        assert decode(golden, len(golden), c.byref(decoded), c.byref(size), c.byref(tag), 1)
        assert (size.value, tag.value) == (length, algorithm), name
        assert values[:length] == decoded[:length], name
    finally:
        for pointer in (encoded, values, decoded):
            deallocate(pointer)
        free(ctx)
    print(f"{name}: {length} subfingerprints and timing metadata agree")

raw = (c.c_uint32 * 5)(0, 0x80000040, 0x80000040, 0xffffffff, 0)
encoded, size = c.c_void_p(), c.c_int()
decoded, count, tag = c.POINTER(c.c_uint32)(), c.c_int(), c.c_int()
try:
    assert encode(raw, len(raw), 255, c.byref(encoded), c.byref(size), 1)
    assert c.string_at(encoded, size.value) == codec_golden
    assert decode(codec_golden, len(codec_golden), c.byref(decoded),
                  c.byref(count), c.byref(tag), 1)
    # Some upstream builds sign-extend the header byte into the C int.
    assert count.value == len(raw) and tag.value & 255 == 255
    assert decoded[:count.value] == list(raw)
finally:
    deallocate(encoded)
    deallocate(decoded)
print("The codec boundary fixture round-trips through the upstream C API.")
