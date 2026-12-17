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
	import Button from '$lib/components/ui/Button.svelte';

	let { onRetry }: { onRetry?: () => void } = $props();

	function retry() {
		refreshHealth();
		onRetry?.();
	}
</script>

<div class="text-center py-20 text-text-muted" role="status">
	<p class="text-sm font-medium text-text">{t('health.offline_title')}</p>
	<p class="text-xs mt-1 max-w-xs mx-auto">{t('health.offline_body')}</p>
	<div class="mt-4 inline-flex">
		<Button variant="secondary" onclick={retry}>{t('general.retry')}</Button>
	</div>
</div>
