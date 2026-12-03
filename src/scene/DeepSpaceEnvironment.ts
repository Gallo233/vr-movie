import * as THREE from 'three';
import {SUN_DIRECTION} from '../constants.ts';
import type {ProceduralTexturePack} from './ProceduralTextures.ts';

/**
 * Builds the 180°/360° deep space cosmos:
 * - Procedural GLSL Milky Way galactic band + dusty cosmic nebula sky dome
 * - 8,500+ color-temperature-accurate stars with subtle optical shimmer
 * - Blazing distant Tau Ceti star with volumetric corona & anamorphic flare
 * - Sunlit foreground ice/dust motes for vivid stereoscopic 3D parallax
 */
export class DeepSpaceEnvironment extends THREE.Group {
  private nebulaMaterial: THREE.ShaderMaterial;
  private starMaterial: THREE.ShaderMaterial;
  private coronaMaterial: THREE.ShaderMaterial;
  private dustPoints: THREE.Points;
  private dustMaterial: THREE.PointsMaterial;
  private sunGroup: THREE.Group;
  private disposables: Array<{dispose: () => void}> = [];

  constructor(textures: ProceduralTexturePack) {
    super();
    this.name = 'DeepSpaceEnvironment';

    // 1. Procedural Deep Space & Milky Way Nebula Dome
    const domeGeo = new THREE.SphereGeometry(680, 64, 48);
    this.nebulaMaterial = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTime: {value: 0},
        uSunDir: {value: SUN_DIRECTION.clone()},
      },
      vertexShader: `
        varying vec3 vWorldDir;
        void main() {
          vWorldDir = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        uniform float uTime;
        uniform vec3 uSunDir;
        varying vec3 vWorldDir;

        float hash(vec3 p) {
          p = fract(p * 0.3183099 + vec3(0.1, 0.2, 0.3));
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
            p = p * 2.04 + vec3(13.1, 7.7, 19.3);
            a *= 0.5;
          }
          return v;
        }

        void main() {
          vec3 dir = normalize(vWorldDir);

          // Tilt coordinate frame for diagonal sweeping Milky Way plane
          vec3 galNormal = normalize(vec3(0.32, 0.86, 0.38));
          float planeDist = abs(dot(dir, galNormal));
          float milkyBand = exp(-planeDist * 4.8);
          float coreGlow = exp(-planeDist * 11.0) * smoothstep(-0.3, 0.9, dot(dir, normalize(vec3(-0.25, 0.15, -0.95))));

          // Domain-warped cosmic dust clouds
          vec3 q = dir * 3.4;
          float n1 = fbm(q);
          float n2 = fbm(q * 2.1 + vec3(n1 * 1.4, -n1 * 0.9, uTime * 0.002));
          float dustRift = smoothstep(0.38, 0.74, fbm(dir * 6.5 + vec3(2.4)));

          // Deep photographic space base
          vec3 col = vec3(0.005, 0.007, 0.013);

          // Cool blue-slate galactic outer arms
          vec3 outerNebula = vec3(0.045, 0.075, 0.145) * milkyBand * n2 * 1.25;
          // Warm amber-gold galactic bulge & dust lanes
          vec3 warmCore = vec3(0.24, 0.15, 0.09) * coreGlow * (0.45 + 0.85 * n1);
          // Subtle deep teal-indigo emission wisps
          vec3 wisp = vec3(0.03, 0.085, 0.12) * pow(n2, 2.8) * milkyBand * 0.9;

          col += (outerNebula + warmCore + wisp) * (1.0 - 0.68 * dustRift * milkyBand);

          // Subtle solar atmospheric zodiacal scatter around distant star
          float sunDot = max(dot(dir, normalize(uSunDir)), 0.0);
          col += vec3(0.35, 0.24, 0.14) * pow(sunDot, 16.0) * 0.25;
          col += vec3(0.95, 0.82, 0.65) * pow(sunDot, 220.0) * 0.85;

          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });
    const domeMesh = new THREE.Mesh(domeGeo, this.nebulaMaterial);
    domeMesh.frustumCulled = false;
    domeMesh.renderOrder = -1000;
    domeMesh.xb = {pointerEvents: 'none'};
    this.add(domeMesh);
    this.disposables.push(domeGeo, this.nebulaMaterial);

    // 2. High-Density Physically-Tinted Starfield (8,500 stars)
    const starCount = 8500;
    const starPositions = new Float32Array(starCount * 3);
    const starColors = new Float32Array(starCount * 3);
    const starSizes = new Float32Array(starCount);
    const starPhases = new Float32Array(starCount);

    const palette = [
      new THREE.Color(0x9dbbff), // O/B hot blue-white
      new THREE.Color(0xcad8ff), // B/A blue-white
      new THREE.Color(0xf8f9ff), // A/F pure white
      new THREE.Color(0xfff1d6), // G solar warm white
      new THREE.Color(0xffcfa0), // K pale amber
      new THREE.Color(0xffae78), // M soft orange
    ];

    const galAxis = new THREE.Vector3(0.32, 0.86, 0.38).normalize();
    const tmp = new THREE.Vector3();

    for (let i = 0; i < starCount; i++) {
      // Bias ~42% of stars toward the Milky Way galactic plane for realism
      const inBand = i < starCount * 0.42;
      const u = Math.random();
      const v = Math.random();
      const theta = u * Math.PI * 2;
      let phi = Math.acos(2 * v - 1);

      tmp.set(
        Math.sin(phi) * Math.cos(theta),
        Math.cos(phi),
        Math.sin(phi) * Math.sin(theta),
      );

      if (inBand) {
        const proj = tmp.dot(galAxis);
        tmp.addScaledVector(galAxis, -proj * (0.65 + Math.random() * 0.28));
        tmp.normalize();
      }

      const radius = 440 + Math.random() * 190;
      starPositions[i * 3] = tmp.x * radius;
      starPositions[i * 3 + 1] = tmp.y * radius;
      starPositions[i * 3 + 2] = tmp.z * radius;

      const cIdx = Math.min(
        palette.length - 1,
        Math.floor(Math.pow(Math.random(), 0.85) * palette.length),
      );
      const col = palette[cIdx];
      const brightness = 0.45 + Math.pow(Math.random(), 2.4) * 0.55;
      starColors[i * 3] = col.r * brightness;
      starColors[i * 3 + 1] = col.g * brightness;
      starColors[i * 3 + 2] = col.b * brightness;

      // Power-law star magnitude distribution
      const mag = Math.random();
      starSizes[i] = mag > 0.985 ? 5.2 + Math.random() * 3.4 : mag > 0.9 ? 2.8 + Math.random() * 1.8 : 1.1 + Math.random() * 1.4;
      starPhases[i] = Math.random() * Math.PI * 2;
    }

    const starGeo = new THREE.BufferGeometry();
    starGeo.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
    starGeo.setAttribute('aColor', new THREE.BufferAttribute(starColors, 3));
    starGeo.setAttribute('aSize', new THREE.BufferAttribute(starSizes, 1));
    starGeo.setAttribute('aPhase', new THREE.BufferAttribute(starPhases, 1));

    this.starMaterial = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: {value: 0},
      },
      vertexShader: `
        attribute vec3 aColor;
        attribute float aSize;
        attribute float aPhase;
        uniform float uTime;
        varying vec3 vColor;
        varying float vTwinkle;

