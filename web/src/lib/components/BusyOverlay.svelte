<script lang="ts">
	/**
	 * Full-screen state for an action that takes the box away: restart, shut
	 * down, switch WiFi.
	 *
	 * Without it the page stayed usable while the box was gone -- buttons that
	 * do nothing, a list that cannot load, and no word about what is happening.
	 * The update screen solved this for updates; this is the same courtesy for
	 * the other three.
	 *
	 * Deliberately no progress bar. An update has no measurable share, so it
	 * invents a believable one. A restart does have a real signal -- the box
	 * answers again -- so pretending to measure would be a worse lie than
	 * simply saying "waiting".
	 *
	 * The shell (inert siblings, focus, alertdialog) is the same as in
	 * UpdateOverlay. They are kept apart on purpose for now: that screen ships
	 * and was checked on a real box, and it has no automated net. Merge the two
	 * shells the next time UpdateOverlay is opened anyway.
	 */
	import { onMount } from 'svelte';
	import Spinner from '$lib/components/Spinner.svelte';
	import Button from '$lib/components/ui/Button.svelte';

	type Tone = 'busy' | 'done' | 'error';

	let {
		title,
		hint = '',
		tone = 'busy',
		actionLabel = '',
		onAction = undefined,
	}: {
		title: string;
		hint?: string;
		tone?: Tone;
		actionLabel?: string;
		onAction?: () => void;
	} = $props();

	let dialog: HTMLDivElement | undefined = $state();

	onMount(() => {
		// Everything except the overlay and its ancestors becomes inert. Marking
		// an ancestor would disable the overlay itself, so walk up and mark each
		// level's other children. The node stays where Svelte put it so Svelte
		// can still remove it.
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
		// Where the focus goes back to when this screen disappears. Restart and
		// shut down reload the page afterwards, so nobody noticed; restoring a
		// backup leaves the page standing, and without this the focus lands at
		// the top of it.
		const previous = document.activeElement as HTMLElement | null;
		return () => {
			blocked.forEach((el) => el.removeAttribute('inert'));
			if (previous && document.contains(previous)) previous.focus();
		};
	});

	// Move focus on every change of state so a screen reader hears the new one
	// instead of staying silent.
	$effect(() => {
		void tone;
		void title;
		dialog?.focus();
	});
</script>

<div
	bind:this={dialog}
	class="fixed inset-0 z-[60] bg-surface flex flex-col items-center justify-center gap-5 px-6 pt-[var(--spacing-safe-top,0px)] pb-[var(--spacing-safe-bottom,0px)] text-center outline-none"
	role="alertdialog"
	aria-modal="true"
	aria-labelledby="busy-overlay-title"
	tabindex="-1"
>
	{#if tone === 'busy'}
		<Spinner size="lg" />
	{:else if tone === 'done'}
		<svg class="w-14 h-14 text-green-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
			<path d="M20 6L9 17l-5-5" stroke-linecap="round" stroke-linejoin="round" />
		</svg>
	{/if}

	<div role="status" aria-live="polite" aria-atomic="true" class="flex flex-col items-center gap-2">
		<h2
			id="busy-overlay-title"
			class="text-lg font-bold {tone === 'error' ? 'text-red-400' : 'text-text'}"
		>
			{title}
		</h2>
		{#if hint}
			<p class="text-sm text-text-muted max-w-xs">{hint}</p>
		{/if}
	</div>

	{#if actionLabel && onAction}
		<div class="w-full max-w-xs">
			<Button full onclick={onAction}>{actionLabel}</Button>
		</div>
	{/if}
</div>
