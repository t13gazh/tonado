<script lang="ts" generics="T extends string">
	/**
	 * Sort order as one compact control. It used to be a second Segmented bar
	 * under the library tabs, and the two could not be told apart.
	 *
	 * A native select: the phone brings its own picker, keyboard and screen
	 * reader support.
	 */
	import Icon from '$lib/components/Icon.svelte';

	let {
		options,
		value,
		onChange,
		label,
	}: {
		options: readonly { id: T; label: string }[];
		value: T;
		onChange: (next: T) => void;
		label: string;
	} = $props();
</script>

<div class="relative shrink-0 text-text-muted">
	<span class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 flex">
		<Icon name="sort" size={16} />
	</span>
	<select
		aria-label={label}
		{value}
		onchange={(e) => onChange(e.currentTarget.value as T)}
		class="appearance-none min-h-11 pl-9 pr-3 rounded-lg bg-surface-light border border-surface-lighter text-xs font-medium text-text focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
	>
		{#each options as option (option.id)}
			<option value={option.id}>{option.label}</option>
		{/each}
	</select>
</div>
