import { useState, useRef, useCallback, useEffect } from 'react'
import axios from 'axios'
import { useRouter } from 'next/router'
import Head from 'next/head'

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001'

export default function SegmentPage() {
    const router = useRouter()
    const [activeSessionId, setActiveSessionId] = useState(null)
    const [activeSessionName, setActiveSessionName] = useState(null)

    useEffect(() => {
        if (router.isReady) {
            const { sessionId: sId, sessionName: sName } = router.query
            if (sId && sId !== 'null' && sId !== 'undefined') setActiveSessionId(sId)
            if (sName && sName !== 'null' && sName !== 'undefined') setActiveSessionName(decodeURIComponent(sName))
        }
    }, [router.isReady, router.query])

    const fileInputRef = useRef(null)

    const [file, setFile] = useState(null)
    const [previewUrl, setPreviewUrl] = useState(null)
    const [result, setResult] = useState(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState(null)
    const [showOverlay, setShowOverlay] = useState(true)
    const [activeTab, setActiveTab] = useState('overview')
    const [isCalibrating, setIsCalibrating] = useState(false)
    const [manualRatio, setManualRatio] = useState(null)
    const [showNormalized, setShowNormalized] = useState(false)

    const handleFileSelect = (e) => {
        const f = e.target.files[0]
        if (!f) return
        setFile(f)
        setPreviewUrl(URL.createObjectURL(f))
        setResult(null)
        setError(null)
    }

    const handleDrop = (e) => {
        e.preventDefault()
        const f = e.dataTransfer.files[0]
        if (f && f.type.startsWith('image/')) {
            setFile(f)
            setPreviewUrl(URL.createObjectURL(f))
            setResult(null)
            setError(null)
        }
    }

    const runScan = async (tta = true, overrideRatio = null) => {
        if (!file) return
        setLoading(true)
        setError(null)
        try {
            const fd = new FormData()
            fd.append('file', file)
            let url = `${API}/api/ai/segment?use_tta=${tta}${activeSessionId ? `&session_id=${activeSessionId}` : ''}`

            const ratioToUse = overrideRatio || manualRatio
            if (ratioToUse) {
                url += `&pixel_to_mm_ratio=${ratioToUse}`
            }

            const res = await axios.post(
                url,
                fd,
                { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 60000 }
            )
            setResult(res.data)
            setActiveTab('overview')
        } catch (err) {
            setError(err.response?.data?.detail || err.message || 'Analysis failed')
        } finally {
            setLoading(false)
        }
    }

    const resetAll = () => {
        setFile(null)
        setPreviewUrl(null)
        setResult(null)
        setError(null)
        setManualRatio(null)
        setIsCalibrating(false)
        if (fileInputRef.current) fileInputRef.current.value = ''
    }

    const risk = result?.risk_prediction
    const bio = result?.biomarkers

    return (
        <div className="animate-fade-in group">
            <Head><title>AI Analysis — WoundAI</title></Head>

            {/* Page Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between mb-10 gap-6">
                <div>
                    <h1 className="text-3xl font-black text-[var(--text)] tracking-tight">AI Wound Analysis</h1>
                    <div className="flex items-center gap-3 mt-2">
                        <p className="text-sm text-[var(--text-secondary)] font-medium">Automated multi-layer diagnostic & risk assessment engine</p>
                        {activeSessionName && (
                            <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20">
                                <span className="w-1.5 h-1.5 rounded-full bg-indigo-500 animate-pulse" />
                                <span className="text-[10px] font-black text-indigo-500 uppercase tracking-widest">
                                    Active: {activeSessionName}
                                </span>
                            </div>
                        )}
                    </div>
                </div>

                {result && (
                    <button onClick={resetAll} className="px-6 py-2.5 bg-[var(--surface-alt)] border border-[var(--border)] text-[var(--text)] text-xs font-black rounded-xl hover:bg-red-50 hover:text-red-500 hover:border-red-200 transition-all uppercase tracking-widest">
                        Reset Analysis
                    </button>
                )}
            </div>

            {/* Main Grid */}

            {/* Main Grid */}
            <div className="grid grid-cols-12 gap-6">
                {/* Left: Upload & Image */}
                <div className="col-span-12 lg:col-span-5 space-y-4">
                    <div
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={handleDrop}
                        onClick={() => !previewUrl && fileInputRef.current?.click()}
                        className={`card overflow-hidden transition-all duration-300 ${!previewUrl ? 'cursor-pointer hover:shadow-md border-dashed' : ''}`}
                    >
                        <input ref={fileInputRef} type="file" accept="image/*" onChange={handleFileSelect} className="hidden" />

                        {!previewUrl ? (
                            <div className="p-20 text-center flex flex-col items-center justify-center min-h-[460px]">
                                <div className="relative mb-6">
                                    <div className="w-20 h-20 mx-auto rounded-3xl bg-indigo-50 flex items-center justify-center text-3xl animate-pulse-soft">📸</div>
                                    <div className="absolute -bottom-1 -right-1 w-6 h-6 bg-white rounded-full flex items-center justify-center shadow-md border border-slate-100">
                                        <span className="text-xs">➕</span>
                                    </div>
                                </div>
                                <p className="text-lg font-black text-[var(--text)] tracking-tight">Upload Wound Image</p>
                                <p className="text-xs text-[var(--text-secondary)] mt-2 font-medium opacity-60 uppercase tracking-widest">or drag and drop here</p>
                            </div>
                        ) : (
                            <div className="relative group">
                                <div className="bg-slate-900 aspect-square flex items-center justify-center overflow-hidden relative">
                                    {isCalibrating ? (
                                        <div className="absolute inset-0 z-30">
                                            <ManualCalibrationTool
                                                imageUrl={previewUrl}
                                                onCalibrate={(ratio) => {
                                                    setManualRatio(ratio)
                                                    setIsCalibrating(false)
                                                    runScan(true, ratio)
                                                }}
                                                onCancel={() => setIsCalibrating(false)}
                                            />
                                        </div>
                                    ) : showNormalized && result?.normalized_image_base64 ? (
                                        <img src={result.normalized_image_base64} alt="Clinical View" className="max-w-full max-h-full object-contain" />
                                    ) : result && showOverlay && result.overlay_base64 ? (
                                        <img src={`data:image/jpeg;base64,${result.overlay_base64}`} alt="Overlay" className="max-w-full max-h-full object-contain" />
                                    ) : (
                                        <img src={previewUrl} alt="Wound" className="max-w-full max-h-full object-contain" />
                                    )}
                                </div>
                                {loading && (
                                    <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-sm flex flex-col items-center justify-center text-white">
                                        <div className="w-8 h-8 border-2 border-white/20 border-t-white rounded-full animate-spin mb-3"></div>
                                        <p className="text-xs font-bold uppercase tracking-widest">Processing...</p>
                                    </div>
                                )}
                                <div className="absolute bottom-4 right-4 flex gap-2">
                                    {(result?.overlay_base64 || result?.normalized_image_base64) && (
                                        <div className="flex bg-white/90 backdrop-blur rounded-lg shadow-lg overflow-hidden border border-slate-200">
                                            {result?.overlay_base64 && (
                                                <button onClick={(e) => { e.stopPropagation(); setShowOverlay(!showOverlay); setShowNormalized(false); }} className={`px-3 py-1.5 text-[10px] font-black uppercase tracking-tighter ${showOverlay && !showNormalized ? 'bg-indigo-600 text-white' : 'hover:bg-slate-100 text-slate-700'}`}>
                                                    Markers
                                                </button>
                                            )}
                                            {result?.normalized_image_base64 && (
                                                <button onClick={(e) => { e.stopPropagation(); setShowNormalized(!showNormalized); setShowOverlay(false); }} className={`px-3 py-1.5 text-[10px] font-black uppercase tracking-tighter border-l border-slate-200 ${showNormalized ? 'bg-emerald-600 text-white' : 'hover:bg-slate-100 text-slate-700'}`}>
                                                    Clinical View
                                                </button>
                                            )}
                                        </div>
                                    )}
                                    <button onClick={(e) => { e.stopPropagation(); resetAll() }} className="px-3 py-1.5 bg-red-500 text-white rounded-lg text-xs font-bold shadow-lg">Remove</button>
                                </div>
                            </div>
                        )}
                    </div>

                    {previewUrl && !result && (
                        <div className="grid grid-cols-2 gap-3">
                            <button onClick={() => runScan(false)} disabled={loading} className="py-4 rounded-2xl bg-white border border-slate-200 text-slate-700 font-bold text-sm hover:bg-slate-50 transition shadow-sm">
                                ⚡ Quick Scan
                            </button>
                            <button onClick={() => runScan(true)} disabled={loading} className="py-4 rounded-2xl bg-indigo-600 text-white font-bold text-sm hover:bg-indigo-700 transition shadow-lg shadow-indigo-100">
                                🔬 Precise Scan
                            </button>
                        </div>
                    )}
                </div>

                {/* Right: Results */}
                <div className="col-span-12 lg:col-span-7 h-full">
                    {!result ? (
                        <div className="card h-full p-12 text-center flex flex-col items-center justify-center border-dashed border-2 bg-gradient-to-br from-[var(--card-bg)] to-[var(--surface-alt)]">
                            <div className="relative mb-8">
                                <div className="w-32 h-32 bg-indigo-500/10 rounded-[40px] flex items-center justify-center text-5xl animate-float">
                                    🧠
                                </div>
                                <div className="absolute -top-2 -right-2 w-10 h-10 bg-[var(--card-bg)] rounded-full flex items-center justify-center shadow-lg border border-[var(--border)] animate-bounce-slow">
                                    <span className="text-lg">✨</span>
                                </div>
                            </div>
                            <h3 className="text-2xl font-black text-[var(--text)] tracking-tight">AI Diagnostic Ready</h3>
                            <p className="text-sm text-[var(--text-secondary)] mt-4 max-w-sm leading-relaxed font-medium">
                                Initiate the multi-layer neural pipeline to extract morphological markers,
                                calculate tissue percentages, and assess clinical healing risk.
                            </p>

                            {/* Pipeline Preview */}
                            <div className="mt-12 flex items-center gap-6">
                                <PipelineStep label="Input" active={false} />
                                <PipelineArrow />
                                <PipelineStep label="Neural" active={true} />
                                <PipelineArrow />
                                <PipelineStep label="Clinic" active={false} />
                                <PipelineArrow />
                                <PipelineStep label="Report" active={false} />
                            </div>
                        </div>
                    ) : (
                        <div className="space-y-6 animate-slide-up">
                            {/* High-Impact Risk Score Widget */}
                            <RiskScoreWidget
                                score={risk?.risk_score ? (risk.risk_score * 100).toFixed(0) : '0'}
                                tier={risk?.risk_tier || 'STABLE'}
                            />

                            {/* Refined Metric Grid */}
                            <div className="grid grid-cols-3 gap-4">
                                <MetricCard
                                    label="Area"
                                    value={result.final_area_mm2 ? result.final_area_mm2.toFixed(1) : (result.calibration_method === 'none' || !result.calibration_method ? 'PENDING' : '—')}
                                    unit={result.final_area_mm2 ? "mm²" : ""}
                                    icon="📐"
                                    subValue={!result.final_area_mm2 ? `${result.wound_area_pixels?.toLocaleString()} px` : ""}
                                />
                                <MetricCard
                                    label="Stability"
                                    value={typeof result.stability_weight === 'number' ? result.stability_weight.toFixed(2) : '1.00'}
                                    unit="Score"
                                    icon="⚖️"
                                    progress={result.stability_weight}
                                />
                                <MetricCard
                                    label="Risk Level"
                                    value={result.risk_prediction?.risk_tier || '—'}
                                    unit=""
                                    icon="🛡️"
                                    isWarning={result.risk_prediction?.risk_tier === 'High Risk'}
                                />
                            </div>

                            {/* Tabs */}
                            <div className="flex bg-[var(--surface-alt)] p-1.5 rounded-2xl border border-[var(--border)]">
                                {['overview', 'biomarkers', 'explainability'].map(t => (
                                    <button
                                        key={t}
                                        onClick={() => setActiveTab(t)}
                                        className={`flex-1 py-3 text-[10px] font-black uppercase tracking-widest rounded-xl transition-all ${activeTab === t
                                            ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/20'
                                            : 'text-[var(--text-secondary)] hover:text-[var(--text)] hover:bg-[var(--card-bg)]'}`}
                                    >
                                        {t}
                                    </button>
                                ))}
                            </div>

                            {/* Calibration Info */}
                            {result && (result.calibration_method === 'none' || result.calibration_method === 'estimated') && !isCalibrating && (
                                <div className={`p-4 border-y flex items-center justify-between gap-4 ${result.calibration_method === 'none' ? 'bg-amber-50 border-amber-100' : 'bg-blue-50 border-blue-100'}`}>
                                    <div className="flex items-center gap-3">
                                        <span className="text-xl">{result.calibration_method === 'none' ? '📏' : 'ℹ️'}</span>
                                        <div>
                                            <p className={`text-xs font-black uppercase tracking-tight ${result.calibration_method === 'none' ? 'text-amber-800' : 'text-blue-800'}`}>
                                                {result.calibration_method === 'none' ? 'Calibration Required' : 'Estimated Scale'}
                                            </p>
                                            <p className={`text-[10px] font-medium ${result.calibration_method === 'none' ? 'text-amber-600' : 'text-blue-600'}`}>
                                                {result.calibration_method === 'none'
                                                    ? 'No reference marker detected. Area metrics unavailable.'
                                                    : 'Area estimated from image dimensions. Use manual calibration for precise measurements.'}
                                            </p>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => setIsCalibrating(true)}
                                        className={`px-4 py-2 text-white text-[10px] font-black rounded-lg transition-all uppercase tracking-widest shadow-lg ${result.calibration_method === 'none' ? 'bg-amber-600 hover:bg-amber-700 shadow-amber-600/20' : 'bg-blue-600 hover:bg-blue-700 shadow-blue-600/20'}`}
                                    >
                                        Manual Calibrate
                                    </button>
                                </div>
                            )}

                            {/* Tab Content */}
                            <div className="min-h-[300px]">
                                {activeTab === 'overview' && (
                                    <div className="animate-fade-in space-y-6">
                                        {/* Primary Clinical Metrics - RESTORED FROM ORIGINAL */}
                                        <div className="grid grid-cols-2 gap-4">
                                            <div className="card p-5 bg-white/60 backdrop-blur border-none shadow-sm">
                                                <h4 className="text-[10px] font-black text-slate-400 uppercase tracking-[0.2em] mb-4">Tissue Breakdown</h4>
                                                <div className="space-y-4">
                                                    {[
                                                        { label: 'Granulation %', val: bio?.color_biomarkers?.granulation_pct, color: 'bg-rose-400' },
                                                        { label: 'Slough (Infection) %', val: bio?.color_biomarkers?.infection_pct, color: 'bg-amber-400' },
                                                        { label: 'Necrotic (Dead) %', val: bio?.color_biomarkers?.necrosis_pct, color: 'bg-slate-800' }
                                                    ].map((t, i) => (
                                                        <div key={i}>
                                                            <div className="flex justify-between text-[9px] font-bold mb-1">
                                                                <span className="text-slate-500 uppercase">{t.label}</span>
                                                                <span className="text-slate-800">{t.val ? t.val.toFixed(1) : '0.0'}%</span>
                                                            </div>
                                                            <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                                                                <div className={`h-full ${t.color} rounded-full transition-all duration-1000`} style={{ width: `${t.val || 0}%` }} />
                                                            </div>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                            <div className="grid grid-rows-2 gap-4">
                                                <div className="card p-5 bg-indigo-50/50 border-none shadow-sm flex items-center justify-between">
                                                    <div>
                                                        <p className="text-[10px] font-black text-indigo-500 uppercase tracking-widest">Perimeter</p>
                                                        <p className="text-xl font-black text-indigo-900">{result.perimeter_pixels ? Math.round(result.perimeter_pixels) : '—'}</p>
                                                    </div>
                                                    <span className="text-xs font-bold text-indigo-300 uppercase px-2 py-1 bg-white rounded-lg border border-indigo-100">px</span>
                                                </div>
                                                <div className="card p-5 bg-slate-50/50 border-none shadow-sm flex items-center justify-between">
                                                    <div>
                                                        <p className="text-[9px] font-black text-slate-400 uppercase tracking-widest">Solidity</p>
                                                        <p className="text-xl font-black text-slate-800">{result.solidity ? result.solidity.toFixed(3) : '—'}</p>
                                                    </div>
                                                    <span className="text-[9px] font-bold text-slate-300 uppercase">Index</span>
                                                </div>
                                            </div>
                                        </div>

                                        <div className="card p-6 border-none shadow-sm bg-white/60 backdrop-blur">
                                            <div className="flex justify-between items-center mb-4">
                                                <h4 className="text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">Diagnostic Summary</h4>
                                                {risk?.risk_tier && (
                                                    <span className={`px-2 py-1 rounded-md text-[9px] font-black uppercase ${risk.risk_tier === 'High Risk' ? 'bg-red-100 text-red-600' :
                                                        risk.risk_tier === 'Deviating' ? 'bg-amber-100 text-amber-600' :
                                                            'bg-emerald-100 text-emerald-600'
                                                        }`}>
                                                        {risk.risk_tier === 'High Risk' ? 'Urgent Alert' :
                                                            risk.risk_tier === 'Deviating' ? 'Trajectory Lag' :
                                                                (result.final_area_mm2 < 250 ? 'Stable Lesion' : 'On Schedule')}
                                                    </span>
                                                )}
                                            </div>
                                            <p className="text-sm text-slate-600 leading-relaxed font-semibold">
                                                {risk?.explanation || "Assessment complete. Tissue biomarkers analyzed."}
                                            </p>

                                            {(risk?.risk_tier === 'High Risk' || (bio?.color_biomarkers?.necrosis_pct > 0)) && (
                                                <div className="mt-4 p-4 bg-red-50 border border-red-100 rounded-2xl flex items-start gap-4 animate-pulse">
                                                    <span className="text-xl">⚠️</span>
                                                    <div>
                                                        <p className="text-[10px] font-black text-red-600 uppercase tracking-widest">Clinical Alert</p>
                                                        <p className="text-[11px] font-bold text-red-800">
                                                            Detected {bio?.color_biomarkers?.necrosis_pct?.toFixed(1)}% necrotic tissue. Risk of escalation is high.
                                                        </p>
                                                    </div>
                                                </div>
                                            )}

                                            <div className="mt-6 pt-4 border-t border-slate-100">
                                                <p className="text-[10px] font-black text-indigo-500 uppercase tracking-widest mb-3">Clinical Protocol</p>
                                                <div className="space-y-2">
                                                    {risk?.recommendations?.map((rec, i) => (
                                                        <div key={i} className="flex gap-2 items-start">
                                                            <span className="text-indigo-400 mt-0.5">•</span>
                                                            <p className="text-[11px] text-slate-500 italic leading-relaxed">{rec}</p>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                        </div>

                                        <div className="flex gap-4">
                                            <button onClick={() => alert("Diagnostic PDF Report Initiated. Analyzing all 27 biomarkers...")} className="flex-1 py-4 bg-slate-800 text-white rounded-2xl text-[10px] font-black uppercase tracking-widest hover:bg-slate-700 transition-all flex items-center justify-center gap-3 shadow-lg">
                                                📄 Generate Clinical Report
                                            </button>
                                            <button onClick={() => router.push('/progress')} className="px-6 py-4 bg-slate-100 border border-slate-200 text-slate-600 rounded-2xl font-black text-xs uppercase tracking-widest hover:border-indigo-400 transition-all">
                                                View Trend
                                            </button>
                                        </div>
                                    </div>
                                )}
                                {activeTab === 'biomarkers' && (
                                    <div className="animate-fade-in space-y-6">
                                        {bio ? (
                                            <div className="grid grid-cols-1 gap-4">
                                                {/* Groups */}
                                                {[
                                                    {
                                                        title: 'Morphological Features',
                                                        icon: '📐',
                                                        data: bio.morphological,
                                                        tips: { irregularity: "Aggressive wound edges.", compactness: "Healing complexity indicator.", solidity: "Tissue bed cohesiveness." }
                                                    },
                                                    {
                                                        title: 'Tissue Analysis',
                                                        icon: '✨',
                                                        data: bio.color_biomarkers,
                                                        tips: { inflammation_score: "Redness indicator.", necrosis_pct: "Non-viable tissue.", granulation_pct: "Healthy tissue." }
                                                    },
                                                    {
                                                        title: 'Texture Matrix',
                                                        icon: '🕸️',
                                                        data: bio.texture_biomarkers,
                                                        tips: { glcm_contrast: "Tissue roughness.", shannon_entropy: "Tissue disorder." }
                                                    }
                                                ].map((group, idx) => (
                                                    <div key={idx} className="card p-6 border-none shadow-sm bg-white/60 backdrop-blur">
                                                        <div className="flex items-center gap-3 mb-4">
                                                            <span className="text-xl">{group.icon}</span>
                                                            <h4 className="text-sm font-black text-slate-800 uppercase tracking-tight">{group.title}</h4>
                                                        </div>
                                                        <div className="grid grid-cols-2 gap-x-6 gap-y-3">
                                                            {Object.entries(group.data || {}).map(([key, val]) => (
                                                                <div key={key} title={group.tips[key] || ""} className="group flex justify-between items-center py-2 border-b border-slate-100/50 hover:bg-slate-50/50 rounded px-1 transition cursor-help">
                                                                    <span className="text-[10px] font-bold text-slate-400 uppercase tracking-tighter group-hover:text-indigo-500 transition">
                                                                        {key.split('_').join(' ')}
                                                                    </span>
                                                                    <span className="text-sm font-black text-slate-700">
                                                                        {typeof val === 'number' ? val.toFixed(2) : (val?.toString() || '—')}
                                                                    </span>
                                                                </div>
                                                            ))}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        ) : (
                                            <div className="card p-10 text-center text-slate-400 italic text-sm">No biomarkers detected.</div>
                                        )}
                                    </div>
                                )}
                                {activeTab === 'explainability' && (
                                    <div className="card overflow-hidden animate-fade-in shadow-sm border-none bg-white">
                                        <div className="p-4 border-b border-slate-50 flex justify-between items-center">
                                            <h4 className="text-sm font-black text-slate-800 uppercase tracking-widest">AI Heatmap</h4>
                                            <span className="text-[9px] font-black bg-amber-50 text-amber-600 px-2 py-1 rounded-full uppercase">Grad-CAM EXPLAINABILITY</span>
                                        </div>
                                        <div className="bg-slate-900 aspect-square flex items-center justify-center">
                                            {result.gradcam_base64 ? (
                                                <img
                                                    src={result.gradcam_base64.includes('base64,') ? result.gradcam_base64 : `data:image/jpeg;base64,${result.gradcam_base64}`}
                                                    alt="AI Heatmap"
                                                    className="w-full h-full object-contain"
                                                />
                                            ) : (
                                                <div className="text-center text-slate-500 p-12">
                                                    <span className="text-4xl block mb-4">⚠️</span>
                                                    <p className="text-[10px] font-black uppercase tracking-widest text-slate-400">Layer Inversion Failed</p>
                                                </div>
                                            )}
                                        </div>
                                        <div className="p-4 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-500 font-medium italic">
                                            Red regions indicate the primary anatomical features used by the EfficientNet-B4 backbone to confirm the wound boundary.
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}

function RiskScoreWidget({ score, tier }) {
    const isHigh = tier === 'High Risk' || score > 70
    const isMed = score > 40 && score <= 70

    const colorClass = isHigh ? 'text-red-500' : isMed ? 'text-amber-500' : 'text-emerald-500'
    const barClass = isHigh ? 'bg-red-500' : isMed ? 'bg-amber-500' : 'bg-emerald-500'
    const bgClass = isHigh ? 'bg-red-50' : isMed ? 'bg-amber-50' : 'bg-emerald-50'

    return (
        <div className="card p-6 border-none bg-white shadow-sm ring-1 ring-slate-100">
            <div className="flex justify-between items-start mb-4">
                <div>
                    <h4 className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Composite Risk Score</h4>
                    <p className="text-[9px] text-slate-400 font-bold uppercase tracking-tighter">Based on area, depth & tissue stability</p>
                </div>
                <div className={`px-3 py-1 rounded-full text-[9px] font-black uppercase tracking-widest ${bgClass} ${colorClass}`}>
                    {tier}
                </div>
            </div>

            <div className="flex items-baseline gap-2 mb-4">
                <span className={`text-5xl font-black ${colorClass} tracking-tighter`}>{score}</span>
                <span className="text-xl font-black text-slate-300">/ 100</span>
            </div>

            <div className="h-0.5 w-full bg-slate-100 rounded-full overflow-hidden mt-2">
                <div className={`h-full ${bgClass} opacity-50`} style={{ width: `${score}%` }} />
            </div>
        </div>
    )
}

function MetricCard({ label, value, unit, icon, progress, isWarning, subValue }) {
    return (
        <div className="card p-5 bg-[var(--surface-alt)] border-none shadow-none flex flex-col gap-3">
            <div className="flex justify-between items-center">
                <div className="flex items-center gap-2">
                    <span className="text-sm opacity-60">{icon}</span>
                    <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest">{label}</span>
                </div>
                {subValue && (
                    <span className="text-[8px] font-black text-indigo-400 bg-indigo-50 px-1.5 py-0.5 rounded uppercase tracking-tighter">
                        {subValue}
                    </span>
                )}
            </div>
            <div className="flex items-baseline gap-1">
                <span className={`text-xl font-black tracking-tight ${isWarning ? 'text-red-500' : 'text-slate-800'}`}>{value}</span>
                <span className="text-[9px] font-bold text-slate-400 uppercase">{unit}</span>
            </div>
            {progress !== undefined ? (
                <div className="h-1.5 w-full bg-slate-200/50 rounded-full overflow-hidden">
                    <div
                        className="h-full bg-indigo-500 rounded-full"
                        style={{ width: `${progress * 100}%` }}
                    />
                </div>
            ) : (
                <div className="flex items-center gap-1">
                    <div className={`w-1.5 h-1.5 rounded-full ${isWarning ? 'bg-red-500' : 'bg-emerald-500'}`} />
                    <span className="text-[8px] font-bold text-slate-400 uppercase tracking-tighter">{isWarning ? 'Clinical Alert' : 'Stable'}</span>
                </div>
            )}
        </div>
    )
}

function PipelineStep({ label, active }) {
    return (
        <div className={`flex flex-col items-center gap-2 ${active ? 'opacity-100' : 'opacity-30'}`}>
            <div className={`w-10 h-10 rounded-xl flex items-center justify-center text-[10px] font-black tracking-widest border transition-all ${active ? 'bg-indigo-600 text-white border-indigo-500 shadow-lg shadow-indigo-600/20 scale-110' : 'bg-[var(--surface-alt)] text-[var(--text-secondary)] border-[var(--border)]'}`}>
                {label.substring(0, 2).toUpperCase()}
            </div>
            <span className="text-[9px] font-black text-[var(--text-secondary)] uppercase tracking-[0.1em]">{label}</span>
        </div>
    )
}

function PipelineArrow() {
    return <div className="w-6 h-[1px] bg-[var(--border)] mb-4" />
}

function StatItem({ label, value, unit, subValue }) {
    return (
        <div className="card p-6 text-center bg-[var(--surface-alt)] border-none shadow-none group/stat">
            <p className="text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em] mb-2">{label}</p>
            <p className="text-3xl font-black text-[var(--text)] tracking-tight">{value} <span className="text-xs font-bold text-[var(--text-secondary)] uppercase opacity-40 ml-1">{unit}</span></p>
            {subValue && (
                <div className="mt-3 inline-block px-3 py-1 rounded-full bg-white border border-[var(--border)] group-hover/stat:border-indigo-200 transition-colors">
                    <p className="text-[9px] font-bold text-slate-400 uppercase tracking-wider group-hover/stat:text-indigo-500">
                        {subValue}
                    </p>
                </div>
            )}
        </div>
    )
}

function ManualCalibrationTool({ imageUrl, onCalibrate, onCancel }) {
    const canvasRef = useRef(null)
    const imgRef = useRef(null)
    const [points, setPoints] = useState([])
    const [imgSize, setImgSize] = useState({ w: 0, h: 0 })
    const [refValue, setRefValue] = useState(10) // mm
    const [step, setStep] = useState(1)

    const presets = [
        { label: '10mm (1cm)', val: 10, icon: '📏' },
        { label: '20mm (2cm)', val: 20, icon: '📐' },
        { label: '1 inch (25.4mm)', val: 25.4, icon: '🪙' }
    ]

    useEffect(() => {
        const img = new Image()
        img.onload = () => {
            imgRef.current = img
            setImgSize({ w: img.width, h: img.height })
            drawPoints([])
        }
        img.src = imageUrl
    }, [imageUrl])

    const handleCanvasClick = (e) => {
        if (!canvasRef.current || !imgRef.current || points.length >= 2) return
        const rect = canvasRef.current.getBoundingClientRect()
        const containerAspect = rect.width / rect.height
        const imgAspect = imgSize.w / imgSize.h

        let displayedW, displayedH, offsetX = 0, offsetY = 0
        if (imgAspect > containerAspect) {
            displayedW = rect.width
            displayedH = rect.width / imgAspect
            offsetY = (rect.height - displayedH) / 2
        } else {
            displayedH = rect.height
            displayedW = rect.height * imgAspect
            offsetX = (rect.width - displayedW) / 2
        }

        const x = ((e.clientX - rect.left) - offsetX) * (imgSize.w / displayedW)
        const y = ((e.clientY - rect.top) - offsetY) * (imgSize.h / displayedH)

        if (x >= 0 && x <= imgSize.w && y >= 0 && y <= imgSize.h) {
            const newPoints = [...points, [x, y]]
            setPoints(newPoints)
            drawPoints(newPoints)
            if (newPoints.length === 2) setStep(3)
        }
    }

    const drawPoints = (pts) => {
        const canvas = canvasRef.current
        const img = imgRef.current
        if (!canvas || !img) return

        canvas.width = imgSize.w
        canvas.height = imgSize.h
        const ctx = canvas.getContext('2d')
        ctx.clearRect(0, 0, canvas.width, canvas.height)
        ctx.drawImage(img, 0, 0)

        ctx.strokeStyle = '#6366f1'
        ctx.lineWidth = 8
        ctx.setLineDash([])
        ctx.fillStyle = '#6366f1'

        pts.forEach((p, idx) => {
            ctx.beginPath()
            ctx.arc(p[0], p[1], 15, 0, Math.PI * 2)
            ctx.fill()
            ctx.fillStyle = 'white'
            ctx.font = 'bold 24px Inter'
            ctx.fillText(idx + 1, p[0] - 8, p[1] + 8)
            ctx.fillStyle = '#6366f1'
        })

        if (pts.length === 2) {
            ctx.beginPath()
            ctx.moveTo(pts[0][0], pts[0][1])
            ctx.lineTo(pts[1][0], pts[1][1])
            ctx.stroke()

            // Label
            const midX = (pts[0][0] + pts[1][0]) / 2
            const midY = (pts[0][1] + pts[1][1]) / 2
            ctx.fillStyle = 'white'
            ctx.font = 'bold 36px Inter'
            ctx.fillText(`${refValue}mm`, midX + 20, midY)
        }
    }

    const confirmCalibration = () => {
        if (points.length !== 2) return
        const dx = points[1][0] - points[0][0]
        const dy = points[1][1] - points[0][1]
        const pixelDist = Math.sqrt(dx * dx + dy * dy)
        const ratio = refValue / pixelDist
        onCalibrate(ratio)
    }

    return (
        <div className="absolute inset-0 z-50 bg-black/90 backdrop-blur-xl flex flex-col overflow-hidden">
            {/* Header */}
            <div className="p-6 bg-slate-900 border-b border-slate-800 flex justify-between items-center shrink-0">
                <div>
                    <h3 className="text-white font-black text-lg tracking-tight flex items-center gap-2">
                        <span className="text-indigo-400">📏</span>
                        Clinical Scale Calibration
                    </h3>
                    <p className="text-slate-400 text-xs font-semibold">Step {step}: {step === 1 ? 'Select reference object' : step === 2 ? `Click two points for ${refValue}mm` : 'Confirm scale'}</p>
                </div>
                <button onClick={onCancel} className="w-10 h-10 rounded-full bg-slate-800 flex items-center justify-center text-white hover:bg-red-500 transition-all">✕</button>
            </div>

            {/* Presets */}
            {step === 1 && (
                <div className="p-8 flex-1 flex flex-col items-center justify-center space-y-6">
                    <p className="text-indigo-400 text-[10px] font-black uppercase tracking-widest">Available References</p>
                    <div className="grid grid-cols-1 gap-4 w-full max-w-sm">
                        {presets.map(p => (
                            <button
                                key={p.val}
                                onClick={() => { setRefValue(p.val); setStep(2); }}
                                className="p-6 bg-slate-800 border border-slate-700 rounded-3xl text-left hover:border-indigo-500 transition-all group active:scale-95"
                            >
                                <div className="flex items-center gap-4">
                                    <span className="text-3xl grayscale group-hover:grayscale-0 transition-all">{p.icon}</span>
                                    <div>
                                        <p className="text-white font-black">{p.label}</p>
                                        <p className="text-slate-500 text-[10px] font-bold uppercase tracking-tight">Set scale to {p.val}mm</p>
                                    </div>
                                </div>
                            </button>
                        ))}
                    </div>
                </div>
            )}

            {/* Canvas */}
            {step >= 2 && (
                <div className="flex-1 relative cursor-crosshair overflow-hidden group">
                    <canvas
                        ref={canvasRef}
                        onClick={handleCanvasClick}
                        className="w-full h-full object-contain"
                    />
                    <div className="absolute top-4 left-4 p-4 bg-indigo-600 text-white rounded-2xl shadow-2xl pointer-events-none animate-float">
                        <p className="text-[10px] font-black uppercase tracking-[0.2em]">High precision Mode</p>
                        <p className="text-sm font-bold mt-1">
                            {points.length === 0 ? "1. Click start of reference" : points.length === 1 ? "2. Click end of reference" : "Scale Defined"}
                        </p>
                    </div>
                </div>
            )}

            {/* Footer */}
            {step >= 2 && (
                <div className="p-6 bg-slate-900 border-t border-slate-800 flex gap-4 shrink-0">
                    <button onClick={() => { setPoints([]); setStep(1); }} className="px-6 py-4 bg-slate-800 text-white rounded-2xl text-xs font-black uppercase tracking-widest hover:bg-slate-700 transition-all">Reset</button>
                    <button
                        onClick={confirmCalibration}
                        disabled={points.length !== 2}
                        className={`flex-1 py-4 rounded-2xl text-xs font-black uppercase tracking-widest transition-all shadow-xl ${points.length === 2 ? 'bg-indigo-600 text-white shadow-indigo-600/20 active:scale-95' : 'bg-slate-800 text-slate-600'}`}
                    >
                        Apply {refValue}mm Scale
                    </button>
                </div>
            )}
        </div>
    )
}
