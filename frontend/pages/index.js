import { useState, useEffect } from 'react'
import Link from 'next/link'
import Head from 'next/head'

export default function LandingPage() {
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 20)
    }
    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  return (
    <>
      <Head>
        <title>WoundAI — Precision AI for Wound Healing</title>
        <meta name="description" content="Next-generation AI system for automated wound analysis, biomarker extraction, and healing risk prediction." />
      </Head>

      <div className="min-h-screen bg-[var(--background)] transition-colors duration-500 selection:bg-indigo-100 selection:text-indigo-900">
        {/* ===== NAVIGATION ===== */}
        <nav className={`fixed top-0 left-0 right-0 z-[100] transition-all duration-300 ${scrolled ? 'py-3 bg-white/80 backdrop-blur-xl shadow-sm border-b border-slate-200/50' : 'py-6 bg-transparent'}`}>
          <div className="max-w-7xl mx-auto px-6 flex items-center justify-between">
            <div className="flex items-center gap-3 group cursor-pointer">
              <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-600/20 group-hover:scale-110 transition-transform duration-300">
                <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path d="M12 4v16m8-8H4" strokeLinecap="round" />
                </svg>
              </div>
              <span className="text-xl font-black text-[var(--text)] tracking-tight">WoundAI</span>
            </div>

            <div className="hidden md:flex items-center gap-10">
              <NavLink href="#features">Features</NavLink>
              <NavLink href="#pipeline">AI Pipeline</NavLink>
              <NavLink href="#tech">Technology</NavLink>
            </div>

            <div className="flex items-center gap-4">
              <Link href="/dashboard" className="px-6 py-2.5 bg-slate-900 text-white text-sm font-semibold rounded-xl hover:bg-slate-800 transition active:scale-95 shadow-lg shadow-slate-200">
                Launch Platform
              </Link>
            </div>
          </div>
        </nav>

        {/* ===== HERO SECTION ===== */}
        <section className="relative pt-44 pb-32 overflow-hidden">
          {/* Background Decorative Elements */}
          <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-full pointer-events-none z-0">
            <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-indigo-200/20 blur-[120px] rounded-full" />
            <div className="absolute bottom-[10%] right-[-5%] w-[35%] h-[35%] bg-purple-200/20 blur-[100px] rounded-full" />
          </div>

          <div className="max-w-7xl mx-auto px-6 relative z-10">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-16 items-center">
              {/* Hero Content */}
              <div className="lg:col-span-7 space-y-8 animate-fade-in">
                <div className="inline-flex items-center gap-2 px-4 py-2 rounded-2xl bg-white border border-indigo-100 shadow-sm animate-bounce-slow">
                  <span className="flex h-2 w-2 relative">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-indigo-500"></span>
                  </span>
                  <span className="text-sm font-bold text-indigo-900 uppercase tracking-wide">Version 2.0 Live — AI Risk Prediction</span>
                </div>

                <h1 className="text-5xl lg:text-7xl font-black text-[var(--text)] leading-[1.1] tracking-tight">
                  Medical Intelligence for <span className="text-indigo-600">Precision</span> Wound Care.
                </h1>

                <p className="text-xl text-[var(--text-secondary)] leading-relaxed max-w-2xl font-medium">
                  Transform any smartphone photo into a clinical-grade diagnostic report. Automated neural segmentation, 27+ biomarkers, and longitudinal healing trajectories.
                </p>

                <div className="flex flex-wrap items-center gap-4 pt-4">
                  <Link href="/segment" className="px-8 py-4 bg-indigo-600 text-white font-bold rounded-2xl hover:bg-indigo-700 transition shadow-xl shadow-indigo-200 hover:-translate-y-1 active:translate-y-0 group">
                    Start AI Analysis
                    <svg className="inline-block ml-2 w-5 h-5 group-hover:translate-x-1 transition-transform" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                    </svg>
                  </Link>
                  <Link href="/dashboard" className="px-8 py-4 bg-white text-slate-700 font-bold border border-slate-200 rounded-2xl hover:bg-slate-50 transition shadow-sm">
                    Open Dashboard
                  </Link>
                </div>

                <div className="flex items-center gap-8 pt-8 border-t border-slate-200/60 max-w-lg">
                  <div className="space-y-1">
                    <p className="text-2xl font-black text-slate-900">97.4%</p>
                    <p className="text-xs font-bold text-slate-400 uppercase tracking-widest">Pixel Accuracy</p>
                  </div>
                  <div className="w-px h-10 bg-slate-200" />
                  <div className="space-y-1">
                    <p className="text-2xl font-black text-slate-900">73.2%</p>
                    <p className="text-xs font-bold text-slate-400 uppercase tracking-widest">Dice Similarity</p>
                  </div>
                  <div className="w-px h-10 bg-slate-200" />
                  <div className="space-y-1">
                    <p className="text-2xl font-black text-slate-900">&lt; 12s</p>
                    <p className="text-xs font-bold text-slate-400 uppercase tracking-widest">Analysis Time</p>
                  </div>
                </div>
              </div>

              {/* Hero Visual - Animated Dashboard Mockup */}
              <div className="lg:col-span-5 relative animate-slide-up">
                <div className="relative group">
                  {/* Decorative Glow */}
                  <div className="absolute -inset-4 bg-gradient-to-tr from-indigo-500/20 to-purple-500/20 rounded-[40px] blur-3xl opacity-0 group-hover:opacity-100 transition-opacity duration-700" />

                  {/* Mock Interface Container */}
                  <div className="relative bg-[var(--card-bg)] rounded-[32px] shadow-2xl border border-[var(--border)] p-2 overflow-hidden animate-glow">
                    <div className="bg-[var(--surface-alt)] rounded-[24px] overflow-hidden">
                      <img
                        src="/brain/dfc563fd-f518-4f8e-b641-bcb22787eaa3/ai_wound_diagnostic_mockup_1772384260697.png"
                        alt="WoundAI Diagnostic Dashboard"
                        className="w-full h-auto object-cover"
                      />

                      {/* Animated Scan Line Overlay */}
                      <div className="absolute top-0 left-0 w-full h-[2px] bg-indigo-500 shadow-[0_0_15px_rgba(79,70,229,0.8)] animate-scan z-20" />

                      {/* Floating Data Badges */}
                      <div className="absolute top-10 right-10 bg-[var(--card-bg)]/90 backdrop-blur-md rounded-2xl p-4 shadow-xl border border-[var(--border)] animate-float z-30">
                        <div className="flex items-center gap-3">
                          <div className="w-2 h-2 rounded-full bg-emerald-500" />
                          <p className="text-xs font-black text-[var(--text)] uppercase tracking-widest">Normal Healing</p>
                        </div>
                      </div>

                      <div className="absolute bottom-10 left-10 bg-indigo-600 rounded-2xl p-4 shadow-2xl animate-float z-30" style={{ animationDelay: '1.2s' }}>
                        <p className="text-[10px] text-white/70 font-black uppercase mb-1 tracking-widest">Risk Assessment</p>
                        <p className="text-lg font-black text-white">4.2 / 10 Low Risk</p>
                      </div>
                    </div>
                  </div>

                  {/* Behind the mockup visual deco */}
                  <div className="absolute -z-10 -bottom-6 -right-6 w-full h-full bg-indigo-600/5 rounded-[32px]" />
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ===== CORE CAPABILITIES ===== */}
        <section id="features" className="py-32 bg-white relative">
          <div className="max-w-7xl mx-auto px-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-20">
              <div className="max-w-2xl space-y-4">
                <p className="text-indigo-600 font-black uppercase tracking-[0.2em] text-sm">Capabilities</p>
                <h2 className="text-4xl lg:text-5xl font-extrabold text-slate-900 tracking-tight">Advanced AI Diagnostics</h2>
              </div>
              <p className="text-lg text-slate-500 max-w-xs md:text-right">Multi-layer analysis for a complete clinical picture.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
              <FeatureItem
                icon="🔬"
                title="SOTA Segmentation"
                description="U-Net++ and EfficientNet-B4 architectures ensure sub-millimeter precision in wound boundary detection."
                gradient="bg-indigo-50"
              />
              <FeatureItem
                icon="🧬"
                title="Biomarker Engine"
                description="Extraction of 27 high-dimensional biomarkers including texture (GLCM), color (HSV), and morphometric features."
                gradient="bg-emerald-50"
              />
              <FeatureItem
                icon="📊"
                title="Predictive Analytics"
                description="Longitudinal healing trajectories and risk scoring models validated against clinical ground truth data."
                gradient="bg-purple-50"
              />
            </div>
          </div>
        </section>

        {/* ===== PIPELINE VISUALIZER ===== */}
        <section id="pipeline" className="py-32 bg-slate-900 text-white overflow-hidden">
          <div className="max-w-7xl mx-auto px-6 relative">
            <div className="text-center mb-24 space-y-4">
              <h2 className="text-4xl lg:text-5xl font-black tracking-tight">The AI Diagnostic Pipeline</h2>
              <p className="text-slate-400 text-lg max-w-2xl mx-auto">Five integrated layers of computation working in parallel.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-5 gap-4 relative">
              {/* Connector line */}
              <div className="hidden md:block absolute top-[40px] left-[10%] right-[10%] h-[2px] bg-gradient-to-r from-indigo-500/0 via-indigo-500/50 to-indigo-500/0 z-0" />

              <PipelineStep num="01" icon="📸" title="Ingestion" description="Raw HTTP/WebCam stream optimized for analysis." />
              <PipelineStep num="02" icon="🧠" title="Segmentation" description="Neural boundary detection with TTA." />
              <PipelineStep num="03" icon="🧬" title="Features" description="27 medical biomarkers extraction." />
              <PipelineStep num="04" icon="🔥" title="Explainability" description="Grad-CAM visual focus verification." />
              <PipelineStep num="05" icon="✅" title="Diagnostic" description="Final risk tier and healing trajectory." />
            </div>
          </div>
        </section>

        {/* ===== TECHNOLOGIES ===== */}
        <section id="tech" className="py-32 bg-white relative">
          <div className="max-w-7xl mx-auto px-6 text-center">
            <p className="text-slate-400 font-black uppercase tracking-[0.2em] text-xs mb-12">The Software Architecture</p>
            <div className="flex flex-wrap justify-center gap-12 md:gap-24 opacity-60 grayscale hover:grayscale-0 transition-all duration-500">
              <TechLogo name="FastAPI" />
              <TechLogo name="PyTorch" />
              <TechLogo name="Next.js" />
              <TechLogo name="Oracle DB" />
              <TechLogo name="SQLAlchemy" />
              <TechLogo name="Tailwind" />
            </div>
          </div>
        </section>

        {/* ===== CTA ===== */}
        <section className="py-32 relative overflow-hidden">
          <div className="max-w-5xl mx-auto px-6">
            <div className="relative bg-gradient-to-br from-indigo-600 to-violet-700 rounded-[48px] p-12 md:p-20 text-center shadow-3xl overflow-hidden group">
              {/* Background visual deco */}
              <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-white/10 blur-[100px] rounded-full -translate-y-1/2 translate-x-1/2 group-hover:scale-110 transition-transform duration-1000" />
              <div className="absolute bottom-0 left-0 w-[300px] h-[300px] bg-indigo-400/20 blur-[80px] rounded-full translate-y-1/2 -translate-x-1/2" />

              <div className="relative z-10 space-y-10">
                <h2 className="text-4xl md:text-6xl font-black text-white tracking-tight">Ready to transform <br /> wound diagnostics?</h2>
                <p className="text-indigo-100 text-lg max-w-lg mx-auto leading-relaxed">Join medical researchers and clinical teams using WoundAI for objective healing monitoring.</p>
                <div className="flex flex-wrap items-center justify-center gap-4">
                  <Link href="/segment" className="px-12 py-5 bg-white text-indigo-600 font-black rounded-2xl hover:bg-slate-50 transition shadow-2xl hover:-translate-y-1 active:translate-y-0">
                    Get Started Free
                  </Link>
                  <Link href="/dashboard" className="px-12 py-5 bg-indigo-500 text-white font-black rounded-2xl hover:bg-indigo-400 transition">
                    Developer Dashboard
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* ===== FOOTER ===== */}
        <footer className="bg-white border-t border-slate-200 py-16">
          <div className="max-w-7xl mx-auto px-6">
            <div className="flex flex-col md:flex-row items-center justify-between gap-10">
              <div className="flex flex-col items-center md:items-start gap-4">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-slate-900 flex items-center justify-center">
                    <span className="text-white text-[10px] font-bold">W</span>
                  </div>
                  <span className="text-lg font-bold text-slate-900 tracking-tight">WoundAI</span>
                </div>
                <p className="text-sm text-slate-500 max-w-xs text-center md:text-left leading-relaxed">
                  Objective AI intelligence for chronic wound management and healing risk prediction.
                </p>
              </div>

              <div className="flex gap-8 text-sm font-bold text-slate-600 uppercase tracking-widest">
                <FooterLink href="#features">Features</FooterLink>
                <FooterLink href="#pipeline">Science</FooterLink>
                <FooterLink href="/dashboard">Access</FooterLink>
              </div>
            </div>

            <div className="mt-16 pt-8 border-t border-slate-100 flex flex-col md:flex-row items-center justify-between gap-4">
              <p className="text-xs text-slate-400 font-medium">© 2026 WoundAI Inc. All rights reserved.</p>
              <div className="flex items-center gap-6">
                <p className="text-[10px] text-slate-300 font-bold uppercase tracking-[0.2em] flex items-center gap-1.5">
                  <span className="w-1 h-1 rounded-full bg-slate-200" />
                  Built for researchers
                </p>
                <p className="text-[10px] text-slate-300 font-bold uppercase tracking-[0.2em] flex items-center gap-1.5">
                  <span className="w-1 h-1 rounded-full bg-slate-200" />
                  Medical AI Division
                </p>
              </div>
            </div>
          </div>
        </footer>
      </div>
    </>
  )
}

