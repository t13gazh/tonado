<script lang="ts">
	/**
	 * A section on a page: tinted surface, rounded corners, one padding.
	 *
	 * The same three classes stood 24 times in the app, with ten more
	 * variations beside them (p-3 instead of p-4, rounded-lg, a lighter
	 * surface). Nothing about those differences was a decision -- they are the
	 * trace of each page being written on its own day.
	 *
	 * The optional title keeps the heading consistent too: twelve places used
	 * the same heading classes and eleven did not.
	 */
	import type { Snippet } from 'svelte';

	let {
		title = '',
		/** Rendered under the title, for the sentence that explains the section. */
		description = '',
		children,
	}: {
		title?: string;
		description?: string;
		children: Snippet;
	} = $props();
</script>

<section class="bg-surface-light rounded-xl p-4">
	{#if title}
		<h2 class="text-sm font-semibold text-text mb-3">{title}</h2>
	{/if}
	{#if description}
		<p class="text-xs text-text-muted -mt-2 mb-3">{description}</p>
	{/if}
	{@render children()}
</section>
