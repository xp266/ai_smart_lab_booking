<template>
  <div
    ref="pageRef"
    class="auth-page"
    @pointermove="handlePointerMove"
    @pointerleave="handlePointerLeave"
  >
    <div class="auth-bg" aria-hidden="true">
      <span class="auth-grid"></span>
      <span class="auth-orb auth-orb-one"></span>
      <span class="auth-orb auth-orb-two"></span>
      <span class="auth-orb auth-orb-three"></span>
      <span class="auth-glow"></span>
    </div>

    <div class="auth-stage">
      <router-view v-slot="{ Component, route }">
        <transition name="auth-switch" mode="out-in">
          <component :is="Component" :key="route.path" />
        </transition>
      </router-view>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'

import '@/assets/auth.css'

const pageRef = ref<HTMLElement>()

/** 归一化到 [-1, 1] 的指针位置，CSS 通过 --mx / --my 让背景光斑平滑跟随 */
let targetX = 0
let targetY = 0
let currentX = 0
let currentY = 0
let rafId = 0

const prefersReducedMotion = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

const applyPointerVars = (): void => {
  const page = pageRef.value
  if (!page) return
  page.style.setProperty('--mx', currentX.toFixed(4))
  page.style.setProperty('--my', currentY.toFixed(4))
}

const tick = (): void => {
  currentX += (targetX - currentX) * 0.09
  currentY += (targetY - currentY) * 0.09
  applyPointerVars()

  if (Math.abs(targetX - currentX) > 0.001 || Math.abs(targetY - currentY) > 0.001) {
    rafId = window.requestAnimationFrame(tick)
  } else {
    // 收敛到目标值后停掉循环，避免空转
    currentX = targetX
    currentY = targetY
    applyPointerVars()
    rafId = 0
  }
}

const startTick = (): void => {
  if (!rafId) {
    rafId = window.requestAnimationFrame(tick)
  }
}

const handlePointerMove = (event: PointerEvent): void => {
  if (prefersReducedMotion()) return
  const page = pageRef.value
  if (!page) return

  const rect = page.getBoundingClientRect()
  if (!rect.width || !rect.height) return

  targetX = Math.max(-1, Math.min(1, ((event.clientX - rect.left) / rect.width) * 2 - 1))
  targetY = Math.max(-1, Math.min(1, ((event.clientY - rect.top) / rect.height) * 2 - 1))
  startTick()
}

/** 指针离开后光斑缓慢回到页面中心 */
const handlePointerLeave = (): void => {
  targetX = 0
  targetY = 0
  startTick()
}

onBeforeUnmount(() => {
  if (rafId) {
    window.cancelAnimationFrame(rafId)
    rafId = 0
  }
})
</script>

<style scoped>
.auth-page {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  box-sizing: border-box;
  overflow: hidden;
  background:
    radial-gradient(1100px 700px at 12% 8%, #e8f2ff 0%, transparent 60%),
    radial-gradient(900px 640px at 88% 92%, #edf0ff 0%, transparent 60%), #f4f7fc;
}

.auth-bg {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.auth-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(64, 158, 255, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(64, 158, 255, 0.05) 1px, transparent 1px);
  background-size: 48px 48px;
  -webkit-mask-image: radial-gradient(ellipse 72% 62% at 50% 46%, #000 18%, transparent 78%);
  mask-image: radial-gradient(ellipse 72% 62% at 50% 46%, #000 18%, transparent 78%);
}

.auth-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  opacity: 0.5;
  translate: calc(var(--mx, 0) * 28px) calc(var(--my, 0) * 22px);
  animation: auth-orb-float 18s ease-in-out infinite alternate;
  will-change: transform, translate;
}

.auth-orb-one {
  top: -140px;
  left: -100px;
  width: 420px;
  height: 420px;
  background: radial-gradient(circle at 35% 35%, #8ec5ff, #a9d5ff 45%, rgba(169, 213, 255, 0));
}

.auth-orb-two {
  right: -120px;
  bottom: -180px;
  width: 480px;
  height: 480px;
  background: radial-gradient(circle at 40% 40%, #b7c9ff, #c8d8ff 45%, rgba(200, 216, 255, 0));
  animation-duration: 22s;
  animation-delay: -6s;
}

.auth-orb-three {
  top: 45%;
  left: 58%;
  width: 300px;
  height: 300px;
  background: radial-gradient(circle at 50% 50%, #9ee7e3, rgba(158, 231, 227, 0));
  opacity: 0.35;
  animation-duration: 26s;
  animation-delay: -12s;
}

.auth-glow {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 560px;
  height: 560px;
  margin: -280px 0 0 -280px;
  border-radius: 50%;
  background: radial-gradient(
    circle,
    rgba(64, 158, 255, 0.18) 0%,
    rgba(64, 158, 255, 0.06) 42%,
    rgba(64, 158, 255, 0) 70%
  );
  transform: translate3d(calc(var(--mx, 0) * 50vw), calc(var(--my, 0) * 50vh), 0);
  will-change: transform;
}

@keyframes auth-orb-float {
  0% {
    transform: translate3d(0, 0, 0) scale(1);
  }
  100% {
    transform: translate3d(24px, -18px, 0) scale(1.08);
  }
}

.auth-stage {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: center;
  width: 100%;
}

@media (prefers-reduced-motion: reduce) {
  .auth-orb {
    animation: none;
  }

  .auth-orb,
  .auth-glow {
    translate: none;
    transform: none;
  }
}
</style>