        void main() {
          vColor = aColor;
          vTwinkle = 0.84 + 0.16 * sin(uTime * 1.6 + aPhase * 6.2831);
          vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
          gl_PointSize = aSize * (340.0 / max(-mvPosition.z, 1.0));
          gl_PointSize = clamp(gl_PointSize, 1.0, 14.0);
          gl_Position = projectionMatrix * mvPosition;
        }
      `,
      fragmentShader: `
        varying vec3 vColor;
        varying float vTwinkle;
        void main() {
          vec2 d = gl_PointCoord - vec2(0.5);
          float r = length(d) * 2.0;
          if (r > 1.0) discard;
          float core = exp(-r * r * 7.0);
          float halo = pow(1.0 - r, 2.5) * 0.45;
          float alpha = (core + halo) * vTwinkle;
          gl_FragColor = vec4(vColor * (1.2 + core * 0.9), alpha);
        }
      `,
    });

    const stars = new THREE.Points(starGeo, this.starMaterial);
    stars.frustumCulled = false;
    stars.xb = {pointerEvents: 'none'};
    this.add(stars);
    this.disposables.push(starGeo, this.starMaterial);

    // 3. Blazing Distant Star (Tau Ceti / Sun) with Volumetric Corona & Lens Flare
    this.sunGroup = new THREE.Group();
    this.sunGroup.position.copy(SUN_DIRECTION).multiplyScalar(320);
    this.sunGroup.xb = {pointerEvents: 'none'};

    const sunCoreGeo = new THREE.SphereGeometry(9.5, 32, 32);
    const sunCoreMat = new THREE.MeshBasicMaterial({
      color: 0xfff8ea,
    });
    const sunCore = new THREE.Mesh(sunCoreGeo, sunCoreMat);
    this.sunGroup.add(sunCore);
    this.disposables.push(sunCoreGeo, sunCoreMat);

    // Animated solar corona billboard
    const coronaGeo = new THREE.PlaneGeometry(82, 82);
    this.coronaMaterial = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: {value: 0},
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
        varying vec2 vUv;

        void main() {
          vec2 p = vUv * 2.0 - 1.0;
          float r = length(p);
          if (r > 1.0) discard;
          float angle = atan(p.y, p.x);

          float rays = 0.85 + 0.15 * sin(angle * 10.0 + uTime * 0.25)
                            + 0.10 * cos(angle * 17.0 - uTime * 0.18);
          float core = exp(-r * 6.5) * 1.4;
          float halo = exp(-r * 2.6) * 0.55 * rays;
          float outer = pow(max(0.0, 1.0 - r), 3.0) * 0.22;

          vec3 col = mix(vec3(1.0, 0.62, 0.28), vec3(1.0, 0.96, 0.88), clamp(core, 0.0, 1.0));
          float alpha = clamp(core + halo + outer, 0.0, 1.0);
          gl_FragColor = vec4(col * (core + halo + outer), alpha);
        }
      `,
    });
    const coronaMesh = new THREE.Mesh(coronaGeo, this.coronaMaterial);
    this.sunGroup.add(coronaMesh);
    this.disposables.push(coronaGeo, this.coronaMaterial);

    // Subtle cinema anamorphic streak flare
    const flareMat = new THREE.SpriteMaterial({
      map: textures.anamorphicFlare,
      color: 0xffe4c2,
      transparent: true,
      opacity: 0.58,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const flareSprite = new THREE.Sprite(flareMat);
    flareSprite.scale.set(175, 22, 1);
    this.sunGroup.add(flareSprite);
    this.disposables.push(flareMat);

    this.add(this.sunGroup);

    // 4. Foreground Sunlit Micro-Dust & Ice Crystals (Enhances 6DoF Stereo Depth)
    const dustCount = 460;
    const dustPos = new Float32Array(dustCount * 3);
    for (let i = 0; i < dustCount; i++) {
      dustPos[i * 3] = (Math.random() - 0.5) * 44;
      dustPos[i * 3 + 1] = -6 + Math.random() * 20;
      dustPos[i * 3 + 2] = -2.2 - Math.random() * 42;
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
    this.dustMaterial = new THREE.PointsMaterial({
      map: textures.glowSprite,
      color: 0xffe8c8,
      size: 0.14,
      transparent: true,
      opacity: 0.34,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      sizeAttenuation: true,
    });
    this.dustPoints = new THREE.Points(dustGeo, this.dustMaterial);
    this.dustPoints.frustumCulled = false;
    this.dustPoints.xb = {pointerEvents: 'none'};
    this.add(this.dustPoints);
    this.disposables.push(dustGeo, this.dustMaterial);
  }

  update(elapsedSec: number, cameraWorldPos: THREE.Vector3): void {
    this.nebulaMaterial.uniforms.uTime.value = elapsedSec;
    this.starMaterial.uniforms.uTime.value = elapsedSec;
    this.coronaMaterial.uniforms.uTime.value = elapsedSec;
    this.sunGroup.lookAt(cameraWorldPos);

    // Gentle orbital drift of micro-ice particles
    this.dustPoints.rotation.y = Math.sin(elapsedSec * 0.04) * 0.08;
    this.dustPoints.position.y = Math.sin(elapsedSec * 0.15) * 0.25;
  }

  dispose(): void {
    for (const item of this.disposables) {
      item.dispose();
    }
    this.disposables.length = 0;
  }
}
