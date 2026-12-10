<script setup lang="ts">
import { ref, onMounted, watch } from "vue";
import { useRouter } from "vue-router";
import { api, message } from "../lib/api";
import { useWorkspace } from "../stores/workspace";
import { names } from "../types";
import type { Review } from "../types";
import Icon from "../components/Icon.vue";
const rows = ref<Review[]>([]),
  total = ref(0),
  offset = ref(0),
  label = ref(""),
  state = ref("all"),
  minimum = ref(0),
  order = ref("newest"),
  error = ref(""),
  busy = ref(false),
  expanded = ref("");
const store = useWorkspace(),
  router = useRouter();
let generation = 0;
async function load() {
  const token = ++generation;
  busy.value = true;
  error.value = "";
  try {
    const query = new URLSearchParams({
      offset: String(offset.value),
      limit: "20",
      order: order.value,
      min_probability: String(minimum.value / 100),
    });
    if (label.value) query.set("label", label.value);
    if (state.value === "flagged") query.set("flagged", "true");
    if (state.value === "incorrect") query.set("incorrect", "true");
    const data = await api<{ items: Review[]; total: number }>(
      "/reviews?" + query,
    );
    if (token === generation) {
      rows.value = data.items;
      total.value = data.total;
    }
  } catch (e) {
    if (token === generation) error.value = message(e);
  } finally {
    if (token === generation) busy.value = false;
  }
}
onMounted(load);
watch([label, state, minimum, order], () => {
  offset.value = 0;
  load();
});
async function open(row: Review) {
  if (!row.analysis_id) return;
  try {
    await store.openAnalysis(row.analysis_id);
    router.push("/screening");
  } catch (e) {
    error.value = message(e);
  }
}
</script>
<template>
  <div class="workspace-page review-page">
    <header class="page-heading">
      <div>
        <div class="eyebrow">IMAGE REVIEW</div>
        <h1>影像复核</h1>
        <span class="subtle-count">{{ total }} 条记录</span>
      </div>
      <div class="chapter-art review-art" aria-hidden="true">
        <i></i><i></i><i></i>
      </div>
    </header>
    <section class="review-records">
      <div class="filter-row">
        <select v-model="label" aria-label="疾病筛选">
          <option value="">全部标签</option>
          <option v-for="(name, key) in names" :key="key" :value="key">
            {{ name }}
          </option></select
        ><select v-model="state" aria-label="复核状态">
          <option value="all">全部记录</option>
          <option value="incorrect">不一致</option>
          <option value="flagged">待复核</option></select
        ><label v-if="label" class="inline-range"
          >评分 ≥
          <input
            v-model="minimum"
            type="number"
            min="0"
            max="100"
            aria-label="最低评分"
          />%</label
        ><select v-model="order" class="filter-end" aria-label="排序">
          <option value="newest">最新优先</option>
          <option value="oldest">最早优先</option>
        </select>
      </div>
      <p v-if="error" class="error-line" role="alert">{{ error }}</p>
      <div v-if="busy" class="page-empty"><span class="spinner"></span></div>
      <section v-else-if="!rows.length" class="page-empty">
        <span class="empty-symbol" aria-hidden="true">↗</span>
        <h2>暂无复核记录</h2>
        <RouterLink class="text-button" to="/screening"
          >眼底筛查 <Icon :size="16"
        /></RouterLink>
      </section>
      <div v-else class="review-table-wrap">
        <table class="review-table">
          <thead>
            <tr>
              <th>日期</th>
              <th>标签</th>
              <th>判定</th>
              <th>置信度</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <template v-for="row in rows" :key="row.id"
              ><tr @click="expanded = expanded === row.id ? '' : row.id">
                <td>
                  {{ new Date(row.created_at).toLocaleDateString("zh-CN") }}
                </td>
                <td>
                  <span class="table-label">{{
                    row.result.labels
                      ?.filter((_, i) => row.result.preds[i])
                      .map((l) => names[l])
                      .join(" · ") || "历史记录"
                  }}</span>
                </td>
                <td>
                  <span
                    class="state-tag"
                    :class="{ attention: !row.correct || row.flagged }"
                    >{{
                      row.flagged ? "待复核" : row.correct ? "一致" : "不一致"
                    }}</span
                  >
                </td>
                <td>{{ row.confidence ? row.confidence + " / 5" : "—" }}</td>
                <td>
                  <button
                    class="icon-button"
                    :aria-label="expanded === row.id ? '收起记录' : '展开记录'"
                    @click.stop="expanded = expanded === row.id ? '' : row.id"
                  >
                    <Icon name="chevron" :size="16" />
                  </button>
                </td>
              </tr>
              <tr v-if="expanded === row.id" class="review-expanded">
                <td colspan="5">
                  <p>{{ row.comment || "—" }}</p>
                  <button
                    v-if="row.analysis_id"
                    class="text-button"
                    @click="open(row)"
                  >
                    查看影像 <Icon :size="16" /></button
                  ><small v-else>历史导入 · 未关联影像</small>
                </td>
              </tr></template
            >
          </tbody>
        </table>
      </div>
      <div v-if="total > 20" class="pagination">
        <button
          :disabled="offset === 0"
          @click="
            offset -= 20;
            load();
          "
        >
          上一页</button
        ><span
          >{{ Math.floor(offset / 20) + 1 }} / {{ Math.ceil(total / 20) }}</span
        ><button
          :disabled="offset + 20 >= total"
          @click="
            offset += 20;
            load();
          "
        >
          下一页
        </button>
      </div>
    </section>
  </div>
</template>
