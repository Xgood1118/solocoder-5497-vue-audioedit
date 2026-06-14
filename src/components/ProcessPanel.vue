<template>
  <div class="glass-panel rounded-lg flex flex-col h-full overflow-hidden" :class="collapsed ? 'w-8' : 'w-64'">
    <div
      class="flex items-center justify-between px-3 py-2 border-b border-brand-muted/20 cursor-pointer"
      @click="collapsed = !collapsed"
    >
      <span v-if="!collapsed" class="text-xs text-white/60 font-sans">音频处理</span>
      <button class="text-white/40 hover:text-white transition-colors">
        <ChevronRight v-if="collapsed" :size="14" />
        <ChevronDown v-else :size="14" />
      </button>
    </div>

    <div v-if="!collapsed" class="flex-1 overflow-y-auto p-3 space-y-3">
      <section v-for="section in sections" :key="section.id" class="space-y-2">
        <button
          class="flex items-center justify-between w-full text-xs text-white/70 hover:text-white transition-colors"
          @click="section.open = !section.open"
        >
          <span class="font-sans">{{ section.label }}</span>
          <ChevronDown
            :size="12"
            class="transition-transform"
            :class="section.open ? '' : '-rotate-90'"
          />
        </button>

        <div v-if="section.open" class="space-y-2 pl-1">
          <template v-if="section.id === 'denoise'">
            <div>
              <label class="text-[10px] text-white/40 font-sans">降噪强度</label>
              <div class="flex items-center gap-2">
                <input type="range" min="0" max="1" step="0.05" v-model="denoiseStrength" class="flex-1" />
                <span class="text-[10px] text-white/40 font-mono w-8 text-right">{{ Math.round(denoiseStrength * 100) }}%</span>
              </div>
            </div>
          </template>

          <template v-if="section.id === 'silence'">
            <div>
              <label class="text-[10px] text-white/40 font-sans">阈值 (dB)</label>
              <div class="flex items-center gap-2">
                <input type="range" min="-80" max="-10" step="1" v-model="silenceThreshold" class="flex-1" />
                <span class="text-[10px] text-white/40 font-mono w-10 text-right">{{ silenceThreshold }}dB</span>
              </div>
            </div>
            <div>
              <label class="text-[10px] text-white/40 font-sans">最小时长 (ms)</label>
              <input
                type="number"
                v-model.number="silenceMinDuration"
                class="w-full bg-brand-bg/50 border border-brand-muted/30 rounded-md px-2 py-1 text-xs text-white/70 font-mono focus:outline-none focus:border-brand-accent/50"
              />
            </div>
            <div v-if="silenceSegments.length > 0" class="text-[10px] text-brand-accent font-mono">
              检测到 {{ silenceSegments.length }} 段静音
            </div>
          </template>

          <template v-if="section.id === 'eq'">
            <div v-for="band in eqBands" :key="band.id" class="space-y-1">
              <label class="text-[10px] text-white/40 font-sans">{{ band.label }}</label>
              <div class="flex items-center gap-2">
                <input type="range" min="-12" max="12" step="0.5" v-model="band.gain" class="flex-1" />
                <span class="text-[10px] text-white/40 font-mono w-10 text-right">{{ band.gain }}dB</span>
              </div>
            </div>
          </template>

          <template v-if="section.id === 'compressor'">
            <div v-for="param in compParams" :key="param.id" class="space-y-1">
              <label class="text-[10px] text-white/40 font-sans">{{ param.label }}</label>
              <div class="flex items-center gap-2">
                <input type="range" :min="param.min" :max="param.max" :step="param.step" v-model="param.value" class="flex-1" />
                <span class="text-[10px] text-white/40 font-mono w-12 text-right">{{ param.value }}{{ param.unit }}</span>
              </div>
            </div>
          </template>

          <template v-if="section.id === 'lufs'">
            <div>
              <label class="text-[10px] text-white/40 font-sans">目标 LUFS</label>
              <input
                type="number"
                v-model.number="targetLufs"
                min="-70"
                max="-5"
                step="0.5"
                class="w-full bg-brand-bg/50 border border-brand-muted/30 rounded-md px-2 py-1 text-xs text-white/70 font-mono focus:outline-none focus:border-brand-accent/50"
              />
              <p class="text-[9px] text-white/30 font-sans mt-1">
                播客建议 -16 LUFS，流媒体建议 -14 LUFS
              </p>
            </div>
          </template>

          <div class="flex gap-2">
            <button
              class="flex-1 rounded-md py-1.5 text-xs bg-brand-accent/20 text-brand-accent hover:bg-brand-accent/30 transition-colors font-sans disabled:opacity-30"
              :disabled="!store.state.activeFileId || store.state.isLoading"
              @click="applySection(section.id)"
            >
              {{ store.state.isLoading ? '处理中...' : '应用' }}
            </button>
            <button
              class="flex-1 rounded-md py-1.5 text-xs bg-brand-muted/30 text-white/70 hover:bg-brand-muted/50 hover:text-white transition-colors font-sans disabled:opacity-30 border border-brand-muted/30"
              :disabled="!store.state.activeFileId || store.state.isLoading"
              @click="addToQueue(section.id)"
              title="添加到批处理队列"
            >
              + 队列
            </button>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'processed'): void
}>()

