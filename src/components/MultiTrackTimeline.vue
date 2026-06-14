<template>
  <div class="glass-panel rounded-lg flex flex-col overflow-hidden" :class="collapsed ? 'h-8' : 'h-52'">
    <div
      class="flex items-center justify-between px-4 py-1.5 border-b border-brand-muted/20 cursor-pointer shrink-0"
      @click="collapsed = !collapsed"
    >
      <div class="flex items-center gap-2">
        <Layers :size="12" class="text-brand-muted" />
        <span class="text-xs text-white/60 font-sans">多轨时间线</span>
        <span class="text-[10px] text-white/30 font-mono">{{ store.state.tracks.length }} 轨</span>
      </div>
      <div class="flex items-center gap-2">
        <button
          v-if="!collapsed && store.state.tracks.length >= 2"
          class="text-[10px] px-2 py-0.5 rounded bg-brand-accent/20 text-brand-accent hover:bg-brand-accent/30 transition-colors font-sans"
          @click.stop="handleMix"
        >
          混音导出
        </button>
        <button class="text-white/40 hover:text-white transition-colors">
          <ChevronDown :size="14" class="transition-transform" :class="collapsed ? '-rotate-90' : ''" />
        </button>
      </div>
    </div>

    <div v-if="!collapsed" class="flex-1 overflow-hidden flex">
      <div class="w-40 shrink-0 border-r border-brand-muted/20 p-2 space-y-1 overflow-y-auto">
        <div
          v-for="track in store.state.tracks"
          :key="track.id"
          class="flex items-center gap-2 rounded-md px-2 py-1.5 bg-brand-bg/40 hover:bg-brand-bg/60 transition-colors"
          :class="{ 'ring-1 ring-brand-accent/50': track.fileId === store.state.activeFileId }"
          @click="selectTrack(track.fileId)"
        >
          <div class="w-1.5 h-6 rounded-sm shrink-0" :style="{ backgroundColor: track.color }" />
          <span class="text-[11px] text-white/70 font-sans truncate flex-1">{{ track.name }}</span>

          <div class="flex items-center gap-0.5 shrink-0">
            <button
              class="rounded p-0.5 text-xs transition-colors"
              :class="track.muted ? 'text-brand-accent bg-brand-accent/20' : 'text-white/40 hover:text-white'"
              title="静音"
              @click.stop="store.toggleTrackMute(track.id)"
            >
              <VolumeX :size="11" />
            </button>
            <button
              class="rounded p-0.5 text-xs transition-colors"
              :class="track.solo ? 'text-yellow-400 bg-yellow-400/20' : 'text-white/40 hover:text-white'"
              title="独奏"
              @click.stop="store.toggleTrackSolo(track.id)"
            >
              <Headphones :size="11" />
            </button>
            <button
              class="rounded p-0.5 text-white/40 hover:text-brand-accent transition-colors"
              title="删除轨道"
              @click.stop="store.removeTrack(track.id)"
            >
              <Trash2 :size="11" />
            </button>
          </div>
        </div>

        <button
          v-if="store.state.activeFileId"
          class="flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-white/30 hover:text-white/60 hover:bg-white/5 transition-colors w-full"
          @click="store.addTrack(store.state.activeFileId!)"
        >
          <Plus :size="12" />
          <span class="font-sans">添加轨道</span>
        </button>
      </div>

      <div class="flex-1 overflow-x-auto overflow-y-auto p-2 relative" ref="timelineRef">
        <div class="relative" :style="{ width: timelineWidth + 'px', height: '100%' }">
          <div class="absolute top-0 left-0 right-0 h-5 border-b border-brand-muted/20 flex">
            <div
              v-for="tick in timeTicks"
              :key="tick"
              class="absolute text-[9px] text-white/30 font-mono"
              :style="{ left: tick * pxPerSecond + 'px' }"
            >
              {{ formatTime(tick) }}
            </div>
          </div>

          <div class="absolute top-5 left-0 right-0 bottom-0">
            <div
              v-for="(track, idx) in store.state.tracks"
              :key="track.id"
              class="absolute left-0 right-0"
              :style="{ top: idx * trackHeight + 'px', height: trackHeight + 'px' }"
            >
              <div
                class="absolute top-1 bottom-1 rounded-md overflow-hidden cursor-pointer"
                :style="{
                  left: track.offset + 'px',
                  width: getTrackWidth(track) + 'px',
                  backgroundColor: track.color + '30',
                  border: '1px solid ' + track.color + '80',
                  opacity: track.muted ? 0.4 : 1,
                }"
              >
                <div class="w-full h-full flex items-center justify-center">
                  <svg viewBox="0 0 100 20" class="w-full h-3/4" preserveAspectRatio="none">
                    <path
                      d="M0,10 Q5,3 10,10 Q15,17 20,10 Q25,5 30,10 Q35,15 40,10 Q45,4 50,10 Q55,16 60,10 Q65,6 70,10 Q75,17 80,10 Q85,5 90,10 Q95,14 100,10"
                      fill="none"
                      :stroke="track.color"
                      stroke-width="1"
                      opacity="0.6"
                    />
                  </svg>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="w-24 shrink-0 border-l border-brand-muted/20 p-2 space-y-1 overflow-y-auto">
        <div
          v-for="track in store.state.tracks"
          :key="track.id"
          class="flex items-center gap-1 h-8"
        >
          <Volume2 :size="10" class="text-white/30 shrink-0" />
          <input
            type="range"
            min="-20"
            max="10"
            step="0.5"
            :value="track.volume"
            class="flex-1"
            @input="handleVolumeChange(track.id, $event)"
          />
          <span class="text-[9px] text-white/30 font-mono w-8 text-right shrink-0">
            {{ track.volume > 0 ? '+' : '' }}{{ track.volume.toFixed(1) }}dB
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Layers, ChevronDown, VolumeX, Headphones, Trash2, Volume2, Plus } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'
import type { Track } from '@/composables/useAudioStore'

