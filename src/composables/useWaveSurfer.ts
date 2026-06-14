import { ref, onUnmounted, type Ref } from 'vue'
import WaveSurfer from 'wavesurfer.js'
import type { useAudioStore } from './useAudioStore'

export function useWaveSurfer(containerRef: Ref<HTMLElement | null>, store: ReturnType<typeof useAudioStore>) {
  const wavesurfer = ref<WaveSurfer | null>(null)
  const isPlaying = ref(false)
  const currentTime = ref(0)
  const duration = ref(0)
  const regionStart = ref<number | null>(null)
  const regionEnd = ref<number | null>(null)

  function init() {
    if (!containerRef.value) return
    destroy()

    const ws = WaveSurfer.create({
      container: containerRef.value,
      waveColor: '#533483',
      progressColor: '#e94560',
      cursorColor: '#e94560',
      cursorWidth: 2,
      barWidth: 2,
      barGap: 1,
      barRadius: 2,
      height: 128,
      normalize: true,
    })

    ws.on('ready', () => {
      duration.value = ws.getDuration()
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
    })

    ws.on('pause', () => {
      isPlaying.value = false
      store.state.isPlaying = false
    })

    ws.on('finish', () => {
      isPlaying.value = false
      store.state.isPlaying = false
    })

    wavesurfer.value = ws
  }

  async function loadUrl(url: string) {
    if (!wavesurfer.value) init()
    await wavesurfer.value?.load(url)
  }

  function loadBlob(blob: Blob) {
    if (!wavesurfer.value) init()
    wavesurfer.value?.loadBlob(blob)
  }

  function play() {
    wavesurfer.value?.play()
  }

  function pause() {
    wavesurfer.value?.pause()
  }

  function playPause() {
    wavesurfer.value?.playPause()
  }

  function stop() {
    wavesurfer.value?.stop()
    currentTime.value = 0
    store.state.currentTime = 0
  }

  function skipBack(seconds: number = 5) {
    if (!wavesurfer.value) return
    const newTime = Math.max(0, wavesurfer.value.getCurrentTime() - seconds)
    wavesurfer.value.setTime(newTime)
  }

  function skipForward(seconds: number = 5) {
    if (!wavesurfer.value) return
    const newTime = Math.min(wavesurfer.value.getDuration(), wavesurfer.value.getCurrentTime() + seconds)
    wavesurfer.value.setTime(newTime)
  }

  function setZoom(pxPerSec: number) {
    wavesurfer.value?.zoom(pxPerSec)
    store.state.zoomLevel = pxPerSec
  }

  function destroy() {
    wavesurfer.value?.destroy()
    wavesurfer.value = null
    isPlaying.value = false
    currentTime.value = 0
    duration.value = 0
    regionStart.value = null
    regionEnd.value = null
  }

  function getRegion(): { start: number; end: number } | null {
    if (regionStart.value !== null && regionEnd.value !== null) {
      return { start: regionStart.value, end: regionEnd.value }
    }
    return null
  }

  function clearRegion() {
    regionStart.value = null
    regionEnd.value = null
    store.setSelection(null)
  }

  onUnmounted(() => {
    destroy()
  })

  return {
    wavesurfer,
    isPlaying,
    currentTime,
    duration,
    regionStart,
    regionEnd,
    init,
    loadUrl,
    loadBlob,
    play,
    pause,
    playPause,
    stop,
    skipBack,
    skipForward,
    setZoom,
    destroy,
    getRegion,
    clearRegion,
  }
}
