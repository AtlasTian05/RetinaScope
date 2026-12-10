<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, watch } from "vue";
import { api, message } from "../lib/api";
import { adjacency, expandScope, scopedEdges, worldPoint } from "../lib/graph";
import { useGraphLayout } from "../composables/useGraphLayout";
import { useWorkspace } from "../stores/workspace";
import type { MedicalGraph, Evidence } from "../types";
import Icon from "../components/Icon.vue";
import EvidenceList from "../components/EvidenceList.vue";
const store = useWorkspace();
const data = ref<MedicalGraph>({ nodes: [], edges: [] }),
  selectedId = ref(""),
  previewId = ref("");
const query = ref(""),
  error = ref(""),
  evidence = ref<Evidence[]>([]),
  table = ref(false);
const busy = ref(false),
  loading = ref(true),
  indexBusy = ref(false),
  announcement = ref("");
const host = ref<HTMLElement | null>(null),
  svg = ref<SVGSVGElement | null>(null);
const enabled = computed(() => !table.value);
const layout = useGraphLayout(host, enabled);
const { nodes, camera, size, moving, framing, reduced } = layout;
const scope = ref<Set<string> | null>(null);
const map = computed(() => new Map(data.value.nodes.map((n) => [n.id, n])));
const positions = computed(() => new Map(nodes.value.map((n) => [n.id, n])));
const links = computed(() => adjacency(data.value.nodes, data.value.edges));
const selected = computed(() => map.value.get(selectedId.value));
const neighbors = computed(() =>
  [...(links.value.get(selectedId.value) ?? [])].map(
    (id) => map.value.get(id)!,
  ),
);
const highlightedId = computed(() => previewId.value || selectedId.value);
const neighborhood = computed(
  () =>
    new Set([
      highlightedId.value,
      ...(links.value.get(highlightedId.value) ?? []),
    ]),
);
const matching = computed(
  () =>
    new Set(
      data.value.nodes
        .filter((n) =>
          `${n.label} ${n.id}`
            .toLowerCase()
            .includes(query.value.trim().toLowerCase()),
        )
        .map((n) => n.id),
    ),
);
const visibleIds = computed(
  () => scope.value ?? new Set(data.value.nodes.map((n) => n.id)),
);
const edges = computed(() => scopedEdges(data.value.edges, visibleIds.value));
const tableEdges = computed(() =>
  edges.value.filter(
    (e) =>
      !query.value.trim() ||
      matching.value.has(e.source) ||
      matching.value.has(e.target),
  ),
);
const canExpand = computed(
  () =>
    scope.value &&
    expandScope(scope.value, links.value).size > scope.value.size,
);
const labels: Record<string, string> = {
  core: "中心",
  source: "影像",
  domain: "领域",
  disease: "疾病",
  risk: "风险因素",
  symptom: "症状",
  test: "检查",
};
let alive = true,
  searchEpoch = 0;
