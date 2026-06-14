<template>
  <div class="glass-panel rounded-lg p-2 flex flex-col gap-1 w-14">
    <div class="text-[9px] text-white/30 font-sans text-center mb-1">编辑</div>
    
    <button
      v-for="op in editOps"
      :key="op.id"
      class="rounded-md p-2 transition-all flex flex-col items-center justify-center gap-0.5"
      :class="[
        canUseSelectionOp(op.id)
          ? 'text-white/70 hover:text-white hover:bg-white/5'
          : 'text-white/20 cursor-not-allowed'
      ]"
      :title="op.label"
      :disabled="!canUseSelectionOp(op.id)"
      @click="executeOp(op.id)"
    >
      <component :is="op.icon" :size="16" />
      <span class="text-[9px] font-sans">{{ op.shortLabel }}</span>
    </button>

    <div class="w-8 h-px bg-brand-muted/30 mx-auto my-1" />

    <div class="text-[9px] text-white/30 font-sans text-center mb-1">音量</div>
    <div class="flex flex-col items-center gap-0.5">
      <Volume2 :size="12" class="text-white/40" />
      <input
        type="range"
        min="-20"
        max="20"
        :value="volumeDb"
        class="w-8 -rotate-90 origin-center my-4"
        @input="volumeDb = Number(($event.target as HTMLInputElement).value)"
      />
      <span class="text-[9px] text-white/40 font-mono">
        {{ volumeDb > 0 ? '+' : '' }}{{ volumeDb }}dB
      </span>
      <button
        class="rounded px-2 py-0.5 text-[9px] bg-brand-accent/20 text-brand-accent hover:bg-brand-accent/30 transition-colors font-sans mt-1"
        :disabled="!hasSelection && !hasActiveFile"
        @click="applyVolume"
      >
        应用
      </button>
    </div>

    <div class="w-8 h-px bg-brand-muted/30 mx-auto my-1" />

    <div class="text-[9px] text-white/30 font-sans text-center mb-1">淡入淡出</div>
    <div class="flex flex-col gap-1">
      <button
        class="rounded p-1.5 flex items-center justify-center text-white/50 hover:text-white hover:bg-white/5 transition-colors"
        :class="{ 'opacity-30 cursor-not-allowed': !hasSelection }"
        title="淡入"
        :disabled="!hasSelection"
        @click="executeOp('fade_in')"
      >
        <ArrowUpRight :size="14" />
      </button>
      <button
        class="rounded p-1.5 flex items-center justify-center text-white/50 hover:text-white hover:bg-white/5 transition-colors"
        :class="{ 'opacity-30 cursor-not-allowed': !hasSelection }"
        title="淡出"
        :disabled="!hasSelection"
        @click="executeOp('fade_out')"
      >
        <ArrowDownRight :size="14" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Trash2,
  VolumeX,
  Copy,
  ClipboardPaste,
  Move,
  Scissors,
  Volume2,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'edit', operation: string, params: Record<string, unknown>): void
}>()

const store = useAudioStore()
const volumeDb = ref(0)

const hasActiveFile = computed(() => !!store.state.activeFileId)
const hasSelection = computed(() => {
  const sel = store.state.selection
  return sel && sel.start !== sel.end
})

interface OpItem {
  id: string
  label: string
  shortLabel: string
  icon: any
  needSelection: boolean
}

const editOps: OpItem[] = [
  { id: 'delete_range', label: '删除选区', shortLabel: '删除', icon: Trash2, needSelection: true },
  { id: 'silence_range', label: '选区静音', shortLabel: '静音', icon: VolumeX, needSelection: true },
  { id: 'copy', label: '复制选区', shortLabel: '复制', icon: Copy, needSelection: true },
  { id: 'paste', label: '粘贴到光标', shortLabel: '粘贴', icon: ClipboardPaste, needSelection: false },
  { id: 'cut', label: '剪切', shortLabel: '剪切', icon: Scissors, needSelection: true },
  { id: 'move', label: '移动选区', shortLabel: '移动', icon: Move, needSelection: true },
]

function canUseSelectionOp(opId: string): boolean {
  const op = editOps.find(o => o.id === opId)
  if (!op) return false
  if (!hasActiveFile.value) return false
  if (op.needSelection && !hasSelection.value) return false
  if (opId === 'paste') return hasActiveFile.value
  return true
}

function getSelectionMs(): { start_ms: number; end_ms: number } | null {
  const sel = store.state.selection
  if (!sel) return null
  return {
    start_ms: Math.round(Math.min(sel.start, sel.end) * 1000),
    end_ms: Math.round(Math.max(sel.start, sel.end) * 1000),
  }
}

async function executeOp(opId: string) {
  if (!store.state.activeFileId) return

  const fileId = store.state.activeFileId
  let params: Record<string, unknown> = {}

  switch (opId) {
    case 'delete_range':
    case 'silence_range':
    case 'copy':
    case 'cut': {
      const sel = getSelectionMs()
      if (!sel) return
      params = { start_ms: sel.start_ms, end_ms: sel.end_ms }
      break
    }
    case 'paste': {
      params = { position_ms: Math.round(store.state.currentTime * 1000) }
      break
    }
    case 'move': {
      const sel = getSelectionMs()
      if (!sel) return
      const destMs = Math.round(store.state.currentTime * 1000)
      params = {
        src_start_ms: sel.start_ms,
        src_end_ms: sel.end_ms,
        dest_ms: destMs,
      }
      break
    }
    case 'fade_in': {
      const sel = getSelectionMs()
      if (!sel) return
      params = {
        duration_ms: sel.end_ms - sel.start_ms,
        start_ms: sel.start_ms,
      }
      break
    }
    case 'fade_out': {
      const sel = getSelectionMs()
      if (!sel) return
      params = {
        duration_ms: sel.end_ms - sel.start_ms,
        end_ms: sel.end_ms,
      }
      break
    }
  }

  let operation = opId
  if (opId === 'cut') {
    operation = 'delete_range'
    await store.editAudio(fileId, 'copy', { start_ms: params.start_ms, end_ms: params.end_ms })
  }

  await store.editAudio(fileId, operation, params)
  emit('edit', operation, params)
}

async function applyVolume() {
  if (!store.state.activeFileId) return
  const fileId = store.state.activeFileId
  const params: Record<string, unknown> = { gain_db: volumeDb.value }
  
  const sel = getSelectionMs()
  if (sel) {
    params.start_ms = sel.start_ms
    params.end_ms = sel.end_ms
  }
  
  await store.editAudio(fileId, 'volume', params)
  emit('edit', 'volume', params)
}
</script>
