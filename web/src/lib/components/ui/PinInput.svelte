<script lang="ts">
	/**
	 * One row of four digit boxes -- the app's one way to type a PIN.
	 *
	 * The setup wizard had this control, the settings had a plain text field.
	 * Same four digits, two different things to look at and two different
	 * things to operate (PO, 2026-12-18). This is the wizard's control, lifted
	 * out so both sides use it.
	 *
	 * What it brings, and why each part is there:
	 *  - Digits only, one per box. A paste of "1234" fills the row instead of
	 *    landing in the first box and being cut to "1".
	 *  - Typing moves on by itself; Backspace on an empty box moves back;
	 *    Arrow-Left/Right walk the row. Without that, a wrong digit means
	 *    tapping the right box on a phone.
	 *  - `onComplete` fires once the fourth digit is there, which is how the
	 *    wizard jumps into the next row.
	 *  - `type="password"` by default: a PIN is read over the shoulder of
	 *    whoever is holding the child.
	 *
	 * The caller owns the value as a plain string -- shorter than four digits
	 * while it is being typed. Checking the length is the caller's job, since
	 * only it knows what "finished" means.
	 */
	const LENGTH = 4;

	let {
		id,
		label,
		value = $bindable(''),
		disabled = false,
		invalid = false,
		describedBy = undefined,
		onComplete = undefined,
		onSubmit = undefined,
		autocomplete = 'off',
	}: {
		/** Used for the boxes' ids, so a label can point at the first one. */
		id: string;
		/** Spoken name of the group; each box says which position it is. */
		label: string;
		value?: string;
		disabled?: boolean;
		invalid?: boolean;
		/** Id of an error or hint that belongs to this row. */
		describedBy?: string;
		/** Called once the last box has been filled. */
		onComplete?: () => void;
		/** Called on Enter -- the form's main action. */
		onSubmit?: () => void;
		autocomplete?: 'off' | 'new-password' | 'current-password' | 'one-time-code';
	} = $props();

	let inputs: HTMLInputElement[] = [];

	// The boxes are the truth while typing, the value is what the caller reads.
	// Deriving the boxes from the value instead looked shorter and was wrong:
	// a digit typed into box 4 while box 3 is empty would slide into position 3
	// the moment the string was read back.
	const toBoxes = (s: string) => Array.from({ length: LENGTH }, (_, i) => s[i] ?? '');
	let digits = $state<string[]>(toBoxes(value));

	// A caller that sets the value itself -- clearing it after a save, filling
	// it from storage -- is followed here. Our own edits set `value` to exactly
	// this join first, so they never trip this.
	// Compared against the first four characters only: a longer string from
	// outside (an older, longer PIN) would never match the join and the effect
	// would loop until Svelte aborts it.
	$effect(() => {
		if (value.slice(0, LENGTH) !== digits.join('')) digits = toBoxes(value);
	});

	function setDigit(index: number, digit: string): void {
		digits[index] = digit;
		value = digits.join('');
	}

	function focusBox(index: number): void {
		inputs[index]?.focus();
		inputs[index]?.select();
	}

	function onInput(index: number, event: Event): void {
		const el = event.currentTarget as HTMLInputElement;
		const typed = el.value.replace(/\D/g, '');

		// More than one digit in a single box means the whole PIN arrived at
		// once: autofill, a keyboard suggestion, a password manager. Keeping
		// just the last character (which is what a naive slice(-1) does) threw
		// the other three away and left the parent with a disabled button.
		if (typed.length > 1) {
			fillFrom(index, typed);
			return;
		}

		// A single character: typing into a full box replaces the digit.
		el.value = typed;
		setDigit(index, typed);
		if (!typed) return;
		if (index < LENGTH - 1) {
			focusBox(index + 1);
			return;
		}
		if (digits.every((d) => d)) onComplete?.();
	}

	/** Writes `typed` into the boxes from `from` onwards and focuses the last
	 *  one it filled. Used by autofill and by pasting. */
	function fillFrom(from: number, typed: string): void {
		const next = [...digits];
		for (let i = 0; i < typed.length && from + i < LENGTH; i++) {
			next[from + i] = typed[i];
		}
		digits = next;
		value = digits.join('');
		const lastFilled = Math.min(from + typed.length, LENGTH) - 1;
		if (lastFilled >= 0) focusBox(lastFilled);
		if (digits.every((d) => d)) onComplete?.();
	}

	function onKeydown(index: number, event: KeyboardEvent): void {
		// Enter submits, like in every other form of the app. The settings had
		// that on their text field and lost it when the boxes arrived.
		if (event.key === 'Enter') {
			event.preventDefault();
			onSubmit?.();
			return;
		}
		if (event.key === 'Backspace' && !digits[index] && index > 0) {
			event.preventDefault();
			focusBox(index - 1);
			return;
		}
		if (event.key === 'ArrowLeft' && index > 0) {
			event.preventDefault();
			focusBox(index - 1);
			return;
		}
		if (event.key === 'ArrowRight' && index < LENGTH - 1) {
			event.preventDefault();
			focusBox(index + 1);
		}
	}

	/**
	 * Puts the cursor in the first box. `pulse` adds the short ring the setup
	 * wizard uses to show that the cursor jumped to a new row by itself --
	 * without it, a row that fills up and hands over looks like a lost cursor.
	 */
	export function focusFirst(pulse = false): void {
		const el = inputs[0];
		if (!el) return;
		el.focus();
		el.select();
		if (!pulse) return;
		el.classList.remove('pin-focus-pulse');
		// Force reflow so the animation restarts if it was already applied.
		void el.offsetWidth;
		el.classList.add('pin-focus-pulse');
		window.setTimeout(() => el.classList.remove('pin-focus-pulse'), 260);
	}

	/** True while no box holds a digit -- the wizard only hands over to an
	 *  untouched row. */
	export function isEmpty(): boolean {
		return value.length === 0;
	}

	function onPaste(index: number, event: ClipboardEvent): void {
		const pasted = event.clipboardData?.getData('text')?.replace(/\D/g, '') ?? '';
		if (!pasted) return;
		event.preventDefault();
		if (pasted.length >= LENGTH) {
			// A whole PIN replaces the row, wherever it was dropped.
			digits = toBoxes(pasted.slice(0, LENGTH));
			value = digits.join('');
			focusBox(LENGTH - 1);
			if (digits.every((d) => d)) onComplete?.();
			return;
		}
		// A shorter paste fills from the box it was dropped into and leaves the
		// others alone -- pasting a single "9" into box 3 used to wipe the row.
		fillFrom(index, pasted);
	}
