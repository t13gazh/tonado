<script lang="ts">
	/**
	 * The app's one text entry field.
	 *
	 * Measured before this existed, on the two settings pages: 4 real entry
	 * fields (login PIN, sleep minutes, parent PIN, expert PIN) across 3
	 * different class chains. The other `<input>` elements there are 2 range
	 * sliders and 1 hidden file picker -- none of them a text field, so none of
	 * them belong here. Project-wide the chain
	 * `px-3 py-2 bg-surface border border-surface-lighter rounded-lg text-text
	 * text-sm focus:outline-none focus:border-primary` was copied 14 times with
	 * small variations (`flex-1`, `w-20`, `text-center`).
	 *
	 * What those 4 fields were missing, field by field:
	 *  - All 4 were px-3 py-2 + text-sm, which measures ~36 px tall. A finger
	 *    needs 44 px (WCAG 2.5.8), so every one of them was under the minimum.
	 *  - The two PIN fields carried their explanation only in `placeholder`,
	 *    which disappears on the first keystroke and is not a name.
	 *  - "Minuten" sat beside the sleep field as plain text, attached to
	 *    nothing.
	 *  - Not one of them could show its own error. Failures landed in a notice
	 *    at the top of the page, far away from the field that caused them.
	 *
	 * So this component takes the label, the hint and the error as props rather
	 * than leaving them to the caller: a field cannot be built without a visible
	 * label, and hint and error are wired to `aria-describedby` automatically.
	 *
	 * Deliberately NOT handled here:
	 *  - Range sliders, selects and checkboxes. Different controls, different
	 *    anatomy; Toggle and Segmented already cover the on/off and choice cases.
	 *  - Multi-line text. No textarea exists in the app yet.
	 *  - Per-digit PIN entry (the setup wizard's boxes). That is its own control.
	 *
	 * There is no `class` prop, matching Button, Spinner and InlineError. If a
	 * button belongs beside the field, pass it as the `action` snippet so it
	 * lines up with the input and not with the label.
	 */
	import type { Snippet } from 'svelte';
	import InlineError from '../InlineError.svelte';

	let {
		id,
		label,
		value = $bindable(),
		type = 'text',
		hint = undefined,
		error = undefined,
		placeholder = undefined,
		disabled = false,
		action = undefined,
		digits = undefined,
		// Swallowed on purpose: a local chain is how the 14 copies happened.
		class: _ignoredClass = undefined,
		style: _ignoredStyle = undefined,
		...rest
	}: {
		/** Used for `for`/`id` and to derive the hint and error ids. */
		id: string;
		/** Always rendered above the field. A placeholder is not a label. */
		label: string;
		value: string | number | undefined;
		type?: 'text' | 'password' | 'number' | 'email' | 'url' | 'tel' | 'search';
		/** Permanent explanation under the field, read out with it. */
		hint?: string;
		/** Error shown at the field itself; also sets `aria-invalid`. */
		error?: string | null;
		placeholder?: string;
		disabled?: boolean;
		/** Button(s) beside the input, e.g. "Anmelden". */
		action?: Snippet;
		/** Numeric code of at most this many digits; everything else is dropped. */
		digits?: number;
		class?: never;
		/** Like `class`: an inline style would beat the shared appearance. */
		style?: never;
		[key: string]: unknown;
	} = $props();

	const hintId = $derived(hint ? `${id}-hint` : undefined);
	const errorId = $derived(error ? `${id}-error` : undefined);
	const describedBy = $derived([hintId, errorId].filter(Boolean).join(' ') || undefined);

	// `bind:value` cannot be used when `type` is dynamic, so the write-back is
	// manual. Empty + number yields undefined, which is what Svelte's own
	// numeric binding does -- callers already handle it.
	function handleInput(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		if (digits) input.value = input.value.replace(/\D/g, '').slice(0, digits);
		const raw = input.value;
		value = type === 'number' ? (raw === '' ? undefined : Number(raw)) : raw;
	}
</script>

<div>
	<label for={id} class="block text-xs text-text-muted mb-1">{label}</label>
	<div class="flex gap-2">
		<input
			{...rest}
			{id}
			{type}
			{placeholder}
			{disabled}
			inputmode={digits ? 'numeric' : undefined}
			value={value ?? ''}
			oninput={handleInput}
			aria-invalid={error ? 'true' : undefined}
			aria-describedby={describedBy}
			class="flex-1 min-w-0 min-h-11 px-3 py-2 bg-surface border rounded-lg text-text text-sm
				focus:outline-none focus:border-primary disabled:opacity-50 disabled:cursor-not-allowed
				{error ? 'border-red-500/60' : 'border-surface-lighter'}"
		/>
		{#if action}
			{@render action()}
		{/if}
	</div>
	{#if hint}
		<p id={hintId} class="text-xs text-text-muted mt-1">{hint}</p>
	{/if}
	{#if error}
		<div class="mt-2">
			<InlineError message={error} id={errorId} />
		</div>
	{/if}
</div>
