/**
 * TitleTooltip - Simple tooltip showing TP title on hover/first-tap
 */
import React from 'react';

export function TitleTooltip({ orb }) {
  if (!orb || !orb.position) return null;
  
  const { position, tp, color } = orb;
  const title = tp?.title || 'Untitled';
  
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
        className="px-3 py-1.5 rounded-lg text-sm font-medium text-white shadow-lg"
        style={{ 
          backgroundColor: 'rgba(24, 24, 27, 0.95)',
          borderLeft: `3px solid ${color}`,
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
          borderTop: '6px solid rgba(24, 24, 27, 0.95)'
        }}
      />
    </div>
  );
}

export default TitleTooltip;
