import * as THREE from 'three';

export interface ProceduralTexturePack {
  hullAlbedo: THREE.CanvasTexture;
  hullNormal: THREE.DataTexture;
  hullRoughness: THREE.CanvasTexture;
  hullMetalness: THREE.CanvasTexture;
  titaniumAlbedo: THREE.CanvasTexture;
  titaniumNormal: THREE.DataTexture;
  titaniumRoughness: THREE.CanvasTexture;
  foilAlbedo: THREE.CanvasTexture;
  foilNormal: THREE.DataTexture;
  foilRoughness: THREE.CanvasTexture;
  radiatorAlbedo: THREE.CanvasTexture;
  radiatorNormal: THREE.DataTexture;
  solarAlbedo: THREE.CanvasTexture;
  solarNormal: THREE.DataTexture;
  windowEmissive: THREE.CanvasTexture;
  ringTexture: THREE.CanvasTexture;
  glowSprite: THREE.CanvasTexture;
  anamorphicFlare: THREE.CanvasTexture;
  dispose: () => void;
}

function seededRandom(seed: number): () => number {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

/**
 * Converts a grayscale heightmap canvas into a true tangent-space RGB Normal Map
 * using a 3x3 Sobel filter so metallic bevels, panel seams, Kapton foil crinkles,
 * and radiator micro-channels catch razor-sharp specular highlights.
 */
function heightCanvasToNormalMap(
  canvas: HTMLCanvasElement,
  strength: number,
  maxAnisotropy: number,
  repeatX = 1,
  repeatY = 1,
): THREE.DataTexture {
  const w = canvas.width;
  const h = canvas.height;
  const ctx = canvas.getContext('2d')!;
  const src = ctx.getImageData(0, 0, w, h).data;
  const out = new Uint8Array(w * h * 4);

  const sample = (x: number, y: number): number => {
    const wx = ((x % w) + w) % w;
    const wy = ((y % h) + h) % h;
    return src[(wy * w + wx) * 4] / 255.0;
  };

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const tl = sample(x - 1, y - 1);
      const t = sample(x, y - 1);
      const tr = sample(x + 1, y - 1);
      const l = sample(x - 1, y);
      const r = sample(x + 1, y);
      const bl = sample(x - 1, y + 1);
      const b = sample(x, y + 1);
      const br = sample(x + 1, y + 1);

      const dX = (tr + 2 * r + br - (tl + 2 * l + bl)) * strength;
      const dY = (bl + 2 * b + br - (tl + 2 * t + tr)) * strength;
      const dZ = 1.0;

      const invLen = 1.0 / Math.sqrt(dX * dX + dY * dY + dZ * dZ);
      const idx = (y * w + x) * 4;
      out[idx] = Math.round((-dX * invLen * 0.5 + 0.5) * 255);
      out[idx + 1] = Math.round((-dY * invLen * 0.5 + 0.5) * 255);
      out[idx + 2] = Math.round((dZ * invLen * 0.5 + 0.5) * 255);
      out[idx + 3] = 255;
    }
  }

  const tex = new THREE.DataTexture(out, w, h, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.anisotropy = Math.max(1, maxAnisotropy);
  tex.colorSpace = THREE.NoColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return tex;
}