const store = useAudioStore()
const collapsed = ref(false)

const denoiseStrength = ref(0.5)
const silenceThreshold = ref(-40)
const silenceMinDuration = ref(500)
const silenceSegments = ref<any[]>([])
const targetLufs = ref(-16)

const eqBands = reactive([
  { id: 'low', label: '低频 (20-300Hz)', gain: 0 },
  { id: 'mid', label: '中频 (300-4kHz)', gain: 0 },
  { id: 'high', label: '高频 (4-20kHz)', gain: 0 },
])

const compParams = reactive([
  { id: 'threshold', label: '阈值', min: -60, max: 0, step: 1, value: -20, unit: 'dB' },
  { id: 'ratio', label: '压缩比', min: 1, max: 20, step: 0.5, value: 4, unit: ':1' },
  { id: 'attack', label: '启动时间', min: 0.1, max: 100, step: 0.1, value: 10, unit: 'ms' },
  { id: 'release', label: '释放时间', min: 10, max: 1000, step: 10, value: 100, unit: 'ms' },
])

const sections = reactive([
  { id: 'denoise', label: '谱减法降噪', open: true },
  { id: 'silence', label: '静音检测分割', open: false },
  { id: 'eq', label: '三段均衡器', open: false },
  { id: 'compressor', label: '动态压缩器', open: false },
  { id: 'lufs', label: 'LUFS 响度标准化', open: false },
])

function buildOpParams(sectionId: string): { operation: string; params: Record<string, unknown> } {
  let operation = sectionId
  let params: Record<string, unknown> = {}

  switch (sectionId) {
    case 'denoise':
      params = { strength: denoiseStrength.value }
      break
    case 'silence':
      operation = 'silence_detect'
      params = {
        threshold_db: silenceThreshold.value,
        min_duration_ms: silenceMinDuration.value,
      }
      break
    case 'eq':
      params = {
        low: eqBands[0].gain,
        mid: eqBands[1].gain,
        high: eqBands[2].gain,
      }
      break
    case 'compressor':
      operation = 'compress'
      params = {
        threshold: compParams[0].value,
        ratio: compParams[1].value,
        attack: compParams[2].value,
        release: compParams[3].value,
      }
      break
    case 'lufs':
      operation = 'lufs_normalize'
      params = { target_lufs: targetLufs.value }
      break
  }

  return { operation, params }
}

async function applySection(sectionId: string) {
  if (!store.state.activeFileId) return
  const fileId = store.state.activeFileId
  const { operation, params } = buildOpParams(sectionId)

  const result = await store.processAudio(fileId, operation, params)
  
  if (sectionId === 'silence' && result?.segments) {
    silenceSegments.value = result.segments
  } else {
    emit('processed')
  }
}

function addToQueue(sectionId: string) {
  if (!store.state.activeFileId) return
  const fileId = store.state.activeFileId
  const { operation, params } = buildOpParams(sectionId)

  store.addPendingBatchOp({
    type: 'process',
    file_id: fileId,
    params: { operation, params },
  })
  store.state.showBatchPanel = true
}
</script>
