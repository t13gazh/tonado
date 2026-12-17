<script lang="ts">
	/**
	 * Shows the one open question, wherever in the app it was asked.
	 *
	 * Sits in the root layout next to ToastContainer, for the same reason: the
	 * asking code is spread over tabs and settings pages, and a dialog per page
	 * is five dialogs that drift apart.
	 */
	import ConfirmDialog from '$lib/components/ui/ConfirmDialog.svelte';
	import { getConfirm, answerConfirm } from '$lib/stores/confirm.svelte';

	const request = $derived(getConfirm());
</script>

{#if request}
	<ConfirmDialog
		title={request.title}
		body={request.body ?? ''}
		confirmLabel={request.confirmLabel}
		cancelLabel={request.cancelLabel}
		destructive={request.destructive ?? false}
		onConfirm={() => answerConfirm(true)}
		onCancel={() => answerConfirm(false)}
	/>
{/if}
