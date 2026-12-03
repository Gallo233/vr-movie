import * as THREE from 'three';
import type {ProceduralTexturePack} from './ProceduralTextures.ts';

interface StrobeBeacon {
  sprite: THREE.Sprite;
  phase: number;
  speed: number;
  baseScale: number;
}

/**
 * Museum-Grade Procedural Orbital Megastructure ("Station Aethelgard")
 * Modeled directly from hard-sci-fi & real aerospace references:
 * - 2001: A Space Odyssey (Space Station V dual counter-rotating centrifuge wheels & glowing window decks)
 * - Interstellar (Endurance beveled modular ring pods, docking bellows & utilitarian titanium framing)
 * - Project Hail Mary & NASA ISS (X-braced space truss spine, quilted gold Kapton MLI cryo-tanks,
 *   7-window armored ISS Cupola, yellow EVA handrails, ribbed ammonia radiators & alpha-gimbal solar wings)
 */
export class MonumentalSpaceStation extends THREE.Group {
  private primaryRing: THREE.Group;
  private secondaryRing: THREE.Group;
  private radarDrum: THREE.Group;
  private solarWings: THREE.Group[] = [];
  private shuttleGroup: THREE.Group;
  private shuttleThrusterGlow: THREE.MeshBasicMaterial;
  private beacons: StrobeBeacon[] = [];
  private dockingRingMat: THREE.MeshStandardMaterial;
  private disposables: Array<{dispose: () => void}> = [];

  private readonly _dummy = new THREE.Object3D();
  private readonly _shuttleCurve: THREE.CatmullRomCurve3;
  private readonly _shuttlePos = new THREE.Vector3();
  private readonly _shuttleLook = new THREE.Vector3();

  constructor(textures: ProceduralTexturePack) {
    super();
    this.name = 'MonumentalSpaceStation';
    this.xb = {pointerEvents: 'none'};

    // =========================================================================
    // HIGH-FIDELITY AEROSPACE PBR MATERIAL LIBRARY
    // =========================================================================
    const ceramicHullMat = new THREE.MeshPhysicalMaterial({
      color: 0xf2f4f8,
      map: textures.hullAlbedo,
      normalMap: textures.hullNormal,
      normalScale: new THREE.Vector2(1.15, 1.15),
      roughnessMap: textures.hullRoughness,
      metalnessMap: textures.hullMetalness,
      roughness: 0.78,
      metalness: 0.52,
      clearcoat: 0.22,
      clearcoatRoughness: 0.38,
    });

    const anodizedTitaniumMat = new THREE.MeshPhysicalMaterial({
      color: 0xbac4d4,
      map: textures.titaniumAlbedo,
      normalMap: textures.titaniumNormal,
      normalScale: new THREE.Vector2(1.0, 1.0),
      roughnessMap: textures.titaniumRoughness,
      roughness: 0.42,
      metalness: 0.94,
      anisotropy: 0.72,
      clearcoat: 0.2,
      clearcoatRoughness: 0.28,
    });

    const darkCarbonMat = new THREE.MeshStandardMaterial({
      color: 0x3b4454,
      normalMap: textures.titaniumNormal,
      normalScale: new THREE.Vector2(0.8, 0.8),
      roughness: 0.56,
      metalness: 0.68,
    });

    const kaptonGoldMat = new THREE.MeshPhysicalMaterial({
      color: 0xf4be48,
      map: textures.foilAlbedo,
      normalMap: textures.foilNormal,
      normalScale: new THREE.Vector2(1.75, 1.75),
      roughnessMap: textures.foilRoughness,
      roughness: 0.55,
      metalness: 1.0,
      clearcoat: 0.35,
      clearcoatRoughness: 0.22,
    });

    const solarCellMat = new THREE.MeshPhysicalMaterial({
      color: 0x2a5cb8,
      map: textures.solarAlbedo,
      normalMap: textures.solarNormal,
      normalScale: new THREE.Vector2(1.1, 1.1),
      roughness: 0.18,
      metalness: 0.82,
      clearcoat: 0.9,
      clearcoatRoughness: 0.1,
    });

    const radiatorWhiteMat = new THREE.MeshStandardMaterial({
      color: 0xf5f7fb,
      map: textures.radiatorAlbedo,
      normalMap: textures.radiatorNormal,
      normalScale: new THREE.Vector2(1.2, 1.2),
      roughness: 0.58,
      metalness: 0.14,
    });

    const evaYellowMat = new THREE.MeshPhysicalMaterial({
      color: 0xf4bd28,
      roughness: 0.34,
      metalness: 0.42,
      clearcoat: 0.45,
      clearcoatRoughness: 0.25,
    });

    const windowBandMat = new THREE.MeshStandardMaterial({
      color: 0x101724,
      emissive: 0xffe2b0,
      emissiveMap: textures.windowEmissive,
      emissiveIntensity: 3.1,
      roughness: 0.12,
      metalness: 0.88,
    });

    const warmInteriorMat = new THREE.MeshStandardMaterial({
      color: 0xfff0d4,
      emissive: 0xffc472,
      emissiveIntensity: 2.6,
      roughness: 0.25,
      metalness: 0.1,
    });

    const observatoryGlassMat = new THREE.MeshPhysicalMaterial({
      color: 0x10253f,
      emissive: 0x2a5680,
      emissiveIntensity: 0.45,
      roughness: 0.08,
      metalness: 0.25,
      clearcoat: 1.0,
      clearcoatRoughness: 0.06,
    });

    this.dockingRingMat = new THREE.MeshStandardMaterial({
      color: 0x62d2ff,
      emissive: 0x3ac2ff,
      emissiveIntensity: 3.2,
      roughness: 0.2,
      metalness: 0.2,
    });

    this.disposables.push(
      ceramicHullMat,
      anodizedTitaniumMat,
      darkCarbonMat,
      kaptonGoldMat,
      solarCellMat,
      radiatorWhiteMat,
      evaYellowMat,
      windowBandMat,
      warmInteriorMat,
      observatoryGlassMat,
      this.dockingRingMat,
    );

    // =========================================================================
    // 1. CENTRAL ARMORED CORE SPINE, DOCKING BAY & ISS CUPOLA OBSERVATORY
    // =========================================================================
    const coreGroup = new THREE.Group();
    this.add(coreGroup);

    // Precision stepped Lathe pressure core
    const hubProfile = [
      new THREE.Vector2(0.01, -9.8),
      new THREE.Vector2(1.2, -9.6),
      new THREE.Vector2(1.6, -8.5),
      new THREE.Vector2(1.95, -7.2),
      new THREE.Vector2(2.55, -5.8),
      new THREE.Vector2(2.8, -4.0),
      new THREE.Vector2(2.25, -2.6),
      new THREE.Vector2(2.75, -1.4),
      new THREE.Vector2(3.25, 0.0),
      new THREE.Vector2(2.75, 1.4),
      new THREE.Vector2(2.25, 2.6),
      new THREE.Vector2(2.8, 4.0),
      new THREE.Vector2(2.45, 5.8),
      new THREE.Vector2(1.92, 7.6),
      new THREE.Vector2(1.5, 9.0),
      new THREE.Vector2(1.05, 9.6),
      new THREE.Vector2(0.01, 9.8),
    ];
    const hubGeo = new THREE.LatheGeometry(hubProfile, 56);
    hubGeo.rotateX(Math.PI / 2);
    const hubMesh = new THREE.Mesh(hubGeo, ceramicHullMat);
    coreGroup.add(hubMesh);

    // Gold Kapton MLI thermal belly collars wrapped around core transition joints
    const thermalCollarGeo = new THREE.CylinderGeometry(2.34, 2.34, 1.35, 36);
    thermalCollarGeo.rotateX(Math.PI / 2);
    for (const zPos of [-2.6, 2.6, -7.9]) {
      const collar = new THREE.Mesh(thermalCollarGeo, kaptonGoldMat);
      collar.position.z = zPos;
      if (zPos === -7.9) collar.scale.set(0.76, 0.76, 0.9);
      coreGroup.add(collar);
    }

    // Forward Armored Docking Bay Collar + Radial Alignment Fins + Illuminated Bay
    const dockCollarGeo = new THREE.CylinderGeometry(2.08, 2.48, 1.5, 36, 1, true);
    dockCollarGeo.rotateX(Math.PI / 2);
    const dockCollar = new THREE.Mesh(dockCollarGeo, anodizedTitaniumMat);
    dockCollar.position.z = 9.45;
    coreGroup.add(dockCollar);

    const bayGlowGeo = new THREE.RingGeometry(0.85, 1.92, 36);
    const bayGlowMesh = new THREE.Mesh(bayGlowGeo, warmInteriorMat);
    bayGlowMesh.position.z = 9.35;
    coreGroup.add(bayGlowMesh);

    const dockingGuideGeo = new THREE.TorusGeometry(2.1, 0.065, 12, 48);
    const dockingGuide = new THREE.Mesh(dockingGuideGeo, this.dockingRingMat);
    dockingGuide.position.z = 10.18;
    coreGroup.add(dockingGuide);

    // 8 Machined Docking Capture Petals (NASA IDSS docking ring detail!)
    const petalGeo = new THREE.BoxGeometry(0.28, 0.72, 0.42);
    const petals = new THREE.InstancedMesh(petalGeo, anodizedTitaniumMat, 8);
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      this._dummy.position.set(Math.cos(a) * 1.98, Math.sin(a) * 1.98, 10.12);
      this._dummy.rotation.set(0, 0, a + Math.PI / 2);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      petals.setMatrixAt(i, this._dummy.matrix);
    }
    petals.instanceMatrix.needsUpdate = true;
    petals.computeBoundingSphere();
    coreGroup.add(petals);

