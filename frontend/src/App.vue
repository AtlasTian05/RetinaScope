<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute } from "vue-router";
import Icon from "./components/Icon.vue";
import { useWorkspace } from "./stores/workspace";
const route = useRoute(),
  store = useWorkspace(),
  mobile = ref(false),
  settings = ref(false),
  key = ref(""),
  error = ref("");
const links = [
  ["/screening", "眼底筛查"],
  ["/graph", "医学图谱"],
  ["/review", "影像复核"],
  ["/consult", "AI 咨询"],
];
onMounted(() => store.refresh().catch(() => {}));
async function connect() {
  try {
    await store.connect(key.value);
    settings.value = false;
    error.value = "";
    key.value = "";
  } catch {
    error.value = "连接失败";
  }
}
</script>
<template>
  <div class="site" :class="{ 'home-site': route.path === '/' }">
    <header class="site-header">
      <RouterLink class="brand" to="/" @click="mobile = false"
        ><span class="brand-mark"></span>RetinaScope</RouterLink
      >
      <nav :class="{ open: mobile }" aria-label="主导航">
        <RouterLink
          v-for="[path, label] in links"
          :key="path"
          :to="path"
          @click="mobile = false"
          >{{ label }}</RouterLink
        >
      </nav>
      <div class="header-actions">
        <button
          class="connection"
          aria-label="连接设置"
          @click="settings = true"
        >
          <span :class="{ connected: store.capabilities }"></span></button
        ><button
          class="menu-button"
          aria-label="展开导航"
          @click="mobile = !mobile"
        >
          <Icon name="menu" />
        </button>
      </div>
    </header>
    <main><RouterView /></main>
    <footer class="site-footer">
      <RouterLink to="/" class="footer-brand">RetinaScope</RouterLink
      ><span>仅供研究与筛查辅助，不替代医生诊断。</span
      ><span class="footer-year">© {{ new Date().getFullYear() }}</span>
    </footer>
    <div v-if="settings" class="modal-backdrop" @click.self="settings = false">
      <section
        class="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="connection-title"
      >
        <button
          class="modal-close icon-button"
          aria-label="关闭"
          @click="settings = false"
        >
          <Icon name="close" />
        </button>
        <h2 id="connection-title">连接设置</h2>
        <form @submit.prevent="connect">
          <label
            >访问凭证<input v-model="key" type="password" autocomplete="off"
          /></label>
          <p v-if="error" class="error-line" role="alert">{{ error }}</p>
          <button class="button primary" type="submit">连接 <Icon /></button>
        </form>
      </section>
    </div>
  </div>
</template>
