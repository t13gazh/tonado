<script lang="ts">
	/**
	 * One switch for everything that is on or off.
	 *
	 * The settings page carried three idioms for the same question: a pill
	 * reading "An"/"Aus", a sliding switch, and a pair of buttons. All three
	 * sat on one screen. The pills were 24 to 26 px tall, well under the 44 px
	 * a finger needs.
	 *
	 * The sliding form won because it already existed and reads as "on or off"
	 * without having to be read. What it lacked was a name: it was a bare
	 * checkbox, so a screen reader announced a nameless control.
	 *
	 * The visible track stays 44 x 24 px, but the hit area around it is 44 px
	 * tall, which is why the padding is negative on the outside.
	 */
	let {
		checked,
		onChange,
		label,
	}: {
		checked: boolean;
		onChange: (next: boolean) => void;
		/** Spoken name. The heading beside it is not attached to the control. */
		label: string;
	} = $props();
</script>

<button
	type="button"
	role="switch"
	aria-checked={checked}
	aria-label={label}
	onclick={() => onChange(!checked)}
	class="relative inline-flex items-center justify-center min-h-11 px-1 -my-2 rounded-lg focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
>
	<span
		class="block w-11 h-6 rounded-full transition-colors {checked ? 'bg-primary' : 'bg-surface'}"
	></span>
	<span
		class="absolute h-5 w-5 rounded-full bg-white transition-transform {checked
			? 'translate-x-[10px]'
			: 'translate-x-[-10px]'}"
	></span>
</button>
