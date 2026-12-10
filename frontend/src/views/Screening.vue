<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from "vue";
import { useRouter } from "vue-router";
import Icon from "../components/Icon.vue";
import MediaImage from "../components/MediaImage.vue";
import { api, message } from "../lib/api";
import { useWorkspace } from "../stores/workspace";
import { names } from "../types";
import type { Analysis, Case } from "../types";
const store = useWorkspace(),
  router = useRouter();
const files = ref<Record<string, File | null>>({ left: null, right: null }),
  previews = ref<Record<string, string>>({}),
  cases = ref<Case[]>([]),
  samples = ref<string[]>([]),
  casesTotal = ref(0),
  samplesTotal = ref(0),
  selectedSamples = ref<string[]>([]);
let disposed = false;
const error = ref(""),
  busy = ref(""),
  casePanel = ref(false),
  camLabel = ref("D"),
  camUrl = ref(""),
  reviewOpen = ref(false),
  saved = ref(false);
const correct = ref(true),
  flagged = ref(false),
  confidence = ref(3),
  comment = ref("");
const ready = computed(
  () => !!store.activeCase || (!!files.value.left && !!files.value.right),
);
const modelReady = computed(
  () => store.capabilities?.inference.available ?? false,
);
const result = computed(() => store.analysis?.result);
const positives = computed(
  () =>
    result.value?.labels.filter(
      (label, i) => result.value?.preds[i] && label !== "N",
    ) ?? [],
);
async function loadCases(more = false) {
  const response = await api<{ items: Case[]; total: number }>(
    "/cases?offset=" + (more ? cases.value.length : 0),
  );
  cases.value = more ? [...cases.value, ...response.items] : response.items;
  casesTotal.value = response.total;
}
async function loadSamples(more = false) {
  const response = await api<{ items: string[]; total: number }>(
    "/samples?offset=" + (more ? samples.value.length : 0),
  );
  samples.value = more ? [...samples.value, ...response.items] : response.items;
  samplesTotal.value = response.total;
}
async function more(kind: "cases" | "samples") {
  try {
    if (kind === "cases") await loadCases(true);
    else await loadSamples(true);
  } catch (e) {
    error.value = message(e);
  }
}
onMounted(async () => {
  try {
    await Promise.all([loadCases(), store.refresh()]);
    if (store.capabilities?.samples) await loadSamples();
  } catch (e) {
    error.value = message(e);
  }
});
onBeforeUnmount(() => {
  disposed = true;
  Object.values(previews.value).forEach((url) => URL.revokeObjectURL(url));
});
function choose(eye: string, event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (!file) return;
  store.activeCase = null;
  store.analysis = null;
  camUrl.value = "";
  if (previews.value[eye]) URL.revokeObjectURL(previews.value[eye]);
  files.value[eye] = file;
  previews.value[eye] = URL.createObjectURL(file);
  error.value = "";
}
function reset() {
  Object.values(previews.value).forEach((url) => URL.revokeObjectURL(url));
  previews.value = {};
  files.value = { left: null, right: null };
  store.activeCase = null;
  store.analysis = null;
  camUrl.value = "";
  error.value = "";
}
async function selectCase(item: Case) {
  busy.value = "loading";
  error.value = "";
  try {
    const c = await api<Case>("/cases/" + item.id);
    if (disposed) return;
    store.selectCase(c);
    camUrl.value = "";
    casePanel.value = false;
    files.value = { left: null, right: null };
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
async function upload() {
  if (store.activeCase) return;
  const form = new FormData();
  for (const eye of ["left", "right"]) form.append(eye, files.value[eye]!);
  const item = await api<Case>("/cases", { method: "POST", body: form });
  if (disposed) return;
  store.selectCase(item);
  await loadCases();
}
async function analyze() {
  busy.value = "analysis";
  error.value = "";
  camUrl.value = "";
  try {
    await upload();
    if (disposed || !store.activeCase) return;
    const caseId = store.activeCase.id;
    const analysis = await api<Analysis>("/cases/" + caseId + "/analyses", {
      method: "POST",
    });
    if (!disposed && store.activeCase?.id === caseId) store.analysis = analysis;
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
async function saveImages() {
  busy.value = "upload";
  error.value = "";
  try {
    await upload();
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
async function makeCam() {
  if (!store.analysis) return;
  const analysisId = store.analysis.id;
  busy.value = "cam";
  error.value = "";
  try {
    const data = await api<{ url: string }>(
      `/analyses/${store.analysis.id}/cam/${camLabel.value}`,
      { method: "POST" },
    );
    if (!disposed && store.analysis?.id === analysisId)
      camUrl.value = data.url + "?v=" + Date.now();
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
async function saveReview() {
  if (!store.analysis || busy.value) return;
  busy.value = "review";
  error.value = "";
  try {
    await api("/feedback", {
      method: "POST",
      body: JSON.stringify({
        analysis_id: store.analysis.id,
        correct: correct.value,
        flagged: flagged.value,
        confidence: confidence.value,
        comment: comment.value,
      }),
    });
    saved.value = true;
    reviewOpen.value = false;
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
async function importSamples() {
  busy.value = "sample";
  error.value = "";
  try {
    for (const id of selectedSamples.value) {
      const c = await api<Case>(
        "/samples/" + encodeURIComponent(id) + "/import",
        { method: "POST" },
      );
      if (disposed) return;
      store.selectCase(c);
    }
    selectedSamples.value = [];
    await loadCases();
    casePanel.value = false;
  } catch (e) {
    error.value = message(e);
  } finally {
    busy.value = "";
  }
}
</script>
<template>
  <div class="workspace-page screening-page">
    <header class="page-heading">
      <div>
        <div class="eyebrow">RETINAL IMAGING</div>
        <h1>眼底筛查</h1>
      </div>
      <div class="heading-actions">
        <button
          class="text-button"
          :disabled="!!busy"
          @click="casePanel = !casePanel"
        >
          病例 <Icon name="chevron" :size="16" /></button
        ><button
          class="icon-button"
          aria-label="新建筛查"
          :disabled="!!busy"
          @click="reset"
        >
          <Icon name="plus" />
        </button>
      </div>
    </header>
    <p v-if="error" class="error-line" role="alert">{{ error }}</p>
    <section v-if="casePanel" class="case-panel">
      <div class="panel-title">
        <h2>病例</h2>
        <button
          class="icon-button"
          aria-label="关闭病例"
          @click="casePanel = false"
        >
          <Icon name="close" />
        </button>
      </div>
      <p v-if="!cases.length" class="empty-inline">暂无病例</p>
      <div class="case-list">
        <button
          v-for="item in cases"
          :key="item.id"
          :disabled="!!busy"
          @click="selectCase(item)"
        >
          <span>{{ item.title || item.created_at.slice(0, 10) }}</span
          ><small>{{ item.id.slice(0, 8) }}</small
          ><Icon name="chevron" :size="16" />
        </button>
      </div>
      <button
        v-if="cases.length < casesTotal"
        class="text-button"
        @click="more('cases')"
      >
        更多病例
      </button>
      <details v-if="samples.length">
        <summary>本地样例</summary>
        <div class="sample-list">
          <label v-for="id in samples" :key="id" class="check-label"
            ><input type="checkbox" :value="id" v-model="selectedSamples" />{{
              id
            }}</label
          >
        </div>
        <button
          v-if="samples.length < samplesTotal"
          class="text-button"
          @click="more('samples')"
        >
          更多样例
        </button>
        <button
          class="button primary small"
          :disabled="!selectedSamples.length || !!busy"
          @click="importSamples"
        >
          载入 {{ selectedSamples.length || "" }}
        </button>
      </details>
    </section>
    <div class="screening-layout">
      <section class="image-workspace">
        <div class="image-pair">
          <div
            v-for="[eye, label, tag] in [
              ['left', '左眼', 'OS'],
              ['right', '右眼', 'OD'],
            ]"
            :key="eye"
            class="eye-frame"
            :class="{ filled: store.activeCase?.images[eye] || previews[eye] }"
          >
            <div class="eye-label">
              <span>{{ label }}</span
              ><span>{{ tag }}</span>
            </div>
            <MediaImage
              v-if="store.activeCase?.images[eye]"
              :src="store.activeCase.images[eye]"
              :alt="label + '眼底影像'"
            /><img
              v-else-if="previews[eye]"
              :src="previews[eye]"
              :alt="label + '预览'"
            /><label v-else class="upload-target"
              ><Icon name="plus" :size="30" /><span>{{ label }}</span
              ><input
                type="file"
                :disabled="!!busy"
                accept="image/png,image/jpeg"
                :aria-label="'上传' + label"
                @change="choose(eye, $event)" /></label
            ><label
              v-if="previews[eye] && !store.activeCase"
              class="replace-image"
              >更换<input
                type="file"
                :disabled="!!busy"
                accept="image/png,image/jpeg"
                :aria-label="'更换' + label"
                @change="choose(eye, $event)"
            /></label>
          </div>
        </div>
        <div class="image-toolbar">
          <span v-if="store.activeCase" class="image-status"
            >{{ store.activeCase.created_at.slice(0, 10)
            }}<span v-for="(q, eye) in store.activeCase.quality" :key="eye"
              >{{ eye === "left" ? "左眼" : "右眼" }} ·
              {{
                q.overall === "ok"
                  ? "质量可用"
                  : q.overall === "warn"
                    ? "质量待复核"
                    : "质量偏低"
              }}</span
            ></span
          ><span v-else></span>
          <div class="toolbar-actions">
            <button
              v-if="!store.activeCase && files.left && files.right"
              class="text-button"
              :disabled="!!busy"
              @click="saveImages"
            >
              保存影像</button
            ><button
              class="button primary"
              :disabled="!ready || !!busy || !modelReady"
              @click="analyze"
            >
              {{ busy === "analysis" ? "分析中" : "开始分析"
              }}<span v-if="busy === 'analysis'" class="spinner"></span
              ><Icon v-else />
            </button>
          </div>
        </div>
        <div v-if="!modelReady" class="quiet-state">模型未就绪</div>
        <section v-if="result" class="cam-section">
          <div class="panel-title">
            <h2>关注区域</h2>
            <div class="inline-controls">
              <select v-model="camLabel" aria-label="热力图标签">
                <option
                  v-for="label in result.labels"
                  :key="label"
                  :value="label"
                >
                  {{ names[label] }}
                </option></select
              ><button class="text-button" :disabled="!!busy" @click="makeCam">
                {{ busy === "cam" ? "生成中" : "生成热力图" }}
                <Icon :size="16" />
              </button>
            </div>
          </div>
          <div v-if="camUrl" class="cam-image">
            <MediaImage :src="camUrl" alt="病例级 Grad-CAM 热力图" />
          </div>
        </section>
      </section>
      <aside class="analysis-panel">
        <template v-if="result"
          ><div class="result-top">
            <span class="eyebrow">ANALYSIS</span
            ><span class="result-scope">双眼联合</span>
          </div>
          <h2>{{ positives.length ? "影像待复核" : "未见特定异常" }}</h2>
          <p v-if="positives.length" class="result-labels">
            {{ positives.map((label) => names[label]).join(" · ") }}
          </p>
          <div class="score-heading">
            <span>模型评分</span><span>0—100%</span>
          </div>
          <div class="score-list" role="table" aria-label="八标签模型评分">
            <div
              v-for="(label, i) in result.labels"
              :key="label"
              class="score-row"
              role="row"
            >
              <div class="score-row-label">
                <span role="cell">{{ names[label] }}</span
                ><strong role="cell"
                  >{{ (result.probs[i] * 100).toFixed(1)
                  }}<small>%</small></strong
                >
              </div>
              <div
                class="score-track"
                :title="`${names[label]} ${(result.probs[i] * 100).toFixed(1)}%，阈值 ${(result.thresholds[i] * 100).toFixed(1)}%`"
              >
                <span :style="{ width: result.probs[i] * 100 + '%' }"></span
                ><i :style="{ left: result.thresholds[i] * 100 + '%' }"></i>
              </div>
            </div>
          </div>
          <div class="result-actions">
            <button class="button primary" @click="router.push('/consult')">
              关联咨询 <Icon /></button
            ><button
              class="button secondary"
              @click="
                reviewOpen = true;
                saved = false;
              "
            >
              {{ saved ? "已复核" : "复核记录" }}
            </button>
          </div>
          <details class="technical-details">
            <summary>分析详情</summary>
            <dl>
              <dt>模型</dt>
              <dd>{{ result.model_version }}</dd>
              <dt>设备</dt>
              <dd>{{ result.device.toUpperCase() }}</dd>
              <dt>耗时</dt>
              <dd>{{ result.inference_ms }} ms</dd>
              <dt>TTA</dt>
              <dd>{{ result.tta_enabled ? "开启" : "关闭" }}</dd>
            </dl>
            <div v-for="(q, eye) in store.activeCase?.quality" :key="eye">
              <h4>{{ eye === "left" ? "左眼" : "右眼" }}</h4>
              <div
                v-for="check in q.checks"
                :key="check.name"
                class="quality-detail"
              >
                <span>{{ check.name }}</span
                ><span>{{ check.value }}</span
                ><small>{{ check.note }}</small>
              </div>
            </div>
          </details></template
        >
        <div v-else class="analysis-empty">
          <div class="crosshair" aria-hidden="true"></div>
          <h2>分析结果</h2>
          <span>—</span>
        </div>
      </aside>
    </div>
    <div
      v-if="reviewOpen"
      class="modal-backdrop"
      @click.self="reviewOpen = false"
    >
      <section
        class="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="review-title"
      >
        <button
          class="modal-close icon-button"
          aria-label="关闭"
          @click="reviewOpen = false"
        >
          <Icon name="close" />
        </button>
        <h2 id="review-title">影像复核</h2>
        <form @submit.prevent="saveReview">
          <label
            >判定<select v-model="correct">
              <option :value="true">一致</option>
              <option :value="false">不一致</option>
            </select></label
          ><label
            >置信度<select v-model="confidence">
              <option v-for="i in 5" :value="i" :key="i">{{ i }} / 5</option>
            </select></label
          ><label class="check-label"
            ><input type="checkbox" v-model="flagged" />待进一步复核</label
          ><label
            >备注<textarea
              v-model="comment"
              maxlength="2000"
              rows="3"
            ></textarea></label
          ><button class="button primary" type="submit" :disabled="!!busy">
            保存 <Icon name="check" />
          </button>
        </form>
      </section>
    </div>
  </div>
</template>
