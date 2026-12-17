<script lang="ts">
	/**
	 * Shows the one open question, wherever in the app it was asked.
	 *
	 * Sits in the root layout next to ToastContainer, for the same reason: the
	 * asking code is spread over tabs and settings pages, and a dialog per page
	 * is five dialogs that drift apart.
	 */
	import { afterNavigate } from '$app/navigation';
	import ConfirmDialog from '$lib/components/ui/ConfirmDialog.svelte';
	import { getConfirm, answerConfirm } from '$lib/stores/confirm.svelte';

	const request = $derived(getConfirm());

	// A question that outlived its page is answered with "no". The code waiting
	// for it belongs to a view that is gone: a failed delete would write its
	// error into a page nobody is looking at any more.
	afterNavigate(() => {
		if (getConfirm()) answerConfirm(false);
	});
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
