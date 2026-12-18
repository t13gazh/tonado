<script lang="ts">
	import '../app.css';
	import { t } from '$lib/i18n';
	import { connectWebSocket, disconnectWebSocket, isConnected } from '$lib/stores/player.svelte';
	import { setBrowserAudioElement } from '$lib/stores/browser-audio.svelte';
	import { startHealthPolling, stopHealthPolling, refreshHealth, isBackendOffline, isMpdConnected, isRfidAvailable, isGyroAvailable, isStorageCritical, isStorageLow, getHealth, getBattery } from '$lib/stores/health.svelte';
	import { startAuthPolling, stopAuthPolling } from '$lib/stores/auth.svelte';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import BatteryIndicator from '$lib/components/BatteryIndicator.svelte';
	import ToastContainer from '$lib/components/ToastContainer.svelte';
	import ConfirmContainer from '$lib/components/ConfirmContainer.svelte';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { setupApi } from '$lib/api';

	let audioEl = $state<HTMLAudioElement | null>(null);
	let setupChecked = $state(false);

	$effect(() => {
		if (audioEl) setBrowserAudioElement(audioEl);
	});

	let { children } = $props();

	onMount(() => {
		connectWebSocket();
		startHealthPolling();
		startAuthPolling();
		checkSetup();
		return () => {
			disconnectWebSocket();
			stopHealthPolling();
			stopAuthPolling();
		};
	});

	async function checkSetup() {
		try {
			const status = await setupApi.status();
			if (!status.is_complete && !page.url.pathname.startsWith('/setup')) {
				goto('/setup');
			}
		} catch {
			// Setup API not available — don't redirect, layout banner handles offline state
		}
		setupChecked = true;
	}

	const navItems = [
		{ href: '/', label: () => t('nav.player'), icon: 'player' },
		{ href: '/library', label: () => t('nav.library'), icon: 'library' },
		{ href: '/cards', label: () => t('nav.cards'), icon: 'cards' },
		{ href: '/settings', label: () => t('nav.settings'), icon: 'settings' },
	];

	const battery = $derived(getBattery());
	const isSetupRoute = $derived(page.url.pathname.startsWith('/setup'));
</script>

<svelte:head>
	<title>Tonado</title>
</svelte:head>

<div class="relative flex flex-col h-dvh bg-surface pt-[var(--spacing-safe-top,0px)]">
	<!-- Health warnings -->
	{#if !isSetupRoute}
		<!-- A screen reader hears nothing when a banner appears, so announce the
		     region politely. -->
		<div aria-live="polite" class="sticky top-0 z-20 flex flex-col gap-2 px-4 pt-2 bg-surface/95 backdrop-blur empty:hidden">
			{#if isBackendOffline()}
				<HealthBanner
					type="error"
					message={t('health.backend_offline')}
					actionLabel={t('general.retry')}
					onAction={refreshHealth}
				/>
			{:else}
				{#if !isMpdConnected()}
					<HealthBanner type="error" message={t('health.mpd_disconnected')} />
				{/if}
				{#if isStorageCritical()}
					<HealthBanner type="error" message={t('health.storage_critical')} />
				{:else if isStorageLow()}
					<HealthBanner type="warning" message={t('health.storage_low', { free_mb: String(getHealth()?.storage?.free_mb ?? '?') })} />
				{/if}
				{#if !isConnected()}
					<HealthBanner type="error" message={t('error.connection_lost')} />
				{/if}
			{/if}
		</div>
	{/if}

	<!-- Main content -->
	<main class="flex-1 overflow-y-auto">
		{@render children()}
	</main>

	<!-- Bottom navigation (hidden during setup) -->
	{#if !isSetupRoute}
		<nav class="flex items-center bg-surface-light border-t border-surface-lighter px-4 py-2 pb-[max(0.5rem,var(--spacing-safe-bottom))]">
			{#each navItems as item}
				{@const active = item.href === '/' ? page.url.pathname === '/' : page.url.pathname.startsWith(item.href)}
				<a
					href={item.href}
					class="touch-active flex-1 flex flex-col items-center gap-1 px-1 py-1 rounded-lg transition-colors {active ? 'text-primary' : 'text-text-muted hover:text-text'}"
				>
					{#if item.icon === 'player'}
						<svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
							<circle cx="12" cy="12" r="10"/>
							<polygon points="10,8 16,12 10,16" fill="currentColor" stroke="none"/>
						</svg>
					{:else if item.icon === 'library'}
						<svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
							<rect x="3" y="3" width="7" height="7" rx="1"/>
							<rect x="14" y="3" width="7" height="7" rx="1"/>
							<rect x="3" y="14" width="7" height="7" rx="1"/>
							<rect x="14" y="14" width="7" height="7" rx="1"/>
						</svg>
					{:else if item.icon === 'cards'}
						<svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
							<rect x="2" y="4" width="14" height="16" rx="2"/>
							<path d="M18 8h2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2"/>
						</svg>
					{:else if item.icon === 'settings'}
						<svg class="w-6 h-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
							<circle cx="12" cy="12" r="3"/>
							<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
						</svg>
					{/if}
					<span class="text-xs font-medium">{item.label()}</span>
				</a>
			{/each}

			<!-- Battery (if present) and connection indicator -->
			<div class="absolute top-[calc(var(--spacing-safe-top,0px)+0.25rem)] right-3 z-30 flex items-center gap-2">
				{#if battery}
					<BatteryIndicator {...battery} />
				{/if}
				<div class="w-2 h-2 rounded-full {isConnected() ? 'bg-green-500' : 'bg-red-500'}"></div>
			</div>
		</nav>
	{/if}

	<!-- Global toast notifications -->
	<ToastContainer />

	<!-- The one "are you sure?", asked from anywhere -->
	<ConfirmContainer />

	<!-- Persistent audio element for browser streaming -->
	<audio bind:this={audioEl} class="hidden"></audio>
</div>
