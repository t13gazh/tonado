<script lang="ts">
	/**
	 * The app's one modal sheet: bottom sheet on a phone, centred card from
	 * `sm:` up. The caller supplies the card; this supplies the shell.
	 *
	 * Measured before this existed (grep over src/, 342 files): 4 hand-built
	 * `role="dialog"` overlays in 3 files and not a single `showModal()` call.
	 * Each one re-implemented Escape, backdrop click and focus by hand, and
	 * each got a different subset of it wrong:
	 *  - 0 of the 4 made the page behind inert (`inert` appears only in
	 *    BusyOverlay and UpdateOverlay, which walk the DOM themselves). So
	 *    everything behind the sheet stayed tabbable and clickable.
	 *  - LoginSheet never gave focus back: `document.activeElement` does not
	 *    appear in the file at all, so after closing it, focus sat on <body>
	 *    and Tab restarted at the top of the page.
	 *  - Both sheets hung `onkeydown` on a div with `role="dialog"` and no
	 *    tabindex -- 2 of the 13 svelte-check warnings on `main` said exactly
	 *    that. The div cannot take focus, so Escape only arrived while focus
	 *    happened to sit on a child; one tap on the dim area moved focus to
	 *    <body> and Escape went dead.
	 *
	 * A native `<dialog showModal()>` gets all of that from the browser,
	 * including for content rendered into the page later, which a one-time DOM
	 * walk over siblings cannot see.
	 *
	 * Two traps worth keeping in writing:
	 *  - The padding stays off the `<dialog>`. The element itself is the
	 *    backdrop here (full viewport, dimmed), so any padding on it turns the
	 *    visible card's inner margin into "outside", and a tap a few pixels
	 *    inside the edge closes the sheet. The UA default is `padding: 1em`,
	 *    hence the explicit `p-0`.
	 *  - `close()` runs before the component goes away. A modal `<dialog>`
	 *    removed from the DOM while still open can leave the page behind inert
	 *    for good.
	 *
	 * The heading belongs to the caller: the two sheets put it in different
	 * places (LoginSheet at the top of the card, HelpSheet below a header row
	 * with the close button). The caller gives its `<h2>` an id and passes it
	 * as `labelledby`.
	 */
	import type { Snippet } from 'svelte';

	let {
		open = false,
		labelledby,
		onClose,
		children,
	}: {
		open?: boolean;
		/** id of the caller's heading element. */
		labelledby: string;
		onClose: () => void;
		children: Snippet;
	} = $props();

	let el: HTMLDialogElement | undefined = $state();
	// Set while we close the dialog ourselves, so the resulting `close` event
	// does not report back a close the caller already asked for.
	let closingSelf = false;

	$effect(() => {
		const node = el;
		if (!node) return;
		if (open && !node.open) {
			node.showModal();
		} else if (!open && node.open) {
			closingSelf = true;
			node.close();
		}
		// See the note about removal while open.
		return () => {
			if (node.open) {
				closingSelf = true;
				node.close();
			}
		};
	});

	function handleClose() {
		if (closingSelf) {
			closingSelf = false;
			return;
		}
		onClose();
	}

	function handleClick(event: MouseEvent) {
		// The dialog element is the dim area; the card is a child of it.
		if (event.target === event.currentTarget) onClose();
	}
</script>

<dialog
	bind:this={el}
	aria-labelledby={labelledby}
	onclose={handleClose}
	onclick={handleClick}
	class="fixed inset-0 m-0 p-0 w-full h-full max-w-none max-h-none border-0 bg-black/60 text-text items-end sm:items-center justify-center backdrop:bg-transparent"
>
	<!-- Only while open: the card's entrance animation has to start over on
	     every open, and an element that merely becomes visible does not
	     re-run one. -->
	{#if open}
		{@render children()}
	{/if}
</dialog>

<style>
	/* The UA paints its own ::backdrop (Chrome: rgba(0,0,0,.25)) on top of
	 * which our bg-black/60 would stack to a darker dim than the hand-built
	 * overlays had. Hence backdrop:bg-transparent in the class list -- the dim
	 * stays on the element itself, which is also what makes the click target
	 * for "tapped beside it" work without a separate backdrop div. */

	/* display lives here, not as `hidden open:flex`: two display utilities of
	 * equal specificity would decide the open state by Tailwind's output order.
	 * While closed the UA's own `dialog:not([open])` rule hides it.
	 *
	 * Fading the dim in belongs to the shell; the card's own entrance
	 * (slide-up on a phone, scale-in on a wide screen) stays with the caller. */
	dialog[open] {
		display: flex;
		animation: sheet-fade-in 200ms ease-out;
	}

	@keyframes sheet-fade-in {
		from {
			opacity: 0;
		}
		to {
			opacity: 1;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		dialog[open] {
			animation: none;
		}
	}

	/* The text colour: a <dialog> gets `color: CanvasText` from the UA, which
	 * beats what it would otherwise inherit from <body>. text-text in the class
	 * list puts it back. */
</style>
