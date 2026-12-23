/** The exchange bell, made with the Web Audio API. No sound file is needed. */

const MUTED = "bell-muted";
/** Strikes of the clapper, in seconds. An exchange bell is struck fast. */
const GAP = 0.15;
export const STRIKES = Array.from({ length: 9 }, (_, index) => index * GAP);
/** The clapper touches one side, then the other. */
export const CLAPPER_SPEED = Math.PI / GAP;
/** Frequencies of a bell are not multiples of each other: [ratio, loudness, seconds]. */
const PARTIALS = [
  [0.5, 0.3, 2.6], [1, 0.55, 2.2], [1.19, 0.4, 1.7], [1.5, 0.22, 1.4], [2, 0.42, 1.2],
  [2.52, 0.2, 0.8], [3.01, 0.16, 0.6], [4.17, 0.1, 0.35], [5.43, 0.06, 0.2],
] as const;
const PITCH = 660;

export const isMuted = () => localStorage.getItem(MUTED) === "yes";
export const setMuted = (muted: boolean) => localStorage.setItem(MUTED, muted ? "yes" : "no");

export type Played = "played" | "muted" | "blocked";

let context: AudioContext | null = null;

function strike(audio: AudioContext, output: AudioNode, at: number, loudness: number) {
  for (const [ratio, level, seconds] of PARTIALS) {
    const tone = audio.createOscillator();
    const envelope = audio.createGain();
    tone.frequency.value = PITCH * ratio;
    // A small shift between strikes, as on a real bell.
    tone.detune.value = (Math.random() - 0.5) * 6;
    envelope.gain.setValueAtTime(0.0001, at);
    envelope.gain.exponentialRampToValueAtTime(level * loudness, at + 0.004);
    envelope.gain.exponentialRampToValueAtTime(0.0001, at + seconds);
    tone.connect(envelope).connect(output);
    tone.start(at);
    tone.stop(at + seconds + 0.05);
  }
}

/** Must be called from a click: browsers refuse sound before the first action of the visitor. */
export async function ringBell(): Promise<Played> {
  if (isMuted()) return "muted";
  if (typeof AudioContext === "undefined") return "blocked";
  try {
    context ??= new AudioContext();
    // Some browsers never answer when they refuse, so the wait is short.
    await Promise.race([context.resume(), new Promise((done) => setTimeout(done, 400))]);
    if (context.state !== "running") return "blocked";
    const output = context.createGain();
    const limiter = context.createDynamicsCompressor();
    output.gain.value = 0.32;
    output.connect(limiter).connect(context.destination);
    const start = context.currentTime + 0.02;
    STRIKES.forEach((delay, index) => strike(context as AudioContext, output, start + delay, index === 0 ? 1 : 0.72));
    return "played";
  } catch {
    return "blocked";
  }
}

/** Used when the visitor mutes while the bell is ringing. */
export function silenceBell() {
  void context?.close();
  context = null;
}
