/**
 * 100% Procedural Web Audio API Space Cinema Score Engine.
 * Synthesizes an Interstellar / 2001-inspired deep space soundscape:
 * - Cathedral pipe-organ harmonic chord voices that morph per Act
 * - Warm cosmic sub-bass hull drone
 * - Slow-breathing resonant low-pass filter sweep
 * - Subtle crystalline high-harmonic shimmer
 */
export class SpaceAudioEngine {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private filterNode: BiquadFilterNode | null = null;
  private lfoOsc: OscillatorNode | null = null;
  private voices: Array<{oscA: OscillatorNode; oscB: OscillatorNode; gain: GainNode}> = [];
  private subOsc: OscillatorNode | null = null;
  private shimmerOsc: OscillatorNode | null = null;
  private enabled = false;
  private currentChord: [number, number, number, number] = [55, 110, 164.81, 220];

  get isEnabled(): boolean {
    return this.enabled;
  }

  private ensureContext(): boolean {
    if (this.ctx) return true;
    const AudioCtx = window.AudioContext || (window as unknown as {webkitAudioContext?: typeof AudioContext}).webkitAudioContext;
    if (!AudioCtx) return false;

    const ctx = new AudioCtx();
    this.ctx = ctx;

    const master = ctx.createGain();
    master.gain.value = 0.0001;
    master.connect(ctx.destination);
    this.masterGain = master;

    // Warm cinematic low-pass filter with slow cosmic tide LFO
    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.value = 540;
    filter.Q.value = 1.4;
    filter.connect(master);
    this.filterNode = filter;

    const lfo = ctx.createOscillator();
    const lfoGain = ctx.createGain();
    lfo.type = 'sine';
    lfo.frequency.value = 0.085;
    lfoGain.gain.value = 210;
    lfo.connect(lfoGain);
    lfoGain.connect(filter.frequency);
    lfo.start();
    this.lfoOsc = lfo;

    // Deep sub-bass spacecraft & cosmos drone
    const sub = ctx.createOscillator();
    const subGain = ctx.createGain();
    sub.type = 'sine';
    sub.frequency.value = this.currentChord[0];
    subGain.gain.value = 0.24;
    sub.connect(subGain);
    subGain.connect(master);
    sub.start();
    this.subOsc = sub;

    // 4-voice Interstellar-inspired detuned pipe-organ/pad choir
    for (let i = 0; i < 4; i++) {
      const freq = this.currentChord[i];
      const oscA = ctx.createOscillator();
      const oscB = ctx.createOscillator();
      const voiceGain = ctx.createGain();

      oscA.type = i === 0 ? 'sawtooth' : 'triangle';
      oscB.type = 'sawtooth';
      oscA.frequency.value = freq;
      oscB.frequency.value = freq * 1.0038; // lush choir detune

      voiceGain.gain.value = i === 0 ? 0.095 : 0.068;
      oscA.connect(voiceGain);
      oscB.connect(voiceGain);
      voiceGain.connect(filter);

      oscA.start();
      oscB.start();
      this.voices.push({oscA, oscB, gain: voiceGain});
    }

    // High crystalline starlight overtone
    const shimmer = ctx.createOscillator();
    const shimmerGain = ctx.createGain();
    shimmer.type = 'sine';
    shimmer.frequency.value = this.currentChord[3] * 2;
    shimmerGain.gain.value = 0.018;
    shimmer.connect(shimmerGain);
    shimmerGain.connect(filter);
    shimmer.start();
    this.shimmerOsc = shimmer;

    return true;
  }

  async setEnabled(next: boolean): Promise<boolean> {
    if (next) {
      if (!this.ensureContext() || !this.ctx || !this.masterGain) {
        this.enabled = false;
        return false;
      }
      if (this.ctx.state === 'suspended') {
        try {
          await this.ctx.resume();
        } catch {
          // Will resume on next gesture
        }
      }
      const now = this.ctx.currentTime;
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setValueAtTime(Math.max(this.masterGain.gain.value, 0.0001), now);
      this.masterGain.gain.exponentialRampToValueAtTime(0.32, now + 1.4);
      this.enabled = true;
    } else {
      this.enabled = false;
      if (this.ctx && this.masterGain) {
        const now = this.ctx.currentTime;
        this.masterGain.gain.cancelScheduledValues(now);
        this.masterGain.gain.setValueAtTime(Math.max(this.masterGain.gain.value, 0.0001), now);
        this.masterGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.65);
      }
    }
    return this.enabled;
  }

  setChord(chordHz: [number, number, number, number], intensity = 1.0): void {
    this.currentChord = chordHz;
    if (!this.ctx || !this.filterNode) return;

    const now = this.ctx.currentTime;
    const glide = 2.6;

    if (this.subOsc) {
      this.subOsc.frequency.cancelScheduledValues(now);
      this.subOsc.frequency.exponentialRampToValueAtTime(Math.max(20, chordHz[0]), now + glide);
    }
    for (let i = 0; i < this.voices.length; i++) {
      const target = Math.max(30, chordHz[i] ?? chordHz[0]);
      this.voices[i].oscA.frequency.cancelScheduledValues(now);
      this.voices[i].oscB.frequency.cancelScheduledValues(now);
      this.voices[i].oscA.frequency.exponentialRampToValueAtTime(target, now + glide);
      this.voices[i].oscB.frequency.exponentialRampToValueAtTime(target * 1.0038, now + glide);
    }
    if (this.shimmerOsc) {
      this.shimmerOsc.frequency.cancelScheduledValues(now);
      this.shimmerOsc.frequency.exponentialRampToValueAtTime(
        Math.max(80, chordHz[3] * 2),
        now + glide,
      );
    }

    // Swell filter openness gently for dramatic acts (like Gargantua)
    const cutoff = 420 + Math.max(0, Math.min(1, intensity)) * 460;
    this.filterNode.frequency.setTargetAtTime(cutoff, now, 1.5);
  }

  dispose(): void {
    try {
      this.lfoOsc?.stop();
      this.subOsc?.stop();
      this.shimmerOsc?.stop();
      for (const v of this.voices) {
        v.oscA.stop();
        v.oscB.stop();
      }
      if (this.ctx && this.ctx.state !== 'closed') {
        void this.ctx.close();
      }
    } catch {
      // Ignore cleanup errors if AudioContext already closed
    }
    this.voices = [];
    this.ctx = null;
    this.masterGain = null;
    this.filterNode = null;
  }
}
