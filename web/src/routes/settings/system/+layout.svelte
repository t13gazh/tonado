<script lang="ts">
	import { goto } from '$app/navigation';
	import { t } from '$lib/i18n';
	import { isAuthLoaded, hasSettingsAccess } from '$lib/stores/auth.svelte';

	let { children } = $props();

	// Not logged in on arrival: back to the settings page, where the login is.
	// Logged out while here (idle timeout): say so first, then go.
	let hadAccess = false;
	let expired = $state(false);
	let okButton = $state<HTMLButtonElement | null>(null);

	$effect(() => {
		if (!isAuthLoaded()) return;
		if (hasSettingsAccess()) {
			hadAccess = true;
		} else if (hadAccess) {
			expired = true;
			requestAnimationFrame(() => okButton?.focus());
		} else {
			goto('/settings', { replaceState: true });
		}
	});

	function confirmExpired() {
		goto('/settings', { replaceState: true });
	}
</script>

{#if hasSettingsAccess() && !expired}
	{@render children()}
{/if}

{#if expired}
	<div
		class="fixed inset-0 bg-black/60 flex items-center justify-center z-50 px-4"
		role="alertdialog"
		aria-modal="true"
		aria-labelledby="session-expired-title"
		tabindex="-1"
		onkeydown={(e) => e.key === 'Escape' && confirmExpired()}
	>
		<div class="bg-surface-light w-full sm:w-[24rem] rounded-2xl p-5 flex flex-col gap-4 animate-slide-up">
			<div>
				<h2 id="session-expired-title" class="text-lg font-bold mb-1">{t('auth.session_expired_title')}</h2>
				<p class="text-sm text-text-muted">{t('auth.session_expired_text')}</p>
			</div>
			<!-- Not the shared Button: this one needs a reference to its own DOM
			     node to take the focus when the dialog opens, and a component
			     cannot hand one out. Left as it is on purpose; it is the single
			     hand-written button on this page. -->
			<button
				bind:this={okButton}
				onclick={confirmExpired}
				class="w-full px-4 py-3 bg-primary text-white rounded-lg text-sm font-semibold"
			>
				{t('auth.session_expired_ok')}
			</button>
		</div>
	</div>
{/if}