const loadController = new AbortController();
let searchController: AbortController | undefined;
let drag: {
  pointer: number;
  id?: string;
  x: number;
  y: number;
  cameraX: number;
  cameraY: number;
  moved: boolean;
} | null = null;
function select(id: string) {
  selectedId.value = id;
  announcement.value = `${map.value.get(id)?.label}，${links.value.get(id)?.size ?? 0} 个关联`;
}
function updateScope(ids: Set<string> | null) {
  scope.value = ids;
  previewId.value = "";
  layout.setScope(ids ?? new Set(map.value.keys()));
  announcement.value = `${visibleIds.value.size} 个节点，${edges.value.length} 条关系`;
}
function focus() {
  if (!selected.value) return;
  updateScope(
    new Set([selectedId.value, ...(links.value.get(selectedId.value) ?? [])]),
  );
}
function expand() {
  if (scope.value) updateScope(expandScope(scope.value, links.value));
}
function overview() {
  updateScope(null);
}
function reset() {
  finishDrag();
  layout.reset();
}
function point(event: PointerEvent | WheelEvent) {
  const local = svg.value!.createSVGPoint();
  local.x = event.clientX;
  local.y = event.clientY;
  return local.matrixTransform(svg.value!.getScreenCTM()!.inverse());
}
function start(event: PointerEvent, id?: string) {
  if (drag || !event.isPrimary || event.button !== 0) return;
  drag = {
    pointer: event.pointerId,
    id,
    x: event.clientX,
    y: event.clientY,
    cameraX: camera.value.x,
    cameraY: camera.value.y,
    moved: false,
  };
  layout.manual();
  svg.value?.setPointerCapture(event.pointerId);
  // Store the press location in CSS pixels so click/drag behaves identically at every zoom.
  if (!id) previewId.value = "";
}
function move(event: PointerEvent) {
  if (!drag || drag.pointer !== event.pointerId) return;
  if (
    !drag.moved &&
    Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 5
  )
    return;
  drag.moved = true;
  if (drag.id) layout.dragNode(drag.id, worldPoint(point(event), camera.value));
  else {
    const rect = svg.value!.getBoundingClientRect();
    camera.value = {
      ...camera.value,
      x:
        drag.cameraX +
        ((event.clientX - drag.x) * size.value.width) / rect.width,
      y:
        drag.cameraY +
        ((event.clientY - drag.y) * size.value.height) / rect.height,
    };
  }
}
function finishDrag(event?: PointerEvent, cancelled = false) {
  if (!drag || (event && drag.pointer !== event.pointerId)) return;
  const previous = drag;
  drag = null;
  if (previous.id) {
    if (previous.moved) layout.release(previous.id);
    else if (!cancelled) select(previous.id);
  }
  if (svg.value?.hasPointerCapture(previous.pointer))
    svg.value.releasePointerCapture(previous.pointer);
}
function wheel(event: WheelEvent) {
  finishDrag(undefined, true);
  layout.zoom(Math.exp(-event.deltaY * 0.0015), point(event));
}
function showLabel(id: string, kind: string) {
  return (
    scope.value ||
    kind === "disease" ||
    kind === "core" ||
    highlightedId.value === id ||
    (highlightedId.value && neighborhood.value.has(id))
  );
}
function clearSearch() {
  query.value = "";
  evidence.value = [];
}
watch(query, () => {
  searchEpoch++;
  searchController?.abort();
  busy.value = false;
  evidence.value = [];
});
watch(table, () => finishDrag(undefined, true));
watch(
  () => store.analysis?.id,
  () => loadGraph(),
);
async function loadGraph() {
  const analysisId = store.analysis?.id;
  loading.value = true;
  try {
    const result = await api<MedicalGraph>(
      "/graph" +
        (analysisId ? "?analysis_id=" + encodeURIComponent(analysisId) : ""),
      { signal: loadController.signal },
    );
    if (!alive || analysisId !== store.analysis?.id) return;
    data.value = result;
    if (!map.value.has(selectedId.value)) selectedId.value = "";
    const mobile = window.matchMedia("(max-width: 600px)").matches;
    if (mobile && !scope.value) {
      const initial =
        result.nodes.find((n) => n.active) ??
        result.nodes.find((n) => n.kind === "core");
      if (initial) {
        select(initial.id);
        scope.value = new Set([
          initial.id,
          ...(links.value.get(initial.id) ?? []),
        ]);
      }
    }
    layout.setGraph(result, scope.value ?? undefined);
  } catch (e) {
    if (alive && !loadController.signal.aborted) error.value = message(e);
  } finally {
    if (alive && analysisId === store.analysis?.id) loading.value = false;
  }
}
function visibilityChanged() {
  if (document.hidden) finishDrag(undefined, true);
}
onMounted(() => {
  document.addEventListener("visibilitychange", visibilityChanged);
  void loadGraph();
  void store.refresh().catch((e) => {
    if (alive) error.value = message(e);
  });
});
onBeforeUnmount(() => {
  alive = false;
  document.removeEventListener("visibilitychange", visibilityChanged);
  finishDrag(undefined, true);
  loadController.abort();
  searchController?.abort();
});
async function search() {
  const text = query.value.trim();
  if (!text) return;
  const epoch = ++searchEpoch;
  searchController?.abort();
  searchController = new AbortController();
  busy.value = true;
  error.value = "";
  try {
    const result = await api<{ results: Evidence[] }>("/knowledge/search", {
      method: "POST",
      body: JSON.stringify({ query: text, limit: 4 }),
      signal: searchController.signal,
    });
    if (!alive || epoch !== searchEpoch) return;
    evidence.value = result.results;
    if (matching.value.size === 1) select([...matching.value][0]);
  } catch (e) {
    if (alive && epoch === searchEpoch) error.value = message(e);
  } finally {
    if (alive && epoch === searchEpoch) busy.value = false;
  }
}
async function rebuild() {
  indexBusy.value = true;
  error.value = "";
  try {
    await api("/knowledge/rebuild", {
      method: "POST",
      signal: loadController.signal,
    });
    if (alive) await store.refresh();
  } catch (e) {
    if (alive) error.value = message(e);
  } finally {
    if (alive) indexBusy.value = false;
  }
}
</script>
<template>
  <div class="workspace-page knowledge-page">
    <header class="page-heading">
      <div>
        <div class="eyebrow">CONNECTED KNOWLEDGE</div>
        <h1>医学图谱</h1>
      </div>
      <button class="text-button" @click="table = !table">
        {{ table ? "图谱" : "关系表" }} <Icon name="chevron" :size="16" />
      </button>
    </header>
    <p v-if="error" class="error-line" role="alert">{{ error }}</p>
    <div class="knowledge-toolbar">
      <form class="search-field" @submit.prevent="search">
        <Icon name="search" :size="18" /><input
          v-model="query"
          aria-label="搜索医学图谱"
          placeholder="搜索"
        />
        <button
          v-if="query"
          class="icon-button"
          type="button"
          aria-label="清除搜索"
          @click="clearSearch"
        >
          <Icon name="close" :size="16" />
        </button>
        <button class="text-button" type="submit" :disabled="busy">检索</button>
      </form>
      <div class="graph-legend">
        <span>● 疾病</span><span>◇ 风险</span><span>□ 症状</span
        ><span>○ 检查</span>
      </div>
    </div>
    <div class="graph-layout">
      <section
        ref="host"
        class="graph-canvas"
        :class="{ 'reduced-motion': reduced, 'table-mode': table }"
        :aria-busy="loading"
      >
        <div v-if="loading" class="graph-loading" role="status">载入中</div>
        <template v-if="!table">
          <svg
            ref="svg"
            :viewBox="`0 0 ${size.width} ${size.height}`"
            role="group"
            aria-label="眼科疾病、风险因素、症状和检查关系"
            :data-moving="moving || framing"
            @pointerdown="start($event)"
            @pointermove="move"
            @pointerup="finishDrag($event)"
            @pointercancel="finishDrag($event, true)"
            @lostpointercapture="finishDrag($event, true)"
            @wheel.prevent="wheel"
            @keydown.esc.prevent="overview"
          >
            <title>医学关系网络</title>
            <g
              :transform="`translate(${camera.x} ${camera.y}) scale(${camera.k})`"
            >
              <g class="graph-edges" aria-hidden="true">
                <line
                  v-for="edge in edges"
                  :key="edge.source + '-' + edge.target"
                  :x1="positions.get(edge.source)?.x"
                  :y1="positions.get(edge.source)?.y"
                  :x2="positions.get(edge.target)?.x"
                  :y2="positions.get(edge.target)?.y"
                  vector-effect="non-scaling-stroke"
                  :class="{
                    highlight:
                      highlightedId &&
                      (edge.source === highlightedId ||
                        edge.target === highlightedId),
                    recessed:
                      highlightedId &&
                      edge.source !== highlightedId &&
                      edge.target !== highlightedId,
                  }"
                />
              </g>
              <g
                v-for="node in nodes"
                :key="node.id"
                class="graph-node"
                :data-node-id="node.id"
                :transform="`translate(${node.x} ${node.y})`"
                role="button"
                tabindex="0"
                :aria-label="
                  node.label + (node.active ? ' · 当前分析标签' : '')
                "
                :aria-pressed="selectedId === node.id"
                :class="{
                  disease: node.kind === 'disease',
                  active: node.active,
                  selected: selectedId === node.id,
                  preview: previewId === node.id,
                  dimmed: query.trim()
                    ? !matching.has(node.id)
                    : highlightedId && !neighborhood.has(node.id),
                }"
                @pointerdown.stop="start($event, node.id)"
                @pointerenter="previewId = node.id"
                @pointerleave="previewId = ''"
                @focus="previewId = node.id"
                @blur="previewId = ''"
                @keydown.enter.prevent="select(node.id)"
                @keydown.space.prevent="select(node.id)"
              >
                <title>{{ node.label }} · {{ labels[node.kind] }}</title>
                <g :transform="`scale(${1 / camera.k})`">
                  <circle r="22" class="node-hit" />
                  <circle r="20" class="node-focus-ring" />
                  <g class="node-glyph">
                    <circle v-if="node.active" r="17" class="active-ring" />
                    <rect
                      v-if="node.kind === 'risk'"
                      x="-6"
                      y="-6"
                      width="12"
                      height="12"
                      transform="rotate(45)"
                    />
                    <rect
                      v-else-if="node.kind === 'symptom'"
                      x="-6"
                      y="-6"
                      width="12"
                      height="12"
                      rx="2"
                    />
                    <circle
                      v-else
                      :r="
                        node.kind === 'disease'
                          ? 9
                          : node.kind === 'core'
                            ? 15
                            : 6
                      "
                    />
                    <text
                      v-if="showLabel(node.id, node.kind)"
                      y="31"
                      text-anchor="middle"
                    >
                      {{ node.label }}
                    </text>
                  </g>
                </g>
              </g>
            </g>
          </svg>
          <div class="graph-scope">
            <span>{{ nodes.length }} / {{ data.nodes.length }}</span
            ><span
              v-if="moving"
              class="layout-settling"
              aria-hidden="true"
            ></span>
          </div>
          <div class="graph-controls">
            <button
              class="icon-button"
              aria-label="缩小图谱"
              @click="layout.zoom(1 / 1.2)"
            >
              −
            </button>
            <span>{{ Math.round(camera.k * 100) }}%</span>
            <button
              class="icon-button"
              aria-label="放大图谱"
              @click="layout.zoom(1.2)"
            >
              +
            </button>
            <button class="icon-button" aria-label="重置视图" @click="reset">
              <Icon name="reset" :size="17" />
            </button>
          </div>
        </template>
        <table v-else class="relationship-table">
          <thead>
            <tr>
              <th>节点</th>
              <th>关联</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="edge in tableEdges"
              :key="edge.source + '-' + edge.target"
            >
              <td>
                <button @click="select(edge.source)">
                  {{ map.get(edge.source)?.label }}
                </button>
              </td>
              <td>
                <button @click="select(edge.target)">
                  {{ map.get(edge.target)?.label }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>
      <aside class="graph-detail">
        <template v-if="selected"
          ><span class="eyebrow">{{ labels[selected.kind] }}</span>
          <h2>{{ selected.label }}</h2></template
        >
        <template v-else
          ><span class="eyebrow">KNOWLEDGE</span>
          <h2>关联视野</h2></template
        >
        <div class="graph-actions">
          <button class="text-button" :disabled="!selected" @click="focus">
            聚焦
          </button>
          <button class="text-button" :disabled="!canExpand" @click="expand">
            展开
          </button>
          <button class="text-button" :disabled="!scope" @click="overview">
            全览
          </button>
        </div>
        <div v-if="selected" class="neighbor-list">
          <button
            v-for="node in neighbors"
            :key="node.id"
            @click="select(node.id)"
          >
            <span>{{ node.label }}</span
            ><Icon name="chevron" :size="15" />
          </button>
        </div>
        <details class="index-details">
          <summary>知识库</summary>
          <dl>
            <dt>文档</dt>
            <dd>{{ store.capabilities?.retrieval.documents ?? "—" }}</dd>
            <dt>检索</dt>
            <dd>
              {{
                store.capabilities?.retrieval.mode === "vector"
                  ? "向量"
                  : "关键词"
              }}
            </dd>
          </dl>
          <button class="text-button" :disabled="indexBusy" @click="rebuild">
            {{ indexBusy ? "更新中" : "更新索引"
            }}<Icon name="reset" :size="16" />
          </button>
        </details>
      </aside>
    </div>
    <p class="sr-only" role="status" aria-live="polite">{{ announcement }}</p>
    <EvidenceList :items="evidence" />
  </div>
</template>