/* ===== COMPONENTS ===== */

function NavLink({ href, children }) {
  return (
    <a href={href} className="text-sm font-bold text-slate-500 hover:text-indigo-600 transition-colors tracking-wide uppercase">
      {children}
    </a>
  )
}

function FeatureItem({ icon, title, description, gradient }) {
  return (
    <div className={`p-8 rounded-[32px] ${gradient} group hover:-translate-y-2 transition-all duration-300 border border-transparent hover:border-white hover:shadow-2xl hover:shadow-indigo-100`}>
      <div className="w-16 h-16 rounded-2xl bg-white shadow-sm flex items-center justify-center text-3xl mb-6 group-hover:scale-110 transition-transform">
        {icon}
      </div>
      <h3 className="text-xl font-black text-slate-900 mb-4">{title}</h3>
      <p className="text-slate-600 leading-relaxed text-sm font-medium">{description}</p>
    </div>
  )
}

function PipelineStep({ num, icon, title, description }) {
  return (
    <div className="relative z-10 flex flex-col items-center text-center group">
      <div className="w-20 h-20 rounded-3xl bg-slate-800 border border-slate-700 flex items-center justify-center text-3xl mb-6 group-hover:bg-indigo-600 group-hover:border-indigo-500 transition-all duration-300 group-hover:scale-110 shadow-2xl">
        {icon}
      </div>
      <p className="text-xs font-black text-indigo-500 uppercase tracking-widest mb-2 group-hover:text-indigo-400 transition-colors">{num} Step</p>
      <h4 className="text-lg font-bold text-white mb-2">{title}</h4>
      <p className="text-xs text-slate-500 leading-relaxed px-4">{description}</p>
    </div>
  )
}

function TechLogo({ name }) {
  return (
    <span className="text-lg font-black text-slate-800 tracking-tighter uppercase italic">{name}</span>
  )
}

function FooterLink({ href, children }) {
  return (
    <Link href={href} className="hover:text-indigo-600 transition-colors">
      {children}
    </Link>
  )
}