    // Authentic 7-Window Armored ISS Cupola Observatory on Dorsal Forward Deck
    const cupolaGroup = this.buildISSCupola(
      anodizedTitaniumMat,
      darkCarbonMat,
      observatoryGlassMat,
      warmInteriorMat,
      evaYellowMat,
    );
    cupolaGroup.position.set(0, 2.38, 5.2);
    cupolaGroup.rotation.x = 0.25;
    coreGroup.add(cupolaGroup);

    // Instanced Titanium Stiffening Ribs & External Conduit Clamps along Core
    const ribGeo = new THREE.TorusGeometry(2.88, 0.095, 12, 42);
    const ribCount = 14;
    const coreRibs = new THREE.InstancedMesh(ribGeo, anodizedTitaniumMat, ribCount);
    for (let i = 0; i < ribCount; i++) {
      const z = -7.0 + (i / (ribCount - 1)) * 14.0;
      const scale = 0.76 + 0.28 * Math.cos((z / 7.8) * Math.PI * 0.5);
      this._dummy.position.set(0, 0, z);
      this._dummy.rotation.set(0, 0, 0);
      this._dummy.scale.set(scale, scale, 1);
      this._dummy.updateMatrix();
      coreRibs.setMatrixAt(i, this._dummy.matrix);
    }
    coreRibs.instanceMatrix.needsUpdate = true;
    coreRibs.computeBoundingSphere();
    coreGroup.add(coreRibs);

    // Quilted Gold Kapton MLI Cryogenic Propellant Sphere Cluster (Hail Mary signature)
    const cryoSphereGeo = new THREE.SphereGeometry(1.18, 32, 24);
    const cryoBandGeo = new THREE.TorusGeometry(1.19, 0.07, 10, 28);
    const cryoCount = 6;
    const cryoTanks = new THREE.InstancedMesh(cryoSphereGeo, kaptonGoldMat, cryoCount);
    const cryoBands = new THREE.InstancedMesh(cryoBandGeo, anodizedTitaniumMat, cryoCount);
    for (let i = 0; i < cryoCount; i++) {
      const angle = (i / cryoCount) * Math.PI * 2 + Math.PI / 6;
      const px = Math.cos(angle) * 2.65;
      const py = Math.sin(angle) * 2.65;
      this._dummy.position.set(px, py, -7.2);
      this._dummy.rotation.set(angle * 0.5, angle, 0);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      cryoTanks.setMatrixAt(i, this._dummy.matrix);

      this._dummy.rotation.set(Math.PI / 2, angle, 0);
      this._dummy.updateMatrix();
      cryoBands.setMatrixAt(i, this._dummy.matrix);
    }
    cryoTanks.instanceMatrix.needsUpdate = true;
    cryoBands.instanceMatrix.needsUpdate = true;
    cryoTanks.computeBoundingSphere();
    cryoBands.computeBoundingSphere();
    coreGroup.add(cryoTanks, cryoBands);

