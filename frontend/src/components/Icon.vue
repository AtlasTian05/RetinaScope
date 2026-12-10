<script setup lang="ts">
withDefaults(defineProps<{ name?: string; size?: number }>(), {
  name: "arrow",
  size: 20,
});
const paths: Record<string, string> = {
  arrow: "M5 12h14m-6-6 6 6-6 6",
  plus: "M12 5v14M5 12h14",
  close: "m6 6 12 12M6 18 18 6",
  upload: "M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4",
  check: "m5 12 4 4L19 6",
  chevron: "m9 5 7 7-7 7",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zm10-3a3 3 0 1 0 0 6 3 3 0 0 0 0-6",
  menu: "M4 7h16M4 12h16M4 17h16",
  download: "M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4",
  stop: "M6 6h12v12H6z",
  search: "M10.5 3a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15zM16 16l5 5",
  reset: "M4 10a8 8 0 1 1 1 8M4 4v6h6",
};
</script>
<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.5"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path :d="paths[name] || paths.arrow" />
  </svg>
</template>
