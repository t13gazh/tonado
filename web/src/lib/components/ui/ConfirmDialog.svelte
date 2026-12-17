<script lang="ts">
	/**
	 * The app's one "are you sure?".
	 *
	 * Five places asked with the browser's own `confirm()`, among them
	 * restoring a backup — which replaces every figure assignment and every
	 * setting on the box. `window.confirm` shows the page address, uses the
	 * browser's buttons in the browser's language, cannot be styled, and in an
	 * installed web app it looks like a system warning about something else.
	 * Its buttons say "OK" and "Abbrechen" whatever the question was.
	 *
	 * This asks in the app's own voice and names the action on the button that
	 * performs it ("Löschen", not "OK"). A destructive answer is red, and the
	 * focus rests on the safe one.
	 *
	 * The shell is the one LoginSheet and BusyOverlay use: siblings go inert,
	 * Escape and the backdrop cancel. Unlike those, this one has two answers
	 * and therefore keeps the focus between them — a dialog that can be left
	 * by tabbing is a dialog that gets answered by accident.
	 */
	import { onMount, tick } from 'svelte';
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
		/** What happens on yes. Left out when the title says it all. */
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

	let backdrop: HTMLDivElement | undefined = $state();
	let card: HTMLDivElement | undefined = $state();

	/** Cancel first, confirm second — the DOM order below. */
	function answers(): HTMLElement[] {
		return Array.from(card?.querySelectorAll('button') ?? []);
	}

	onMount(() => {
		// Everything except this dialog and its ancestors becomes inert.
		// Marking an ancestor would disable the dialog itself, so walk up and
		// mark each level's other children. The node stays where Svelte put it
		// so Svelte can still remove it.
		if (!backdrop) return;
		const blocked: Element[] = [];
		let node: Element = backdrop;
		while (node.parentElement) {
			for (const sibling of Array.from(node.parentElement.children)) {
				if (sibling !== node && !sibling.hasAttribute('inert')) {
					sibling.setAttribute('inert', '');
					blocked.push(sibling);
				}
			}
			node = node.parentElement;
		}
		// After the children exist: the buttons come from a component.
		tick().then(() => {
			const [cancel, confirm] = answers();
			(destructive ? cancel : confirm)?.focus();
		});
		return () => blocked.forEach((el) => el.removeAttribute('inert'));
	});

	function handleKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape') {
			event.preventDefault();
			onCancel();
			return;
		}
		if (event.key !== 'Tab') return;
		const ends = answers();
		if (ends.length < 2) return;
		const last = event.shiftKey ? ends[0] : ends[ends.length - 1];
		const wrap = event.shiftKey ? ends[ends.length - 1] : ends[0];
		if (document.activeElement === last) {
			event.preventDefault();
			wrap.focus();
		}
	}

	function handleBackdrop(event: MouseEvent) {
		// Only the backdrop itself, never a click that bubbled out of the card.
		if (event.target === event.currentTarget) onCancel();
	}
</script>

<svelte:window onkeydown={handleKeydown} />

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<!-- svelte-ignore a11y_click_events_have_key_events -->
<div
	bind:this={backdrop}
	class="fixed inset-0 z-[70] flex items-center justify-center bg-black/60 px-6"
	role="dialog"
	aria-modal="true"
	tabindex="-1"
	onclick={handleBackdrop}
>
	<div
		bind:this={card}
		class="w-full max-w-sm rounded-2xl bg-surface-light p-5 shadow-xl"
		role="alertdialog"
		aria-labelledby="confirm-title"
		aria-describedby={body ? 'confirm-body' : undefined}
	>
		<h2 id="confirm-title" class="text-base font-bold text-text">{title}</h2>
		{#if body}
			<p id="confirm-body" class="mt-2 text-sm text-text-muted">{body}</p>
		{/if}

		<div class="mt-5 flex gap-3">
			<div class="flex-1">
				<Button variant="secondary" full onclick={onCancel}>{cancelLabel}</Button>
			</div>
			<div class="flex-1">
				<Button variant={destructive ? 'danger' : 'primary'} full onclick={onConfirm}>
					{confirmLabel}
				</Button>
			</div>
		</div>
	</div>
</div>