    // True X-Braced Diagonal Skeletal Truss Spine (Fore & Aft)
    this.buildTrussSpine(coreGroup, darkCarbonMat, anodizedTitaniumMat, kaptonGoldMat, evaYellowMat, -19.2, -9.6);
    this.buildTrussSpine(coreGroup, darkCarbonMat, anodizedTitaniumMat, kaptonGoldMat, evaYellowMat, 10.3, 15.8);

    // High-gain parabolic deep-space comms dishes with tripods
    const dishProfile = [
      new THREE.Vector2(0.01, 0.0),
      new THREE.Vector2(0.45, 0.06),
      new THREE.Vector2(1.05, 0.24),
      new THREE.Vector2(1.62, 0.55),
      new THREE.Vector2(1.85, 0.72),
    ];
    const dishGeo = new THREE.LatheGeometry(dishProfile, 36);
    const feedHornGeo = new THREE.CylinderGeometry(0.06, 0.14, 0.98, 12);
    for (const side of [-1, 1]) {
      const dishAssembly = new THREE.Group();
      const dish = new THREE.Mesh(dishGeo, ceramicHullMat);
      dish.rotation.x = Math.PI * 0.35;
      dishAssembly.add(dish);

      const feedHorn = new THREE.Mesh(feedHornGeo, kaptonGoldMat);
      feedHorn.position.set(0, 0.48, 0.26);
      feedHorn.rotation.x = Math.PI * 0.35;
      dishAssembly.add(feedHorn);

      dishAssembly.position.set(side * 2.55, 2.55, -12.6);
      dishAssembly.rotation.y = side * 0.36;
      coreGroup.add(dishAssembly);
    }

    // Rotating Telemetry Radar & Lidar Drum
    this.radarDrum = new THREE.Group();
    this.radarDrum.position.set(0, 0, -14.8);
    const drumRingGeo = new THREE.TorusGeometry(2.25, 0.085, 10, 42);
    this.radarDrum.add(new THREE.Mesh(drumRingGeo, anodizedTitaniumMat));
    const sensorBoxGeo = new THREE.BoxGeometry(0.52, 0.32, 0.74);
    const sensorCount = 8;
    const sensorInst = new THREE.InstancedMesh(sensorBoxGeo, kaptonGoldMat, sensorCount);
    for (let i = 0; i < sensorCount; i++) {
      const a = (i / sensorCount) * Math.PI * 2;
      this._dummy.position.set(Math.cos(a) * 2.25, Math.sin(a) * 2.25, 0);
      this._dummy.rotation.set(0, 0, a);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      sensorInst.setMatrixAt(i, this._dummy.matrix);
    }
    sensorInst.instanceMatrix.needsUpdate = true;
    sensorInst.computeBoundingSphere();
    this.radarDrum.add(sensorInst);
    coreGroup.add(this.radarDrum);

    this.disposables.push(
      hubGeo,
      thermalCollarGeo,
      dockCollarGeo,
      bayGlowGeo,
      dockingGuideGeo,
      petalGeo,
      ribGeo,
      cryoSphereGeo,
      cryoBandGeo,
      dishGeo,
      feedHornGeo,
      drumRingGeo,
      sensorBoxGeo,
    );

    // =========================================================================
    // 2. MONUMENTAL COUNTER-ROTATING CENTRIFUGE RINGS (Primary + Secondary)
    // =========================================================================
    this.primaryRing = this.buildCentrifugeRing({
      radius: 12.2,
      tubeRadius: 1.38,
      moduleCount: 16,
      spokeCount: 6,
      zPosition: 2.9,
      ceramicHullMat,
      anodizedTitaniumMat,
      darkCarbonMat,
      kaptonGoldMat,
      evaYellowMat,
      windowBandMat,
    });
    this.add(this.primaryRing);

    this.secondaryRing = this.buildCentrifugeRing({
      radius: 9.6,
      tubeRadius: 1.12,
      moduleCount: 12,
      spokeCount: 4,
      zPosition: -3.2,
      ceramicHullMat,
      anodizedTitaniumMat,
      darkCarbonMat,
      kaptonGoldMat,
      evaYellowMat,
      windowBandMat,
    });
    this.add(this.secondaryRing);

    // =========================================================================
    // 3. ARTICULATED ALPHA-GIMBAL SOLAR ARRAYS & RIBBED COOLING RADIATORS
    // =========================================================================
    const wingConfigs = [
      {x: 1, y: 0.4, z: -11.4, rotZ: 0.08, length: 14.2, isSolar: true},
      {x: -1, y: 0.4, z: -11.4, rotZ: -0.08, length: 14.2, isSolar: true},
      {x: 1, y: -0.5, z: -15.8, rotZ: -0.14, length: 11.4, isSolar: false},
      {x: -1, y: -0.5, z: -15.8, rotZ: 0.14, length: 11.4, isSolar: false},
    ];

    for (const cfg of wingConfigs) {
      const wing = this.buildWingArray(
        cfg.length,
        cfg.isSolar ? solarCellMat : radiatorWhiteMat,
        darkCarbonMat,
        anodizedTitaniumMat,
        kaptonGoldMat,
        cfg.isSolar,
      );
      wing.position.set(cfg.x * 1.45, cfg.y, cfg.z);
      if (cfg.x < 0) {
        wing.rotation.y = Math.PI;
      }
      wing.rotation.z = cfg.rotZ;
      coreGroup.add(wing);
      this.solarWings.push(wing);
    }

