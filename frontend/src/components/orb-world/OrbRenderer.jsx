/**
 * OrbRenderer - Renders individual orbs at computed positions
 * 
 * Phase 3A: Pure rendering
 * Phase 3B: Interaction support (hover, click)
 * Phase 5: Visual encoding (halo tint by archetype, intensity by confidence)
 */
import React, { useCallback, useMemo } from 'react';
import {
  ORB_BASE,
  SELECTION,
  VISITED_MARKER,
  CASE_ACCENT,
  SUGGESTION_HIGHLIGHT,
  ORBITAL_RINGS,
  CENTER_DOT,
  getHaloStyle
} from './theme';

/**
 * Single Orb component with Phase 5 visual encoding
 */
export function Orb({ 
  orb, 
  isSelected, 
  isHovered, 
  isHighlighted,
  highlightRank,
  isVisited,
  hasCaseLink,
  onHover, 
  onClick 
}) {
  const { position, tp, ring, id } = orb;
  
  // Ring-based size variation
  const sizeMultiplier = ORB_BASE.sizeMultipliers[ring] || 1.0;
  const size = ORB_BASE.size * sizeMultiplier;
  
  // Get halo style from theme (archetype + confidence encoding)
  const haloStyle = useMemo(() => getHaloStyle(tp), [tp]);
  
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
  const scale = isSelected ? SELECTION.scale : (isHovered && !isSelected ? 1.1 : 1);
  
  // Build box-shadow layers
  const shadowLayers = [];
  
  // Archetype halo (tint) + Confidence (intensity)
  shadowLayers.push(
    `0 0 ${haloStyle.blur}px ${haloStyle.spread}px ${haloStyle.color.replace('0.6', String(haloStyle.opacity))}`
  );
  
  // Selection ring
  if (isSelected) {
    shadowLayers.push(
      `0 0 0 ${SELECTION.ring.width}px ${SELECTION.ring.color}`,
      `0 0 ${SELECTION.ring.blur}px ${SELECTION.ring.color}`
    );
  }
  
  // Suggestion highlight (subtle pulse effect via opacity)
  if (isHighlighted) {
    shadowLayers.push(
      `0 0 20px 6px ${SUGGESTION_HIGHLIGHT.pulseColor}`
    );
  }
  
  return (
    <div
      className="absolute rounded-full cursor-pointer transition-all duration-200"
      style={{
        width: size,
        height: size,
        left: position.x - size / 2,
        top: position.y - size / 2,
        backgroundColor: ORB_BASE.fill,
        border: `1px solid ${ORB_BASE.border}`,
        boxShadow: shadowLayers.join(', '),
        opacity: isSelected ? 1 : 0.95,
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
    >
      {/* Visited marker (inner dot) */}
      {VISITED_MARKER.enabled && isVisited && (
        <div
          className="absolute rounded-full"
          style={{
            width: VISITED_MARKER.size,
            height: VISITED_MARKER.size,
            top: '50%',
            left: '50%',
            transform: 'translate(-50%, -50%)',
            backgroundColor: VISITED_MARKER.color
          }}
        />
      )}
      
      {/* Case-applied badge (perimeter dot) */}
      {hasCaseLink && (
        <div
          className="absolute rounded-full"
          style={{
            width: CASE_ACCENT.badgeSize,
            height: CASE_ACCENT.badgeSize,
            top: -2,
            right: -2,
            backgroundColor: CASE_ACCENT.color,
            boxShadow: `0 0 4px ${CASE_ACCENT.color}`
          }}
        />
      )}
      
      {/* Suggestion rank badge */}
      {isHighlighted && highlightRank && (
        <div
          className="absolute flex items-center justify-center text-xs font-medium"
          style={{
            width: SUGGESTION_HIGHLIGHT.rankBadge.size,
            height: SUGGESTION_HIGHLIGHT.rankBadge.size,
            top: -SUGGESTION_HIGHLIGHT.rankBadge.size / 2 - 2,
            left: '50%',
            transform: 'translateX(-50%)',
            backgroundColor: SUGGESTION_HIGHLIGHT.rankBadge.bg,
            color: SUGGESTION_HIGHLIGHT.rankBadge.text,
            borderRadius: '50%',
            zIndex: 25
          }}
        >
          {highlightRank}
        </div>
      )}
    </div>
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
  highlightRanks = {},
  visitedIds = new Set(),
  linkedCaseIds = new Set(),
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
          highlightRank={highlightRanks[orb.id]}
          isVisited={visitedIds.has(orb.id)}
          hasCaseLink={linkedCaseIds.has(orb.id)}
          onHover={onHover}
          onClick={onClick}
        />
      ))}
    </>
  );
}

/**
 * CenterDot - Fixed center source-of-truth dot (non-interactive)
 * Phase 5: Near-black with subtle breathing radial halo
 */
export function CenterDot({ x, y }) {
  const size = CENTER_DOT.size;
  const haloSize = CENTER_DOT.halo.size;
  
  return (
    <>
      {/* Breathing halo */}
      <div
        className="absolute rounded-full pointer-events-none"
        style={{
          width: haloSize,
          height: haloSize,
          left: x - haloSize / 2,
          top: y - haloSize / 2,
          background: `radial-gradient(circle, ${CENTER_DOT.halo.color} 0%, transparent 70%)`,
          animation: 'centerBreathing 12s ease-in-out infinite',
          zIndex: 4
        }}
        data-testid="center-halo"
      />
      
      {/* Center dot */}
      <div
        className="absolute rounded-full"
        style={{
          width: size,
          height: size,
          left: x - size / 2,
          top: y - size / 2,
          backgroundColor: CENTER_DOT.color,
          boxShadow: `0 0 6px rgba(180, 160, 130, 0.2)`,
          zIndex: 5
        }}
        data-testid="center-dot"
      />
    </>
  );
}

/**
 * OrbitalRings - Visual guide rings (subtle)
 * Phase 5: Warm muted color
 */
export function OrbitalRings({ centerX, centerY, rings }) {
  return (
    <>
      {Object.entries(rings).map(([name, config]) => (
        <div
          key={name}
          className="absolute rounded-full pointer-events-none"
          style={{
            width: config.radius * 2,
            height: config.radius * 2,
            left: centerX - config.radius,
            top: centerY - config.radius,
            border: `${ORBITAL_RINGS.width}px solid ${ORBITAL_RINGS.color}`,
            zIndex: 1
          }}
          data-testid={`ring-${name}`}
        />
      ))}
    </>
  );
}

export default OrbRenderer;
