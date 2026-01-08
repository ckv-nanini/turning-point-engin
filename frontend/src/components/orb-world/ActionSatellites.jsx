/**
 * ActionSatellites - Action buttons that orbit around a selected TP
 * 
 * Phase 3C: Exactly 3 satellites:
 * 1. Link ball → drag to another TP to create TP→TP link
 * 2. Interact ball → anchored textbox for interaction
 * 3. Suggest-next ball → calls suggest-next engine
 */
import React, { useState, useRef, useCallback, useEffect, useMemo } from 'react';

// Satellite configuration
const SATELLITE_CONFIG = {
  link: {
    icon: 'link',
    color: '#8b5cf6', // violet
    label: 'Link',
    angle: -60 // degrees from right
  },
  interact: {
    icon: 'chat',
    color: '#06b6d4', // cyan
    label: 'Interact',
    angle: 0
  },
  suggest: {
    icon: 'sparkle',
    color: '#fbbf24', // amber
    label: 'Suggest',
    angle: 60
  }
};

const SATELLITE_RADIUS = 50; // Distance from orb center
const SATELLITE_SIZE = 28;

function SatelliteIcon({ type }) {
  switch (type) {
    case 'link':
      return (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
        </svg>
      );
    case 'chat':
      return (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
        </svg>
      );
    case 'sparkle':
      return (
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" />
        </svg>
      );
    default:
      return null;
  }
}

function Satellite({ 
  type, 
  config, 
  orbPosition, 
  onAction,
  isDragging,
  onDragStart,
  disabled
}) {
  const angle = (config.angle * Math.PI) / 180;
  const x = orbPosition.x + SATELLITE_RADIUS * Math.cos(angle);
  const y = orbPosition.y + SATELLITE_RADIUS * Math.sin(angle);
  
  const handleClick = (e) => {
    e.stopPropagation();
    if (!disabled && type !== 'link') {
      onAction(type);
    }
  };
  
  const handleMouseDown = (e) => {
    e.stopPropagation();
    if (type === 'link' && onDragStart) {
      onDragStart(e);
    }
  };
  
  return (
    <div
      className={`absolute flex items-center justify-center rounded-full cursor-pointer transition-all duration-200 ${
        disabled ? 'opacity-50 cursor-not-allowed' : 'hover:scale-110'
      } ${isDragging && type === 'link' ? 'opacity-50' : ''}`}
      style={{
        width: SATELLITE_SIZE,
        height: SATELLITE_SIZE,
        left: x - SATELLITE_SIZE / 2,
        top: y - SATELLITE_SIZE / 2,
        backgroundColor: config.color,
        boxShadow: `0 0 8px ${config.color}60`,
        zIndex: 35
      }}
      onClick={handleClick}
      onMouseDown={handleMouseDown}
      onTouchStart={handleMouseDown}
      data-testid={`satellite-${type}`}
      title={config.label}
    >
      <div className="text-white">
        <SatelliteIcon type={config.icon} />
      </div>
    </div>
  );
}