    // =========================================================================
    // 4. ANTI-COLLISION STROBE BEACONS
    // =========================================================================
    const beaconPositions: Array<{pos: [number, number, number]; color: number; phase: number; onRing?: boolean}> = [
      {pos: [0, 14.1, 0], color: 0xff3b30, phase: 0.0, onRing: true},
      {pos: [0, -14.1, 0], color: 0x34c759, phase: 1.5, onRing: true},
      {pos: [14.1, 0, 0], color: 0xffffff, phase: 0.7, onRing: true},
      {pos: [-14.1, 0, 0], color: 0xffffff, phase: 2.2, onRing: true},
      {pos: [0, 0, 16.0], color: 0x52c4ff, phase: 0.4},
      {pos: [0, 0, -19.4], color: 0xff453a, phase: 1.9},
      {pos: [15.8, 0.4, -11.4], color: 0xffaa33, phase: 1.1},
      {pos: [-15.8, 0.4, -11.4], color: 0xffaa33, phase: 2.8},
    ];

    for (const bp of beaconPositions) {
      const mat = new THREE.SpriteMaterial({
        map: textures.glowSprite,
        color: bp.color,
        transparent: true,
        opacity: 0.9,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const sprite = new THREE.Sprite(mat);
      sprite.position.set(bp.pos[0], bp.pos[1], bp.pos[2]);
      sprite.scale.setScalar(0.72);
      if (bp.onRing) {
        this.primaryRing.add(sprite);
      } else {
        coreGroup.add(sprite);
      }
      this.beacons.push({
        sprite,
        phase: bp.phase,
        speed: 2.4,
        baseScale: 0.72,
      });
      this.disposables.push(mat);
    }

    // =========================================================================
    // 5. AUTONOMOUS INTERSTELLAR RANGER-STYLE DOCKING SHUTTLE
    // =========================================================================
    this.shuttleThrusterGlow = new THREE.MeshBasicMaterial({
      color: 0x72e6ff,
      transparent: true,
      opacity: 0.92,
      blending: THREE.AdditiveBlending,
    });
    this.disposables.push(this.shuttleThrusterGlow);

    this.shuttleGroup = this.buildDockingShuttle(
      ceramicHullMat,
      anodizedTitaniumMat,
      darkCarbonMat,
      observatoryGlassMat,
      warmInteriorMat,
      this.shuttleThrusterGlow,
      textures,
    );
    this.add(this.shuttleGroup);

    this._shuttleCurve = new THREE.CatmullRomCurve3(
      [
        new THREE.Vector3(-13.8, -4.8, 15.5),
        new THREE.Vector3(-5.8, -2.0, 15.2),
        new THREE.Vector3(-1.3, -0.4, 12.6),
        new THREE.Vector3(0.0, 0.0, 11.4),
        new THREE.Vector3(2.8, 1.4, 13.5),
        new THREE.Vector3(10.2, 4.6, 14.2),
        new THREE.Vector3(15.2, 1.8, 5.5),
        new THREE.Vector3(9.2, -6.2, -4.5),
        new THREE.Vector3(-8.2, -7.2, 4.5),
      ],
      true,
      'catmullrom',
      0.5,
    );
  }

  /**
   * Builds a multi-part armored 7-window hexagonal ISS Cupola observatory
   * with machined titanium window mullions, tinted optical glass, glowing cabin
   * ring, and yellow EVA handholds.
   */
  private buildISSCupola(
    titaniumMat: THREE.Material,
    darkMat: THREE.Material,
    glassMat: THREE.Material,
    interiorMat: THREE.Material,
    yellowMat: THREE.Material,
  ): THREE.Group {
    const cupola = new THREE.Group();

    // Heavy armored circular base flange
    const baseGeo = new THREE.CylinderGeometry(1.12, 1.24, 0.32, 24);
    const base = new THREE.Mesh(baseGeo, titaniumMat);
    cupola.add(base);

    // Tapered hexagonal outer pressure shroud with recessed glass panes
    const glassConeGeo = new THREE.CylinderGeometry(0.56, 0.98, 0.56, 6);
    const glassCone = new THREE.Mesh(glassConeGeo, glassMat);
    glassCone.position.y = 0.42;
    cupola.add(glassCone);

    // Warm interior observation instrument halo visible through cupola
    const cabinHaloGeo = new THREE.TorusGeometry(0.68, 0.06, 8, 24);
    cabinHaloGeo.rotateX(Math.PI / 2);
    const cabinHalo = new THREE.Mesh(cabinHaloGeo, interiorMat);
    cabinHalo.position.y = 0.28;
    cupola.add(cabinHalo);

    // 6 heavy angled structural titanium mullions between trapezoidal windows
    const mullionGeo = new THREE.BoxGeometry(0.14, 0.68, 0.14);
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2;
      const m = new THREE.Mesh(mullionGeo, titaniumMat);
      m.position.set(Math.cos(a) * 0.8, 0.42, Math.sin(a) * 0.8);
      m.rotation.y = -a;
      m.rotation.z = 0.58;
      cupola.add(m);
    }

    // Zenith top armored viewport ring & EVA safety rail
    const topRingGeo = new THREE.TorusGeometry(0.58, 0.08, 10, 6);
    topRingGeo.rotateX(Math.PI / 2);
    const topRing = new THREE.Mesh(topRingGeo, darkMat);
    topRing.position.y = 0.7;
    cupola.add(topRing);

    const railGeo = new THREE.TorusGeometry(1.18, 0.032, 8, 24);
    railGeo.rotateX(Math.PI / 2);
    const rail = new THREE.Mesh(railGeo, yellowMat);
    rail.position.y = 0.18;
    cupola.add(rail);

    this.disposables.push(baseGeo, glassConeGeo, cabinHaloGeo, mullionGeo, topRingGeo, railGeo);
    return cupola;
  }

