import { useState, useEffect } from 'react'
import axios from 'axios'
import Head from 'next/head'
import Link from 'next/link'
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts'

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001'

export default function Home() {
  const [sessions, setSessions] = useState([])
  const [newName, setNewName] = useState('')
  const [loading, setLoading] = useState(true)
  const [activeSession, setActiveSession] = useState(null)

  useEffect(() => { fetchSessions() }, [])

  const fetchSessions = async () => {
    try {
      const res = await axios.get(`${API}/api/sessions`)
      setSessions(res.data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  const createSession = async () => {
    if (!newName.trim()) return
    try {
      await axios.post(`${API}/api/sessions`, { session_name: newName.trim() })
      setNewName('')
      fetchSessions()
    } catch (e) {
      alert('Failed to create session')
    }
  }

  return (
    <>
      <Head><title>Dashboard — WoundAI</title></Head>
      <div className="animate-fade-in group">
        {/* Page Header - Professional Greeting */}
        <div className="flex justify-between items-start mb-10">
          <div>
            <h1 className="text-3xl font-black text-slate-800 tracking-tight">Hello, Dr. Reynolds</h1>
            <p className="text-sm text-slate-400 mt-2 font-medium">Overview of your assigned patient cohort.</p>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="New Patient Name..."
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-sm font-bold focus:ring-2 focus:ring-indigo-500/20 outline-none transition-all w-48"
              />
              <button
                onClick={createSession}
                className="px-4 py-2 bg-indigo-600 text-white rounded-xl text-xs font-black uppercase tracking-widest hover:bg-indigo-700 transition-all shadow-lg shadow-indigo-600/20"
              >
                + Add
              </button>
            </div>
            <div className="w-12 h-12 rounded-full ring-2 ring-indigo-500/20 overflow-hidden bg-slate-200">
              <img src="https://ui-avatars.com/api/?name=Reynolds&background=4f46e5&color=fff" alt="User" />
            </div>
          </div>
        </div>

        {/* Clinical Stat Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
          <ClinicalStatCard
            label="Active Wounds"
            value={sessions.length}
            trend={sessions.length > 0 ? 'Active' : ''}
            icon="👤"
          />
          <ClinicalStatCard
            label="High-Risk Cases"
            value={sessions.filter(s => s.latest_risk_tier === 'High Risk').length}
            alert={sessions.filter(s => s.latest_risk_tier === 'High Risk').length > 0 ? 'Action Needed' : null}
            icon="⚠️"
            isCritical={sessions.filter(s => s.latest_risk_tier === 'High Risk').length > 0}
          />
          {(() => {
            const totalAnalyses = sessions.reduce((sum, s) => sum + (s.analysis_count || 0), 0)
            const avgStability = totalAnalyses > 0 ? Math.round((sessions.reduce((sum, s) => sum + (s.analysis_count || 0), 0) / Math.max(sessions.length, 1)) * 10) : 0
            const onTrack = sessions.filter(s => s.latest_risk_tier === 'On Track' || !s.latest_risk_tier).length
            const pct = sessions.length > 0 ? Math.round((onTrack / sessions.length) * 100) : 0
            return (
              <div className="card p-6 border-none shadow-sm flex items-center justify-between bg-white group hover:ring-1 hover:ring-indigo-500/30 transition-all">
                <div>
                  <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">On-Track Rate</p>
                  <div className="flex items-baseline gap-2">
                    <span className="text-3xl font-black text-slate-800">{pct}%</span>
                    <span className="text-[9px] font-bold text-emerald-500">{onTrack}/{sessions.length} sessions</span>
                  </div>
                </div>
                <div className="w-12 h-12">
                  <svg className="w-full h-full -rotate-90" viewBox="0 0 36 36">
                    <path className="stroke-slate-100 fill-none" strokeWidth="3" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                    <path className="stroke-indigo-500 fill-none" strokeWidth="3" strokeDasharray={`${pct}, 100`} strokeLinecap="round" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                  </svg>
                </div>
              </div>
            )
          })()}
        </div>

        {/* Quick Upload Action */}
        <Link href="/segment" className="w-full mb-10 py-5 bg-indigo-600 text-white rounded-2xl font-black text-sm uppercase tracking-widest shadow-xl shadow-indigo-600/30 hover:bg-indigo-700 transition-all flex items-center justify-center gap-4">
          <span className="text-xl">📷</span> Quick Upload Wound Image
        </Link>

        <div className="grid grid-cols-12 gap-8">
          {/* Risk Distribution Chart */}
          <div className="col-span-12 lg:col-span-5">
            <div className="card p-8 border-none shadow-sm bg-white h-full">
              <div className="flex justify-between items-center mb-10">
                <h3 className="text-xs font-black text-slate-800 uppercase tracking-widest">Risk Distribution</h3>
                <span className="text-[10px] text-indigo-500 font-bold uppercase cursor-pointer">View Report</span>
              </div>

              {(() => {
                const stableCount = sessions.filter(s => !s.latest_risk_tier || s.latest_risk_tier === 'On Track').length
                const atRiskCount = sessions.filter(s => s.latest_risk_tier === 'Deviating').length
                const criticalCount = sessions.filter(s => s.latest_risk_tier === 'High Risk').length
                const total = sessions.length || 1
                const riskData = [
                  { name: 'Stable', value: stableCount || 0, color: '#10b981' },
                  { name: 'At Risk', value: atRiskCount || 0, color: '#f59e0b' },
                  { name: 'Critical', value: criticalCount || 0, color: '#ef4444' },
                ]
                return (
                  <>
                    <div className="h-64 relative">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={riskData}
                            innerRadius={70}
                            outerRadius={90}
                            paddingAngle={5}
                            dataKey="value"
                          >
                            {riskData.map((entry, index) => (
                              <Cell key={`cell-${index}`} fill={entry.color} />
                            ))}
                          </Pie>
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                        <span className="text-[10px] font-bold text-slate-400 uppercase">Total</span>
                        <span className="text-2xl font-black text-slate-800">{sessions.length}</span>
                      </div>
                    </div>

                    <div className="mt-8 space-y-4">
                      {[
                        { label: 'Stable', pct: `${Math.round((stableCount / total) * 100)}%`, count: stableCount, color: 'bg-emerald-500' },
                        { label: 'At Risk', pct: `${Math.round((atRiskCount / total) * 100)}%`, count: atRiskCount, color: 'bg-amber-500' },
                        { label: 'Critical', pct: `${Math.round((criticalCount / total) * 100)}%`, count: criticalCount, color: 'bg-red-500' },
                      ].map((item, i) => (
                        <div key={i} className="flex justify-between items-center">
                          <div className="flex items-center gap-3">
                            <div className={`w-2 h-2 rounded-full ${item.color}`} />
                            <span className="text-xs font-bold text-slate-500">{item.label}</span>
                          </div>
                          <span className="text-xs font-black text-slate-800">{item.count} ({item.pct})</span>
                        </div>
                      ))}
                    </div>
                  </>
                )
              })()}
            </div>
          </div>

          {/* Updated Wounds List (Triage) */}
          <div className="col-span-12 lg:col-span-7">
            {activeSession ? (
              <div className="space-y-4">
                <button
                  onClick={() => setActiveSession(null)}
                  className="text-[10px] font-black text-indigo-500 uppercase tracking-widest hover:underline mb-2 flex items-center gap-2"
                >
                  ← Back to Patient List
                </button>
                <SessionDetail
                  session={activeSession}
                  onRefresh={() => {
                    fetchSessions()
                    // Update active session with fresh data
                    const updated = sessions.find(s => s.id === activeSession.id)
                    if (updated) setActiveSession(updated)
                  }}
                />
              </div>
            ) : (
              <>
                <div className="flex justify-between items-center mb-6">
                  <h3 className="text-sm font-black text-slate-800 uppercase tracking-tight">Updated Wounds</h3>
                </div>
                <div className="space-y-4">
                  {sessions.length > 0 ? sessions.slice(0, 31).map((s, i) => (
                    <div
                      key={s.id}
                      onClick={() => setActiveSession(s)}
                      className="card p-4 border-none shadow-sm bg-white hover:ring-1 hover:ring-indigo-500/30 transition-all cursor-pointer group flex items-center justify-between"
                    >
                      <div className="flex items-center gap-4">
                        <div className="w-14 h-14 rounded-2xl bg-slate-100 overflow-hidden flex items-center justify-center text-xl grayscale group-hover:grayscale-0 transition-all">
                          {i % 3 === 0 ? '🦶' : i % 3 === 1 ? '🦵' : '👐'}
                        </div>
                        <div>
                          <h4 className="text-sm font-black text-slate-800">Patient #{s.id + 4000} - {s.session_name}</h4>
                          <p className="text-[10px] text-slate-400 font-medium mt-1">
                            {i === 0 ? 'Analysis complete: Stability decreased' : 'New image uploaded via Mobile'}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-4">
                        <span className="text-[10px] font-bold text-slate-400">{i * 15}m ago</span>
                        <div className={`w-2 h-2 rounded-full ${s.latest_risk_tier === 'High Risk' ? 'bg-red-500 animate-pulse' : s.latest_risk_tier === 'Deviating' ? 'bg-amber-500' : 'bg-emerald-500'}`} />
                      </div>
                    </div>
                  )) : (
                    <div className="p-20 text-center opacity-40">
                      <p className="font-black uppercase tracking-widest text-xs">No Recent Activity</p>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div >
    </>
  )
}

function ClinicalStatCard({ label, value, trend, alert, icon, isCritical }) {
  return (
    <div className={`card p-6 border-none shadow-sm flex items-center justify-between bg-white group hover:ring-1 transition-all ${isCritical ? 'hover:ring-red-500/30' : 'hover:ring-indigo-500/30'}`}>
      <div>
        <div className="flex items-center gap-2 mb-1">
          <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest">{label}</p>
          <div className="w-8 h-8 rounded-lg bg-slate-50 flex items-center justify-center text-sm opacity-60">
            {icon}
          </div>
        </div>
        <div className="flex items-baseline gap-3">
          <span className="text-3xl font-black text-slate-800 tracking-tighter">{value}</span>
          {trend && (
            <span className="text-[10px] font-black text-emerald-500 bg-emerald-50 px-2 py-0.5 rounded-md">{trend}</span>
          )}
          {alert && (
            <div className="flex flex-col">
              <span className="text-[10px] font-black text-red-500 flex items-center gap-1">
                <span className="w-1 h-1 rounded-full bg-red-500 animate-ping" /> {alert}
              </span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function SessionDetail({ session, onRefresh }) {
  return (
    <div className="space-y-6 animate-fade-in group">
      {/* Header */}
      <div className="card p-6 flex items-center justify-between bg-gradient-to-r from-[var(--card-bg)] to-[var(--surface-alt)]">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <h2 className="text-2xl font-black text-[var(--text)] tracking-tight">{session.session_name}</h2>
            <span className="text-[10px] font-black text-indigo-500 bg-indigo-500/10 px-2.5 py-1 rounded-full border border-indigo-500/20 uppercase">
              ID #{session.id}
            </span>
          </div>
          <div className="flex items-center gap-4 text-[11px] font-bold text-[var(--text-secondary)] uppercase tracking-widest opacity-60">
            <span>{session.measurement_count || 0} Measurements</span>
            <div className="w-1 h-1 rounded-full bg-current" />
            <span>{session.analysis_count || 0} AI Scans</span>
            <div className="w-1 h-1 rounded-full bg-current" />
            <span>Last Activity: {session.measurements?.[0]?.measured_at ? new Date(session.measurements[0].measured_at).toLocaleDateString() : '—'}</span>
          </div>
        </div>
        <div className="flex gap-3">
          <Link
            href={`/progress?sessionId=${session.id || ''}`}
            className="flex items-center gap-2 px-6 py-3 bg-[var(--surface-alt)] border border-[var(--border)] text-[var(--text)] text-xs font-black rounded-xl hover:bg-slate-50 hover:text-indigo-600 transition-all uppercase tracking-widest shadow-lg shadow-black/5"
          >
            📈 Analytics
          </Link>
          <Link
            href={`/segment?sessionId=${session.id || ''}&sessionName=${encodeURIComponent(session.session_name || 'Generic Case')}`}
            className="flex items-center gap-2 px-6 py-3 bg-indigo-600 text-white text-xs font-black rounded-xl hover:bg-indigo-700 transition-all shadow-xl shadow-indigo-600/30 uppercase tracking-widest"
          >
            🔬 Launch AI
          </Link>
        </div>
      </div>

      {/* Measurements Table */}
      <div className="card overflow-hidden">
        <div className="px-6 py-4 border-b border-[var(--border)] flex items-center justify-between">
          <h3 className="text-xs font-black text-[var(--text)] uppercase tracking-widest">Longitudinal Record</h3>
          <button onClick={() => onRefresh?.()} className="text-[10px] font-bold text-indigo-500 hover:text-indigo-600 transition uppercase underline underline-offset-4">Refresh Data</button>
        </div>

        {session.measurements?.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="bg-[var(--surface-alt)]">
                  <th className="px-6 py-4 text-left text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em]">Sequence</th>
                  <th className="px-6 py-4 text-left text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em]">Area (mm²)</th>
                  <th className="px-6 py-4 text-left text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em]">Risk Status</th>
                  <th className="px-6 py-4 text-left text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em]">Captured At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {session.measurements.map((m, i) => (
                  <tr key={m.id || i} className="hover:bg-[var(--surface-alt)]/50 transition-colors">
                    <td className="px-6 py-5">
                      <span className="w-8 h-8 rounded-lg bg-[var(--surface-alt)] border border-[var(--border)] flex items-center justify-center text-xs font-black text-[var(--text)]">
                        {i + 1}
                      </span>
                    </td>
                    <td className="px-6 py-5 text-sm font-black text-[var(--text)]">
                      {m.area_mm2 ? (
                        <div className="flex items-baseline gap-1">
                          {m.area_mm2.toFixed(1)}
                          <span className="text-[10px] text-[var(--text-secondary)] opacity-50 font-bold uppercase">mm²</span>
                        </div>
                      ) : '—'}
                    </td>
                    <td className="px-6 py-5">
                      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-widest ${m.risk_tier === 'at_risk' || m.risk_tier === 'High Risk'
                        ? 'bg-red-500/10 text-red-500 border border-red-500/20'
                        : m.risk_tier === 'Deviating'
                          ? 'bg-amber-500/10 text-amber-500 border border-amber-500/20'
                          : 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/20'
                        }`}>
                        <span className="w-1.5 h-1.5 rounded-full bg-current" />
                        {m.risk_tier || 'N/A'}
                      </span>
                    </td>
                    <td className="px-6 py-5 text-[11px] font-bold text-[var(--text-secondary)] uppercase tracking-wider opacity-60">
                      {m.measured_at ? new Date(m.measured_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' }) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-16 text-center">
            <div className="w-16 h-16 bg-[var(--surface-alt)] rounded-2xl flex items-center justify-center mx-auto mb-4 text-2xl opacity-40 grayscale">📸</div>
            <p className="text-xs font-black text-[var(--text-secondary)] uppercase tracking-[0.2em]">No Measurements Recorded</p>
            <p className="text-[10px] text-[var(--text-secondary)] mt-2 font-medium">Use the AI analysis tool to generate the first clinical reading.</p>
          </div>
        )}
      </div>
    </div>
  )
}
