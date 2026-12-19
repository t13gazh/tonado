<script lang="ts">
	/**
	 * The app's one button.
	 *
	 * Measured before this existed: 171 buttons, 146 of them with their own
	 * class chain, in 99 different chains. 49 had no hover state at all and 15
	 * dimmed themselves when disabled without changing the cursor. Each page
	 * had quietly grown its own dialect.
	 *
	 * Deliberately NOT handled here:
	 *  - Toggles, pills and segmented controls. They need a selected state and
	 *    a radio role; forcing them through `variant` is what made an earlier
	 *    draft fit only 7 of 28 real buttons. They get their own component.
	 *  - Clickable rows (a library row, a folder title). They look like text,
	 *    not like buttons, and a 44 px minimum would make list rows jump.
	 *
	 * There is no `class` prop, matching Spinner, InlineError and HealthBanner.
	 * Placement is the caller's job: wrap the button in a `<div class="ml-auto">`.
	 * Without that rule the 99 chains come back through the back door.
	 */
	import type { Snippet } from 'svelte';

	type Variant =
		| 'primary'
		| 'accent'
		| 'secondary'
		| 'danger'
		| 'danger-soft'
		| 'ghost'
		| 'ghost-danger'
		| 'link';
	type Size = 'sm' | 'md' | 'lg';

	let {
		variant = 'primary',
		size = 'md',
		full = false,
		disabled = false,
		type = 'button',
		href = undefined,
		onclick = undefined,
		children,
		// Swallowed on purpose: see the note about the back door above.
		class: _ignoredClass = undefined,
		style: _ignoredStyle = undefined,
		...rest
	}: {
		variant?: Variant;
		size?: Size;
		full?: boolean;
		disabled?: boolean;
		type?: 'button' | 'submit' | 'reset';
		href?: string;
		onclick?: (event: MouseEvent) => void;
		children: Snippet;
		class?: never;
		/** Like `class`: an inline style would beat the shared appearance. */
		style?: never;
		[key: string]: unknown;
	} = $props();

	// not-disabled:hover, not plain hover: a disabled button must not react to the
	// pointer at all. Measured on a machine with a mouse -- with plain hover the
	// greyed-out "Neue Figur" button brightened to primary-light and read as
	// clickable. A phone never shows it, which is why UAT never caught it.
	const VARIANTS: Record<Variant, string> = {
		primary: 'bg-primary not-disabled:hover:bg-primary-light text-white',
		// One job: "einspielen" on the update card, where the page deliberately
		// stands out from the primary blue of everything else. Added when that
		// page was migrated -- without it the only choice was to change the
		// colour of the one button a parent is looking for, which is a design
		// decision and not a refactor.
		accent: 'bg-accent not-disabled:hover:bg-accent/80 text-white',
		// The border matters: a sheet is bg-surface-light too, so without it the
		// secondary button dissolves into its own background and "Abbrechen"
		// reads as plain text beside a solid "Speichern".
		secondary: 'bg-surface-light not-disabled:hover:bg-surface-lighter text-text border border-surface-lighter',
		danger: 'bg-red-600 not-disabled:hover:bg-red-500 text-white',
		'danger-soft': 'bg-red-500/20 not-disabled:hover:bg-red-500/30 text-red-400',
		ghost: 'bg-transparent not-disabled:hover:bg-surface-light text-text-muted not-disabled:hover:text-text',
		'ghost-danger': 'bg-transparent not-disabled:hover:bg-red-500/10 text-red-400',
		// The guideline's "Ghost/Link" chain -- the one variant that already had
		// seven faithful users before this component existed.
		link: 'bg-transparent text-primary not-disabled:hover:text-primary-light',
	};

	// Every size keeps the 44 px minimum (WCAG 2.5.8 target size); only the
	// padding and the type scale change.
	const SIZES: Record<Size, string> = {
		sm: 'px-3 text-xs',
		md: 'px-4 text-sm',
		lg: 'px-5 text-base',
	};

	const classes = $derived(
		[
			'touch-active inline-flex items-center justify-center gap-2 min-h-11 rounded-lg font-medium',
			'transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2',
			// No disabled:hover:bg-inherit: at 0,3,0 it outranks the fill itself, so on
			// a device with a mouse a disabled button lost its colour entirely on hover
			// (measured: rgb(99,102,241) -> transparent). opacity-50 already reads as off.
			'disabled:opacity-50 disabled:cursor-not-allowed',
			VARIANTS[variant],
			SIZES[size],
			full ? 'w-full' : '',
		]
			.filter(Boolean)
			.join(' '),
	);

	// A disabled link is not a link: there is nothing to navigate to. Rendering
	// a <button disabled> rather than an <a aria-disabled> keeps it out of the
	// context menu and out of the tab order without extra handling.
	const asLink = $derived(!!href && !disabled);
</script>

{#if asLink}
	<a {...rest} {href} {onclick} class={classes}>{@render children()}</a>
{:else}
	<button {...rest} {type} {disabled} {onclick} class={classes}>{@render children()}</button>
{/if}
