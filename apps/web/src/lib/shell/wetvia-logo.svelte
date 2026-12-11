<script lang="ts">
  let { size = 32 }: { size?: number } = $props();
</script>

<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 64 64"
  width={size}
  height={size}
  fill="none"
  aria-hidden="true"
  class="shrink-0"
>
  <rect
    x="2"
    y="2"
    width="60"
    height="60"
    rx="14"
    stroke="currentColor"
    stroke-width="2.4"
  />
  <path
    d="M40 13c-7.2.2-12 3.8-10.4 8.2 1.4 3.8 6.6 5 11.4 6.6 4.2 1.4 7 3.4 6.2 6.6"
    stroke="currentColor"
    stroke-width="3.2"
    stroke-linecap="round"
  />
  <path
    d="M26 27.5c1.2 6.4 6.4 8.6 12.2 10.2 5.2 1.4 9.2 3.6 8.2 7.4-1.2 4.4-6.8 6.6-12.4 5.6"
    stroke="currentColor"
    stroke-width="3.2"
    stroke-linecap="round"
  />
  <path
    d="M36.5 49.5H52"
    stroke="currentColor"
    stroke-width="3.2"
    stroke-linecap="round"
  />
  <path
    d="M46.5 43.8 54.2 49.5 46.5 55.2"
    stroke="currentColor"
    stroke-width="3.2"
    stroke-linecap="round"
    stroke-linejoin="round"
  />
</svg>
