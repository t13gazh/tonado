<script lang="ts">
	/**
	 * The app's one "there is nothing here yet" block.
	 *
	 * Measured before this existed: 13 hand-built copies across the four
	 * library tabs, the figures page and the content picker. They disagreed on
	 * everything that is visible: four different vertical paddings (py-4,
	 * py-12, py-16, py-20) for the same kind of message, three different ways
	 * of styling the headline (on the wrapper, as `text-sm`, as
	 * `text-sm font-medium`), and only 3 of the 13 said what to do next -- the
	 * other 10 told a parent that something is missing and left them there.
	 * None of them announced itself to a screen reader, so a list that turned
	 * out empty was simply silent.
	 *
	 * It is deliberately the twin of OfflineState: both appear in the very same
	 * slot of the same lists, so they share the headline/body/action shape and
	 * the py-20 breathing room. Side by side they must read as the same app
	 * saying two different things, not as two authors.
	 *
	 * Deliberately NOT handled here:
	 *  - Error states. "Nothing here" and "something broke" need different
	 *    words and a retry; InlineError and OfflineState cover those.
	 *  - A "+" button of its own in the library tabs. Every one of those tabs
	 *    already carries its add button directly above the list -- a second one
	 *    inside the empty block would be the same route twice.
	 *
	 * There is no `class` prop, matching Button, Spinner and OfflineState.
	 * Spacing around the block belongs to the caller's wrapper.
	 */
	import type { Snippet } from 'svelte';
	import Button from '$lib/components/ui/Button.svelte';

	let {
		title,
		body = undefined,
		actionLabel = undefined,
		onAction = undefined,
		compact = false,
		icon = undefined,
	}: {
		/** One line, in the user's words, naming what is missing. */
		title: string;
		/** Optional second line saying what to do about it. */
		body?: string;
		/** Label of the optional action. Without `onAction` nothing is rendered. */
		actionLabel?: string;
		onAction?: () => void;
		/**
		 * Tighter padding for a block inside a scrolling panel (the content
		 * picker's sheet), where py-20 pushes the list out of view.
		 */
		compact?: boolean;
		/** Optional decorative mark above the headline. */
		icon?: Snippet;
	} = $props();
</script>

<div class="text-center {compact ? 'py-4' : 'py-20'} text-text-muted" role="status">
	{#if icon}
		<div class="opacity-30 mb-4" aria-hidden="true">{@render icon()}</div>
	{/if}
	<p class="text-sm font-medium text-text">{title}</p>
	{#if body}
		<p class="text-xs mt-1 max-w-xs mx-auto">{body}</p>
	{/if}
	{#if actionLabel && onAction}
		<div class="mt-4 inline-flex">
			<Button variant="secondary" onclick={onAction}>{actionLabel}</Button>
		</div>
	{/if}
</div>
