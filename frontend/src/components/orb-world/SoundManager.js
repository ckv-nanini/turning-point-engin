/**
 * Phase 6: Sound Manager
 * 
 * Optional sound hooks - MUTED BY DEFAULT.
 * Extremely subtle, short, low-volume.
 * 
 * Events:
 * - TP select/deselect
 * - case→TP link success
 * - Expand completed
 * - Apply completed
 * - Source switched
 */

// Sound configuration
export const SOUND_CONFIG = {
  enabled: false,  // MUTED BY DEFAULT
  volume: 0.15,    // Very low volume
  sounds: {
    select: { frequency: 440, duration: 80, type: 'sine' },
    deselect: { frequency: 330, duration: 60, type: 'sine' },
    link: { frequency: 520, duration: 120, type: 'sine' },
    expand: { frequency: 380, duration: 150, type: 'sine' },
    apply: { frequency: 480, duration: 180, type: 'sine' },
    sourceSwitch: { frequency: 350, duration: 100, type: 'sine' }
  }
};

// Audio context singleton
let audioContext = null;

/**
 * Initialize audio context (must be called after user interaction)
 */
function getAudioContext() {
  if (!audioContext && typeof window !== 'undefined' && window.AudioContext) {
    try {
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
    } catch (e) {
      console.warn('Web Audio API not supported');
    }
  }
  return audioContext;
}

/**
 * Play a subtle tone
 */
function playTone(config, volume) {
  const ctx = getAudioContext();
  if (!ctx) return;
  
  try {
    const oscillator = ctx.createOscillator();
    const gainNode = ctx.createGain();
    
    oscillator.type = config.type;
    oscillator.frequency.setValueAtTime(config.frequency, ctx.currentTime);
    
    // Very gentle envelope
    gainNode.gain.setValueAtTime(0, ctx.currentTime);
    gainNode.gain.linearRampToValueAtTime(volume, ctx.currentTime + 0.01);
    gainNode.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + config.duration / 1000);
    
    oscillator.connect(gainNode);
    gainNode.connect(ctx.destination);
    
    oscillator.start(ctx.currentTime);
    oscillator.stop(ctx.currentTime + config.duration / 1000 + 0.1);
  } catch (e) {
    // Silently fail
  }
}

/**
 * Sound Manager class
 */
export class SoundManager {
  constructor() {
    this.enabled = SOUND_CONFIG.enabled;
    this.volume = SOUND_CONFIG.volume;
  }
  
  setEnabled(enabled) {
    this.enabled = enabled;
    // Initialize audio context on enable (requires user interaction)
    if (enabled) {
      getAudioContext();
    }
  }
  
  setVolume(volume) {
    this.volume = Math.max(0, Math.min(1, volume));
  }
  
  play(soundName) {
    if (!this.enabled) return;
    
    const config = SOUND_CONFIG.sounds[soundName];
    if (config) {
      playTone(config, this.volume);
    }
  }
  
  // Convenience methods
  onSelect() { this.play('select'); }
  onDeselect() { this.play('deselect'); }
  onLink() { this.play('link'); }
  onExpand() { this.play('expand'); }
  onApply() { this.play('apply'); }
  onSourceSwitch() { this.play('sourceSwitch'); }
}

// Singleton instance
export const soundManager = new SoundManager();

/**
 * React hook for sound management
 */
export function useSoundManager() {
  const [enabled, setEnabled] = useState(soundManager.enabled);
  
  const toggleSound = useCallback(() => {
    const newState = !enabled;
    soundManager.setEnabled(newState);
    setEnabled(newState);
  }, [enabled]);
  
  return {
    enabled,
    toggleSound,
    play: (name) => soundManager.play(name)
  };
}

import { useState, useCallback } from 'react';
