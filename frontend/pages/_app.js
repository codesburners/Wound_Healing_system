import '../styles/globals.css'
import Head from 'next/head'
import Link from 'next/link'
import { useRouter } from 'next/router'

const NAV_ITEMS = [
  { href: '/dashboard', label: 'Dashboard', icon: 'M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6' },
  { href: '/segment', label: 'AI Analysis', icon: 'M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z' },
  { href: '/progress', label: 'Healing Progress', icon: 'M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z' },
  { href: '/measurement', label: 'Manual Measure', icon: 'M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z' },
]

// Pages that should NOT show the sidebar
const PUBLIC_PAGES = ['/']

import { useState, useEffect, createContext, useContext } from 'react'

const ThemeContext = createContext()
export const useTheme = () => useContext(ThemeContext)

export default function App({ Component, pageProps }) {
  const router = useRouter()
  const isPublic = PUBLIC_PAGES.includes(router.pathname)
  const [darkMode, setDarkMode] = useState(false)

  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.classList.remove('dark')
    }
  }, [darkMode])

  if (isPublic) {
    return (
      <ThemeContext.Provider value={{ darkMode, setDarkMode }}>
        <Head>
          <title>WoundAI — AI-Powered Wound Healing Risk Prediction</title>
          <meta name="description" content="Smartphone-based AI system for automated wound segmentation and early healing risk prediction" />
          <meta name="viewport" content="width=device-width, initial-scale=1" />
          <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🔬</text></svg>" />
        </Head>
        <Component {...pageProps} />
      </ThemeContext.Provider>
    )
  }

  return (
    <ThemeContext.Provider value={{ darkMode, setDarkMode }}>
      <Head>
        <title>WoundAI Platform</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🔬</text></svg>" />
      </Head>

      <div className="min-h-screen flex bg-[var(--bg)] text-[var(--text)] transition-colors duration-300">
        {/* Sidebar */}
        <aside className="w-72 bg-[var(--sidebar)] border-r border-[var(--border)] flex flex-col fixed h-full z-40 transition-all shadow-xl shadow-black/5">
          {/* Logo */}
          <Link href="/" className="block px-6 py-8 border-b border-[var(--border)] hover:bg-[var(--surface-alt)] transition group">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20 group-hover:scale-105 transition">
                <span className="text-white text-lg font-black">W</span>
              </div>
              <div>
                <h1 className="text-xl font-black text-[var(--text)] tracking-tight">WoundAI</h1>
                <p className="text-[10px] text-[var(--text-secondary)] font-bold uppercase tracking-[0.2em] opacity-60">Insight Platform</p>
              </div>
            </div>
          </Link>

          {/* Navigation */}
          <nav className="flex-1 px-4 py-8 space-y-2">
            {NAV_ITEMS.map((item) => {
              const isActive = router.pathname === item.href
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-4 px-4 py-3 rounded-2xl text-sm font-bold transition-all duration-300 group ${isActive
                    ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/20'
                    : 'text-[var(--text-secondary)] hover:bg-[var(--surface-alt)] hover:text-[var(--text)]'
                    }`}
                >
                  <svg className={`w-5 h-5 flex-shrink-0 transition-colors ${isActive ? 'text-white' : 'text-[var(--text-secondary)] group-hover:text-indigo-500'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d={item.icon} />
                  </svg>
                  {item.label}
                </Link>
              )
            })}
          </nav>

          {/* Bottom Actions */}
          <div className="px-4 py-6 border-t border-[var(--border)] space-y-4">
            {/* Theme Toggle */}
            <button
              onClick={() => setDarkMode(!darkMode)}
              className="w-full flex items-center justify-between px-4 py-3 bg-[var(--surface-alt)] rounded-2xl border border-[var(--border)] hover:border-indigo-400/50 transition-all group"
            >
              <div className="flex items-center gap-3">
                <span className="text-lg">{darkMode ? '🌙' : '☀️'}</span>
                <span className="text-xs font-bold text-[var(--text)] uppercase tracking-wider">{darkMode ? 'Dark' : 'Light'} Mode</span>
              </div>
              <div className={`w-10 h-5 rounded-full p-1 transition-colors ${darkMode ? 'bg-indigo-500' : 'bg-slate-300'}`}>
                <div className={`w-3 h-3 bg-white rounded-full transition-transform ${darkMode ? 'translate-x-5' : 'translate-x-0'}`} />
              </div>
            </button>

            {/* Model Info Card */}
            <div className="bg-gradient-to-br from-indigo-500/10 to-purple-500/10 rounded-2xl p-5 border border-indigo-500/10 backdrop-blur-sm">
              <div className="flex items-center justify-between mb-2">
                <p className="text-[10px] font-black uppercase text-indigo-500 tracking-widest">Medical AI</p>
                <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              </div>
              <p className="text-xs font-black text-[var(--text)]">U-Net++ E-B4</p>
              <p className="text-[10px] text-[var(--text-secondary)] mt-1 font-medium">Enhanced Diagnostic Flow</p>
            </div>
          </div>
        </aside>

        {/* Main Content Area */}
        <main className="flex-1 ml-72 min-h-screen relative overflow-x-hidden">
          {/* Subtle Background Mesh */}
          <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-indigo-500/5 blur-[120px] rounded-full -translate-y-1/2 translate-x-1/3 pointer-events-none" />
          <div className="absolute bottom-0 left-0 w-[400px] h-[400px] bg-purple-500/5 blur-[100px] rounded-full translate-y-1/3 -translate-x-1/4 pointer-events-none" />

          <div className="relative z-10 px-8 py-10 max-w-[1440px] mx-auto">
            <Component {...pageProps} />
          </div>
        </main>
      </div>
    </ThemeContext.Provider>
  )
}
