// Match the random.Random(str) calls in mcagent/world for the map preview.
globalThis.MCMapRandom = (() => {
  async function create(seedString) {
    // Python's version 2 string seed is the UTF-8 text followed by its SHA-512
    // digest, interpreted as a big-endian integer. MT takes the low word first.
    const text = new TextEncoder().encode(seedString);
    const digest = await globalThis.crypto.subtle.digest('SHA-512', text);
    const bytes = new Uint8Array(text.length + digest.byteLength);
    bytes.set(text);
    bytes.set(new Uint8Array(digest), text.length);
    const key = new Uint32Array(Math.ceil(bytes.length / 4));
    for (let i = 0; i < bytes.length; i++) {
      key[i >> 2] |= bytes[bytes.length - 1 - i] << (8 * (i % 4));
    }
    let words = key.length;
    while (words > 1 && !key[words - 1]) words--;

    // MT19937 array initialization. Uint32Array keeps each update modulo 2^32.
    const state = new Uint32Array(624);
    state[0] = 19650218;
    const mix = (word, factor) => Math.imul(word ^ (word >>> 30), factor);
    for (let i = 1; i < state.length; i++) {
      state[i] = mix(state[i - 1], 1812433253) + i;
    }
    let pos = 1;
    function advance() {
      if (++pos === state.length) {
        state[0] = state[state.length - 1];
        pos = 1;
      }
    }
    for (let i = 0; i < Math.max(state.length, words); i++) {
      const j = i % words;
      state[pos] = (state[pos] ^ mix(state[pos - 1], 1664525)) + key[j] + j;
      advance();
    }
    for (let i = 1; i < state.length; i++) {
      state[pos] = (state[pos] ^ mix(state[pos - 1], 1566083941)) - pos;
      advance();
    }
    state[0] = 0x80000000;
    pos = 0;

    // Advance one word at a time. Most map features sample only a few words.
    function next() {
      const following = (pos + 1) % state.length;
      const pair = (state[pos] & 0x80000000) | (state[following] & 0x7fffffff);
      let x = state[(pos + 397) % state.length] ^ (pair >>> 1) ^ ((pair & 1) ? 0x9908b0df : 0);
      state[pos] = x;
      pos = following;
      x ^= x >>> 11;
      x ^= (x << 7) & 0x9d2c5680;
      x ^= (x << 15) & 0xefc60000;
      return (x ^ (x >>> 18)) >>> 0;
    }

    function random() {
      return ((next() >>> 5) * 2 ** 26 + (next() >>> 6)) / 2 ** 53;
    }

    function randrange(start, stop) {
      if (stop === undefined) [start, stop] = [0, start];
      const width = stop - start;
      if (!Number.isSafeInteger(start) || !Number.isSafeInteger(stop) || width < 1 || width > 0xffffffff) {
        throw new RangeError('Expected a nonempty map range of fewer than 2^32 integers');
      }
      // Use the same number of high bits and rejected draws as Python.
      const shift = Math.clz32(width);
      let value;
      do { value = next() >>> shift; } while (value >= width);
      return start + value;
    }
    return {random, randrange, randint: (start, stop) => randrange(start, stop + 1)};
  }
  return {create};
})();
