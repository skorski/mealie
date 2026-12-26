<template>
  <section class="insight-panel" :class="{ 'insight-panel--flush': flush }">
    <header v-if="title || $slots.actions" class="insight-panel__header">
      <div class="insight-panel__heading">
        <div class="insight-panel__title">
          <v-icon v-if="icon" :icon="icon" size="18" class="insight-panel__icon" />
          {{ title }}
        </div>
        <div v-if="subtitle" class="insight-panel__subtitle">
          {{ subtitle }}
        </div>
      </div>
      <div v-if="$slots.actions" class="insight-panel__actions">
        <slot name="actions" />
      </div>
    </header>
    <div class="insight-panel__body">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
defineProps<{
  title?: string;
  subtitle?: string;
  icon?: string;
  flush?: boolean;
}>();
</script>

<style scoped>
.insight-panel {
  border: 1px solid rgba(var(--v-theme-on-surface), 0.09);
  border-radius: 14px;
  background: rgb(var(--v-theme-surface));
  overflow: hidden;
}

.insight-panel__header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px 0;
}

.insight-panel__heading {
  min-width: 0;
  flex: 1 1 260px;
}

.insight-panel__title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.insight-panel__icon {
  opacity: 0.6;
}

.insight-panel__subtitle {
  margin-top: 2px;
  font-size: 13px;
  line-height: 1.45;
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.insight-panel__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.insight-panel__body {
  padding: 14px 20px 18px;
}

.insight-panel--flush .insight-panel__body {
  padding: 12px 0 0;
}
</style>
