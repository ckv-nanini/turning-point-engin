/**
 * OrbRenderer - Renders individual orbs at computed positions
 * 
 * Phase 3A: Pure rendering
 * Phase 3B: Interaction support (hover, click)
 * Phase 5: Visual encoding (halo tint by archetype, intensity by confidence)
 * Phase 6: Semantic zoom + motion timing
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
import { MOTION_TIMING, MOTION_EASING } from './motion';
import { ZOOM_LEVEL, ZOOM_CONFIG } from './ZoomController';

/**
 * Single Orb component with Phase 5 visual encoding + Phase 6 zoom support
 */
export function Orb({ 
  orb, 
  isSelected, 
  isHovered, 
  isHighlighted,
  highlightRank,
  isVisited,
  hasCaseLink,
  isNeighbor,
  zoomLevel = ZOOM_LEVEL.EXPLORE,
  onHover, 
  onClick 
}) {
  const { position, tp, ring, id } = orb;
  const zoomConfig = ZOOM_CONFIG[zoomLevel];
  
  // Ring-based size variation
  const sizeMultiplier = ORB_BASE.sizeMultipliers[ring] || 1.0;
  const baseSize = ORB_BASE.size * sizeMultiplier;
  
  // Phase 6: Apply zoom-based scaling
  let scale = zoomConfig.orbScale;
  if (isSelected) {
    scale = zoomConfig.selectedScale || SELECTION.scale;
  } else if (isHovered && !isSelected) {
    scale = zoomConfig.orbScale * 1.1;
  }
  
  const size = baseSize;
  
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
  
  // Phase 6: Calculate opacity based on zoom level
  let opacity = zoomConfig.unselectedOpacity;
  if (isSelected) {
    opacity = 1;
  } else if (zoomLevel >= ZOOM_LEVEL.INSPECT) {
    // Apply neighbor dimming at inspect+ levels
    if (isNeighbor) {
      opacity = zoomConfig.unselectedOpacity - (zoomConfig.neighborDim * 0.3);
    } else if (zoomConfig.unrelatedHidden) {
      opacity = zoomConfig.unselectedOpacity;
    }
  }
  
  // Build box-shadow layers - Phase 6: respect glowEnabled
  const shadowLayers = [];
  
  // Archetype halo (tint) + Confidence (intensity) - only if halos enabled
  if (zoomConfig.showHalos && zoomConfig.glowEnabled) {
    shadowLayers.push(
      `0 0 ${haloStyle.blur}px ${haloStyle.spread}px ${haloStyle.color.replace('0.6', String(haloStyle.opacity))}`
    );
  }
  
  // Selection ring
  if (isSelected) {
    shadowLayers.push(
      `0 0 0 ${SELECTION.ring.width}px ${SELECTION.ring.color}`,
      `0 0 ${SELECTION.ring.blur}px ${SELECTION.ring.color}`
    );
  }
  
  // Suggestion highlight (subtle pulse effect via opacity)
  if (isHighlighted && zoomConfig.glowEnabled) {
    shadowLayers.push(
      `0 0 20px 6px ${SUGGESTION_HIGHLIGHT.pulseColor}`
    );
  }
  
  // Phase 6: Motion timing for transitions
  const transitionDuration = isSelected ? MOTION_TIMING.selectionFocus : MOTION_TIMING.micro;
  
  return (
    <div
      className="absolute rounded-full cursor-pointer"
      style={{
        width: size,
        height: size,
        left: position.x - size / 2,
        top: position.y - size / 2,
        backgroundColor: ORB_BASE.fill,
        border: `1px solid ${ORB_BASE.border}`,
        boxShadow: shadowLayers.length > 0 ? shadowLayers.join(', ') : 'none',
        opacity,
        transform: `scale(${scale})`,
        zIndex: isSelected ? 20 : isHovered ? 15 : 10,
        transition: `transform ${transitionDuration}ms ${MOTION_EASING.gentle}, opacity ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}, box-shadow ${MOTION_TIMING.micro}ms ${MOTION_EASING.default}`
      }}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      onClick={handleClick}
      data-testid={`orb-${id}`}
      data-ring={ring}
      data-tp-title={tp?.title}
      data-selected={isSelected}
      data-zoom-level={zoomLevel}
    >
      {/* Visited marker (inner dot) - Phase 6: respect badges visibility */}
      {VISITED_MARKER.enabled && isVisited && zoomConfig.showBadges && (
        <div
          className="absolute rounded-full"
          style={{
            width: VISITED_MARKER.size,
            height: VISITED_MARKER.size,
            top: '50%',
            left: '50%',
            transform: 'translate(-50%, -50%)',
            backgroundColor: VISITED_MARKER.color,
            transition: `opacity ${MOTION_TIMING.medium}ms ${MOTION_EASING.gentle}`
          }}
        />
      )}
      
      {/* Case-applied badge (perimeter dot) - Phase 6: respect badges visibility */}
      {hasCaseLink && zoomConfig.showBadges && (
        <div
          className="absolute rounded-full"
          style={{
            width: CASE_ACCENT.badgeSize,
            height: CASE_ACCENT.badgeSize,
            top: -2,
            right: -2,
            backgroundColor: CASE_ACCENT.color,
            boxShadow: zoomConfig.glowEnabled ? `0 0 4px ${CASE_ACCENT.color}` : 'none',
            transition: `opacity ${MOTION_TIMING.medium}ms ${MOTION_EASING.gentle}`
          }}
        />
      )}
      
      {/* Suggestion rank badge - Phase 6: respect visibility */}
      {isHighlighted && highlightRank && zoomConfig.showBadges && (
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
 * Phase 6: Added zoom level support
 */
export function OrbRenderer({ 
  orbs, 
  selectedId, 
  hoveredId, 
  highlightedIds = [],
  highlightRanks = {},
  visitedIds = new Set(),
  linkedCaseIds = new Set(),
  neighborIds = new Set(),
  zoomLevel = ZOOM_LEVEL.EXPLORE,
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
          isNeighbor={neighborIds.has(orb.id)}
          zoomLevel={zoomLevel}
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
 * Phase 6: Zoom-based opacity
 */
export function CenterDot({ x, y, zoomLevel = ZOOM_LEVEL.EXPLORE }) {
  const size = CENTER_DOT.size;
  const haloSize = CENTER_DOT.halo.size;
  const zoomConfig = ZOOM_CONFIG[zoomLevel];
  
  return (
    <>
      {/* Breathing halo - Phase 6: respect showCenterHalo */}
      {zoomConfig.showCenterHalo && (
        <div
          className="absolute rounded-full pointer-events-none"
          style={{
            width: haloSize,
            height: haloSize,
            left: x - haloSize / 2,
            top: y - haloSize / 2,
            background: `radial-gradient(circle, ${CENTER_DOT.halo.color} 0%, transparent 70%)`,
            animation: 'centerBreathing 12s ease-in-out infinite',
            opacity: zoomConfig.centerDotOpacity,
            transition: `opacity ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}`,
            zIndex: 4
          }}
          data-testid="center-halo"
        />
      )}
      
      {/* Center dot */}
      <div
        className="absolute rounded-full"
        style={{
          width: size,
          height: size,
          left: x - size / 2,
          top: y - size / 2,
          backgroundColor: CENTER_DOT.color,
          boxShadow: zoomConfig.glowEnabled !== false ? `0 0 6px rgba(180, 160, 130, 0.2)` : 'none',
          opacity: zoomConfig.centerDotOpacity,
          transition: `opacity ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}`,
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
 * Phase 6: Fade based on zoom
 */
export function OrbitalRings({ centerX, centerY, rings, zoomLevel = ZOOM_LEVEL.EXPLORE }) {
  const zoomConfig = ZOOM_CONFIG[zoomLevel];
  // Rings fade at higher zoom levels
  const ringOpacity = zoomLevel === ZOOM_LEVEL.FOCUS ? 0.3 : 1;
  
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
            opacity: ringOpacity,
            transition: `opacity ${MOTION_TIMING.zoomTransition}ms ${MOTION_EASING.gentle}`,
            zIndex: 1
          }}
          data-testid={`ring-${name}`}
        />
      ))}
    </>
  );
}

export default OrbRenderer;
