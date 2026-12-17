<script lang="ts" generics="T extends string">
	/**
	 * A row of mutually exclusive choices -- sort order, sensitivity, interval.
	 *
	 * These never fitted the shared Button: they carry a selected state and a
	 * radio role, and forcing them into a `variant` was what made the first
	 * draft of the button component fit only a quarter of the real buttons.
	 *
	 * The keyboard behaviour was already shared (handleRadioKeydown); the
	 * markup was not, so the same twenty-six lines stood in all four library
	 * tabs and three more times in the settings. This is that markup, once.
	 *
	 * The nesting follows the rule that an inner radius is the outer one minus
	 * the padding: rounded-lg (8 px) outside, p-0.5 (2 px), rounded-md (6 px)
	 * inside.
	 *
	 * Labels do not wrap. Measured with the longest ones the app has, across
	 * 390 px, 390 px at a 20 px root font and 320 px: nothing overflows its
	 * cell. There is deliberately no ellipsis -- a half-read "Spieldau…" is
	 * worse than the wrap it replaced, and the measurement says it is not
	 * needed. Re-measure when a longer label or a fifth option appears.
	 */
	import Icon from '$lib/components/Icon.svelte';
	import { handleRadioKeydown } from '$lib/utils/radiogroup';

	interface Option {
		id: T;
		label: string;
		/** Shown above the label in the `tabs` look. */
		icon?: string;
	}

	let {
		options,
		value,
		onChange,
		label,
		variant = 'pill',
	}: {
		options: readonly Option[];
		value: T;
		onChange: (next: T) => void;
		/** Spoken name of the group — a screen reader otherwise announces bare choices. */
		label: string;
		/** `tabs` switches what the page shows; `pill` picks a value. */
		variant?: 'pill' | 'tabs';
	} = $props();

	let refs = $state<Record<string, HTMLButtonElement | null>>({});

	// If the stored value matches no option -- an old config value, a state not
	// loaded yet -- no button would carry tabindex 0 and the whole group would
	// drop out of the keyboard order. The first option then stands in.
	const bekannt = $derived(options.some((o) => o.id === value));

	function onKeydown(event: KeyboardEvent) {
		handleRadioKeydown(event, {
			options: options.map((o) => o.id),
			current: value,
			onChange,
			onFocus: (next) => refs[next]?.focus(),
		});
	}
</script>

<!-- The border carries the group on both backgrounds: on the page the fill
     already shows, but inside a Card the fill is the same colour and the group
     would dissolve into it. -->
<div
	role="radiogroup"
	aria-label={label}
	class="grid {variant === 'tabs'
		? 'border-b border-surface-lighter'
		: 'rounded-lg bg-surface-light border border-surface-lighter p-0.5'}"
	style="grid-template-columns: repeat({options.length}, minmax(0, 1fr));"
>
	{#each options as option, index (option.id)}
		{@const active = option.id === value}
		{@const erreichbar = active || (!bekannt && index === 0)}
		<button
			bind:this={refs[option.id]}
			type="button"
			role="radio"
			aria-checked={active}
			tabindex={erreichbar ? 0 : -1}
			onclick={() => onChange(option.id)}
			onkeydown={onKeydown}
			class="min-h-11 px-2 text-xs font-medium whitespace-nowrap transition-colors text-center focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 {variant ===
			'tabs'
				? `flex flex-col items-center gap-1 pt-1 pb-2 border-b-2 -mb-px ${active ? 'border-primary text-primary' : 'border-transparent text-text-muted hover:text-text'}`
				: `rounded-md ${active ? 'bg-primary text-white' : 'text-text-muted hover:text-text'}`}"
		>
			{#if option.icon}<Icon name={option.icon} size={20} />{/if}
			{option.label}
		</button>
	{/each}
</div>
