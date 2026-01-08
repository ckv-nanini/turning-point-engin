/**
 * TPOverlay - Temporary overlay panel showing equalized TP fields
 * 
 * Phase 3B: Shows equalized fields only (no expanded prose)
 * - title, confidence_band, centrality_band
 * - core_claim, mechanism_vector, conditions
 * - signals, actions, contraindications
 * - Expand button (stub only)
 */
import React from 'react';

const CONFIDENCE_COLORS = {
  high: 'text-emerald-400 bg-emerald-400/10',
  medium: 'text-amber-400 bg-amber-400/10',
  low: 'text-zinc-400 bg-zinc-400/10'
};

const CENTRALITY_COLORS = {
  core: 'text-emerald-400 bg-emerald-400/10',
  primary: 'text-cyan-400 bg-cyan-400/10',
  secondary: 'text-violet-400 bg-violet-400/10',
  edge: 'text-zinc-400 bg-zinc-400/10'
};

function Badge({ label, value, colorMap }) {
  const colorClass = colorMap[value] || 'text-zinc-400 bg-zinc-400/10';
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colorClass}`}>
      {label}: {value}
    </span>
  );
}

function FieldList({ label, items, color = 'text-zinc-300' }) {
  if (!items || items.length === 0) return null;
  
  return (
    <div className="mb-3">
      <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wide mb-1">
        {label}
      </h4>
      <ul className="space-y-0.5">
        {items.map((item, i) => (
          <li key={i} className={`text-sm ${color} flex items-start gap-2`}>
            <span className="text-zinc-600 mt-1">•</span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function TPOverlay({ tp, onClose }) {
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
  
  return (
    <div
      className="absolute right-0 top-0 bottom-0 w-80 bg-zinc-900/95 backdrop-blur-sm border-l border-zinc-700 overflow-y-auto z-30"
      data-testid="tp-overlay"
      onClick={(e) => e.stopPropagation()}
    >
      {/* Header */}
      <div className="sticky top-0 bg-zinc-900/95 backdrop-blur-sm border-b border-zinc-800 px-4 py-3">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-base font-semibold text-zinc-100 leading-tight">
            {title || 'Untitled Turning Point'}
          </h3>
          <button
            onClick={onClose}
            className="p-1 hover:bg-zinc-800 rounded transition-colors flex-shrink-0"
            aria-label="Close overlay"
          >
            <svg className="w-5 h-5 text-zinc-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
        
        {/* Badges */}
        <div className="flex gap-2 mt-2">
          <Badge label="confidence" value={confidence_band || 'low'} colorMap={CONFIDENCE_COLORS} />
          <Badge label="centrality" value={centrality_band || 'edge'} colorMap={CENTRALITY_COLORS} />
        </div>
      </div>
      
      {/* Content */}
      <div className="px-4 py-4">
        {/* Core Claim */}
        {core_claim && (
          <div className="mb-4">
            <h4 className="text-xs font-medium text-zinc-500 uppercase tracking-wide mb-1">
              Core Claim
            </h4>
            <p className="text-sm text-zinc-200 leading-relaxed">
              {core_claim}
            </p>
          </div>
        )}
        
        {/* Mechanism Vector */}
        <FieldList 
          label="Mechanism Vector" 
          items={mechanism_vector} 
          color="text-cyan-300"
        />
        
        {/* Conditions */}
        <FieldList 
          label="Conditions" 
          items={conditions} 
          color="text-zinc-300"
        />
        
        {/* Signals */}
        <FieldList 
          label="Signals" 
          items={signals} 
          color="text-emerald-300"
        />
        
        {/* Actions */}
        <FieldList 
          label="Actions" 
          items={actions} 
          color="text-amber-300"
        />
        
        {/* Contraindications */}
        <FieldList 
          label="Contraindications" 
          items={contraindications} 
          color="text-red-300"
        />
      </div>
      
      {/* Footer with Expand button (stub) */}
      <div className="sticky bottom-0 bg-zinc-900/95 backdrop-blur-sm border-t border-zinc-800 px-4 py-3">
        <button
          className="w-full px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2"
          onClick={() => {
            // Stub - expansion not implemented in Phase 3
            console.log('Expand clicked - Phase 4 feature');
          }}
          data-testid="expand-button"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" />
          </svg>
          Expand
        </button>
        <p className="text-xs text-zinc-600 text-center mt-2">
          Expanded reasoning available in Phase 4
        </p>
      </div>
    </div>
  );
}

export default TPOverlay;
