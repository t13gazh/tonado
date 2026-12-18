<script lang="ts">
	/**
	 * The app's one "are you sure?".
	 *
	 * Six places asked with the browser's own `confirm()` or a hand-built
	 * overlay, among them restoring a backup — which replaces every figure
	 * assignment and every setting on the box. `window.confirm` shows the page
	 * address, cannot be styled, and says "OK" whatever the question was; in an
	 * installed web app it looks like a system warning about something else.
	 *
	 * This asks in the app's own voice and names the action on the button that
	 * performs it ("Löschen", not "OK"). A destructive answer is red, and the
	 * focus rests on the safe one.
	 *
	 * Built on the browser's own <dialog showModal()>, unlike the older
	 * overlays here (BusyOverlay, LoginSheet, the card sheets), which walk the
	 * DOM marking siblings inert and trap the focus by hand. The platform does
	 * all of that, and does it better: the page behind really is inert — also
	 * for anything rendered into it afterwards, which the manual walk misses —
	 * Escape closes, and the focus returns to whatever opened the dialog, which
	 * is what `confirm()` did and the hand-built sheets did not. Worth copying
	 * into those overlays the next time one of them is opened anyway.
	 */
	import { onMount } from 'svelte';
	import Button from '$lib/components/ui/Button.svelte';

	let {
		title,
		body = '',
		confirmLabel,
		cancelLabel,
		destructive = false,
		onConfirm,
		onCancel,
	}: {
		/** The question, in one line. */
		title: string;
		/** What happens on yes. Left out when the title says it all, and never
		 * a repeat of the question — the two are read one after the other. */
		body?: string;
		/** Names the action, never "OK". */
		confirmLabel: string;
		cancelLabel: string;
		/** Paints the confirming button as a warning and leaves the focus on
		 * cancel, because the answer cannot be taken back. */
		destructive?: boolean;
		onConfirm: () => void;
		onCancel: () => void;
	} = $props();

	let dialog: HTMLDialogElement | undefined = $state();
	let answered = false;

	onMount(() => {
		dialog?.showModal();
	});

	function answer(confirmed: boolean) {
		// Guards the close handler below: closing is also how an answer leaves,
		// and the question must not be answered twice.
		if (answered) return;
		answered = true;
		// Close before handing the answer over. The caller takes the dialog out
		// of the DOM, and removing a modal that is still open can leave the page
		// behind it inert — a box nobody can touch any more.
		dialog?.close();
		(confirmed ? onConfirm : onCancel)();
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<dialog
	bind:this={dialog}
	class="m-auto w-[min(24rem,calc(100vw-3rem))] rounded-2xl border-0 bg-surface-light p-0
		text-text backdrop:bg-black/60"
	role="alertdialog"
	aria-labelledby="confirm-title"
	aria-describedby={body ? 'confirm-body' : undefined}
	onclose={() => answer(false)}
	onclick={(event) => {
		// Only a click that reached the dialog element itself, which outside its
		// own box is the backdrop. The padding therefore sits on the div below,
		// not here: with `p-5` on the dialog, a tap five pixels inside the
		// visible card edge still hit the dialog and closed the question
		// (measured). Aiming slightly off must not dismiss a question.
		if (event.target === event.currentTarget) dialog?.close();
	}}
>
	<div class="p-5">
		<h2 id="confirm-title" class="text-lg font-bold break-words">{title}</h2>
		{#if body}
			<p id="confirm-body" class="mt-2 text-sm text-text-muted break-words">{body}</p>
		{/if}

		<div class="mt-5 flex gap-3">
			<div class="flex-1">
				<!-- svelte-ignore a11y_autofocus -->
				<Button
					variant="secondary"
					full
					autofocus={destructive || undefined}
					onclick={() => answer(false)}
				>
					{cancelLabel}
				</Button>
			</div>
			<div class="flex-1">
				<Button
					variant={destructive ? 'danger' : 'primary'}
					full
					autofocus={!destructive || undefined}
					onclick={() => answer(true)}
				>
					{confirmLabel}
				</Button>
			</div>
		</div>
	</div>
</dialog>
