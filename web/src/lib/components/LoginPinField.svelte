<script lang="ts">
	/**
	 * The PIN field for logging in: four boxes, like everywhere else.
	 */
	import { t } from '$lib/i18n';
	import PinInput from '$lib/components/ui/PinInput.svelte';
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

	let boxes = $state<PinInput>();

	export function focus(): void {
		boxes?.focusFirst();
	}
</script>

<div>
	<label for={id} class="block text-xs text-text-muted mb-1 text-center">{t('settings.pin_label')}</label>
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
	{#if error}
		<div id="{id}-error" class="mt-2">
			<InlineError message={error} />
		</div>
	{/if}
</div>
