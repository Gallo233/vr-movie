import * as THREE from 'three';
import * as xb from 'xrblocks';
import {SpaceAudioEngine} from './audio/SpaceAudioEngine.ts';
import {
  FILM_ACTS,
  FILM_DURATION,
  KEY_LIGHT_DIRECTION,
  STATION_ANCHOR,
  getActIndexForTime,
} from './constants.ts';
import {CelestialBodies} from './scene/CelestialBodies.ts';
import {DeepSpaceEnvironment} from './scene/DeepSpaceEnvironment.ts';
import {
  createProceduralTexturePack,
  type ProceduralTexturePack,
} from './scene/ProceduralTextures.ts';
import {MonumentalSpaceStation} from './scene/SpaceStationBuilder.ts';
import type {CinemaPlaybackState} from './types.ts';
import {CinemaConsole} from './ui/CinemaConsole.ts';

/**
 * Generates an authentic orbital deep-space PMREM IBL environment map:
 * - Warm unfiltered solar specular lobe in the front-3/4 key direction
 * - Luminous sapphire planetary Earthshine bounce from below-right
 * - Warm amber Gargantua accretion glow from the left horizon
 * - Deep velvety cosmic zenith (ZERO artificial white studio softbox squares!)
 */
function createCosmicEnvironmentMap(
  renderer: THREE.WebGLRenderer,
): THREE.WebGLRenderTarget {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();

  const envScene = new THREE.Scene();
  const skyGeo = new THREE.SphereGeometry(20, 32, 24);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    uniforms: {
      uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
    },
    vertexShader: `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uSunDir;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        // Deep orbital starlit base so shadowed metals still read cleanly
        vec3 col = vec3(0.055, 0.075, 0.12);

        // Brilliant unfiltered solar specular lobe (front-right-above)
        float sunDot = max(dot(d, normalize(uSunDir)), 0.0);
        col += vec3(3.8, 3.3, 2.7) * pow(sunDot, 24.0);
        col += vec3(1.1, 0.92, 0.72) * pow(sunDot, 4.0) * 0.45;

        // Sapphire-blue planetary Earth/Ocean albedo bounce from below-right
        vec3 planetDir = normalize(vec3(0.35, -0.78, 0.52));
        float planetDot = max(dot(d, planetDir), 0.0);
        col += vec3(0.32, 0.64, 1.15) * pow(planetDot, 2.2) * 0.85;

        // Warm golden-amber Gargantua accretion-disk bounce from left horizon
        vec3 bhDir = normalize(vec3(-0.82, 0.22, -0.45));
        float bhDot = max(dot(d, bhDir), 0.0);
        col += vec3(1.45, 0.72, 0.24) * pow(bhDot, 5.0) * 0.9;

        // Subtle cool starlight rim from behind-above
        vec3 rimDir = normalize(vec3(-0.2, 0.75, -0.62));
        float rimDot = max(dot(d, rimDir), 0.0);
        col += vec3(0.35, 0.52, 0.85) * pow(rimDot, 3.0) * 0.45;

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  envScene.add(new THREE.Mesh(skyGeo, skyMat));

  const renderTarget = pmrem.fromScene(envScene, 0.02);
  skyGeo.dispose();
  skyMat.dispose();
  pmrem.dispose();
  return renderTarget;
}

/**
 * Main XR Blocks Script orchestrating the 180° Immersive Space Odyssey Film.
 * Coordinates:
 * - ACES Filmic PBR pipeline + Custom Orbital Cosmic IBL reflections
 * - Close-up monumental dual-ring centrifuge space station & docking shuttle
 * - Far-field ringed gas giant, Gargantua black hole, oceanic exoplanet, volcanic world & 1:4:9 Monolith
 * - 5-Act smoothly damped orbital choreography keeping 6DoF WebXR head-tracking 100% comfortable
 * - Procedural Web Audio cosmic organ score & low-profile spatial cinema console
 */
export class SpaceOdysseyScene extends xb.Script {
  private textures: ProceduralTexturePack | null = null;
  private envRenderTarget: THREE.WebGLRenderTarget | null = null;

  private cosmicStage = new THREE.Group();
  private deepSpace: DeepSpaceEnvironment | null = null;
  private celestialBodies: CelestialBodies | null = null;
  private spaceStation: MonumentalSpaceStation | null = null;
  private cinemaConsole: CinemaConsole | null = null;
  private audioEngine = new SpaceAudioEngine();

  private sunLight!: THREE.DirectionalLight;
  private planetFillLight!: THREE.DirectionalLight;
  private rimLight!: THREE.DirectionalLight;
  private hemiLight!: THREE.HemisphereLight;

  private state: CinemaPlaybackState = {
    playing: true,
    currentTime: 0,
    duration: FILM_DURATION,
    currentActIndex: 0,
    audioEnabled: false,
    vrBackdropEnabled: true,
    consoleCollapsed: false,
  };

  private elapsedTotal = 0;
  private lastUiSyncTime = -1;
  private currentSingularityGlow = 0.72;
  private currentMonolithReveal = 0.0;
  private uiValidated = false;
  private frameCounter = 0;

  // Pre-allocated math helpers (zero GC inside update loop)
  private readonly _cameraPos = new THREE.Vector3();
  private readonly _targetPos = new THREE.Vector3();
  private readonly _targetEuler = new THREE.Euler();
  private readonly _targetQuat = new THREE.Quaternion();
  private readonly _targetSunColor = new THREE.Color();
  private readonly _targetFillColor = new THREE.Color();

  private readonly handleKeyDown = (event: KeyboardEvent) => {
    if (event.repeat) return;
    if (event.code === 'Space') {
      event.preventDefault();
      this.togglePlay();
    } else if (event.key === 'h' || event.key === 'H') {
      this.toggleCollapse();
    } else if (event.key === 'm' || event.key === 'M') {
      void this.toggleAudio();
    } else if (event.key >= '1' && event.key <= '5') {
      this.jumpToAct(Number(event.key) - 1);
    }
  };

  init(): void {
    const renderer = xb.core.renderer;
    const scene = xb.core.scene;
    let maxAniso = 8;

    // Configure filmic tone mapping & crisp sRGB output
    if (renderer instanceof THREE.WebGLRenderer) {
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.18;
      maxAniso = renderer.capabilities.getMaxAnisotropy();

      // Custom orbital cosmic IBL so gold Kapton foil, anodized titanium,
      // ceramic plates, and cupola glass reflect authentic sun + earthshine!
      this.envRenderTarget = createCosmicEnvironmentMap(renderer);
      scene.environment = this.envRenderTarget.texture;
      if ('environmentIntensity' in scene) {
        (scene as THREE.Scene & {environmentIntensity: number}).environmentIntensity = 1.15;
      }
    }

    this.textures = createProceduralTexturePack(Math.min(maxAniso, 16));

    // =========================================================================
    // THREE-POINT ORBITAL SPACE LIGHTING RIG (Front-3/4 Sunlit Contrast!)
    // =========================================================================
    // 1. Primary Unfiltered Solar Key Light (front-right-above, positive Z!)
    this.sunLight = new THREE.DirectionalLight(0xfff4e2, 4.6);
    this.sunLight.position.copy(KEY_LIGHT_DIRECTION).multiplyScalar(120);
    this.add(this.sunLight);

    // 2. Planetary Earth/Ocean Albedo Bounce Fill (front-lower-right, sapphire cyan)
    this.planetFillLight = new THREE.DirectionalLight(0x4b94e6, 1.45);
    this.planetFillLight.position.set(38, -48, 52);
    this.add(this.planetFillLight);

    // 3. Gargantua Accretion-Disk Warm Rim Light (left-mid, golden amber)
    this.rimLight = new THREE.DirectionalLight(0xff9b48, 1.35);
    this.rimLight.position.set(-78, 22, 18);
    this.add(this.rimLight);

    // 4. Subtle Cosmic Hemisphere Scatter so shadowed hull details stay crisp
    this.hemiLight = new THREE.HemisphereLight(0x9ab8e8, 0x263856, 0.72);
    this.add(this.hemiLight);

    // Assemble the monumental 180° cosmic stage
    this.cosmicStage.name = 'CosmicStage';
    this.add(this.cosmicStage);

    this.deepSpace = new DeepSpaceEnvironment(this.textures);
    this.cosmicStage.add(this.deepSpace);

    this.celestialBodies = new CelestialBodies(this.textures);
    this.cosmicStage.add(this.celestialBodies);

    this.spaceStation = new MonumentalSpaceStation(this.textures);
    this.spaceStation.position.copy(STATION_ANCHOR);
    // Hero dramatic cinema tilt showcasing dual rings, hub docking bay, and spine truss
    this.spaceStation.rotation.set(0.32, -0.36, 0.14);
    this.cosmicStage.add(this.spaceStation);

    // Observation-deck spatial cinema console (XR Blocks UICard)
    this.cinemaConsole = new CinemaConsole({
      onTogglePlay: () => this.togglePlay(),
      onSeek: (timeSec) => this.seekTo(timeSec),
      onSelectAct: (actIndex) => this.jumpToAct(actIndex),
      onToggleAudio: () => void this.toggleAudio(),
      onToggleBackdrop: () => this.toggleBackdrop(),
      onToggleCollapse: () => this.toggleCollapse(),
    });
    this.add(this.cinemaConsole);
    this.cinemaConsole.syncState(this.state);

    // Configure initial camera clip planes so far planets & sky dome never clip
    if (xb.core.camera instanceof THREE.PerspectiveCamera) {
      xb.core.camera.far = 1400;
      xb.core.camera.updateProjectionMatrix();
    }

    window.addEventListener('keydown', this.handleKeyDown);
  }

  onSimulatorStarted(): void {
    this.applyBackdropMode();
  }

  onXRSessionStarted(): void {
    this.applyBackdropMode();
  }

  private applyBackdropMode(): void {
    if (this.deepSpace) {
      // In VR Space mode, our opaque deep-space Milky Way dome renders first in
      // the opaque pass (alpha = 1) to seamlessly mask the simulator/AR room.
      // In AR Mixed mode, hiding the dome reveals real-world passthrough behind
      // the floating space station and planets.
      this.deepSpace.visible = this.state.vrBackdropEnabled;
    }
  }

  private togglePlay(): void {
    this.state.playing = !this.state.playing;
    this.cinemaConsole?.syncState(this.state);
  }

  private seekTo(timeSec: number): void {
    const clamped = THREE.MathUtils.clamp(timeSec, 0, FILM_DURATION - 0.01);
    this.state.currentTime = clamped;
    const nextAct = getActIndexForTime(clamped);
    if (nextAct !== this.state.currentActIndex) {
      this.state.currentActIndex = nextAct;
      this.syncAudioToAct(nextAct);
    }
    this.cinemaConsole?.syncState(this.state);
  }

  private jumpToAct(actIndex: number): void {
    const idx = THREE.MathUtils.clamp(actIndex, 0, FILM_ACTS.length - 1);
    this.state.currentActIndex = idx;
    this.state.currentTime = FILM_ACTS[idx].startTime + 0.05;
    this.syncAudioToAct(idx);
    this.cinemaConsole?.syncState(this.state);
  }

  private async toggleAudio(): Promise<void> {
    const next = !this.state.audioEnabled;
    this.state.audioEnabled = await this.audioEngine.setEnabled(next);
    if (this.state.audioEnabled) {
      this.syncAudioToAct(this.state.currentActIndex);
    }
    this.cinemaConsole?.syncState(this.state);
  }

  private toggleBackdrop(): void {
    this.state.vrBackdropEnabled = !this.state.vrBackdropEnabled;
    this.applyBackdropMode();
    this.cinemaConsole?.syncState(this.state);
  }

  private toggleCollapse(): void {
    this.state.consoleCollapsed = !this.state.consoleCollapsed;
    this.cinemaConsole?.syncState(this.state);
  }

  private syncAudioToAct(actIndex: number): void {
    const act = FILM_ACTS[actIndex] ?? FILM_ACTS[0];
    this.audioEngine.setChord(act.chordHz, act.singularityGlow);
  }

  update(): void {
    const rawDelta = xb.getDeltaTime();
    const dt = Math.min(Math.max(rawDelta, 0.0001), 0.1);
    this.elapsedTotal += dt;

    // Advance 180° film timeline when playing
    if (this.state.playing) {
      this.state.currentTime = (this.state.currentTime + dt) % FILM_DURATION;
      const actIdx = getActIndexForTime(this.state.currentTime);
      if (actIdx !== this.state.currentActIndex) {
        this.state.currentActIndex = actIdx;
        this.syncAudioToAct(actIdx);
        this.cinemaConsole?.syncState(this.state);
      }
    }

    // Update timecode & scrubber at ~4Hz to keep UI crisp without excess layout churn
    if (Math.abs(this.elapsedTotal - this.lastUiSyncTime) >= 0.25) {
      this.lastUiSyncTime = this.elapsedTotal;
      this.cinemaConsole?.syncState(this.state);
    }

    // Smoothly interpolate choreography across the 5 cinematic acts
    const act = FILM_ACTS[this.state.currentActIndex];
    const nextAct = FILM_ACTS[(this.state.currentActIndex + 1) % FILM_ACTS.length];
    const actDuration = Math.max(1, act.endTime - act.startTime);
    const actProgress = THREE.MathUtils.clamp(
      (this.state.currentTime - act.startTime) / actDuration,
      0,
      1,
    );
    // Gentle blend toward next act only during the final 22% of each act
    const blend = THREE.MathUtils.smoothstep(actProgress, 0.78, 1.0);

    // Subtle continuous zero-G orbital float so the shot always feels alive
    const driftX = Math.sin(this.elapsedTotal * 0.14) * 0.48;
    const driftY = Math.cos(this.elapsedTotal * 0.11) * 0.34;
    const driftZ = Math.sin(this.elapsedTotal * 0.09) * 0.52;

    this._targetPos
      .copy(act.stageOffset)
      .lerp(nextAct.stageOffset, blend);
    this._targetPos.x += driftX;
    this._targetPos.y += driftY;
    this._targetPos.z += driftZ;

    const dampFactor = 1 - Math.exp(-1.15 * dt);
    this.cosmicStage.position.lerp(this._targetPos, dampFactor);

    this._targetEuler.set(
      THREE.MathUtils.lerp(act.stageRotation.x, nextAct.stageRotation.x, blend) +
        Math.sin(this.elapsedTotal * 0.08) * 0.012,
      THREE.MathUtils.lerp(act.stageRotation.y, nextAct.stageRotation.y, blend) +
        Math.cos(this.elapsedTotal * 0.07) * 0.015,
      THREE.MathUtils.lerp(act.stageRotation.z, nextAct.stageRotation.z, blend),
    );
    this._targetQuat.setFromEuler(this._targetEuler);
    this.cosmicStage.quaternion.slerp(this._targetQuat, dampFactor);

    // Smoothly morph lighting mood per Act
    this._targetSunColor.setHex(act.sunColor);
    this.sunLight.color.lerp(this._targetSunColor, dampFactor);
    this.sunLight.intensity = THREE.MathUtils.damp(
      this.sunLight.intensity,
      act.sunIntensity,
      1.4,
      dt,
    );

    this._targetFillColor.setHex(act.fillColor);
    this.planetFillLight.color.lerp(this._targetFillColor, dampFactor);
    this.planetFillLight.intensity = THREE.MathUtils.damp(
      this.planetFillLight.intensity,
      act.fillIntensity,
      1.4,
      dt,
    );

    this.currentSingularityGlow = THREE.MathUtils.damp(
      this.currentSingularityGlow,
      THREE.MathUtils.lerp(act.singularityGlow, nextAct.singularityGlow, blend),
      1.4,
      dt,
    );

    this.currentMonolithReveal = THREE.MathUtils.damp(
      this.currentMonolithReveal,
      THREE.MathUtils.lerp(act.monolithReveal, nextAct.monolithReveal, blend),
      1.2,
      dt,
    );

    // Update all sub-scenes (zero allocations)
    xb.core.camera.getWorldPosition(this._cameraPos);
    const animDelta = this.state.playing ? dt : dt * 0.15;

    this.deepSpace?.update(this.elapsedTotal, this._cameraPos);
    this.spaceStation?.update(this.elapsedTotal, animDelta);
    this.celestialBodies?.update(
      this.elapsedTotal,
      animDelta,
      this._cameraPos,
      this.currentSingularityGlow,
      this.currentMonolithReveal,
    );

    // Validate spatial UI layout once mounted frames settle
    this.frameCounter++;
    if (!this.uiValidated && this.frameCounter === 20 && this.cinemaConsole) {
      this.uiValidated = true;
      const report = xb.ui.validate(this.cinemaConsole);
      if (report && !report.ok) {
        console.warn('Spatial cinema console layout issues:', report.issues);
      }
    }
  }

  dispose(): void {
    window.removeEventListener('keydown', this.handleKeyDown);
    this.audioEngine.dispose();
    this.deepSpace?.dispose();
    this.spaceStation?.dispose();
    this.celestialBodies?.dispose();
    this.textures?.dispose();
    this.envRenderTarget?.dispose();
  }
}
