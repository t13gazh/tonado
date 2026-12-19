<script lang="ts">
	import { onMount, untrack } from 'svelte';
	import { t } from '$lib/i18n';
	import Spinner from '$lib/components/Spinner.svelte';
	import Button from '$lib/components/ui/Button.svelte';

	type OverlayPhase = 'applying' | 'restarting' | 'verifying' | 'success' | 'error';

	let {
		phase,
		error = '',
		fromVersion = '',
		toVersion = '',
		onreload,
		onretry,
	}: {
		phase: OverlayPhase;
		error?: string;
		fromVersion?: string;
		toVersion?: string;
		onreload: () => void;
		onretry: () => void;
	} = $props();

	// The bar is a feeling, not a measurement: the install has no measurable
	// share. It only ever moves forward, slows down before a ceiling per phase
	// and reaches 100 % only once the box is back with the new version. The
	// switch to "restarting" is a real signal and lifts the floor.
	const CEILING: Record<OverlayPhase, number> = {
		applying: 70,
		restarting: 92,
		verifying: 97,
		success: 100,
		error: 0,
	};
	const FLOOR: Record<OverlayPhase, number> = {
		applying: 0,
		restarting: 75,
		verifying: 93,
		success: 100,
		error: 0,
	};
	let progress = $state(3);

	$effect(() => {
		if (phase === 'error') return;
		const ceiling = CEILING[phase];
		untrack(() => (progress = Math.max(progress, FLOOR[phase])));
		const timer = setInterval(() => {
			progress += (ceiling - progress) * 0.02;
		}, 500);
		return () => clearInterval(timer);
	});

	let dialog: HTMLDivElement | undefined = $state();
	onMount(() => {
		// Make everything except the overlay and its ancestors inert (page,
		// nav, banners). Inert on an ancestor would disable the overlay too,
		// so walk up and mark each level's other children instead. The node
		// stays where Svelte put it, so Svelte can remove it again.
		if (!dialog) return;
		const blocked: Element[] = [];
		let node: Element = dialog;
		while (node.parentElement) {
			for (const sibling of Array.from(node.parentElement.children)) {
				if (sibling !== node && !sibling.hasAttribute('inert')) {
					sibling.setAttribute('inert', '');
					blocked.push(sibling);
				}
			}
			node = node.parentElement;
		}
		return () => blocked.forEach((el) => el.removeAttribute('inert'));
	});

	// Move focus to the dialog whenever the phase changes so a screen reader
	// announces the new state (success, error) instead of staying silent.
	$effect(() => {
		void phase;
		dialog?.focus();
	});
</script>

<div
	bind:this={dialog}
	class="fixed inset-0 z-[60] bg-surface flex flex-col items-center justify-center gap-5 px-6 pt-[var(--spacing-safe-top,0px)] pb-[var(--spacing-safe-bottom,0px)] text-center outline-none"
	role="alertdialog"
	aria-modal="true"
	aria-labelledby="update-overlay-title"
	tabindex="-1"
>
	{#if phase === 'success'}
		<svg class="w-14 h-14 text-green-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
			<path d="M20 6L9 17l-5-5" stroke-linecap="round" stroke-linejoin="round" />
		</svg>
		<h2 id="update-overlay-title" class="text-lg font-bold text-green-500">
			{t('system.update_success_short', { version: toVersion })}
		</h2>
	{:else if phase === 'error'}
		<h2 id="update-overlay-title" class="text-lg font-bold">{t('system.update_screen_error_title')}</h2>
		<p class="text-sm text-red-400 max-w-xs" role="alert">{error}</p>
		<div class="w-full max-w-xs flex flex-col gap-3">
			<!-- The shared button, like everywhere else: 44 px, one hover state,
			     one focus ring. "Reload" is the way out of this screen, so it
			     leads; "retry" is the second choice. The amber it used to have
			     was a colour no other button in the app carries. -->
			<Button full onclick={onreload}>{t('system.update_reload_page')}</Button>
			<Button full variant="secondary" onclick={onretry}>{t('system.update_retry')}</Button>
		</div>
	{:else}
		<Spinner size="lg" />
		<h2 id="update-overlay-title" class="text-lg font-bold">{t('system.update_screen_title')}</h2>
		<div class="w-full max-w-xs flex flex-col gap-2" role="status" aria-live="polite" aria-atomic="true">
			<div class="h-2 w-full rounded-full bg-surface-lighter overflow-hidden" aria-hidden="true">
				<div class="h-full bg-accent rounded-full progress-fill" style="width: {progress}%"></div>
			</div>
			<p class="text-sm text-text">
				{#if phase === 'applying'}
					{t('system.update_phase_applying')}
				{:else if phase === 'restarting'}
					{t('system.update_phase_restarting')}
				{:else}
					{t('system.update_phase_verifying')}
				{/if}
			</p>
			{#if phase === 'restarting'}
				<p class="text-xs text-text-muted">{t('system.update_restart_hint')}</p>
			{/if}
		</div>
		{#if fromVersion && toVersion}
			<p class="text-xs text-text-muted">{fromVersion} → {toVersion}</p>
		{/if}
		<p class="text-xs text-text-muted max-w-xs">{t('system.update_screen_hint')}</p>
	{/if}
</div>

<style>
	.progress-fill {
		transition: width 0.5s linear;
	}
	@media (prefers-reduced-motion: reduce) {
		.progress-fill {
			transition: none;
		}
	}
</style>
