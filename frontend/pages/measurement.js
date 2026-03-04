import { useState, useRef, useEffect } from 'react'
import axios from 'axios'
import { useRouter } from 'next/router'

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001'

export default function MeasurementPage() {
  const router = useRouter()
  const { sessionId } = router.query
  const [image, setImage] = useState(null)
  const [imageUrl, setImageUrl] = useState(null)
  const [canvas, setCanvas] = useState(null)
  const [drawing, setDrawing] = useState(false)
  const [annotationPoints, setAnnotationPoints] = useState([])
  const [uploading, setUploading] = useState(false)
  const [processing, setProcessing] = useState(false)
  const canvasRef = useRef(null)

  useEffect(() => {
    if (canvasRef.current) {
      setCanvas(canvasRef.current)
      const ctx = canvasRef.current.getContext('2d')
      if (ctx && imageUrl) {
        const img = new Image()
        img.onload = () => {
          canvasRef.current.width = img.width
          canvasRef.current.height = img.height
          ctx.drawImage(img, 0, 0)
        }
        img.src = imageUrl
      }
    }
  }, [imageUrl])

  const handleImageUpload = async (e) => {
    const file = e.target.files[0]
    if (!file) return

    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('file', file)

      const response = await axios.post(
        `${API}/api/images/upload`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      )

      setImage(response.data)
      setImageUrl(`${API}${response.data.image_url}`)

      // Detect marker
      // TODO: Implement marker detection API call
    } catch (error) {
      console.error('Failed to upload image:', error)
      alert('Failed to upload image')
    } finally {
      setUploading(false)
    }
  }

  const startDrawing = (e) => {
    if (!canvas) return
    setDrawing(true)
    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const point = [x, y]
    setAnnotationPoints([point])
  }

  const draw = (e) => {
    if (!drawing || !canvas) return
    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const point = [x, y]

    setAnnotationPoints([...annotationPoints, point])

    const ctx = canvas.getContext('2d')
    if (ctx && annotationPoints.length > 0) {
      ctx.strokeStyle = '#ef4444'
      ctx.lineWidth = 2
      ctx.lineJoin = 'round'
      ctx.lineCap = 'round'
      const lastPoint = annotationPoints[annotationPoints.length - 1]
      ctx.beginPath()
      ctx.moveTo(lastPoint[0], lastPoint[1])
      ctx.lineTo(x, y)
      ctx.stroke()
    }
  }

  const stopDrawing = () => {
    setDrawing(false)
  }

  const clearAnnotation = () => {
    setAnnotationPoints([])
    if (canvas && imageUrl) {
      const ctx = canvas.getContext('2d')
      const img = new Image()
      img.onload = () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height)
        ctx.drawImage(img, 0, 0)
      }
      img.src = imageUrl
    }
  }

  const submitMeasurement = async () => {
    if (!sessionId || annotationPoints.length < 3) {
      alert('Please draw a wound boundary (at least 3 points)')
      return
    }

    setProcessing(true)
    try {
      const response = await axios.post(
        `${API}/api/wounds/measurements`,
        {
          session_id: parseInt(sessionId),
          image_id: image?.image_id || 1, // Placeholder
          annotation_data: {
            points: annotationPoints,
          },
        }
      )

      alert('Measurement saved successfully!')
      router.push(`/dashboard?sessionId=${sessionId}`)
    } catch (error) {
      console.error('Failed to submit measurement:', error)
      alert('Failed to submit measurement: ' + (error.response?.data?.detail || error.message))
    } finally {
      setProcessing(false)
    }
  }

  return (
    <div className="animate-fade-in group">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between mb-10 gap-6">
        <div>
          <h1 className="text-3xl font-black text-[var(--text)] tracking-tight">Manual Measurement</h1>
          <div className="flex items-center gap-3 mt-2">
            <p className="text-sm text-[var(--text-secondary)] font-medium">Digital wound boundary annotation and area calculation</p>
            {sessionId && (
              <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20">
                <span className="w-1.5 h-1.5 rounded-full bg-indigo-500 animate-pulse" />
                <span className="text-[10px] font-black text-indigo-500 uppercase tracking-widest">
                  Active Session: #{sessionId}
                </span>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="card p-8 bg-gradient-to-br from-[var(--card-bg)] to-[var(--surface-alt)]">
        {/* Image Upload Zone */}
        {!imageUrl && (
          <div className="mb-10">
            <label className="block text-[10px] font-black text-[var(--text-secondary)] uppercase tracking-[0.2em] mb-4">
              Input Diagnostic Image
            </label>
            <div className="relative group">
              <input
                type="file"
                accept="image/*"
                onChange={handleImageUpload}
                disabled={uploading}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10"
              />
              <div className={`p-16 border-2 border-dashed rounded-[32px] text-center transition-all ${uploading ? 'bg-[var(--surface-alt)] border-indigo-500/20' : 'bg-[var(--card-bg)] border-[var(--border)] group-hover:border-indigo-500/50 group-hover:bg-indigo-500/5'}`}>
                <div className="w-20 h-20 bg-indigo-500/10 rounded-2xl flex items-center justify-center mx-auto mb-6 text-4xl animate-float">
                  {uploading ? '⏳' : '📸'}
                </div>
                <p className="text-base font-black text-[var(--text)] tracking-tight">{uploading ? 'Processing Image...' : 'Drop image here or click to browse'}</p>
                <p className="text-xs text-[var(--text-secondary)] mt-3 font-medium opacity-60">Calibration requires a 10mm digital reference marker in-frame</p>
              </div>
            </div>
          </div>
        )}

        {/* Canvas for Annotation */}
        {imageUrl && (
          <div className="animate-slide-up">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-xs font-black text-[var(--text)] uppercase tracking-widest">Wound Perimeter Definition</h3>
              <div className="flex items-center gap-3">
                <span className="text-[10px] font-black text-indigo-500 bg-indigo-500/10 px-3 py-1 rounded-full border border-indigo-500/20">
                  {annotationPoints.length} DATA POINTS
                </span>
                <button onClick={() => setImageUrl(null)} className="text-[10px] font-black text-[var(--text-secondary)] hover:text-red-500 transition-colors uppercase tracking-widest">Replace Image</button>
              </div>
            </div>

            <div className="flex justify-center">
              <div className="card overflow-hidden bg-slate-900 border-none shadow-2xl shadow-indigo-500/10 ring-1 ring-white/5 inline-block">
                <canvas
                  ref={canvasRef}
                  onMouseDown={startDrawing}
                  onMouseMove={draw}
                  onMouseUp={stopDrawing}
                  onMouseLeave={stopDrawing}
                  className="cursor-crosshair block"
                />
              </div>
            </div>

            <div className="mt-10 flex flex-col md:flex-row md:items-center justify-between gap-8 border-t border-[var(--border)] pt-8">
              <div className="flex items-start gap-4 flex-1">
                <div className="w-10 h-10 rounded-full bg-indigo-500/10 flex items-center justify-center text-indigo-500 shrink-0">
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <p className="text-xs text-[var(--text-secondary)] font-medium leading-relaxed italic opacity-80">
                  Click and drag to precisely trace the wound boundaries. The neural engine will calculate the surface area based on the marker calibration.
                </p>
              </div>
              <div className="flex gap-4">
                <button
                  onClick={clearAnnotation}
                  className="px-8 py-3.5 bg-[var(--surface-alt)] border border-[var(--border)] text-[var(--text)] text-xs font-black rounded-xl hover:bg-[var(--card-bg)] hover:border-indigo-500/30 transition-all uppercase tracking-[0.15em] shadow-lg shadow-black/5"
                >
                  Clear Path
                </button>
                <button
                  onClick={submitMeasurement}
                  disabled={processing || annotationPoints.length < 3}
                  className="px-10 py-3.5 bg-indigo-600 text-white text-xs font-black rounded-xl hover:bg-indigo-700 transition-all shadow-xl shadow-indigo-600/30 uppercase tracking-[0.15em] disabled:opacity-40 disabled:shadow-none"
                >
                  {processing ? 'Calculating...' : 'Confirm Analysis'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Empty State */}
        {!imageUrl && (
          <div className="py-12 flex flex-col items-center opacity-20">
            <div className="w-1 h-20 bg-gradient-to-b from-indigo-500/0 via-indigo-500/20 to-indigo-500/0" />
            <div className="text-[10px] font-black text-[var(--text-secondary)] mt-6 uppercase tracking-[0.3em]">Hardware Pipeline Standby</div>
          </div>
        )}
      </div>
    </div>
  )
}

