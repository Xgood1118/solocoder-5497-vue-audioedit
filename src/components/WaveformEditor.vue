<template>
  <div class="glass-panel rounded-lg overflow-hidden flex flex-col h-full">
    <div class="flex items-center justify-between px-4 py-2 border-b border-brand-muted/20">
      <div class="flex items-center gap-2">
        <span class="text-xs text-white/60 font-sans">波形编辑器</span>
        <span v-if="activeFile" class="text-xs text-white/40 font-mono truncate max-w-[200px]">
          {{ activeFile.name }}
        </span>
      </div>
      <div class="flex items-center gap-3">
        <span class="text-[10px] text-white/40 font-sans">缩放</span>
        <input
          type="range"
          min="10"
          max="500"
          :value="zoomValue"
          class="w-24"
          @input="handleZoom"
        />
        <span class="text-[10px] text-white/30 font-mono w-10">{{ zoomValue }}px/s</span>
      </div>
    </div>

    <div
      ref="waveContainer"
      class="waveform-container flex-1 px-2 py-2 relative"
      @mousedown="handleMouseDown"
      @mousemove="handleMouseMove"
      @mouseup="handleMouseUp"
      @mouseleave="handleMouseUp"
    >
      <div v-if="selection && selection.start !== selection.end"
        class="absolute top-0 bottom-0 bg-brand-accent/20 border-l border-r border-brand-accent/60 pointer-events-none z-10"
        :style="selectionStyle"
      />
      <div v-if="playheadVisible"
        class="absolute top-0 bottom-0 w-px bg-brand-accent pointer-events-none z-20"
        :style="playheadStyle"
      />
    </div>

    <div class="flex items-center justify-between px-4 py-2 border-t border-brand-muted/20">
      <div class="flex items-center gap-1">
        <button
          class="rounded-md p-1.5 text-white/50 hover:text-white hover:bg-white/5 transition-colors"
          title="后退5秒"
          @click="skipBack()"
        >
          <SkipBack :size="16" />
        </button>
        <button
          class="rounded-md p-2 text-white/70 hover:text-brand-accent hover:bg-brand-accent/10 transition-colors"
          :title="isPlaying ? '暂停' : '播放'"
          @click="togglePlay"
        >
          <Play v-if="!isPlaying" :size="18" />
          <Pause v-else :size="18" />
        </button>
        <button
          class="rounded-md p-1.5 text-white/50 hover:text-white hover:bg-white/5 transition-colors"
          title="停止"
          @click="stop"
        >
          <Square :size="14" />
        </button>
        <button
          class="rounded-md p-1.5 text-white/50 hover:text-white hover:bg-white/5 transition-colors"
          title="前进5秒"
          @click="skipForward()"
        >
          <SkipForward :size="16" />
        </button>
      </div>

      <div class="flex items-center gap-4">
        <div v-if="hasSelection" class="text-[10px] text-brand-accent font-mono">
          选区: {{ formatTime(selection.start) }} - {{ formatTime(selection.end) }}
          <span class="text-white/30 ml-1">({{ formatTime(selectionDuration) }})</span>
          <button class="ml-2 text-white/40 hover:text-white" title="清除选区" @click="clearSelection">
            <X :size="10" />
          </button>
        </div>
        <div class="text-xs font-mono text-white/60">
          <span class="text-brand-accent">{{ formatTime(currentTime) }}</span>
          <span class="text-white/30 mx-1">/</span>
          <span>{{ formatTime(totalDuration) }}</span>
        </div>
        <div v-if="activeFile" class="text-[10px] text-white/30 font-mono">
          {{ activeFile.sampleRate }}Hz / {{ activeFile.channels === 1 ? '单声道' : '立体声' }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { Play, Pause, Square, SkipBack, SkipForward, X } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'
import WaveSurfer from 'wavesurfer.js'

const store = useAudioStore()
const waveContainer = ref<HTMLElement | null>(null)
const zoomValue = ref(50)

const wavesurfer = ref<WaveSurfer | null>(null)
const isPlaying = ref(false)
const currentTime = ref(0)
const totalDuration = ref(0)
const playheadVisible = ref(false)

const selection = ref<{ start: number; end: number } | null>(null)
const isSelecting = ref(false)
const selectionStartX = ref(0)

const activeFile = computed(() => {
  if (!store.state.activeFileId) return null
  return store.state.files[store.state.activeFileId]
})

const hasSelection = computed(() => {
  return selection.value && selection.value.start !== selection.value.end
})

const selectionDuration = computed(() => {
  if (!selection.value) return 0
  return Math.abs(selection.value.end - selection.value.start)
})

const selectionStyle = computed(() => {
  if (!selection.value || totalDuration.value === 0) return {}
  const container = waveContainer.value
  if (!container) return {}
  const width = container.clientWidth - 16
  const start = Math.min(selection.value.start, selection.value.end)
  const end = Math.max(selection.value.start, selection.value.end)
  const leftPct = (start / totalDuration.value) * 100
  const widthPct = ((end - start) / totalDuration.value) * 100
  return {
    left: `calc(8px + ${leftPct}%)`,
    width: `${widthPct}%`,
  }
})

const playheadStyle = computed(() => {
  if (totalDuration.value === 0) return {}
  const leftPct = (currentTime.value / totalDuration.value) * 100
  return {
    left: `calc(8px + ${leftPct}%)`,
  }
})

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  const ms = Math.floor((seconds % 1) * 100)
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`
}

function handleZoom(e: Event) {
  const val = Number((e.target as HTMLInputElement).value)
  zoomValue.value = val
  if (wavesurfer.value) {
    wavesurfer.value.zoom(val)
  }
  store.setZoomLevel(val)
}

function handleMouseDown(e: MouseEvent) {
  if (e.button !== 0) return
  const container = waveContainer.value
  if (!container || totalDuration.value === 0) return

  const rect = container.getBoundingClientRect()
  const x = e.clientX - rect.left - 8
  const pct = Math.max(0, Math.min(1, x / (rect.width - 16)))
  const time = pct * totalDuration.value

  if (e.shiftKey && selection.value) {
    const start = Math.min(selection.value.start, selection.value.end)
    selection.value = { start, end: time }
    store.setSelection({ start: Math.min(start, time), end: Math.max(start, time) })
    return
  }

  isSelecting.value = true
  selectionStartX.value = time
  selection.value = { start: time, end: time }
}

function handleMouseMove(e: MouseEvent) {
  if (!isSelecting.value) return
  const container = waveContainer.value
  if (!container || totalDuration.value === 0) return

  const rect = container.getBoundingClientRect()
  const x = e.clientX - rect.left - 8
  const pct = Math.max(0, Math.min(1, x / (rect.width - 16)))
  const time = pct * totalDuration.value

  selection.value = { start: selectionStartX.value, end: time }
}

function handleMouseUp(e: MouseEvent) {
  if (!isSelecting.value) return
  isSelecting.value = false

  if (selection.value) {
    const start = Math.min(selection.value.start, selection.value.end)
    const end = Math.max(selection.value.start, selection.value.end)
    if (end - start > 0.01) {
      selection.value = { start, end }
      store.setSelection({ start, end })
    } else {
      if (wavesurfer.value) {
        wavesurfer.value.setTime(start)
      }
      selection.value = null
      store.setSelection(null)
    }
  }
}

function clearSelection() {
  selection.value = null
  store.setSelection(null)
}

function togglePlay() {
  wavesurfer.value?.playPause()
}

function stop() {
  wavesurfer.value?.stop()
  currentTime.value = 0
  playheadVisible.value = false
}

function skipBack(seconds: number = 5) {
  if (!wavesurfer.value) return
  const newTime = Math.max(0, wavesurfer.value.getCurrentTime() - seconds)
  wavesurfer.value.setTime(newTime)
}

function skipForward(seconds: number = 5) {
  if (!wavesurfer.value) return
  const newTime = Math.min(totalDuration.value, wavesurfer.value.getCurrentTime() + seconds)
  wavesurfer.value.setTime(newTime)
}

function initWaveSurfer() {
  if (!waveContainer.value) return
  if (wavesurfer.value) {
    wavesurfer.value.destroy()
    wavesurfer.value = null
  }

  const ws = WaveSurfer.create({
    container: waveContainer.value,
    waveColor: '#533483',
    progressColor: '#e94560',
    cursorColor: 'transparent',
    cursorWidth: 0,
    barWidth: 2,
    barGap: 1,
    barRadius: 2,
    height: 128,
    normalize: true,
    fillParent: true,
  })

  ws.on('ready', () => {
    totalDuration.value = ws.getDuration()
    playheadVisible.value = true
    ws.zoom(zoomValue.value)
  })

  ws.on('audioprocess', (time: number) => {
    currentTime.value = time
    store.state.currentTime = time
  })

  ws.on('seeking', (time: number) => {
    currentTime.value = time
    store.state.currentTime = time
  })

  ws.on('play', () => {
    isPlaying.value = true
    store.state.isPlaying = true
    playheadVisible.value = true
  })

  ws.on('pause', () => {
    isPlaying.value = false
    store.state.isPlaying = false
  })

  ws.on('finish', () => {
    isPlaying.value = false
    store.state.isPlaying = false
  })

  ws.on('interaction', () => {
    currentTime.value = ws.getCurrentTime()
  })

  wavesurfer.value = ws
}

function loadAudio(url: string) {
  if (!wavesurfer.value) {
    initWaveSurfer()
  }
  if (wavesurfer.value) {
    selection.value = null
    store.setSelection(null)
    wavesurfer.value.load(url)
  }
}

watch(() => store.state.activeFileId, async (newId) => {
  if (newId && store.state.files[newId]) {
    await nextTick()
    loadAudio(store.state.files[newId].url)
  } else {
    if (wavesurfer.value) {
      wavesurfer.value.empty()
      totalDuration.value = 0
      currentTime.value = 0
      playheadVisible.value = false
    }
  }
})

onMounted(() => {
  initWaveSurfer()
  if (store.state.activeFileId && store.state.files[store.state.activeFileId]) {
    loadAudio(store.state.files[store.state.activeFileId].url)
  }
})

function reloadWaveform() {
  if (store.state.activeFileId && store.state.files[store.state.activeFileId]) {
    const file = store.state.files[store.state.activeFileId]
    const url = `/api/audio/${file.id}?t=${Date.now()}`
    file.url = url
    loadAudio(url)
  }
}

defineExpose({ reloadWaveform, selection, wavesurfer })
</script>

<style scoped>
.waveform-container {
  cursor: crosshair;
  user-select: none;
}
.waveform-container :deep(wave) {
  overflow-x: auto !important;
}
</style>
