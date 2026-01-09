/**
 * BottomSheet - Canonical bottom sheet with 3 states
 * 
 * Phase 4A: Bottom Sheet UI
 * Phase 4B: Expand + Apply integration
 * 
 * States:
 * - Hidden: Sheet not visible
 * - Peek: Shows header + core fields, partial height
 * - Expanded: Full height, all equalized TP fields OR expanded explanation
 * 
 * Interactions:
 * - Drag handle to expand/collapse
 * - Escape key collapses to Hidden (desktop)
 * - Expand button triggers LLM expansion (Phase 4B)
 */
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { ApplyPanel } from './ApplyPanel';

const API_URL = process.env.REACT_APP_BACKEND_URL;

// Sheet states
export const SHEET_STATE = {
  HIDDEN: 'hidden',
  PEEK: 'peek',
  EXPANDED: 'expanded'
};

// Height configurations (in pixels or viewport units)
const SHEET_HEIGHTS = {
  hidden: 0,
  peek: 280,      // Shows header + core claim + partial content
  expanded: '85vh' // Full expanded view
};

const CONFIDENCE_COLORS = {
  high: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/30',
  medium: 'text-amber-400 bg-amber-400/10 border-amber-400/30',
  low: 'text-zinc-400 bg-zinc-400/10 border-zinc-400/30'
};

const CENTRALITY_COLORS = {
  core: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/30',
  primary: 'text-cyan-400 bg-cyan-400/10 border-cyan-400/30',
  secondary: 'text-violet-400 bg-violet-400/10 border-violet-400/30',
  edge: 'text-zinc-400 bg-zinc-400/10 border-zinc-400/30'
};

function Badge({ label, value, colorMap }) {
  const colorClass = colorMap[value] || 'text-zinc-400 bg-zinc-400/10 border-zinc-400/30';
  return (
    <span className={`px-2 py-0.5 rounded border text-xs font-medium ${colorClass}`}>
      {label}: {value}
    </span>
  );
}

function FieldSection({ label, children, color = 'text-zinc-300' }) {
  return (
    <div className="mb-4">
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
        {label}
      </h4>
      <div className={color}>
        {children}
      </div>
    </div>
  );
}

