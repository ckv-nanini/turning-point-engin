/**
 * OrbRenderer - Renders individual orbs at computed positions
 * 
 * Pure rendering component - receives position from MotionEngine.
 * No interaction handlers (Phase 3A scope).
 */
import React from 'react';

const ORB_SIZE = 24; // Base orb size in pixels

/**
 * Single Orb component
 */
export function Orb({ orb }) {
  const { position, color, tp, ring } = orb;
  
  // Ring-based size variation
  const sizeMultiplier = {
    core: 1.3,
    primary: 1.1,
    secondary: 1.0,
    edge: 0.85
  }[ring] || 1.0;
  
  const size = ORB_SIZE * sizeMultiplier;
  
  return (
    <div
      className="absolute rounded-full transition-colors duration-300"
      style={{
        width: size,
        height: size,
        left: position.x - size / 2,
        top: position.y - size / 2,
        backgroundColor: color,
        boxShadow: `0 0 ${size * 0.5}px ${color}40, 0 0 ${size}px ${color}20`,
        opacity: 0.9
      }}
      data-testid={`orb-${orb.id}`}
      data-ring={ring}
      data-tp-title={tp?.title}
    />
  );
}

/**
 * OrbRenderer - Renders all orbs
 */
export function OrbRenderer({ orbs }) {
  if (!orbs || orbs.length === 0) {
    return null;
  }
  
  return (
    <>
      {orbs.map(orb => (
        <Orb key={orb.id} orb={orb} />
      ))}
    </>
  );
}

/**
 * CenterDot - Fixed center source-of-truth dot (non-interactive)
 */
export function CenterDot({ x, y }) {
  const size = 16;
  
  return (
    <div
      className="absolute rounded-full bg-white"
      style={{
        width: size,
        height: size,
        left: x - size / 2,
        top: y - size / 2,
        boxShadow: '0 0 12px rgba(255,255,255,0.6), 0 0 24px rgba(255,255,255,0.3)'
      }}
      data-testid="center-dot"
    />
  );
}

/**
 * OrbitalRings - Visual guide rings (subtle)
 */
export function OrbitalRings({ centerX, centerY, rings }) {
  return (
    <>
      {Object.entries(rings).map(([name, config]) => (
        <div
          key={name}
          className="absolute rounded-full border border-zinc-800/30"
          style={{
            width: config.radius * 2,
            height: config.radius * 2,
            left: centerX - config.radius,
            top: centerY - config.radius
          }}
          data-testid={`ring-${name}`}
        />
      ))}
    </>
  );
}

export default OrbRenderer;