const emit = defineEmits<{
  (e: 'mix'): void
}>()

const store = useAudioStore()
const collapsed = ref(false)
const timelineRef = ref<HTMLElement | null>(null)
const trackHeight = 32
const pxPerSecond = 50

const maxDuration = computed(() => {
  let max = 0
  for (const track of store.state.tracks) {
    const file = store.state.files[track.fileId]
    if (file) {
      const end = track.offset / pxPerSecond + file.duration
      if (end > max) max = end
    }
  }
  return Math.max(max, 10)
})

const timelineWidth = computed(() => {
  return Math.max(maxDuration.value * pxPerSecond, 800)
})

const timeTicks = computed(() => {
  const ticks: number[] = []
  const step = maxDuration.value > 60 ? 10 : 5
  for (let t = 0; t <= maxDuration.value; t += step) {
    ticks.push(t)
  }
  return ticks
})

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

function getTrackWidth(track: Track): number {
  const file = store.state.files[track.fileId]
  if (!file) return 100
  return file.duration * pxPerSecond
}

function selectTrack(fileId: string) {
  store.setActiveFileId(fileId)
}

function handleVolumeChange(trackId: string, event: Event) {
  const val = Number((event.target as HTMLInputElement).value)
  store.setTrackVolume(trackId, val)
}

async function handleMix() {
  const tracks = store.state.tracks
    .filter(t => !t.muted)
    .map(t => ({
      file_id: t.fileId,
      start_ms: Math.round(t.offset / pxPerSecond * 1000),
      volume: t.volume,
      muted: t.muted,
    }))

  if (tracks.length < 2) {
    alert('至少需要 2 个未静音的轨道才能混音')
    return
  }

  await store.mixTracks(tracks)
  emit('mix')
}

onMounted(() => {
  // 初始化
})
</script>