function FieldList({ items, color = 'text-zinc-300' }) {
  if (!items || items.length === 0) return <span className="text-zinc-600 text-sm italic">None specified</span>;
  
  return (
    <ul className="space-y-1">
      {items.map((item, i) => (
        <li key={i} className={`text-sm ${color} flex items-start gap-2`}>
          <span className="text-zinc-600 mt-0.5">•</span>
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * TPContent - Renders equalized TP fields for both Peek and Expanded states
 */
function TPContent({ tp, state, expandedContent }) {
  if (!tp) return null;
  
  const {
    title,
    confidence_band,
    centrality_band,
    core_claim,
    mechanism_vector,
    conditions,
    signals,
    actions,
    contraindications
  } = tp;
  
  const isPeek = state === SHEET_STATE.PEEK;
  const hasExpanded = expandedContent && expandedContent.explanation;
  
  return (
    <div className="px-4 pb-4">
      {/* Header - Always visible */}
      <div className="mb-4">
        <h3 className="text-lg font-semibold text-zinc-100 mb-2">
          {title || 'Untitled Turning Point'}
        </h3>
        <div className="flex gap-2 flex-wrap">
          <Badge label="confidence" value={confidence_band || 'low'} colorMap={CONFIDENCE_COLORS} />
          <Badge label="centrality" value={centrality_band || 'edge'} colorMap={CENTRALITY_COLORS} />
          {hasExpanded && (
            <span className="px-2 py-0.5 rounded border text-xs font-medium text-violet-400 bg-violet-400/10 border-violet-400/30">
              expanded
            </span>
          )}
        </div>
      </div>
      
      {/* Core Claim - Always visible */}
      <FieldSection label="Core Claim">
        <p className="text-sm text-zinc-200 leading-relaxed">
          {core_claim || <span className="text-zinc-600 italic">No core claim specified</span>}
        </p>
      </FieldSection>
      
      {/* Peek state shows truncated content hint */}
      {isPeek && (
        <div className="text-xs text-zinc-500 text-center py-2 border-t border-zinc-800">
          Drag up or tap expand for full details
        </div>
      )}
      
      {/* LLM-generated expanded content (Phase 4B) */}
      {!isPeek && hasExpanded && (
        <>
          <FieldSection label="Expanded Explanation" color="text-violet-300">
            <p className="text-sm text-violet-200 leading-relaxed whitespace-pre-wrap">
              {expandedContent.explanation}
            </p>
          </FieldSection>
          
          {expandedContent.key_insights && expandedContent.key_insights.length > 0 && (
            <FieldSection label="Key Insights" color="text-emerald-300">
              <FieldList items={expandedContent.key_insights} color="text-emerald-300" />
            </FieldSection>
          )}
          
          {expandedContent.provenance_summary && (
            <div className="mb-4 p-2 bg-zinc-800/50 rounded text-xs text-zinc-500">
              📚 {expandedContent.provenance_summary}
            </div>
          )}
        </>
      )}
      
      {/* Expanded state shows all fields (when no LLM expansion yet) */}
      {!isPeek && !hasExpanded && (
        <>
          <FieldSection label="Mechanism Vector" color="text-cyan-300">
            <FieldList items={mechanism_vector} color="text-cyan-300" />
          </FieldSection>
          
          <FieldSection label="Conditions">
            <FieldList items={conditions} />
          </FieldSection>
          
          <FieldSection label="Signals" color="text-emerald-300">
            <FieldList items={signals} color="text-emerald-300" />
          </FieldSection>
          
          <FieldSection label="Actions" color="text-amber-300">
            <FieldList items={actions} color="text-amber-300" />
          </FieldSection>
          
          <FieldSection label="Contraindications" color="text-red-300">
            <FieldList items={contraindications} color="text-red-300" />
          </FieldSection>
        </>
      )}
    </div>
  );
}

/**
 * BottomSheet Component
 */
export function BottomSheet({
  tp,
  caseId,
  artifactId,
  token,
  state = SHEET_STATE.HIDDEN,
  onStateChange,
  onClose,
  onApplyComplete,
  onExpandComplete,
  isDemo = false
}) {
  const sheetRef = useRef(null);
  const dragStartRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [dragOffset, setDragOffset] = useState(0);
  
  // Phase 4B: Expand + Apply state
  const [expandedContent, setExpandedContent] = useState(null);
  const [isExpanding, setIsExpanding] = useState(false);
  const [expandError, setExpandError] = useState(null);
  const [showApplyPanel, setShowApplyPanel] = useState(false);
  
  // Reset expanded content when TP changes
  useEffect(() => {
    setExpandedContent(null);
    setExpandError(null);
    setShowApplyPanel(false);
  }, [tp?.id]);
  
  // Calculate current height based on state
  const getHeight = useCallback(() => {
    if (state === SHEET_STATE.HIDDEN) return 0;
    if (state === SHEET_STATE.PEEK) return SHEET_HEIGHTS.peek;
    return SHEET_HEIGHTS.expanded;
  }, [state]);
  
  // Handle Escape key to collapse
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && state !== SHEET_STATE.HIDDEN) {
        onStateChange(SHEET_STATE.HIDDEN);
        if (onClose) onClose();
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [state, onStateChange, onClose]);
  
  // Drag handlers
  const handleDragStart = useCallback((e) => {
    e.preventDefault();
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    dragStartRef.current = { y: clientY, state };
    setIsDragging(true);
  }, [state]);
  
  const handleDragMove = useCallback((e) => {
    if (!isDragging || !dragStartRef.current) return;
    
    const clientY = e.clientY || e.touches?.[0]?.clientY;
    const deltaY = dragStartRef.current.y - clientY;
    setDragOffset(deltaY);
  }, [isDragging]);
  
  const handleDragEnd = useCallback(() => {
    if (!isDragging) return;
    
    const threshold = 50; // Pixels needed to trigger state change
    
    if (dragOffset > threshold) {
      // Dragged up - expand
      if (state === SHEET_STATE.PEEK) {
        onStateChange(SHEET_STATE.EXPANDED);
      }
    } else if (dragOffset < -threshold) {
      // Dragged down - collapse
      if (state === SHEET_STATE.EXPANDED) {
        onStateChange(SHEET_STATE.PEEK);
      } else if (state === SHEET_STATE.PEEK) {
        onStateChange(SHEET_STATE.HIDDEN);
        if (onClose) onClose();
      }
    }
    
    setIsDragging(false);
    setDragOffset(0);
    dragStartRef.current = null;
  }, [isDragging, dragOffset, state, onStateChange, onClose]);
  
  // Global drag listeners
  useEffect(() => {
    if (isDragging) {
      window.addEventListener('mousemove', handleDragMove);
      window.addEventListener('mouseup', handleDragEnd);
      window.addEventListener('touchmove', handleDragMove);
      window.addEventListener('touchend', handleDragEnd);
      
      return () => {
        window.removeEventListener('mousemove', handleDragMove);
        window.removeEventListener('mouseup', handleDragEnd);
        window.removeEventListener('touchmove', handleDragMove);
        window.removeEventListener('touchend', handleDragEnd);
      };
    }
  }, [isDragging, handleDragMove, handleDragEnd]);
  
  // Handle expand button click (Phase 4B)
  const handleExpand = useCallback(async () => {
    if (state === SHEET_STATE.PEEK) {
      onStateChange(SHEET_STATE.EXPANDED);
      return;
    }
    
    // Already expanded - trigger LLM expansion
    if (expandedContent) {
      // Already have expansion, do nothing
      return;
    }
    
    if (isDemo) {
      // Demo mode - simulate expansion
      setIsExpanding(true);
      setTimeout(() => {
        setExpandedContent({
          explanation: "This Turning Point represents a fundamental decision-making junction where core assumptions must be validated before proceeding. The mechanism relies on causal reasoning and pattern recognition to identify when foundational beliefs may be invalidating subsequent analysis.\n\nThe conditions specified - data availability and stable context - highlight the prerequisites for proper application. When these conditions aren't met, the Turning Point's guidance becomes less reliable.",
          key_insights: [
            "Validates foundational assumptions early",
            "Requires both data access and contextual stability",
            "Pattern recognition informs decision timing"
          ],
          provenance_summary: "Based on source document analysis"
        });
        setIsExpanding(false);
        // Phase 6: Sound callback
        if (onExpandComplete) onExpandComplete();
      }, 1500);
      return;
    }
    
    if (!tp?.id || !token) {
      setExpandError('Setup required');
      return;
    }
    
    setIsExpanding(true);
    setExpandError(null);
    
    try {
      const response = await fetch(`${API_URL}/api/turning-points/${tp.id}/expand`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          case_id: caseId,
          force_refresh: false
        })
      });
      
      if (!response.ok) {
        const err = await response.json();
        throw new Error(err.detail || 'Expansion failed');
      }
      
      const data = await response.json();
      setExpandedContent(data);
    } catch (err) {
      setExpandError(err.message);
    } finally {
      setIsExpanding(false);
    }
  }, [state, onStateChange, expandedContent, isDemo, tp?.id, token, caseId]);
  
  // Handle Apply button click
  const handleApplyClick = useCallback(() => {
    setShowApplyPanel(true);
  }, []);
  
  // Don't render if hidden
  if (state === SHEET_STATE.HIDDEN) {
    return null;
  }
  
  // Calculate visual height with drag offset
  const baseHeight = getHeight();
  const visualHeight = typeof baseHeight === 'number' 
    ? Math.max(0, baseHeight + dragOffset)
    : baseHeight;
  
  return (
    <>
      {/* Backdrop for expanded state */}
      {state === SHEET_STATE.EXPANDED && (
        <div 
          className="absolute inset-0 bg-black/40 z-40"
          onClick={() => {
            onStateChange(SHEET_STATE.PEEK);
          }}
        />
      )}
      
      {/* Sheet - Phase 5: Warm neutral styling */}
      <div
        ref={sheetRef}
        className={`absolute bottom-0 left-0 right-0 bottom-sheet-p5 rounded-t-2xl z-50 transition-all duration-300 ${
          isDragging ? 'transition-none' : ''
        }`}
        style={{
          height: visualHeight,
          maxHeight: '90vh',
          transform: state === SHEET_STATE.HIDDEN ? 'translateY(100%)' : 'translateY(0)'
        }}
        data-testid="bottom-sheet"
        data-state={state}
      >
        {/* Drag handle */}
        <div
          className="flex justify-center py-3 cursor-grab active:cursor-grabbing"
          onMouseDown={handleDragStart}
          onTouchStart={handleDragStart}
          data-testid="sheet-drag-handle"
        >
          <div className="w-12 h-1.5 bg-zinc-700 rounded-full" />
        </div>
        
        {/* Close button */}
        <button
          className="absolute top-3 right-3 p-1.5 hover:bg-zinc-800 rounded-lg transition-colors"
          onClick={() => {
            onStateChange(SHEET_STATE.HIDDEN);
            if (onClose) onClose();
          }}
          aria-label="Close"
          data-testid="sheet-close"
        >
          <svg className="w-5 h-5 text-zinc-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
        
        {/* Content */}
        <div className="overflow-y-auto" style={{ maxHeight: 'calc(100% - 80px)' }}>
          {showApplyPanel ? (
            <ApplyPanel
              tp={tp}
              caseId={caseId}
              artifactId={artifactId}
              token={token}
              onClose={() => setShowApplyPanel(false)}
              onApplyComplete={(result) => {
                setShowApplyPanel(false);
                if (onApplyComplete) onApplyComplete(result);
              }}
              isDemo={isDemo}
            />
          ) : (
            <TPContent tp={tp} state={state} expandedContent={expandedContent} />
          )}
        </div>
        
        {/* Error message */}
        {expandError && (
          <div className="absolute bottom-16 left-3 right-3 p-2 bg-red-900/30 border border-red-700/50 rounded text-xs text-red-400">
            {expandError}
          </div>
        )}
        
        {/* Footer with Expand/Apply buttons */}
        {!showApplyPanel && (
          <div className="absolute bottom-0 left-0 right-0 p-3 bg-zinc-900 border-t border-zinc-800">
            <div className="flex gap-2">
              {/* Expand button */}
              <button
                className={`flex-1 px-4 py-2.5 text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2 ${
                  isExpanding 
                    ? 'bg-zinc-700 text-zinc-400 cursor-wait'
                    : expandedContent
                    ? 'bg-violet-900/30 text-violet-300 border border-violet-700/50'
                    : 'bg-zinc-800 hover:bg-zinc-700 text-zinc-200'
                }`}
                onClick={handleExpand}
                disabled={isExpanding || (state === SHEET_STATE.EXPANDED && expandedContent)}
                data-testid="sheet-expand-btn"
              >
                {isExpanding ? (
                  <>
                    <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                    </svg>
                    Expanding...
                  </>
                ) : expandedContent ? (
                  <>
                    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                    </svg>
                    Expanded
                  </>
                ) : (
                  <>
                    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
                    </svg>
                    {state === SHEET_STATE.PEEK ? 'Expand Details' : 'Generate Expansion'}
                  </>
                )}
              </button>
              
              {/* Apply button (only in Expanded state with caseId) */}
              {state === SHEET_STATE.EXPANDED && caseId && (
                <button
                  className="flex-1 px-4 py-2.5 bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
                  onClick={handleApplyClick}
                  data-testid="sheet-apply-btn"
                >
                  <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                  Apply to Case
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </>
  );
}

export default BottomSheet;
