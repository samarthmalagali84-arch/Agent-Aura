(() => {
  "use strict";

  const canvas = document.getElementById("orb");
  const ctx = canvas.getContext("2d", { alpha: false });
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

  const TAU = Math.PI * 2;
  const colors = {
    core: "#F5EEFF",
    glow: "#DCC0FF",
    main: "#A855F7",
    bright: "#9333EA",
    deep: "#7C3AED",
    dark: "#581C87",
    particle: "#C084FC"
  };

  let width = 0;
  let height = 0;
  let dpr = 1;
  let cx = 0;
  let cy = 0;
  let radius = 0;
  let last = 0;
  let elapsed = 0;
  let paused = false;
  let particles = [];

  const rings = [
    { rx: 1.02, ry: 0.30, tilt: -0.22, speed: 0.075, phase: 0.2, alpha: 0.88, width: 4.6 },
    { rx: 1.10, ry: 0.48, tilt: 0.48, speed: -0.052, phase: 1.1, alpha: 0.78, width: 3.8 },
    { rx: 0.92, ry: 0.64, tilt: -0.88, speed: 0.043, phase: 2.2, alpha: 0.68, width: 2.8 },
    { rx: 1.16, ry: 0.21, tilt: 1.02, speed: -0.032, phase: 0.9, alpha: 0.55, width: 2.0 },
    { rx: 0.78, ry: 0.84, tilt: 0.15, speed: 0.060, phase: 2.8, alpha: 0.58, width: 1.7 }
  ];

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    cx = width * 0.5;
    cy = height * 0.5;
    radius = Math.min(width, height) * 0.39;
    createParticles();
  }

  function createParticles() {
    const count = Math.max(760, Math.min(1350, Math.floor((width * height) / 1050)));
    particles = new Array(count);
    for (let i = 0; i < count; i += 1) {
      const shell = i % 9 === 0 ? 1.13 : (i % 4 === 0 ? 1.04 : 0.91);
      particles[i] = {
        angle: Math.random() * TAU,
        orbit: shell + (Math.random() - 0.5) * 0.16,
        depth: Math.random() * 2 - 1,
        speed: (0.025 + Math.random() * 0.105) * (Math.random() < 0.5 ? -1 : 1),
        size: 0.45 + Math.random() * 1.7,
        phase: Math.random() * TAU,
        drift: Math.random() * TAU,
        twinkle: 0.55 + Math.random() * 1.5
      };
    }
  }

  function rgba(hex, alpha) {
    const value = hex.slice(1);
    const n = parseInt(value, 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${alpha})`;
  }

  function project(x, y, z, yaw, pitch, scale = 1) {
    const cyaw = Math.cos(yaw);
    const syaw = Math.sin(yaw);
    let px = x * cyaw - z * syaw;
    let pz = x * syaw + z * cyaw;
    const cp = Math.cos(pitch);
    const sp = Math.sin(pitch);
    const py = y * cp - pz * sp;
    pz = y * sp + pz * cp;
    const perspective = 1 + pz * 0.17;
    return {
      x: cx + px * radius * scale * perspective,
      y: cy + py * radius * scale * perspective,
      z: pz
    };
  }

  function glowCircle(x, y, r, color, alpha) {
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, r);
    gradient.addColorStop(0, rgba(color, alpha));
    gradient.addColorStop(0.35, rgba(color, alpha * 0.42));
    gradient.addColorStop(1, rgba(color, 0));
    ctx.fillStyle = gradient;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    ctx.fill();
  }

  function drawBackground() {
    ctx.fillStyle = "#000000";
    ctx.fillRect(0, 0, width, height);
  }

  function drawBeams(time, energy) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const beams = 32;
    for (let i = 0; i < beams; i += 1) {
      const angle = i * TAU / beams + Math.sin(time * 0.08 + i) * 0.025;
      const inner = radius * (0.08 + (i % 4) * 0.018);
      const outer = radius * (0.84 + (i % 5) * 0.075);
      const flicker = 0.28 + 0.24 * (0.5 + 0.5 * Math.sin(time * 1.15 + i * 2.7));
      const gradient = ctx.createLinearGradient(
        cx + Math.cos(angle) * inner, cy + Math.sin(angle) * inner,
        cx + Math.cos(angle) * outer, cy + Math.sin(angle) * outer
      );
      gradient.addColorStop(0, rgba(colors.glow, 0.34 + energy * 0.18));
      gradient.addColorStop(0.30, rgba(colors.main, flicker));
      gradient.addColorStop(1, rgba(colors.deep, 0));
      ctx.strokeStyle = gradient;
      ctx.lineWidth = i % 5 === 0 ? 1.55 : 0.65;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(angle) * inner, cy + Math.sin(angle) * inner);
      ctx.lineTo(cx + Math.cos(angle) * outer, cy + Math.sin(angle) * outer);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawRing(ring, time, energy) {
    const rotation = ring.phase + time * ring.speed;
    const segments = 170;
    ctx.beginPath();
    for (let i = 0; i <= segments; i += 1) {
      const a = i / segments * TAU;
      const gap = Math.sin(a * 2.5 + ring.phase * 4 + time * 0.18) > 0.92;
      if (gap) {
        ctx.stroke();
        ctx.beginPath();
        continue;
      }
      const x = Math.cos(a) * ring.rx;
      const y = Math.sin(a) * ring.ry;
      const px = x * Math.cos(rotation) - y * Math.sin(rotation);
      const py = x * Math.sin(rotation) + y * Math.cos(rotation);
      const point = project(px, py, Math.sin(a * 2 + rotation) * 0.16, 0, 0, 1);
      if (i === 0 || gap) ctx.moveTo(point.x, point.y);
      else ctx.lineTo(point.x, point.y);
    }
    ctx.strokeStyle = rgba(iColor(ring), ring.alpha + energy * 0.13);
    ctx.lineWidth = ring.width;
    ctx.shadowBlur = 12 + energy * 12;
    ctx.shadowColor = colors.main;
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  function iColor(ring) {
    return ring.width > 2 ? colors.glow : colors.main;
  }

  function drawFilaments(time, yaw, pitch, energy) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (let band = 0; band < 18; band += 1) {
      ctx.beginPath();
      const phase = band * 0.73 + time * (0.10 + band * 0.003);
      for (let i = 0; i <= 105; i += 1) {
        const a = i / 105 * TAU;
        const wobble = 1 + 0.045 * Math.sin(a * 7 + phase);
        const x = Math.cos(a + phase * 0.12) * wobble;
        const y = Math.sin(a) * (0.40 + band * 0.018);
        const z = Math.sin(a * 2.2 + phase) * 0.52;
        const point = project(x, y, z, yaw, pitch, 0.99);
        if (i === 0) ctx.moveTo(point.x, point.y);
        else ctx.lineTo(point.x, point.y);
      }
      ctx.strokeStyle = rgba(band % 3 ? colors.main : colors.glow,
        0.12 + energy * 0.12 + (band % 4 === 0 ? 0.08 : 0));
      ctx.lineWidth = band % 4 === 0 ? 1.35 : 0.65;
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawMesh(time, yaw, pitch, energy) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (let latIndex = -8; latIndex <= 8; latIndex += 1) {
      const latitude = latIndex * Math.PI / 12;
      const r = Math.cos(latitude);
      const y = Math.sin(latitude);
      ctx.beginPath();
      for (let i = 0; i <= 54; i += 1) {
        const a = i / 54 * TAU;
        const point = project(Math.cos(a) * r, y, Math.sin(a) * r, yaw, pitch);
        if (i === 0) ctx.moveTo(point.x, point.y);
        else ctx.lineTo(point.x, point.y);
      }
      ctx.strokeStyle = rgba(colors.particle, 0.18 + energy * 0.12);
      ctx.lineWidth = latIndex % 4 === 0 ? 0.9 : 0.58;
      ctx.stroke();
    }
    for (let lonIndex = 0; lonIndex < 22; lonIndex += 1) {
      const longitude = lonIndex * TAU / 16;
      ctx.beginPath();
      for (let i = 0; i <= 34; i += 1) {
        const latitude = -Math.PI / 2 + i / 34 * Math.PI;
        const point = project(Math.cos(latitude) * Math.cos(longitude),
          Math.sin(latitude), Math.cos(latitude) * Math.sin(longitude), yaw, pitch);
        if (i === 0) ctx.moveTo(point.x, point.y);
        else ctx.lineTo(point.x, point.y);
      }
      ctx.strokeStyle = rgba(colors.bright, 0.18 + energy * 0.13);
      ctx.lineWidth = lonIndex % 5 === 0 ? 1.0 : 0.62;
      ctx.stroke();
    }
    const nodes = [];
    for (let latIndex = -6; latIndex <= 6; latIndex += 1) {
      const latitude = latIndex * Math.PI / 14;
      const row = [];
      const length = 18 + (6 - Math.abs(latIndex)) * 2;
      for (let i = 0; i < length; i += 1) {
        const longitude = i / length * TAU + latIndex * 0.19;
        const point = project(Math.cos(latitude) * Math.cos(longitude),
          Math.sin(latitude), Math.cos(latitude) * Math.sin(longitude),
          yaw, pitch, 1.005);
        row.push(point);
        nodes.push(point);
      }
      for (let i = 0; i < row.length; i += 1) {
        const next = row[(i + 1) % row.length];
        ctx.strokeStyle = rgba(i % 3 ? colors.main : colors.glow, 0.24 + energy * 0.13);
        ctx.lineWidth = i % 4 === 0 ? 1.0 : 0.58;
        ctx.beginPath();
        ctx.moveTo(row[i].x, row[i].y);
        ctx.lineTo(next.x, next.y);
        ctx.stroke();
      }
    }
    for (let i = 0; i < nodes.length; i += 1) {
      const target = nodes[(i + 7 + (i % 5) * 3) % nodes.length];
      ctx.strokeStyle = rgba(colors.bright, 0.16 + energy * 0.12);
      ctx.lineWidth = 0.55;
      ctx.beginPath();
      ctx.moveTo(nodes[i].x, nodes[i].y);
      ctx.lineTo(target.x, target.y);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawParticles(time, yaw, pitch, energy) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (const particle of particles) {
      particle.angle += particle.speed * (reducedMotion.matches ? 0.08 : 1);
      const radial = particle.orbit + Math.sin(time * particle.twinkle + particle.drift) * 0.035;
      const horizontal = Math.sqrt(Math.max(0, 1 - particle.depth * particle.depth));
      const point = project(Math.cos(particle.angle) * horizontal, particle.depth,
        Math.sin(particle.angle) * horizontal, yaw, pitch, radial);
      const twinkle = 0.32 + 0.68 * (0.5 + 0.5 *
        Math.sin(time * particle.twinkle + particle.phase));
      const alpha = Math.min(0.92, (0.22 + twinkle * 0.52) * (0.70 + energy * 0.35));
      ctx.fillStyle = rgba(particle.size > 1.45 ? colors.glow : colors.particle, alpha);
      ctx.beginPath();
      ctx.arc(point.x, point.y, particle.size * (0.7 + twinkle * 0.45), 0, TAU);
      ctx.fill();
      if (particle.size > 1.55 && twinkle > 0.72) {
        ctx.strokeStyle = rgba(colors.glow, alpha * 0.55);
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.moveTo(point.x - 3, point.y);
        ctx.lineTo(point.x + 3, point.y);
        ctx.moveTo(point.x, point.y - 3);
        ctx.lineTo(point.x, point.y + 3);
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function drawCore(time, energy) {
    const pulse = 1 + Math.sin(time * 2.7) * 0.055 + energy * 0.075;
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const flare = radius * (0.92 + energy * 0.12);
    const horizontal = ctx.createLinearGradient(cx - flare, cy, cx + flare, cy);
    horizontal.addColorStop(0, rgba(colors.deep, 0));
    horizontal.addColorStop(0.35, rgba(colors.main, 0.18 + energy * 0.10));
    horizontal.addColorStop(0.49, rgba(colors.core, 0.78 + energy * 0.14));
    horizontal.addColorStop(0.51, rgba(colors.core, 0.78 + energy * 0.14));
    horizontal.addColorStop(0.65, rgba(colors.main, 0.18 + energy * 0.10));
    horizontal.addColorStop(1, rgba(colors.deep, 0));
    ctx.fillStyle = horizontal;
    ctx.fillRect(cx - flare, cy - Math.max(1.1, radius * 0.006),
      flare * 2, Math.max(2.2, radius * 0.012));
    const vertical = ctx.createLinearGradient(cx, cy - flare * 0.78, cx, cy + flare * 0.78);
    vertical.addColorStop(0, rgba(colors.deep, 0));
    vertical.addColorStop(0.46, rgba(colors.glow, 0.20 + energy * 0.10));
    vertical.addColorStop(0.5, rgba(colors.core, 0.58 + energy * 0.10));
    vertical.addColorStop(0.54, rgba(colors.glow, 0.20 + energy * 0.10));
    vertical.addColorStop(1, rgba(colors.deep, 0));
    ctx.fillStyle = vertical;
    ctx.fillRect(cx - Math.max(0.7, radius * 0.003), cy - flare * 0.78,
      Math.max(1.4, radius * 0.006), flare * 1.56);
    glowCircle(cx, cy, radius * 0.82 * pulse, colors.dark, 0.30 + energy * 0.12);
    glowCircle(cx, cy, radius * 0.63 * pulse, colors.deep, 0.30 + energy * 0.13);
    glowCircle(cx, cy, radius * 0.45 * pulse, colors.main, 0.34 + energy * 0.14);
    glowCircle(cx, cy, radius * 0.29 * pulse, colors.glow, 0.60 + energy * 0.16);
    const core = ctx.createRadialGradient(cx - radius * 0.025, cy - radius * 0.03, 0,
      cx, cy, radius * 0.14 * pulse);
    core.addColorStop(0, colors.core);
    core.addColorStop(0.23, rgba(colors.core, 0.98));
    core.addColorStop(0.55, rgba(colors.glow, 0.78));
    core.addColorStop(1, rgba(colors.main, 0));
    ctx.fillStyle = core;
    ctx.beginPath();
    ctx.arc(cx, cy, radius * 0.235 * pulse, 0, TAU);
    ctx.fill();
    ctx.restore();
  }

  function drawBlackHole(time) {
    const scale = Math.min(width, height) / 768;
    const holeX = width * 0.62;
    const holeY = height * 0.34;
    const holeRadius = Math.min(width, height) * 0.22;
    const diskY = height * 0.40;

    ctx.save();
    ctx.globalCompositeOperation = "lighter";

    const atmosphere = ctx.createRadialGradient(holeX, holeY, holeRadius * 0.45,
      holeX, holeY, holeRadius * 2.8);
    atmosphere.addColorStop(0, rgba(colors.dark, 0.22));
    atmosphere.addColorStop(0.48, rgba(colors.deep, 0.09));
    atmosphere.addColorStop(1, rgba(colors.deep, 0));
    ctx.fillStyle = atmosphere;
    ctx.beginPath();
    ctx.arc(holeX, holeY, holeRadius * 2.8, 0, TAU);
    ctx.fill();

    // The bright curved lensing arc rises from the disk and wraps over the
    // invisible black hole, matching the reference's dominant silhouette.
    ctx.lineCap = "round";
    for (let layer = 0; layer < 24; layer += 1) {
      const offset = (layer - 12) * scale * 1.8;
      const arc = ctx.createLinearGradient(holeX - holeRadius * 0.6, holeY - holeRadius * 2.4,
        holeX + holeRadius * 0.35, diskY + offset);
      arc.addColorStop(0, rgba(colors.deep, 0));
      arc.addColorStop(0.30, rgba(colors.main, 0.18 + layer * 0.008));
      arc.addColorStop(0.62, rgba(colors.glow, 0.56 + layer * 0.012));
      arc.addColorStop(0.82, rgba(colors.core, 0.76));
      arc.addColorStop(1, rgba(colors.glow, 0.22));
      ctx.strokeStyle = arc;
      ctx.lineWidth = (2.0 + (layer % 5) * 0.8) * scale;
      ctx.shadowBlur = layer % 4 === 0 ? 16 * scale : 5 * scale;
      ctx.shadowColor = colors.main;
      ctx.beginPath();
      ctx.moveTo(holeX - holeRadius * 0.05 + offset * 0.25,
        holeY - holeRadius * 2.1);
      ctx.bezierCurveTo(
        holeX - holeRadius * 0.42 + offset, holeY - holeRadius * 1.1,
        holeX - holeRadius * 0.18 + offset, diskY - holeRadius * 0.08,
        holeX + holeRadius * 0.02 + offset * 0.08, diskY + offset * 0.10
      );
      ctx.stroke();
    }

    // Hundreds of long, slightly turbulent horizontal accretion streams.
    for (let stream = 0; stream < 190; stream += 1) {
      const y = diskY + (stream - 95) * scale * 1.34;
      const left = -width * 0.08 + (stream % 7) * scale * 2;
      const right = width * 1.08;
      const bend = Math.sin(stream * 0.47 + time * 0.55) * scale * (5 + stream % 9);
      const nearHole = Math.abs(y - diskY) < holeRadius * 0.55;
      const brightness = nearHole ? 0.38 + (stream % 5) * 0.08 : 0.10 + (stream % 6) * 0.025;
      const color = stream % 11 === 0 ? colors.core : (stream % 3 ? colors.main : colors.glow);
      ctx.strokeStyle = rgba(color, brightness);
      ctx.lineWidth = (stream % 17 === 0 ? 2.2 : 0.55 + (stream % 4) * 0.22) * scale;
      ctx.shadowBlur = stream % 13 === 0 ? 9 * scale : 0;
      ctx.shadowColor = colors.bright;
      ctx.beginPath();
      ctx.moveTo(left, y + bend);
      ctx.bezierCurveTo(width * 0.28, y - bend * 0.7,
        holeX - holeRadius * (nearHole ? 0.15 : 0.55), y + bend * 0.3,
        right, y - bend * 0.55);
      ctx.stroke();
    }

    // Bright rim where the disk crosses in front of the void.
    const rim = ctx.createLinearGradient(0, diskY, width, diskY);
    rim.addColorStop(0, rgba(colors.deep, 0));
    rim.addColorStop(0.28, rgba(colors.main, 0.32));
    rim.addColorStop(0.54, rgba(colors.core, 0.92));
    rim.addColorStop(0.72, rgba(colors.glow, 0.54));
    rim.addColorStop(1, rgba(colors.deep, 0));
    ctx.strokeStyle = rim;
    ctx.lineWidth = 5 * scale;
    ctx.shadowBlur = 24 * scale;
    ctx.shadowColor = colors.main;
    ctx.beginPath();
    ctx.moveTo(0, diskY + 3 * scale);
    ctx.bezierCurveTo(width * 0.32, diskY - 5 * scale,
      holeX - holeRadius * 0.12, diskY - holeRadius * 0.20,
      width, diskY - 18 * scale);
    ctx.stroke();

    // A few distant turbulent strands above and below the main disk.
    for (let strand = 0; strand < 34; strand += 1) {
      const startY = diskY - holeRadius * (0.25 + strand * 0.035);
      ctx.strokeStyle = rgba(strand % 4 === 0 ? colors.glow : colors.deep,
        0.12 + (strand % 5) * 0.025);
      ctx.lineWidth = (0.6 + strand % 3 * 0.35) * scale;
      ctx.beginPath();
      ctx.moveTo(width * (0.02 + strand * 0.012), startY);
      ctx.bezierCurveTo(width * 0.28, startY - holeRadius * 0.4,
        holeX - holeRadius * 0.35, startY + holeRadius * 0.2,
        holeX + holeRadius * 0.45, diskY + (strand - 17) * scale * 2);
      ctx.stroke();
    }
    ctx.restore();

    // The event horizon stays nearly black and sits above the glowing disk.
    const voidGradient = ctx.createRadialGradient(holeX, holeY, holeRadius * 0.18,
      holeX, holeY, holeRadius * 1.10);
    voidGradient.addColorStop(0, "#000000");
    voidGradient.addColorStop(0.72, "#000000");
    voidGradient.addColorStop(0.90, rgba(colors.dark, 0.22));
    voidGradient.addColorStop(1, rgba(colors.deep, 0));
    ctx.fillStyle = voidGradient;
    ctx.beginPath();
    ctx.arc(holeX, holeY, holeRadius * 1.10, 0, TAU);
    ctx.fill();

    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (let i = 0; i < 160; i += 1) {
      const x = (i * 97.31 + Math.sin(time * 0.15 + i) * 22) % width;
      const y = (i * 43.17 + Math.cos(time * 0.20 + i * 2) * 16) % height;
      const nearDisk = Math.abs(y - diskY) < holeRadius * 1.15;
      if (!nearDisk) continue;
      ctx.fillStyle = rgba(i % 5 ? colors.particle : colors.glow,
        0.12 + 0.25 * (0.5 + 0.5 * Math.sin(time * 1.2 + i)));
      ctx.beginPath();
      ctx.arc(x, y, (0.35 + (i % 4) * 0.25) * scale, 0, TAU);
      ctx.fill();
    }
    ctx.restore();
  }

  function render(now) {
    if (!last) last = now;
    const delta = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (!paused && !reducedMotion.matches) elapsed += delta;
    const time = reducedMotion.matches ? elapsed : elapsed;
    const energy = 0.5 + 0.5 * Math.sin(time * 2.0);

    const yaw = time * 0.13;
    const pitch = 0.17 + Math.sin(time * 0.31) * 0.07;
    drawBackground();
    drawBeams(time, energy);
    for (const ring of rings) drawRing(ring, time, energy);
    drawFilaments(time, yaw, pitch, energy);
    drawMesh(time, yaw, pitch, energy);
    drawParticles(time, yaw, pitch, energy);
    drawCore(time, energy);
    requestAnimationFrame(render);
  }

  document.addEventListener("visibilitychange", () => {
    paused = document.hidden;
    if (!paused) last = performance.now();
  });
  window.addEventListener("resize", resize, { passive: true });
  resize();
  requestAnimationFrame(render);
})();
