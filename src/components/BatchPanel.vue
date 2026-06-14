<template>
  <Teleport to="body">
    <Transition name="slide">
      <div
        v-if="store.state.showBatchPanel"
        class="fixed top-0 right-0 h-full w-80 glass-panel z-40 flex flex-col border-l border-brand-muted/20"
      >
        <div class="flex items-center justify-between px-4 py-3 border-b border-brand-muted/20">
          <div class="flex items-center gap-2">
            <ListTodo :size="14" class="text-brand-accent" />
            <span class="text-xs text-white/70 font-sans">批处理队列</span>
          </div>
          <button
            class="text-white/40 hover:text-white transition-colors"
            @click="store.state.showBatchPanel = false"
          >
            <X :size="14" />
          </button>
        </div>

        <div class="flex-1 overflow-y-auto p-3 space-y-2">
          <div v-if="store.state.pendingBatchOps.length > 0" class="space-y-2 mb-3">
            <div class="flex items-center justify-between">
              <span class="text-[10px] text-brand-accent font-sans">待执行操作 ({{ store.state.pendingBatchOps.length }})</span>
              <div class="flex gap-1">
                <button
                  class="text-[9px] px-2 py-0.5 rounded bg-brand-accent/20 text-brand-accent hover:bg-brand-accent/30 font-sans"
                  :disabled="store.state.isLoading"
                  @click="runPending"
                >
                  执行全部
                </button>
                <button
                  class="text-[9px] px-2 py-0.5 rounded bg-white/5 text-white/40 hover:text-white/70 font-sans"
                  @click="store.clearPendingBatchOps()"
                >
                  清空
                </button>
              </div>
            </div>
            <div
              v-for="(op, idx) in store.state.pendingBatchOps"
              :key="idx"
              class="text-[10px] text-white/50 font-mono rounded px-2 py-1 bg-brand-bg/30"
            >
              {{ op.type }} → {{ (op.params as any)?.operation || '-' }}
            </div>
          </div>

          <div v-if="store.state.batchTasks.length === 0 && store.state.pendingBatchOps.length === 0" class="flex flex-col items-center justify-center h-full">
            <ListTodo :size="32" class="text-brand-muted/30 mb-2" />
            <p class="text-xs text-white/30 font-sans">暂无批处理任务</p>
            <p class="text-[10px] text-white/20 font-sans mt-1 text-center">
              在处理面板中点击"添加到队列"<br/>可批量处理多个文件
            </p>
          </div>

          <div
            v-for="task in store.state.batchTasks"
            :key="task.id"
            class="rounded-md p-2.5 bg-brand-bg/40 space-y-1.5"
          >
            <div class="flex items-center justify-between">
              <span class="text-xs text-white/70 font-sans truncate max-w-[160px]">{{ task.name }}</span>
              <span
                class="text-[10px] px-1.5 py-0.5 rounded font-sans"
                :class="statusClass(task.status)"
              >
                {{ statusLabel(task.status) }}
              </span>
            </div>
            
            <div class="w-full h-1.5 bg-brand-muted/20 rounded-full overflow-hidden">
              <div
                class="h-full rounded-full transition-all duration-300"
                :class="progressBarClass(task.status)"
                :style="{ width: progressPct(task) + '%' }"
              />
            </div>
            
            <div class="flex items-center justify-between">
              <span class="text-[9px] text-white/30 font-mono">
                {{ task.progress }} / {{ task.total }}
              </span>
              <button
                v-if="task.status === 'completed' || task.status === 'completed_with_errors' || task.status === 'failed'"
                class="text-[9px] text-white/30 hover:text-white/60 font-sans"
                @click="removeTask(task.id)"
              >
                移除
              </button>
            </div>
            
            <div v-if="task.status === 'failed' && task.error" class="text-[9px] text-red-400/70 font-mono break-all">
              {{ task.error }}
            </div>
          </div>
        </div>

        <div class="px-3 py-2 border-t border-brand-muted/20 space-y-1">
          <button
            class="w-full rounded-md py-1.5 text-xs text-white/40 hover:text-white/70 hover:bg-white/5 transition-colors font-sans"
            @click="clearCompleted"
          >
            清除已完成
          </button>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, watch, ref } from 'vue'
import { ListTodo, X } from 'lucide-vue-next'
import { useAudioStore } from '@/composables/useAudioStore'
import type { BatchTask } from '@/composables/useAudioStore'

const store = useAudioStore()
const pollTimer = ref<number | null>(null)

function statusClass(status: BatchTask['status']): string {
  switch (status) {
    case 'pending': return 'bg-white/10 text-white/40'
    case 'processing': return 'bg-brand-accent/20 text-brand-accent'
    case 'completed': return 'bg-green-500/20 text-green-400'
    case 'completed_with_errors': return 'bg-yellow-500/20 text-yellow-400'
    case 'failed': return 'bg-red-500/20 text-red-400'
    default: return ''
  }
}

function progressBarClass(status: BatchTask['status']): string {
  switch (status) {
    case 'pending': return 'bg-white/20'
    case 'processing': return 'bg-brand-accent'
    case 'completed': return 'bg-green-500'
    case 'completed_with_errors': return 'bg-yellow-500'
    case 'failed': return 'bg-red-500'
    default: return 'bg-white/20'
  }
}

function statusLabel(status: BatchTask['status']): string {
  switch (status) {
    case 'pending': return '等待中'
    case 'processing': return '处理中'
    case 'completed': return '已完成'
    case 'completed_with_errors': return '部分完成'
    case 'failed': return '失败'
    default: return ''
  }
}

function progressPct(task: BatchTask): number {
  if (task.total === 0) return 0
  return Math.round((task.progress / task.total) * 100)
}

function removeTask(taskId: string) {
  store.removeBatchTask(taskId)
}

function clearCompleted() {
  const toRemove = store.state.batchTasks
    .filter(t => t.status === 'completed' || t.status === 'completed_with_errors' || t.status === 'failed')
    .map(t => t.id)
  toRemove.forEach(id => store.removeBatchTask(id))
}

async function runPending() {
  await store.runPendingBatch()
}

async function pollTasks() {
  const processingTasks = store.state.batchTasks.filter(
    t => t.status === 'processing' || t.status === 'pending'
  )
  for (const task of processingTasks) {
    await store.pollBatchStatus(task.id)
  }
}

function startPolling() {
  if (pollTimer.value) return
  pollTimer.value = window.setInterval(() => {
    pollTasks()
  }, 1000)
}

function stopPolling() {
  if (pollTimer.value) {
    clearInterval(pollTimer.value)
    pollTimer.value = null
  }
}

watch(() => store.state.batchTasks, (tasks) => {
  const hasActive = tasks.some(t => t.status === 'processing' || t.status === 'pending')
  if (hasActive) {
    startPolling()
  } else {
    stopPolling()
  }
}, { deep: true })

watch(() => store.state.showBatchPanel, (show) => {
  if (show) {
    const hasActive = store.state.batchTasks.some(t => t.status === 'processing' || t.status === 'pending')
    if (hasActive) startPolling()
  }
})

onMounted(() => {
  const hasActive = store.state.batchTasks.some(t => t.status === 'processing' || t.status === 'pending')
  if (hasActive) startPolling()
})

onUnmounted(() => {
  stopPolling()
})
</script>

<style scoped>
.slide-enter-active,
.slide-leave-active {
  transition: transform 0.3s ease;
}
.slide-enter-from,
.slide-leave-to {
  transform: translateX(100%);
}
</style>
