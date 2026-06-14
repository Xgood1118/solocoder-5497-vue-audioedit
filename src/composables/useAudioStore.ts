import { reactive, ref } from 'vue'

export interface AudioFile {
  id: string
  name: string
  duration: number
  sampleRate: number
  channels: number
  format: string
  url: string
  size: number
  waveform?: number[]
}

export interface Track {
  id: string
  fileId: string
  name: string
  volume: number
  muted: boolean
  solo: boolean
  color: string
  offset: number
}

export interface BatchTask {
  id: string
  name: string
  type: string
  status: 'pending' | 'processing' | 'completed' | 'failed' | 'completed_with_errors'
  progress: number
  total: number
  error?: string
}

export interface Selection {
  start: number
  end: number
}

export type EditTool = 'select' | 'cut' | 'delete' | 'silence' | 'copy' | 'paste' | 'move' | 'fadein' | 'fadeout' | 'volume'

const state = reactive({
  activeFileId: null as string | null,
  files: {} as Record<string, AudioFile>,
  tracks: [] as Track[],
  selection: null as Selection | null,
  canUndo: false,
  canRedo: false,
  isLoading: false,
  batchTasks: [] as BatchTask[],
  pendingBatchOps: [] as Array<{ type: string; file_id: string; params: Record<string, unknown> }>,
  activeTool: 'select' as EditTool,
  volumeDb: 0,
  isPlaying: false,
  currentTime: 0,
  zoomLevel: 1,
  showExportDialog: false,
  showBatchPanel: false,
  showProcessPanel: true,
  showTimeline: true,
})

function generateId(): string {
  return Date.now().toString(36) + Math.random().toString(36).substring(2, 8)
}

async function uploadFile(file: File): Promise<AudioFile> {
  state.isLoading = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await fetch('/api/upload', { method: 'POST', body: formData })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Upload failed: ${res.statusText}`)
    }
    const data = await res.json()
    const audioFile: AudioFile = {
      id: data.id,
      name: data.filename || file.name,
      duration: data.duration || 0,
      sampleRate: data.sample_rate || 44100,
      channels: data.channels || 2,
      format: file.name.split('.').pop()?.toLowerCase() || 'wav',
      url: `/api/audio/${data.id}`,
      size: file.size,
      waveform: data.waveform,
    }
    state.files[audioFile.id] = audioFile
    state.activeFileId = audioFile.id
    state.canUndo = false
    state.canRedo = false
    addTrack(audioFile.id)
    return audioFile
  } finally {
    state.isLoading = false
  }
}

async function editAudio(fileId: string, operation: string, params: Record<string, unknown>): Promise<void> {
  state.isLoading = true
  try {
    const res = await fetch('/api/edit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_id: fileId, operation, params }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Edit failed: ${res.statusText}`)
    }
    const data = await res.json()
    if (state.files[fileId]) {
      state.files[fileId].duration = data.duration
      state.files[fileId].waveform = data.waveform
    }
    state.canUndo = true
    state.canRedo = false
  } finally {
    state.isLoading = false
  }
}

async function processAudio(fileId: string, processType: string, params: Record<string, unknown>): Promise<any> {
  state.isLoading = true
  try {
    const res = await fetch('/api/process', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_id: fileId, operation: processType, params }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Process failed: ${res.statusText}`)
    }
    const data = await res.json()
    if (data.duration !== undefined && state.files[fileId]) {
      state.files[fileId].duration = data.duration
      state.files[fileId].waveform = data.waveform
      state.canUndo = true
      state.canRedo = false
    }
    return data
  } finally {
    state.isLoading = false
  }
}

async function mixTracks(tracks: Array<{ file_id: string; start_ms?: number; volume?: number; muted?: boolean }>): Promise<string> {
  state.isLoading = true
  try {
    const res = await fetch('/api/mix', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tracks }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Mix failed: ${res.statusText}`)
    }
    const data = await res.json()
    const mixedId = data.file_id
    const mixedFile: AudioFile = {
      id: mixedId,
      name: `mix_${mixedId.slice(0, 8)}.wav`,
      duration: data.duration,
      sampleRate: 44100,
      channels: 2,
      format: 'wav',
      url: `/api/audio/${mixedId}`,
      size: 0,
      waveform: data.waveform,
    }
    state.files[mixedId] = mixedFile
    state.activeFileId = mixedId
    state.canUndo = false
    state.canRedo = false
    addTrack(mixedId)
    return mixedId
  } finally {
    state.isLoading = false
  }
}

async function exportAudio(fileId: string, options: {
  format: string
  bitrate?: number
  sampleRate?: number
  channels?: number
}): Promise<string> {
  state.isLoading = true
  try {
    const res = await fetch('/api/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        file_id: fileId,
        format: options.format,
        bitrate: options.bitrate,
        sample_rate: options.sampleRate,
        channels: options.channels,
      }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Export failed: ${res.statusText}`)
    }
    const data = await res.json()
    return data.export_id
  } finally {
    state.isLoading = false
  }
}

function downloadExport(exportId: string, filename?: string): void {
  const a = document.createElement('a')
  a.href = `/api/download/${exportId}`
  a.download = filename || `export_${exportId.slice(0, 8)}`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
}

async function undo(fileId: string): Promise<void> {
  if (!fileId) return
  state.isLoading = true
  try {
    const res = await fetch(`/api/undo/${fileId}`, { method: 'POST' })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Undo failed: ${res.statusText}`)
    }
    const data = await res.json()
    if (state.files[fileId]) {
      state.files[fileId].duration = data.duration
      state.files[fileId].waveform = data.waveform
    }
    state.canRedo = true
    state.canUndo = data.can_undo !== false
  } finally {
    state.isLoading = false
  }
}

