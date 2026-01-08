/**
 * OrbRenderer - Renders individual orbs at computed positions
 * 
 * Phase 3A: Pure rendering
 * Phase 3B: Interaction support (hover, click)
 */
import React, { useCallback } from 'react';

const ORB_SIZE = 24; // Base orb size in pixels

/**
 * Single Orb component with interaction support
 */
export function Orb({ 
  orb, 
  isSelected, 
  isHovered, 
  isHighlighted,
  onHover, 
  onClick 
}) {
  const { position, color, tp, ring, id } = orb;
  
  // Ring-based size variation
  const sizeMultiplier = {
    core: 1.3,
    primary: 1.1,
    secondary: 1.0,
    edge: 0.85
  }[ring] || 1.0;
  
  const size = ORB_SIZE * sizeMultiplier;
  
  // Detect mobile via touch capability
  const isMobile = 'ontouchstart' in window;
  
  const handleMouseEnter = useCallback(() => {
    if (!isMobile && onHover) {
      onHover(id);
    }
  }, [id, onHover, isMobile]);
  
  const handleMouseLeave = useCallback(() => {
    if (!isMobile && onHover) {
      onHover(null);
    }
  }, [onHover, isMobile]);
  
  const handleClick = useCallback((e) => {
    e.stopPropagation();
    if (onClick) {
      onClick(id, isMobile);
    }
  }, [id, onClick, isMobile]);
  
  // Visual states
  const selectedScale = isSelected ? 1.3 : 1;
  const hoveredScale = isHovered && !isSelected ? 1.15 : 1;
  const scale = selectedScale * hoveredScale;
  
  // Highlight glow for suggestions
  const highlightGlow = isHighlighted 
    ? '0 0 20px #fbbf24, 0 0 40px #fbbf2480' 
    : '';
  
  // Selection ring
  const selectionRing = isSelected 
    ? `0 0 0 3px ${color}, 0 0 16px ${color}` 
    : '';
  
  return (
    <div
      className="absolute rounded-full cursor-pointer transition-all duration-200"
      style={{
        width: size,
        height: size,
        left: position.x - size / 2,
        top: position.y - size / 2,
        backgroundColor: color,
        boxShadow: [
          `0 0 ${size * 0.5}px ${color}40`,
          `0 0 ${size}px ${color}20`,
          selectionRing,
          highlightGlow
        ].filter(Boolean).join(', '),
        opacity: isSelected ? 1 : 0.9,
        transform: `scale(${scale})`,
        zIndex: isSelected ? 20 : isHovered ? 15 : 10
      }}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      onClick={handleClick}
      data-testid={`orb-${id}`}
      data-ring={ring}
      data-tp-title={tp?.title}
      data-selected={isSelected}
    />
  );
}

/**
 * OrbRenderer - Renders all orbs with interaction support
 */
export function OrbRenderer({ 
  orbs, 
  selectedId, 
  hoveredId, 
  highlightedIds = [],
  onHover, 
  onClick 
}) {
  if (!orbs || orbs.length === 0) {
    return null;
  }
  
  return (
    <>
      {orbs.map(orb => (
        <Orb 
          key={orb.id} 
          orb={orb}
          isSelected={orb.id === selectedId}
          isHovered={orb.id === hoveredId}
          isHighlighted={highlightedIds.includes(orb.id)}
          onHover={onHover}
          onClick={onClick}
        />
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
        boxShadow: '0 0 12px rgba(255,255,255,0.6), 0 0 24px rgba(255,255,255,0.3)',
        zIndex: 5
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
            top: centerY - config.radius,
            zIndex: 1
          }}
          data-testid={`ring-${name}`}
        />
      ))}
    </>
  );
}

export default OrbRenderer;
