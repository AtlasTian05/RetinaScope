import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import Home from "./views/Home.vue";
import Screening from "./views/Screening.vue";
import Knowledge from "./views/Knowledge.vue";
import Review from "./views/Review.vue";
import Consult from "./views/Consult.vue";
import "./style.css";
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", component: Home },
    { path: "/screening", component: Screening },
    { path: "/graph", component: Knowledge },
    { path: "/review", component: Review },
    { path: "/consult", component: Consult },
  ],
  scrollBehavior: () => ({ top: 0 }),
});
createApp(App).use(createPinia()).use(router).mount("#app");
