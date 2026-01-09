/**
 * TitleTooltip - Simple tooltip showing TP title on hover/first-tap
 * Phase 5: Warm neutral styling
 */
import React from 'react';
import { getHaloStyle } from './theme';

export function TitleTooltip({ orb }) {
  if (!orb || !orb.position) return null;
  
  const { position, tp } = orb;
  const title = tp?.title || 'Untitled';
  
  // Get archetype color for accent
  const haloStyle = getHaloStyle(tp);
  const accentColor = haloStyle.color.replace(/[\d.]+\)$/, '0.8)');
  
  // Position tooltip above the orb
  const tooltipStyle = {
    left: position.x,
    top: position.y - 40,
    transform: 'translateX(-50%)',
  };
  
  return (
    <div
      className="absolute z-50 pointer-events-none"
      style={tooltipStyle}
      data-testid="title-tooltip"
    >
      <div 
        className="px-3 py-1.5 rounded-lg text-sm font-medium shadow-lg"
        style={{ 
          backgroundColor: 'rgba(30, 28, 24, 0.95)',
          color: 'rgba(230, 220, 200, 0.9)',
          borderLeft: `3px solid ${accentColor}`,
          maxWidth: '200px'
        }}
      >
        {title}
      </div>
      {/* Arrow */}
      <div 
        className="absolute left-1/2 -translate-x-1/2"
        style={{
          top: '100%',
          width: 0,
          height: 0,
          borderLeft: '6px solid transparent',
          borderRight: '6px solid transparent',
          borderTop: '6px solid rgba(30, 28, 24, 0.95)'
        }}
      />
    </div>
  );
}

export default TitleTooltip;
