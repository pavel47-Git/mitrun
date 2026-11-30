/**
 * Gerbe de confettis aux couleurs MITRUN, depuis un élément de la page.
 * Rien n'est animé si le système demande des animations réduites.
 */

import { reducedMotion } from "./motion.js";

const COLORS = ["#b8ff4f", "#f4f6f2", "#0b0f06", "#ff9f1c", "#8fd0ff"];

export function burst(origin, count = 70) {
  if (reducedMotion.matches || !origin) return;
  const rect = origin.getBoundingClientRect();
  const canvas = document.createElement("canvas");
  canvas.className = "confetti-canvas";
  const ratio = window.devicePixelRatio || 1;
  canvas.width = window.innerWidth * ratio;
  canvas.height = window.innerHeight * ratio;
  canvas.style.width = `${window.innerWidth}px`;
  canvas.style.height = `${window.innerHeight}px`;
  document.body.appendChild(canvas);
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);

  const x0 = rect.left + rect.width / 2;
  const y0 = rect.top + rect.height / 2;
  const pieces = Array.from({ length: count }, () => {
    const angle = -Math.PI / 2 + (Math.random() - 0.5) * Math.PI * 1.1;
    const speed = 6 + Math.random() * 7;
    return {
      x: x0,
      y: y0,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed,
      size: 5 + Math.random() * 6,
      rotation: Math.random() * Math.PI,
      spin: (Math.random() - 0.5) * 0.4,
      color: COLORS[Math.floor(Math.random() * COLORS.length)],
      round: Math.random() < 0.3,
    };
  });

  const start = performance.now();
  const duration = 1500;
  const frame = (now) => {
    const elapsed = now - start;
    context.clearRect(0, 0, window.innerWidth, window.innerHeight);
    const fade = Math.max(0, 1 - elapsed / duration);
    pieces.forEach((piece) => {
      piece.vy += 0.32;
      piece.vx *= 0.985;
      piece.x += piece.vx;
      piece.y += piece.vy;
      piece.rotation += piece.spin;
      context.save();
      context.globalAlpha = fade;
      context.translate(piece.x, piece.y);
      context.rotate(piece.rotation);
      context.fillStyle = piece.color;
      if (piece.round) {
        context.beginPath();
        context.arc(0, 0, piece.size / 2, 0, Math.PI * 2);
        context.fill();
      } else {
        context.fillRect(-piece.size / 2, -piece.size / 4, piece.size, piece.size / 2);
      }
      context.restore();
    });
    if (elapsed < duration) window.requestAnimationFrame(frame);
    else canvas.remove();
  };
  window.requestAnimationFrame(frame);
}
