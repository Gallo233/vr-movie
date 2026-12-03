import * as THREE from 'three';

export interface FilmAct {
  id: number;
  code: string;
  title: string;
  subtitle: string;
  startTime: number;
  endTime: number;
  /** Target world-stage offset relative to viewer origin (meters) */
  stageOffset: THREE.Vector3;
  /** Target world-stage Euler rotation (radians) to frame the 180° vista */
  stageRotation: THREE.Euler;
  /** Directional sunlight color */
  sunColor: number;
  /** Directional sunlight intensity */
  sunIntensity: number;
  /** Planetary fill bounce color */
  fillColor: number;
  /** Planetary fill intensity */
  fillIntensity: number;
  /** Black hole visibility / intensity factor (0..1) */
  singularityGlow: number;
  /** Monolith presence factor (0..1) */
  monolithReveal: number;
  /** Musical chord frequencies (Hz) for the procedural organ/pad */
  chordHz: [number, number, number, number];
}

export interface CinemaPlaybackState {
  playing: boolean;
  currentTime: number;
  duration: number;
  currentActIndex: number;
  audioEnabled: boolean;
  vrBackdropEnabled: boolean;
  consoleCollapsed: boolean;
}
