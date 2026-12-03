import * as THREE from 'three';
import type {FilmAct} from './types.ts';

/** Total runtime of the 5-Act 180° immersive space film in seconds. */
export const FILM_DURATION = 180;

/**
 * Five choreographed cinematic acts spanning 180 seconds.
 * Instead of moving the WebXR camera directly (which conflicts with 6DoF head
 * tracking), we smoothly glide the entire cosmic stage around the viewer so
 * the viewer always remains comfortably anchored in 6DoF space while colossal
 * megastructures and celestial worlds sweep across their 180° forward vista.
 */
export const FILM_ACTS: FilmAct[] = [
  {
    id: 0,
    code: 'I',
    title: '晨曦对接',
    subtitle: 'ORBITAL DAWN · 巨型双环空间站破晓巡航',
    startTime: 0,
    endTime: 36,
    stageOffset: new THREE.Vector3(0, 0, 0),
    stageRotation: new THREE.Euler(0.03, 0.0, 0.0),
    sunColor: 0xfff1dc,
    sunIntensity: 4.4,
    fillColor: 0x3b6cb7,
    fillIntensity: 1.15,
    singularityGlow: 0.72,
    monolithReveal: 0.0,
    chordHz: [55.0, 110.0, 164.81, 220.0], // A1, A2, E3, A3 (vast open 5th)
  },
  {
    id: 1,
    code: 'II',
    title: '穹顶漫步',
    subtitle: 'CENTRIFUGE FLYBY · 贴近离心居住环与桁架主轴',
    startTime: 36,
    endTime: 72,
    stageOffset: new THREE.Vector3(-4.2, -1.6, 5.8),
    stageRotation: new THREE.Euler(0.09, -0.22, 0.04),
    sunColor: 0xffefd2,
    sunIntensity: 4.8,
    fillColor: 0x5c85c8,
    fillIntensity: 1.35,
    singularityGlow: 0.78,
    monolithReveal: 0.0,
    chordHz: [65.41, 130.81, 196.0, 246.94], // C2, C3, G3, B3 (maj7 wonder)
  },
  {
    id: 2,
    code: 'III',
    title: '沧海星辰',
    subtitle: 'RING PLANE · 巨型环状气态行星与海洋系外世界',
    startTime: 72,
    endTime: 108,
    stageOffset: new THREE.Vector3(6.2, 2.2, 3.0),
    stageRotation: new THREE.Euler(-0.06, 0.34, -0.03),
    sunColor: 0xfff5e4,
    sunIntensity: 4.2,
    fillColor: 0x2f93d1,
    fillIntensity: 1.55,
    singularityGlow: 0.82,
    monolithReveal: 0.0,
    chordHz: [73.42, 146.83, 220.0, 261.63], // D2, D3, A3, C4 (cosmic Dorian)
  },
  {
    id: 3,
    code: 'IV',
    title: '视界边缘',
    subtitle: 'GARGANTUA · 引力透镜黑洞与相对论吸积盘',
    startTime: 108,
    endTime: 144,
    stageOffset: new THREE.Vector3(-5.8, 0.8, 2.5),
    stageRotation: new THREE.Euler(0.02, -0.38, -0.05),
    sunColor: 0xffc784,
    sunIntensity: 3.6,
    fillColor: 0xd98236,
    fillIntensity: 1.65,
    singularityGlow: 1.0,
    monolithReveal: 0.15,
    chordHz: [49.0, 98.0, 146.83, 233.08], // G1, G2, D3, Bb3 (Interstellar organ grandeur)
  },
  {
    id: 4,
    code: 'V',
    title: '黑石启示',
    subtitle: 'MONOLITH · 1:4:9 黑石共振与群星深空',
    startTime: 144,
    endTime: 180,
    stageOffset: new THREE.Vector3(0.4, -0.4, 1.4),
    stageRotation: new THREE.Euler(0.04, 0.06, 0.0),
    sunColor: 0xf4f0ff,
    sunIntensity: 4.0,
    fillColor: 0x5c6bc0,
    fillIntensity: 1.25,
    singularityGlow: 0.92,
    monolithReveal: 1.0,
    chordHz: [55.0, 110.0, 174.61, 261.63], // A1, A2, F3, C4 (transcendent resolution)
  },
];

export const STATION_ANCHOR = new THREE.Vector3(0.0, 2.8, -15.5);
/** Distant star position in the 180° forward-right vista */
export const SUN_DIRECTION = new THREE.Vector3(0.68, 0.38, -0.62).normalize();
/**
 * Front-3/4 orbital key sunlight direction (positive Z) so the viewer-facing
 * hemisphere of the close-up space station & planets catches razor-sharp
 * unfiltered sunlight, gleaming metallic bevels, and dramatic deep-space shadows.
 */
export const KEY_LIGHT_DIRECTION = new THREE.Vector3(0.72, 0.44, 0.54).normalize();

export function getActIndexForTime(timeSec: number): number {
  const clamped = ((timeSec % FILM_DURATION) + FILM_DURATION) % FILM_DURATION;
  for (let i = FILM_ACTS.length - 1; i >= 0; i--) {
    if (clamped >= FILM_ACTS[i].startTime) {
      return i;
    }
  }
  return 0;
}

export function formatTimecode(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}
