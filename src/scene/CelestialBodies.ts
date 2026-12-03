import * as THREE from 'three';
import {KEY_LIGHT_DIRECTION} from '../constants.ts';
import type {ProceduralTexturePack} from './ProceduralTextures.ts';

/**
 * Far-field and mid-field monumental cosmic vistas spanning the 180° forward panorama:
 * 1. Chronos — Giant Ringed Gas Planet with turbulent fBM bands, ring-shadow shader & icy ring boulders
 * 2. Gargantua — Supermassive Black Hole with relativistic Doppler accretion disk & Einstein lensed halo
 * 3. Tau Ceti IV — Sapphire Oceanic Exoplanet with clouds, twilight terminator & orbiting cratered moon
 * 4. Eridani Prime — Distant Volcanic Super-Earth with night-side magma fissures
 * 5. The 1:4:9 Obsidian Monolith — Emerges silently during Act V with harmonic starlight resonance
 */
export class CelestialBodies extends THREE.Group {
  private gasGiantMat: THREE.ShaderMaterial;
  private gasGiantMesh: THREE.Mesh;
  private ringMat: THREE.ShaderMaterial;
  private ringBoulders: THREE.InstancedMesh;

  private blackHoleGroup: THREE.Group;
  private accretionMat: THREE.ShaderMaterial;
  private lensedHaloMat: THREE.ShaderMaterial;
  private lensedHaloMesh: THREE.Mesh;

  private oceanPlanetMat: THREE.ShaderMaterial;
  private oceanPlanetMesh: THREE.Mesh;
  private moonPivot: THREE.Group;
  private moonMat: THREE.ShaderMaterial;

  private volcanicMat: THREE.ShaderMaterial;
  private volcanicMesh: THREE.Mesh;

  private monolithGroup: THREE.Group;
  private monolithHaloMat: THREE.ShaderMaterial;
  private monolithBaseY = 1.85;

  private disposables: Array<{dispose: () => void}> = [];