function InteractTextbox({ orbPosition, onSubmit, onClose }) {
  const [text, setText] = useState('');
  const inputRef = useRef(null);
  
  useEffect(() => {
    inputRef.current?.focus();
  }, []);
  
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (text.trim()) {
        onSubmit(text.trim());
        setText('');
      }
    } else if (e.key === 'Escape') {
      onClose();
    }
  };
  
  return (
    <div
      className="absolute z-40"
      style={{
        left: orbPosition.x + 60,
        top: orbPosition.y - 20,
      }}
      onClick={(e) => e.stopPropagation()}
    >
      <div className="bg-zinc-800 rounded-lg p-2 shadow-lg border border-zinc-700">
        <textarea
          ref={inputRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Enter interaction..."
          className="w-48 h-20 bg-zinc-900 text-zinc-100 text-sm rounded px-2 py-1 resize-none focus:outline-none focus:ring-1 focus:ring-cyan-500"
          data-testid="interact-textbox"
        />
        <div className="flex justify-between items-center mt-1">
          <span className="text-xs text-zinc-500">Enter to submit</span>
          <button
            onClick={onClose}
            className="text-xs text-zinc-400 hover:text-zinc-200"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}

export function ActionSatellites({
  orb,
  caseId,
  artifactId,
  token,
  allOrbs,
  onSuggestNext,
  onLogEvent,
  isDemo = false
}) {
  const [showInteract, setShowInteract] = useState(false);
  const [isLinkDragging, setIsLinkDragging] = useState(false);
  const [linkDragPosition, setLinkDragPosition] = useState(null);
  const [linkedTpIds, setLinkedTpIds] = useState(new Set());
  const [feedback, setFeedback] = useState(null);
  
  // Memoize orbPosition to prevent unnecessary re-renders
  const orbPosition = useMemo(() => orb?.position || { x: 0, y: 0 }, [orb?.position?.x, orb?.position?.y]);
  const orbId = orb?.id;
  
  // Find orb under drag point
  const findOrbUnderPoint = useCallback((x, y) => {
    for (const o of allOrbs) {
      if (o.id === orbId) continue; // Skip self
      const dx = x - o.position.x;
      const dy = y - o.position.y;
      const distance = Math.sqrt(dx * dx + dy * dy);
      if (distance < 20) {
        return o;
      }
    }
    return null;
  }, [allOrbs, orbId]);
  
  // Handle link drag
  const handleLinkDragStart = useCallback((e) => {
    e.preventDefault();
    setIsLinkDragging(true);
    setLinkDragPosition(orbPosition);
  }, [orbPosition]);
  
  const handleLinkDragMove = useCallback((e) => {
    if (!isLinkDragging) return;
    
    const clientX = e.clientX || e.touches?.[0]?.clientX;
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    
    // Get container position
    const container = document.querySelector('[data-testid^="orb-world"]');
    if (container) {
      const rect = container.getBoundingClientRect();
      setLinkDragPosition({
        x: clientX - rect.left,
        y: clientY - rect.top
      });
    }
  }, [isLinkDragging]);
  
  const handleLinkDragEnd = useCallback(async () => {
    if (!isLinkDragging || !linkDragPosition) {
      setIsLinkDragging(false);
      return;
    }
    
    const targetOrb = findOrbUnderPoint(linkDragPosition.x, linkDragPosition.y);
    
    if (targetOrb) {
      if (linkedTpIds.has(targetOrb.id)) {
        setFeedback({ type: 'duplicate' });
      } else if (isDemo) {
        setLinkedTpIds(prev => new Set([...prev, targetOrb.id]));
        setFeedback({ type: 'success', label: 'TP→TP linked' });
        onLogEvent('tp_tp_linked', { from_tp: orbId, to_tp: targetOrb.id });
      } else if (token) {
        // Log case_event for TP→TP link
        onLogEvent('tp_tp_linked', { from_tp: orbId, to_tp: targetOrb.id });
        setLinkedTpIds(prev => new Set([...prev, targetOrb.id]));
        setFeedback({ type: 'success', label: 'TP→TP linked' });
      } else {
        setFeedback({ type: 'error', message: 'Setup Required' });
      }
      
      setTimeout(() => setFeedback(null), 1500);
    }
    
    setIsLinkDragging(false);
    setLinkDragPosition(null);
  }, [isLinkDragging, linkDragPosition, findOrbUnderPoint, linkedTpIds, isDemo, token, orbId, onLogEvent]);
  
  // Global drag listeners
  useEffect(() => {
    if (isLinkDragging) {
      window.addEventListener('mousemove', handleLinkDragMove);
      window.addEventListener('mouseup', handleLinkDragEnd);
      window.addEventListener('touchmove', handleLinkDragMove);
      window.addEventListener('touchend', handleLinkDragEnd);
      
      return () => {
        window.removeEventListener('mousemove', handleLinkDragMove);
        window.removeEventListener('mouseup', handleLinkDragEnd);
        window.removeEventListener('touchmove', handleLinkDragMove);
        window.removeEventListener('touchend', handleLinkDragEnd);
      };
    }
  }, [isLinkDragging, handleLinkDragMove, handleLinkDragEnd]);
  
  // Handle interaction submit
  const handleInteractSubmit = useCallback(async (text) => {
    if (isDemo) {
      console.log('Demo interaction:', text);
      setFeedback({ type: 'success', label: 'Interaction logged' });
    } else if (token && caseId) {
      onLogEvent('tp_interaction_submitted', { 
        turning_point_id: orbId, 
        raw_text: text 
      }, orbId);
      setFeedback({ type: 'success', label: 'Interaction logged' });
    } else {
      setFeedback({ type: 'error', message: 'Setup Required' });
    }
    
    setShowInteract(false);
    setTimeout(() => setFeedback(null), 1500);
  }, [isDemo, token, caseId, orbId, onLogEvent]);
  
  // Handle satellite action
  const handleAction = useCallback((type) => {
    switch (type) {
      case 'interact':
        setShowInteract(true);
        break;
      case 'suggest':
        onSuggestNext();
        break;
      default:
        break;
    }
  }, [onSuggestNext]);
  
  if (!orb) return null;
  
  const hoveredOrb = isLinkDragging && linkDragPosition 
    ? findOrbUnderPoint(linkDragPosition.x, linkDragPosition.y)
    : null;
  
  return (
    <>
      {/* Satellites */}
      {Object.entries(SATELLITE_CONFIG).map(([type, config]) => (
        <Satellite
          key={type}
          type={type}
          config={config}
          orbPosition={orbPosition}
          onAction={handleAction}
          isDragging={isLinkDragging && type === 'link'}
          onDragStart={type === 'link' ? handleLinkDragStart : undefined}
          disabled={!token && !isDemo}
        />
      ))}
      
      {/* Link drag line */}
      {isLinkDragging && linkDragPosition && (
        <svg className="absolute inset-0 pointer-events-none" style={{ zIndex: 99 }}>
          <line
            x1={orbPosition.x}
            y1={orbPosition.y}
            x2={linkDragPosition.x}
            y2={linkDragPosition.y}
            stroke="#8b5cf6"
            strokeWidth="2"
            strokeDasharray="4 4"
          />
        </svg>
      )}
      
      {/* Hover indicator during link drag */}
      {hoveredOrb && (
        <div
          className="absolute pointer-events-none"
          style={{
            left: hoveredOrb.position.x - 20,
            top: hoveredOrb.position.y - 20,
            width: 40,
            height: 40,
            border: linkedTpIds.has(hoveredOrb.id)
              ? '2px dashed #ef4444'
              : '2px dashed #8b5cf6',
            borderRadius: '50%',
            zIndex: 98
          }}
        />
      )}
      
      {/* Interact textbox */}
      {showInteract && (
        <InteractTextbox
          orbPosition={orbPosition}
          onSubmit={handleInteractSubmit}
          onClose={() => setShowInteract(false)}
        />
      )}
      
      {/* Feedback toast */}
      {feedback && (
        <div
          className="absolute left-1/2 top-4 -translate-x-1/2 z-50"
        >
          <div className={`px-3 py-1.5 rounded text-sm font-medium shadow-lg ${
            feedback.type === 'success'
              ? 'bg-emerald-900/90 text-emerald-200'
              : feedback.type === 'duplicate'
              ? 'bg-amber-900/90 text-amber-200'
              : 'bg-red-900/90 text-red-200'
          }`}>
            {feedback.type === 'success' && `✓ ${feedback.label}`}
            {feedback.type === 'duplicate' && '⚠ Already linked'}
            {feedback.type === 'error' && (feedback.message || 'Error')}
          </div>
        </div>
      )}
    </>
  );
}

export default ActionSatellites;
