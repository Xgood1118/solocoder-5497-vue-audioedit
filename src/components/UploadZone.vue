<template>
  <div
    class="glass-panel rounded-lg p-8 flex flex-col items-center justify-center min-h-[300px] transition-all cursor-pointer"
    :class="isDragging ? 'border-brand-accent border-2 bg-brand-accent/5' : ''"
    @dragover.prevent="isDragging = true"
    @dragleave.prevent="isDragging = false"
    @drop.prevent="handleDrop"
    @click="triggerUpload"
  >
    <div v-if="isDragging" class="flex flex-col items-center gap-3">
      <Upload :size="48" class="text-brand-accent animate-bounce" />
      <p class="text-brand-accent text-sm font-sans">释放文件以上传</p>
    </div>
    <div v-else-if="store.state.isLoading" class="flex flex-col items-center gap-3">
      <Loader2 :size="36" class="text-brand-accent animate-spin" />
      <p class="text-white/60 text-sm font-sans">正在上传...</p>
    </div>
    <div v-else class="flex flex-col items-center gap-4">
      <Upload :size="40" class="text-brand-muted" />
      <div class="text-center">
        <p class="text-white/80 text-sm font-sans">拖拽音频文件到此处</p>
        <p class="text-white/40 text-xs font-sans mt-1">或点击选择文件</p>
      </div>
      <div class="flex gap-2 mt-2">
        <span
          v-for="fmt in formats"
          :key="fmt"
          class="px-2 py-0.5 rounded text-[10px] bg-brand-muted/20 text-brand-muted font-mono"
        >
          .{{ fmt }}
        </span>
      </div>
    </div>

    <input
      ref="fileInput"
      type="file"
      :accept="acceptTypes"
      class="hidden"
      @change="handleFileSelect"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Upload, Loader2 } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'uploaded'): void
}>()

const store = useAudioStore()
const isDragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const formats = ['wav', 'mp3', 'm4a', 'flac']
const acceptTypes = formats.map(f => `.${f}`).join(',')

function triggerUpload() {
  fileInput.value?.click()
}

function handleDrop(e: DragEvent) {
  isDragging.value = false
  const files = e.dataTransfer?.files
  if (files && files.length > 0) {
    processFile(files[0])
  }
}

function handleFileSelect(e: Event) {
  const target = e.target as HTMLInputElement
  if (target.files && target.files.length > 0) {
    processFile(target.files[0])
  }
  target.value = ''
}

async function processFile(file: File) {
  const ext = file.name.split('.').pop()?.toLowerCase()
  if (!ext || !formats.includes(ext)) return
  await store.uploadFile(file)
  emit('uploaded')
}
</script>
