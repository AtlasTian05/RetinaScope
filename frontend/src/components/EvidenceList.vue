<script setup lang="ts">
import type { Evidence } from "../types";
defineProps<{ items: Evidence[] }>();
</script>
<template>
  <details v-if="items.length" class="evidence">
    <summary>
      参考来源 <span>{{ items.length }}</span>
    </summary>
    <article v-for="item in items" :key="item.citation_id">
      <header>
        <b>[{{ item.reference }}] {{ item.title }}</b
        ><span>{{ item.source }}</span>
      </header>
      <p>{{ item.text }}</p>
      <small>项目参考材料 · 未经临床审核</small>
    </article>
  </details>
</template>
