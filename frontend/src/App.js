import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { OrbWorldDemo } from './components/orb-world';

function App() {
  const backendUrl = process.env.REACT_APP_BACKEND_URL;
  const [health, setHealth] = React.useState(null);
  const [loading, setLoading] = React.useState(true);
  const [showDemo, setShowDemo] = React.useState(false);

  React.useEffect(() => {
    fetch(`${backendUrl}/api/health`)
      .then(res => res.json())
      .then(data => {
        setHealth(data);
        setLoading(false);
      })
      .catch(err => {
        console.error('Health check failed:', err);
        setLoading(false);
      });
  }, [backendUrl]);

  return (
    <Router>
      <div className="min-h-screen bg-zinc-950 text-zinc-100">
        <div className="container mx-auto px-4 py-8">
          <header className="text-center mb-8">
            <h1 className="text-4xl font-bold mb-2 bg-gradient-to-r from-emerald-400 to-cyan-400 bg-clip-text text-transparent">
              Turning Point Engine
            </h1>
            <p className="text-zinc-400 text-sm">
              Phase 3A: Orb World — Motion & Rendering
            </p>
          </header>

          <main className="max-w-4xl mx-auto">
            {/* Orb World Demo */}
            <section className="mb-8">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-zinc-200">Orb World</h2>
                <button
                  onClick={() => setShowDemo(!showDemo)}
                  className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 rounded-lg text-sm transition-colors"
                  data-testid="toggle-demo-btn"
                >
                  {showDemo ? 'Hide Demo' : 'Show Demo'}
                </button>
              </div>
              
              {showDemo && (
                <div className="flex justify-center">
                  <OrbWorldDemo width={600} height={600} />
                </div>
              )}
              
              {!showDemo && (
                <div className="bg-zinc-900 rounded-xl p-6 border border-zinc-800 text-center">
                  <p className="text-zinc-400 text-sm mb-2">
                    Click &quot;Show Demo&quot; to see the orbital visualization with mock turning points
                  </p>
                  <p className="text-zinc-500 text-xs">
                    Core (emerald) · Primary (cyan) · Secondary (violet) · Edge (gray)
                  </p>
                </div>
              )}
            </section>

            {/* Health Status */}
            <section className="bg-zinc-900 rounded-xl p-6 mb-8 border border-zinc-800">
              <h2 className="text-lg font-semibold mb-4 text-zinc-200">System Status</h2>
              {loading ? (
                <p className="text-zinc-500">Checking health...</p>
              ) : health ? (
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Status:</span>
                    <span className={health.status === 'healthy' ? 'text-emerald-400' : 'text-red-400'}>
                      {health.status}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Phase:</span>
                    <span className="text-cyan-400">{health.phase}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Supabase:</span>
                    <span className={health.supabase_configured ? 'text-emerald-400' : 'text-amber-400'}>
                      {health.supabase_configured ? 'OK' : 'Not Configured'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-zinc-400">Engines:</span>
                    <span className="text-emerald-400">2 Active</span>
                  </div>
                </div>
              ) : (
                <p className="text-red-400">Failed to connect to backend</p>
              )}
            </section>

            {/* Ring Legend */}
            <section className="bg-zinc-900 rounded-xl p-6 border border-zinc-800">
              <h2 className="text-lg font-semibold mb-4 text-zinc-200">Orbital Rings</h2>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-emerald-500" style={{boxShadow: '0 0 8px #10b98140'}} />
                  <span className="text-zinc-400 text-sm">Core (r=80)</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-cyan-500" style={{boxShadow: '0 0 8px #06b6d440'}} />
                  <span className="text-zinc-400 text-sm">Primary (r=140)</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-violet-500" style={{boxShadow: '0 0 8px #8b5cf640'}} />
                  <span className="text-zinc-400 text-sm">Secondary (r=200)</span>
                </div>
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded-full bg-gray-500" style={{boxShadow: '0 0 8px #6b728040'}} />
                  <span className="text-zinc-400 text-sm">Edge (r=260)</span>
                </div>
              </div>
              
              <div className="mt-4 pt-4 border-t border-zinc-800">
                <h3 className="text-sm font-medium text-zinc-300 mb-2">Implementation Details</h3>
                <ul className="text-xs text-zinc-500 space-y-1">
                  <li>• Position = center + r × [cos(θ), sin(θ)]</li>
                  <li>• Ring-based ω with ≤±3% per-orb micro-variation</li>
                  <li>• Soft angular separation (θ only, r fixed)</li>
                  <li>• Deterministic, bounded iterations</li>
                </ul>
              </div>
            </section>
          </main>

          <footer className="text-center mt-8 text-zinc-600 text-sm">
            Phase 3A · Orb World · Motion & Rendering Only
          </footer>
        </div>
      </div>
    </Router>
  );
}

export default App;