async function redo(fileId: string): Promise<void> {
  if (!fileId) return
  state.isLoading = true
  try {
    const res = await fetch(`/api/redo/${fileId}`, { method: 'POST' })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Redo failed: ${res.statusText}`)
    }
    const data = await res.json()
    if (state.files[fileId]) {
      state.files[fileId].duration = data.duration
      state.files[fileId].waveform = data.waveform
    }
    state.canUndo = true
    state.canRedo = data.can_redo !== false
  } finally {
    state.isLoading = false
  }
}

function addTrack(fileId: string): void {
  const colors = ['#e94560', '#533483', '#0f3460', '#1a5276', '#2ecc71', '#f39c12']
  state.tracks.push({
    id: generateId(),
    fileId,
    name: state.files[fileId]?.name || 'Track',
    volume: 0,
    muted: false,
    solo: false,
    color: colors[state.tracks.length % colors.length],
    offset: 0,
  })
}

function removeTrack(trackId: string): void {
  const idx = state.tracks.findIndex(t => t.id === trackId)
  if (idx !== -1) state.tracks.splice(idx, 1)
}

function toggleTrackMute(trackId: string): void {
  const track = state.tracks.find(t => t.id === trackId)
  if (track) track.muted = !track.muted
}

function toggleTrackSolo(trackId: string): void {
  const track = state.tracks.find(t => t.id === trackId)
  if (track) track.solo = !track.solo
}

function setTrackVolume(trackId: string, volumeDb: number): void {
  const track = state.tracks.find(t => t.id === trackId)
  if (track) track.volume = volumeDb
}

function setTrackOffset(trackId: string, offsetMs: number): void {
  const track = state.tracks.find(t => t.id === trackId)
  if (track) track.offset = offsetMs
}

function setActiveTool(tool: EditTool): void {
  state.activeTool = tool
}

function setVolumeDb(db: number): void {
  state.volumeDb = db
}

function setSelection(sel: Selection | null): void {
  state.selection = sel
}

function setZoomLevel(level: number): void {
  state.zoomLevel = level
}

async function startBatchTask(operations: Array<{ type: string; file_id: string; params: Record<string, unknown> }>, name?: string): Promise<string> {
  state.isLoading = true
  try {
    const res = await fetch('/api/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ operations }),
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }))
      throw new Error(err.error || `Batch failed: ${res.statusText}`)
    }
    const data = await res.json()
    const task: BatchTask = {
      id: data.task_id,
      name: name || `批处理 ${data.task_id.slice(0, 6)}`,
      type: 'batch',
      status: 'processing',
      progress: 0,
      total: data.total,
    }
    state.batchTasks.unshift(task)
    return data.task_id
  } finally {
    state.isLoading = false
  }
}

async function pollBatchStatus(taskId: string): Promise<BatchTask | null> {
  try {
    const res = await fetch(`/api/batch/${taskId}/status`)
    if (!res.ok) return null
    const data = await res.json()
    const task = state.batchTasks.find(t => t.id === taskId)
    if (task) {
      task.status = data.status
      task.progress = data.progress
      task.total = data.total
      if (data.status === 'completed' || data.status === 'completed_with_errors') {
        if (data.errors && data.errors.length > 0) {
          task.error = data.errors.map((e: any) => e.error).join('; ')
        }
      }
    }
    return task
  } catch {
    return null
  }
}

function updateBatchTask(taskId: string, update: Partial<BatchTask>): void {
  const task = state.batchTasks.find(t => t.id === taskId)
  if (task) Object.assign(task, update)
}

function removeBatchTask(taskId: string): void {
  const idx = state.batchTasks.findIndex(t => t.id === taskId)
  if (idx !== -1) state.batchTasks.splice(idx, 1)
}

function setActiveFileId(id: string | null): void {
  state.activeFileId = id
}

function refreshWaveform(fileId: string): void {
  const file = state.files[fileId]
  if (file && file.url) {
    file.url = `/api/audio/${fileId}?t=${Date.now()}`
  }
}

function addPendingBatchOp(op: { type: string; file_id: string; params: Record<string, unknown> }): void {
  state.pendingBatchOps.push(op)
}

function clearPendingBatchOps(): void {
  state.pendingBatchOps.splice(0, state.pendingBatchOps.length)
}

async function runPendingBatch(): Promise<string | null> {
  if (state.pendingBatchOps.length === 0) return null
  const ops = [...state.pendingBatchOps]
  state.pendingBatchOps.splice(0, state.pendingBatchOps.length)
  return startBatchTask(ops)
}

export function useAudioStore() {
  return {
    state,
    uploadFile,
    editAudio,
    processAudio,
    mixTracks,
    exportAudio,
    downloadExport,
    undo,
    redo,
    addTrack,
    removeTrack,
    toggleTrackMute,
    toggleTrackSolo,
    setTrackVolume,
    setTrackOffset,
    setActiveTool,
    setVolumeDb,
    setSelection,
    setZoomLevel,
    startBatchTask,
    pollBatchStatus,
    updateBatchTask,
    removeBatchTask,
    setActiveFileId,
    refreshWaveform,
    addPendingBatchOp,
    clearPendingBatchOps,
    runPendingBatch,
  }
}
