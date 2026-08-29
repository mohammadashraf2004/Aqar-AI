/**
 * Pure PCM/base64 conversions shared by both audio backends.
 *
 * Gemini Live speaks base64-wrapped **little-endian PCM16 mono**; every audio
 * engine we talk to speaks `Float32Array` in [-1, 1]. These four functions are
 * the whole of that translation, kept away from `AudioContext` so they can be
 * unit-tested and so the web and native backends can't drift apart on it.
 */

export function b64ToBytes(b64: string): Uint8Array {
  const bin = globalThis.atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

export function bytesToB64(bytes: Uint8Array): string {
  // Chunked, because `String.fromCharCode(...bytes)` on a whole frame blows
  // the argument limit on Hermes for anything past a few thousand samples.
  let bin = "";
  const CHUNK = 0x2000;
  for (let i = 0; i < bytes.length; i += CHUNK) {
    bin += String.fromCharCode(...bytes.subarray(i, i + CHUNK));
  }
  return globalThis.btoa(bin);
}

/** Float samples in [-1, 1] → base64 PCM16LE, the wire format Gemini expects. */
export function floatsToPcm16B64(f32: Float32Array): string {
  const i16 = new Int16Array(f32.length);
  for (let i = 0; i < f32.length; i++) {
    const s = Math.max(-1, Math.min(1, f32[i]!));
    i16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return bytesToB64(new Uint8Array(i16.buffer));
}

/**
 * base64 PCM16LE → float samples in [-1, 1], ready for an audio buffer.
 *
 * The `<ArrayBuffer>` is load-bearing, not decoration: `AudioBuffer.copyToChannel`
 * demands a view over a plain `ArrayBuffer`, and a bare `Float32Array` widens to
 * `ArrayBufferLike` (which admits `SharedArrayBuffer`) and is rejected.
 */
export function pcm16B64ToFloats(b64: string): Float32Array<ArrayBuffer> {
  const bytes = b64ToBytes(b64);
  // A truncated frame would misalign every following sample; drop the odd byte.
  const usable = bytes.byteLength - (bytes.byteLength % 2);
  const i16 = new Int16Array(bytes.buffer, bytes.byteOffset, usable / 2);
  const f32 = new Float32Array(i16.length);
  for (let i = 0; i < i16.length; i++) f32[i] = i16[i]! / 0x8000;
  return f32;
}

/**
 * Root-mean-square loudness of a frame, normalised to roughly [0, 1].
 *
 * This is what makes the orb move with the actual voice instead of on a timer.
 * Speech RMS sits around 0.05–0.3, so it is scaled up and clamped — a meter
 * that only ever twitches in its bottom tenth reads as broken.
 */
export function frameLevel(f32: Float32Array): number {
  if (f32.length === 0) return 0;
  let sum = 0;
  for (let i = 0; i < f32.length; i++) sum += f32[i]! * f32[i]!;
  return Math.min(1, Math.sqrt(sum / f32.length) * 3.2);
}