  /**
   * Builds a genuine X-braced diagonal skeletal space truss (ISS Integrated Truss / Hail Mary spine)
   * with longitudinal titanium chords, bay collars, diagonal cross-struts, gold cryo-conduit,
   * and cylindrical external pressure tanks.
   */
  private buildTrussSpine(
    parent: THREE.Group,
    darkMat: THREE.Material,
    titaniumMat: THREE.Material,
    goldMat: THREE.Material,
    yellowMat: THREE.Material,
    zStart: number,
    zEnd: number,
  ): void {
    const length = Math.abs(zEnd - zStart);
    const zMid = (zStart + zEnd) * 0.5;
    const radius = 0.92;

    // 4 heavy longitudinal titanium corner rails
    const railGeo = new THREE.CylinderGeometry(0.085, 0.085, length, 10);
    railGeo.rotateX(Math.PI / 2);
    const rails = new THREE.InstancedMesh(railGeo, titaniumMat, 4);
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
      this._dummy.position.set(Math.cos(a) * radius, Math.sin(a) * radius, zMid);
      this._dummy.rotation.set(0, 0, 0);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      rails.setMatrixAt(i, this._dummy.matrix);
    }
    rails.instanceMatrix.needsUpdate = true;
    rails.computeBoundingSphere();
    parent.add(rails);

    // Bay bulkhead collars + true diagonal X-bracing struts on all 4 truss faces
    const bayCount = Math.max(4, Math.floor(length / 1.25));
    const bayLen = length / bayCount;
    const faceOffset = radius * Math.SQRT1_2;
    const diagLen = Math.hypot(faceOffset * 2, bayLen);
    const diagTilt = Math.atan2(faceOffset * 2, bayLen);

    const collarGeo = new THREE.BoxGeometry(faceOffset * 2.08, faceOffset * 2.08, 0.09);
    const collars = new THREE.InstancedMesh(collarGeo, darkMat, bayCount + 1);
    for (let i = 0; i <= bayCount; i++) {
      const z = THREE.MathUtils.lerp(zStart, zEnd, i / bayCount);
      this._dummy.position.set(0, 0, z);
      this._dummy.rotation.set(0, 0, 0);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      collars.setMatrixAt(i, this._dummy.matrix);
    }
    collars.instanceMatrix.needsUpdate = true;
    collars.computeBoundingSphere();
    parent.add(collars);

    const strutGeo = new THREE.CylinderGeometry(0.036, 0.036, diagLen, 6);
    strutGeo.rotateX(Math.PI / 2);
    const struts = new THREE.InstancedMesh(strutGeo, titaniumMat, bayCount * 4);
    let sIdx = 0;
    for (let i = 0; i < bayCount; i++) {
      const z = Math.min(zStart, zEnd) + (i + 0.5) * bayLen;
      const sign = i % 2 === 0 ? 1 : -1;
      // Top & bottom face diagonals
      for (const sy of [-1, 1]) {
        this._dummy.position.set(0, sy * faceOffset, z);
        this._dummy.rotation.set(0, sign * sy * diagTilt, 0);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        struts.setMatrixAt(sIdx++, this._dummy.matrix);
      }
      // Left & right face diagonals
      for (const sx of [-1, 1]) {
        this._dummy.position.set(sx * faceOffset, 0, z);
        this._dummy.rotation.set(sign * sx * diagTilt, 0, 0);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        struts.setMatrixAt(sIdx++, this._dummy.matrix);
      }
    }
    struts.instanceMatrix.needsUpdate = true;
    struts.computeBoundingSphere();
    parent.add(struts);

    // Central pressurized propellant conduit wrapped in gold Kapton foil
    const conduitGeo = new THREE.CylinderGeometry(0.34, 0.34, length, 20);
    conduitGeo.rotateX(Math.PI / 2);
    const conduit = new THREE.Mesh(conduitGeo, goldMat);
    conduit.position.z = zMid;
    parent.add(conduit);

    // Yellow EVA safety rail running along dorsal spine truss
    const evaGeo = new THREE.CylinderGeometry(0.03, 0.03, length * 0.92, 8);
    evaGeo.rotateX(Math.PI / 2);
    const evaRail = new THREE.Mesh(evaGeo, yellowMat);
    evaRail.position.set(0, faceOffset + 0.16, zMid);
    parent.add(evaRail);

