<script lang="ts">
	import { goto } from '$app/navigation';
	import { t } from '$lib/i18n';
	import { ApiError, setupApi } from '$lib/api';
	import Icon from '$lib/components/Icon.svelte';
	import InlineError from '$lib/components/InlineError.svelte';

	// Final step of the short "change hardware" wizard. WLAN, PIN and recovery
	// network already exist, so finishing is a single call; the box restarts on
	// its own when an audio overlay change is pending.
	// Bound by the page: the footer's cancel row disappears once finishing starts.
	// `error` is the page's (a failed cancel lands there); `finishError` is this step's own.
	let {
		finishing = $bindable(false),
		done = $bindable(false),
		error = '',
	}: { finishing?: boolean; done?: boolean; error?: string } = $props();
	let finishError = $state('');

	async function finish() {
		if (finishing || done) return;
		finishing = true;
		finishError = '';
		try {
			await setupApi.complete('online');
			done = true;
		} catch (e) {
			finishError = e instanceof ApiError ? e.userMessage : t('setup.complete_finish_failed');
		} finally {
			finishing = false;
		}
	}
</script>

<div class="flex flex-col items-center text-center gap-4">
	<div class="w-20 h-20 rounded-full bg-primary/15 flex items-center justify-center">
		<Icon name="check" size={36} class="text-primary" strokeWidth={2.5} />
	</div>
	<h2 class="text-xl font-bold text-text">{t('setup.hardware_done_title')}</h2>
	<p class="text-sm text-text-muted max-w-xs">{t('setup.hardware_done_body')}</p>

	{#if done}
		<div class="flex items-center gap-2 text-green-400">
			<Icon name="check" size={18} strokeWidth={3} />
			<span class="text-sm font-medium">{t('setup.hardware_done_success')}</span>
		</div>
		<button
			type="button"
			onclick={() => goto('/')}
			class="w-full max-w-sm py-3 bg-primary hover:bg-primary-light text-white rounded-lg font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
		>
			{t('setup.hardware_done_home')}
		</button>
	{:else}
		<button
			type="button"
			onclick={finish}
			disabled={finishing}
			class="w-full max-w-sm py-3 bg-primary hover:bg-primary-light disabled:opacity-50 text-white rounded-lg font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
		>
			{finishing ? t('setup.complete_offline_finishing') : t('setup.hardware_done_finish')}
		</button>
	{/if}

	{#if error}
		<InlineError message={error} />
	{/if}
	{#if finishError}
		<InlineError message={finishError} />
	{/if}
</div>
