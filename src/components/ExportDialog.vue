<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="store.state.showExportDialog" class="fixed inset-0 z-50 flex items-center justify-center">
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="closeDialog" />
        <div class="glass-panel rounded-lg w-96 p-5 relative z-10 space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-sans text-white/80">导出音频</h3>
            <button
              class="text-white/40 hover:text-white transition-colors"
              @click="closeDialog"
            >
              <X :size="16" />
            </button>
          </div>

          <div v-if="activeFile" class="text-[11px] text-white/40 font-mono bg-brand-bg/40 rounded p-2">
            当前文件: {{ activeFile.name }} ({{ formatDuration(activeFile.duration) }})
          </div>

          <div class="space-y-3">
            <div>
              <label class="text-[11px] text-white/50 font-sans block mb-1.5">输出格式</label>
              <div class="grid grid-cols-4 gap-2">
                <button
                  v-for="fmt in formats"
                  :key="fmt.id"
                  class="rounded py-1.5 text-xs font-mono transition-colors"
                  :class="format === fmt.id
                    ? 'bg-brand-accent/20 text-brand-accent border border-brand-accent/50'
                    : 'bg-brand-bg/40 text-white/50 border border-transparent hover:text-white/70'"
                  @click="format = fmt.id"
                >
                  {{ fmt.label }}
                </button>
              </div>
            </div>

            <div v-if="showBitrate">
              <label class="text-[11px] text-white/50 font-sans block mb-1.5">比特率</label>
              <div class="grid grid-cols-3 gap-2">
                <button
                  v-for="br in bitrates"
                  :key="br"
                  class="rounded py-1.5 text-xs font-mono transition-colors"
                  :class="bitrate === br
                    ? 'bg-brand-accent/20 text-brand-accent border border-brand-accent/50'
                    : 'bg-brand-bg/40 text-white/50 border border-transparent hover:text-white/70'"
                  @click="bitrate = br"
                >
                  {{ br }} kbps
                </button>
              </div>
            </div>

            <div>
              <label class="text-[11px] text-white/50 font-sans block mb-1.5">采样率</label>
              <div class="grid grid-cols-2 gap-2">
                <button
                  v-for="sr in sampleRates"
                  :key="sr"
                  class="rounded py-1.5 text-xs font-mono transition-colors"
                  :class="sampleRate === sr
                    ? 'bg-brand-accent/20 text-brand-accent border border-brand-accent/50'
                    : 'bg-brand-bg/40 text-white/50 border border-transparent hover:text-white/70'"
                  @click="sampleRate = sr"
                >
                  {{ sr / 1000 }} kHz
                </button>
              </div>
            </div>

            <div>
              <label class="text-[11px] text-white/50 font-sans block mb-1.5">声道</label>
              <div class="grid grid-cols-2 gap-2">
                <button
                  v-for="ch in channelsOptions"
                  :key="ch.value"
                  class="rounded py-1.5 text-xs font-sans transition-colors"
                  :class="channels === ch.value
                    ? 'bg-brand-accent/20 text-brand-accent border border-brand-accent/50'
                    : 'bg-brand-bg/40 text-white/50 border border-transparent hover:text-white/70'"
                  @click="channels = ch.value"
                >
                  {{ ch.label }}
                </button>
              </div>
            </div>
          </div>

          <div class="flex gap-2 pt-2">
            <button
              class="flex-1 rounded-md py-2 text-xs bg-brand-accent/20 text-brand-accent hover:bg-brand-accent/30 transition-colors font-sans disabled:opacity-30"
              :disabled="!activeFile || isExporting"
              @click="handleExport"
            >
              {{ isExporting ? '导出中...' : '导出并下载' }}
            </button>
            <button
              class="rounded-md px-4 py-2 text-xs text-white/50 hover:text-white hover:bg-white/5 transition-colors font-sans"
              @click="closeDialog"
            >
              取消
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { X } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'exported'): void
}>()

const store = useAudioStore()
const format = ref('mp3')
const bitrate = ref(320)
const sampleRate = ref(44100)
const channels = ref(2)
const isExporting = ref(false)

const formats = [
  { id: 'mp3', label: 'MP3' },
  { id: 'wav', label: 'WAV' },
  { id: 'flac', label: 'FLAC' },
  { id: 'm4a', label: 'M4A' },
]

const bitrates = [128, 192, 320]
const sampleRates = [44100, 48000]
const channelsOptions = [
  { value: 1, label: '单声道' },
  { value: 2, label: '立体声' },
]

const activeFile = computed(() => {
  if (!store.state.activeFileId) return null
  return store.state.files[store.state.activeFileId]
})

const showBitrate = computed(() => {
  return format.value === 'mp3' || format.value === 'm4a'
})

function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

function closeDialog() {
  store.state.showExportDialog = false
}

async function handleExport() {
  if (!store.state.activeFileId) return
  isExporting.value = true
  try {
    const exportId = await store.exportAudio(store.state.activeFileId, {
      format: format.value,
      bitrate: showBitrate.value ? bitrate.value : undefined,
      sampleRate: sampleRate.value,
      channels: channels.value,
    })
    
    const filename = activeFile.value
      ? activeFile.value.name.replace(/\.[^.]+$/, '') + '.' + format.value
      : undefined
    
    store.downloadExport(exportId, filename)
    emit('exported')
    closeDialog()
  } catch (e) {
    alert('导出失败: ' + (e as Error).message)
  } finally {
    isExporting.value = false
  }
}
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