    this.disposables.push(railGeo, collarGeo, strutGeo, conduitGeo, evaGeo);
  }

  /**
   * Builds a hyper-detailed centrifuge habitation ring with:
   * - Machined beveled octagonal habitation pods (ExtrudeGeometry)
   * - Exterior-mounted glowing panoramic multi-deck cabin windows (clearly visible!)
   * - Titanium structural bulkheads & pressurized accordion transfer bellows
   * - Quilted Gold Kapton MLI outer equipment bays
   * - Vivid yellow NASA EVA handrails & concentric coolant/power pipe runs
   * - RCS quad-thruster pods & radial pressurized elevator spokes
   */
  private buildCentrifugeRing(opts: {
    radius: number;
    tubeRadius: number;
    moduleCount: number;
    spokeCount: number;
    zPosition: number;
    ceramicHullMat: THREE.Material;
    anodizedTitaniumMat: THREE.Material;
    darkCarbonMat: THREE.Material;
    kaptonGoldMat: THREE.Material;
    evaYellowMat: THREE.Material;
    windowBandMat: THREE.Material;
  }): THREE.Group {
    const ringGroup = new THREE.Group();
    ringGroup.position.z = opts.zPosition;

    // 1. Continuous Inner Structural Spine Torus & Concentric External Pipe Conduits
    const mainTorusGeo = new THREE.TorusGeometry(opts.radius, opts.tubeRadius * 0.72, 24, 96);
    ringGroup.add(new THREE.Mesh(mainTorusGeo, opts.darkCarbonMat));

    const pipeGeo = new THREE.TorusGeometry(opts.radius + opts.tubeRadius * 1.18, 0.085, 8, 96);
    const pipeFront = new THREE.Mesh(pipeGeo, opts.anodizedTitaniumMat);
    pipeFront.position.z = 0.62;
    const pipeBack = new THREE.Mesh(pipeGeo, opts.anodizedTitaniumMat);
    pipeBack.position.z = -0.62;
    ringGroup.add(pipeFront, pipeBack);

    const innerRailGeo = new THREE.TorusGeometry(opts.radius - opts.tubeRadius * 1.16, 0.042, 8, 96);
    const evaRingFront = new THREE.Mesh(innerRailGeo, opts.evaYellowMat);
    evaRingFront.position.z = opts.tubeRadius * 0.75;
    ringGroup.add(evaRingFront);

    // 2. Beveled Octagonal Modular Habitation Pods (Endurance / Space Station V silhouette)
    const arcLen = ((Math.PI * 2 * opts.radius) / opts.moduleCount) * 0.74;
    const podW = opts.tubeRadius * 2.05;
    const podD = opts.tubeRadius * 1.85;
    const ch = 0.28; // crisp aerospace chamfer
    const hw = podW * 0.5;
    const hh = arcLen * 0.5;

    const podShape = new THREE.Shape();
    podShape.moveTo(-hw + ch, -hh);
    podShape.lineTo(hw - ch, -hh);
    podShape.lineTo(hw, -hh + ch);
    podShape.lineTo(hw, hh - ch);
    podShape.lineTo(hw - ch, hh);
    podShape.lineTo(-hw + ch, hh);
    podShape.lineTo(-hw, hh - ch);
    podShape.lineTo(-hw, -hh + ch);
    podShape.closePath();

    const podGeo = new THREE.ExtrudeGeometry(podShape, {
      depth: podD,
      bevelEnabled: true,
      bevelThickness: 0.14,
      bevelSize: 0.12,
      bevelSegments: 2,
    });
    podGeo.translate(0, 0, -podD * 0.5);

    const pods = new THREE.InstancedMesh(podGeo, opts.ceramicHullMat, opts.moduleCount);

    // 3. PROUD Exterior Glowing Observation Window Galleries mounted on BOTH front & back faces of every pod!
    const winPanelGeo = new THREE.BoxGeometry(podW * 0.54, arcLen * 0.76, 0.14);
    const winFrameGeo = new THREE.BoxGeometry(podW * 0.62, arcLen * 0.82, 0.1);
    const windows = new THREE.InstancedMesh(winPanelGeo, opts.windowBandMat, opts.moduleCount * 2);
    const winFrames = new THREE.InstancedMesh(winFrameGeo, opts.darkCarbonMat, opts.moduleCount * 2);

    // 4. Machined Titanium Structural Collar Bulkheads + Gold Kapton MLI Equipment Bays + RCS Thrusters
    const bulkheadGeo = new THREE.TorusGeometry(opts.tubeRadius * 1.15, 0.15, 10, 24);
    const bulkheads = new THREE.InstancedMesh(bulkheadGeo, opts.anodizedTitaniumMat, opts.moduleCount * 2);

    const foilBayGeo = new THREE.BoxGeometry(0.46, arcLen * 0.52, podD * 0.62);
    const foilBays = new THREE.InstancedMesh(foilBayGeo, opts.kaptonGoldMat, opts.moduleCount);

    const rcsPodGeo = new THREE.BoxGeometry(0.42, 0.52, 0.42);
    const rcsPods = new THREE.InstancedMesh(rcsPodGeo, opts.anodizedTitaniumMat, opts.moduleCount * 2);

    const greebleGeo = new THREE.BoxGeometry(0.44, 0.76, 0.36);
    const greebles = new THREE.InstancedMesh(greebleGeo, opts.darkCarbonMat, opts.moduleCount * 4);

    let winIdx = 0;
    let rcsIdx = 0;
    for (let i = 0; i < opts.moduleCount; i++) {
      const angle = (i / opts.moduleCount) * Math.PI * 2;
      const cos = Math.cos(angle);
      const sin = Math.sin(angle);

      // Habitation pod
      this._dummy.position.set(cos * opts.radius, sin * opts.radius, 0);
      this._dummy.rotation.set(0, 0, angle);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      pods.setMatrixAt(i, this._dummy.matrix);

      // Proud exterior multi-deck observation windows on front (+Z) & aft (-Z) faces
      for (const zSign of [1, -1]) {
        const zFace = zSign * (podD * 0.5 + 0.14);
        this._dummy.position.set(cos * opts.radius, sin * opts.radius, zFace);
        this._dummy.rotation.set(0, 0, angle);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        windows.setMatrixAt(winIdx, this._dummy.matrix);

        this._dummy.position.set(cos * opts.radius, sin * opts.radius, zFace - zSign * 0.04);
        this._dummy.updateMatrix();
        winFrames.setMatrixAt(winIdx, this._dummy.matrix);
        winIdx++;
      }

      // Twin titanium docking collar rings flanking each pod
      for (let b = 0; b < 2; b++) {
        const bAngle = angle + (b === 0 ? -0.09 : 0.09);
        this._dummy.position.set(Math.cos(bAngle) * opts.radius, Math.sin(bAngle) * opts.radius, 0);
        this._dummy.rotation.set(Math.PI / 2, bAngle, 0);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        bulkheads.setMatrixAt(i * 2 + b, this._dummy.matrix);
      }

      // Gold Kapton MLI insulated equipment bay on outer circumference
      const outerR = opts.radius + opts.tubeRadius * 1.12;
      this._dummy.position.set(cos * outerR, sin * outerR, 0);
      this._dummy.rotation.set(0, 0, angle);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      foilBays.setMatrixAt(i, this._dummy.matrix);

      // Twin RCS attitude thruster pods flanking each module
      for (const zSign of [-1, 1]) {
        const rcsR = opts.radius + opts.tubeRadius * 1.18;
        this._dummy.position.set(cos * rcsR, sin * rcsR, zSign * (podD * 0.42));
        this._dummy.rotation.set(0, 0, angle);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        rcsPods.setMatrixAt(rcsIdx++, this._dummy.matrix);
      }

      // Micro-greeble avionics packs & airlock hatches
      for (let g = 0; g < 4; g++) {
        const gAngle = angle + (g - 1.5) * 0.055;
        const radialOffset =
          g % 2 === 0
            ? opts.radius + opts.tubeRadius * 1.24
            : opts.radius - opts.tubeRadius * 1.1;
        const zOff = (g < 2 ? 1 : -1) * opts.tubeRadius * 0.46;
        this._dummy.position.set(Math.cos(gAngle) * radialOffset, Math.sin(gAngle) * radialOffset, zOff);
        this._dummy.rotation.set(0, 0, gAngle);
        this._dummy.scale.set(
          0.75 + (g % 3) * 0.25,
          0.85 + ((i + g) % 2) * 0.35,
          0.8 + (g % 2) * 0.3,
        );
        this._dummy.updateMatrix();
        greebles.setMatrixAt(i * 4 + g, this._dummy.matrix);
      }
    }

    pods.instanceMatrix.needsUpdate = true;
    windows.instanceMatrix.needsUpdate = true;
    winFrames.instanceMatrix.needsUpdate = true;
    bulkheads.instanceMatrix.needsUpdate = true;
    foilBays.instanceMatrix.needsUpdate = true;
    rcsPods.instanceMatrix.needsUpdate = true;
    greebles.instanceMatrix.needsUpdate = true;
    pods.computeBoundingSphere();
    windows.computeBoundingSphere();
    winFrames.computeBoundingSphere();
    bulkheads.computeBoundingSphere();
    foilBays.computeBoundingSphere();
    rcsPods.computeBoundingSphere();
    greebles.computeBoundingSphere();

    ringGroup.add(pods, winFrames, windows, bulkheads, foilBays, rcsPods, greebles);

    // 5. Pressurized Radial Elevator Spokes + Titanium Reinforcement Flanges + Yellow EVA Rails
    const spokeLen = opts.radius - 2.3;
    const spokeGeo = new THREE.CylinderGeometry(0.48, 0.56, spokeLen, 20);
    const spokeTrussGeo = new THREE.BoxGeometry(0.26, spokeLen, 1.48);
    const spokeRailGeo = new THREE.CylinderGeometry(0.032, 0.032, spokeLen * 0.88, 6);

    const spokes = new THREE.InstancedMesh(spokeGeo, opts.ceramicHullMat, opts.spokeCount);
    const spokeTrusses = new THREE.InstancedMesh(spokeTrussGeo, opts.anodizedTitaniumMat, opts.spokeCount);
    const spokeRails = new THREE.InstancedMesh(spokeRailGeo, opts.evaYellowMat, opts.spokeCount);

    for (let s = 0; s < opts.spokeCount; s++) {
      const a = (s / opts.spokeCount) * Math.PI * 2;
      const midR = 2.3 + spokeLen * 0.5;
      this._dummy.position.set(Math.cos(a) * midR, Math.sin(a) * midR, 0);
      this._dummy.rotation.set(0, 0, a - Math.PI / 2);
      this._dummy.scale.setScalar(1);
      this._dummy.updateMatrix();
      spokes.setMatrixAt(s, this._dummy.matrix);
      spokeTrusses.setMatrixAt(s, this._dummy.matrix);

      this._dummy.position.set(Math.cos(a) * midR, Math.sin(a) * midR, 0.82);
      this._dummy.updateMatrix();
      spokeRails.setMatrixAt(s, this._dummy.matrix);
    }
    spokes.instanceMatrix.needsUpdate = true;
    spokeTrusses.instanceMatrix.needsUpdate = true;
    spokeRails.instanceMatrix.needsUpdate = true;
    spokes.computeBoundingSphere();
    spokeTrusses.computeBoundingSphere();
    spokeRails.computeBoundingSphere();
    ringGroup.add(spokes, spokeTrusses, spokeRails);

    this.disposables.push(
      mainTorusGeo,
      pipeGeo,
      innerRailGeo,
      podGeo,
      winPanelGeo,
      winFrameGeo,
      bulkheadGeo,
      foilBayGeo,
      rcsPodGeo,
      greebleGeo,
      spokeGeo,
      spokeTrussGeo,
      spokeRailGeo,
    );

    return ringGroup;
  }

  private buildWingArray(
    length: number,
    panelMat: THREE.Material,
    darkMat: THREE.Material,
    titaniumMat: THREE.Material,
    goldMat: THREE.Material,
    isSolar: boolean,
  ): THREE.Group {
    const wing = new THREE.Group();

    // Heavy Alpha-Rotary Gimbal Joint wrapped in Kapton gold foil
    const gimbalGeo = new THREE.CylinderGeometry(0.42, 0.42, 0.9, 16);
    gimbalGeo.rotateZ(Math.PI / 2);
    const gimbal = new THREE.Mesh(gimbalGeo, goldMat);
    gimbal.position.x = 0.45;
    wing.add(gimbal);

    // Central articulated deployment mast boom
    const boomGeo = new THREE.CylinderGeometry(0.11, 0.14, length, 10);
    boomGeo.rotateZ(Math.PI / 2);
    const boom = new THREE.Mesh(boomGeo, titaniumMat);
    boom.position.x = length * 0.5;
    wing.add(boom);

    const segments = isSolar ? 7 : 5;
    const segLen = (length - 1.4) / segments;
    const bladeWidth = isSolar ? 1.65 : 1.25;
    const panelGeo = new THREE.BoxGeometry(segLen * 0.93, 0.045, bladeWidth);
    const panels = new THREE.InstancedMesh(panelGeo, panelMat, segments * 2);

    const frameGeo = new THREE.BoxGeometry(segLen * 0.96, 0.08, 0.09);
    const frames = new THREE.InstancedMesh(frameGeo, darkMat, segments * 2);

    let idx = 0;
    for (let i = 0; i < segments; i++) {
      const px = 1.25 + (i + 0.5) * segLen;
      for (const side of [-1, 1]) {
        this._dummy.position.set(px, 0, side * (bladeWidth * 0.55 + 0.18));
        this._dummy.rotation.set(0, 0, 0);
        this._dummy.scale.setScalar(1);
        this._dummy.updateMatrix();
        panels.setMatrixAt(idx, this._dummy.matrix);

        this._dummy.position.set(px, 0, side * (bladeWidth * 1.1 + 0.18));
        this._dummy.updateMatrix();
        frames.setMatrixAt(idx, this._dummy.matrix);
        idx++;
      }
    }
    panels.instanceMatrix.needsUpdate = true;
    frames.instanceMatrix.needsUpdate = true;
    panels.computeBoundingSphere();
    frames.computeBoundingSphere();
    wing.add(panels, frames);

    this.disposables.push(gimbalGeo, boomGeo, panelGeo, frameGeo);
    return wing;
  }

  private buildDockingShuttle(
    hullMat: THREE.Material,
    titaniumMat: THREE.Material,
    darkMat: THREE.Material,
    glassMat: THREE.Material,
    warmMat: THREE.Material,
    thrusterMat: THREE.MeshBasicMaterial,
    textures: ProceduralTexturePack,
  ): THREE.Group {
    const shuttle = new THREE.Group();

    const bodyShape = new THREE.Shape();
    bodyShape.moveTo(0, 1.45);
    bodyShape.lineTo(0.92, -0.85);
    bodyShape.lineTo(0.48, -1.2);
    bodyShape.lineTo(-0.48, -1.2);
    bodyShape.lineTo(-0.92, -0.85);
    bodyShape.closePath();

    const bodyGeo = new THREE.ExtrudeGeometry(bodyShape, {
      depth: 0.36,
      bevelEnabled: true,
      bevelThickness: 0.1,
      bevelSize: 0.09,
      bevelSegments: 3,
    });
    bodyGeo.rotateX(Math.PI / 2);
    bodyGeo.translate(0, 0.18, 0);
    shuttle.add(new THREE.Mesh(bodyGeo, hullMat));

    const bellyGeo = new THREE.BoxGeometry(1.02, 0.09, 1.9);
    const belly = new THREE.Mesh(bellyGeo, darkMat);
    belly.position.set(0, -0.19, -0.1);
    shuttle.add(belly);

    // Framed armored cockpit canopy with warm cockpit dash glow
    const canopyGeo = new THREE.BoxGeometry(0.68, 0.24, 0.85);
    const canopy = new THREE.Mesh(canopyGeo, glassMat);
    canopy.position.set(0, 0.28, 0.42);
    canopy.rotation.x = 0.22;
    shuttle.add(canopy);

    const dashGlowGeo = new THREE.BoxGeometry(0.56, 0.06, 0.28);
    const dashGlow = new THREE.Mesh(dashGlowGeo, warmMat);
    dashGlow.position.set(0, 0.24, 0.62);
    shuttle.add(dashGlow);

    // Dorsal docking ring
    const dorsalRingGeo = new THREE.TorusGeometry(0.28, 0.05, 8, 20);
    dorsalRingGeo.rotateX(Math.PI / 2);
    const dorsalRing = new THREE.Mesh(dorsalRingGeo, titaniumMat);
    dorsalRing.position.set(0, 0.34, -0.45);
    shuttle.add(dorsalRing);

    const nozzleGeo = new THREE.CylinderGeometry(0.12, 0.17, 0.32, 14);
    nozzleGeo.rotateX(Math.PI / 2);
    const plumeGeo = new THREE.ConeGeometry(0.15, 1.05, 14);
    plumeGeo.rotateX(-Math.PI / 2);

    for (const sx of [-0.28, 0.28]) {
      const nozzle = new THREE.Mesh(nozzleGeo, titaniumMat);
      nozzle.position.set(sx, 0, -1.3);
      shuttle.add(nozzle);

      const plume = new THREE.Mesh(plumeGeo, thrusterMat);
      plume.position.set(sx, 0, -1.85);
      shuttle.add(plume);
    }

    const engineGlowMat = new THREE.SpriteMaterial({
      map: textures.glowSprite,
      color: 0x62d8ff,
      transparent: true,
      opacity: 0.78,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const engineSprite = new THREE.Sprite(engineGlowMat);
    engineSprite.position.set(0, 0, -1.5);
    engineSprite.scale.set(1.5, 1.1, 1);
    shuttle.add(engineSprite);

    this.disposables.push(
      bodyGeo,
      bellyGeo,
      canopyGeo,
      dashGlowGeo,
      dorsalRingGeo,
      nozzleGeo,
      plumeGeo,
      engineGlowMat,
    );
    shuttle.scale.setScalar(0.95);
    return shuttle;
  }

  update(elapsedSec: number, deltaSec: number): void {
    this.primaryRing.rotation.z += deltaSec * 0.095;
    this.secondaryRing.rotation.z -= deltaSec * 0.135;
    this.radarDrum.rotation.z += deltaSec * 0.32;

    for (let i = 0; i < this.solarWings.length; i++) {
      this.solarWings[i].rotation.x = Math.sin(elapsedSec * 0.08 + i) * 0.14;
    }

    this.dockingRingMat.emissiveIntensity = 2.6 + Math.sin(elapsedSec * 2.6) * 0.8;

    for (const b of this.beacons) {
      const wave = Math.sin(elapsedSec * b.speed + b.phase);
      const flash = wave > 0.78 ? 1.0 : 0.26;
      b.sprite.scale.setScalar(b.baseScale * (0.6 + flash * 0.75));
      b.sprite.material.opacity = 0.35 + flash * 0.65;
    }

    const t = (elapsedSec * 0.018) % 1.0;
    const tNext = (t + 0.008) % 1.0;
    this._shuttleCurve.getPointAt(t, this._shuttlePos);
    this._shuttleCurve.getPointAt(tNext, this._shuttleLook);
    this.shuttleGroup.position.copy(this._shuttlePos);
    this.shuttleGroup.lookAt(this._shuttleLook);

    this.shuttleThrusterGlow.opacity = 0.78 + Math.sin(elapsedSec * 18.0) * 0.18;
  }

  dispose(): void {
    for (const d of this.disposables) {
      d.dispose();
    }
    this.disposables.length = 0;
  }
}
