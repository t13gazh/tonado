<script lang="ts">
	/**
	 * The app's one slider.
	 *
	 * Three range inputs were 8 px tall — the visible bar was also the hit
	 * area, so the target was a fifth of the 44 px a finger needs. They were
	 * the last three controls under the minimum after the design wave, and
	 * they could not be fixed by padding: a taller input makes a taller bar,
	 * because on a range input the bar IS the element.
	 *
	 * The way out is the track pseudo-element: the visible bar moves there,
	 * the input itself becomes 44 px tall and transparent. That cannot be
	 * expressed with utility classes, so the appearance lives in app.css
	 * under `.tonado-slider` and this component carries the behaviour.
	 *
	 * Two of the three also had no name at all: a heading stood above them,
	 * which a screen reader does not connect to the control. `label` is
	 * required here for that reason.
	 *
	 * Both `change` and `pointerup` report the settled value, on purpose.
	 * `change` alone looked cleaner and measurably broke saving: a drag in a
	 * headless browser produced no `change` at all and therefore no save. Two
	 * paths into one callback means the caller can be asked twice for the same
	 * value — whoever saves has to ignore a value that is already stored. The
	 * settings page does that against the value it last confirmed.
	 */
	let {
		value,
		min = 0,
		max = 100,
		step = 1,
		label,
		onInput,
		onCommit = undefined,
		onDragStart = undefined,
		disabled = false,
	}: {
		value: number;
		min?: number;
		max?: number;
		step?: number;
		/** Spoken name. A heading beside the slider is not attached to it. */
		label: string;
		/** Every move, while the finger is still down. */
		onInput: (value: number) => void;
		/** The value settled on something new — the moment to save. */
		onCommit?: (value: number) => void;
		/** Finger went down. The player uses it to stop following the box
		 * while someone is dragging. */
		onDragStart?: () => void;
		disabled?: boolean;
	} = $props();
</script>

<input
	type="range"
	class="tonado-slider"
	{min}
	{max}
	{step}
	{value}
	{disabled}
	aria-label={label}
	oninput={(event) => onInput(Number(event.currentTarget.value))}
	onchange={(event) => onCommit?.(Number(event.currentTarget.value))}
	onpointerdown={() => onDragStart?.()}
	onpointerup={(event) => onCommit?.(Number(event.currentTarget.value))}
/>
