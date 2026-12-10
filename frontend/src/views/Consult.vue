<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";
import Icon from "../components/Icon.vue";
import EvidenceList from "../components/EvidenceList.vue";
import { api, checked, download, headers, message } from "../lib/api";
import { readSSE } from "../lib/sse";
import { markdown } from "../lib/markdown";
import { useWorkspace } from "../stores/workspace";
import type { ChatMessage, Conversation, Evidence } from "../types";
const store = useWorkspace(),
  linked = ref(true),
  question = ref(""),
  messages = ref<ChatMessage[]>([]),
  conversation = ref<Conversation | null>(null),
  error = ref(""),
  busy = ref(false),
  consent = ref(false),
  consentOpen = ref(false),
  contextOpen = ref(false),
  chat = ref<HTMLElement | null>(null);
const symptoms = ref(""),
  history = ref(""),
  findings = ref(""),
  age = ref<number | undefined>(),
  sex = ref(""),
  currentEvidence = ref<Evidence[]>([]),
  generating = ref(false);
let controller: AbortController | undefined,
  epoch = 0;
const scope = computed(() =>
  linked.value && store.activeCase
    ? `${store.activeCase.id}:${store.analysis?.id ?? ""}`
    : "independent",
);
const storageKey = computed(() => "retinascope:conversation:" + scope.value);
async function restore() {
  const token = ++epoch;
  controller?.abort();
  busy.value = false;
  messages.value = [];
  conversation.value = null;
  error.value = "";
  const cacheKey = storageKey.value;
  let id: string | null = null;
  try {
    id = sessionStorage.getItem(cacheKey);
  } catch {}
  if (!id) return;
  try {
    const c = await api<Conversation>("/conversations/" + id);
    if (token === epoch) {
      conversation.value = c;
      messages.value = c.messages ?? [];
      await bottom();
    }
  } catch {
    try {
      if (token === epoch) sessionStorage.removeItem(cacheKey);
    } catch {}
  }
}
onMounted(() => {
  restore();
  store.refresh().catch(() => {});
});
watch(scope, () => {
  symptoms.value = "";
  history.value = "";
  findings.value = "";
  age.value = undefined;
  sex.value = "";
  restore();
});
onBeforeUnmount(() => {
  epoch++;
  controller?.abort();
});
async function bottom() {
  await nextTick();
  if (chat.value) chat.value.scrollTop = chat.value.scrollHeight;
}
async function ensureConversation(expectedEpoch: number, signal: AbortSignal) {
  const cacheKey = storageKey.value;
  if (conversation.value) return conversation.value;
  const c = await api<Conversation>("/conversations", {
    method: "POST",
    signal,
    body: JSON.stringify({
      case_id: linked.value ? (store.activeCase?.id ?? null) : null,
      analysis_id: linked.value ? (store.analysis?.id ?? null) : null,
    }),
  });
  if (expectedEpoch !== epoch) return c;
  conversation.value = c;
  try {
    sessionStorage.setItem(cacheKey, c.id);
  } catch {}
  return c;
}
function submit() {
  if (!question.value.trim() || busy.value) return;
  if (!consent.value) {
    consentOpen.value = true;
    return;
  }
  send();
}
async function send() {
  const text = question.value.trim();
  if (!text || busy.value) return;
  const token = epoch;
  busy.value = true;
  generating.value = true;
  error.value = "";
  currentEvidence.value = [];
  controller = new AbortController();
  const signal = controller.signal;
  let assistant: ChatMessage | undefined,
    completed = false;
  try {
    const c = await ensureConversation(token, signal);
    if (token !== epoch) return;
    question.value = "";
    messages.value.push({ role: "user", content: text, evidence: [] });
    assistant = { role: "assistant", content: "", evidence: [] };
    messages.value.push(assistant);
    const index = messages.value.length - 1;
    await bottom();
    const response = await checked(
      await fetch(`/api/v1/conversations/${c.id}/stream`, {
        method: "POST",
        headers: headers(true),
        signal,
        body: JSON.stringify({
          request_id: crypto.randomUUID(),
          question: text,
          symptoms: symptoms.value,
          history: history.value,
          findings: findings.value,
          age: age.value ?? null,
          sex: sex.value,
          cloud_consent: consent.value,
        }),
      }),
    );
    await readSSE(response, ({ event, data }) => {
      if (token !== epoch) return;
      if (event === "error") throw new Error(String(data.message));
      if (event === "evidence") {
        currentEvidence.value = (data.results ?? []) as Evidence[];
        messages.value[index].evidence = currentEvidence.value;
      }
      if (event === "delta") {
        generating.value = false;
        messages.value[index].content += String(data.text);
        bottom();
      }
      if (event === "done") {
        completed = true;
        messages.value[index].content = String(data.answer);
        generating.value = false;
        bottom();
      }
    });
    if (!completed) throw new Error("响应已中断");
  } catch (e) {
    if (token === epoch) {
      if (!(e instanceof DOMException && e.name === "AbortError"))
        error.value = message(e);
      if (conversation.value) {
        const c = await api<Conversation>(
          "/conversations/" + conversation.value.id,
        ).catch(() => null);
        if (c && token === epoch) messages.value = c.messages ?? [];
      }
      if (!completed && !question.value) question.value = text;
    }
  } finally {
    if (token === epoch) {
      busy.value = false;
      generating.value = false;
      await bottom();
    }
  }
}
async function clear() {
  if (busy.value || !conversation.value) return;
  try {
    await api("/conversations/" + conversation.value.id + "/messages", {
      method: "DELETE",
    });
    messages.value = [];
    currentEvidence.value = [];
    error.value = "";
  } catch (e) {
    error.value = message(e);
  }
}
async function save(format: "txt" | "json") {
  if (!conversation.value) return;
  try {
    await download(
      `/conversations/${conversation.value.id}/export?format=${format}`,
      "retinascope-consultation." + format,
    );
  } catch (e) {
    error.value = message(e);
  }
}
</script>
<template>
  <div class="workspace-page consult-page">
    <header class="page-heading">
      <div>
        <div class="eyebrow">EVIDENCE-BASED CONVERSATION</div>
        <h1>AI 咨询</h1>
      </div>
      <div class="chapter-art consultation-art" aria-hidden="true">
        <i></i><span></span>
      </div>
      <div class="heading-actions">
        <select
          v-if="store.activeCase"
          v-model="linked"
          aria-label="病例关联"
          :disabled="busy"
        >
          <option :value="true">当前病例</option>
          <option :value="false">独立咨询</option>
        </select>
        <details class="export-menu">
          <summary aria-label="导出会话"><Icon name="download" /></summary>
          <div>
            <button :disabled="!messages.length || busy" @click="save('txt')">
              TXT</button
            ><button :disabled="!messages.length || busy" @click="save('json')">
              JSON
            </button>
          </div>
        </details>
        <button
          class="icon-button"
          aria-label="清空会话"
          :disabled="busy || !messages.length"
          @click="clear"
        >
          <Icon name="reset" />
        </button>
      </div>
    </header>
    <section class="conversation-workspace">
      <div class="consult-context">
        <button class="text-button" @click="contextOpen = !contextOpen">
          病例信息
          <Icon
            name="chevron"
            :size="15"
            :class="{ rotated: contextOpen }"
          /></button
        ><span v-if="linked && store.analysis" class="context-link"
          >已关联影像</span
        >
        <div v-if="contextOpen" class="clinical-form">
          <label
            >年龄<input
              v-model.number="age"
              type="number"
              min="0"
              max="120"
              :disabled="busy" /></label
          ><label
            >性别<select v-model="sex" :disabled="busy">
              <option value="">—</option>
              <option>男</option>
              <option>女</option>
              <option>其他</option>
            </select></label
          ><label class="wide"
            >症状<input
              v-model="symptoms"
              maxlength="2000"
              :disabled="busy" /></label
          ><label class="wide"
            >既往病史<input
              v-model="history"
              maxlength="2000"
              :disabled="busy" /></label
          ><label class="wide"
            >检查发现<input
              v-model="findings"
              maxlength="2000"
              :disabled="busy"
          /></label>
        </div>
      </div>
      <section
        ref="chat"
        class="chat-messages"
        aria-label="对话记录"
        aria-live="polite"
      >
        <div v-if="!messages.length" class="chat-empty">
          <div class="consult-orbit" aria-hidden="true">
            <i></i><span></span>
          </div>
        </div>
        <article
          v-for="(item, i) in messages"
          :key="item.id || i"
          class="chat-message"
          :class="item.role"
        >
          <span class="chat-role">{{
            item.role === "user" ? "你" : "RetinaScope"
          }}</span>
          <div v-if="item.role === 'user'" class="user-content">
            {{ item.content }}
          </div>
          <div v-else>
            <div v-if="!item.content && busy" class="thinking">
              <span></span><span></span><span></span>
            </div>
            <div v-else class="markdown" v-html="markdown(item.content)"></div>
            <EvidenceList :items="item.evidence" />
          </div>
        </article>
      </section>
      <div class="composer-wrap">
        <p v-if="error" class="error-line" role="alert">{{ error }}</p>
        <form class="composer" @submit.prevent="submit">
          <textarea
            v-model="question"
            aria-label="咨询问题"
            rows="2"
            maxlength="4000"
            :disabled="busy"
            @keydown.enter.exact.prevent="submit"
          ></textarea
          ><button
            v-if="busy"
            class="send-button stop"
            type="button"
            aria-label="停止生成"
            @click="controller?.abort()"
          >
            <Icon name="stop" :size="18" /></button
          ><button
            v-else
            class="send-button"
            type="submit"
            :disabled="!question.trim()"
            aria-label="发送"
          >
            <Icon :size="20" />
          </button>
        </form>
        <div class="composer-meta">
          <span>DeepSeek</span
          ><span v-if="busy">{{ generating ? "处理中" : "文本交付" }}</span
          ><span v-else>{{ question.length }} / 4000</span>
        </div>
      </div>
    </section>
    <div
      v-if="consentOpen"
      class="modal-backdrop"
      @click.self="consentOpen = false"
    >
      <section
        class="modal consent-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="consent-title"
      >
        <button
          class="modal-close icon-button"
          aria-label="关闭"
          @click="consentOpen = false"
        >
          <Icon name="close" /></button
        ><span class="eyebrow">DATA PRIVACY</span>
        <h2 id="consent-title">云端处理</h2>
        <p>
          症状、病史摘要、模型结果及对话将发送至
          DeepSeek，不含原始眼底影像。自由文本可能包含身份信息。
        </p>
        <div class="modal-actions">
          <button class="button secondary" @click="consentOpen = false">
            取消</button
          ><button
            class="button primary"
            @click="
              consent = true;
              consentOpen = false;
              send();
            "
          >
            同意并发送 <Icon />
          </button>
        </div>
      </section>
    </div>
  </div>
</template>
