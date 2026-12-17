<!--
  Global toast container. Renders all active toasts as floating notifications.
  Add to root layout once. Does not affect page layout.

  Usage: <ToastContainer />
-->
<script lang="ts">
	import { t } from '$lib/i18n';
	import { getToasts, removeToast, pauseToast, resumeToast, type ToastType } from '$lib/stores/toast.svelte';

	const colorMap: Record<ToastType, string> = {
		success: 'bg-green-500/90 text-white',
		error: 'bg-red-500/90 text-white',
		info: 'bg-blue-500/90 text-white',
	};
</script>

<!-- The live region sits on the container only. `role="status"` on each toast
     as well made it a nested live region, which can announce the same text
     twice. Dismissing is a <button> so it works without a pointer. -->
<div class="fixed top-4 left-1/2 -translate-x-1/2 z-50 flex flex-col items-center gap-2 pointer-events-none" aria-live="polite">
	{#each getToasts() as toast (toast.id)}
		<button
			type="button"
			title={t('general.dismiss')}
			class="px-4 py-2 text-sm rounded-xl shadow-lg transition-opacity duration-200 animate-toast-in pointer-events-auto text-left focus-visible:outline-2 focus-visible:outline-white focus-visible:outline-offset-2 {colorMap[toast.type]}"
			onclick={() => removeToast(toast.id)}
			onpointerenter={() => pauseToast(toast.id)}
			onpointerleave={() => resumeToast(toast.id)}
			onfocus={() => pauseToast(toast.id)}
			onblur={() => resumeToast(toast.id)}
		>
			{toast.message}
			<!-- The accessible name must stay the message itself: an aria-label
			     here replaced it, so a screen reader announced "dismiss" where
			     the parent needed to hear "saved". The hint is additional. -->
			<span class="sr-only"> — {t('general.dismiss')}</span>
		</button>
	{/each}
</div>

<style>
	@keyframes toast-in {
		from {
			opacity: 0;
			transform: translateY(-8px);
		}
		to {
			opacity: 1;
			transform: translateY(0);
		}
	}
	.animate-toast-in {
		animation: toast-in 0.2s ease-out;
	}
	@media (prefers-reduced-motion: reduce) {
		.animate-toast-in {
			animation: none;
		}
	}
</style>
