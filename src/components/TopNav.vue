<template>
  <nav class="glass-panel flex items-center justify-between px-4 h-12">
    <div class="flex items-center gap-2">
      <AudioWaveform class="w-5 h-5 text-brand-accent" :size="20" />
      <span class="text-sm font-bold tracking-wide text-white font-sans">AudioForge</span>
    </div>

    <div class="flex items-center gap-1">
      <button
        class="glow-border rounded-md p-1.5 text-brand-muted hover:text-white transition-colors disabled:opacity-30"
        :disabled="!store.state.canUndo"
        title="撤销 (Ctrl+Z)"
        @click="handleUndo"
      >
        <RotateCcw :size="16" />
      </button>
      <button
        class="glow-border rounded-md p-1.5 text-brand-muted hover:text-white transition-colors disabled:opacity-30"
        :disabled="!store.state.canRedo"
        title="重做 (Ctrl+Y)"
        @click="handleRedo"
      >
        <RotateCw :size="16" />
      </button>

      <div class="w-px h-5 bg-brand-muted/30 mx-2" />

      <button
        class="glow-border rounded-md px-3 py-1.5 text-xs text-brand-muted hover:text-white transition-colors disabled:opacity-30"
        :disabled="!store.state.activeFileId"
        title="导出"
        @click="store.state.showExportDialog = true"
      >
        <Download :size="14" class="inline mr-1" />
        导出
      </button>

      <button
        class="glow-border rounded-md px-3 py-1.5 text-xs text-brand-muted hover:text-white transition-colors relative"
        title="批处理队列"
        @click="store.state.showBatchPanel = !store.state.showBatchPanel"
      >
        <ListTodo :size="14" class="inline mr-1" />
        队列
        <span
          v-if="pendingCount > 0"
          class="absolute -top-1 -right-1 bg-brand-accent text-white text-[10px] rounded-full w-4 h-4 flex items-center justify-center"
        >
          {{ pendingCount }}
        </span>
      </button>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { AudioWaveform, RotateCcw, RotateCw, Download, ListTodo } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'undo'): void
  (e: 'redo'): void
}>()

const store = useAudioStore()

const pendingCount = computed(() =>
  store.state.batchTasks.filter(t => t.status === 'pending' || t.status === 'processing').length
)

function handleUndo() {
  emit('undo')
}

function handleRedo() {
  emit('redo')
}
</script>
