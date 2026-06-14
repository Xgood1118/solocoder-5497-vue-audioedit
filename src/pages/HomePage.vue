<template>
  <div class="h-screen flex flex-col bg-brand-bg text-white font-sans overflow-hidden">
    <TopNav @undo="handleUndo" @redo="handleRedo" />

    <div class="flex-1 flex overflow-hidden">
      <ToolBar v-if="hasFile" class="shrink-0" @edit="handleEdit" />

      <div class="flex-1 flex flex-col overflow-hidden p-2 gap-2">
        <div class="flex-1 flex gap-2 overflow-hidden">
          <div class="flex-1 flex items-center justify-center">
            <UploadZone v-if="!hasFile" @uploaded="handleUploaded" />
            <WaveformEditor v-else ref="waveformRef" class="w-full h-full" />
          </div>
          <ProcessPanel v-if="hasFile" class="shrink-0" @processed="handleProcessed" />
        </div>

        <MultiTrackTimeline v-if="hasFile" @mix="handleMix" />
      </div>
    </div>

    <ExportDialog @exported="handleExported" />
    <BatchPanel />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick } from 'vue'
import { useAudioStore } from '@/composables/useAudioStore'
import TopNav from '@/components/TopNav.vue'
import UploadZone from '@/components/UploadZone.vue'
import ToolBar from '@/components/ToolBar.vue'
import WaveformEditor from '@/components/WaveformEditor.vue'
import ProcessPanel from '@/components/ProcessPanel.vue'
import MultiTrackTimeline from '@/components/MultiTrackTimeline.vue'
import ExportDialog from '@/components/ExportDialog.vue'
import BatchPanel from '@/components/BatchPanel.vue'

const store = useAudioStore()
const waveformRef = ref<InstanceType<typeof WaveformEditor> | null>(null)

const hasFile = computed(() => !!store.state.activeFileId)

function reloadWaveform() {
  nextTick(() => {
    waveformRef.value?.reloadWaveform()
  })
}

function handleUploaded() {
  reloadWaveform()
}

function handleEdit() {
  reloadWaveform()
}

function handleProcessed() {
  reloadWaveform()
}

function handleMix() {
  reloadWaveform()
}

function handleExported() {
  // 导出成功后的处理
}

async function handleUndo() {
  if (!store.state.activeFileId) return
  await store.undo(store.state.activeFileId)
  reloadWaveform()
}

async function handleRedo() {
  if (!store.state.activeFileId) return
  await store.redo(store.state.activeFileId)
  reloadWaveform()
}
</script>
