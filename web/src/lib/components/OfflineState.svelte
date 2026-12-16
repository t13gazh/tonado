<script lang="ts">
	/**
	 * Shown in place of a list when the box cannot be reached.
	 *
	 * Without it the list simply stays empty and the empty state claims there is
	 * nothing there — telling a parent their music is gone while the box is only
	 * rebooting. Retrying asks the box right away instead of waiting for the next
	 * scheduled check.
	 */
	import { t } from '$lib/i18n';
	import { refreshHealth } from '$lib/stores/health.svelte';

	let { onRetry }: { onRetry?: () => void } = $props();

	function retry() {
		refreshHealth();
		onRetry?.();
	}
</script>

<div class="text-center py-20 text-text-muted" role="status">
	<p class="text-sm font-medium text-text">{t('health.offline_title')}</p>
	<p class="text-xs mt-1 max-w-xs mx-auto">{t('health.offline_body')}</p>
	<button
		type="button"
		onclick={retry}
		class="mt-4 min-h-11 px-4 inline-flex items-center justify-center rounded-lg bg-surface-light hover:bg-surface-lighter text-text text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
	>
		{t('general.retry')}
	</button>
</div>