</script>

<div class="flex gap-2 justify-center" role="group" aria-label={label} aria-describedby={describedBy}>
	{#each digits as digit, i (i)}
		<input
			bind:this={inputs[i]}
			id={i === 0 ? id : `${id}-${i + 1}`}
			type="password"
			inputmode="numeric"
			{autocomplete}
			{disabled}
			maxlength="1"
			value={digit}
			oninput={(e) => onInput(i, e)}
			onkeydown={(e) => onKeydown(i, e)}
			onpaste={(e) => onPaste(i, e)}
			onfocus={(e) => (e.currentTarget as HTMLInputElement).select()}
			aria-label={`${label} — ${i + 1}`}
			aria-invalid={invalid ? 'true' : undefined}
			class="w-14 h-16 text-center text-2xl font-semibold tabular-nums bg-surface border-2 rounded-xl text-text
				focus:border-primary focus:ring-2 focus:ring-primary/40 focus:outline-none transition-colors
				disabled:opacity-50 disabled:cursor-not-allowed
				{invalid ? 'border-red-500/60' : 'border-surface-lighter'}"
		/>
	{/each}
</div>

<style>
	/* Brief ring-pulse confirming an auto-advance into the next PIN row.
	   Kept subtle: ~240ms, ease-out, no layout shift — only ring + tiny scale. */
	:global(.pin-focus-pulse) {
		animation: pin-focus-pulse 240ms cubic-bezier(0.22, 1, 0.36, 1);
	}
	/* color-mix, not rgb(var(--color-primary) / x): the token holds a hex value,
	 * so rgb(#6366f1 / 0.55) was invalid and the whole declaration was dropped --
	 * this ring never rendered, only the scale did. */
	@keyframes pin-focus-pulse {
		0% {
			box-shadow: 0 0 0 0 color-mix(in srgb, var(--color-primary) 55%, transparent);
			transform: scale(1);
		}
		60% {
			box-shadow: 0 0 0 6px color-mix(in srgb, var(--color-primary) 0%, transparent);
			transform: scale(1.04);
		}
		100% {
			box-shadow: 0 0 0 0 color-mix(in srgb, var(--color-primary) 0%, transparent);
			transform: scale(1);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		:global(.pin-focus-pulse) {
			animation: none;
		}
	}
</style>
