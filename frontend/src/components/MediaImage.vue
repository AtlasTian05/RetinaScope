<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from "vue";
import { mediaBlob } from "../lib/api";
const props = defineProps<{ src: string; alt: string }>();
const url = ref(""),
  error = ref(false);
let controller: AbortController | undefined;
let owned = false;
watch(
  () => props.src,
  async (src) => {
    controller?.abort();
    controller = new AbortController();
    const signal = controller.signal;
    if (owned && url.value) URL.revokeObjectURL(url.value);
    owned = false;
    url.value = "";
    error.value = false;
    if (!src) return;
    if (src.startsWith("blob:")) {
      url.value = src;
      return;
    }
    try {
      const blob = await mediaBlob(src, signal);
      if (!signal.aborted) {
        url.value = URL.createObjectURL(blob);
        owned = true;
      }
    } catch {
      if (!signal.aborted) error.value = true;
    }
  },
  { immediate: true },
);
onBeforeUnmount(() => {
  controller?.abort();
  if (owned && url.value) URL.revokeObjectURL(url.value);
});
</script>
<template>
  <img v-if="url" :src="url" :alt="alt" /><span
    v-else-if="error"
    class="media-error"
    >影像不可用</span
  >
</template>
