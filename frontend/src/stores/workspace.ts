import { defineStore } from "pinia";
import { ref } from "vue";
import { api, setApiKey } from "../lib/api";
import type { Analysis, Capabilities, Case } from "../types";
export const useWorkspace = defineStore("workspace", () => {
  const activeCase = ref<Case | null>(null),
    analysis = ref<Analysis | null>(null),
    capabilities = ref<Capabilities | null>(null);
  async function refresh() {
    try {
      capabilities.value = await api<Capabilities>("/capabilities");
    } catch (error) {
      capabilities.value = null;
      throw error;
    }
  }
  async function connect(candidate: string) {
    // A failed candidate must not poison the working in-memory credential.
    const next = await api<Capabilities>("/capabilities", {
      headers: { "X-API-Key": candidate },
    });
    setApiKey(candidate);
    capabilities.value = next;
  }
  function selectCase(item: Case) {
    activeCase.value = item;
    analysis.value = item.analyses?.[0] ?? null;
  }
  async function openAnalysis(id: string) {
    const a = await api<Analysis>("/analyses/" + id);
    const c = await api<Case>("/cases/" + a.case_id);
    activeCase.value = c;
    analysis.value = a;
  }
  return {
    activeCase,
    analysis,
    capabilities,
    refresh,
    connect,
    selectCase,
    openAnalysis,
  };
});
