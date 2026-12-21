<script lang="ts">
	/**
	 * The PIN field for logging in: four boxes, like everywhere else.
	 *
	 * A box set up before 0.6.0 may carry a longer PIN. The link below swaps in a
	 * plain field so those owners still get in.
	 */
	import { tick } from 'svelte';
	import { t } from '$lib/i18n';
	import PinInput from '$lib/components/ui/PinInput.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import InlineError from '$lib/components/InlineError.svelte';

	let {
		id,
		value = $bindable(''),
		error = '',
		disabled = false,
		onSubmit,
	}: {
		id: string;
		value?: string;
		error?: string;
		disabled?: boolean;
		onSubmit: () => void;
	} = $props();

	let long = $state(false);
	let boxes = $state<PinInput>();
	let field = $state<HTMLInputElement>();

	export function focus(): void {
		if (long) field?.focus();
		else boxes?.focusFirst();
	}

	async function toggle() {
		long = !long;
		value = '';
		await tick();
		focus();
	}
</script>

<div>
	<label for={id} class="block text-xs text-text-muted mb-1 text-center">{t('settings.pin_label')}</label>
	{#if long}
		<input
			{id}
			bind:this={field}
			bind:value
			{disabled}
			type="password"
			inputmode="numeric"
			maxlength="10"
			autocomplete="off"
			onkeydown={(e) => e.key === 'Enter' && (e.preventDefault(), onSubmit())}
			aria-invalid={error ? 'true' : undefined}
			aria-describedby={error ? `${id}-error` : undefined}
			class="w-full px-4 py-3 bg-surface border rounded-lg text-text text-center text-lg tracking-widest focus:outline-none focus:border-primary {error ? 'border-red-400' : 'border-surface-lighter'}"
		/>
	{:else}
		<PinInput
			{id}
			bind:this={boxes}
			bind:value
			{disabled}
			{onSubmit}
			label={t('settings.pin_label')}
			invalid={!!error}
			describedBy={error ? `${id}-error` : undefined}
		/>
	{/if}
	{#if error}
		<div id="{id}-error" class="mt-2">
			<InlineError message={error} />
		</div>
	{/if}
	<div class="mt-1">
		<Button variant="ghost" size="sm" full onclick={toggle}>{long ? t('auth.short_pin') : t('auth.long_pin')}</Button>
	</div>
</div>
