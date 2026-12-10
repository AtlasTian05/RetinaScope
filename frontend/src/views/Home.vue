<script setup lang="ts">
import Icon from "../components/Icon.vue";
</script>
<template>
  <section class="hero">
    <div class="hero-copy">
      <div class="eyebrow">RETINASCOPE</div>
      <h1>洞见细微。<br />看见更多。</h1>
      <p>眼底影像，清晰呈现。</p>
      <RouterLink class="button white" to="/screening"
        >开始筛查 <Icon
      /></RouterLink>
    </div>
    <div class="optic" aria-hidden="true">
      <div class="optic-ring ring-one"></div>
      <div class="optic-ring ring-two"></div>
      <div class="optic-ring ring-three"></div>
      <div class="optic-body">
        <div class="optic-iris"><div class="optic-pupil"></div></div>
        <div class="optic-glint"></div>
      </div>
      <div class="optic-axis"></div>
    </div>
    <div class="hero-bottom">
      <span>影像 · 证据 · 复核</span><span class="scroll-mark">↓</span
      ><span>BINOCULAR RETINAL REVIEW</span>
    </div>
  </section>
  <section class="feature-section">
    <div class="section-heading">
      <span class="eyebrow">IN FOCUS</span>
      <h2>从影像，到依据。</h2>
    </div>
    <div class="feature-grid">
      <RouterLink to="/screening" class="feature feature-image"
        ><div class="mini-lens" aria-hidden="true"></div>
        <div class="feature-caption">
          <div>
            <span>01 / SCREENING</span>
            <h3>双眼协同，细节尽现。</h3>
          </div>
          <Icon /></div
      ></RouterLink>
      <div class="feature-stack">
        <RouterLink to="/graph" class="feature feature-light"
          ><div>
            <span>02 / KNOWLEDGE</span>
            <h3>关联，清晰可循。</h3>
          </div>
          <Icon /></RouterLink
        ><RouterLink to="/consult" class="feature feature-dark"
          ><div>
            <span>03 / CONSULTATION</span>
            <h3>每个回答，有据可查。</h3>
          </div>
          <Icon
        /></RouterLink>
      </div>
    </div>
  </section>
</template>