function configureTexture(
  tex: THREE.CanvasTexture,
  isColor: boolean,
  maxAnisotropy: number,
  repeatX = 1,
  repeatY = 1,
): THREE.CanvasTexture {
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.anisotropy = Math.max(1, maxAnisotropy);
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Generates museum-grade procedural aerospace PBR texture sets:
 * - Whipple ceramic/composite hull (albedo + Sobel normal + roughness + metalness)
 * - Anodized brushed titanium structural plating (albedo + normal + roughness)
 * - Quilted crumpled Kapton Gold MLI thermal blankets (albedo + high-freq normal + roughness)
 * - ISS ribbed micro-channel cooling radiators (albedo + normal)
 * - Sapphire photovoltaic solar wafers with copper-gold busbars (albedo + normal)
 * - Multi-deck warm pressurized observation windows (emissive)
 */
export function createProceduralTexturePack(
  maxAnisotropy = 8,
): ProceduralTexturePack {
  const disposables: Array<{dispose: () => void}> = [];

  // ===========================================================================
  // 1. CERAMIC-COMPOSITE AEROSPACE HULL (1024x1024: Albedo, Normal, Rough, Metal)
  // Inspired by Space Station V + Interstellar Endurance + ISS Whipple shielding
  // ===========================================================================
  const hullSize = 1024;
  const haCanvas = document.createElement('canvas');
  const hhCanvas = document.createElement('canvas');
  const hrCanvas = document.createElement('canvas');
  const hmCanvas = document.createElement('canvas');
  haCanvas.width = hhCanvas.width = hrCanvas.width = hmCanvas.width = hullSize;
  haCanvas.height = hhCanvas.height = hrCanvas.height = hmCanvas.height = hullSize;

  const ha = haCanvas.getContext('2d')!;
  const hh = hhCanvas.getContext('2d')!;
  const hr = hrCanvas.getContext('2d')!;
  const hm = hmCanvas.getContext('2d')!;

  ha.fillStyle = '#e5e8ee';
  ha.fillRect(0, 0, hullSize, hullSize);
  hh.fillStyle = '#808080';
  hh.fillRect(0, 0, hullSize, hullSize);
  hr.fillStyle = '#6c6c6c';
  hr.fillRect(0, 0, hullSize, hullSize);
  hm.fillStyle = '#383838';
  hm.fillRect(0, 0, hullSize, hullSize);

  const rand = seededRandom(2001);
  const cols = 8;
  const rows = 8;
  const cw = hullSize / cols;
  const ch = hullSize / rows;

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = c * cw;
      const y = r * ch;
      const roll = rand();

      // Mix of pristine white thermal tiles, satin aluminum plates, and dark carbon-composite access panels
      if (roll > 0.84) {
        // Anodized titanium/graphite technical plate (high metalness, low roughness)
        const v = 130 + Math.floor(rand() * 28);
        ha.fillStyle = `rgb(${v}, ${v + 4}, ${v + 12})`;
        hr.fillStyle = `rgb(68, 68, 68)`;
        hm.fillStyle = `rgb(230, 230, 230)`;
        hh.fillStyle = `rgb(156, 156, 156)`;
      } else if (roll > 0.62) {
        // Satin brushed aerospace aluminum panel
        const v = 204 + Math.floor(rand() * 20);
        ha.fillStyle = `rgb(${v}, ${v + 2}, ${v + 6})`;
        hr.fillStyle = `rgb(88, 88, 88)`;
        hm.fillStyle = `rgb(185, 185, 185)`;
        hh.fillStyle = `rgb(142, 142, 142)`;
      } else {
        // Ceramic off-white Whipple thermal panel (matte dielectric paint)
        const v = 224 + Math.floor(rand() * 20);
        ha.fillStyle = `rgb(${v + 2}, ${v + 1}, ${v - 2})`;
        hr.fillStyle = `rgb(138, 138, 138)`;
        hm.fillStyle = `rgb(28, 28, 28)`;
        hh.fillStyle = `rgb(132, 132, 132)`;
      }

      ha.fillRect(x + 3, y + 3, cw - 6, ch - 6);
      hr.fillRect(x + 3, y + 3, cw - 6, ch - 6);
      hm.fillRect(x + 3, y + 3, cw - 6, ch - 6);
      hh.fillRect(x + 3, y + 3, cw - 6, ch - 6);

      // Deep machined panel grooves & beveled highlights
      ha.strokeStyle = 'rgba(42, 48, 60, 0.78)';
      ha.lineWidth = 3;
      ha.strokeRect(x + 2, y + 2, cw - 4, ch - 4);

      hh.strokeStyle = '#141414';
      hh.lineWidth = 4;
      hh.strokeRect(x + 2, y + 2, cw - 4, ch - 4);
      hh.strokeStyle = '#c8c8c8';
      hh.lineWidth = 1.5;
      hh.strokeRect(x + 5, y + 5, cw - 10, ch - 10);

      // Recessed maintenance hatches & louver vents
      if (rand() > 0.35) {
        const hx = x + 14 + rand() * (cw * 0.25);
        const hy = y + 14 + rand() * (ch * 0.25);
        const hw = cw * (0.34 + rand() * 0.22);
        const hhBox = ch * (0.26 + rand() * 0.22);

        ha.strokeStyle = 'rgba(54, 62, 74, 0.65)';
        ha.lineWidth = 2;
        ha.strokeRect(hx, hy, hw, hhBox);
        hh.fillStyle = '#525252';
        hh.fillRect(hx, hy, hw, hhBox);
        hh.strokeStyle = '#ececec';
        hh.lineWidth = 1.5;
        hh.strokeRect(hx + 2, hy + 2, hw - 4, hhBox - 4);

        // Micro cooling louvers inside hatch
        if (rand() > 0.5) {
          for (let ly = hy + 6; ly < hy + hhBox - 6; ly += 6) {
            ha.fillStyle = 'rgba(28, 34, 44, 0.55)';
            ha.fillRect(hx + 5, ly, hw - 10, 2);
            hh.fillStyle = '#202020';
            hh.fillRect(hx + 5, ly, hw - 10, 2);
          }
        }
      }

      // Precision titanium fasteners / rivets around perimeter
      ha.fillStyle = 'rgba(72, 80, 92, 0.6)';
      hh.fillStyle = '#f2f2f2';
      for (let k = 12; k < cw - 10; k += 18) {
        ha.fillRect(x + k, y + 8, 2.5, 2.5);
        ha.fillRect(x + k, y + ch - 11, 2.5, 2.5);
        hh.fillRect(x + k, y + 8, 2.5, 2.5);
        hh.fillRect(x + k, y + ch - 11, 2.5, 2.5);
      }

      // NASA / 2001 / Endurance high-contrast stripes, alignment targets & stencils
      if (rand() > 0.83) {
        ha.fillStyle = rand() > 0.45 ? '#d98a2b' : '#2f65a8';
        ha.fillRect(x + 8, y + ch - 18, cw - 16, 7);
        hr.fillStyle = '#555555';
        hr.fillRect(x + 8, y + ch - 18, cw - 16, 7);
      }
      if (rand() > 0.72) {
        ha.fillStyle = 'rgba(42, 48, 60, 0.65)';
        ha.font = 'bold 11px monospace';
        ha.fillText(`HAB-${r + 1}${String.fromCharCode(65 + c)}`, x + 11, y + 22);
      }
      // Subtle thermal weathering streak near seams (Interstellar realism)
      if (rand() > 0.68) {
        const grad = ha.createLinearGradient(x, y, x, y + 24);
        grad.addColorStop(0, 'rgba(38, 32, 26, 0.22)');
        grad.addColorStop(1, 'rgba(38, 32, 26, 0.0)');
        ha.fillStyle = grad;
        ha.fillRect(x + 4, y + 4, cw - 8, 24);
      }
    }
  }

  // Fine directional brushed metallic grain
  for (let i = 0; i < 3600; i++) {
    const gx = rand() * hullSize;
    const gy = rand() * hullSize;
    const gw = 14 + rand() * 82;
    const a = 0.025 + rand() * 0.04;
    ha.fillStyle = rand() > 0.5 ? `rgba(255,255,255,${a})` : `rgba(20,25,36,${a})`;
    ha.fillRect(gx, gy, gw, 1.2);
    hh.fillStyle = rand() > 0.5 ? 'rgba(180,180,180,0.16)' : 'rgba(90,90,90,0.16)';
    hh.fillRect(gx, gy, gw, 1.2);
  }

  const hullAlbedo = configureTexture(new THREE.CanvasTexture(haCanvas), true, maxAnisotropy, 2, 2);
  const hullNormal = heightCanvasToNormalMap(hhCanvas, 3.2, maxAnisotropy, 2, 2);
  const hullRoughness = configureTexture(new THREE.CanvasTexture(hrCanvas), false, maxAnisotropy, 2, 2);
  const hullMetalness = configureTexture(new THREE.CanvasTexture(hmCanvas), false, maxAnisotropy, 2, 2);
  disposables.push(hullAlbedo, hullNormal, hullRoughness, hullMetalness);

  // ===========================================================================
  // 2. ANODIZED BRUSHED TITANIUM & MACHINED STRUCTURAL METAL (512x512)
  // ===========================================================================
  const tiSize = 512;
  const tiACanvas = document.createElement('canvas');
  const tiHCanvas = document.createElement('canvas');
  const tiRCanvas = document.createElement('canvas');
  tiACanvas.width = tiHCanvas.width = tiRCanvas.width = tiSize;
  tiACanvas.height = tiHCanvas.height = tiRCanvas.height = tiSize;

  const ta = tiACanvas.getContext('2d')!;
  const th = tiHCanvas.getContext('2d')!;
  const tr = tiRCanvas.getContext('2d')!;

  ta.fillStyle = '#8d98a8';
  ta.fillRect(0, 0, tiSize, tiSize);
  th.fillStyle = '#808080';
  th.fillRect(0, 0, tiSize, tiSize);
  tr.fillStyle = '#4c4c4c';
  tr.fillRect(0, 0, tiSize, tiSize);

  const tiRand = seededRandom(777);
  // Horizontal anisotropic brushed streaks
  for (let i = 0; i < 4200; i++) {
    const x = tiRand() * tiSize;
    const y = tiRand() * tiSize;
    const len = 30 + tiRand() * 140;
    const light = tiRand() > 0.5;
    ta.fillStyle = light ? 'rgba(235, 242, 255, 0.09)' : 'rgba(30, 38, 50, 0.11)';
    ta.fillRect(x, y, len, 1.2);
    th.fillStyle = light ? 'rgba(185, 185, 185, 0.25)' : 'rgba(75, 75, 75, 0.25)';
    th.fillRect(x, y, len, 1.2);
    tr.fillStyle = light ? 'rgba(55, 55, 55, 0.22)' : 'rgba(115, 115, 115, 0.22)';
    tr.fillRect(x, y, len, 1.5);
  }
  // Machined structural truss weld seams & bolt plates
  for (let p = 0; p < tiSize; p += 128) {
    ta.strokeStyle = 'rgba(32, 38, 48, 0.72)';
    ta.lineWidth = 3;
    ta.strokeRect(p + 2, 2, 124, tiSize - 4);
    th.strokeStyle = '#181818';
    th.lineWidth = 4;
    th.strokeRect(p + 2, 2, 124, tiSize - 4);
  }

  const titaniumAlbedo = configureTexture(new THREE.CanvasTexture(tiACanvas), true, maxAnisotropy, 2, 2);
  const titaniumNormal = heightCanvasToNormalMap(tiHCanvas, 2.6, maxAnisotropy, 2, 2);
  const titaniumRoughness = configureTexture(new THREE.CanvasTexture(tiRCanvas), false, maxAnisotropy, 2, 2);
  disposables.push(titaniumAlbedo, titaniumNormal, titaniumRoughness);

  // ===========================================================================
  // 3. QUILTED CRUMPLED KAPTON GOLD MLI FOIL (512x512)
  // Authentic NASA multi-layer insulation with crisp facets, quilting & grommets
  // ===========================================================================
  const fSize = 512;
  const fACanvas = document.createElement('canvas');
  const fHCanvas = document.createElement('canvas');
  const fRCanvas = document.createElement('canvas');
  fACanvas.width = fHCanvas.width = fRCanvas.width = fSize;
  fACanvas.height = fHCanvas.height = fRCanvas.height = fSize;

  const fa = fACanvas.getContext('2d')!;
  const fh = fHCanvas.getContext('2d')!;
  const fr = fRCanvas.getContext('2d')!;

  fa.fillStyle = '#e0a228';
  fa.fillRect(0, 0, fSize, fSize);
  fh.fillStyle = '#808080';
  fh.fillRect(0, 0, fSize, fSize);
  fr.fillStyle = '#5c5c5c';
  fr.fillRect(0, 0, fSize, fSize);

  const fRand = seededRandom(1969);
  // Crisp crumpled triangular/polygonal foil facets
  for (let i = 0; i < 1400; i++) {
    const cx = fRand() * fSize;
    const cy = fRand() * fSize;
    const rad = 6 + fRand() * 26;
    const hVal = 25 + Math.floor(fRand() * 215);
    const rVal = 48 + Math.floor(fRand() * 88);
    const sides = 3 + Math.floor(fRand() * 3);

    fa.beginPath();
    fh.beginPath();
    fr.beginPath();
    for (let s = 0; s < sides; s++) {
      const a = (s / sides) * Math.PI * 2 + fRand() * 0.85;
      const px = cx + Math.cos(a) * rad;
      const py = cy + Math.sin(a) * rad;
      if (s === 0) {
        fa.moveTo(px, py);
        fh.moveTo(px, py);
        fr.moveTo(px, py);
      } else {
        fa.lineTo(px, py);
        fh.lineTo(px, py);
        fr.lineTo(px, py);
      }
    }
    fa.closePath();
    fh.closePath();
    fr.closePath();

    const gR = 205 + Math.floor(fRand() * 50);
    const gG = 138 + Math.floor(fRand() * 62);
    const gB = 22 + Math.floor(fRand() * 34);
    fa.fillStyle = `rgba(${gR}, ${gG}, ${gB}, 0.65)`;
    fa.fill();
    fh.fillStyle = `rgba(${hVal}, ${hVal}, ${hVal}, 0.72)`;
    fh.fill();
    fr.fillStyle = `rgba(${rVal}, ${rVal}, ${rVal}, 0.6)`;
    fr.fill();
  }

  // Quilted thermal blanket seam tape & metallic corner grommets
  fa.strokeStyle = 'rgba(130, 82, 16, 0.75)';
  fa.lineWidth = 3;
  fh.strokeStyle = '#121212';
  fh.lineWidth = 4;
  for (let p = 0; p <= fSize; p += 128) {
    fa.beginPath();
    fa.moveTo(p, 0);
    fa.lineTo(p, fSize);
    fa.moveTo(0, p);
    fa.lineTo(fSize, p);
    fa.stroke();

    fh.beginPath();
    fh.moveTo(p, 0);
    fh.lineTo(p, fSize);
    fh.moveTo(0, p);
    fh.lineTo(fSize, p);
    fh.stroke();
  }

  const foilAlbedo = configureTexture(new THREE.CanvasTexture(fACanvas), true, maxAnisotropy, 2, 2);
  const foilNormal = heightCanvasToNormalMap(fHCanvas, 4.4, maxAnisotropy, 2, 2);
  const foilRoughness = configureTexture(new THREE.CanvasTexture(fRCanvas), false, maxAnisotropy, 2, 2);
  disposables.push(foilAlbedo, foilNormal, foilRoughness);

  // ===========================================================================
  // 4. ISS RIBBED COOLING RADIATOR PANELS (512x512: Albedo + Micro-Channel Normal)
  // ===========================================================================
  const radSize = 512;
  const radACanvas = document.createElement('canvas');
  const radHCanvas = document.createElement('canvas');
  radACanvas.width = radHCanvas.width = radSize;
  radACanvas.height = radHCanvas.height = radSize;

  const ra = radACanvas.getContext('2d')!;
  const rh = radHCanvas.getContext('2d')!;

  ra.fillStyle = '#eff2f6';
  ra.fillRect(0, 0, radSize, radSize);
  rh.fillStyle = '#808080';
  rh.fillRect(0, 0, radSize, radSize);

  // Parallel ammonia heat-rejection fluid tubes
  for (let y = 0; y < radSize; y += 8) {
    ra.fillStyle = y % 64 === 0 ? '#9ba4b2' : '#d8dee8';
    ra.fillRect(0, y, radSize, y % 64 === 0 ? 3 : 2);
    rh.fillStyle = y % 64 === 0 ? '#181818' : '#e6e6e6';
    rh.fillRect(0, y, radSize, 3);
    rh.fillStyle = '#484848';
    rh.fillRect(0, y + 3, radSize, 2);
  }
  // Cross manifold ribs
  for (let x = 0; x < radSize; x += 128) {
    ra.fillStyle = '#b4bcc9';
    ra.fillRect(x, 0, 5, radSize);
    rh.fillStyle = '#242424';
    rh.fillRect(x, 0, 5, radSize);
  }

  const radiatorAlbedo = configureTexture(new THREE.CanvasTexture(radACanvas), true, maxAnisotropy, 2, 1);
  const radiatorNormal = heightCanvasToNormalMap(radHCanvas, 2.8, maxAnisotropy, 2, 1);
  disposables.push(radiatorAlbedo, radiatorNormal);

  // ===========================================================================
  // 5. PHOTOVOLTAIC SOLAR ARRAY WAFERS (512x512: Albedo + Normal)
  // ===========================================================================
  const sSize = 512;
  const sACanvas = document.createElement('canvas');
  const sHCanvas = document.createElement('canvas');
  sACanvas.width = sHCanvas.width = sSize;
  sACanvas.height = sHCanvas.height = sSize;

  const sa = sACanvas.getContext('2d')!;
  const sh = sHCanvas.getContext('2d')!;

  sa.fillStyle = '#0e1d3d';
  sa.fillRect(0, 0, sSize, sSize);
  sh.fillStyle = '#a0a0a0';
  sh.fillRect(0, 0, sSize, sSize);

  const sCols = 8;
  const sRows = 16;
  const scw = sSize / sCols;
  const sch = sSize / sRows;

  for (let r = 0; r < sRows; r++) {
    for (let c = 0; c < sCols; c++) {
      const x = c * scw;
      const y = r * sch;
      const grad = sa.createLinearGradient(x, y, x + scw, y + sch);
      grad.addColorStop(0, '#132d63');
      grad.addColorStop(0.5, '#204a96');
      grad.addColorStop(1, '#102452');
      sa.fillStyle = grad;
      sa.fillRect(x + 2, y + 1.5, scw - 4, sch - 3);

      // Fine silver-copper collector fingers
      sa.fillStyle = 'rgba(205, 224, 250, 0.42)';
      sa.fillRect(x + scw * 0.25, y + 1.5, 1, sch - 3);
      sa.fillRect(x + scw * 0.5, y + 1.5, 1.2, sch - 3);
      sa.fillRect(x + scw * 0.75, y + 1.5, 1, sch - 3);

      // Copper-gold Kapton solar blanket backing seams (ISS wing signature!)
      sa.strokeStyle = '#c89236';
      sa.lineWidth = 2;
      sa.strokeRect(x + 1, y + 1, scw - 2, sch - 2);

      sh.strokeStyle = '#1e1e1e';
      sh.lineWidth = 3;
      sh.strokeRect(x + 1, y + 1, scw - 2, sch - 2);
    }
  }

  const solarAlbedo = configureTexture(new THREE.CanvasTexture(sACanvas), true, maxAnisotropy, 3, 1);
  const solarNormal = heightCanvasToNormalMap(sHCanvas, 2.5, maxAnisotropy, 3, 1);
  disposables.push(solarAlbedo, solarNormal);

  // ===========================================================================
  // 6. MULTI-DECK ILLUMINATED OBSERVATION WINDOWS (1024x256 Emissive Map)
  // Crisp 2001: A Space Odyssey habitable viewport strips with mullions
  // ===========================================================================
  const wCanvas = document.createElement('canvas');
  wCanvas.width = 1024;
  wCanvas.height = 256;
  const wc = wCanvas.getContext('2d')!;
  wc.fillStyle = '#05080f';
  wc.fillRect(0, 0, 1024, 256);

  const winRand = seededRandom(2014);
  const wCols = 48;
  const wRows = 4;
  const ww = 1024 / wCols;
  const wh = 256 / wRows;

  for (let r = 0; r < wRows; r++) {
    for (let c = 0; c < wCols; c++) {
      const litChance = r === 1 || r === 2 ? 0.84 : 0.58;
      if (winRand() < litChance) {
        const tone = winRand();
        const gx = c * ww + 3;
        const gy = r * wh + 14;
        const gw = ww - 6;
        const gh = wh - 28;
        const grad = wc.createLinearGradient(gx, gy, gx, gy + gh);
        if (tone < 0.58) {
          grad.addColorStop(0, '#fff2d6');
          grad.addColorStop(1, '#ffbe6b');
        } else if (tone < 0.85) {
          grad.addColorStop(0, '#ffffff');
          grad.addColorStop(1, '#ffe4b8');
        } else {
          grad.addColorStop(0, '#d8f1ff');
          grad.addColorStop(1, '#79c2ff');
        }
        wc.fillStyle = grad;
        wc.fillRect(gx, gy, gw, gh);
      } else {
        wc.fillStyle = '#101a2a';
        wc.fillRect(c * ww + 3, r * wh + 14, ww - 6, wh - 28);
      }
    }
  }

  const windowEmissive = configureTexture(new THREE.CanvasTexture(wCanvas), true, maxAnisotropy, 1, 1);
  disposables.push(windowEmissive);

  // ===========================================================================
  // 7. PLANETARY RING BAND PROFILE (1024x32)
  // ===========================================================================
  const ringCanvas = document.createElement('canvas');
  ringCanvas.width = 1024;
  ringCanvas.height = 32;
  const rc = ringCanvas.getContext('2d')!;
  const ringRand = seededRandom(4096);

  for (let x = 0; x < 1024; x++) {
    const t = x / 1023;
    const edgeFade =
      THREE.MathUtils.smoothstep(t, 0.02, 0.1) *
      (1.0 - THREE.MathUtils.smoothstep(t, 0.92, 1.0));
    const cassiniGap =
      1.0 -
      0.92 * Math.exp(-Math.pow((t - 0.62) / 0.028, 2)) -
      0.78 * Math.exp(-Math.pow((t - 0.83) / 0.011, 2)) -
      0.55 * Math.exp(-Math.pow((t - 0.34) / 0.015, 2));
    const bands =
      0.6 +
      0.22 * Math.sin(t * 78.0) +
      0.14 * Math.sin(t * 195.0 + 1.2) +
      0.08 * Math.cos(t * 420.0) +
      (ringRand() - 0.5) * 0.09;

    const alpha = THREE.MathUtils.clamp(edgeFade * cassiniGap * bands, 0, 0.94);
    const rCol = Math.floor(THREE.MathUtils.lerp(236, 194, t) + (ringRand() - 0.5) * 14);
    const gCol = Math.floor(THREE.MathUtils.lerp(212, 186, t) + (ringRand() - 0.5) * 12);
    const bCol = Math.floor(THREE.MathUtils.lerp(174, 182, t) + (ringRand() - 0.5) * 12);
    rc.fillStyle = `rgba(${rCol}, ${gCol}, ${bCol}, ${alpha.toFixed(3)})`;
    rc.fillRect(x, 0, 1, 32);
  }

  const ringTexture = new THREE.CanvasTexture(ringCanvas);
  ringTexture.colorSpace = THREE.SRGBColorSpace;
  ringTexture.anisotropy = Math.max(1, maxAnisotropy);
  ringTexture.needsUpdate = true;
  disposables.push(ringTexture);

  // ===========================================================================
  // 8. RADIAL GLOW & ANAMORPHIC FLARE SPRITES
  // ===========================================================================
  const glowCanvas = document.createElement('canvas');
  glowCanvas.width = 256;
  glowCanvas.height = 256;
  const gc = glowCanvas.getContext('2d')!;
  const radGrad = gc.createRadialGradient(128, 128, 2, 128, 128, 128);
  radGrad.addColorStop(0.0, 'rgba(255, 255, 255, 1.0)');
  radGrad.addColorStop(0.16, 'rgba(255, 244, 218, 0.85)');
  radGrad.addColorStop(0.42, 'rgba(255, 200, 130, 0.28)');
  radGrad.addColorStop(0.75, 'rgba(130, 165, 255, 0.07)');
  radGrad.addColorStop(1.0, 'rgba(0, 0, 0, 0.0)');
  gc.fillStyle = radGrad;
  gc.fillRect(0, 0, 256, 256);

  const glowSprite = new THREE.CanvasTexture(glowCanvas);
  glowSprite.colorSpace = THREE.SRGBColorSpace;
  glowSprite.needsUpdate = true;
  disposables.push(glowSprite);

  const flareCanvas = document.createElement('canvas');
  flareCanvas.width = 512;
  flareCanvas.height = 128;
  const fc = flareCanvas.getContext('2d')!;
  const hGrad = fc.createLinearGradient(0, 64, 512, 64);
  hGrad.addColorStop(0.0, 'rgba(110, 175, 255, 0.0)');
  hGrad.addColorStop(0.22, 'rgba(135, 190, 255, 0.14)');
  hGrad.addColorStop(0.44, 'rgba(255, 232, 195, 0.52)');
  hGrad.addColorStop(0.5, 'rgba(255, 255, 255, 0.95)');
  hGrad.addColorStop(0.56, 'rgba(255, 232, 195, 0.52)');
  hGrad.addColorStop(0.78, 'rgba(135, 190, 255, 0.14)');
  hGrad.addColorStop(1.0, 'rgba(110, 175, 255, 0.0)');

  const vMask = fc.createLinearGradient(0, 0, 0, 128);
  vMask.addColorStop(0.0, 'rgba(0,0,0,0)');
  vMask.addColorStop(0.45, 'rgba(255,255,255,1)');
  vMask.addColorStop(0.55, 'rgba(255,255,255,1)');
  vMask.addColorStop(1.0, 'rgba(0,0,0,0)');

  fc.fillStyle = hGrad;
  fc.fillRect(0, 56, 512, 16);
  fc.globalCompositeOperation = 'destination-in';
  fc.fillStyle = vMask;
  fc.fillRect(0, 0, 512, 128);

  const anamorphicFlare = new THREE.CanvasTexture(flareCanvas);
  anamorphicFlare.colorSpace = THREE.SRGBColorSpace;
  anamorphicFlare.needsUpdate = true;
  disposables.push(anamorphicFlare);

  return {
    hullAlbedo,
    hullNormal,
    hullRoughness,
    hullMetalness,
    titaniumAlbedo,
    titaniumNormal,
    titaniumRoughness,
    foilAlbedo,
    foilNormal,
    foilRoughness,
    radiatorAlbedo,
    radiatorNormal,
    solarAlbedo,
    solarNormal,
    windowEmissive,
    ringTexture,
    glowSprite,
    anamorphicFlare,
    dispose: () => {
      for (const d of disposables) {
        d.dispose();
      }
    },
  };
}
