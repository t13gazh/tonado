<!--
  Segmented battery icon (4 segments) with a bolt while on external power.
-->
<script lang="ts">
	import { t } from '$lib/i18n';

	let { percent, plugged }: { percent: number; plugged: boolean } = $props();

	const segments = $derived(Math.min(4, Math.ceil(percent / 25)));
	const low = $derived(!plugged && percent <= 15);
	const label = $derived(
		t(plugged ? 'battery.label_plugged' : 'battery.label', { percent: String(percent) })
	);
</script>

<span
	class="inline-flex items-center gap-0.5 {low ? 'text-red-400' : 'text-text-muted'}"
	role="img"
	aria-label={label}
	title={label}
>
	<svg width="24" height="12" viewBox="0 0 24 12" fill="currentColor" aria-hidden="true">
		<rect x="0.5" y="0.5" width="20" height="11" rx="2.5" fill="none" stroke="currentColor" />
		<rect x="22" y="3.5" width="2" height="5" rx="1" />
		{#each { length: segments } as _, i}
			<rect x={2.5 + i * 4.25} y="2.5" width="3.25" height="7" rx="0.5" />
		{/each}
	</svg>
	{#if plugged}
		<svg width="8" height="12" viewBox="0 0 8 12" fill="currentColor" aria-hidden="true">
			<path d="M5 0 0 7h3l-1 5 6-8H4.500z" />
		</svg>
	{/if}
</span>