  constructor(textures: ProceduralTexturePack) {
    super();
    this.name = 'CelestialBodies';
    this.xb = {pointerEvents: 'none'};

    // =========================================================================
    // 1. CHRONOS — COLOSSAL RINGED GAS GIANT (Forward-Right Horizon)
    // =========================================================================
    const chronosGroup = new THREE.Group();
    chronosGroup.position.set(58, -14, -124);
    this.add(chronosGroup);

    const gasRadius = 46;
    const gasGeo = new THREE.SphereGeometry(gasRadius, 80, 64);
    this.gasGiantMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: {value: 0},
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;
        void main() {
          vLocalPos = normalize(position);
          vNormalWorld = normalize(mat3(modelMatrix) * normal);
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uSunDir;
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;

        float hash(vec3 p) {
          p = fract(p * 0.3183099 + 0.1);
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }

        float noise(vec3 x) {
          vec3 i = floor(x);
          vec3 f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i + vec3(0,0,0)), hash(i + vec3(1,0,0)), f.x),
                mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x),
                mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }

        float fbm(vec3 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 5; i++) {
            v += a * noise(p);
            p = p * 2.05 + vec3(3.7, 1.9, 5.3);
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 n = normalize(vNormalWorld);
          vec3 viewDir = normalize(cameraPosition - vWorldPos);
          vec3 sunDir = normalize(uSunDir);

          // Swirling zonal jet bands
          vec3 p = vLocalPos;
          float turb = fbm(p * 5.2 + vec3(uTime * 0.012, 0.0, -uTime * 0.008));
          float fineTurb = fbm(p * 12.0 + vec3(turb * 1.8));
          float lat = p.y * 6.5 + turb * 1.45 + fineTurb * 0.35;

          float bandA = 0.5 + 0.5 * sin(lat * 3.8);
          float bandB = 0.5 + 0.5 * cos(lat * 7.2 + 0.8);

          vec3 cream = vec3(0.89, 0.80, 0.66);
          vec3 ochre = vec3(0.72, 0.50, 0.33);
          vec3 umber = vec3(0.42, 0.28, 0.20);
          vec3 polarSlate = vec3(0.32, 0.40, 0.50);

          vec3 albedo = mix(ochre, cream, smoothstep(0.18, 0.82, bandA));
          albedo = mix(albedo, umber, smoothstep(0.55, 0.96, bandB) * 0.55);

          // Great Anticyclonic Storm Vortex
          vec3 stormCenter = normalize(vec3(-0.35, -0.22, 0.91));
          float stormDist = distance(p, stormCenter);
          float stormMask = smoothstep(0.24, 0.04, stormDist);
          float swirl = fbm(p * 18.0 + vec3(stormDist * 9.0, -uTime * 0.03, 0.0));
          albedo = mix(albedo, vec3(0.84, 0.42, 0.24) * (0.8 + 0.35 * swirl), stormMask * 0.85);

          // Polar atmospheric tint
          float polar = smoothstep(0.66, 0.98, abs(p.y));
          albedo = mix(albedo, polarSlate, polar * 0.65);

          // Physically inspired terminator + warm atmospheric scatter
          float ndl = dot(n, sunDir);
          float diffuse = smoothstep(-0.14, 0.88, ndl);
          float terminatorBand = exp(-pow((ndl + 0.02) * 5.5, 2.0));

          // Rayleigh atmospheric Fresnel rim on sunlit side
          float fresnel = pow(1.0 - max(dot(n, viewDir), 0.0), 3.6);
          vec3 scatterRim = vec3(0.95, 0.72, 0.46) * fresnel * smoothstep(-0.25, 0.45, ndl) * 0.85;
          vec3 coolRim = vec3(0.25, 0.46, 0.78) * fresnel * 0.22;

          // Subtle shadow band cast by planetary ring across equatorial region
          float ringShadow = 1.0 - 0.38 * exp(-pow((p.y + 0.12) * 9.5, 2.0)) * smoothstep(0.0, 0.5, ndl);

          vec3 col = albedo * (diffuse * 1.15 * ringShadow + 0.022);
          col += vec3(0.85, 0.40, 0.16) * terminatorBand * 0.14;
          col += scatterRim + coolRim;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.gasGiantMesh = new THREE.Mesh(gasGeo, this.gasGiantMat);
    chronosGroup.add(this.gasGiantMesh);

    // Outer Rayleigh Atmospheric Scattering Shell
    const atmoGeo = new THREE.SphereGeometry(gasRadius * 1.055, 64, 48);
    const atmoMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.BackSide,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vNormalWorld;
        varying vec3 vWorldPos;
        void main() {
          vNormalWorld = normalize(mat3(modelMatrix) * normal);
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uSunDir;
        varying vec3 vNormalWorld;
        varying vec3 vWorldPos;
        void main() {
          vec3 n = normalize(vNormalWorld);
          vec3 viewDir = normalize(cameraPosition - vWorldPos);
          float rim = pow(clamp(0.65 + dot(n, viewDir), 0.0, 1.0), 4.2);
          float sunSide = smoothstep(-0.35, 0.55, dot(-n, normalize(uSunDir)));
          vec3 col = mix(vec3(0.24, 0.45, 0.82), vec3(1.0, 0.76, 0.48), sunSide);
          gl_FragColor = vec4(col * rim * (0.28 + 0.72 * sunSide), rim * 0.75);
        }
      `,
    });
    chronosGroup.add(new THREE.Mesh(atmoGeo, atmoMat));

    // Multi-band Icy Planetary Ring System with Planet Shadow Projection
    const ringInner = gasRadius * 1.28;
    const ringOuter = gasRadius * 2.48;
    const ringGeo = new THREE.RingGeometry(ringInner, ringOuter, 128, 4);
    // Remap radial UVs from 0 (inner) to 1 (outer)
    const posAttr = ringGeo.attributes.position;
    const uvAttr = ringGeo.attributes.uv;
    for (let i = 0; i < posAttr.count; i++) {
      const rx = posAttr.getX(i);
      const ry = posAttr.getY(i);
      const r = Math.sqrt(rx * rx + ry * ry);
      const u = (r - ringInner) / (ringOuter - ringInner);
      uvAttr.setXY(i, u, 0.5);
    }
    uvAttr.needsUpdate = true;

    this.ringMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      uniforms: {
        uRingTex: {value: textures.ringTexture},
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
        uPlanetCenter: {value: chronosGroup.position.clone()},
        uPlanetRadius: {value: gasRadius * 0.98},
      },
      vertexShader: `
        varying vec2 vUv;
        varying vec3 vWorldPos;
        void main() {
          vUv = uv;
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform sampler2D uRingTex;
        uniform vec3 uSunDir;
        uniform vec3 uPlanetCenter;
        uniform float uPlanetRadius;
        varying vec2 vUv;
        varying vec3 vWorldPos;

        void main() {
          vec4 ring = texture2D(uRingTex, vec2(vUv.x, 0.5));
          if (ring.a < 0.01) discard;

          // Cast crisp soft-edged planet shadow onto the night side of the ring
          vec3 rel = vWorldPos - uPlanetCenter;
          vec3 sunDir = normalize(uSunDir);
          float proj = dot(rel, sunDir);
          float shadow = 1.0;
          if (proj < 0.0) {
            float perpDist = length(rel - sunDir * proj);
            shadow = smoothstep(uPlanetRadius * 0.96, uPlanetRadius * 1.06, perpDist);
          }

          // Subtle forward-scattering sheen
          vec3 col = ring.rgb * (0.14 + 0.95 * shadow);
          gl_FragColor = vec4(col, ring.a * 0.92);
        }
      `,
    });

    const ringTiltGroup = new THREE.Group();
    ringTiltGroup.rotation.set(-1.14, 0.24, 0.34);
    const ringMesh = new THREE.Mesh(ringGeo, this.ringMat);
    ringTiltGroup.add(ringMesh);

    // Instanced glittering icy ring boulders & shepherd fragments
    const boulderGeo = new THREE.DodecahedronGeometry(0.45, 0);
    const boulderMat = new THREE.MeshStandardMaterial({
      color: 0xe6dfd2,
      roughness: 0.65,
      metalness: 0.15,
    });
    const boulderCount = 260;
    this.ringBoulders = new THREE.InstancedMesh(boulderGeo, boulderMat, boulderCount);
    const dummy = new THREE.Object3D();
    for (let i = 0; i < boulderCount; i++) {
      const angle = Math.random() * Math.PI * 2;
      const dist = ringInner + Math.random() * (ringOuter - ringInner);
      const thickness = (Math.random() - 0.5) * 1.4;
      dummy.position.set(Math.cos(angle) * dist, Math.sin(angle) * dist, thickness);
      dummy.rotation.set(Math.random() * 6, Math.random() * 6, Math.random() * 6);
      const s = 0.5 + Math.random() * 1.9;
      dummy.scale.set(s, s * (0.7 + Math.random() * 0.5), s * 0.8);
      dummy.updateMatrix();
      this.ringBoulders.setMatrixAt(i, dummy.matrix);
    }
    this.ringBoulders.instanceMatrix.needsUpdate = true;
    this.ringBoulders.computeBoundingSphere();
    ringTiltGroup.add(this.ringBoulders);
    chronosGroup.add(ringTiltGroup);

    this.disposables.push(gasGeo, this.gasGiantMat, atmoGeo, atmoMat, ringGeo, this.ringMat, boulderGeo, boulderMat);

    // =========================================================================
    // 2. GARGANTUA — SUPERMASSIVE BLACK HOLE (Interstellar Tribute, Left Vista)
    // =========================================================================
    this.blackHoleGroup = new THREE.Group();
    this.blackHoleGroup.position.set(-64, 18, -138);
    this.add(this.blackHoleGroup);

    const bhRadius = 15.5;
    // Event horizon abyss + intense Einstein photon ring edge
    const horizonGeo = new THREE.SphereGeometry(bhRadius, 64, 48);
    const horizonMat = new THREE.ShaderMaterial({
      vertexShader: `
        varying vec3 vNormal;
        varying vec3 vViewPos;
        void main() {
          vNormal = normalize(normalMatrix * normal);
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vViewPos = -mv.xyz;
          gl_Position = projectionMatrix * mv;
        }
      `,
      fragmentShader: `
        varying vec3 vNormal;
        varying vec3 vViewPos;
        void main() {
          vec3 n = normalize(vNormal);
          vec3 v = normalize(vViewPos);
          float ndv = max(dot(n, v), 0.0);
          // Pitch black singularity core with blinding razor-thin photon sphere rim
          float photonRing = pow(1.0 - ndv, 9.0);
          float innerGlow = pow(1.0 - ndv, 3.8) * 0.25;
          vec3 col = vec3(1.0, 0.84, 0.55) * (photonRing * 3.2 + innerGlow);
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.blackHoleGroup.add(new THREE.Mesh(horizonGeo, horizonMat));

    // Relativistic Swirling Accretion Disk (Keplerian Plasma + Doppler Beaming)
    const diskGeo = new THREE.RingGeometry(bhRadius * 1.12, bhRadius * 4.4, 128, 12);
    const dPos = diskGeo.attributes.position;
    const dUv = diskGeo.attributes.uv;
    for (let i = 0; i < dPos.count; i++) {
      const x = dPos.getX(i);
      const y = dPos.getY(i);
      const r = (Math.sqrt(x * x + y * y) - bhRadius * 1.12) / (bhRadius * (4.4 - 1.12));
      const a = Math.atan2(y, x) / (Math.PI * 2) + 0.5;
      dUv.setXY(i, r, a);
    }
    dUv.needsUpdate = true;

    this.accretionMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: {value: 0},
        uGlow: {value: 0.85},
      },
      vertexShader: `
        varying vec2 vUv;
        varying vec3 vLocalPos;
        void main() {
          vUv = uv;
          vLocalPos = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uGlow;
        varying vec2 vUv;
        varying vec3 vLocalPos;

        float hash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
        }

        float noise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
            mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
            f.y
          );
        }

        float fbm(vec2 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 4; i++) {
            v += a * noise(p);
            p *= 2.05;
            a *= 0.5;
          }
          return v;
        }

        void main() {
          float r = vUv.x;
          float angle = atan(vLocalPos.y, vLocalPos.x);

          // Differential Keplerian orbital shear
          float spin = angle + (1.45 / (r + 0.28)) - uTime * (0.48 - r * 0.25);
          float streaks = fbm(vec2(r * 14.0, spin * 3.5));
          float fineStreaks = fbm(vec2(r * 32.0 - uTime * 0.2, spin * 7.0));

          float radialEnv = smoothstep(0.0, 0.08, r) * pow(max(0.0, 1.0 - r), 1.65);
          float innerBlaze = exp(-r * 7.5) * 1.4;

          // Relativistic Doppler beaming (left approaching side hotter & brighter)
          float doppler = 0.72 + 0.55 * clamp(-vLocalPos.x / 52.0, -1.0, 1.0);

          vec3 hotWhite = vec3(1.0, 0.96, 0.88);
          vec3 goldPlasma = vec3(1.0, 0.64, 0.24);
          vec3 emberOuter = vec3(0.68, 0.20, 0.06);

          vec3 col = mix(emberOuter, goldPlasma, smoothstep(0.85, 0.18, r));
          col = mix(col, hotWhite, clamp(innerBlaze + streaks * 0.45 * (1.0 - r), 0.0, 1.0));

          float intensity = (radialEnv * (0.48 + 0.75 * streaks + 0.35 * fineStreaks) + innerBlaze * 0.65) * doppler * uGlow;
          gl_FragColor = vec4(col * intensity * 1.45, clamp(intensity, 0.0, 1.0));
        }
      `,
    });

    const accretionMesh = new THREE.Mesh(diskGeo, this.accretionMat);
    accretionMesh.rotation.set(1.36, 0.16, -0.18);
    this.blackHoleGroup.add(accretionMesh);

    // Gravitationally-Lensed Upper & Lower Einstein Warped Disk Halo (Billboard)
    const haloGeo = new THREE.PlaneGeometry(bhRadius * 7.6, bhRadius * 7.6);
    this.lensedHaloMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: {value: 0},
        uGlow: {value: 0.85},
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uGlow;
        varying vec2 vUv;

        void main() {
          vec2 uvNorm = vUv * 2.0 - 1.0;
          float quadDist = length(uvNorm);
          // Strict circular fade well inside quad edges to prevent rectangular clipping
          float edgeFade = smoothstep(0.98, 0.56, quadDist);
          if (edgeFade <= 0.001) discard;

          vec2 p = uvNorm * 3.8;
          float r = length(p);
          float angle = atan(p.y, p.x);

          // Einstein gravitational lensing arch (brightest above & below event horizon)
          float archRadius = 1.08;
          float band = exp(-pow((r - archRadius) / 0.16, 2.0));
          float outerArch = exp(-pow((r - 1.38) / 0.32, 2.0)) * 0.38;

          // Suppress inside event horizon shadow
          float shadowMask = smoothstep(0.95, 1.05, r);
          // Emphasize top & bottom warped arches (Interstellar signature silhouette)
          float verticalWeight = 0.42 + 0.78 * abs(sin(angle));
          float shimmer = 0.86 + 0.14 * sin(angle * 8.0 - uTime * 1.4) * cos(r * 9.0 + uTime * 0.8);

          // Doppler left-to-right asymmetry
          float doppler = 0.78 + 0.36 * clamp(-p.x * 0.55, -1.0, 1.0);

          float energy = (band + outerArch) * shadowMask * verticalWeight * shimmer * doppler * edgeFade * uGlow;
          vec3 col = mix(vec3(1.0, 0.56, 0.18), vec3(1.0, 0.94, 0.82), clamp(band * 1.2, 0.0, 1.0));
          gl_FragColor = vec4(col * energy * 1.3, clamp(energy, 0.0, 1.0));
        }
      `,
    });
    this.lensedHaloMesh = new THREE.Mesh(haloGeo, this.lensedHaloMat);
    this.blackHoleGroup.add(this.lensedHaloMesh);

    this.disposables.push(horizonGeo, horizonMat, diskGeo, this.accretionMat, haloGeo, this.lensedHaloMat);

    // =========================================================================
    // 3. TAU CETI IV — SAPPHIRE OCEANIC EXOPLANET + CRATERED MOON
    // =========================================================================
    const oceanGroup = new THREE.Group();
    oceanGroup.position.set(-14, -22, -92);
    this.add(oceanGroup);

    const oceanRadius = 17.5;
    const oceanGeo = new THREE.SphereGeometry(oceanRadius, 72, 56);
    this.oceanPlanetMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: {value: 0},
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;
        void main() {
          vLocalPos = normalize(position);
          vNormalWorld = normalize(mat3(modelMatrix) * normal);
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uSunDir;
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;

        float hash(vec3 p) {
          p = fract(p * 0.3183099 + 0.1);
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }

        float noise(vec3 x) {
          vec3 i = floor(x);
          vec3 f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i + vec3(0,0,0)), hash(i + vec3(1,0,0)), f.x),
                mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x),
                mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }

        float fbm(vec3 p) {
          float v = 0.0;
          float a = 0.5;
          for (int i = 0; i < 5; i++) {
            v += a * noise(p);
            p = p * 2.04 + vec3(4.1, 2.3, 6.7);
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 n = normalize(vNormalWorld);
          vec3 viewDir = normalize(cameraPosition - vWorldPos);
          vec3 sunDir = normalize(uSunDir);

          // Continents vs deep sapphire ocean
          float elevation = fbm(vLocalPos * 3.4);
          float detail = fbm(vLocalPos * 9.5);
          float landMask = smoothstep(0.54, 0.60, elevation + detail * 0.12);

          vec3 deepOcean = vec3(0.025, 0.12, 0.28);
          vec3 shallowOcean = vec3(0.05, 0.28, 0.46);
          vec3 oceanCol = mix(deepOcean, shallowOcean, smoothstep(0.32, 0.56, elevation));

          vec3 landLow = vec3(0.18, 0.30, 0.22);
          vec3 landHigh = vec3(0.54, 0.48, 0.40);
          vec3 snow = vec3(0.92, 0.95, 0.98);
          vec3 landCol = mix(landLow, landHigh, smoothstep(0.58, 0.78, elevation));
          landCol = mix(landCol, snow, smoothstep(0.76, 0.92, abs(vLocalPos.y) + elevation * 0.22));

          vec3 surface = mix(oceanCol, landCol, landMask);

          // Animated swirling atmospheric cloud layer
          float clouds = fbm(vLocalPos * 4.8 + vec3(uTime * 0.014, 0.0, -uTime * 0.009));
          float cloudMask = smoothstep(0.46, 0.76, clouds);

          float ndl = dot(n, sunDir);
          float diffuse = smoothstep(-0.12, 0.85, ndl);

          // Ocean solar specular glint
          vec3 halfVec = normalize(sunDir + viewDir);
          float spec = pow(max(dot(n, halfVec), 0.0), 48.0) * (1.0 - landMask) * (1.0 - cloudMask) * smoothstep(0.0, 0.3, ndl);

          vec3 litSurface = surface * (diffuse * 1.15 + 0.02) + vec3(1.0, 0.94, 0.82) * spec * 0.95;
          vec3 cloudCol = vec3(0.94, 0.96, 1.0) * (diffuse * 1.2 + 0.03);
          vec3 col = mix(litSurface, cloudCol, cloudMask * 0.88);

          // Twilight crimson/amber terminator + electric sapphire Rayleigh limb
          float twilight = exp(-pow((ndl + 0.01) * 6.5, 2.0));
          float fresnel = pow(1.0 - max(dot(n, viewDir), 0.0), 3.4);
          col += vec3(0.95, 0.38, 0.16) * twilight * 0.18;
          col += vec3(0.28, 0.64, 1.0) * fresnel * (0.28 + 0.95 * smoothstep(-0.2, 0.5, ndl));

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.oceanPlanetMesh = new THREE.Mesh(oceanGeo, this.oceanPlanetMat);
    oceanGroup.add(this.oceanPlanetMesh);

    // Orbiting Cratered Rocky Moon
    this.moonPivot = new THREE.Group();
    oceanGroup.add(this.moonPivot);
    const moonGeo = new THREE.SphereGeometry(3.8, 48, 36);
    this.moonMat = new THREE.ShaderMaterial({
      uniforms: {
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        void main() {
          vLocalPos = normalize(position);
          vNormalWorld = normalize(mat3(modelMatrix) * normal);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform vec3 uSunDir;
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;

        float hash(vec3 p) {
          p = fract(p * 0.3183099 + 0.1);
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }

        float noise(vec3 x) {
          vec3 i = floor(x);
          vec3 f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i + vec3(0,0,0)), hash(i + vec3(1,0,0)), f.x),
                mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x),
                mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }

        void main() {
          vec3 n = normalize(vNormalWorld);
          float maria = noise(vLocalPos * 4.5);
          float craters = abs(noise(vLocalPos * 16.0) - 0.5) * 2.0;
          float fine = noise(vLocalPos * 34.0);

          vec3 regolith = mix(vec3(0.28, 0.29, 0.31), vec3(0.66, 0.65, 0.63), smoothstep(0.32, 0.72, maria));
          regolith *= 0.82 + 0.28 * craters * fine;

          float ndl = max(dot(n, normalize(uSunDir)), 0.0);
          // Crisp airless lunar terminator
          float lit = smoothstep(0.0, 0.08, ndl) * pow(ndl, 0.82);
          gl_FragColor = vec4(regolith * (lit * 1.15 + 0.015), 1.0);
        }
      `,
    });
    const moonMesh = new THREE.Mesh(moonGeo, this.moonMat);
    moonMesh.position.set(27.5, 9.2, 12.0);
    this.moonPivot.add(moonMesh);

    this.disposables.push(oceanGeo, this.oceanPlanetMat, moonGeo, this.moonMat);

    // =========================================================================
    // 4. ERIDANI PRIME — VOLCANIC SUPER-EARTH (Far-Left Depth Accent)
    // =========================================================================
    const volcanicGeo = new THREE.SphereGeometry(13.5, 48, 36);
    this.volcanicMat = new THREE.ShaderMaterial({
      uniforms: {
        uTime: {value: 0},
        uSunDir: {value: KEY_LIGHT_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;
        void main() {
          vLocalPos = normalize(position);
          vNormalWorld = normalize(mat3(modelMatrix) * normal);
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uSunDir;
        varying vec3 vNormalWorld;
        varying vec3 vLocalPos;
        varying vec3 vWorldPos;

        float hash(vec3 p) {
          p = fract(p * 0.3183099 + 0.1);
          p *= 17.0;
          return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
        }

        float noise(vec3 x) {
          vec3 i = floor(x);
          vec3 f = fract(x);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(mix(hash(i + vec3(0,0,0)), hash(i + vec3(1,0,0)), f.x),
                mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
            mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x),
                mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y),
            f.z
          );
        }

        void main() {
          vec3 n = normalize(vNormalWorld);
          vec3 viewDir = normalize(cameraPosition - vWorldPos);
          vec3 sunDir = normalize(uSunDir);

          float crust = noise(vLocalPos * 6.5);
          float fissure = abs(noise(vLocalPos * 14.0) - 0.5);
          float lava = smoothstep(0.075, 0.015, fissure) * (0.75 + 0.25 * sin(uTime * 1.4 + crust * 9.0));

          float ndl = dot(n, sunDir);
          float diffuse = smoothstep(-0.1, 0.85, ndl);
          float fresnel = pow(1.0 - max(dot(n, viewDir), 0.0), 3.4);

          vec3 basalt = mix(vec3(0.14, 0.11, 0.10), vec3(0.36, 0.22, 0.16), crust);
          vec3 col = basalt * (diffuse * 1.05 + 0.02);
          col += vec3(1.0, 0.34, 0.06) * lava * 1.65;
          col += vec3(0.88, 0.36, 0.14) * fresnel * 0.55;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    this.volcanicMesh = new THREE.Mesh(volcanicGeo, this.volcanicMat);
    this.volcanicMesh.position.set(-86, -24, -108);
    this.add(this.volcanicMesh);
    this.disposables.push(volcanicGeo, this.volcanicMat);

    // =========================================================================
    // 5. THE 1:4:9 OBSIDIAN MONOLITH (2001: A Space Odyssey Climax Tribute)
    // =========================================================================
    this.monolithGroup = new THREE.Group();
    this.monolithGroup.position.set(4.2, this.monolithBaseY, -10.8);
    this.monolithGroup.rotation.set(0.06, -0.42, 0.0);
    this.add(this.monolithGroup);

    // Exact 1 : 4 : 9 mathematical slab proportions
    const monolithGeo = new THREE.BoxGeometry(0.45, 4.05, 1.8);
    const monolithMat = new THREE.MeshPhysicalMaterial({
      color: 0x050608,
      metalness: 0.92,
      roughness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      reflectivity: 1.0,
    });
    const monolithMesh = new THREE.Mesh(monolithGeo, monolithMat);
    this.monolithGroup.add(monolithMesh);

    // Subtle cosmic resonance aura ring behind monolith
    const mHaloGeo = new THREE.PlaneGeometry(5.6, 8.2);
    this.monolithHaloMat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide,
      uniforms: {
        uTime: {value: 0},
        uReveal: {value: 0},
      },
      vertexShader: `
        varying vec2 vUv;
        void main() {
          vUv = uv;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform float uReveal;
        varying vec2 vUv;
        void main() {
          vec2 p = vUv * 2.0 - 1.0;
          float d = length(p * vec2(1.4, 0.88));
          float ring = exp(-pow((d - 0.52) / 0.08, 2.0));
          float ripple = 0.5 + 0.5 * sin(d * 18.0 - uTime * 2.2);
          float alpha = (ring * 0.55 + exp(-d * 3.4) * 0.25 * ripple) * uReveal;
          vec3 col = mix(vec3(0.45, 0.65, 1.0), vec3(1.0, 0.88, 0.68), ripple);
          gl_FragColor = vec4(col * alpha, alpha);
        }
      `,
    });
    const mHalo = new THREE.Mesh(mHaloGeo, this.monolithHaloMat);
    mHalo.position.z = -0.35;
    this.monolithGroup.add(mHalo);

    this.disposables.push(monolithGeo, monolithMat, mHaloGeo, this.monolithHaloMat);
  }

  update(
    elapsedSec: number,
    deltaSec: number,
    cameraWorldPos: THREE.Vector3,
    singularityGlow: number,
    monolithReveal: number,
  ): void {
    // Gas giant slow axial rotation & ring sparkle drift
    this.gasGiantMesh.rotation.y += deltaSec * 0.012;
    this.gasGiantMat.uniforms.uTime.value = elapsedSec;
    this.ringBoulders.rotation.z += deltaSec * 0.006;

    // Gargantua black hole accretion swirl & billboard Einstein halo
    this.accretionMat.uniforms.uTime.value = elapsedSec;
    this.accretionMat.uniforms.uGlow.value = singularityGlow;
    this.lensedHaloMat.uniforms.uTime.value = elapsedSec;
    this.lensedHaloMat.uniforms.uGlow.value = singularityGlow;
    this.lensedHaloMesh.lookAt(cameraWorldPos);

    // Oceanic exoplanet & moon orbit
    this.oceanPlanetMesh.rotation.y += deltaSec * 0.018;
    this.oceanPlanetMat.uniforms.uTime.value = elapsedSec;
    this.moonPivot.rotation.y = elapsedSec * 0.026 + 0.5;

    // Volcanic world rotation & magma pulse
    this.volcanicMesh.rotation.y += deltaSec * 0.015;
    this.volcanicMat.uniforms.uTime.value = elapsedSec;

    // Monolith majestic emergence during Act V
    this.monolithGroup.visible = monolithReveal > 0.01;
    if (this.monolithGroup.visible) {
      const eased = THREE.MathUtils.smoothstep(monolithReveal, 0, 1);
      this.monolithGroup.position.y =
        this.monolithBaseY - (1 - eased) * 5.2 + Math.sin(elapsedSec * 0.7) * 0.08;
      this.monolithGroup.scale.setScalar(0.35 + 0.65 * eased);
      this.monolithGroup.rotation.y = -0.42 + Math.sin(elapsedSec * 0.25) * 0.14;
      this.monolithHaloMat.uniforms.uTime.value = elapsedSec;
      this.monolithHaloMat.uniforms.uReveal.value = eased;
    }
  }

  dispose(): void {
    for (const d of this.disposables) {
      d.dispose();
    }
    this.disposables.length = 0;
  }
}
