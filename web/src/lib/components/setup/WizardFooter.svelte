<script lang="ts" module>
	export type WizardAction = {
		label: string;
		onclick: () => void;
		disabled?: boolean;
		/** Defaults: `primary` for the main action, `secondary` for `action`. */
		variant?: 'primary' | 'secondary';
	};
</script>

<script lang="ts">
	/**
	 * The one footer of the setup wizard.
	 *
	 * Measured before this existed, in `setup/+page.svelte`: 8 wizard steps,
	 * 15 footer variants (the step branches plus the sub-states of the buttons
	 * and card steps) holding 28 buttons -- written out with 13 different
	 * class chains, 4 of them containing an inline ternary that swapped the
	 * fill. Among them: `py-3` next to `py-2.5`, `disabled:opacity-40` next to
	 * `disabled:opacity-50`, a secondary button at `text-sm` next to a primary
	 * one at the default size, and one branch that put the step's own action
	 * BELOW the navigation row while every other branch put it above.
	 *
	 * This is a one-time path a parent walks once, so the footer fixes the
	 * places, not the decisions: `back` sits left at its natural width, the
	 * main action fills the rest on the right, and `action` -- the step's own
	 * doing (start a scan, add another figure) -- is a full-width row above
	 * them. Which button is the main one, when it is disabled and what it
	 * triggers all stay with the caller.
	 *
	 * Deliberately NOT handled here:
	 *  - A busy state. Measured: no footer button in the wizard has one; the
	 *    hardware step hides its button while detecting instead. Adding the
	 *    prop now would only be an unused one.
	 *  - A `class` prop, matching Button: placement is the caller's job.
	 */
	import { getContext } from 'svelte';
	import Button from '$lib/components/ui/Button.svelte';

	let {
		action = undefined,
		back = undefined,
		primary = undefined,
	}: {
		/** The step's own action, as a full-width row above the navigation. */
		action?: WizardAction;
		back?: WizardAction;
		/** The main action on the right; full width when there is no `back`. */
		primary?: WizardAction;
	} = $props();

	// Leaving the whole wizard is the same row on every step, so the page hands it over once
	// (context) instead of 16 footer calls repeating it. Null = nothing to leave right now.
	// `hidden` keeps the row's space: the footer must not change height while a scan starts or the
	// box finishes, or the main buttons would slide away under the finger.
	const getCancel = getContext<(() => (WizardAction & { hidden?: boolean }) | null) | undefined>(
		'wizard-cancel',
	);
	const cancel = $derived(getCancel?.() ?? null);
</script>

<div class="shrink-0 px-4 py-3 border-t border-surface-lighter bg-surface">
	<div class="flex flex-col gap-2">
		{#if action}
			<Button
				variant={action.variant ?? 'secondary'}
				size="lg"
				full
				disabled={action.disabled}
				onclick={action.onclick}>{action.label}</Button
			>
		{/if}
		{#if back || primary}
			<div class="flex gap-3">
				{#if back}
					<Button
						variant={back.variant ?? 'secondary'}
						size="lg"
						disabled={back.disabled}
						onclick={back.onclick}>{back.label}</Button
					>
				{/if}
				{#if primary}
					<!-- flex-1, not `full`: the wrapper claims the leftover width,
					     the button fills the wrapper. Button has no class prop. -->
					<div class="flex-1">
						<Button
							variant={primary.variant ?? 'primary'}
							size="lg"
							full
							disabled={primary.disabled}
							onclick={primary.onclick}>{primary.label}</Button
						>
					</div>
				{/if}
			</div>
		{/if}
		{#if cancel}
			<div inert={cancel.hidden} aria-hidden={cancel.hidden} class={cancel.hidden ? 'invisible' : ''}>
				<Button variant="ghost" size="md" full disabled={cancel.disabled} onclick={cancel.onclick}
					>{cancel.label}</Button
				>
			</div>
		{/if}
	</div>
</div>
